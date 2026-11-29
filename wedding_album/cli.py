from __future__ import annotations

import argparse
import sys
import webbrowser
from collections import Counter
from pathlib import Path

from . import __version__
from .config import AlbumConfig
from .store import (
    ANALYSIS_FILE,
    MANIFEST_FILE,
    ORIGINALS_FILE,
    PLAN_FILE,
    SELECTED_FILE,
    records_from,
    write_data,
)


def _project_dir(args) -> Path:
    p = Path(args.project).resolve()
    if not p.is_dir():
        print(f"error: project directory does not exist: {p}", file=sys.stderr)
        sys.exit(1)
    return p


def cmd_init(args) -> None:
    p = Path(args.project)
    p.mkdir(parents=True, exist_ok=True)
    cfg = AlbumConfig.load(p)
    if args.name:
        cfg.data["name"] = args.name
    if args.format:
        cfg.data["format"] = args.format
    if args.dpi:
        cfg.data["dpi"] = args.dpi
    if args.pages:
        cfg.data["pages"] = args.pages if args.pages != "auto" else "auto"
    cfg.save(p)
    for sub in ("previews", "album", "album/review"):
        (p / sub).mkdir(parents=True, exist_ok=True)
    print(f"initialized album project at {p}")
    print(f"  format={cfg.data['format']} dpi={cfg.data['dpi']} -> canvas {cfg.canvas_size()}")


def cmd_ingest(args) -> None:
    project_dir = _project_dir(args)
    source = Path(args.source).resolve()
    from .ingest.source import ingest

    records = ingest(source, project_dir, copy=args.copy)
    print(f"ingested {len(records)} photos from {source}")
    absent = [r for r in records if not Path(r["path"]).is_file()]
    if absent:
        print(f"  [warn] {len(absent)} files unreadable")
    from .ingest.previews import build_previews

    cfg = AlbumConfig.load(project_dir)
    data = build_previews(project_dir, int(cfg.get("preview_max_side", 1280)), int(cfg.get("preview_quality", 85)))
    write_data(project_dir, ANALYSIS_FILE, data)
    print("previews written; analysis.json staged (run `analyze` to compute scores)")


def cmd_analyze(args) -> None:
    project_dir = _project_dir(args)
    cfg = AlbumConfig.load(project_dir)
    from .analysis.analyzer import run_analysis

    run_analysis(project_dir, cfg, analyzer=args.analyzer)


def cmd_select(args) -> None:
    project_dir = _project_dir(args)
    cfg = AlbumConfig.load(project_dir)
    from .selection.scorer import select
    from .selection.sequencer import assign_sequence

    records = records_from(project_dir, ANALYSIS_FILE)
    if not records:
        print("error: no analysis data — run `analyze` first", file=sys.stderr)
        sys.exit(1)
    sel = assign_sequence(select(records, cfg.data), str(cfg.get("order", "events")))
    from .store import records_to_data

    write_data(project_dir, SELECTED_FILE, records_to_data(sel, {"selected": len(sel), "total": len(records)}))
    dup_count = len(records) - len(sel)
    print(f"selected {len(sel)} photos (dropped {dup_count} near-duplicates) from {len(records)}")


def cmd_design(args) -> None:
    project_dir = _project_dir(args)
    cfg = AlbumConfig.load(project_dir)
    records = records_from(project_dir, SELECTED_FILE, order_keys=None)

    if not records:
        print("error: no selection data — run `select` first", file=sys.stderr)
        sys.exit(1)
    from .layout.planner import build_plan

    pages = args.pages if args.pages is not None else cfg.get("pages", "auto")
    forced = None if str(pages).lower() == "auto" or pages is None else int(pages)
    plan = build_plan(project_dir, records, cfg, forced_pages=forced)
    print(f"planned {plan['meta']['pages']} spreads")
    print(f"  photos placed: {plan['meta']['photos_placed']} of {plan['meta']['photos_total']}")
    if plan["meta"]["unused"]:
        print(f"  unused: {len(plan['meta']['unused'])} lower-importance photos not placed")


def cmd_render(args) -> None:
    project_dir = _project_dir(args)
    cfg = AlbumConfig.load(project_dir)
    plan = _read_plan(project_dir)
    formats = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    from .render.export import render_album

    files = render_album(project_dir, plan, cfg, formats)
    album = project_dir / "album"
    print(f"rendered {len(files)} pages in {album}")
    if "pdf" in formats:
        print(f"  print pdf: {album / 'album.pdf'}")


