import numpy as np
import pytest
from PIL import Image

from wedding_album.analysis.duplicates import hamming, phash
from wedding_album.layout.crop import fit_crop


def _img(pixels: np.ndarray) -> Image.Image:
    return Image.fromarray(pixels, "RGB")


def _gradient_img() -> np.ndarray:
    yy, xx = np.mgrid[0:400, 0:600]
    return (((xx * 0.35 + yy * 0.25) % 256) + np.sin(xx / 20) * 40).astype(np.uint8)[..., None].repeat(3, axis=2)


def test_phash_near_duplicates_close_random_far():
    base = _gradient_img()
    near = base.copy()
    near[5:15, :, :] = 30
    rng = np.random.default_rng(7)
    other = rng.integers(0, 255, (400, 600, 3), dtype=np.uint8)
    h_base, h_near, h_other = phash(_img(base)), phash(_img(near)), phash(_img(other))
    assert hamming(h_base, h_near) <= 8
    assert hamming(h_base, h_other) > 8
    assert hamming(h_base, h_near) < hamming(h_base, h_other)


def test_phash_deterministic():
    rng = np.random.default_rng(1)
    img = _img(rng.integers(0, 255, (100, 100, 3), dtype=np.uint8))
    assert phash(img) == phash(img)
    assert len(phash(img)) == 16


def test_fit_crop_keeps_faces_inside():
    # portrait faces near top-centre; target very wide aspect
    faces = [(0.42, 0.10, 0.16, 0.20)]
    crop, keep = fit_crop(faces, 6000, 4000, aspect=16 / 9)
    x0, y0, x1, y1 = crop
    assert keep > 0.99
    # both faces fully inside crop
    fx, fy, fw, fh = faces[0]
    assert fx >= x0 and fy >= y0 and fx + fw <= x1 + 1e-6 and fy + fh <= y1 + 1e-6
    px_w = (x1 - x0) * 6000
    px_h = (y1 - y0) * 4000
    assert abs(px_w / px_h - 16 / 9) < 1e-2


def test_fit_crop_group_uses_union():
    faces = [(0.1, 0.2, 0.15, 0.18), (0.75, 0.25, 0.15, 0.18)]
    crop, keep = fit_crop(faces, 6000, 4000, aspect=3 / 2)
    assert keep > 0.99
    x0, y0, x1, y1 = crop
    for fx, fy, fw, fh in faces:
        assert fx >= x0 - 1e-6 and fy >= y0 - 1e-6
        assert fx + fw <= x1 + 1e-6 and fy + fh <= y1 + 1e-6


def test_fit_crop_impossible_aspect_degrades_gracefully():
    # faces at extreme edges cannot fit a square target without clipping
    faces = [(0.02, 0.02, 0.30, 0.30), (0.68, 0.68, 0.30, 0.30)]
    crop, keep = fit_crop(faces, 1000, 1000, aspect=1.0)
    assert 0.0 < keep <= 1.0
    assert all(0 <= v <= 1 for v in crop)
    x0, y0, x1, y1 = crop
    assert abs((x1 - x0) / (y1 - y0) - 1.0) < 1e-6


def test_fit_crop_no_faces_center():
    crop, keep = fit_crop([], 6000, 4000, aspect=1.0, focal=(0.5, 0.5))
    assert keep == 1.0
    x0, y0, x1, y1 = crop
    px_w = (x1 - x0) * 6000
    px_h = (y1 - y0) * 4000
    assert abs(px_w / px_h - 1.0) < 1e-3
    assert abs((x0 + x1) / 2 - 0.5) < 0.02
    assert abs((y0 + y1) / 2 - 0.5) < 0.02