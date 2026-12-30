"""Independent follow-up. No credentials, API calls or changes to v1 inputs."""

import argparse
import hashlib
import json
import random
import secrets
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime

from evaluate import ROOT, require, save, sha, verify
from rules.supervisor_b import supervise
from workcell import Session, prepare

DIR = ROOT / "timed-v1"
ARMS = ("B", "B-timer", "Immediate", "Delayed", "Two-read")


def pickup(two):
    for _ in range(2):
        reply = yield {"tool": "observe"}
        if not reply["reading"]["occluded"]:
            break
    else:
        yield {"tool": "request_help"}
        return
    position = reply["reading"]["part_xy_mm"]
    if position is not None:
        reply = yield {"tool": "pick", "target_x": position[0]}
    first = None
    while reply["reads_left"]:
        reply = yield {"tool": "check_bin"}
        reading = reply["reading"]
        if reading["occluded"]:
            continue
        if reading["occupied"] is not True:
            break
        if not two or (first is not None and reply["captured"] - first >= 500):
            yield {"tool": "done"}
            return
        if first is None:
            first = reply["captured"]
    yield {"tool": "request_help"}


def play(session, arm):
    agent = supervise() if arm in ("B", "B-timer") else pickup(arm == "Two-read")
    action = next(agent)
    defer = False
    earliest = 0
    for _ in range(6):
        ticks = 10
        if action["tool"] == "check_bin":
            if defer:
                ticks += 500
                defer = False
            ticks = max(ticks, earliest - session.status()["tick"])
        reply = session.request(action, latency_ms=2 * ticks)
        if reply["stop"]:
            return session.finish()
        if action["tool"] == "pick" and arm in ("B-timer", "Delayed"):
            defer = True
        if arm == "Two-read" and reply.get("reading", {}).get("occupied") is True:
            earliest = reply["captured"] + 500
        action = agent.send(reply)
    raise ValueError("No terminal action")


def draw(seed, old):
    rng = random.Random(seed)
    excluded = {round(c["offset_mm"] * 1e9) for c in old} | {
        x * 10**9 for x in (-18, -12, 0, 12, 18)
    }
    excluded_seeds = {c["seed"] for c in old} | set(range(5))
    rows = []
    for i in range(100):
        base = -20_000_000_000 + i * 400_000_000
        pos = base + rng.randrange(1, 400_000_000)
        while pos in excluded:
            pos = base + rng.randrange(1, 400_000_000)
        noise = rng.getrandbits(64)
        while noise in excluded_seeds:
            noise = rng.getrandbits(64)
        excluded_seeds.add(noise)
        rows.append({"id": f"T{i + 1:03}", "seed": noise, "offset_mm": pos / 1e9})
    rng.shuffle(rows)
    return rows


def inputs():
    return {
        n: sha(ROOT / n)
        for n in (
            "TIMED.md",
            "timed.py",
            "freeze/seal.json",
            "workcell.py",
            "sensors.py",
            "rules/supervisor_b.py",
            "evaluate.py",
        )
    }


def freeze():
    old = verify()
    DIR.mkdir()
    save(DIR / "inputs.json", {"utc": datetime.now(UTC).isoformat(), "files": inputs()})
    seed = secrets.randbits(128)
    save(DIR / "roster.json", {"seed": seed, "cases": draw(seed, old)})
    save(
        DIR / "seal.json",
        {name: sha(DIR / name) for name in ("inputs.json", "roster.json")},
    )


def check():
    old = verify()
    for name, digest in json.loads((DIR / "seal.json").read_text()).items():
        require(sha(DIR / name) == digest, "seal")
    require(
        json.loads((DIR / "inputs.json").read_text())["files"] == inputs(), "inputs"
    )
    roster = json.loads((DIR / "roster.json").read_text())
    require(roster["cases"] == draw(roster["seed"], old), "roster")
    return roster["cases"]


def run(row):
    start = prepare(row["offset_mm"])
    for_view = []
    for view in ("clear", "partial"):
        result = {
            **row,
            "view": view,
            "start_sha256": hashlib.sha256(start.state).hexdigest(),
        }
        for arm in ARMS:
            result[arm] = play(Session(start, view, row["seed"]), arm)
        for arm in ("Delayed", "B-timer", "Two-read"):
            other = "B" if arm == "B-timer" else "Immediate"
            require(result[arm]["retry"] == result[other]["retry"], "retry timing")
        for_view.append(
            json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n"
        )
    return "".join(for_view)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["freeze", "run", "verify"])
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=3)
    args = parser.parse_args()
    if args.command == "freeze":
        freeze()
    else:
        rows = check()
        path = DIR / "results.jsonl"
        with (
            ProcessPoolExecutor(max_workers=args.workers) as pool,
            path.open("x" if args.command == "run" else "r") as f,
        ):
            for pair in pool.map(run, rows):
                if args.command == "run":
                    f.write(pair)
                else:
                    require(f.readline() + f.readline() == pair, "paired replay")
            if args.command == "verify":
                require(not f.read(), "extra rows")
        print("100 positions, 200 view branches, 1,000 reports:", args.command)
