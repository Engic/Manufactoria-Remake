#!/usr/bin/env python3
"""Generate packaging/manufactoria.icns for the macOS app bundle.

Run this on macOS (requires Pillow and the system `iconutil` command).
"""
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image


ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "core" / "assets" / "Backgrounds" / "Manufactoria-icon.png"
OUT = ROOT / "packaging" / "manufactoria.icns"
ICONSET = ROOT / "build" / "Manufactoria.iconset"


def main():
    if sys.platform != "darwin":
        raise SystemExit("make_icns.py must be run on macOS (iconutil is required)")

    img = Image.open(SRC).convert("RGBA")
    w, h = img.size
    side = max(w, h)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - w) // 2, (side - h) // 2))

    if ICONSET.exists():
        shutil.rmtree(ICONSET)
    ICONSET.mkdir(parents=True)

    for size in (16, 32, 128, 256, 512):
        canvas.resize((size, size), Image.LANCZOS).save(
            ICONSET / f"icon_{size}x{size}.png"
        )
        canvas.resize((size * 2, size * 2), Image.LANCZOS).save(
            ICONSET / f"icon_{size}x{size}@2x.png"
        )

    subprocess.run(
        ["iconutil", "-c", "icns", str(ICONSET), "-o", str(OUT)],
        check=True,
    )
    print(f"icns ok: {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()