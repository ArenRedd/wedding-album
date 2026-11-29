import pytest

from wedding_album.models import FaceBox, Scene
from wedding_album.analysis.classifier import classify_scene


def _f(x, y, w, h) -> FaceBox:
    return FaceBox(x=x, y=y, w=w, h=h)


def test_single_closeup_is_portrait():
    assert classify_scene([_f(0.4, 0.1, 0.3, 0.4)], 1, 500, 0.4) == Scene.PORTRAIT


def test_small_single_face_is_candid():
    assert classify_scene([_f(0.4, 0.4, 0.05, 0.06)], 1, 500, 0.4) == Scene.CANDID


def test_two_similar_overlap_is_couple():
    assert classify_scene([_f(0.4, 0.3, 0.15, 0.2), _f(0.45, 0.3, 0.15, 0.2)], 2, 500, 0.4) == Scene.COUPLE


def test_many_people_is_group():
    faces = [_f(0.05 + 0.1 * i, 0.3, 0.08, 0.1) for i in range(8)]
    assert classify_scene(faces, 8, 500, 0.4) == Scene.GROUP


def test_cluster_for_ceremony():
    faces = [_f(0.44, 0.3, 0.12, 0.16), _f(0.56, 0.3, 0.12, 0.16), _f(0.5, 0.5, 0.12, 0.16)]
    assert classify_scene(faces, 3, 500, 0.4) == Scene.CEREMONY


def test_low_saturation_no_faces_is_landscape():
    assert classify_scene([], 0, 300, 0.05) == Scene.LANDSCAPE