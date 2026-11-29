# wedding-album · Architecture

> Companion document to the interactive diagram in [architecture.html](architecture.html). Open `architecture.html` in a browser (`xdg-open architecture.html` on Linux, `open architecture.html` on macOS) to step through every flow interactively.

## Overview

`wedding-album` is a local-first Indian wedding album design and print rendering pipeline. It ingests original RAW/JPEG photographs, analyzes quality/faces/duplicates/scenes using previews, plans face-safe and spine-clear `12×36″` spreads, and composites the untouched **original** camera files at `300 DPI`.

## Analyzer Modes

| Mode | Toggle Key | Behavior |
| --- | --- | --- |
| **Heuristic (Offline)** | `heuristic` | 100% local CPU pipeline using sharpness/exposure metrics, 64-bit pHash, and bundled OpenCV `YuNet` + `SFace` ONNX models. |
| **Vision AI** | `vision` | Keeps original RAW/JPGs strictly on disk while sending only `1280px` preview JPEGs to local Ollama (`llama3.2-vision`) or hosted NVIDIA NIM (`NVIDIA_API_KEY`). |

## Components

| ID | Component | Role | Tech / Module |
| --- | --- | --- | --- |
| `cli` | Photographer CLI | Photographer CLI | `wedding_album/cli.py` (`init`, `ingest`, `analyze`, `select`, `design`, `render`, `pipeline`, `review`, `report`) |
| `ingest` | Ingest & Previews | Ingest / Previews | `ingest/source.py`, `ingest/previews.py` (`rawpy`, `darktable-cli`/`dcraw` fallback, EXIF + `1280px` JPEGs) |
| `analyzer` | Analysis & Faces | Vision & Render | `analysis/` (`quality.py`, `duplicates.py`, `faces.py`, `embedder.py`, `classifier.py` with YuNet + SFace ONNX) |
| `vision_ext` | Vision Backend | Ollama / NIM | `analysis/backends.py` (Ollama local or NVIDIA NIM `meta/llama-3.2-11b-vision-instruct`; `vision` mode only) |
| `store` | Project JSON Store | Project JSON Store | `store.py` (`project.json`, `originals.json`, `analysis.json`, `selected.json`, `plan.json`, `manifest.json`) |
| `planner` | Select & Planner | Select & Planner | `selection/scorer.py`, `selection/sequencer.py`, `layout/crop.py`, `layout/templates.py`, `layout/planner.py` |
| `renderer` | 300 DPI Renderer | Vision & Render | `render/compositor.py`, `render/export.py` (`10800×3600px` JPEG/TIFF, `album.pdf` via `img2pdf`, `album/review/index.html`) |

## Flows

### 1. Full Album Pipeline (`wedding-album pipeline`)
1. **Photographer CLI → Ingest & Previews:** Scans SD card folders, extracts EXIF timestamps, and renders `1280px` analysis previews.
2. **Ingest & Previews → Project JSON Store:** Writes `originals.json` pointing to native camera files.
3. **Project JSON Store → Analysis & Faces:** Computes sharpness, exposure clipping, perceptual hashes, and YuNet/SFace face clusters.
4. **Analysis & Faces → Select & Planner:** Deduplicates burst shots (`dedupe_threshold=8`), boosts bride/groom clusters, orders by event, and assigns spread templates.
5. **Select & Planner → Project JSON Store:** Saves `selected.json` and `plan.json` with face-safe normalized crops.
6. **Project JSON Store → 300 DPI Renderer:** Reads original full-res photos from disk and composites `10800×3600px` spreads.
7. **300 DPI Renderer → Photographer CLI:** Writes `album/page-NN.jpg`, `album.pdf`, and interactive `album/review/index.html`.

### 2. Face Detection & Bride/Groom Clustering (`analyze`)
1. **Photographer CLI → Project JSON Store:** Optional `tag-bride` / `tag-groom` commands pin known keys in `project.json`.
2. **Project JSON Store → Analysis & Faces:** `faces.py` runs bundled `face_detection_yunet_2023mar.onnx` (`min_face_conf=0.60`).
3. **Analysis & Faces → Analysis & Faces:** `embedder.py` clusters SFace embeddings (`cluster_cosine_min=0.30`) so the top 2 clusters auto-tag bride & groom, while `classifier.py` infers scene types.
4. **Analysis & Faces → Project JSON Store:** Persists scores, face boxes, and roles to `analysis.json`.

### 3. Vision Scene Tagging (`onlyMode: vision`)
1. **Photographer CLI → Analysis & Faces:** Runs `wedding-album analyze --analyzer ollama|nim`.
2. **Analysis & Faces → Vision Backend:** Sends only `1280px` JPEG previews (never original RAWs) to Ollama or NVIDIA NIM.
3. **Vision Backend → Analysis & Faces:** Parses strict JSON scene and subject metadata via `backends.py`.
4. **Analysis & Faces → Project JSON Store:** Updates `analysis.json` with enriched scene bonuses.

### 4. Face-Safe Layout & 300 DPI Export (`design` → `render`)
1. **Photographer CLI → Select & Planner:** Runs `wedding-album design` over `selected.json`.
2. **Select & Planner → Select & Planner:** `fit_crop()` frames the union of all detected faces (`fit_pad=0.06`, `crop_min_keep=0.70`) and ensures slots stay clear of the `8mm` center book spine.
3. **Select & Planner → 300 DPI Renderer:** Passes `plan.json` to `render_album()`.
4. **300 DPI Renderer → Project JSON Store:** Decodes full-resolution originals directly from disk.
5. **300 DPI Renderer → Photographer CLI:** Exports `page-NN.jpg`, `album.tiff`, `album.pdf`, `album/review/index.html`, and `album/report.md`.
