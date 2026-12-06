"""The robustness check runs every transform and reports flips."""

import numpy as np
from PIL import Image

from scripts.robustness_check import TRANSFORMS, check_image, summarize


def test_robustness_check_covers_every_transform(tmp_path):
    rng = np.random.default_rng(1)
    path = tmp_path / "art.png"
    Image.fromarray(rng.integers(0, 256, (200, 300, 3), dtype=np.uint8)).save(path)

    rows = check_image(path, medium="unknown")

    assert [r["transform"] for r in rows] == list(TRANSFORMS)
    assert all(r["error"] == "" and isinstance(r["flipped"], bool) for r in rows)
    summary = summarize(rows)
    assert set(summary) == set(TRANSFORMS)
    assert all(0.0 <= s["flipRate"] <= 1.0 for s in summary.values())
