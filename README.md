<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/header/surface.svg?title=wedding-album&subtitle=Offline-First+AI+Wedding+Album+%26+300+DPI+Renderer&logo=python&mode=dark" />
    <img alt="wedding-album — Offline-First AI Wedding Album & 300 DPI Renderer" src="https://shieldcn.dev/header/surface.svg?title=wedding-album&subtitle=Offline-First+AI+Wedding+Album+%26+300+DPI+Renderer&logo=python&mode=light" />
  </picture>
</p>

<p align="center">
  <a href="https://github.com/ArenRedd/wedding-album/stargazers">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/github/stars/ArenRedd/wedding-album.svg?variant=secondary&mode=dark" />
      <img alt="GitHub stars" src="https://shieldcn.dev/github/stars/ArenRedd/wedding-album.svg?variant=secondary&mode=light" />
    </picture>
  </a>
  <a href="https://github.com/ArenRedd/wedding-album/commits/main">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/github/last-commit/ArenRedd/wedding-album.svg?variant=secondary&mode=dark" />
      <img alt="GitHub last commit" src="https://shieldcn.dev/github/last-commit/ArenRedd/wedding-album.svg?variant=secondary&mode=light" />
    </picture>
  </a>
  <a href="https://www.python.org">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/badge/Python-3.11%2B-blue.svg?variant=secondary&logo=python&mode=dark" />
      <img alt="Python 3.11+" src="https://shieldcn.dev/badge/Python-3.11%2B-blue.svg?variant=secondary&logo=python&mode=light" />
    </picture>
  </a>
  <a href="https://opencv.org">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/badge/OpenCV-YuNet_%2B_SFace-green.svg?variant=secondary&logo=opencv&mode=dark" />
      <img alt="OpenCV YuNet + SFace" src="https://shieldcn.dev/badge/OpenCV-YuNet_%2B_SFace-green.svg?variant=secondary&logo=opencv&mode=light" />
    </picture>
  </a>
  <a href="https://github.com/ArenRedd/wedding-album">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/badge/Mode-Offline_Ready-emerald.svg?variant=secondary&mode=dark" />
      <img alt="Offline Ready" src="https://shieldcn.dev/badge/Mode-Offline_Ready-emerald.svg?variant=secondary&mode=light" />
    </picture>
  </a>
</p>

AI-assisted, **fully local** Indian-wedding album design and print rendering.

<p align="center">
  <img src="https://media0.giphy.com/media/zOvBKUUEERdNm/giphy.gif" width="380" alt="Sorting thousands of wedding photos automatically" />
</p>

The pipeline ingests the photographer's original files, analyses each photo, picks the
best set, arranges them into face-safe, spine-clear 12×36″ spreads, and exports
print-ready 300 DPI JPEG/TIFF/PDF pages. **Originals are never regenerated or
uploaded** — the AI edits previews, the renderer always composites the original files.

## Demo Output (12×36″ 300 DPI Spreads & Review Gallery)

<p align="center">
  <img src="docs/demo.gif" width="900" alt="wedding-album rendered 12x36 spreads and review gallery" />
</p>

