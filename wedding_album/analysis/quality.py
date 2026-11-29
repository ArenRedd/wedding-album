from __future__ import annotations

import cv2
import numpy as np

from ..models import FaceBox
from ..util import cv2_bgr


def sharpness_variance(bgr: np.ndarray) -> float:
    gray = cv2_to_gray(bgr)
    if gray.size == 0:
        return 0.0
    lap = cv2_laplacian(gray)
    return float(lap.var())


def clip_fractions(bgr: np.ndarray) -> tuple[float, float]:
    gray = cv2_to_gray(bgr)
    if gray.size == 0:
        return 0.0, 0.0
    high = float(np.mean(gray >= 252))
    low = float(np.mean(gray <= 8))
    return high, low


def mean_saturation(bgr: np.ndarray) -> float:
    hsv = cv2_hsv(bgr)
    if hsv is None:
        return 0.0
    return float(np.mean(hsv[:, :, 1]) / 255.0)


def _gradient_energy_centroid(bgr: np.ndarray) -> tuple[float, float]:
    gray = cv2_to_gray(bgr)
    h, w = gray.shape
    gx = cv2_sobel(gray, 1, 0)
    gy = cv2_sobel(gray, 0, 1)
    mag = np.abs(gx.astype(np.float32)) + np.abs(gy.astype(np.float32))
    total = float(mag.sum())
    if total <= 0:
        return 0.5, 0.5
    yy, xx = np.mgrid[0:h, 0:w]
    cx = float((xx * mag).sum() / total / max(w, 1))
    cy = float((yy * mag).sum() / total / max(h, 1))
    return cx, cy


def composition_score(bgr: np.ndarray, faces: list[FaceBox]) -> float:
    h, w = bgr.shape[:2]
    if faces:
        fcxs = [f.x + f.w / 2 for f in faces]
        fcys = [f.y + f.h / 2 for f in faces]
        fx, fy = float(np.median(fcxs)), float(np.median(fcys))
    else:
        fx, fy = _gradient_energy_centroid(bgr)
    targets = [(1 / 3, 1 / 3), (2 / 3, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 2 / 3), (0.5, 0.5)]
    best_dist = min(((fx - tx) ** 2 + (fy - ty) ** 2) for tx, ty in targets)
    return float(1.0 - min(1.0, best_dist * 6.0))


def quality_metrics(pil_image) -> dict:
    bgr = cv2_bgr(pil_image)
    sharp = sharpness_variance(bgr)
    hi, lo = clip_fractions(bgr)
    sat = mean_saturation(bgr)
    comp = composition_score(bgr, [])
    return {
        "sharpness": sharp,
        "clipped_high": hi,
        "clipped_low": lo,
        "saturation": sat,
        "composition": comp,
    }


def cv2_to_gray(bgr: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)


def cv2_laplacian(gray: np.ndarray) -> np.ndarray:
    return cv2.Laplacian(gray, cv2.CV_64F)


def cv2_hsv(bgr: np.ndarray):
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)


def cv2_sobel(gray: np.ndarray, dx: int, dy: int) -> np.ndarray:
    return cv2.Sobel(gray, cv2.CV_64F, dx, dy, ksize=3)