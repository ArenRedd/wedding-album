from __future__ import annotations

import math
from pathlib import Path

from ..config import AlbumConfig
from ..models import Photo
from ..store import PLAN_FILE, write_data
from .crop import fit_crop
from .templates import Template, build_templates, pick_template_for


def _aspect(photo: Photo) -> float:
    return photo.width / max(photo.height, 1)


def _trim_template(template: Template, k: int) -> Template:
    """Drop the smallest-area slots so the template keeps exactly k slots."""
    if k >= len(template.slots):
        return template
    kept = sorted(template.slots, key=lambda s: (s.rect[2] * s.rect[3]), reverse=True)[:k]
    return Template(f"{template.name}_{k}", tuple(kept))


def _pick_templates(
    templates: list[Template],
    n_photos: int,
    cfg: AlbumConfig,
    forced_pages: int | None,
) -> tuple[list[Template], int]:
    min_slots = int(cfg.get("min_slots_per_spread", 2))
    max_slots = int(cfg.get("max_slots_per_spread", 6))
    n = n_photos

    if forced_pages is not None:
        pages = max(1, forced_pages)
        picked: list[Template] = []
        remaining = n
        for i in range(pages):
            is_last = i == pages - 1
            want = remaining if is_last else min(max_slots, max(1, round(remaining / max(1, pages - i))))
            t = pick_template_for(templates, want, min_slots, max_slots, is_last)
            picked.append(t)
            remaining -= len(t.slots)
        return picked, pages

    if n == 0:
        return [], 0

    target = min(max_slots, max(min_slots, round(4.2)))
    pages = max(1, round(n / target))
    picked = []
    idx = 0
    while idx < n:
        is_last_page = idx + target >= n or len(picked) == pages - 1
        remaining = n - idx
        want = remaining if is_last_page else min(max_slots, round(n / max(1, pages)))
        t = pick_template_for(templates, want, min_slots, max_slots, is_last_page)
        picked.append(t)
        idx += len(t.slots)
    return picked, len(picked)


def _slot_cost(photo: Photo, slot, big_slot: bool, role_bonus: float) -> float:
    aspect = _aspect(photo)
    slot_aspect = slot.rect[2] / max(slot.rect[3], 1)
    if aspect < 1.0 < slot_aspect:
        penalty = 2.0 + abs(math.log(slot_aspect / aspect + 1e-6))
    elif aspect > 1.0 > slot_aspect:
        penalty = 2.0 + abs(math.log(slot_aspect / aspect + 1e-6))
    else:
        penalty = min(slot_aspect / aspect, aspect / slot_aspect) * 0.5
    cost = penalty
    if big_slot and (photo.is_bride or photo.is_groom):
        cost -= role_bonus
    return cost


def build_plan(
    project_dir: Path,
    photos: list[Photo],
    cfg: AlbumConfig,
    forced_pages: int | None = None,
) -> dict:
    W, H = cfg.canvas_size()
    gap_px = cfg.gap_px()
    margin_px = cfg.margin_px()
    spine_half = cfg.spine_half_px()
    min_slots = int(cfg.get("min_slots_per_spread", 2))
    max_slots = int(cfg.get("max_slots_per_spread", 6))

    photos = sorted(photos, key=lambda p: p.seq if p.seq >= 0 else 10**9)
    if not photos:
        raise RuntimeError("no selected photos to layout — run `select` and check selection")

    templates = build_templates(W, H, gap_px, margin_px, spine_half)
    picked, _ = _pick_templates(templates, len(photos), cfg, forced_pages)

    capacity = sum(t.capacity for t in picked)
    if capacity < len(photos):
        keep_n = capacity
        photos = sorted(photos, key=lambda p: p.importance, reverse=True)[:keep_n]
        photos.sort(key=lambda p: p.seq)

    assigned: list[Photo] = []
    pool = list(photos)

    spreads = []

    for pidx, template in enumerate(picked):
        if len(template.slots) > len(pool):
            template = _trim_template(template, len(pool))
        k = len(template.slots)
        slots = template.slots
        batch = list(pool[:k])
        del pool[:k]
        batch.sort(key=lambda p: p.importance, reverse=True)

        slot_areas = sorted(range(k), key=lambda i: slots[i].rect[2] * slots[i].rect[3], reverse=True)
        unassigned = {p.key: p for p in batch}
        slot_photo: dict[int, str] = {}
        for si in slot_areas:
            if not unassigned:
                break
            big = si == slot_areas[0]
            best_key = min(unassigned, key=lambda key: _slot_cost(unassigned[key], slots[si], big, 0.15))
            slot_photo[si] = best_key
            del unassigned[best_key]

        slot_entries = []
        for si, slot in enumerate(slots):
            key = slot_photo.get(si)
            if key is None:
                continue
            photo = next(p for p in batch if p.key == key)
            crop, keep = fit_crop(
                [(f.x, f.y, f.w, f.h) for f in photo.faces],
                photo.width,
                photo.height,
                slot.rect[2] / max(slot.rect[3], 1),
                focal=(0.5, float(cfg.get("fit_focal_y", 0.42))),
                pad=float(cfg.get("fit_pad", 0.06)),
                min_keep=float(cfg.get("crop_min_keep", 0.7)),
            )
            slot_entries.append(
                {
                    "photo": photo.key,
                    "source": photo.path,
                    "width": photo.width,
                    "height": photo.height,
                    "scene": photo.scene.value,
                    "bride": photo.is_bride,
                    "groom": photo.is_groom,
                    "rect": list(slot.rect),
                    "crop": [round(v, 5) for v in crop],
                    "face_keep": round(keep, 4),
                }
            )
            assigned.append(photo)

        spreads.append({"index": pidx, "template": template.name, "slots": slot_entries})

    plan = {
        "meta": {
            "format": cfg.get("format"),
            "dpi": cfg.get("dpi"),
            "canvas": [W, H],
            "pages": len(spreads),
            "photos_placed": len(assigned),
            "photos_total": len(photos),
            "unused": [p.key for p in pool],
        },
        "spreads": spreads,
    }
    write_data(project_dir, PLAN_FILE, plan)
    return plan