"""Check the evaluation set and its metrics without calling the API."""
import json
from types import SimpleNamespace

from evals.run import HERE, predicted_status, summarise


def item(name, status, verified=True):
    return SimpleNamespace(requirement=name, status=status, evidence_verified=verified)


def test_cases_are_well_formed():
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        assert set(case["expected"].values()) <= {"met", "partial", "missing"}


def test_keyword_matches_whole_word_start():
    requirements = [item("Django", "met"), item("Go", "missing")]
    assert predicted_status(requirements, "go") == "missing"
    assert predicted_status(requirements, "rust") is None


def test_summary_metrics():
    def run(score, predicted):
        result = SimpleNamespace(match_score=score, requirements=[item("Python", "met"), item("Go", "met", False)])
        return {"id": "a", "labels": [("met", "met"), ("missing", predicted)], "result": result}

    report = summarise([run(50, "met"), run(80, "missing")])
    assert report["requirement_accuracy"] == 0.75
    assert report["false_met_rate"] == 0.5
    assert report["quotes_verified"] == 0.5
    assert report["mean_match_score_spread"] == 30
