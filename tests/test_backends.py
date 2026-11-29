from wedding_album.analysis.backends import _parse_vision_response
from wedding_album.models import Scene


def test_parse_plain_json():
    v = _parse_vision_response('{"scene": "couple", "people": 2, "bride": true, "groom": true, "quality": 0.85}')
    assert v is not None and v.scene == Scene.COUPLE and v.bride and v.groom
    assert abs(v.quality - 0.85) < 1e-9


def test_parse_fenced_json():
    v = _parse_vision_response('```json\n{"scene": "ceremony", "people": 6, "note": "ritual"}\n```')
    assert v is not None and v.scene == Scene.CEREMONY and v.people == 6


def test_parse_extra_text_tolerated():
    v = _parse_vision_response('Here is the analysis: {"scene": "portrait", "bride": false, "groom": "yes", "quality": 1.2}')
    assert v is not None and v.scene == Scene.PORTRAIT
    assert v.groom is True
    assert 0.0 <= v.quality <= 1.0


def test_parse_invalid_returns_none():
    assert _parse_vision_response("no json here") is None
    assert _parse_vision_response("{broken") is None