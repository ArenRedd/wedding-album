from __future__ import annotations

import numpy as np
from PIL import Image

_DCT_BASIS: dict[int, np.ndarray] = {}


def _dct_basis(n: int) -> np.ndarray:
    if n not in _DCT_BASIS:
        k = np.arange(n)[:, None]
        x = np.arange(n)[None, :]
        basis = np.cos(np.pi / n * (x + 0.5) * k)
        basis[0] *= np.sqrt(1 / n)
        basis[1:] *= np.sqrt(2 / n)
        _DCT_BASIS[n] = basis.astype(np.float32)
    return _DCT_BASIS[n]


def phash(image: Image.Image, hash_size: int = 8) -> str:
    """DCT-based perceptual hash (32x32 downscale -> 64-bit hex string)."""
    gray = np.asarray(image.convert("L").resize((32, 32), Image.LANCZOS), dtype=np.float32)
    d = _dct_basis(32)
    dct = d @ gray @ d.T
    low = dct[:hash_size, :hash_size]
    mean = float(low[1:, 1:].mean()) if low.size > 1 else float(low[0, 0])
    bits = low.flatten() > mean
    hex_str = []
    for i in range(0, len(bits) - 3, 4):
        nibble = sum(int(bits[i + j]) << (3 - j) for j in range(4))
        hex_str.append(f"{nibble:x}")
    return "".join(hex_str)


def hamming(a: str, b: str) -> int:
    if len(a) != len(b):
        return 10**4
    return sum(bin(int(x, 16) ^ int(y, 16)).count("1") for x, y in zip(a, b))


def cluster_phash_duplicates(entries: list[tuple[str, str]], threshold: int = 8) -> dict[str, str]:
    """entries = [(key, phash)]; returns {key: representative_key} for each entry."""
    reps: list[tuple[str, str]] = []
    dup_of: dict[str, str] = {}
    for key, h in entries:
        if not h:
            dup_of[key] = key
            continue
        matched = None
        for rep_key, rep_h in reps:
            if hamming(h, rep_h) <= threshold:
                matched = rep_key
                break
        if matched is None:
            reps.append((key, h))
            dup_of[key] = key
        else:
            dup_of[key] = matched
    return dup_of