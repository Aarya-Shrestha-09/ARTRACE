"""Score breakdown and 1.0-10.0 grade."""

import random

import pytest

from analysis_engine.analyzer import (
    _METRIC_BOUNDS,
    _build_breakdown,
    _compute_scores,
    grade_band,
    grade_from_human_consistency,
)

ADMIN = {"X-Admin-Key": "test-admin-key"}


def _random_metrics(seed: int) -> dict[str, float]:
    rng = random.Random(seed)
    # Go a little past the bounds so clamping is exercised too.
    return {k: rng.uniform(lo - 0.2 * (hi - lo), hi + 0.2 * (hi - lo)) for k, (lo, hi) in _METRIC_BOUNDS.items()}


@pytest.mark.parametrize("seed", range(40))
def test_breakdown_adds_up_and_matches_verdict(seed):
    metrics = _random_metrics(seed)
    scores = _compute_scores(metrics, "oil", "human")
    b = _build_breakdown(metrics, scores)

    assert 1.0 <= b["grade"] <= 10.0
    assert b["grade"] == grade_from_human_consistency(scores["humanConsistency"])
    # Contributions explain the whole grade: 5.5 + sum of impacts = grade.
    assert 5.5 + sum(m["gradeImpact"] for m in b["metrics"]) == pytest.approx(b["grade"], abs=0.06)
    assert len(b["metrics"]) == len(_METRIC_BOUNDS)
    for m in b["metrics"]:
        assert m["reason"]
        assert m["leansToward"] in {"human", "ai", "neither"}
        if m["leansToward"] == "human":
            assert m["gradeImpact"] > 0
        if m["leansToward"] == "ai":
            assert m["gradeImpact"] < 0
    # A firm verdict always sits in a matching band.
    if scores["overallAssessment"] == "structurally_consistent_with_human":
        assert b["gradeBand"].endswith("human_like")
    if scores["overallAssessment"] == "structurally_consistent_with_ai":
        assert b["gradeBand"].endswith("ai_like")
    assert b["experimental"] is True


@pytest.mark.parametrize(
    ("hc", "grade", "band"),
    [
        (100.0, 10.0, "strongly_human_like"),
        (80.0, 8.2, "strongly_human_like"),
        (60.0, 6.4, "leans_human_like"),
        (59.9, 6.4, "inconclusive"),
        (50.0, 5.5, "inconclusive"),
        (40.1, 4.6, "inconclusive"),
        (40.0, 4.6, "leans_ai_like"),
        (20.0, 2.8, "strongly_ai_like"),
        (0.0, 1.0, "strongly_ai_like"),
    ],
)
def test_grade_scale_edges(hc, grade, band):
    assert grade_from_human_consistency(hc) == grade
    assert grade_band(hc)[0] == band


def test_api_returns_breakdown_and_grade(client, test_image_file):
    r = client.post("/api/analyze", files={"image": test_image_file},
                    data={"declaredOrigin": "human", "medium": "oil"})
    assert r.status_code == 200
    data = r.json()
    assert 1.0 <= data["scores"]["grade"] <= 10.0
    b = data["breakdown"]
    assert b["grade"] == data["scores"]["grade"]
    assert len(b["metrics"]) == 11
    assert b["summary"].startswith(f"Grade {b['grade']:.1f} out of 10")

    stored = client.get(f"/api/reports/{data['reportId']}", headers=ADMIN).json()
    assert stored["breakdown"] == b
    listed = client.get("/api/reports", headers=ADMIN).json()
    assert listed[0]["grade"] == b["grade"]
