"""Alanbix behind a reverse proxy or a tunnel (Nginx Proxy Manager, Caddy, Cloudflare Tunnel...).

uvicorn gives each request the visitor's own address only when the proxy is trusted: FORWARDED_ALLOW_IPS on the
container (addresses or networks, comma-separated; 127.0.0.1 when unset). An untrusted proxy makes every visitor
look like the proxy itself, and the limits after wrong passwords (users.py) or wrong Alanbix Pilote codes
(lancommander.py) then hold for everyone at once. This module notices it and says what to set."""
import logging
import os

logger = logging.getLogger(__name__)

# Caddy's frontal sends the launcher's address there on purpose (lancommander_frontal.py reads it itself)
_IGNORED_PATHS = ("/lancommander/frontal/check",)

_untrusted: set = set()   # proxies seen sending X-Forwarded-For without being trusted
_trusted_seen = False      # a trusted proxy handed over a visitor's address


def note(client_host: str, forwarded_for: str, path: str) -> None:
    """One request: was it relayed by a proxy, and did uvicorn trust it?"""
    global _trusted_seen
    if not forwarded_for or not client_host or path in _IGNORED_PATHS:
        return
    hops = [hop.strip() for hop in forwarded_for.split(",")]
    if client_host in hops:
        # uvicorn replaced the proxy's address with the visitor's, taken from this header
        _trusted_seen = True
    elif client_host not in _untrusted and len(_untrusted) < 10:   # a few at most: anyone can send the header
        _untrusted.add(client_host)
        logger.warning(
            "[Proxy] Requests from %s carry X-Forwarded-For, but this proxy is not trusted: every visitor through it "
            "shares its address, and the limits after wrong passwords hold for all of them at once. "
            "Set FORWARDED_ALLOW_IPS=%s (or its network) on the Alanbix container.", client_host, client_host)


def state() -> dict:
    """For the admin's Diagnostic tab."""
    return {
        "trusted": os.environ.get("FORWARDED_ALLOW_IPS") or "127.0.0.1",
        "untrusted": sorted(_untrusted),
        "trusted_seen": _trusted_seen,
    }


def reset() -> None:
    global _trusted_seen
    _untrusted.clear()
    _trusted_seen = False