> **Interactive Architecture:** Click the diagram below to launch the [live interactive architecture explorer](https://arenredd.github.io/wedding-album/architecture.html), or read [architecture.md](architecture.md).

<p align="center">
  <a href="https://arenredd.github.io/wedding-album/architecture.html">
    <img src="docs/architecture-demo.gif" width="900" alt="wedding-album interactive architecture diagram" />
  </a>
</p>

```
originals ──► ingest ──► analyze ──► select ──► design ──► render ──► album/
 (RAW/JPG)   scan+EXIF  quality       dedupe     templates   300 dpi    page-NN.jpg
             1280px      faces        importance  face-safe    JPEG      album.pdf
             previews    phash        event order  spine-safe   TIFF      review/index.html
                         scene
                         (heuristic | ollama | nim)
```

## Requirements (Arch Linux)

- Python 3.11+ (tested on Python 3.14 inside a `.venv`)
- `libraw` for RAW (CR3/NEF/ARW) decode via `rawpy`:

  ```bash
  sudo pacman -S libraw
  ```

  If `rawpy` cannot read a file, the decoder falls back to `darktable-cli`, then `dcraw`.

- Optional network vision backends: [Ollama](https://ollama.com) (local) or an NVIDIA
  NIM API key (`NVIDIA_API_KEY`) for the hosted `meta/llama-3.2-11b-vision-instruct`
  endpoint. Neither is required — the default `heuristic` analyzer is fully offline.

## Install

```bash
cd wedding-album
python -m venv .venv
./.venv/bin/pip install -e ".[dev]"     # deps: numpy, opencv-python-headless, pillow,
                                        #       img2pdf, rawpy  (+ pytest for dev)
./.venv/bin/wedding-album --version
```

> OpenCV 5 ships no bundled Haar cascades, so face models (`YuNet`, `SFace`, Haar)
> are bundled in `wedding_album/data/` and loaded from there — no extra download.

## Demo drive

```bash
./.venv/bin/python scripts/make_demo_data.py /tmp/wedding-source   # 97 synthetic photos
./.venv/bin/wedding-album init /tmp/wedding-project --name "Poonam & Arjun"
./.venv/bin/wedding-album pipeline /tmp/wedding-project /tmp/wedding-source \
    --formats jpg,pdf
./.venv/bin/wedding-album report /tmp/wedding-project
```

Expected result on the demo set: 97 ingested → **84 selected** (13 near-duplicates
dropped) → **21 spreads** → 21 pages rendered 10800×3600 @300dpi + `album.pdf`.

## Real photos — workflow

Each step is a separate command so you can edit `project.json` between stages:

```bash
./.venv/bin/wedding-album init   /tmp/wedding-project --name "Poonam & Arjun"
./.venv/bin/wedding-album ingest /tmp/wedding-project /path/to/SD_CARD/DCIM
./.venv/bin/wedding-album analyze /tmp/wedding-project
./.venv/bin/wedding-album select  /tmp/wedding-project
./.venv/bin/wedding-album design  /tmp/wedding-project [--pages 24]
./.venv/bin/wedding-album render  /tmp/wedding-project [--formats jpg,pdf]
./.venv/bin/wedding-album review  /tmp/wedding-project          # opens album/review/
./.venv/bin/wedding-album report  /tmp/wedding-project
```

One step: `pipeline <project> <source> --formats jpg,pdf,tiff` runs it all.

### Who is the bride/groom?

Identity is *auto-assigned* from SFace face embeddings: faces cluster, and the two
largest clusters become bride + groom (used as a layout bonus — bride/groom get the
hero slots). If the auto guess is wrong, pin it manually and re-analyze:

```bash
./.venv/bin/wedding-album tag-bride /tmp/wedding-project "2_Mehendi/IMG_0017.jpg"
./.venv/bin/wedding-album tag-groom /tmp/wedding-project "3_Haldi/IMG_0022.jpg"
./.venv/bin/wedding-album analyze  /tmp/wedding-project
```

### Vision backends (optional)

`project.json → "analyzer": "heuristic" | "ollama" | "nim"`

| backend | when to use |
|---|---|
| `heuristic` | default; offline, fast, needs nothing (quality, faces, scene heuristics) |
| `ollama` | you run a local vision model (`llama3.2-vision`) — private, slower |
| `nim` | NVIDIA hosted free endpoint — strongest scene/bride/groom understanding; needs `NVIDIA_API_KEY`, uploads 1280 px previews to NVIDIA |

For NIM no registration tooling is needed — just export the key:

```bash
export NVIDIA_API_KEY=nvapi-…
```

## Outputs & formats

```
project/
  project.json      ← all settings (edit between steps)
  originals.json    ← ingest results (EXIF, preview paths)
  analysis.json     ← per-photo quality/faces/scene/identity
  selected.json     ← importance-ordered, deduped pick
  plan.json         ← spreads, slots, face-safe normalized crops
  previews/         ← 1280px JPEGs (what the AI looks at)
  thumbnails/       ← ~256px (review gallery)
  album/
    page-01.jpg …   ← full render, e.g. 10800×3600 @ 300 DPI
    album.pdf       ← img2pdf-packed pages
    album.tiff      ← one TIFF per page when requested
    review/         ← interactive gallery + report.md
```

Formats: `12×36″` (10800×3600), `12×30″` (9000×3600), `12×18″` (5400×3600) — set
`"format"` in `project.json`.

## Config reference (`project.json`)

| key | default | meaning |
|---|---|---|
| `format` | `12x36` | canvas size |
| `dpi` | `300` | print resolution |
| `pages` | `auto` | force spread count, or auto-derive |
| `background` | `ivory` | `ivory`/`white`/`black`/`maroon`/`charcoal`/`#hex`/`gradient:#a#b` |
| `gap_mm` | `2.0` | gutter between photos |
| `margin_mm` | `0.0` | page margin |
| `spine_mm` | `8.0` | book gutter (photos never cross it) |
| `footer` / `footer_pages` | `true` | gold footer line + optional page numbers |
| `min_slots_per_spread` / `max_slots_per_spread` | `2` / `6` | photos per page |
| `order` | `events` | `events` / `chronological` / `name` |
| `preview_max_side` / `preview_quality` | `1280` / `85` | preview JPEG settings |
| `analyzer` | `heuristic` | `heuristic` / `ollama` / `nim` |
| `dedupe_threshold` | `8` | pHash Hamming distance = near-dup |
| `cluster_cosine_min` | `0.30` | face-cluster merge threshold |
| `min_face_conf` | `0.60` | YuNet face detection confidence |
| `fit_pad` / `fit_focal_y` | `0.06` / `0.42` | face-safe crop tuning |
| `crop_min_keep` | `0.70` | minimum fraction of pix kept per crop |
| `bride_keys` / `groom_keys` | `[]` | manually-pinned identity keys |
| `auto_identify` | `true` | two-largest clusters → bride/groom |
| `scene_bonus` / `role_bonus` | … | importance weighting |
| `ollama` / `nim` | … | vision backend endpoints |

## CLI

```
init tag-bride tag-groom ingest analyze select design render
pipeline review report status --help
```

## Testing

```bash
./.venv/bin/python -m pytest -q
```

Unit tests cover pHash/Hamming, face-safe `fit_crop`, scene classifier, templates
(spine clearance), planner (single placement, aspect-faithful crops, windowed
chronology), quality metrics, vision-JSON parsing, importance/dedupe/sequencing,
plus an end-to-end pipeline run on small synthetic data (init→render, verifies page
size ≥ 300dpi and spine safety).

## Notes / limitations

- Designed to run on a modest laptop (~8 GB RAM) in `heuristic` mode; YuNet+SFace are
  the two heavier passes (OpenCV, single-threaded) — analysis of ~500 photos takes a
  few minutes.
- The 11B local vision model via NIM container is too heavy to run locally here; use
  the hosted endpoint or a local Ollama model instead.
- `background`/`footer` are aesthetic presets: trim happens at the print shop — pages
  are laid out for a book with an 8 mm spine gutter by default.
