"""Link preview cards for chat messages.

The server fetches a page that a player posted, so the fetch is guarded:
- only http/https on public Internet addresses: never the server itself, the LAN,
  link-local or metadata addresses (a player could otherwise read the title of an
  internal admin page through the card);
- the checked address is the one connected to (no second DNS lookup), and each
  redirect is checked again;
- at most MAX_BYTES of the page are read, within one overall deadline;
- the cache keeps at most CACHE_SIZE cards.
"""
import asyncio
import ipaddress
import re
import socket
from collections import OrderedDict
from html import unescape
from typing import Optional
from urllib.parse import urljoin, urlparse

import httpx

MAX_BYTES = 64 * 1024
MAX_REDIRECTS = 3
DEADLINE_SECONDS = 5.0
CACHE_SIZE = 500
USER_AGENT = "Mozilla/5.0 AlanbixLinkPreview/1.0"

_link_preview_cache: "OrderedDict[str, dict]" = OrderedDict()


def _public_ip(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


async def _public_address(host: str, port: int) -> Optional[str]:
    """One public address of host, or None when any address it resolves to is not public."""
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError, OSError):
        return None
    addresses = [info[4][0] for info in infos]
    if not addresses or not all(_public_ip(a) for a in addresses):
        return None
    return addresses[0]


async def _fetch_head(url: str) -> Optional[tuple[str, str]]:
    """(final url, start of the page) for a public page, or None."""
    async with httpx.AsyncClient(timeout=3.5, follow_redirects=False, trust_env=False) as client:
        for _ in range(MAX_REDIRECTS + 1):
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
                return None
            host = parsed.hostname
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            address = await _public_address(host, port)
            if not address:
                return None
            # Connect to the checked address; the name goes in Host and in TLS (SNI + certificate)
            netloc = f"[{address}]" if ":" in address else address
            pinned = parsed._replace(netloc=f"{netloc}:{port}").geturl()
            host_header = parsed.netloc.rsplit("@", 1)[-1]
            request = client.build_request(
                "GET", pinned,
                headers={"Host": host_header, "User-Agent": USER_AGENT},
                extensions={"sni_hostname": host},
            )
            response = await client.send(request, stream=True)
            try:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        return None
                    url = urljoin(url, location)
                    continue
                if response.status_code >= 400:
                    return None
                body = b""
                async for chunk in response.aiter_bytes():
                    body += chunk
                    if len(body) >= MAX_BYTES:
                        break
                return url, body[:MAX_BYTES].decode(response.encoding or "utf-8", errors="replace")
            finally:
                await response.aclose()
    return None


def _meta(html_text: str, *patterns: str) -> Optional[str]:
    for pattern in patterns:
        m = re.search(pattern, html_text, re.I)
        if m:
            return unescape(m.group(1).strip())
    return None


def _parse(final_url: str, html_text: str) -> Optional[dict]:
    title = _meta(
        html_text,
        r'<meta[^>]*property=["\']og:title["\'][^>]*content=["\']([^"\']+)["\']',
        r'<meta[^>]*content=["\']([^"\']+)["\'][^>]*property=["\']og:title["\']',
    )
    if not title:
        m_tag = re.search(r'<title[^>]*>(.*?)</title>', html_text, re.I | re.S)
        if m_tag:
            title = unescape(m_tag.group(1).strip())
    desc = _meta(
        html_text,
        r'<meta[^>]*property=["\']og:description["\'][^>]*content=["\']([^"\']+)["\']',
        r'<meta[^>]*name=["\']description["\'][^>]*content=["\']([^"\']+)["\']',
        r'<meta[^>]*content=["\']([^"\']+)["\'][^>]*name=["\']description["\']',
    )
    if desc and len(desc) > 200:
        desc = desc[:197] + "..."
    image = _meta(
        html_text,
        r'<meta[^>]*property=["\']og:image["\'][^>]*content=["\']([^"\']+)["\']',
        r'<meta[^>]*content=["\']([^"\']+)["\'][^>]*property=["\']og:image["\']',
    )
    if image:
        image = urljoin(final_url, image)
        if not image.startswith(("http://", "https://")):
            image = None
    domain = urlparse(final_url).netloc
    if not (title or desc or image):
        return None
    return {"url": final_url, "title": title or domain, "description": desc, "image": image, "domain": domain}


async def extract_link_preview(url: str) -> Optional[dict]:
    """OpenGraph card for a public page, or None."""
    if url in _link_preview_cache:
        _link_preview_cache.move_to_end(url)
        return _link_preview_cache[url]
    clean_url = url.strip()
    if not clean_url.startswith(("http://", "https://")):
        clean_url = "https://" + clean_url
    try:
        fetched = await asyncio.wait_for(_fetch_head(clean_url), DEADLINE_SECONDS)
    except Exception:
        return None
    if not fetched:
        return None
    preview = _parse(*fetched)
    if preview:
        _link_preview_cache[url] = preview
        while len(_link_preview_cache) > CACHE_SIZE:
            _link_preview_cache.popitem(last=False)
    return preview
