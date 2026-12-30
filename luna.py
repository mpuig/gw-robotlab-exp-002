"""Separate, opt-in Luna extension. No changes to the v1 experiment or prompt."""

import argparse
import hashlib
import http.client
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import live_dev
from evaluate import LANES, LIMIT, LOCK, ROOT, RUN, require, save, sha, verify
from workcell import Session, prepare

MODEL = "gpt-6-luna"
OUT = ROOT / "runs/luna-v1"
CAP = 300_000


def payload(history):
    body = live_dev.payload(history)
    require(body.count(live_dev.MODEL.encode()) == 1, "model field")
    return body.replace(live_dev.MODEL.encode(), MODEL.encode(), 1)


def price(tokens, out):
    return (tokens + 5 * out + 9) // 10


def reserve(db, label, body):
    require(len(body) <= 6000, "prompt length")
    maximum = price(len(body) + 1024, live_dev.MAX_OUTPUT) * 4
    with db:
        db.execute("BEGIN IMMEDIATE")
        sql = "SELECT COALESCE(SUM(COALESCE(cost,reserved)),0) FROM spend"
        gross = db.execute(sql).fetchone()[0]
        luna = db.execute(sql + " WHERE label LIKE 'luna-%'").fetchone()[0]
        require(gross + maximum <= LIMIT and luna + maximum <= CAP, "budget stop")
        db.execute("INSERT INTO spend VALUES (?,?,NULL)", (label, maximum))


def decide(conn, key, db, label, history):
    body = payload(history)
    reserve(db, label, body)
    started = time.perf_counter_ns()
    conn.request(
        "POST",
        "/v1/responses",
        body=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    response = conn.getresponse()
    raw = response.read()
    elapsed = (time.perf_counter_ns() - started) / 1e6
    require(response.status == 200, f"HTTP {response.status}; no retry")
    data = json.loads(raw)
    usage = data["usage"]
    tokens, out = usage["input_tokens"], usage["output_tokens"]
    cached = (usage.get("input_tokens_details") or {}).get("cached_tokens", 0)
    require(
        data["model"] == MODEL and data["service_tier"] == "default",
        "unexpected model or tier",
    )
    require(
        0 <= cached <= tokens <= len(body) + 1024 and 0 <= out <= live_dev.MAX_OUTPUT,
        "unexpected tokens",
    )
    text = [
        p["text"]
        for item in data["output"]
        if item["type"] == "message"
        for p in item["content"]
        if p["type"] == "output_text"
    ]
    require(
        data["status"] == "completed" and len(text) == 1, "no complete action; stop"
    )
    action = json.loads(text[0])
    if action["tool"] != "pick" and action.get("target_x") is None:
        action.pop("target_x")
    cost = price(tokens, out)
    with db:
        db.execute("UPDATE spend SET cost=? WHERE label=?", (cost, label))
    return action, {
        "model": MODEL,
        "input": tokens,
        "output": out,
        "cached": cached,
        "reasoning": (usage.get("output_tokens_details") or {}).get(
            "reasoning_tokens", 0
        ),
        "micro_usd_uncached": cost,
        "elapsed_ms": elapsed,
        "body_sha256": hashlib.sha256(body).hexdigest(),
    }


def lane(jobs, key, stop):
    conn = http.client.HTTPSConnection("api.openai.com", timeout=45)
    db = live_dev.ledger(ROOT / "runs/openai-budget.sqlite")
    try:
        for i, row in jobs:
            start = prepare(row["offset_mm"])
            snapshot = RUN / (row["id"] + ".json")
            require(
                json.loads(snapshot.read_text())
                == {
                    "state": start.state.hex(),
                    "entered": start.entered,
                    "verified": start.verified,
                    "events": [list(e) for e in start.events],
                },
                "state",
            )
            for view in ("clear", "partial") if i % 2 == 0 else ("partial", "clear"):
                folder = OUT / (row["id"] + "-" + view)
                folder.mkdir()
                session = Session(start, view, row["seed"])
                history = {"initial": session.status(), "actions": []}
                calls = []
                for n in range(6):
                    require(not stop.is_set(), "another lane stopped")
                    action, meta = decide(
                        conn, key, db, f"luna-{folder.name}-{n}", history
                    )
                    save(folder / f"{n}.json", {"action": action, "meta": meta})
                    calls.append(meta)
                    reply = session.request(action, latency_ms=meta["elapsed_ms"])
                    history["actions"].append([action, reply])
                    if reply["stop"]:
                        break
                save(
                    folder / "result.json",
                    {
                        "L": session.finish(),
                        "calls": calls,
                        "start_sha256": sha(snapshot),
                    },
                )
                print(folder.name, len(calls), flush=True)
    except BaseException:
        stop.set()
        raise
    finally:
        conn.close()
        db.close()


def inputs():
    return {p: sha(ROOT / p) for p in ("LUNA.md", "luna.py", "freeze/seal.json")}


def run(env):
    rows = verify()
    require(json.loads((LOCK / "luna.json").read_text()) == inputs(), "lock")
    require(
        json.loads((RUN / "complete.json").read_text())
        == {"branches": 200, "seal": sha(LOCK / "seal.json")},
        "Astra incomplete",
    )
    db = live_dev.ledger(ROOT / "runs/openai-budget.sqlite")
    require(
        db.execute("SELECT COUNT(*) FROM spend WHERE label LIKE 'v1-%'").fetchone()[0]
        == 52,
        "missing pilot",
    )
    require(
        db.execute(
            "SELECT COUNT(*) FROM spend WHERE cost IS NULL OR label LIKE 'luna-%'"
        ).fetchone()[0]
        == 0,
        "pending call or previous run",
    )
    require(
        db.execute("SELECT COUNT(*) FROM spend WHERE label LIKE 'formal-%'").fetchone()[
            0
        ]
        == sum(
            len(json.loads(p.read_text())["calls"]) for p in RUN.glob("*/result.json")
        ),
        "ledger inventory",
    )
    db.close()
    match = re.search(
        r"""(?m)^\s*(?:export )?OPENAI_API_KEY\s*=\s*["']?([^\s"'#]+)""",
        env.read_text(),
    )
    require(match, "missing key")
    OUT.mkdir()
    jobs = list(enumerate(rows))
    stop = threading.Event()
    with ThreadPoolExecutor(max_workers=LANES) as pool:
        futures = [
            pool.submit(lane, jobs[i::LANES], match[1], stop) for i in range(LANES)
        ]
        for f in futures:
            f.result()
    save(
        OUT / "complete.json",
        {
            "branches": len(list(OUT.glob("*/result.json"))),
            "seal": sha(LOCK / "luna.json"),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--charge-openai", type=Path, required=True)
    run(parser.parse_args().charge_openai)
