"""Account for the stopped Luna run. Never submit, retry, or impute an action."""

import argparse
import json
import sqlite3
from concurrent.futures import ProcessPoolExecutor

import luna
from check_luna import replay
from check_v1 import RESULTS, read
from evaluate import LOCK, ROOT, RUN, require, save, verify
from summarize import api_summary, arm_summary, paired, score

DEST = ROOT / "evidence/luna-partial"


def export(cases):
    db = sqlite3.connect(f"file:{ROOT}/runs/openai-budget.sqlite?mode=ro", uri=True)
    charges = {
        k: (cost, res)
        for k, cost, res in db.execute(
            "SELECT label,cost,reserved FROM spend WHERE label LIKE 'luna-%'"
        )
    }
    db.close()
    rows = []
    for case in cases:
        for view in ("clear", "partial"):
            folder = luna.OUT / (case["id"] + "-" + view)
            row = {**case, "view": view}
            if (folder / "result.json").exists():
                row.update(read(folder / "result.json"))
                row["status"] = "complete"
            else:
                row["status"] = "interrupted" if folder.exists() else "not_started"
                row["prefix"] = []
            for i, path in enumerate(sorted(folder.glob("[0-5].json"))):
                record = read(path)
                cost, _ = charges.pop(f"luna-{folder.name}-{i}")
                require(cost == record["meta"]["micro_usd_uncached"], "charge")
                if row["status"] == "complete":
                    require(
                        record
                        == {
                            "meta": row["calls"][i],
                            "action": row["L"]["history"][1 + i]["action"],
                        },
                        "call",
                    )
                else:
                    row["prefix"].append(record)
            if folder.name == "P042-partial":
                require(
                    charges.pop("luna-P042-partial-0") == (None, 2720), "reservation"
                )
                row.update(status="no_complete_action", reserved_micro_usd=2720)
            rows.append(row)
    require(not charges, "unmatched requests")
    DEST.mkdir()
    with (DEST / "inventory.jsonl").open("x") as out:
        for row in rows:
            print(
                json.dumps(row, separators=(",", ":"), sort_keys=True, allow_nan=False),
                file=out,
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    cases = verify()
    require(read(LOCK / "luna.json") == luna.inputs(), "Luna lock")
    if args.export and not (DEST / "inventory.jsonl").exists():
        export(cases)
    inventory = list(
        map(json.loads, (DEST / "inventory.jsonl").read_text().splitlines())
    )
    refs = {}
    if RESULTS.exists():
        refs = {
            (r["id"], r["view"]): r
            for r in map(json.loads, RESULTS.read_text().splitlines())
        }
    expected = [
        dict(case, view=view) for case in cases for view in ("clear", "partial")
    ]
    pairs = []
    for row, item in zip(inventory, expected, strict=True):
        require(all(row[k] == v for k, v in item.items()), "identity")
        if row["status"] == "complete":
            ref = (
                refs[row["id"], row["view"]]
                if refs
                else {
                    **item,
                    **read(RUN / (row["id"] + "-" + row["view"]) / "result.json"),
                }
            )
            pairs.append((ref, row))
    require(len(pairs) == 107, "complete rows")
    with ProcessPoolExecutor(max_workers=2) as pool:
        fast = list(pool.map(replay, pairs))
    summary = {}
    for view in ("clear", "partial"):
        subset = [
            (a, b, d)
            for (a, b), d in zip(pairs, fast, strict=True)
            if b["view"] == view
        ]
        left = {a["id"]: score(a["C"]) for a, b, d in subset}
        right = {b["id"]: score(b["L"]) for a, b, d in subset}
        quick = {
            b["id"]: score(d["report"]) for a, b, d in subset if d["report"] is not None
        }
        misses = {a["id"] for a, b, d in subset if a["C"]["first_delivery"] is None}
        summary[view] = {
            "Astra": arm_summary(left, misses),
            "Luna": arm_summary(right, misses),
            "Luna-fast": arm_summary(quick, misses),
            "paired": paired(left, right),
        }
    for i, name in enumerate(("Astra", "Luna")):
        summary[name] = api_summary([c for pair in pairs for c in pair[i]["calls"]])
    if args.export:
        save(DEST / "summary.json", summary)
    require(summary == read(DEST / "summary.json"), "summary")
    print("107 matched branches checked; 93 without Luna verdicts.")


if __name__ == "__main__":
    main()
