"""Finish the rendered boards: add the shared <head>, share the heavy parts.

dbt Charts writes each page to stand alone, with its fonts (Inter twice) and
its script inlined. That is about 760KB repeated on every board, so moving
between boards downloaded all of it again. This writes each one once under
_assets/ and points the pages at it. The first board fetches them, and every
board after that is only its own drawing.

Fonts keep fixed names, because the live boards (api/index.py) point at the
same files. The script is named by its hash, so a new version of dbt Charts
is a new file and dashboard/vercel.json can cache it for good.

Usage: python scripts/finish_charts.py dist/charts
"""

from __future__ import annotations

import base64
import hashlib
import re
import sys
from pathlib import Path

HEAD = Path(__file__).with_name("charts-head.html")
# Where the pages are served, which is not where they are written.
PUBLIC = "/charts/_assets"

# The file each family is served as: the names dbt Charts' own server uses.
# A family missing from here stays inlined, which is heavier but not broken.
FONT_FILES = {
    "Inter Variable": "InterVariable.woff2",
    "Inter": "InterVariable.woff2",
    "Noto Emoji": "NotoEmoji-Regular.woff2",
    "Source Code Pro": "SourceCodePro-Regular.woff2",
    "Source Serif 4": "SourceSerif4Variable.woff2",
}
FONT_FACE = re.compile(
    r"(@font-face\s*\{\s*font-family:\s*'([^']+)';(?:(?!\}|src:).)*src:\s*url\(')"
    r"data:font/woff2;base64,([A-Za-z0-9+/=]+)(')",
    re.DOTALL,
)
SCRIPT = re.compile(r"<script>(.*?)</script>", re.DOTALL)
# Smaller scripts carry a page's own data, and are not worth a request.
SCRIPT_MIN = 50_000


def finish(html: str, head: str, assets: dict[str, bytes]) -> str:
    """One page, lightened. Files it needs are added to `assets`."""

    def font(match: re.Match[str]) -> str:
        name = FONT_FILES.get(match[2])
        data = base64.b64decode(match[3])
        # Two different fonts must never share a name.
        if name is None or assets.setdefault(name, data) != data:
            return match[0]
        return f"{match[1]}{PUBLIC}/{name}{match[4]}"

    def script(match: re.Match[str]) -> str:
        data = match[1].encode("utf-8")
        if len(data) < SCRIPT_MIN:
            return match[0]
        name = f"board-{hashlib.sha256(data).hexdigest()[:12]}.js"
        assets[name] = data
        return f'<script src="{PUBLIC}/{name}"></script>'

    html = SCRIPT.sub(script, FONT_FACE.sub(font, html))
    if 'id="team-logos"' not in html:
        html = html.replace("</head>", head + "</head>", 1)
    return html


def main(out: Path) -> None:
    head = HEAD.read_text(encoding="utf-8")
    assets: dict[str, bytes] = {}
    for page in out.rglob("index.html"):
        page.write_text(
            finish(page.read_text(encoding="utf-8"), head, assets), encoding="utf-8"
        )
    (out / "_assets").mkdir(exist_ok=True)
    for name, data in assets.items():
        (out / "_assets" / name).write_bytes(data)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "dist/charts"))
