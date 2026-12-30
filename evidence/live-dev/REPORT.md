# The time it took to answer

Development run, December 30, 2026. Five known positions, two synthetic views per position. No new holdout. [Paired rule report](../dev/REPORT.md) · [Live transcripts](results.jsonl) · [Runner and prompt](../../live_dev.py)

| Over ten branches | A: human design | B: AI-written rule | C: live OpenAI |
|---|---:|---:|---:|
| Physical deliveries by deadline | 4 | 10 | 10 |
| Delivered and declared done without help | 4 | 6 | 10 |
| Already verified when claimed | 2 | 2 | 10 |
| Early claims | 2 | 4 | 0 |
| False claims | 0 | 0 | 0 |
| Help requests | 6 | 4 | 0 |
| Retries | 4 | 8 | 8 |
| Sensor reads | 19 | 38 | 34 |

B and C picked the same eight retry targets and all eight delivered. The difference in unassisted completions came from four help requests by B under partial visibility. In this sample C never requested help. C's last decision in the +18 mm partial branch arrived at 23.338 s, just 662 ms before the deadline.

## Why a verified claim is not proof of better reasoning

A and B incurred a scripted 20 ms per decision, not measured interpreter time. For C, each decision advanced physics by the measured HTTPS request-to-response interval rounded up to 2 ms, including connection and network overhead. The model saw simulated time and the public interaction history. It never received the judge's state. The judge continued for the full 24 s even after a claim.

Post hoc, [replay the actions](../../timing_probe.py) from C with 20 ms per decision. All ten deliveries still qualify. The eight retry claims now precede verification by 84–326 ms. Sensor readings match; timestamps do not. For example, at −18 mm in the clear view, C claimed at 22.896 s after verification at 17.612 s. With the same actions at 20 ms per decision, the claim arrives at 13.200 s and verification at 13.404 s.

This changes action timing only. It does **not** establish which actions a faster live model would choose. In a formal evaluation, distinguish physical delivery, human intervention, the time of the claim and the time of the sensor evidence. Compare matched delay conditions and a timed confirmation rule before attributing differences to supervision. More delay can also consume the opportunity to retry.

## API usage

OpenAI Responses API, returned model `gpt-6.3-astra`, standard tier, low reasoning effort, structured text actions, 768 output-token limit per response. This is the same model label as the coding agent, not proof of an identical snapshot or inference configuration. No paid built-in tools. 52 serial requests with no retries; 26,977 input tokens, zero cached, 909 output tokens. Median request time 1.627 s (1.265–3.413 s), 89.441 s total. [Standard short-context list prices](https://developers.openai.com/api/docs/pricing/) at $8/$40 per million input/output tokens give $0.252176, approximately €0.238 at 1.0597 USD/EUR (ECB reference, December 30). Estimate excludes taxes, exchange fees and development costs; it is not an invoice.

## Verify without calling OpenAI

From the repository root:

```sh
shasum -a 256 -c evidence/live-dev/inputs.sha256
uv run --frozen python -B audit_live.py evidence/live-dev/results.jsonl
uv run --frozen python -B timing_probe.py
```

The audit reconstructs request body hashes, checks initial states against the rule runs, repeats recorded actions with recorded delays and compares replies, events and outcomes. It does not regenerate model responses. Live runs require explicit opt-in and new spending authorization. The local ledger reserves an upper bound before each request, keeps uncertain calls reserved and refuses duplicate labels. Do not delete it to repeat a run. It is not an account-wide spending limit.
