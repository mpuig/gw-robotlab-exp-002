"""Exploratory Sol Medium pilot. Default: offline replay. No automatic retries."""

import argparse
import hashlib
import http.client
import json
import re
import time
from pathlib import Path

import live_dev
from evaluate import LIMIT, ROOT, require, save, sha, verify
from workcell import Session, prepare

MODEL = "gpt-6.2-sol"
CAP = 500_000
OUT = ROOT / "runs/sol-dev-v1"
EVIDENCE = ROOT / "evidence/sol-dev"


def payload(history):
    request = json.loads(live_dev.payload(history))
    request.update(model=MODEL, reasoning={"effort": "medium"})
    return json.dumps(request, separators=(",", ":")).encode()


def reserve(db, label, body):
    require(len(body) <= 6000, "payload cap")
    maximum = (len(body) + 1024) * 5 + live_dev.MAX_OUTPUT * 20
    with db:
        db.execute("BEGIN IMMEDIATE")
        q = "SELECT COALESCE(SUM(COALESCE(cost,reserved)),0) FROM spend"
        gross = db.execute(q).fetchone()[0]
        pilot = db.execute(q + " WHERE label LIKE 'sol-dev-%'").fetchone()[0]
        require(gross + maximum <= LIMIT and pilot + maximum <= CAP, "budget stop")
        db.execute("INSERT INTO spend VALUES (?,?,NULL)", (label, maximum))


def decide(conn, key, db, label, history):
    body = payload(history)
    reserve(db, label, body)
    start = time.perf_counter_ns()
    conn.request(
        "POST",
        "/v1/responses",
        body=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    response = conn.getresponse()
    raw = response.read()
    elapsed = (time.perf_counter_ns() - start) / 1e6
    require(response.status == 200, f"HTTP {response.status}; reservation retained")
    data = json.loads(raw)
    u = data["usage"]
    tokens, out = u["input_tokens"], u["output_tokens"]
    require(
        data["model"] == MODEL and data["service_tier"] == "default", "model or tier"
    )
    require(
        0 <= tokens <= len(body) + 1024 and 0 <= out <= live_dev.MAX_OUTPUT,
        "usage bounds",
    )
    cost = 2 * tokens + 10 * out
    meta = {
        "model": MODEL,
        "input": tokens,
        "output": out,
        "cached": (u.get("input_tokens_details") or {}).get("cached_tokens", 0),
        "reasoning": (u.get("output_tokens_details") or {}).get("reasoning_tokens", 0),
        "micro_usd_uncached": cost,
        "elapsed_ms": elapsed,
        "body_sha256": hashlib.sha256(body).hexdigest(),
    }
    text = [
        p["text"]
        for item in data["output"]
        if item["type"] == "message"
        for p in item["content"]
        if p["type"] == "output_text"
    ]
    save(
        OUT / (label + ".json"),
        {
            "meta": meta,
            "status": data["status"],
            "reason": (data.get("incomplete_details") or {}).get("reason"),
            "text_count": len(text),
        },
    )
    require(
        data["status"] == "completed" and len(text) == 1, "no complete action; stop"
    )
    action = json.loads(text[0])
    if action["tool"] != "pick" and action.get("target_x") is None:
        action.pop("target_x")
    with db:
        db.execute("UPDATE spend SET cost=? WHERE label=?", (cost, label))
    return action, meta


def run(env):
    key = re.search(
        r"""(?m)^\s*(?:export )?OPENAI_API_KEY\s*=\s*["']?([^\s"'#]+)""",
        env.read_text(),
    )
    require(key, "key missing")
    db = live_dev.ledger(ROOT / "runs/openai-budget.sqlite")
    require(
        db.execute("SELECT COUNT(*),SUM(COALESCE(cost,reserved)) FROM spend").fetchone()
        == (1572, 5990815),
        "unexpected ledger",
    )
    OUT.mkdir()
    conn = http.client.HTTPSConnection("api.openai.com", timeout=30)
    with (OUT / "results.jsonl").open("x") as f:
        for seed, x in enumerate((-18, -12, 0, 12, 18)):
            start = prepare(x)
            for view in ("clear", "partial"):
                session = Session(start, view, seed)
                history = {"initial": session.status(), "actions": []}
                calls = []
                for i in range(6):
                    label = f"sol-dev-{seed}-{view}-{i}"
                    action, meta = decide(conn, key[1], db, label, history)
                    calls.append(meta)
                    reply = session.request(action, latency_ms=meta["elapsed_ms"])
                    history["actions"].append([action, reply])
                    if reply["stop"]:
                        break
                report = session.finish()
                row = {
                    "seed": seed,
                    "offset_mm": x,
                    "view": view,
                    "start_sha256": hashlib.sha256(start.state).hexdigest(),
                    "report": report,
                    "calls": calls,
                }
                print(json.dumps(row, allow_nan=False), file=f, flush=True)
                print(x, view, len(calls), report["stop"], report["claim"], flush=True)
    conn.close()
    db.close()


def audit(path):
    refs = list(
        map(
            json.loads,
            (ROOT / "evidence/live-dev/results.jsonl").read_text().splitlines(),
        )
    )
    rows = list(map(json.loads, path.read_text().splitlines()))
    require(len(rows) == len(refs) == 10, "coverage")
    for ref, row in zip(refs, rows, strict=True):
        for field in ("offset_mm", "seed", "view", "start_sha256"):
            require(ref[field] == row[field], field)
        start = prepare(row["offset_mm"])
        require(row["start_sha256"] == hashlib.sha256(start.state).hexdigest(), "state")
        session = Session(start, row["view"], row["seed"])
        history = {"initial": session.status(), "actions": []}
        for meta, h in zip(row["calls"], row["report"]["history"][1:], strict=True):
            require(
                meta["model"] == MODEL
                and meta["body_sha256"] == hashlib.sha256(payload(history)).hexdigest(),
                "prompt",
            )
            require(
                meta["micro_usd_uncached"] == meta["input"] * 2 + meta["output"] * 10,
                "cost",
            )
            reply = session.request(h["action"], latency_ms=meta["elapsed_ms"])
            require(reply == h["reply"], "reply")
            history["actions"].append([h["action"], reply])
        require(json.loads(json.dumps(session.finish())) == row["report"], "verdict")
    print("Verified all ten development branches offline.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--charge-openai", type=Path)
    args = p.parse_args()
    verify()
    for line in (EVIDENCE / "inputs.sha256").read_text().splitlines():
        digest, name = line.split()
        require(sha(ROOT / name) == digest, name)
    if args.charge_openai:
        run(args.charge_openai)
        audit(OUT / "results.jsonl")
    else:
        audit(EVIDENCE / "results.jsonl")
