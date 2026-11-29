import numpy as np
from PIL import Image

from wedding_album.analysis.quality import clip_fractions, mean_saturation, quality_metrics, sharpness_variance


def _np_img(values, size=(480, 640)):
    arr = np.zeros((*size, 3), dtype=np.uint8)
    if isinstance(values, np.ndarray) and values.shape != arr.shape:
        values = np.resize(values, arr.shape)
    arr[:] = values
    return arr


def test_sharpness_detects_focus_difference():
    flat = np.full((480, 640, 3), 128, dtype=np.uint8)
    rng = np.random.default_rng(3)
    noise = rng.integers(0, 255, (480, 640, 3), dtype=np.uint8)
    assert sharpness_variance(flat) < sharpness_variance(noise)


def test_clip_fractions_detects_overexposure():
    white = np.full((100, 100, 3), 255, dtype=np.uint8)
    hi, lo = clip_fractions(white)
    assert hi > 0.95
    mid = np.full((100, 100, 3), 120, dtype=np.uint8)
    assert clip_fractions(mid)[0] < 0.05


def test_saturation_contrast():
    gray = np.full((200, 200, 3), 100, dtype=np.uint8)
    rng = np.random.default_rng(0).integers(0, 255, (200, 200, 3), dtype=np.uint8)
    assert mean_saturation(gray) < mean_saturation(rng)


def test_quality_metrics_smoke():
    rng = np.random.default_rng(1)
    m = quality_metrics(Image.fromarray(_np_img(rng.integers(0, 255, (300, 400, 3), dtype=np.uint8))))
    assert set(("sharpness", "clipped_high", "clipped_low", "saturation", "composition")) <= set(m)
    for k in ("clipped_high", "clipped_low", "saturation", "composition"):
        assert 0.0 <= m[k] <= 1.0