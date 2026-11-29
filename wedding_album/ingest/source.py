from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from ..util import SUPPORTED_EXTS, natural_key

SIDECAR_EXTS = {".xmp", ".thm", ".wav", ".mov", ".mp4", ".avi", ".mts"}


@dataclass(slots=True)
class SourceFile:
    rel_path: str
    abs_path: Path
    folder: str
    ext: str


def scan_directory(source_dir: Path) -> list[SourceFile]:
    if not source_dir.is_dir():
        raise NotADirectoryError(f"source directory not found: {source_dir}")
    files: list[SourceFile] = []
    for p in sorted(source_dir.rglob("*"), key=lambda x: natural_key(str(x))):
        if p.is_file():
            ext = p.suffix.lower()
            if ext in SUPPORTED_EXTS and p.name.lower() not in {"thumb.db"}:
                rel = p.relative_to(source_dir).as_posix()
                folder = str(p.parent.relative_to(source_dir)) if p.parent != source_dir else ""
                files.append(SourceFile(rel_path=rel, abs_path=p, folder=folder, ext=ext))
            elif ext in SIDECAR_EXTS:
                pass
    return files


def ingest(source_dir: Path, project_dir: Path, copy: bool = False) -> list[dict]:
    from ..store import ORIGINALS_FILE, write_data

    files = scan_directory(source_dir)
    records = []
    for sf in files:
        rec = {
            "key": sf.rel_path,
            "path": str(sf.abs_path),
            "folder": sf.folder,
            "ext": sf.ext,
            "size": sf.abs_path.stat().st_size,
            "mtime": sf.abs_path.stat().st_mtime,
        }
        if copy:
            dest = project_dir / "originals" / sf.rel_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copy2(sf.abs_path, dest)
            rec["path"] = str(dest)
        records.append(rec)

    write_data(project_dir, ORIGINALS_FILE, {"meta": {"source": str(source_dir), "copied": copy}, "photos": records})
    return records