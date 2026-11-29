import numpy as np
import pytest
from PIL import Image

from wedding_album.models import FaceBox, Photo, Scene
from wedding_album.selection.scorer import compute_importance, mark_duplicates
from wedding_album.selection.sequencer import assign_sequence


def _photo(key, folder="A", w=6000, h=4000, taken=0, quality=0.6, phash="", faces=(), scene=None):
    return Photo(
        key=key,
        path=f"/src/{key}",
        folder=folder,
        width=w,
        height=h,
        taken=taken,
        quality=quality,
        phash=phash,
        faces=list(faces),
        scene=scene or Scene.UNKNOWN,
    )


def test_importance_boosts_roles_and_scenes():
    bonus = {"portrait": 0.10, "detail": 0.0}
    base = _photo("a", quality=0.5, scene=Scene.DETAIL)
    portrait = _photo("b", quality=0.5, scene=Scene.PORTRAIT)
    bride = _photo("c", quality=0.5, scene=Scene.DETAIL)
    bride.is_bride = True
    scores = [compute_importance(p, bonus, role_bonus=0.10) for p in (base, portrait, bride)]
    assert scores[1] > scores[0]
    assert scores[2] > scores[0]
    assert 0.0 <= max(scores) <= 1.0


def test_mark_duplicates_keeps_best_quality():
    records = [
        _photo("low", phash="aaaaaaaaaaaaaaaa", quality=0.40),
        _photo("high", phash="aaaaaaaaaaaaaaaa", quality=0.99),
    ]
    mark_duplicates(records, dedupe_threshold=4)
    high = next(r for r in records if r.key == "high")
    low = next(r for r in records if r.key == "low")
    assert high.duplicate_of is None
    assert low.duplicate_of == "high"


def test_sequence_events_groups_and_sorts():
    records = [
        _photo("p1", folder="02_Z", taken=10),
        _photo("p2", folder="01_A", taken=20),
        _photo("p3", folder="01_A", taken=5),
        _photo("p4", folder="03_B", taken=1),
    ]
    ordered = assign_sequence(records, order="events")
    assert [r.key for r in ordered] == ["p3", "p2", "p1", "p4"]


def test_sequence_chronological():
    records = [
        _photo("a", folder="x", taken=30),
        _photo("b", folder="y", taken=10),
        _photo("c", folder="z", taken=20),
    ]
    ordered = assign_sequence(records, order="chronological")
    assert [r.key for r in ordered] == ["b", "c", "a"]
    assert [r.seq for r in ordered] == [0, 1, 2]