def cmd_pipeline(args) -> None:
    project_dir = _project_dir(args)
    source = Path(args.source).resolve()

    if not project_dir.is_dir():
        print(f"error: project directory does not exist: {project_dir}", file=sys.stderr)
        sys.exit(1)

    from .ingest.source import ingest

    records = ingest(source, project_dir, copy=args.copy)
    print(f"ingested {len(records)} photos")
    cfg = AlbumConfig.load(project_dir)
    from .ingest.previews import build_previews

    build_previews(project_dir, int(cfg.get("preview_max_side", 1280)))
    from .analysis.analyzer import run_analysis

    run_analysis(project_dir, cfg, analyzer=args.analyzer)
    from .selection.scorer import select
    from .selection.sequencer import assign_sequence
    from .store import records_to_data

    records = records_from(project_dir, ANALYSIS_FILE)
    sel = assign_sequence(select(records, cfg.data), str(cfg.get("order", "events")))
    write_data(project_dir, SELECTED_FILE, records_to_data(sel, {}))
    print(f"selected {len(sel)} photos")
    from .layout.planner import build_plan

    pages = args.pages if args.pages is not None else cfg.get("pages", "auto")
    forced = None if str(pages).lower() == "auto" else int(pages)
    plan = build_plan(project_dir, sel, cfg, forced_pages=forced)
    print(f"planned {plan['meta']['pages']} spreads")
    formats = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    from .render.export import render_album

    render_album(project_dir, plan, cfg, formats)
    print(f"done. review at {project_dir / 'album' / 'review' / 'index.html'}")


def cmd_tag(args) -> None:
    project_dir = _project_dir(args)
    role = "bride_keys" if args.role == "bride" else "groom_keys"
    cfg = AlbumConfig.load(project_dir)
    records = records_from(project_dir, ORIGINALS_FILE)
    matches = _resolve_keys(records, args.keys, args.role)
    keys = cfg.get(role, [])
    for k in matches:
        if k not in keys:
            keys.append(k)
    cfg.data[role] = keys
    cfg.save(project_dir)
    print(f"tagged {len(matches)} photo(s) as {args.role}")
    print("run `analyze` again to propagate identities to every photo")


def _resolve_keys(records, terms: list[str], role: str) -> list[str]:
    avail = [r.key for r in records]
    out: list[str] = []
    for term in terms:
        if term in avail:
            out.append(term)
            continue
        hits = [k for k in avail if term.lower() in k.lower()]
        if not hits:
            print(f"  [warn] no photo matches {term!r} (not tagged)", file=sys.stderr)
        elif len(hits) > 1:
            print(f"  [warn] {term!r} ambiguous, matches {len(hits)} photos — be more specific", file=sys.stderr)
        else:
            out.extend(hits)
    return out


def cmd_review(args) -> None:
    project_dir = _project_dir(args)
    idx = project_dir / "album" / "review" / "index.html"
    if not idx.is_file():
        _regenerate_review(project_dir)
    print(f"review: {idx}")
    if args.open:
        webbrowser.open(idx.as_uri())


def cmd_status(args) -> None:
    project_dir = _project_dir(args)
    steps = [
        ("originals (ingest)", project_dir / ORIGINALS_FILE),
        ("analysis", project_dir / ANALYSIS_FILE),
        ("selection", project_dir / SELECTED_FILE),
        ("layout plan", project_dir / PLAN_FILE),
        ("rendered pages", project_dir / "album"),
        ("manifest", project_dir / MANIFEST_FILE),
    ]
    for label, path in steps:
        exists = path.exists()
        if label == "rendered pages":
            exists = any(path.glob("page-*.jpg")) if path.is_dir() else False
        print(f"  [{'ok' if exists else '--'}] {label}")


def cmd_report(args) -> None:
    project_dir = _project_dir(args)
    cfg = AlbumConfig.load(project_dir)
    records = records_from(project_dir, ANALYSIS_FILE)
    if not records:
        print("no analysis data", file=sys.stderr)
        sys.exit(1)
    sel = records_from(project_dir, SELECTED_FILE)
    sel_keys = {r.key for r in sel} if sel else {}
    by_folder = Counter(r.folder for r in records)
    by_scene = Counter(r.scene.value for r in records)
    faces_total = sum(len(r.faces) for r in records)
    bride_photos = sum(1 for r in records if r.is_bride)
    groom_photos = sum(1 for r in records if r.is_groom)
    dup = len(records) - len(sel_keys) if sel else 0

    print(f"Project     : {cfg.get('name')} ({cfg.get('format')} @ {cfg.get('dpi')}dpi)")
    print(f"Photos      : {len(records)} total, {len(sel_keys)} selected, {dup} duplicates")
    print(f"Faces found : {faces_total} ({bride_photos} bride, {groom_photos} groom photos)")
    print("\n By event:")
    for folder, n in by_folder.most_common():
        print(f"   {folder or '(root)':30s} {n:5d}")
    print("\n By scene:")
    for scene, n in by_scene.most_common():
        print(f"   {scene:14s} {n:5d}")
    if sel:
        top = sorted(sel, key=lambda r: r.importance, reverse=True)[:10]
        print("\n Top 10 selected by importance:")
        for r in top:
            mark = "B" if r.is_bride else ("G" if r.is_groom else " ")
            print(f"   {r.importance:5.2f} [{mark}] {r.scene.value:<10} {r.key}")
    write_report_markdown(project_dir, cfg, records, sel_keys, by_folder, by_scene)


