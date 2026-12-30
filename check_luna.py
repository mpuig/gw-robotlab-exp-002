"""Replay the Luna extension without making API calls, then compare matched branches."""

import argparse
import hashlib
import json
import sqlite3
from concurrent.futures import ProcessPoolExecutor

import luna
from check_v1 import RESULTS, normalized, read
from evaluate import LOCK, ROOT, fast, require, sha, verify
from summarize import api_summary, arm_summary, paired, score
from workcell import Session, prepare

DEST = ROOT / "evidence/luna"


def replay(pair):
    ref, row = pair
    for key in ("id", "seed", "view", "offset_mm", "start_sha256"):
        require(row[key] == ref[key], key)
    start = prepare(row["offset_mm"])

    def fresh():
        return Session(start, row["view"], row["seed"])

    session = fresh()
    history = {"initial": session.status(), "actions": []}
    for call, event in zip(row["calls"], row["L"]["history"][1:], strict=True):
        require(call["model"] == luna.MODEL, "model")
        require(
            call["body_sha256"] == hashlib.sha256(luna.payload(history)).hexdigest(),
            "prompt",
        )
        require(
            call["micro_usd_uncached"] == luna.price(call["input"], call["output"]),
            "price",
        )
        reply = session.request(event["action"], latency_ms=call["elapsed_ms"])
        require(reply == event["reply"], "reply")
        # The archive sorted keys; restore the tool-first wire schema.
        history["actions"].append(
            [{"tool": event["action"]["tool"], **event["action"]}, reply]
        )
    require(normalized(session.finish()) == row["L"], "verdict")
    require(ref["C"]["first_delivery"] == row["L"]["first_delivery"], "first")
    return fast(fresh(), row["L"])


def export(refs):
    require(
        read(luna.OUT / "complete.json")
        == {"branches": 200, "seal": sha(LOCK / "luna.json")},
        "completion",
    )
    db = sqlite3.connect(f"file:{ROOT}/runs/openai-budget.sqlite?mode=ro", uri=True)
    charges = dict(db.execute("SELECT label,cost FROM spend WHERE label LIKE 'luna-%'"))
    db.close()
    rows = []
    for ref in refs:
        folder = luna.OUT / (ref["id"] + "-" + ref["view"])
        data = read(folder / "result.json")
        for i, (call, event) in enumerate(
            zip(data["calls"], data["L"]["history"][1:], strict=True)
        ):
            require(
                read(folder / f"{i}.json") == {"meta": call, "action": event["action"]},
                "capture",
            )
            require(
                charges.pop(f"luna-{folder.name}-{i}") == call["micro_usd_uncached"],
                "ledger",
            )
        rows.append(
            {**{k: ref[k] for k in ("id", "view", "offset_mm", "seed")}, **data}
        )
    require(not charges, "ledger surplus")
    DEST.mkdir(exist_ok=True)
    with (DEST / "results.jsonl").open("x") as out:
        for row in rows:
            print(
                json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False),
                file=out,
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    cases = verify()
    require(read(LOCK / "luna.json") == luna.inputs(), "lock")
    refs = list(map(json.loads, RESULTS.read_text().splitlines()))
    require(
        [(r["id"], r["view"]) for r in refs]
        == [(r["id"], v) for r in cases for v in ("clear", "partial")],
        "coverage",
    )
    if args.export:
        export(refs)
    rows = list(map(json.loads, (DEST / "results.jsonl").read_text().splitlines()))
    with ProcessPoolExecutor(max_workers=3) as pool:
        for row, diagnostic in zip(
            rows, pool.map(replay, zip(refs, rows, strict=True)), strict=True
        ):
            row["L-fast"] = diagnostic
    results = {}
    for view in ("clear", "partial"):
        a = {r["id"]: score(r["C"]) for r in refs if r["view"] == view}
        subset = [r for r in rows if r["view"] == view]
        b = {r["id"]: score(r["L"]) for r in subset}
        f = {
            r["id"]: score(r["L-fast"]["report"])
            for r in subset
            if r["L-fast"]["report"] is not None
        }
        misses = {r["id"] for r in subset if r["L"]["first_delivery"] is None}
        results[view] = {
            "L": arm_summary(b, misses),
            "L-fast": arm_summary(f, misses),
            "censored": len(b) - len(f),
            "changed_reading": sum(r["L-fast"]["different_reading"] for r in subset),
            "Astra_to_Luna": paired(a, b),
            "api": api_summary([c for r in subset for c in r["calls"]]),
        }
    results["api"] = api_summary([c for r in rows for c in r["calls"]])
    if args.export:
        with (DEST / "summary.json").open("x") as out:
            json.dump(results, out, indent=2, allow_nan=False)
            out.write("\n")
    require(read(DEST / "summary.json") == results, "summary")
    print("Verified 200 Luna branches and fast replay diagnostics.")


if __name__ == "__main__":
    main()
