from __future__ import annotations

from ..util import clip, bounds_from_faces


def fit_crop(
    faces_norm: list[tuple[float, float, float, float]],
    W: int,
    H: int,
    aspect: float,
    focal: tuple[float, float] = (0.5, 0.42),
    pad: float = 0.06,
    min_keep: float = 0.7,
) -> tuple[tuple[float, float, float, float], float]:
    """Compute a normalized source crop (x0, y0, x1, y1) that covers a target slot
    with the given aspect while keeping every detected face inside (as much as
    possible). Returns (crop, face_keep) where face_keep is the fraction of total
    face area retained inside the crop.

    faces_norm: list of (x, y, w, h) in normalized image coordinates.
    W, H: original image pixel dimensions.
    """
    if aspect <= 0:
        aspect = W / H
    if not faces_norm:
        return _center_crop(W, H, aspect, focal), 1.0

    pad_boxes = [(clip(x - pad * w, 0, 1), clip(y - pad * h, 0, 1), clip(w * (1 + 2 * pad), 0, 1), clip(h * (1 + 2 * pad), 0, 1)) for (x, y, w, h) in faces_norm]
    bx, by, bw, bh = bounds_from_faces(pad_boxes)
    bx0, by0 = bx * W, by * H
    bw_px, bh_px = bw * W, bh * H

    cw = max(bw_px, bh_px * aspect)
    ch = max(bh_px, cw / aspect)
    cw = min(cw, W)
    ch = min(ch, H)

    face_cx = (bx0 + bw_px / 2) / W
    face_cy = (by0 + bh_px / 2) / H

    x = face_cx - cw / (2 * W)
    y = face_cy - ch / (2 * H)
    x = clip(x, 0, max(0.0, 1 - cw / W))
    y = clip(y, 0, max(0.0, 1 - ch / H))

    crop = (x, y, min(1.0, x + cw / W), min(1.0, y + ch / H))

    keep = _face_keep(faces_norm, crop)
    return crop, keep


def _center_crop(W: int, H: int, aspect: float, focal: tuple[float, float]) -> tuple[float, float, float, float]:
    cw = min(W, H * aspect)
    ch = cw / aspect
    ch = min(H, ch)
    cw = ch * aspect
    fx, fy = focal
    x = fx - cw / (2 * W)
    y = fy - ch / (2 * H)
    x = clip(x, 0, max(0.0, 1 - cw / W))
    y = clip(y, 0, max(0.0, 1 - ch / H))
    return (x, y, min(1.0, x + cw / W), min(1.0, y + ch / H))


def _face_keep(faces_norm: list[tuple[float, float, float, float]], crop) -> float:
    x0, y0, x1, y1 = crop
    total_area = 0.0
    kept_area = 0.0
    for fx, fy, fw, fh in faces_norm:
        total_area += fw * fh
        ox0 = max(fx, x0)
        oy0 = max(fy, y0)
        ox1 = min(fx + fw, x1)
        oy1 = min(fy + fh, y1)
        if ox1 > ox0 and oy1 > oy0:
            kept_area += (ox1 - ox0) * (oy1 - oy0)
    if total_area <= 0:
        return 1.0
    return kept_area / total_area


def crop_to_pixels(crop: tuple[float, float, float, float], W: int, H: int) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = crop
    return (round(x0 * W), round(y0 * H), round(x1 * W), round(y1 * H))