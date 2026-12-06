"""The robustness check runs every transform and reports flips."""

from tests.conftest import art_image
from scripts.robustness_check import TRANSFORMS, check_image, summarize


def test_robustness_check_covers_every_transform(tmp_path):
    path = tmp_path / "art.png"
    art_image((300, 200)).save(path)

    rows = check_image(path, medium="unknown")

    assert [r["transform"] for r in rows] == list(TRANSFORMS)
    assert all(r["error"] == "" and isinstance(r["flipped"], bool) for r in rows)
    summary = summarize(rows)
    assert set(summary) == set(TRANSFORMS)
    assert all(0.0 <= s["flipRate"] <= 1.0 for s in summary.values())
