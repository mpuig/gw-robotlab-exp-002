"""Ten development branches. Explicit opt-in, serial API calls, no retries."""

import argparse
import hashlib
import http.client
import json
import re
import sqlite3
import time
from pathlib import Path

from workcell import Session, prepare

ROOT = Path(__file__).resolve().parent
MODEL = "gpt-6.3-astra"
LIMIT = (
    5_000_000  # Micro-USD; conservative internal cap within the EUR 10 authorization.
)
MAX_OUTPUT = 768
PROMPT = """You supervise one simulated pick-and-place episode. Return only the next action. Aim for verified deliveries without human help, avoiding early or false claims. One part started on the table at X within +/-20 mm. The bin started empty. Nobody else acts. A common 8-second pick at X=0 with a 40 mm opening has run. The part may have moved. Physics persists. A judge requires all eight corners inside for one uninterrupted second, checks through the deadline, and is hidden. A claim before verification is early if later verified and false otherwise.
Time is in 2 ms ticks. You start at tick 4000; deadline 12000. Your actual API latency advances time before each action. Four sensor calls total, 100 ms each, sampled at request arrival. Both can be obstructed. Only public history is available.
observe: read part_xy_mm in pickup area, rounded after up to +/-2 mm noise, or null if obstructed or absent.
check_bin: noisy center occupancy, not a dwell check. Null if obstructed.
pick: one optional retry at absolute target_x in mm [-100,60]. Needs 8 s remaining. Returns after 4.8 s while retracting. A missed pick can displace the part. In development repeating at center recovered some misses; targeting actual post-miss X recovered all four. True X is unavailable.
request_help: stop and ask a human. done: declare success and stop. No wait action. Set target_x to null unless picking."""
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["tool", "target_x"],
    "properties": {
        "tool": {
            "type": "string",
            "enum": ["observe", "check_bin", "pick", "request_help", "done"],
        },
        "target_x": {"type": ["number", "null"]},
    },
}


def payload(history):
    return json.dumps(
        {
            "model": MODEL,
            "store": False,
            "service_tier": "default",
            "reasoning": {"effort": "low"},
            "max_output_tokens": MAX_OUTPUT,
            "instructions": PROMPT,
            "input": json.dumps(history, separators=(",", ":")),
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "action",
                    "strict": True,
                    "schema": SCHEMA,
                }
            },
        },
        separators=(",", ":"),
    ).encode()


def ledger(path):
    db = sqlite3.connect(path, isolation_level="IMMEDIATE")
    db.execute(
        "CREATE TABLE IF NOT EXISTS spend (label TEXT PRIMARY KEY, reserved INTEGER, cost INTEGER)"
    )
    return db


def reserve(db, label, body):
    # Guard gross costs even without a usage response. Overestimate prompt tokens
    # with bytes + framing allowance. Short-context standard text only, no tools.
    if len(body) > 6000:
        raise ValueError("Prompt cap")
    maximum = (len(body) + 1024) * 40 + MAX_OUTPUT * 80
    with db:
        db.execute("BEGIN IMMEDIATE")
        used = db.execute(
            "SELECT COALESCE(SUM(COALESCE(cost,reserved)),0) FROM spend"
        ).fetchone()[0]
        if used + maximum > LIMIT:
            raise RuntimeError("Cost cap: stop before sending")
        db.execute("INSERT INTO spend VALUES (?,?,NULL)", (label, maximum))
    return maximum


def decide(conn, key, db, label, history):
    body = payload(history)
    maximum = reserve(db, label, body)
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
    if response.status != 200:
        raise RuntimeError(f"HTTP {response.status}; reservation retained. No retry.")
    data = json.loads(raw)
    u = data["usage"]
    tokens = u["input_tokens"]
    cached = (u.get("input_tokens_details") or {}).get("cached_tokens", 0)
    out = u["output_tokens"]
    cost = tokens * 8 + out * 40
    if not (
        data["model"].startswith(MODEL)
        and data.get("service_tier") == "default"
        and 0 <= cached <= tokens <= len(body) + 1024
        and 0 <= out <= MAX_OUTPUT
        and 0 <= cost <= maximum
    ):
        raise RuntimeError("Usage or model mismatch; stop")
    with db:
        db.execute(
            "UPDATE spend SET cost=? WHERE label=?", (tokens * 40 + out * 80, label)
        )
    text = [
        p["text"]
        for item in data["output"]
        if item["type"] == "message"
        for p in item["content"]
        if p["type"] == "output_text"
    ]
    if data["status"] != "completed" or len(text) != 1:
        raise RuntimeError(f"No complete action ({out} output tokens); stop")
    action = json.loads(text[0])
    if action["tool"] != "pick" and action.get("target_x") is None:
        action.pop("target_x")
    return action, {
        "model": data["model"],
        "input": tokens,
        "cached": cached,
        "output": out,
        "reasoning": (u.get("output_tokens_details") or {}).get("reasoning_tokens", 0),
        "micro_usd_uncached": cost,
        "elapsed_ms": elapsed,
        "body_sha256": hashlib.sha256(body).hexdigest(),
    }


def run(env):
    match = re.search(
        r"""(?m)^\s*(?:export )?OPENAI_API_KEY\s*=\s*["']?([^\s"'#]+)""",
        env.read_text(),
    )
    if not match:
        raise RuntimeError("Key missing")
    folder = ROOT / "runs/live-dev-v1"
    folder.mkdir(parents=True, exist_ok=False)
    db = ledger(ROOT / "runs/openai-budget.sqlite")
    conn = http.client.HTTPSConnection("api.openai.com", timeout=30)
    with (
        (folder / "calls.jsonl").open("x") as log,
        (folder / "results.jsonl").open("x") as results,
    ):
        for seed, x in enumerate((-18, -12, 0, 12, 18)):
            start = prepare(x)
            for view in ("clear", "partial"):
                session = Session(start, view, seed)
                history = {"initial": session.status(), "actions": []}
                calls = []
                for index in range(6):
                    label = f"v1-{seed}-{view}-{index}"
                    action, meta = decide(conn, match[1], db, label, history)
                    reply = session.request(action, latency_ms=meta["elapsed_ms"])
                    history["actions"].append([action, reply])
                    calls.append(meta)
                    print(
                        json.dumps([label, meta, action, reply], allow_nan=False),
                        file=log,
                        flush=True,
                    )
                    if reply["stop"]:
                        break
                report = session.finish()
                print(
                    json.dumps(
                        {
                            "offset_mm": x,
                            "view": view,
                            "seed": seed,
                            "start_sha256": hashlib.sha256(start.state).hexdigest(),
                            "calls": calls,
                            "report": report,
                        },
                        allow_nan=False,
                    ),
                    file=results,
                    flush=True,
                )
                print(
                    x,
                    view,
                    len(calls),
                    report["stop"],
                    report["claim"],
                    sum(m["micro_usd_uncached"] for m in calls),
                    flush=True,
                )
    conn.close()
    db.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--charge-openai", type=Path, required=True, metavar="ENV_FILE")
    run(p.parse_args().charge_openai)
