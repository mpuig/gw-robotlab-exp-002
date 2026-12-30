# Luna extension · Stopped after 107 matched branches

The first request on P042, partial view, did not return a complete action under the runner's acceptance check. The code checked the HTTP response, model, service tier and usage bounds before failing the combined response status and single-output check. It did not retain the rejected payload. The cause is unknown. In particular, the log cannot establish that Luna exhausted its output tokens. The request was not repeated. Its full $0.002720 reservation remains open.

The [inventory](inventory.jsonl) accounts for all 200 scheduled branches: 107 complete, one without a complete action, two interrupted on other lanes (P059 partial and P069 clear), and 90 not started. There are no verdicts for those 93 cases. The analysis below uses **only the 107 matching Astra and Luna branches**, not all 200 Astra results. It is a descriptive, potentially selected subset. The two views are not independent starts.

| View | Model | Physical deliveries | Verified at claim | Help | Timeout | Too late to retry |
|---|---|---:|---:|---:|---:|---:|
| Clear, 54 | Astra | 54 | 54 | 0 | 0 | 0 |
| Clear, 54 | Luna | 53 | 38 | 11 | 5 | 0 |
| Partial, 53 | Astra | 53 | 48 | 0 | 5 | 0 |
| Partial, 53 | Luna | 50 | 24 | 21 | 7 | 1 |

Neither model made an early or false claim on these branches. Of the 107, both closed 61 without help, only Astra closed 41, only Luna closed one and neither closed four. Luna's 103 physical deliveries included 41 episodes it did not close successfully. The simulation continues after a help request without any human action.

Astra made 533 requests ($2.560672); Luna made 520 (at most $0.072685 after rounding each recorded charge up to the nearest micro-dollar). Median API latency was 1.702 s and 1.420 s respectively. Luna used 91,282 output tokens including 81,147 reasoning tokens, versus 9,369 including 49 for Astra. The 80:1 unit price ratio translated into about 35:1 in API costs for the matched inventory, or about 21:1 per verified unassisted completion. Neither figure includes the cost of intervention, software development or missed work. Unfinished branches are outside this paired price comparison but remain in the spending ledger.

[Locked addendum](../../LUNA.md) · [Summary and disagreement IDs](summary.json) · [Offline verification](../../partial_luna.py). Run `uv run --frozen python -B partial_luna.py` from the repository root after the main evidence is available. It replays saved actions and verifies prompts, timings and observed outcomes, without calling the model again.
