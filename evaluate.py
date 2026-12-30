"""One locally sealed comparison. Only the explicit live command uses OpenAI."""

import argparse
import hashlib
import http.client
import json
import random
import re
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import live_dev
import paired_dev
from workcell import Session, prepare

ROOT = Path(__file__).resolve().parent
LOCK = ROOT / "freeze"
RUN = ROOT / "runs/v1"
LIMIT = 7_200_000
LANES = 3


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def save(path, value):
    with path.open("x") as f:
        json.dump(value, f, sort_keys=True, allow_nan=False)
        f.write("\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    names = [
        "EVALUATION.md",
        "evaluate.py",
        "live_dev.py",
        "paired_dev.py",
        "workcell.py",
        "retry_probe.py",
        "sensors.py",
        "SENSORS.md",
        "pyproject.toml",
        "uv.lock",
        "rules/v1.sha256",
        "UPSTREAM.sha256",
        "evidence/live-dev/results.jsonl",
    ]
    for index in (
        "UPSTREAM.sha256",
        "rules/v1.sha256",
        "evidence/live-dev/inputs.sha256",
    ):
        for line in (ROOT / index).read_text().splitlines():
            digest, name = line.split()
            path = (ROOT / "rules" if index.startswith("rules/") else ROOT) / name
            require(sha(path) == digest, name)
            names.append(str(path.relative_to(ROOT)))
    return {name: sha(ROOT / name) for name in names}


def roster(seed):
    rng = random.Random(seed)
    rows = []
    for i in range(100):
        base = -20_000_000_000 + i * 400_000_000
        pos = base + rng.randrange(1, 400_000_000)
        require(
            pos
            not in (
                -18_000_000_000,
                -12_000_000_000,
                0,
                12_000_000_000,
                18_000_000_000,
            ),
            "development collision",
        )
        rows.append(
            {"id": f"P{i + 1:03}", "offset_mm": pos / 1e9, "seed": rng.getrandbits(64)}
        )
    rng.shuffle(rows)
    return rows


def freeze():
    data = inputs()
    LOCK.mkdir()
    save(LOCK / "inputs.json", {"utc": datetime.now(UTC).isoformat(), "files": data})
    seed = secrets.randbits(128)
    save(LOCK / "seed.json", seed)
    save(LOCK / "roster.json", roster(seed))
    save(
        LOCK / "seal.json",
        {f: sha(LOCK / f) for f in ("seed.json", "roster.json", "inputs.json")},
    )


def verify():
    for name, digest in json.loads((LOCK / "seal.json").read_text()).items():
        require(sha(LOCK / name) == digest, name)
    require(
        inputs() == json.loads((LOCK / "inputs.json").read_text())["files"], "inputs"
    )
    cases = json.loads((LOCK / "roster.json").read_text())
    require(cases == roster(json.loads((LOCK / "seed.json").read_text())), "roster")
    return cases


def branch(session, source, delays=None):
    history = []
    for i in range(6):
        action = paired_dev.decide(source, history)
        reply = session.request(
            action, latency_ms=20 if delays is None else delays[min(i, len(delays) - 1)]
        )
        if reply["stop"]:
            return session.finish()
        history.append((action, reply))
    raise RuntimeError("Missing terminal")


def fast(session, report):
    changed = False
    for entry in report["history"][1:]:
        reply = session.request(entry["action"], latency_ms=20)
        changed |= reply.get("reading") != entry["reply"].get("reading")
        if reply["stop"]:
            return {"different_reading": changed, "report": session.finish()}
    return {"different_reading": changed, "report": None}


def settle(db, label, meta):
    charge = meta["micro_usd_uncached"]
    require(
        meta["model"] == live_dev.MODEL
        and charge == 8 * meta["input"] + 40 * meta["output"],
        "price/model",
    )
    with db:
        cursor = db.execute(
            "UPDATE spend SET cost=? WHERE label=? AND cost=?",
            (charge, label, 40 * meta["input"] + 80 * meta["output"]),
        )
        require(cursor.rowcount == 1, "ledger mismatch")


