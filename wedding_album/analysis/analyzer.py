from __future__ import annotations

from pathlib import Path

from PIL import Image

from ..config import AlbumConfig
from ..store import ANALYSIS_FILE, records_from, records_to_data, write_data
from ..util import clip
from .backends import make_backend
from .classifier import classify_scene
from .duplicates import phash
from .embedder import assign_identities, cluster_faces
from .faces import detect_faces_for_images
from .quality import quality_metrics


def _percentile_rank(values: list[float]) -> list[float]:
    n = max(len(values), 1)
    order = sorted(range(len(values)), key=lambda i: values[i])
    rank = [0.0] * len(values)
    for pos, idx in enumerate(order, 1):
        rank[idx] = pos / n
    return rank


def run_analysis(project_dir: Path, cfg: AlbumConfig, analyzer: str | None = None) -> dict:
    if analyzer:
        cfg.data["analyzer"] = analyzer

    records = records_from(project_dir, "originals.json")
    if not records:
        raise RuntimeError("no originals — run `ingest` first")

    from ..ingest.previews import preview_path

    missing = [r for r in records if not Path(r.preview or preview_path(project_dir, r.key)).is_file()]
    if missing:
        raise RuntimeError("previews missing — run `ingest` to generate them")

    min_conf = float(cfg.get("min_face_conf", 0.6))

    print(f"image quality + hashing ({len(records)} photos)...")
    metrics: list[dict] = []
    pil_imgs: list[Image.Image] = []
    for i, rec in enumerate(records, 1):
        try:
            img = Image.open(Path(rec.preview)).convert("RGB")
        except Exception as exc:
            print(f"  [warn] cannot load preview for {rec.key}: {exc}")
            metrics.append({})
            pil_imgs.append(None)
            continue
        m = quality_metrics(img)
        m["phash"] = phash(img)
        metrics.append(m)
        pil_imgs.append(img)
        if i % 50 == 0 or i == len(records):
            print(f"  quality/hash {i}/{len(records)}")

    for ix, rec in enumerate(records):
        m = metrics[ix]
        rec.sharpness = _metric(rec, "sharpness", m, 0.5)
        rec.saturation = _metric(rec, "saturation", m, 0.5)
        rec.composition = _metric(rec, "composition", m, 0.5)
        rec.exposure = _metric(rec, "exposure", m, 0.5)
        rec.phash = m.get("phash", "")

    sharp_rank = _percentile_rank([m.get("sharpness", 0.0) for m in metrics])
    sat_rank = _percentile_rank([m.get("saturation", 0.0) for m in metrics])
    comp_rank = _percentile_rank([m.get("composition", 0.0) for m in metrics])
    exp_raw = [_exposure_ok(m) for m in metrics]
    exp_rank = _percentile_rank(exp_raw)

    for ix, rec in enumerate(records):
        rec.sharpness = sharp_rank[ix]
        rec.saturation = sat_rank[ix]
        rec.composition = comp_rank[ix]
        rec.exposure = exp_rank[ix]

    print("face detection...")
    face_results = detect_faces_for_images([p for p in pil_imgs if p is not None], min_face_conf=min_conf)
    fi = 0
    for idx, pil in enumerate(pil_imgs):
        rec = records[idx]
        if pil is not None:
            rec.faces = face_results[fi]
            fi += 1
            pil.close()
        else:
            rec.faces = []

    for ix, rec in enumerate(records):
        rec.scene = classify_scene(rec.faces, len(rec.faces), rec.sharpness, rec.saturation)
        rec.quality = _heuristic_quality(rec, exp_raw[ix])

    print("face identity clustering...")
    records, cluster_keys = cluster_faces(records, similarity_min=float(cfg.get("cluster_cosine_min", 0.30)))
    bride_cluster, groom_cluster = assign_identities(
        records,
        cluster_keys,
        list(cfg.get("bride_keys", [])),
        list(cfg.get("groom_keys", [])),
        auto=bool(cfg.get("auto_identify", True)),
    )

    backend = make_backend(cfg.data)
    if backend is not None:
        if not backend.available():
            print(f"  [warn] vision backend '{backend.name}' not available; skipping vision refinement")
        else:
            print(f"vision refinement via {backend.name}...")
            for i, rec in enumerate(records, 1):
                if not rec.preview:
                    continue
                try:
                    img = Image.open(Path(rec.preview)).convert("RGB")
                    vres = backend.analyze(img)
                    img.close()
                except Exception:
                    vres = None
                if vres:
                    if vres.scene is not None:
                        rec.scene = vres.scene
                    if vres.bride and not rec.is_bride:
                        rec.is_bride = True
                    if vres.groom and not rec.is_groom:
                        rec.is_groom = True
                    if vres.quality is not None:
                        rec.quality = vres.quality
                if i % 25 == 0 or i == len(records):
                    print(f"  vision {i}/{len(records)}")

    meta = {
        "analyzer": cfg.get("analyzer", "heuristic"),
        "bride_cluster": bride_cluster,
        "groom_cluster": groom_cluster,
        "total": len(records),
    }
    data = records_to_data(records, meta)
    write_data(project_dir, ANALYSIS_FILE, data)
    print(f"analysis written: {project_dir / ANALYSIS_FILE}")
    return data


def _metric(rec, name: str, m: dict, default: float) -> float:
    val = m.get(name)
    return val if val is not None else default


def _exposure_ok(m: dict) -> float:
    if not m:
        return 0.5
    return 1.0 - clip((m.get("clipped_high", 0.0) + m.get("clipped_low", 0.0)) / 2.0, 0.0, 1.0)


def _heuristic_quality(rec, exposure_ok: float) -> float:
    base = 0.45 * rec.sharpness + 0.20 * exposure_ok + 0.15 * rec.saturation + 0.20 * rec.composition
    return clip(base, 0.0, 1.0)