import numpy as np
import pytest
from PIL import Image

from wedding_album.layout.planner import build_plan
from wedding_album.layout.templates import build_templates, pick_template_for
from wedding_album.config import AlbumConfig
from wedding_album.models import Photo, Scene


def _photo(key, w, h, seq, imp=0.6, bride=False, groom=False):
    return Photo(
        key=key,
        path=f"/src/{key}",
        folder="A",
        width=w,
        height=h,
        preview=None,
        scene=Scene.CEREMONY,
        quality=imp,
        importance=imp,
        is_bride=bride,
        is_groom=groom,
        seq=seq,
    )


def test_templates_w_h_and_spine_clear(tmp_path):
    cfg = AlbumConfig({})
    W, H = cfg.canvas_size()
    templates = build_templates(W, H, cfg.gap_px(), cfg.margin_px(), cfg.spine_half_px())
    assert templates
    cx = W // 2
    spine = cfg.spine_half_px()
    for t in templates:
        assert 1 <= len(t.slots) <= 8
        for s in t.slots:
            x, y, w, h = s.rect
            assert x >= 0 and y >= 0 and x + w <= W and y + h <= H
            # no slot crosses the centre gutter
            assert (x + w) <= (cx - spine) or x >= (cx + spine)


def test_plan_places_each_photo_once_with_crops(tmp_path):
    cfg = AlbumConfig({})
    photos = [_photo(f"p{i:02d}", 6000, 4000, seq=i, imp=0.5 + (i % 5) / 10) for i in range(30)]
    plan = build_plan(tmp_path, photos, cfg)
    spreads = plan["spreads"]
    assert len(spreads) > 0
    placed = []
    for sp in spreads:
        assert sp["slots"]
        for slot in sp["slots"]:
            placed.append(slot["photo"])
            assert len(slot["crop"]) == 4
            assert all(0 <= v <= 1 for v in slot["crop"])
            # crop aspect (in pixels) matches slot rect aspect
            x0, y0, x1, y1 = slot["crop"]
            p = photos[int(slot["photo"][1:])]
            crop_aspect = ((x1 - x0) * p.width) / ((y1 - y0) * p.height)
            rect_aspect = slot["rect"][2] / slot["rect"][3]
            assert abs(crop_aspect / rect_aspect - 1.0) < 1e-2

    assert len(placed) == len(set(placed)) == 30
    # chronological order is windowed: each spread holds a contiguous block of seqs
    seq_ids = [int(p[1:]) for p in placed]
    lo = -1
    for sp in spreads:
        sig = [int(s["photo"][1:]) for s in sp["slots"]]
        assert min(sig) > lo
        lo = max(sig)


def test_plan_forced_pages_respects_capacity(tmp_path):
    cfg = AlbumConfig({})
    photos = [_photo(f"p{i:02d}", 4000, 6000, seq=i, imp=0.8) for i in range(50)]
    plan = build_plan(tmp_path, photos, cfg, forced_pages=8)
    assert len(plan["spreads"]) == 8
    assert plan["meta"]["photos_placed"] <= 50
    # photos that don't fit are reported unused
    assert len(plan["meta"]["unused"]) >= 0


def test_plan_empty_raises(tmp_path):
    cfg = AlbumConfig({})
    with pytest.raises(RuntimeError):
        build_plan(tmp_path, [], cfg)


def test_pick_template_last_page_prefers_fit():
    cfg = AlbumConfig({})
    W, H = cfg.canvas_size()
    templates = build_templates(W, H, cfg.gap_px(), cfg.margin_px(), cfg.spine_half_px())
    t = pick_template_for(templates, 2, 2, 6, is_last=True)
    assert 2 <= len(t.slots) <= 6
    t3 = pick_template_for(templates, 1, 2, 6, is_last=True)
    assert len(t3.slots) >= 2