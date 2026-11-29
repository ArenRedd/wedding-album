from __future__ import annotations

from ..models import FaceBox, Scene


def classify_scene(faces: list[FaceBox], n_faces: int, sharpness: float, saturation: float) -> Scene:
    """Heuristic scene classification using face layout and image stats."""
    if n_faces == 0:
        if saturation < 0.12:
            return Scene.LANDSCAPE
        if sharpness > 900:
            return Scene.DETAIL
        return Scene.UNKNOWN

    face_area = 0.0
    face_sizes = []
    for f in faces:
        face_area += f.w * f.h
        face_sizes.append(max(f.w, f.h))
    largest = max(face_sizes)

    if n_faces == 1:
        if largest >= 0.18:
            return Scene.PORTRAIT
        if largest >= 0.08:
            return Scene.CANDID
        return Scene.CANDID

    if n_faces == 2:
        fx, fy = faces[0].x, faces[0].y
        gx, gy = faces[1].x, faces[1].y
        overlap = abs(fx - gx) < 0.25 and abs(fy - gy) < 0.25
        same_size = abs(faces[0].w - faces[1].w) < 0.08
        if overlap and same_size:
            return Scene.COUPLE
        return Scene.CEREMONY

    if n_faces <= 8:
        centers_x = [f.x + f.w / 2 for f in faces]
        spread = max(centers_x) - min(centers_x)
        if spread < 0.35:
            return Scene.CEREMONY
        return Scene.GROUP

    return Scene.GROUP


def people_count(faces: list[FaceBox], scene: Scene) -> int:
    n = len(faces)
    if n > 0:
        return n
    if scene in (Scene.PORTRAIT,):
        return 1
    return 0