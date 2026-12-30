"""Summarize paired v1 evidence offline, keeping clear and partial views separate."""

import argparse
import csv
import json
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import median

VIEWS = ("clear", "partial")
SCHEDULED = 100  # Positions per view, not independent samples across views.
PRIMARY = ("A", "B", "C")
ARMS = (*PRIMARY, "B-delay", "C-fast")
ENDPOINTS = ("unassisted", "verified_at_claim")
IDENTITY = ("id", "view", "offset_mm", "seed", "start_sha256")
USAGE = ("input", "cached", "output", "reasoning", "micro_usd_uncached")
TIMINGS = (
    "stopped",
    "delivery",
    "retry",
    "last_positive_bin",
    "capture_minus_verification",
)


def distribution(values):
    observed = [v for v in values if v is not None]
    if not observed:
        return {"n": 0}
    return {
        "n": len(observed),
        "min": min(observed),
        "median": median(observed),
        "max": max(observed),
    }


def usage(calls):
    return {
        "calls": len(calls),
        **{key: sum(call[key] for call in calls) for key in USAGE},
        "elapsed_ms": sum(call["elapsed_ms"] for call in calls),
    }


def api_summary(calls):
    return {
        **usage(calls),
        "latency_ms": distribution(call["elapsed_ms"] for call in calls),
    }


def score(report):
    stop, claim = report["stop"], report["claim"]
    delivery = report["delivery"]
    delivered = delivery is not None and delivery <= report["deadline"]
    done = stop == "done" and delivered
    reads = Counter()
    capture = None
    for entry in report["history"][1:]:  # Exclude the common nominal pick.
        reply = entry["reply"]
        # A read can consume budget but time out before returning a reading.
        if "reading" in reply or (
            reply["stop"] == "timeout" and entry["arrived"] < report["deadline"]
        ):
            tool = entry["action"]["tool"]
            reads[tool] += 1
            if tool == "check_bin" and reply.get("reading", {}).get("occupied") is True:
                capture = reply["captured"]
    return {
        "stop": stop,
        "claim": claim,
        "unassisted": done,
        "verified_at_claim": done and delivery <= report["stopped"],
        "physical": delivered,
        "observe": reads["observe"],
        "check_bin": reads["check_bin"],
        "reads": reads.total(),
        "retry": report["retry"],
        "stopped": report["stopped"],
        "delivery": delivery,
        "last_positive_bin": capture,
        "capture_minus_verification": (
            capture - delivery if capture is not None and delivered else None
        ),
    }


def arm_summary(scores, misses):
    rows = list(scores.values())
    recoveries = [scores[i] for i in misses if i in scores]
    deltas = [r["capture_minus_verification"] for r in rows]
    help_deliveries = [r for r in rows if r["stop"] == "request_help" and r["physical"]]
    return {
        "reported": len(rows),
        "stops": Counter(r["stop"] for r in rows),
        "claims": {
            c: sum(r["claim"] == c for r in rows)
            for c in ("early", "false", "verified")
        },
        **{k: sum(r[k] for r in rows) for k in (*ENDPOINTS, "physical")},
        "physical_with_help_request": len(help_deliveries),
        "first_verified_after_help": sum(
            r["delivery"] > r["stopped"] for r in help_deliveries
        ),
        "recoveries": {
            "common_first_misses": len(misses),
            "reported": len(recoveries),
            **{k: sum(r[k] for r in recoveries) for k in (*ENDPOINTS, "physical")},
        },
        "retries": sum(r["retry"] is not None for r in rows),
        **{k: sum(r[k] for r in rows) for k in ("reads", "observe", "check_bin")},
        "ticks": {k: distribution(r[k] for r in rows) for k in TIMINGS},
        "last_positive_bin": {
            "before_verification": sum(d < 0 for d in deltas if d is not None),
            "at_verification": deltas.count(0),
            "after_verification": sum(d > 0 for d in deltas if d is not None),
            "without_verification": sum(
                r["last_positive_bin"] is not None and not r["physical"] for r in rows
            ),
            "no_positive": sum(r["last_positive_bin"] is None for r in rows),
        },
    }


