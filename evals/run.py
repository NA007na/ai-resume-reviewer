"""Measure the reviewer against labelled cases. Calls the real Groq API.

    python -m evals.run --repeats 3
"""
import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from dotenv import load_dotenv
from groq import GroqError

from app.reviewer import Reviewer, ReviewError

HERE = Path(__file__).parent


def predicted_status(requirements, keyword):
    """Status of the requirement that mentions the keyword, or None if there isn't one."""
    pattern = re.compile(rf"\b{re.escape(keyword)}", re.IGNORECASE)
    for item in requirements:
        if pattern.search(item.requirement):
            return item.status
    return None


def summarise(runs):
    """runs: list of {"id", "labels": [(expected, predicted)], "result"}."""
    labels = [pair for run in runs for pair in run["labels"]]
    claims = [r for run in runs for r in run["result"].requirements if r.status != "missing"]
    scores = {}
    for run in runs:
        scores.setdefault(run["id"], []).append(run["result"].match_score or 0)
    return {
        "runs": len(runs),
        "requirement_accuracy": mean(e == p for e, p in labels) if labels else None,
        "false_met_rate": _rate([p == "met" for e, p in labels if e == "missing"]),
        "quotes_verified": _rate([r.evidence_verified for r in claims]),
        "mean_match_score_spread": mean(max(s) - min(s) for s in scores.values()) if scores else None,
    }


def _rate(values):
    return mean(values) if values else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--pause", type=float, default=5, help="seconds between calls")
    args = parser.parse_args()

    load_dotenv()
    reviewer = Reviewer()
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    runs, failures = [], 0
    for case in cases:
        for _ in range(args.repeats):
            try:
                result = reviewer.review(case["resume"], case["job_description"])
            except (GroqError, ReviewError) as exc:
                failures += 1
                print(f"{case['id']}: failed ({type(exc).__name__})")
                continue
            labels = [
                (expected, predicted_status(result.requirements, keyword))
                for keyword, expected in case["expected"].items()
            ]
            runs.append({"id": case["id"], "labels": labels, "result": result})
            correct = sum(e == p for e, p in labels)
            print(f"{case['id']}: {correct}/{len(labels)} correct, match {result.match_score}")
            time.sleep(args.pause)

    report = {"model": reviewer.model, "failed_runs": failures, **summarise(runs)}
    print(json.dumps(report, indent=2))
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    details = [{**run, "result": run["result"].model_dump()} for run in runs]
    (out / f"{stamp}.json").write_text(
        json.dumps({"summary": report, "runs": details}, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
