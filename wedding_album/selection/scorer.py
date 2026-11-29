from __future__ import annotations

from ..models import Photo, Scene
from ..util import clip


def compute_importance(rec: Photo, scene_bonus: dict, role_bonus: float) -> float:
    bonus = scene_bonus.get(rec.scene.value, scene_bonus.get(str(rec.scene), 0.02))
    q = rec.quality
    if rec.is_bride or rec.is_groom:
        q = min(1.0, q + role_bonus)
    return clip(q + bonus, 0.0, 1.0)


def mark_duplicates(records: list[Photo], dedupe_threshold: int = 8) -> list[Photo]:
    """Assigns duplicate_of for near-identical phashes, keeping the best-quality keeper."""
    from ..analysis.duplicates import hamming

    ordered = sorted(records, key=lambda r: r.quality, reverse=True)
    keepers: list[Photo] = []
    for rec in ordered:
        dup = next((k for k in keepers if rec.phash and k.phash and hamming(rec.phash, k.phash) <= dedupe_threshold), None)
        if dup is None:
            keepers.append(rec)
        else:
            rec.duplicate_of = dup.key
    return records


def select(records: list[Photo], cfg_data: dict) -> list[Photo]:
    scene_bonus = cfg_data.get("scene_bonus") or {}
    role_bonus = float(cfg_data.get("role_bonus", 0.1))
    for rec in records:
        rec.importance = compute_importance(rec, scene_bonus, role_bonus)
    mark_duplicates(records, int(cfg_data.get("dedupe_threshold", 8)))
    selected = [r for r in records if not r.duplicate_of]
    return selected