def write_report_markdown(project_dir, cfg, records, sel_keys, by_folder, by_scene) -> None:
    lines = [
        f"# Album report — {cfg.get('name')}",
        "",
        f"- format: {cfg.get('format')} @ {cfg.get('dpi')} dpi",
        f"- photos: {len(records)} total, {len(sel_keys)} selected",
        "",
        "## Events",
        *[f"- {folder or '(root)'}: {n}" for folder, n in by_folder.most_common()],
        "",
        "## Scenes",
        *[f"- {scene}: {n}" for scene, n in by_scene.most_common()],
        "",
    ]
    out = project_dir / "album" / "report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines))
    print(f"\nreport.md written -> {out}")


def _regenerate_review(project_dir: Path) -> None:
    plan_file = project_dir / PLAN_FILE
    plan = _read_plan(project_dir) if plan_file.exists() else None
    if plan is None:
        print("error: no plan — run `design` then `render` first", file=sys.stderr)
        sys.exit(1)
    pages = sorted((project_dir / "album").glob("page-*.jpg"))
    from .render.export import write_review

    write_review(project_dir, plan, pages)


def _read_plan(project_dir: Path) -> dict:
    from .util import read_json

    plan = read_json(project_dir / PLAN_FILE)
    if plan is None:
        print("error: no layout plan — run `design` first", file=sys.stderr)
        sys.exit(1)
    return plan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wedding-album",
        description="AI-powered wedding album design: analyze, select, arrange and render original photos.",
    )
    parser.add_argument("--version", action="version", version=f"wedding-album {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create a new album project")
    p.add_argument("project", help="project directory")
    p.add_argument("--name", help="album title (used in footer / PDF metadata)")
    p.add_argument("--format", choices=["12x36", "12x30", "12x18"], help="spread canvas")
    p.add_argument("--dpi", type=int, help="output resolution")
    p.add_argument("--pages", help="number of spreads, or 'auto'")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("ingest", help="scan a camera folder and generate previews")
    p.add_argument("project")
    p.add_argument("source", help="folder of RAW/JPEG originals")
    p.add_argument("--copy", action="store_true", help="copy originals into the project instead of referencing in place")
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("analyze", help="faces, quality, scenes, identities, duplicates")
    p.add_argument("project")
    p.add_argument("--analyzer", choices=["heuristic", "ollama", "nim"], help="vision backend for scene refinement")
    p.set_defaults(func=cmd_analyze)

    p = sub.add_parser("select", help="score photos, drop duplicates, order by event")
    p.add_argument("project")
    p.set_defaults(func=cmd_select)

    p = sub.add_parser("design", help="build the spread-by-spread layout with face-safe crops")
    p.add_argument("project")
    p.add_argument("--pages", type=int, help="override page count")
    p.set_defaults(func=cmd_design)

    p = sub.add_parser("render", help="render print-ready pages from the ORIGINAL files")
    p.add_argument("project")
    p.add_argument("--formats", default="jpg,pdf", help="comma list of jpg,pdf,tiff")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("pipeline", help="ingest + analyze + select + design + render in one run")
    p.add_argument("project")
    p.add_argument("source")
    p.add_argument("--copy", action="store_true")
    p.add_argument("--analyzer", choices=["heuristic", "ollama", "nim"])
    p.add_argument("--pages", type=int)
    p.add_argument("--formats", default="jpg,pdf")
    p.set_defaults(func=cmd_pipeline)

    p = sub.add_parser("tag-bride", help="mark photo(s) as the bride (re-analyze after)")
    p.add_argument("project")
    p.add_argument("keys", nargs="+", help="photo keys or unique substrings")
    p.set_defaults(func=cmd_tag, role="bride")

    p = sub.add_parser("tag-groom", help="mark photo(s) as the groom (re-analyze after)")
    p.add_argument("project")
    p.add_argument("keys", nargs="+", help="photo keys or unique substrings")
    p.set_defaults(func=cmd_tag, role="groom")

    p = sub.add_parser("review", help="open the in-browser page gallery")
    p.add_argument("project")
    p.add_argument("--open", action="store_true", help="open in browser")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("status", help="which pipeline stages have output")
    p.add_argument("project")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("report", help="project statistics (events, scenes, top shots)")
    p.add_argument("project")
    p.set_defaults(func=cmd_report)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except (NotADirectoryError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())