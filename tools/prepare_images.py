#!/usr/bin/env python3
"""Crop and encode the portfolio images into src/assets.

Run locally when a source photo or screenshot changes. The originals stay
outside the repository; only the web-sized WebP files are committed.
Needs Pillow and the `cwebp` encoder.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "src" / "assets"
HOME = Path.home()
PHOTOS = HOME / "CorteqxFilmStudio/films/founder-film-01/assets/photos/working"
FILM = HOME / "CorteqxFilmStudio/films/attio-inspired/exports/corteqx-from-grid-to-growth-web.mp4"
DESKTOP = HOME / "Desktop"

# name: (source, crop box as fractions (left, top, right, bottom), widths)
PORTRAITS = {
    "portrait-standing": (PHOTOS / "image_camera_over_head.jpg", (0.0, 0.0, 1.0, 0.8337), (1600, 900)),
    "portrait-chair": (PHOTOS / "image_chair_reverse.jpg", (0.0, 0.07, 1.0, 0.9037), (1600, 900)),
    "portrait-armchair": (PHOTOS / "image_sitting_looking_camer.jpg", (0.0, 0.12, 1.0, 0.9537), (1600, 900)),
    "portrait-reading": (PHOTOS / "image_locked_in_reading.jpg", (0.0, 0.0, 1.0, 0.9375), (1600, 900)),
}
SCREENS = {
    "corteqx-discover": DESKTOP / "DiscoverCorteqx.png",
    "corteqx-policy": DESKTOP / "PolicyBudgetCorteqx.png",
    "corteqx-earnings": DESKTOP / "EarningsCalendarCorteqx.png",
}


def encode(image, target, quality):
    with tempfile.NamedTemporaryFile(suffix=".png") as temp:
        image.save(temp.name)
        subprocess.run(
            ["cwebp", "-quiet", "-q", str(quality), "-metadata", "none", temp.name, "-o", str(target)],
            check=True,
        )


def crop(image, box):
    width, height = image.size
    left, top, right, bottom = box
    return image.crop((round(left * width), round(top * height), round(right * width), round(bottom * height)))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (source, box, widths) in PORTRAITS.items():
        image = crop(ImageOps.exif_transpose(Image.open(source)).convert("RGB"), box)
        for index, width in enumerate(widths):
            resized = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
            suffix = "" if index == 0 else f"-{width}"
            encode(resized, OUT / f"{name}{suffix}.webp", 80)
    for name, source in SCREENS.items():
        image = Image.open(source).convert("RGB")
        image = image.resize((1800, round(image.height * 1800 / image.width)), Image.LANCZOS)
        encode(image, OUT / f"{name}.webp", 84)
    with tempfile.TemporaryDirectory() as directory:
        frame = Path(directory) / "frame.png"
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-ss", "72", "-i", str(FILM), "-frames:v", "1", str(frame)],
            check=True,
        )
        encode(Image.open(frame).convert("RGB"), OUT / "film-frame.webp", 84)
    for path in sorted(OUT.glob("*.webp")):
        print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    sys.exit(main())
