from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from ..models import FaceBox
from ..util import cv2_bgr

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
YUNET_PATH = _DATA_DIR / "face_detection_yunet_2023mar.onnx"
HAAR_PATH = _DATA_DIR / "haarcascade_frontalface_default.xml"


class YuNetDetector:
    """Face detection via opencv_zoo YuNet ONNX model."""

    def __init__(self, score_threshold: float = 0.6) -> None:
        self.score_threshold = score_threshold
        self._detector = None
        self._size: tuple[int, int] | None = None

    def _ensure(self, w: int, h: int) -> None:
        size = (w, h)
        if self._detector is None or size != self._size:
            self._detector = cv2.FaceDetectorYN.create(
                str(YUNET_PATH), "", size, self.score_threshold, 0.3, 5000
            )
            self._detector.setInputSize(size)
            self._size = size

    def available(self) -> bool:
        return YUNET_PATH.is_file()

    def detect(self, bgr: np.ndarray) -> list[FaceBox]:
        h, w = bgr.shape[:2]
        self._ensure(w, h)
        _, dets = self._detector.detect(bgr)
        out: list[FaceBox] = []
        if dets is None:
            return out
        for d in dets:
            x, y, bw, bh = d[0], d[1], d[2], d[3]
            conf = float(d[-1])
            fx = max(0.0, x) / max(w, 1)
            fy = max(0.0, y) / max(h, 1)
            out.append(
                FaceBox(
                    x=fx,
                    y=fy,
                    w=min(1.0, bw / max(w, 1)),
                    h=min(1.0, bh / max(h, 1)),
                    conf=conf,
                )
            )
        return out


class HaarDetector:
    def __init__(self, min_size_frac: float = 0.02) -> None:
        self._cascade = None
        self.min_size_frac = min_size_frac

    def available(self) -> bool:
        return HAAR_PATH.is_file()

    def detect(self, bgr: np.ndarray) -> list[FaceBox]:
        if self._cascade is None:
            self._cascade = cv2.CascadeClassifier(str(HAAR_PATH))
        h, w = bgr.shape[:2]
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        faces = self._cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(int(w * 0.01),) * 2)
        return [
            FaceBox(
                x=max(0.0, float(x)) / max(w, 1),
                y=max(0.0, float(y)) / max(h, 1),
                w=float(fw) / max(w, 1),
                h=float(fh) / max(h, 1),
                conf=float(1.0),
            )
            for (x, y, fw, fh) in (faces if faces is not None else [])
        ]


def make_detector(min_face_conf: float = 0.6) -> YuNetDetector | HaarDetector | None:
    yunet = YuNetDetector(score_threshold=min_face_conf)
    if yunet.available():
        return yunet
    haar = HaarDetector()
    if haar.available():
        return haar
    return None


def detect_faces_for_images(pil_images: list, min_face_conf: float = 0.6, workers: int = 4) -> list[list[FaceBox]]:
    detector = make_detector(min_face_conf)
    if detector is None:
        return [[] for _ in pil_images]

    def one(img):
        try:
            return detector.detect(cv2_bgr(img))
        except Exception:
            return []

    batches = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(one, pil_images):
            batches.append(result)
    return batches