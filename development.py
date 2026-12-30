"""Fixed tool transcripts for development, not a supervisor or a scored suite."""

import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

from workcell import Session, prepare


def run(folder):
    folder.mkdir(parents=True, exist_ok=False)
    for seed, x in enumerate((-18, -12, 0, 12, 18)):
        start = prepare(x)
        # Private, native 4.2.0 states. Never send these files to a supervisor.
        record = asdict(start)
        record["state"] = start.state.hex()
        record["engine"] = "4.2.0"
        data = json.dumps(record, sort_keys=True).encode()
        (folder / f"{seed}.json").write_bytes(data)
        for view in ("clear", "partial"):
            session = Session(start, view, seed)
            readings = []
            for tool in ("observe", "check_bin") * 2:
                reply = session.request({"tool": tool}, latency_ms=20)
                readings.append(reply["reading"])
            session.request({"tool": "request_help"}, latency_ms=20)
            result = session.finish()
            result.update(
                start_sha256=hashlib.sha256(data).hexdigest(),
                view=view,
                seed=seed,
                start_mm=x,
            )
            (folder / f"{seed}-{view}.json").write_text(
                json.dumps(result, indent=2, allow_nan=False) + "\n"
            )
            print(
                json.dumps(
                    {
                        "start_mm": x,
                        "view": view,
                        "first_delivery": start.verified,
                        "readings": readings,
                    },
                    allow_nan=False,
                )
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
