from __future__ import annotations

from pathlib import Path

from ..store import PREVIEWS_DIR, records_from, records_to_data, write_data
from ..util import load_photo_and_meta, stable_digest


def preview_path(project_dir: Path, key: str) -> Path:
    return project_dir / PREVIEWS_DIR / f"{stable_digest(key)}.jpg"


def build_previews(project_dir: Path, preview_max_side: int = 1280, quality: int = 85, rebuild: bool = False) -> dict:
    records = records_from(project_dir, "originals.json")
    if not records:
        raise RuntimeError("no originals — run `ingest` first")

    existing = records_from(project_dir, "analysis.json")
    info_by_key = {p.key: p for p in existing}

    made = 0
    for i, rec in enumerate(records, 1):
        dest = preview_path(project_dir, rec.key)
        prev_rec = info_by_key.get(rec.key)
        if not rebuild and dest.exists() and prev_rec and prev_rec.preview:
            rec.preview = prev_rec.preview
            rec.width = prev_rec.width
            rec.height = prev_rec.height
            rec.taken = prev_rec.taken
            continue
        try:
            img, w, h, taken = load_photo_and_meta(Path(rec.path), preview_max_side)
        except Exception as exc:
            print(f"  [warn] could not read {rec.path}: {exc}")
            continue
        rec.preview = str(dest)
        rec.width = w
        rec.height = h
        rec.taken = taken if taken is not None else (prev_rec.taken if prev_rec else None)
        dest.parent.mkdir(parents=True, exist_ok=True)
        img.save(dest, "JPEG", quality=quality)
        made += 1
        print(f"  preview {i}/{len(records)}  {rec.key}")

    originals = records_from(project_dir, "originals.json")
    have = {r.key: r for r in originals}
    for rec in records:
        if rec.key in have:
            have[rec.key].width = rec.width
            have[rec.key].height = rec.height
            have[rec.key].taken = rec.taken
            have[rec.key].preview = rec.preview
    if originals:
        write_data(project_dir, "originals.json", records_to_data(originals, {}))

    return records_to_data(records, {"preview_max_side": preview_max_side, "made": made})