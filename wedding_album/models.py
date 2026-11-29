from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Scene(StrEnum):
    PORTRAIT = "portrait"
    COUPLE = "couple"
    GROUP = "group"
    CEREMONY = "ceremony"
    CANDID = "candid"
    DETAIL = "detail"
    LANDSCAPE = "landscape"
    UNKNOWN = "unknown"


class Orientation(StrEnum):
    LANDSCAPE = "landscape"
    PORTRAIT = "portrait"
    SQUARE = "square"


@dataclass(slots=True)
class FaceBox:
    x: float
    y: float
    w: float
    h: float
    conf: float = 1.0
    cluster: int = -1
    label: str | None = None

    def center(self) -> tuple[float, float]:
        return (self.x + self.w / 2, self.y + self.h / 2)

    def to_dict(self) -> dict:
        return {
            "x": round(self.x, 5),
            "y": round(self.y, 5),
            "w": round(self.w, 5),
            "h": round(self.h, 5),
            "conf": round(self.conf, 3),
            "cluster": self.cluster,
            "label": self.label,
        }

    @staticmethod
    def from_dict(d: dict) -> "FaceBox":
        return FaceBox(
            x=d["x"], y=d["y"], w=d["w"], h=d["h"],
            conf=d.get("conf", 1.0),
            cluster=d.get("cluster", -1),
            label=d.get("label"),
        )


@dataclass(slots=True)
class Photo:
    key: str
    path: str
    folder: str
    width: int
    height: int
    preview: str | None = None
    taken: float | None = None
    scene: Scene = Scene.UNKNOWN
    sharpness: float = 0.0
    exposure: float = 0.0
    saturation: float = 0.0
    composition: float = 0.0
    quality: float = 0.0
    phash: str = ""
    faces: list[FaceBox] = field(default_factory=list)
    is_bride: bool = False
    is_groom: bool = False
    importance: float = 0.0
    duplicate_of: str | None = None
    seq: int = -1

    @property
    def orientation(self) -> Orientation:
        return orientation_of(self.width, self.height)

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "path": self.path,
            "folder": self.folder,
            "width": self.width,
            "height": self.height,
            "preview": self.preview,
            "taken": self.taken,
            "scene": self.scene.value,
            "sharpness": round(self.sharpness, 4),
            "exposure": round(self.exposure, 4),
            "saturation": round(self.saturation, 4),
            "composition": round(self.composition, 4),
            "quality": round(self.quality, 4),
            "phash": self.phash,
            "faces": [f.to_dict() for f in self.faces],
            "is_bride": self.is_bride,
            "is_groom": self.is_groom,
            "importance": round(self.importance, 4),
            "duplicate_of": self.duplicate_of,
            "seq": self.seq,
        }

    @staticmethod
    def from_dict(d: dict) -> "Photo":
        return Photo(
            key=d["key"],
            path=d["path"],
            folder=d.get("folder", ""),
            width=d.get("width", 0),
            height=d.get("height", 0),
            preview=d.get("preview"),
            taken=d.get("taken"),
            scene=Scene(d.get("scene", "unknown")),
            sharpness=d.get("sharpness", 0.0),
            exposure=d.get("exposure", 0.0),
            saturation=d.get("saturation", 0.0),
            composition=d.get("composition", 0.0),
            quality=d.get("quality", 0.0),
            phash=d.get("phash", ""),
            faces=[FaceBox.from_dict(f) for f in d.get("faces", [])],
            is_bride=d.get("is_bride", False),
            is_groom=d.get("is_groom", False),
            importance=d.get("importance", 0.0),
            duplicate_of=d.get("duplicate_of"),
            seq=d.get("seq", -1),
        )


def orientation_of(width: int, height: int) -> Orientation:
    if width > height:
        return Orientation.LANDSCAPE
    if height > width:
        return Orientation.PORTRAIT
    return Orientation.SQUARE