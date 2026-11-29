from __future__ import annotations

from pathlib import Path

from ..config import AlbumConfig
from ..store import MANIFEST_FILE, write_data
from .compositor import render_spread, sample_palette, set_total_pages

PAGE_EXT = "jpg"


def render_album(
    project_dir: Path,
    plan: dict,
    cfg: AlbumConfig,
    formats: list[str] = ("jpg", "pdf"),
) -> list[Path]:
    album_dir = project_dir / "album"
    album_dir.mkdir(parents=True, exist_ok=True)

    spreads = plan.get("spreads", [])
    set_total_pages(len(spreads))

    font_bg = cfg.get("background") == "auto"
    palette = None
    if font_bg:
        preview_paths = [Path(s["source"]) for sp in spreads for s in sp.get("slots", [])]
        palette = sample_palette(preview_paths)

    page_files: list[Path] = []
    for sp in spreads:
        page_idx = int(sp["index"]) + 1
        out = album_dir / f"page-{page_idx:02d}.{PAGE_EXT}"
        render_spread(sp, cfg, out_path=out, palette_color=palette)
        page_files.append(out)
        print(f"  rendered page {page_idx}/{len(spreads)}  {out.name}")

    if "tiff" in formats:
        for sp in spreads:
            page_idx = int(sp["index"]) + 1
            jpg = album_dir / f"page-{page_idx:02d}.{PAGE_EXT}"
            tiff = album_dir / f"page-{page_idx:02d}.tiff"
            from PIL import Image

            with Image.open(jpg) as im:
                im.save(tiff, "TIFF", compression="tiff_lzw", dpi=(int(cfg.get("dpi", 300)),) * 2)
            print(f"  tiff export {tiff.name}")

    pdf_path = None
    if "pdf" in formats and page_files:
        import img2pdf

        pdf_path = album_dir / "album.pdf"
        pdf_path.write_bytes(img2pdf.convert([str(p) for p in page_files]))
        print(f"  pdf export  {pdf_path.name}")

    write_manifest(project_dir, plan, cfg, page_files, pdf_path)
    write_review(project_dir, plan, page_files)

    return page_files


def write_manifest(project_dir: Path, plan: dict, cfg: AlbumConfig, page_files: list[Path], pdf_path: Path | None) -> None:
    pages = []
    for sp, page in zip(plan.get("spreads", []), page_files):
        pages.append(
            {
                "index": sp["index"],
                "template": sp["template"],
                "file": page.name,
                "slots": [
                    {
                        "photo": s["photo"],
                        "source": s["source"],
                        "scene": s.get("scene"),
                        "bride": s.get("bride", False),
                        "groom": s.get("groom", False),
                        "rect_px": s["rect"],
                        "crop_norm": s["crop"],
                    }
                    for s in sp.get("slots", [])
                ],
            }
        )
    manifest = {
        "album": cfg.get("name"),
        "format": cfg.get("format"),
        "dpi": cfg.get("dpi"),
        "canvas_px": list(plan["meta"]["canvas"]),
        "pages": len(pages),
        "pdf": str(pdf_path) if pdf_path else None,
        "pages_detail": pages,
    }
    write_data(project_dir, MANIFEST_FILE, manifest)


def write_review(project_dir: Path, plan: dict, page_files: list[Path]) -> None:
    out_dir = project_dir / "album" / "review"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for sp, page in zip(plan.get("spreads", []), page_files):
        labels = []
        hero = max(sp.get("slots", []), key=lambda s: s["rect"][2] * s["rect"][3], default=None)
        for s in sp.get("slots", []):
            tags = []
            if s.get("bride") and s.get("groom"):
                tags.append("bride+groom")
            elif s.get("bride"):
                tags.append("bride")
            elif s.get("groom"):
                tags.append("groom")
            tags.append(f"{s.get('scene', '')}@{s.get('width', 0)}x{s.get('height', 0)}")
            labels.append(s["photo"])
        photo_keys = " · ".join(labels)
        hero_key = hero["photo"] if hero else ""
        rows.append(f"""
        <div class="page">
          <a href="../{page.name}"><img loading="lazy" src="../{page.name}" alt="page {int(sp['index'])+1}"></a>
          <div class="cap">Page {int(sp['index'])+1:02d} · {sp['template']}</div>
          <pre>{photo_keys}</pre>
        </div>""")
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Album review — {plan['meta']['pages']} pages</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #1b1b1f; color: #ddd; margin: 0; padding: 24px; }}
  h1 {{ font-size: 18px; font-weight: 600; margin: 0 0 4px; }}
  .sub {{ color: #999; font-size: 13px; margin-bottom: 20px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(420px, 1fr)); gap: 24px; }}
  .page {{ background: #292931; border-radius: 10px; padding: 12px; }}
  img {{ width: 100%; height: auto; border-radius: 6px; }}
  .cap {{ margin-top: 8px; font-size: 13px; color: #d7b46a; }}
  pre {{ margin: 6px 0 0; font-size: 10px; color: #9aa; white-space: pre-wrap; word-break: break-all; max-height: 60px; overflow: auto; }}
</style></head>
<body>
  <h1>Album review</h1>
  <div class="sub">{plan['meta']['pages']} pages · {plan['meta']['photos_placed']} photos placed · open album.pdf for print</div>
  <div class="grid">{''.join(rows)}</div>
</body></html>"""
    (out_dir / "index.html").write_text(html)