def live(session, folder, conn, key, db, stop):
    history = {"initial": session.status(), "actions": []}
    calls = []
    for i in range(6):
        require(not stop.is_set(), "another lane stopped")
        label = f"formal-{folder.name}-{i}"
        action, meta = live_dev.decide(conn, key, db, label, history)
        save(folder / f"{i}.json", {"action": action, "meta": meta})
        settle(db, label, meta)
        reply = session.request(action, latency_ms=meta["elapsed_ms"])
        history["actions"].append([action, reply])
        calls.append(meta)
        if reply["stop"]:
            return session.finish(), calls
    raise RuntimeError("Missing terminal")


def lane(jobs, key, stop):
    db = live_dev.ledger(ROOT / "runs/openai-budget.sqlite")
    conn = http.client.HTTPSConnection("api.openai.com", timeout=45)
    try:
        for i, row in jobs:
            if stop.is_set():
                return
            start = prepare(row["offset_mm"])
            stem = row["id"]
            save(
                RUN / f"{stem}.json",
                {
                    "state": start.state.hex(),
                    "entered": start.entered,
                    "verified": start.verified,
                    "events": start.events,
                },
            )
            for view in ("clear", "partial") if i % 2 == 0 else ("partial", "clear"):
                folder = RUN / f"{stem}-{view}"
                folder.mkdir()
                session = Session(start, view, row["seed"])
                report, calls = live(session, folder, conn, key, db, stop)
                save(
                    folder / "result.json",
                    {
                        "C": report,
                        "calls": calls,
                        "start_sha256": sha(RUN / f"{stem}.json"),
                    },
                )
                print(folder.name, len(calls), flush=True)
    except BaseException:
        stop.set()
        raise
    finally:
        conn.close()
        db.close()


def run_live(env):
    rows = verify()
    match = re.search(
        r"""(?m)^\s*(?:export )?OPENAI_API_KEY\s*=\s*["']?([^\s"'#]+)""",
        env.read_text(),
    )
    require(match, "missing key")
    db = live_dev.ledger(ROOT / "runs/openai-budget.sqlite")
    require(
        db.execute("SELECT COUNT(*),SUM(cost),COUNT(cost) FROM spend").fetchone()
        == (52, 1151800, 52),
        "unexpected pilot ledger",
    )
    db.close()
    RUN.mkdir()
    live_dev.LIMIT = LIMIT
    jobs = list(enumerate(rows))
    stop = threading.Event()
    with ThreadPoolExecutor(max_workers=LANES) as pool:
        futures = [
            pool.submit(lane, jobs[i::LANES], match[1], stop) for i in range(LANES)
        ]
        for future in futures:
            future.result()
    save(
        RUN / "complete.json",
        {
            "branches": len(list(RUN.glob("*/result.json"))),
            "seal": sha(LOCK / "seal.json"),
        },
    )


def offline(row):
    rules = paired_dev.load_rules()
    start = prepare(row["offset_mm"])
    for view in ("clear", "partial"):

        def fresh(view=view):
            return Session(start, view, row["seed"])

        folder = RUN / f"{row['id']}-{view}"
        primary = {
            name: branch(fresh(), rules[f"supervisor_{name.lower()}.py"])
            for name in ("A", "B")
        }
        save(folder / "rules.json", primary)
        result = json.loads((folder / "result.json").read_text())
        delays = [m["elapsed_ms"] for m in result["calls"]]
        save(
            folder / "controls.json",
            {
                "B-delay": branch(fresh(), rules["supervisor_b.py"], delays),
                "C-fast": fast(fresh(), result["C"]),
            },
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["freeze", "verify", "live", "offline"])
    p.add_argument("--charge-openai", type=Path)
    args = p.parse_args()
    if args.command == "freeze":
        freeze()
    elif args.command == "live":
        require(args.charge_openai, "explicit payment opt-in required")
        run_live(args.charge_openai)
    elif args.command == "offline":
        require(
            json.loads((RUN / "complete.json").read_text())["branches"] == 200,
            "incomplete",
        )
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(offline, verify()))
    else:
        print(len(verify()), "verified starts")
