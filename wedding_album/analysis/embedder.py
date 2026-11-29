from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from ..models import FaceBox, Photo, Scene
from ..util import cv2_bgr

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SFACE_PATH = _DATA_DIR / "face_recognition_sface_2021dec.onnx"


class FaceEmbedder:
    def __init__(self, model_path: Path = SFACE_PATH) -> None:
        self._model: cv2.FaceRecognizerSF | None = None
        self._ok = model_path.is_file()
        self._model_path = model_path

    def available(self) -> bool:
        return self._ok

    def embed(self, pil_image, face: FaceBox) -> np.ndarray | None:
        bgr = cv2_bgr(pil_image)
        h, w = bgr.shape[:2]
        d = np.array(
            [[face.x * w, face.y * h, face.w * w, face.h * h, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]],
            dtype=np.float32,
        )
        try:
            aligned = self._model.alignCrop(bgr, d)
            feat = np.asarray(self._model.feature(aligned), dtype=np.float32).reshape(-1)
            norm = float(np.linalg.norm(feat))
            if norm == 0:
                return None
            return (feat / norm).astype(np.float32)
        except Exception:
            return None

    def _ensure(self) -> bool:
        if not self._ok:
            return False
        if self._model is None:
            self._model = cv2.FaceRecognizerSF_create(str(self._model_path), "")
        return True


def cluster_faces(records: list[Photo], similarity_min: float = 0.30) -> tuple[list[Photo], dict[int, list[str]]]:
    """Assigns cluster ids to every detected face via SFace embeddings.

    Returns (records with .faces[].cluster set, {cluster_id: [photo_keys]}).
    """
    if not any(r.faces for r in records):
        return records, {}
    embedder = FaceEmbedder()
    if not embedder._ensure():
        for rec in records:
            for f in rec.faces:
                f.cluster = 0
        return records, {}

    clusters: list[tuple[np.ndarray, int]] = []  # (embedding, count)
    cluster_keys: dict[int, list[str]] = {}
    next_cluster = 0

    for rec in records:
        if not rec.faces:
            continue
        try:
            pil = pil_from_path(Path(rec.preview)) if rec.preview else None
        except Exception:
            pil = None
        if pil is None:
            continue
        for f in rec.faces:
            emb = embedder.embed(pil, f)
            if emb is None:
                f.cluster = -1
                continue
            best = -1
            best_sim = -1.0
            for i, (e, _cnt) in enumerate(clusters):
                sim = float(np.dot(e, emb))
                if sim > best_sim:
                    best_sim = sim
                    best = i
            if best >= 0 and best_sim >= similarity_min:
                emb_m, cnt = clusters[best]
                clusters[best] = (
                    (emb_m * cnt + emb) / (cnt + 1),
                    cnt + 1,
                )
                f.cluster = best
                cluster_keys.setdefault(best, []).append(rec.key)
            else:
                clusters.append((emb, 1))
                f.cluster = next_cluster
                cluster_keys[next_cluster] = [rec.key]
                next_cluster += 1
    return records, cluster_keys


def pil_from_path(path: Path):
    from PIL import Image

    return Image.open(path).convert("RGB")


def assign_identities(
    records: list[Photo],
    cluster_keys: dict[int, list[str]],
    bride_keys: list[str],
    groom_keys: list[str],
    auto: bool = True,
) -> tuple[int | None, int | None]:
    bride_cluster = _cluster_for_keys(records, cluster_keys, bride_keys)
    groom_cluster = _cluster_for_keys(records, cluster_keys, groom_keys)

    if bride_cluster is None and auto:
        bride_cluster, groom_cluster = _auto_top_two(records, cluster_keys)

    for rec in records:
        rec.is_bride = any(f.cluster == bride_cluster for f in rec.faces) if bride_cluster is not None else False
        rec.is_groom = any(f.cluster == groom_cluster for f in rec.faces) if groom_cluster is not None else False
    return bride_cluster, groom_cluster


def _cluster_for_keys(
    records: list[Photo],
    cluster_keys: dict[int, list[str]],
    keys: list[str],
) -> int | None:
    if not keys:
        return None
    votes: dict[int, int] = {}
    for rec in records:
        if rec.key in keys:
            for f in rec.faces:
                if f.cluster >= 0:
                    votes[f.cluster] = votes.get(f.cluster, 0) + 1
    if not votes:
        return None
    return max(votes, key=votes.get)


def _auto_top_two(records: list[Photo], cluster_keys: dict[int, list[str]]) -> tuple[int | None, int | None]:
    facey = {Scene.PORTRAIT, Scene.CANDID, Scene.COUPLE, Scene.CEREMONY}
    counts: list[tuple[int, int]] = []
    for cid, keys in cluster_keys.items():
        per_key = set(keys)
        photos = [r for r in records if r.key in per_key and r.scene in facey]
        n = len(photos)
        if n >= 2:
            counts.append((n, cid))
    counts.sort(reverse=True)
    if not counts:
        return None, None
    top = counts[0][1]
    second = counts[1][1] if len(counts) > 1 else None
    if second is not None:
        return top, second
    return top, None