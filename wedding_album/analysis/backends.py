from __future__ import annotations

import base64
import io
import json
import os
import re
import time
import urllib.request

from PIL import Image

from ..models import Scene

VISION_PROMPT = """You are an expert album designer working on an Indian wedding photo collection.
Analyze the attached photograph and return a single JSON object with this exact shape:

{
  "scene": "portrait|couple|group|ceremony|candid|detail|landscape",
  "people": <integer count of clearly visible people>,
  "bride": <true/false: prominently shows the bride>,
  "groom": <true/false: prominently shows the groom>,
"quality": <0.0 to 1.0, how strong this shot is for a hero slot>,
        "note": "<one short sentence>"
    }

Rules:
- "bride"/"groom" refer to the wedding couple. An Indian wedding has exactly one bride and one groom.
- If you cannot tell, set bride/groom to false.
- "detail" means close-ups of hands, jewellery, decor, mehndi, items.
- "quality" is about composition, focus, lighting, importance of the moment.
- Reply with JSON only, no surrounding text."""


class VisionResult:
    __slots__ = ("scene", "people", "bride", "groom", "quality", "note")

    def __init__(
        self,
        scene: Scene | None = None,
        people: int | None = None,
        bride: bool | None = None,
        groom: bool | None = None,
        quality: float | None = None,
        note: str = "",
    ) -> None:
        self.scene = scene
        self.people = people
        self.bride = bride
        self.groom = groom
        self.quality = quality
        self.note = note

    def __repr__(self) -> str:
        return f"VisionResult(scene={self.scene!r}, bride={self.bride}, groom={self.groom}, q={self.quality})"


class VisionBackend:
    name = "base"

    def available(self) -> bool:
        return True

    def analyze(self, pil_image: Image.Image) -> VisionResult | None:
        raise NotImplementedError


def _data_url(pil_image: Image.Image) -> str:
    buf = io.BytesIO()
    pil_image.convert("RGB").save(buf, "JPEG", quality=88)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _post_json(url: str, payload: dict, headers: dict, timeout: int = 120) -> dict:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def _parse_vision_response(text: str) -> VisionResult | None:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return VisionResult(
        scene=_parse_scene(data.get("scene")),
        people=_parse_int(data.get("people")),
        bride=_parse_bool(data.get("bride")),
        groom=_parse_bool(data.get("groom")),
        quality=_parse_float(data.get("quality")),
        note=str(data.get("note", "")),
    )


def _parse_scene(value) -> Scene | None:
    if value:
        s = str(value).strip().lower()
        if s in {c.value for c in Scene}:
            return Scene(s)
    return None


def _parse_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_float(value) -> float | None:
    try:
        v = float(value)
        return min(1.0, max(0.0, v))
    except (TypeError, ValueError):
        return None


def _parse_bool(value) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "yes", "1")
    return None


class OllamaBackend(VisionBackend):
    name = "ollama"

    def __init__(self, host: str, model: str) -> None:
        self.url = host.rstrip("/") + "/api/chat"
        self.model = model

    def analyze(self, pil_image: Image.Image) -> VisionResult | None:
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": VISION_PROMPT,
                    "images": [_data_url(pil_image)],
                }
            ],
            "stream": False,
        }
        try:
            resp = _post_json(self.url, payload, {"Content-Type": "application/json"})
        except Exception:
            return None
        msg = resp.get("message") or {}
        return _parse_vision_response(msg.get("content", ""))


class NimBackend(VisionBackend):
    name = "nim"

    def __init__(self, base_url: str, model: str, api_key: str, delay_s: float = 0.2) -> None:
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.api_key = api_key
        self.delay_s = delay_s

    def available(self) -> bool:
        return bool(self.api_key)

    def analyze(self, pil_image: Image.Image) -> VisionResult | None:
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": VISION_PROMPT},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{_data_url(pil_image)}"}},
                    ],
                }
            ],
            "max_tokens": 256,
            "temperature": 0.0,
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        try:
            resp = _post_json(self.url, payload, headers)
        except Exception:
            return None
        try:
            text = resp["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            return None
        if self.delay_s > 0:
            time.sleep(self.delay_s)
        return _parse_vision_response(text)


def make_backend(cfg: dict) -> VisionBackend | None:
    kind = cfg.get("analyzer", "heuristic")
    if kind == "ollama":
        o = cfg.get("ollama", {})
        return OllamaBackend(o.get("host", "http://localhost:11434"), o.get("model", "llama3.2-vision"))
    if kind == "nim":
        n = cfg.get("nim", {})
        key = os.environ.get(n.get("api_key_env", "NVIDIA_API_KEY"), "")
        return NimBackend(
            n.get("base_url", "https://ai.api.nvidia.com/v1"),
            n.get("model", "meta/llama-3.2-11b-vision-instruct"),
            key,
            float(n.get("delay_s", 0.2)),
        )
    return None