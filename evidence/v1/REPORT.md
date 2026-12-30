# EXP-002 · Same pick, different decisions about when to stop

The AI-written rule delivered the block on every branch. The live agent missed one. Yet the agent closed 28 more branches without help. Visibility changed which approach closed more work.

## What counts as completion?

[Local protocol](../../EVALUATION.md) · [Frozen positions](../../freeze/roster.json) · [Paired table](paired.csv) · [Disagreements and timing](summary.json) · [Recorded interactions](results.jsonl)

Each of 100 new positions had one common first pick. It delivered on 42 and missed on 58. Each supervisor inherited that state twice, once per synthetic view. These are 100 positions, not 200 independent starts. A is Marc Puig's human-designed, AI-implemented rule. B is a program written by a separate coding agent. C is a live OpenAI GPT-6.3 Astra supervisor at low reasoning effort. No runtime model calls were required by A or B.

The primary endpoint requires a completion claim without help and physical delivery by the 24 s deadline. It counts claims that turned out to be right but were premature. The stricter endpoint asks whether the block had already passed the full one-second dwell at the claim. The judge continued through the deadline even if help was requested. No person moved a block.

| View | Supervisor | Physical /100 | Primary /100 | Verified at claim | Early | Help | Timeout | Too late to retry | Recovered /58 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Clear | A | 76 | 76 | 42 | 34 | 24 | 0 | 0 | 34 |
| Clear | B | 100 | 100 | 42 | 58 | 0 | 0 | 0 | 58 |
| Clear | C | 100 | 96 | 96 | 0 | 0 | 4 | 0 | 54 |
| Partial | A | 47 | 24 | 24 | 0 | 76 | 0 | 0 | 0 |
| Partial | B | 100 | 54 | 42 | 12 | 46 | 0 | 0 | 12 |
| Partial | C | 99 | 86 | 86 | 0 | 0 | 13 | 1 | 44 |

None of the three made a false claim. Under clear views B closed all four branches C timed out on. Under partial views both closed 52, C alone closed 34, B alone closed two, and neither closed 12. Every one of B's 46 requests for help came on a branch where the block ultimately qualified. All 17 Astra timeouts also ended with a physical delivery. The difference between asking for help and declaring success matters at least as much as where the gripper aims in this task.

## Latency changes the verdict

A and B were charged a scripted 20 ms per decision. C was charged measured API time. The two controls below do not add trials.

| Diagnostic | View | Primary | Verified at claim | Early | Censored |
|---|---|---:|---:|---:|---:|
| B with C's delays by decision number | Clear | 95/100 | 95 | 0 | 0 |
| B with C's delays by decision number | Partial | 50/100 | 50 | 0 | 0 |
| Replay C's actions at 20 ms | Clear | 100/100 | 42 | 58 | 0 |
| Replay C's actions at 20 ms | Partial | 99/99 | 42 | 57 | 1 |

Slowing B removed its early claims but also cost it completions. Speeding up the **recording** of C produced 115 early claims. It says nothing about what a faster live model would decide from its own observations. On P006 partial, C originally ran out of time to admit a retry. The faster replay could start it but had no subsequent actions. This is a censored tape, not a timeout or a new success.

The live agent's timing advantage on the stricter endpoint cannot be attributed solely to its reasoning. A timed confirmation rule would be a useful future comparator. There was no explicit wait action here.

## Cost and scope

C made 992 requests across three concurrent lanes, with median observed request time 1.717 s. Its 507,990 input tokens and 17,471 output tokens cost an estimated $4.762760 at standard list prices, or about $0.0262 per verified unassisted completion. This excludes development, taxes and the cost of unresolved work. The two rule design processes were not time or cost matched. No measured development cost comparison is available. The views and noise schedule are synthetic. No broad ranking of humans or models follows from the results.

The [Luna extension](../luna-partial/REPORT.md) stopped after 107 complete branches. Its matched comparison uses a different denominator and is not part of the 200-branch primary comparison.

## Verification

From the repository root, `uv run --frozen python -B check_v1.py` recreates the starts, checks the frozen rules and their actions, reconstructs all 992 request body hashes, and replays the recorded responses and delays through the simulator. It verifies all primary and diagnostic reports without contacting OpenAI. `summarize.py` derives the tables from the JSONL; use a copy in a fresh directory to avoid overwriting published outputs. This verifies recorded decisions, not independent regeneration of the model's text.
