"""Alanbix Pilote: the file handed to a player, for their system, with this site's address, a one-time code
and their language already in it.

The scripts live in backend/static/pilote: one for Windows (PowerShell behind a .cmd header), one for Linux
(Python behind a shell header). Their texts are kept once, in texts.json, and written into the script in the
form its language reads.
"""
import json
import os

PILOTE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "pilote")
PLATFORMS = ("windows", "linux")
TEXTS_MARKER = "#__TEXTS__#"


def _read(name: str) -> str:
    with open(os.path.join(PILOTE_DIR, name), encoding="utf-8") as f:
        return f.read()


def _powershell_texts(texts: dict) -> str:
    lines = ["$Texts = @{"]
    for lang, entries in texts.items():
        lines.append(f"    {lang} = @{{")
        lines.extend(f"        {key} = '" + value.replace("'", "''") + "'" for key, value in entries.items())
        lines.append("    }")
    lines.append("}")
    return "\n".join(lines)


def _python_texts(texts: dict) -> str:
    return "TEXTS = json.loads(" + repr(json.dumps(texts, ensure_ascii=False)) + ")"


def _with_texts(script: str, block: str) -> str:
    return "\n".join(block if line.startswith(TEXTS_MARKER) else line for line in script.splitlines()) + "\n"


def build(platform: str, origin: str, code: str, lang: str) -> tuple:
    """(file name, file content). origin, code and lang end up inside a script: the caller has checked them."""
    texts = json.loads(_read("texts.json"))

    def fill(script: str) -> str:
        return script.replace("__ALANBIX_URL__", origin).replace("__CODE__", code).replace("__LANG__", lang)

    if platform == "windows":
        script = fill(_with_texts(_read("alanbix-pilote.ps1"), _powershell_texts(texts)))
        # cmd.exe wants Windows line ends
        return "Alanbix-Pilote.cmd", "\r\n".join((_read("windows-header.cmd") + script).splitlines()) + "\r\n"
    if platform == "linux":
        script = fill(_with_texts(_read("alanbix-pilote.py"), _python_texts(texts)))
        # a shell wants Unix line ends, whatever the checkout this server was built from
        return "Alanbix-Pilote.sh", "\n".join(script.splitlines()) + "\n"
    raise ValueError(platform)
