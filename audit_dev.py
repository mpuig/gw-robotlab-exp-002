"""Check development coverage and timing, then summarize paired outcomes."""

import json
import sys
from collections import Counter
from pathlib import Path


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def audit(report):
    history = report["history"]
    check(
        history[0] == {"tool": "pick", "target_x": 0, "started": 0, "returned": 4000},
        "initial pick",
    )
    tick = 4000
    reads = 0
    retry = None
    for entry in history[1:]:
        action = entry["action"]["tool"]
        reply = entry["reply"]
        check(
            entry["latency_ms"] == 20
            and entry["issued"] == tick
            and entry["arrived"] == tick + 10,
            "decision delay",
        )
        tick += 10
        if action in ("observe", "check_bin"):
            reads += 1
            check(reply["captured"] == tick and reads <= 4, "sensor budget")
            tick += 50
        elif action == "pick":
            check(retry is None and -100 <= entry["action"]["target_x"] <= 60, "retry")
            retry = tick
            tick += 2400
        else:
            check(
                action == report["stop"] in ("request_help", "done")
                and entry is history[-1],
                "termination",
            )
        check(
            reply["tick"] == tick
            and reply["reads_left"] == 4 - reads
            and reply["picks_left"] == int(retry is None),
            "reply",
        )
    check(
        report["stopped"] == tick < report["deadline"] == 12000
        and report["retry"] == retry
        and history[-1]["reply"]["stop"] == report["stop"],
        "end",
    )
    verified = report["delivery"]
    check(
        [t for t, event in report["events"] if event == "verified"]
        == ([] if verified is None else [verified]),
        "verification",
    )
    check(
        report["first_delivery"]
        == (verified if verified is not None and verified <= 4000 else None),
        "first verdict",
    )
    claim = None
    if report["stop"] == "done":
        claim = (
            "false" if verified is None else "early" if tick < verified else "verified"
        )
    check(claim == report["claim"], "claim")
    return reads


def summarize(path):
    rows = [json.loads(s) for s in path.read_text().splitlines()]
    expected = {
        (seed, x, v)
        for seed, x in enumerate((-18, -12, 0, 12, 18))
        for v in ("clear", "partial")
    }
    counts = {"a": Counter(), "b": Counter()}
    for row in rows:
        expected.remove((row["seed"], row["offset_mm"], row["view"]))
        outcomes = []
        for arm, c in counts.items():
            r = row[f"supervisor_{arm}.py"]
            c["reads"] += audit(r)
            success = r["delivery"] is not None and r["stop"] == "done"
            c["unassisted"] += success
            c["recovered"] += success and r["first_delivery"] is None
            c["physical"] += r["delivery"] is not None
            c["retries"] += r["retry"] is not None
            c[r["claim"] or r["stop"]] += 1
            outcomes.append(r["claim"] or r["stop"])
        check(
            row["supervisor_a.py"]["first_delivery"]
            == row["supervisor_b.py"]["first_delivery"],
            "first pick mismatch",
        )
        print(row["offset_mm"], row["view"], *outcomes)
    check(not expected, "coverage")
    for arm, c in counts.items():
        print(arm, dict(c))


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
