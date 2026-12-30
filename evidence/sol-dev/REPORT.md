# GPT-6.2 Sol · Development pilot only

This extension used the five development positions and their two synthetic views. The prompt, schema, action limits and 768-token output cap matched the Astra pilot. Both model and reasoning effort changed: GPT-6.2 Sol, medium. Ten serial episodes, no new evaluation positions. The model was not run on the primary roster. Do not combine these results with the 107 Luna branches or rank models by these samples.

| Initial X (mm) | Clear | Partial |
|---:|---|---|
| −18 | Help, no delivery | Timeout, delivered |
| −12 | Verified | Verified |
| 0 | Verified | Verified |
| +12 | Verified | Verified |
| +18 | Verified | Help, delivered |

Nine physical deliveries, seven verified unassisted completions, two requests for help, one timeout. No early or false claims. The original Astra pilot closed all ten, but neither model was repeatedly sampled here.

54 calls, 29,176 input tokens and 2,344 output tokens (1,343 reasoning). At standard $2/$10 per million input/output tokens, $0.081792 before taxes. Median elapsed API time 1.160 s, range 0.673–4.406 s. These are request-to-response measurements, not pure compute times.

[Transcripts](results.jsonl) · [Input hashes](inputs.sha256). From the repository root, `uv run --frozen python -B sol_dev.py` reconstructs the prompt hashes and replays the recorded actions at the measured delays. No key required.
