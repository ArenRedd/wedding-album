from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None

RAW_EXTS = {".cr3", ".cr2", ".nef", ".nrw", ".arw", ".dng", ".raf", ".rw2", ".orf", ".pef", ".srw"}
JPEG_EXTS = {".jpg", ".jpeg"}
TIFF_EXTS = {".tif", ".tiff"}
SUPPORTED_EXTS = RAW_EXTS | JPEG_EXTS | TIFF_EXTS

_EXIF_DATE = 306
_EXIF_DT_ORIGINAL = 36867  # 0x9003


def natural_key(s: str) -> list:
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def atomic_write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    tmp.replace(path)


def read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def stable_digest(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def parse_exif_datetime(taken_str: str) -> float | None:
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d %H:%M", "%Y-%m-%d %H:%M"):
        try:
            import datetime

            return datetime.datetime.strptime(taken_str.strip(), fmt).timestamp()
        except ValueError:
            continue
    return None


def _taken_from_exif(img: Image.Image) -> float | None:
    try:
        exif = img.getexif()
        for tag in (_EXIF_DT_ORIGINAL, _EXIF_DATE):
            val = exif.get(tag)
            if val:
                t = parse_exif_datetime(str(val))
                if t is not None:
                    return t
        info = getattr(img, "info", {}) or {}
        if "DateTimeOriginal" in info:
            t = parse_exif_datetime(str(info["DateTimeOriginal"]))
            if t is not None:
                return t
    except Exception:
        pass
    return None


def _decode_raw(path: Path, target_max: int | None = None) -> Image.Image:
    try:
        import rawpy

        with rawpy.imread(str(path)) as raw:
            arr = raw.postprocess(
                output_bps=8, use_camera_wb=True, no_auto_bright=False, output_color=rawpy.ColorSpace.sRGB
            )
        img = Image.fromarray(arr)
        return _downscale(img, target_max)
    except Exception:
        pass

    img = _decode_raw_tool(path, "darktable-cli", ["--width", "3200"])
    if img is None:
        img = _decode_raw_tool(path, "dcraw", ["-w", "-T"])
    if img is None:
        raise RuntimeError(f"no RAW decoder available for {path.name} (tried rawpy, darktable-cli, dcraw)")
    return _downscale(img, target_max)


def _decode_raw_tool(path: Path, tool: str, extra: list[str]) -> Image.Image | None:
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.tiff"
            cmd = [tool, *extra, "-o", str(out), str(path)]
            proc = subprocess.run(cmd, capture_output=True, timeout=300)
            if proc.returncode != 0 or not out.exists():
                return None
            return Image.open(out).convert("RGB")
    except (OSError, subprocess.SubprocessError):
        return None


def _downscale(img: Image.Image, target_max: int | None) -> Image.Image:
    if target_max is None:
        return img
    w, h = img.size
    longest = max(w, h)
    if longest <= target_max:
        return img
    scale = target_max / longest
    return img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)


def decode_image(path: Path, target_max: int | None = None) -> Image.Image:
    ext = path.suffix.lower()
    if ext in RAW_EXTS:
        img = _decode_raw(path, target_max)
    else:
        img = Image.open(path)
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = _downscale(img, target_max)
    return img


def load_photo_and_meta(path: Path, target_max: int | None = None) -> tuple[Image.Image, int, int, float | None]:
    img = decode_image(path, target_max)
    taken = _taken_from_exif(img)
    return img, img.size[0], img.size[1], taken


def cv2_bgr(pil_img: Image.Image) -> np.ndarray:
    arr = np.asarray(pil_img.convert("RGB"))
    return arr[:, :, ::-1].copy()  # BGR for opencv


def bounds_from_faces(faces_norm: list[tuple[float, float, float, float]]) -> tuple[float, float, float, float]:
    xs = [f[0] for f in faces_norm] + [f[0] + f[2] for f in faces_norm]
    ys = [f[1] for f in faces_norm] + [f[1] + f[3] for f in faces_norm]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def which_exe(names: list[str]) -> str | None:
    for n in names:
        for p in os.environ.get("PATH", "").split(os.pathsep):
            cand = Path(p) / n
            if cand.is_file() and os.access(cand, os.X_OK):
                return n
    return None