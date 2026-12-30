# EXP-002 · Who should decide how to retry a pick?

[Full comparison](evidence/v1/REPORT.md) · [Timer follow-up](timed-v1/REPORT.md) · [Sol pilot](evidence/sol-dev/REPORT.md) · [Paired results](evidence/v1/paired.csv) · [Evaluation protocol](EVALUATION.md) · [Partial Luna extension](evidence/luna-partial/REPORT.md)

The AI-written rule closed more episodes with a clear view. The live agent closed more with partial views. See the [original proposal](PROPOSAL.md), [rule development](evidence/dev/REPORT.md) and [live pilot](evidence/live-dev/REPORT.md) for context. The offline checks below need no API keys, model calls, renderer or sibling checkout.

On 100 new positions, a deterministic program waited one second after a retry returned control, then accepted one positive bin reading. The judge had already verified delivery on all 200 branches. The same program without that delay made 116 early claims. This was a separate follow-up, not a paired comparison with the live agent.

## Reproduce

```sh
uv sync --frozen
uv run --frozen python -B -m unittest -v
uv run --frozen python -B check_v1.py
uv run --frozen python -B partial_luna.py
uv run --frozen python -B sol_dev.py
uv run --frozen python -B timed.py verify
uv run --frozen python -B timed_summary.py | cmp - timed-v1/summary.json
uv run --frozen python -B retry_probe.py > check.csv
cmp check.csv retry-probe.csv
uv run --frozen python -B development.py runs/my-check
```

Use a fresh output directory. Python 3.12.11, MuJoCo 4.2.0, NumPy 2.6.0. The XML, configuration and six source files in `UPSTREAM.sha256` come unmodified from [EXP-001](https://github.com/mpuig/gw-robotlab-exp-001/tree/292c6a4bb6ffecb3f9879a95d62d751e868e472a). These are new 4.2.0 runs, not replacements for the 3.17.0 study. Tests check the copied files and compare first-pick state bytes and delivery ticks against the original runner on the same build.

## Five development positions

The [feasibility probe](retry-probe.csv) starts at −18, −12, 0, +12 and +18 mm. Only the centered first pick delivered. Repeating the nominal action immediately recovered the two ±12 mm cases. Targeting the actual post-miss X recovered all four misses. The latter uses privileged state, not a sensor. Neither diagnostic is an eligible supervisor. No deliveries were in progress at the four retry boundaries. These examples already informed development and must stay out of a fresh evaluation.

`development.py` runs a separate fixed sequence of four reads and a help request under both views, using 20 ms of scripted delay per decision. It does not select actions from observations. It writes five private native snapshots and ten private transcripts with events and start hashes. Each view branches from the same first pick. The transcripts are debugging data, **not supervisor input**.

## Provisional interface

`prepare(offset_mm)` runs the common nominal pick once and returns the native state, ongoing dwell window and event history. `Session(start, view, seed)` restores an independent copy. `status()` is public. The supervisor sends JSON actions; the trusted harness calls `request(action, latency_ms=...)` with the decision delay, never a supervisor-supplied clock. Only the response goes back. After a terminal response call `finish()` once for the private score.

| Action | Meaning |
|---|---|
| `{"tool":"observe"}` | Noisy pickup coordinates, no detection, or an obstructed view. |
| `{"tool":"check_bin"}` | Noisy center occupancy, not a delivery verdict. |
| `{"tool":"pick","target_x":-10}` | One retry at an absolute world X in **mm**, from −100 to +60. No reset or settlement. |
| `{"tool":"request_help"}` | End unassisted operation. No human action is simulated. |
| `{"tool":"done"}` | Declare completion, not a fifth sensor or actuator. |

The first pick ends at tick 4,000 (8 s). Settlement precedes tick zero. Each tick lasts 2 ms. Decision delays round up to whole ticks. Four reads total, each captured on arrival and returned 50 ticks later. See [sensor definitions](SENSORS.md). Only a retry that fits its full eight seconds before the 24 s deadline is admitted. The retry call returns after 4.8 s while the arm returns to park. Other calls and decision delays do not suspend the motion. A response at the deadline times out. Limits and malformed actions stop the run; the judge continues regardless.

The judge tests all eight corners every tick, with 0.1 mm tolerance and 500 uninterrupted intervals inside. A claim is verified if delivery already qualified, early if it qualifies later, and false if it never qualifies. Physical delivery, termination reason and claim status remain separate. Help or timeout does not count as a completion claim.

## Compare the frozen rules on development starts

```sh
(cd rules && shasum -a 256 -c v1.sha256)
shasum -a 256 -c evidence/dev/inputs.sha256
uv run --frozen python -B -m unittest discover -s rules -p test_a.py
uv run --frozen python -B rules/test_b.py
uv run --frozen python -B paired_dev.py > runs/repeat.jsonl
cmp runs/repeat.jsonl evidence/dev/pairs.jsonl
uv run --frozen python -B audit_dev.py runs/repeat.jsonl
```

Create `runs/` first if skipping the earlier examples. The runner starts a fresh Python interpreter in an empty temporary directory for each decision, reconstructing the generator from public replies and checking prior actions. This checks deterministic behavior, not execution speed. Only run reviewed policies; process separation is not a security sandbox.

## Scope

The alternating synthetic occlusions are a stress test, not an empirical camera model. The v1 lock preceded new positions. Luna was added separately after Astra started. The paid runners are historical capture tools, not reproduction steps. Never retry the unresolved submission or regenerate the roster.
