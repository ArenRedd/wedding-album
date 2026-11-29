from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

DEFAULT_CONFIG: dict = {
    "name": "Wedding Album",
    "format": "12x36",
    "dpi": 300,
    "pages": "auto",
    "background": "ivory",
    "gap_mm": 2.0,
    "margin_mm": 0.0,
    "spine_mm": 8.0,
    "footer": True,
    "footer_pages": True,
    "rounded_corners_px": 0,
    "min_slots_per_spread": 2,
    "max_slots_per_spread": 6,
    "order": "events",
    "preview_max_side": 1280,
    "preview_quality": 85,
    "analyzer": "heuristic",
    "dedupe_threshold": 8,
    "cluster_cosine_min": 0.30,
    "min_face_conf": 0.6,
    "fit_pad": 0.06,
    "fit_focal_y": 0.42,
    "crop_min_keep": 0.70,
    "bride_keys": [],
    "groom_keys": [],
    "auto_identify": True,
    "scene_bonus": {
        "portrait": 0.10,
        "couple": 0.12,
        "group": 0.03,
        "ceremony": 0.10,
        "candid": 0.06,
        "detail": 0.00,
        "landscape": 0.01,
        "unknown": 0.02,
    },
    "role_bonus": 0.10,
    "ollama": {
        "host": "http://localhost:11434",
        "model": "llama3.2-vision",
    },
    "nim": {
        "base_url": "https://ai.api.nvidia.com/v1",
        "model": "meta/llama-3.2-11b-vision-instruct",
        "api_key_env": "NVIDIA_API_KEY",
        "delay_s": 0.2,
    },
}

FORMAT_CANVAS_INCHES = {
    "12x36": (36.0, 12.0),
    "12x30": (30.0, 12.0),
    "12x18": (18.0, 12.0),
}

_BG_COLORS = {
    "ivory": (247, 242, 233),
    "white": (255, 255, 255),
    "black": (16, 14, 18),
    "maroon": (56, 20, 30),
    "charcoal": (38, 36, 42),
}


@dataclass(slots=True)
class AlbumConfig:
    data: dict = field(default_factory=lambda: copy.deepcopy(DEFAULT_CONFIG))

    def __post_init__(self) -> None:
        merged = copy.deepcopy(DEFAULT_CONFIG)
        merged.update(self.data)
        self.data = merged

    @staticmethod
    def load(project_dir: Path) -> "AlbumConfig":
        p = project_dir / "project.json"
        try:
            raw = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            raw = {}
        cfg = AlbumConfig({})
        cfg.data.update(raw)
        cfg.data = {**copy.deepcopy(DEFAULT_CONFIG), **cfg.data}
        return cfg

    def save(self, project_dir: Path) -> None:
        p = project_dir / "project.json"
        p.write_text(json.dumps(self.data, indent=2, ensure_ascii=False))

    def get(self, key, default=None):
        return self.data.get(key, default)

    @property
    def canvas_inches(self) -> tuple[float, float]:
        fmt = self.get("format", "12x36")
        if fmt not in FORMAT_CANVAS_INCHES:
            raise ValueError(f"unknown format {fmt!r}; choose from {sorted(FORMAT_CANVAS_INCHES)}")
        return FORMAT_CANVAS_INCHES[fmt]

    def canvas_size(self) -> tuple[int, int]:
        w_in, h_in = self.canvas_inches
        dpi = int(self.get("dpi", 300))
        return int(w_in * dpi), int(h_in * dpi)

    def background_colors(self) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
        spec = self.get("background", "ivory")
        if spec.startswith("gradient:"):
            _, a, b = spec.split(":")
            return _hex(a), _hex(b)
        if spec.startswith("#"):
            c = _hex(spec)
            return c, c
        if spec in _BG_COLORS:
            c = _BG_COLORS[spec]
            return c, c
        return _BG_COLORS["ivory"], _BG_COLORS["ivory"]

    def gap_px(self) -> int:
        return int(self.get("gap_mm", 2.0) / 25.4 * int(self.get("dpi", 300)))

    def margin_px(self) -> int:
        return int(self.get("margin_mm", 0.0) / 25.4 * int(self.get("dpi", 300)))

    def spine_half_px(self) -> int:
        return int(self.get("spine_mm", 8.0) / 2 / 25.4 * int(self.get("dpi", 300)))


def _hex(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return tuple(int(color[i : i + 2], 16) for i in (0, 2, 4))