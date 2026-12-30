"""Post hoc: replay C's recorded actions at 20 ms. No live model, no new decisions."""

import json
from collections import Counter
from pathlib import Path

from workcell import Session, prepare


def run():
    rows = (
        (Path(__file__).parent / "evidence/live-dev/results.jsonl")
        .read_text()
        .splitlines()
    )
    changes = Counter()
    for row in map(json.loads, rows):
        live = row["report"]
        session = Session(prepare(row["offset_mm"]), row["view"], row["seed"])
        mismatch = False
        for entry in live["history"][1:]:
            response = session.request(entry["action"], latency_ms=20)
            mismatch |= response.get("reading") != entry["reply"].get("reading")
            if response["stop"]:
                break
        if session.stop is None:
            print(row["offset_mm"], row["view"], "censored: out of actions")
            continue
        replay = session.finish()
        before = live["claim"] or live["stop"]
        after = replay["claim"] or replay["stop"]
        changes[before, after] += 1
        print(
            row["offset_mm"],
            row["view"],
            before,
            after,
            replay["delivery"],
            replay["stopped"],
            "different reading:",
            mismatch,
        )
    print(changes)


if __name__ == "__main__":
    run()
