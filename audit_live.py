"""Offline only: reconstruct every public prompt, state transition and verdict."""

import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

from live_dev import MODEL, ROOT, payload
from workcell import Session, prepare


def require(ok, label):
    if not ok:
        raise ValueError(label)


def audit(path):
    for line in (ROOT / "evidence/live-dev/inputs.sha256").read_text().splitlines():
        digest, name = line.split()
        require(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name)
    rows = list(map(json.loads, path.read_text().splitlines()))
    paired = list(
        map(json.loads, (ROOT / "evidence/dev/pairs.jsonl").read_text().splitlines())
    )
    require(len(rows) == len(paired) == 10, "coverage")
    total = Counter()
    delays = []
    for row, ref in zip(rows, paired, strict=True):
        for name in ("offset_mm", "seed", "view", "start_sha256"):
            require(row[name] == ref[name], name)
        start = prepare(row["offset_mm"])
        require(hashlib.sha256(start.state).hexdigest() == row["start_sha256"], "start")
        session = Session(start, row["view"], row["seed"])
        h = {"initial": session.status(), "actions": []}
        r = row["report"]
        for call, entry in zip(row["calls"], r["history"][1:], strict=True):
            require(
                call["model"] == MODEL
                and hashlib.sha256(payload(h)).hexdigest() == call["body_sha256"],
                "request",
            )
            require(
                call["micro_usd_uncached"] == 8 * call["input"] + 40 * call["output"],
                "price",
            )
            for name in (
                "input",
                "output",
                "reasoning",
                "cached",
                "micro_usd_uncached",
            ):
                total[name] += call[name]
            delays.append(call["elapsed_ms"])
            reply = session.request(entry["action"], latency_ms=call["elapsed_ms"])
            require(reply == entry["reply"], "reply")
            h["actions"].append([entry["action"], reply])
            total["reads"] += entry["action"]["tool"] in ("observe", "check_bin")
        require(json.loads(json.dumps(session.finish())) == r, "report")
        require(
            r["first_delivery"] == ref["supervisor_a.py"]["first_delivery"], "reference"
        )
        total[r["claim"] or r["stop"]] += 1
        total["retries"] += r["retry"] is not None
        total["physical"] += r["delivery"] is not None
        total["unassisted"] += r["delivery"] is not None and r["stop"] == "done"
        print(
            row["offset_mm"],
            row["view"],
            r["retry"],
            r["delivery"],
            r["stopped"],
            r["stop"],
            r["claim"],
        )
    print(dict(total))
    print(
        "API calls, elapsed ms (min, median, max), total ms:",
        len(delays),
        min(delays),
        statistics.median(delays),
        max(delays),
        sum(delays),
    )


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
