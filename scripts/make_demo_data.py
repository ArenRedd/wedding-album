#!/usr/bin/env python3
"""Generate a synthetic wedding shoot for exercising the album pipeline.

Creates ~80 photos across 7 event folders with varied composition, orientation,
colour palettes, quality issues and near-duplicates. The images are *not* real
photographs: they are textured colour blocks sized like camera outputs, so the
pipeline's face/scene logic and print rendering can still be exercised end to end.
"""

from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

EVENTS = [
    ("1_Engagement", "#D4A96A", 12),
    ("2_Mehendi", "#7FA65A", 12),
    ("3_Haldi", "#E0B94A", 12),
    ("4_Baraat", "#B04A3A", 12),
    ("5_Ceremony", "#8A3B5B", 14),
    ("6_Pheras", "#D2653A", 10),
    ("7_Reception", "#2E5A7A", 12),
]


def _base_canvas(rng: random.Random, palette_pair: tuple[str, str]) -> Image.Image:
    w, h = rng.choice([(6000, 4000), (4000, 6000), (6000, 6000), (8000, 4000)])
    top = tuple(int(palette_pair[0][i : i + 2], 16) for i in (1, 3, 5))
    bot = tuple(int(palette_pair[1][i : i + 2], 16) for i in (1, 3, 5))
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    for y in range(h):
        t = y / h
        arr[y, :] = [int(top[i] * (1 - t) + bot[i] * t) for i in range(3)]
    img = Image.fromarray(arr, "RGB")
    draw = ImageDraw.Draw(img)

    # soft vignette-ish blobs as "lighting"
    for _ in range(rng.randint(4, 9)):
        cx, cy = rng.randint(0, w), rng.randint(0, h)
        r = rng.randint(w // 6, w // 2)
        color = tuple(
            min(255, max(0, abs(int(top[i] + rng.gauss(0, 40))))) for i in range(3)
        )
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    img = img.filter(ImageFilter.GaussianBlur(radius=rng.uniform(3, 12)))
    return img


def _randint_safe(rng: random.Random, lo: int, hi: int) -> int:
    return rng.randint(lo, max(lo, hi))


def _add_shapes(img: Image.Image, rng: random.Random, kind: str) -> Image.Image:
    draw = ImageDraw.Draw(img)
    w, h = img.size
    if kind == "portrait" or kind == "couple":
        # one or two large rounded "heads" (fake faces; not real, Haarfaces won't match)
        for _ in range(1 if kind == "portrait" else 2):
            fw = rng.randint(int(w * 0.20), int(w * 0.42))
            fh = int(fw * rng.uniform(1.1, 1.3))
            fx = rng.randint(int(w * 0.05), w - fw - int(w * 0.05))
            fy = _randint_safe(rng, int(h * 0.08), h - fh - int(h * 0.08))
            color = tuple(min(255, max(0, int(c + rng.gauss(0, 25)))) for c in (180, 120, 90))
            draw.rounded_rectangle([fx, fy, fx + fw, fy + fh], radius=fw // 3, fill=color)
    elif kind == "group":
        for _ in range(rng.randint(5, 9)):
            fw = rng.randint(int(w * 0.06), int(w * 0.14))
            fh = int(fw * 1.2)
            fx = rng.randint(int(w * 0.05), w - fw - int(w * 0.05))
            fy = _randint_safe(rng, int(h * 0.1), h - fh - int(h * 0.1))
            color = tuple(min(255, max(0, int(c + rng.gauss(0, 30)))) for c in (170, 130, 100))
            draw.rounded_rectangle([fx, fy, fx + fw, fy + fh], radius=fw // 3, fill=color)
    elif kind == "ceremony":
        for _ in range(rng.randint(3, 5)):
            fw = rng.randint(int(w * 0.10), int(w * 0.18))
            fh = int(fw * 1.2)
            fx = rng.randint(int(w * 0.2), w - fw - int(w * 0.2))
            fy = _randint_safe(rng, int(h * 0.2), h - fh - int(h * 0.2))
            color = tuple(min(255, max(0, int(c + rng.gauss(0, 25)))) for c in (200, 150, 120))
            draw.rounded_rectangle([fx, fy, fx + fw, fy + fh], radius=fw // 3, fill=color)
    # decorative shapes / bokeh for detail shots
    if kind in ("detail", "detail2"):
        for _ in range(rng.randint(12, 30)):
            r = rng.randint(6, 40)
            x, y = rng.randint(0, w), rng.randint(0, h)
            draw.ellipse([x - r, y - r, x + r, y + r], outline=rng.choice(["#FFD700", "#C8A24B"]), width=2)
    return img


def _simulate_quality(img: Image.Image, rng: random.Random) -> Image.Image:
    roll = rng.random()
    if roll < 0.10:
        img = img.filter(ImageFilter.GaussianBlur(radius=rng.uniform(4, 9)))  # out of focus
    elif roll < 0.16:
        img = ImageEnhance.Brightness(img).enhance(rng.uniform(1.5, 1.8))  # overexposed
    elif roll < 0.22:
        img = ImageEnhance.Brightness(img).enhance(rng.uniform(0.4, 0.55))  # underexposed
    return img


def _duplicate_variant(img: Image.Image, rng: random.Random) -> Image.Image:
    shift = rng.randint(-30, 30)
    return img.rotate(rng.uniform(-0.8, 0.8), resample=Image.BICUBIC, translate=(shift, shift // 2))


def generate(out_dir: Path, seed: int = 42, max_photos: int | None = None) -> Path:
    rng = random.Random(seed)
    start = datetime(2026, 2, 14, 9, 0, 0)
    idx = 0
    total = 0
    for folder, palette, count in EVENTS:
        if max_photos is not None and total >= max_photos:
            break
        folder_dir = out_dir / folder
        folder_dir.mkdir(parents=True, exist_ok=True)
        base_palette = (palette, _shift(palette, rng))
        for i in range(count):
            if max_photos is not None and total >= max_photos:
                break
            idx += 1
            total += 1
            taken = start + timedelta(hours=idx)
            kind_roll = rng.random()
            if kind_roll < 0.25:
                kind = "portrait"
            elif kind_roll < 0.35:
                kind = "couple"
            elif kind_roll < 0.55:
                kind = "group"
            elif kind_roll < 0.80:
                kind = "ceremony"
            elif kind_roll < 0.95:
                kind = "detail"
            else:
                kind = "detail"

            img = _base_canvas(rng, base_palette)
            img = _add_shapes(img, rng, kind)
            img = _simulate_quality(img, rng)
            name = f"IMG_{idx:04d}.jpg"
            img.save(folder_dir / name, "JPEG", quality=rng.randint(82, 96))
            _write_exif(folder_dir / name, taken)

            make_duplicate = idx % 7 == 0
            if make_duplicate:
                dup = _duplicate_variant(img, rng)

            img.close()

            if make_duplicate:
                dname = f"IMG_{idx:04d}_burst.jpg"
                dup.save(folder_dir / dname, "JPEG", quality=92)
                _write_exif(folder_dir / dname, taken + timedelta(minutes=1))
                dup.close()
                total += 1
                idx += 1

    return out_dir


def _shift(hex_color: str, rng: random.Random) -> str:
    rgb = tuple(int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    shifted = tuple(min(255, max(0, int(c + rng.randint(-40, 40)))) for c in rgb)
    return "#%02x%02x%02x" % shifted


def _write_exif(path: Path, taken: datetime) -> None:
    from PIL.ExifTags import TAGS

    img = Image.open(path)
    exif = img.getexif()
    exif[36867] = taken.strftime("%Y:%m:%d %H:%M:%S")
    exif[306] = taken.strftime("%Y:%m:%d %H:%M:%S")
    img.save(path, "JPEG", exif=exif, quality=92)
    img.close()


def main() -> None:
    ap = argparse.ArgumentParser(description="generate a synthetic wedding photo set for testing")
    ap.add_argument("out", nargs="?", default="demo-source")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    out = generate(Path(args.out), seed=args.seed)
    n = sum(1 for _ in out.rglob("*.jpg"))
    print(f"demo set written to {out} ({n} photos)")


if __name__ == "__main__":
    main()