"""Export or replay all recorded branches offline. Never submits API requests."""

import argparse
import hashlib
import json
import sqlite3
from concurrent.futures import ProcessPoolExecutor

import live_dev
from evaluate import LOCK, ROOT, RUN, fast, require, sha, verify
from paired_dev import load_rules
from rules import supervisor_a, supervisor_b
from workcell import Session, prepare

RESULTS = ROOT / "evidence/v1/results.jsonl"


def read(path):
    return json.loads(path.read_text())


def normalized(obj):
    return json.loads(json.dumps(obj, allow_nan=False))


def export(cases):
    require(
        read(RUN / "complete.json")
        == {"branches": 200, "seal": sha(LOCK / "seal.json")},
        "incomplete inventory",
    )
    db = sqlite3.connect(f"file:{RUN.parent}/openai-budget.sqlite?mode=ro", uri=True)
    charges = dict(
        db.execute("SELECT label,cost FROM spend WHERE label LIKE 'formal-%'")
    )
    db.close()
    rows = []
    for case in cases:
        stem = case["id"]
        for view in ("clear", "partial"):
            folder = RUN / f"{stem}-{view}"
            row = dict(
                case,
                view=view,
                **read(folder / "result.json"),
                **read(folder / "rules.json"),
                **read(folder / "controls.json"),
            )
            require(
                row["start_sha256"] == sha(RUN / f"{stem}.json"), "archive snapshot"
            )
            for i, (call, h) in enumerate(
                zip(row["calls"], row["C"]["history"][1:], strict=True)
            ):
                require(
                    read(folder / f"{i}.json") == {"meta": call, "action": h["action"]},
                    "response record",
                )
                require(
                    charges.pop(f"formal-{folder.name}-{i}")
                    == call["micro_usd_uncached"],
                    "ledger",
                )
            rows.append(row)
    require(not charges, "unmatched charges")
    RESULTS.parent.mkdir(exist_ok=True)
    with RESULTS.open("x") as out:
        for row in rows:
            print(
                json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False),
                file=out,
            )


def replay(row):
    start = prepare(row["offset_mm"])
    state = {
        "state": start.state.hex(),
        "entered": start.entered,
        "verified": start.verified,
        "events": start.events,
    }
    digest = hashlib.sha256(
        (json.dumps(state, sort_keys=True) + "\n").encode()
    ).hexdigest()
    require(digest == row["start_sha256"], "snapshot readback")

    def fresh():
        return Session(start, row["view"], row["seed"])

    calls = row["calls"]
    require(
        len(calls) == len(row["C"]["history"]) - 1 and 1 <= len(calls) <= 6,
        "call count",
    )
    for arm in ("A", "B", "C", "B-delay"):
        session = fresh()
        prompt = {"initial": session.status(), "actions": []}
        agent = None
        if arm != "C":
            agent = (supervisor_a if arm == "A" else supervisor_b).supervise()
            expected = next(agent)
        for i, entry in enumerate(row[arm]["history"][1:]):
            # The archive sorted keys; restore the tool-first wire schema.
            action = {"tool": entry["action"]["tool"], **entry["action"]}
            latency = 20
            if arm == "C":
                call = calls[i]
                require(call["model"] == live_dev.MODEL, "model")
                require(
                    call["body_sha256"]
                    == hashlib.sha256(live_dev.payload(prompt)).hexdigest(),
                    "prompt",
                )
                require(
                    0 <= call["cached"] <= call["input"]
                    and 0 <= call["reasoning"] <= call["output"] <= live_dev.MAX_OUTPUT,
                    "tokens",
                )
                require(
                    call["micro_usd_uncached"]
                    == call["input"] * 8 + call["output"] * 40,
                    "price",
                )
                latency = call["elapsed_ms"]
            else:
                require(action == expected, "rule action")
                if arm == "B-delay":
                    latency = calls[min(i, len(calls) - 1)]["elapsed_ms"]
            reply = session.request(action, latency_ms=latency)
            require(reply == entry["reply"], "tool result")
            prompt["actions"].append([action, reply])
            if agent and not reply["stop"]:
                expected = agent.send(reply)
        require(normalized(session.finish()) == row[arm], arm)
    require(normalized(fast(fresh(), row["C"])) == row["C-fast"], "fast replay")
    return len(calls)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--export",
        action="store_true",
        help="maintainer: export from local runs and ledger",
    )
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=3)
    args = parser.parse_args()
    cases = verify()
    load_rules()
    if args.export:
        export(cases)
    rows = list(map(json.loads, RESULTS.read_text().splitlines()))
    keys = [dict(c, view=v) for c in cases for v in ("clear", "partial")]
    for row, key in zip(rows, keys, strict=True):
        require(all(row[k] == v for k, v in key.items()), "coverage")
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        n = sum(pool.map(replay, rows))
    print(f"{len(rows)} branches, {n} recorded API actions checked offline")


if __name__ == "__main__":
    main()
