from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..config import AlbumConfig
from ..layout.crop import crop_to_pixels
from ..util import clip, decode_image

_FONT_CANDIDATES = [
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSerif.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in _FONT_CANDIDATES:
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def background_image(w: int, h: int, colors: tuple[tuple[int, int, int], tuple[int, int, int]]) -> Image.Image:
    top, bottom = colors
    if top == bottom:
        return Image.new("RGB", (w, h), top)
    arr = []
    for y in range(h):
        t = y / max(h - 1, 1)
        px = tuple(int(clip(top[i] * (1 - t) + bottom[i] * t, 0, 255)) for i in range(3))
        arr.append(px)
    img = Image.new("RGB", (w, h))
    img.putdata(arr)
    return img


def _rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=radius, fill=255)
    return mask


def render_spread(
    spread: dict,
    cfg: AlbumConfig,
    out_path: Path | None = None,
    background: Image.Image | None = None,
    palette_color: tuple[int, int, int] | None = None,
) -> Image.Image:
    W, H = cfg.canvas_size()
    if background is None:
        colors = cfg.background_colors()
        if palette_color is not None and cfg.get("background") == "auto":
            colors = _blend_to_palette(colors, palette_color)
        background = background_image(W, H, colors)

    canvas = background.copy()
    radius = int(cfg.get("rounded_corners_px", 0))
    d = ImageDraw.Draw(canvas)

    for slot in spread.get("slots", []):
        try:
            src = decode_image(Path(slot["source"]))
        except Exception as exc:
            print(f"  [warn] render: could not read {slot.get('source')}: {exc}")
            continue
        box = crop_to_pixels(tuple(slot["crop"]), slot["width"], slot["height"])
        tile = src.crop(box)
        src.close()
        out_size = (slot["rect"][2], slot["rect"][3])
        if tile.size != out_size:
            tile = tile.resize(out_size, Image.LANCZOS)
        if radius > 0:
            canvas.paste(tile, (slot["rect"][0], slot["rect"][1]), _rounded_mask(out_size, radius))
        else:
            canvas.paste(tile, (slot["rect"][0], slot["rect"][1]))

    if cfg.get("footer", True):
        _draw_footer(canvas, cfg, spread.get("index", 0))

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_path, "JPEG", quality=95, dpi=(int(cfg.get("dpi", 300)),) * 2)
    return canvas


def _draw_footer(canvas: Image.Image, cfg: AlbumConfig, page_index: int) -> None:
    W, H = canvas.size
    dpi = int(cfg.get("dpi", 300))
    small = int(dpi * 0.06)  # ~4.6pt
    tick = int(dpi * 0.02)
    if small < 1:
        small = 1
    fnt = _font(small)
    margin = int(dpi * 0.09)
    text_color = (120, 112, 100)
    if cfg.get("background") in ("black", "maroon", "charcoal") or str(cfg.get("background", "")).startswith("#"):
        text_color = (210, 205, 195)

    title = str(cfg.get("name", ""))
    if cfg.get("footer_pages", True):
        pages = _total_pages_hint(cfg)
        page_label = f"{page_index + 1}{' / ' + str(pages) if pages else ''}"
    else:
        page_label = ""
    d = ImageDraw.Draw(canvas)
    base_y = H - margin
    if title:
        d.text((margin, base_y), title, font=fnt, fill=text_color)
    if page_label:
        w_txt = d.textlength(page_label, font=fnt)
        d.text((W - margin - int(w_txt), base_y), page_label, font=fnt, fill=text_color)
    gold = (200, 162, 75)
    d.rectangle([margin, H - margin - tick, W - margin, H - margin], fill=gold)


_total_pages_cache: int | None = None


def _total_pages_hint(cfg: AlbumConfig) -> int | None:
    global _total_pages_cache
    return _total_pages_cache


def set_total_pages(n: int | None) -> None:
    global _total_pages_cache
    _total_pages_cache = n


def _blend_to_palette(
    colors: tuple[tuple[int, int, int], tuple[int, int, int]],
    palette: tuple[int, int, int],
) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    def blend(c: tuple[int, int, int]) -> tuple[int, int, int]:
        return tuple(int(c[i] * 0.82 + palette[i] * 0.18) for i in range(3))

    return blend(colors[0]), blend(colors[1])


def sample_palette(preview_paths: list[Path]) -> tuple[int, int, int]:
    sums = [0, 0, 0]
    count = 0
    for p in preview_paths:
        try:
            img = Image.open(p).convert("RGB")
        except Exception:
            continue
        img.thumbnail((120, 120), Image.LANCZOS)
        px = list(img.getdata())
        if px:
            avg = tuple(sum(c[i] for c in px) / len(px) for i in range(3))
            for i in range(3):
                sums[i] += avg[i]
            count += 1
        img.close()
    if count == 0:
        return (245, 240, 230)
    return tuple(int(sums[i] / count) for i in range(3))