def paired(baseline, comparison):
    ids = sorted(baseline.keys() & comparison.keys())
    result = {"paired": len(ids)}
    for key in ENDPOINTS:
        gains, losses = [], []
        both = neither = 0
        for i in ids:
            left, right = baseline[i][key], comparison[i][key]
            if left and right:
                both += 1
            elif left:
                losses.append(i)
            elif right:
                gains.append(i)
            else:
                neither += 1
        result[key] = {
            "both": both,
            "neither": neither,
            "gains": len(gains),
            "losses": len(losses),
            "gain_ids": gains,
            "loss_ids": losses,
        }
    return result


def summarize_view(rows, csv_rows):
    scores = {arm: {} for arm in ARMS}
    misses, changed, censored = [], [], []
    calls = []
    for i, row in sorted(rows.items()):
        fast = row["C-fast"]
        if fast["different_reading"]:
            changed.append(i)
        if fast["report"] is None:
            censored.append(i)
        first = row["A"]["first_delivery"]
        if first is None:
            misses.append(i)
        calls.extend(row["calls"])
        record = {key: row[key] for key in IDENTITY}
        record["first_delivery"] = first
        record["C-fast.different_reading"] = fast["different_reading"]
        record["C-fast.censored"] = fast["report"] is None
        record.update({f"api.{k}": v for k, v in usage(row["calls"]).items()})
        for arm in ARMS:
            report = fast["report"] if arm == "C-fast" else row[arm]
            if arm == "C-fast" and report is None:
                continue
            if report["first_delivery"] != first:
                raise ValueError(
                    f"Inconsistent first delivery: {i} {row['view']} {arm}"
                )
            scores[arm][i] = score(report)
            record.update({f"{arm}.{k}": v for k, v in scores[arm][i].items()})
        csv_rows.append(record)
    return {
        "scheduled": SCHEDULED,
        "observed": len(rows),
        "missing": SCHEDULED - len(rows),
        "first_deliveries": len(rows) - len(misses),
        "first_misses": len(misses),
        "api": api_summary(calls),
        "arms": {arm: arm_summary(scores[arm], misses) for arm in ARMS},
        "primary_pairs": {
            f"{a}_to_{b}": paired(scores[a], scores[b])
            for a, b in combinations(PRIMARY, 2)
        },
        "diagnostics": {
            "B_to_B-delay": paired(scores["B"], scores["B-delay"]),
            "C_to_C-fast": paired(scores["C"], scores["C-fast"]),
            "C-fast_censored": len(censored),
            "C-fast_censored_ids": censored,
            "C-fast_different_reading": len(changed),
            "C-fast_different_reading_ids": changed,
        },
    }


def summarize(path):
    views = {view: {} for view in VIEWS}
    starts = {}
    with path.open(encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            i, view = row["id"], row["view"]
            if view not in views or i in views[view]:
                raise ValueError(f"Unknown view or duplicate branch: {i} {view}")
            start = (
                row["offset_mm"],
                row["seed"],
                row["start_sha256"],
                row["A"]["first_delivery"],
            )
            if starts.setdefault(i, start) != start:
                raise ValueError(f"Inconsistent start across views: {i}")
            views[view][i] = row
    if len(starts) > SCHEDULED:
        raise ValueError("More positions than scheduled")

    csv_rows = []
    summary = {
        "coverage_complete": all(len(rows) == SCHEDULED for rows in views.values()),
        "positions_observed": len(starts),
        "pair_direction": "X_to_Y: gains are Y only; losses are X only. Only reported pairs count.",
        "api": api_summary(
            [
                call
                for rows in views.values()
                for row in rows.values()
                for call in row["calls"]
            ]
        ),
        "views": {view: summarize_view(rows, csv_rows) for view, rows in views.items()},
    }
    path.with_name("summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    # Include all columns even if the first or every fast replay was censored.
    fields = [
        *IDENTITY,
        "first_delivery",
        "C-fast.different_reading",
        "C-fast.censored",
    ]
    fields.extend(f"api.{k}" for k in usage([]))
    for arm in ARMS:
        fields.extend(
            f"{arm}.{k}"
            for k in (
                "stop",
                "claim",
                *ENDPOINTS,
                "physical",
                "observe",
                "check_bin",
                "reads",
                *TIMINGS,
            )
        )
    with path.with_name("paired.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(csv_rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    summarize(parser.parse_args().results)
