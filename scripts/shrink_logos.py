"""Redraw the mirrored team logos at 96px.

The importers drew every logo into a 256px square, but the largest place one
appears is the 44px crest on a team page, so 96px covers that at double pixel
density. Every byte here is sent from Vercel's CDN on a page view, and the
rankings and season boards draw a logo for every team.

Run from the repository root. It rewrites dashboard/static/logos/*.png in
place and updates each manifest entry's byte count and hash. Safe to run
twice: a logo already at the target size is left alone.
"""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

from PIL import Image

SIZE = 96
LOGOS = Path("dashboard/static/logos")


def main() -> None:
    manifest_path = LOGOS / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    before = after = 0
    for entry in manifest.values():
        path = LOGOS / Path(entry["path"]).name
        raw = path.read_bytes()
        before += len(raw)
        image = Image.open(io.BytesIO(raw))
        if image.size != (SIZE, SIZE):
            image = image.convert("RGBA").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
            image = image.quantize(256, method=Image.Quantize.FASTOCTREE)
            out = io.BytesIO()
            image.save(out, format="PNG", optimize=True)
            raw = out.getvalue()
            path.write_bytes(raw)
        entry["bytes"] = len(raw)
        entry["sha256"] = hashlib.sha256(raw).hexdigest()
        after += len(raw)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{len(manifest)} logos: {before / 1024:.0f} KB -> {after / 1024:.0f} KB")


if __name__ == "__main__":
    main()
