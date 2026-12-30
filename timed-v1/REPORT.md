# One second before checking the bin

The original comparison left two explanations tangled together. The AI-written program sometimes wanted more evidence than it could get. It also checked the bin while the block was settling. Could a software timer fix both?

**It fixed the timing, not the requests for help.** In the partial view the original program, B, asked for help 43 times. Adding a one-second delay to B left all 43 requests in place. Changing the acceptance rule removed those requests on these cases.

## Five rules, one set of new starts

The [follow-up protocol](../TIMED.md) was written after seeing the original results. Its [100 positions](roster.json) are disjoint from the first comparison and the five development positions. The first pick delivered on 42 and missed on 58. Each initial state was reused under two views. Each row below covers 100 branches. No model inference, new sensor or extra read budget.

| View | Rule | Physical | Closed without help | Verified at claim | Early | Help | Reads |
|---|---|---:|---:|---:|---:|---:|---:|
| Clear | B | 100 | 100 | 42 | 58 | 0 | 400 |
| Clear | B + timer | 100 | 100 | 100 | 0 | 0 | 400 |
| Clear | Immediate | 100 | 100 | 42 | 58 | 0 | 200 |
| Clear | Delayed | 100 | 100 | 100 | 0 | 0 | 200 |
| Clear | Two-read | 100 | 100 | 100 | 0 | 0 | 300 |
| Partial | B | 100 | 57 | 42 | 15 | 43 | 385 |
| Partial | B + timer | 100 | 57 | 57 | 0 | 43 | 385 |
| Partial | Immediate | 100 | 100 | 42 | 58 | 0 | 304 |
| Partial | Delayed | 100 | 100 | 100 | 0 | 0 | 304 |
| Partial | Two-read | 100 | 24 | 24 | 0 | 76 | 400 |

No false claims or timeouts. Physical delivery outcomes and retry targets matched across all five rules. The two timer variants defer the first post-retry bin request by one second. B's confidence rule is unchanged. Immediate and Delayed accept the first usable positive bin reading and take another look when obstructed. Two-read needs two positive captures at least one second apart. With four sensor queries total and alternating occlusions, it often runs out of reads.

## What the timer changed

The timer added exactly one second to the terminal time of each of the 116 Delayed retries compared with Immediate, and no time to the 84 first-pick successes. The extra time moved all 116 retry claims from before verification to after it. On those retries Delayed declared success 674–796 ms after the independent judge. In every Delayed run, the sensor captured its positive reading after verification.

The timer starts when the retry returns control, 4.8 seconds into its motion. It cannot know when the block entered the bin. This workcell has a predictable release schedule, the bin sensor sees only a noisy center, and the partial view guarantees a usable reading on a second look. A later drop, a bouncing part or a persistent obstruction could break the rule. In particular, two positive snapshots do not establish continuous containment between them.

The result supports testing an explicit delay and a simple confirmation policy before adding live inference here. It is not a head-to-head win over Astra. The live agent never ran on these fresh positions.

## Reproduction

From the repository root, `uv run --frozen python -B timed.py verify` regenerates all 1,000 reports and checks the serialized records byte for byte. `uv run --frozen python -B timed_summary.py | cmp - timed-v1/summary.json` checks the [summary and paired IDs](summary.json) against [all action logs](results.jsonl). The local [seal](seal.json) binds the inputs and roster. Do not redraw positions or overwrite the run.
