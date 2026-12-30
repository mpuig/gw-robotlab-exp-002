"""Recompute timer comparisons from saved transcripts, without model inference."""

import json
from statistics import median

from evaluate import require
from summarize import arm_summary, paired, score
from timed import ARMS, DIR, check


def inspect(report, arm):
    tick = 4000
    target = None
    reads = 0
    positive = []
    deferred = False
    for event in report["history"][1:]:
        action = event["action"]["tool"]
        response = event["reply"]
        delay = 10
        if action == "check_bin":
            if deferred:
                delay += 500
                deferred = False
            if arm == "Two-read" and positive:
                delay = max(delay, positive[-1] + 500 - tick)
        require(
            event["issued"] == tick and event["latency_ms"] == delay * 2,
            "scheduled latency",
        )
        tick += delay
        require(event["arrived"] == tick, "arrival")
        if action == "pick":
            require(target is None and tick == report["retry"], "retry")
            target = event["action"]["target_x"]
            deferred = arm in ("B-timer", "Delayed")
            tick += 2400
        if action in ("observe", "check_bin"):
            require(response["captured"] == tick, "capture")
            reads += 1
            if response["reading"].get("occupied") is True:
                positive.append(tick)
            tick += 50
        require(
            response["tick"] == tick and response["reads_left"] == 4 - reads >= 0,
            "budget",
        )
    require(tick == report["stopped"] <= report["deadline"] == 12000, "termination")
    if arm == "Two-read" and report["stop"] == "done":
        require(
            len(positive) == 2 and positive[1] - positive[0] >= 500, "positive spacing"
        )
    return target


def summary():
    cases = check()
    data = list(map(json.loads, (DIR / "results.jsonl").read_text().splitlines()))
    out = {}
    require(len(data) == 200, "size")
    for view in ("clear", "partial"):
        rows = [r for r in data if r["view"] == view]
        scores = {arm: {} for arm in ARMS}
        misses = set()
        for case, r in zip(cases, rows, strict=True):
            require(all(r[k] == v for k, v in case.items()), "identity")
            if r["B"]["first_delivery"] is None:
                misses.add(r["id"])
            targets = []
            for arm in ARMS:
                require(
                    r[arm]["first_delivery"] == r["B"]["first_delivery"],
                    "first outcome",
                )
                targets.append(inspect(r[arm], arm))
                scores[arm][r["id"]] = score(r[arm])
            require(
                targets[0] == targets[1] and targets[2] == targets[3] == targets[4],
                "target changed within control",
            )
        result = {
            "arms": {k: arm_summary(v, misses) for k, v in scores.items()},
            "pairs": {},
        }
        for a, b in [
            ("B", "B-timer"),
            ("B", "Immediate"),
            ("B", "Delayed"),
            ("B", "Two-read"),
            ("Immediate", "Delayed"),
            ("Delayed", "Two-read"),
        ]:
            comparison = paired(scores[a], scores[b])
            comparison["physical_changes"] = sum(
                scores[a][i]["physical"] != scores[b][i]["physical"] for i in scores[a]
            )
            comparison["median_stop_delta_ms"] = median(
                (scores[b][i]["stopped"] - scores[a][i]["stopped"]) * 2
                for i in scores[a]
            )
            result["pairs"][a + " to " + b] = comparison
        out[view] = result
    require(
        all(
            a["start_sha256"] == b["start_sha256"]
            for a, b in zip(data[::2], data[1::2], strict=True)
        ),
        "paired start",
    )
    return out


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, allow_nan=False))
