# Two rules, five starts, two views

**Development only.** Both designers knew the immediate retry probe. A was designed by Marc Puig after a discussion of alternatives and implemented with AI assistance. A was tested before B was written. A fresh coding agent (OpenAI GPT-6.3 Astra) received the [brief](../../rules/BRIEF.md) in a separate directory without A's rule or outcomes. B was frozen before simulator testing. The design processes were not identical or cost matched. This does not compare human and AI ability.

Both rules ran from copies of the same first-pick state under clear and alternating partial views, with 20 ms of simulated delay per decision, including terminal declarations. No inference ran during these trials. [Rule A](../../rules/decisions.md) checks the bin first and retries at the original center. [Rule B](../../rules/DESIGN.md) looks at the pickup area first and uses the measured X. They also differ in sensor use, timing and confidence requirements. This is not a single-variable intervention.

| Count over 10 branches per rule | A | B |
|---|---:|---:|
| Initial deliveries | 2 | 2 |
| Retries | 4 | 8 |
| Physical deliveries by the deadline | 4 | 10 |
| Delivered by deadline and declared done without help | 4 | 6 |
| Of those, recovered first misses | 2 | 4 |
| Already verified at claim | 2 | 2 |
| Early claims | 2 | 4 |
| False claims | 0 | 0 |
| Help requests | 6 | 4 |
| Sensor reads | 19 | 38 |

In the clear −18 mm case, both pickup readings were −10 mm. A aimed at 0 and missed again. B aimed at −10 and got three positive bin readings. It declared completion at 13.320 s. The block qualified at 13.404 s, 84 ms later.

Under partial views, B requested help on all four retries. No human intervened. The simulator continued through the deadline, and the block qualified in all four. We count those as physical deliveries but not unassisted completions. If a correct claim requires prior verification, both rules achieved two of ten. An early claim is not a false claim. The synthetic occlusion schedule alternates per tool and the two views reuse each start. Do not extrapolate from these ten branches.

[Paired transcripts](pairs.jsonl) · [Input hashes](inputs.sha256) · [Rule hashes](../../rules/v1.sha256) · [Reproduction](../../README.md)
