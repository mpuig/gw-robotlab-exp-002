"""Paired development transcripts for two reviewed, frozen rules. No model calls."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from workcell import Session, prepare

ROOT = Path(__file__).resolve().parent
RULES = ROOT / "rules"
LATENCY_MS = 20
# Replay the short public conversation in a fresh interpreter for every action.
# A generator must be deterministic. No evaluator, model files or case IDs in its input.
DRIVER = """
import json, sys
policy = supervise()
action = next(policy)
for expected, reply in json.load(sys.stdin):
    if action != expected:
        raise ValueError('Policy changed a previous decision')
    action = policy.send(reply)
print(json.dumps(action, allow_nan=False))
"""


def decide(source, conversation):
    with tempfile.TemporaryDirectory() as scratch:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-c", source + "\n" + DRIVER],
            cwd=scratch,
            env={},
            text=True,
            input=json.dumps(conversation, allow_nan=False),
            check=True,
            capture_output=True,
            timeout=5,
        )
    return json.loads(proc.stdout)


def execute(session, source):
    conversation = []
    for _ in range(6):  # Four sensor reads, one pick, one declaration.
        action = decide(source, conversation)
        reply = session.request(action, latency_ms=LATENCY_MS)
        if reply["stop"]:
            return session.finish()
        conversation.append((action, reply))
    raise RuntimeError("Missing terminal reply")


def load_rules():
    rules = {}
    for line in (RULES / "v1.sha256").read_text().splitlines():
        expected, name = line.split()
        content = (RULES / name).read_bytes()
        if hashlib.sha256(content).hexdigest() != expected:
            raise ValueError(name)
        if name in ("supervisor_a.py", "supervisor_b.py"):
            rules[name] = content.decode()
    if len(rules) != 2:
        raise ValueError("Expected two policies")
    return rules


def run():
    rules = load_rules()
    for seed, x in enumerate((-18, -12, 0, 12, 18)):
        start = prepare(x)
        for view in ("clear", "partial"):
            row = {
                "offset_mm": x,
                "view": view,
                "seed": seed,
                "start_sha256": hashlib.sha256(start.state).hexdigest(),
            }
            for name, source in rules.items():
                row[name] = execute(Session(start, view, seed), source)
            print(json.dumps(row, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    run()
