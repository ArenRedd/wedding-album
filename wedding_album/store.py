from __future__ import annotations

from pathlib import Path

from .models import Photo
from .util import atomic_write_json, read_json

ORIGINALS_FILE = "originals.json"
ANALYSIS_FILE = "analysis.json"
SELECTED_FILE = "selected.json"
PLAN_FILE = "plan.json"
MANIFEST_FILE = "manifest.json"

ALBUM_DIR = "album"
PREVIEWS_DIR = "previews"
REVIEW_DIR = "album/review"


def data_file(project_dir: Path, name: str) -> Path:
    return project_dir / name


def read_data(project_dir: Path, name: str) -> dict | None:
    return read_json(data_file(project_dir, name))


def write_data(project_dir: Path, name: str, data) -> None:
    atomic_write_json(data_file(project_dir, name), data)


def records_from(project_dir: Path, name: str, order_keys: list[str] | None = None) -> list[Photo]:
    data = read_data(project_dir, name)
    if not data:
        return []
    photos = [Photo.from_dict(d) for d in data.get("photos", [])]
    if order_keys is not None:
        key_index = {k: i for i, k in enumerate(order_keys)}
        photos.sort(key=lambda p: key_index.get(p.key, 10**9))
    return photos


def records_to_data(photos: list[Photo], meta: dict | None = None) -> dict:
    return {"meta": meta or {}, "photos": [p.to_dict() for p in photos]}