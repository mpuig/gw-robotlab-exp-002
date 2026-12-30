# Follow-up: can a timer replace part of the decision loop?

This is a separate, post-v1 design. The previous 100 positions and the five development starts informed it. Do not retune on the new positions. No new model inference. This is not a paired comparison with the live agents.

## Freeze and inventory

Lock protocol, code, v1 seal, rule and sensor hashes before one fresh OS seed. Draw one interior X per 0.4 mm stratum of [−20, 20) mm on the v1 grid, excluding v1 and development offsets. Exclude v1 and development sensor seeds. Use one settled first pick per position, then fork the same full boundary state and evaluator history for every rule and both views. The paired views share noise. Do not replace failed cases. Record actual observations and decision ticks. Compare 100 clear and 100 partial branches separately; they are not independent sets of positions.

## Policies

Five deterministic treatments, no hidden state or seed input. Same four sensor reads, same one retry, same 24 s deadline, same 20 ms decision allowance. Use only the public replies. An explicit software timer can defer dispatch of a sensor request. The runner advances physics during the delay and records the combined delay. No new sensor or observation budget.

- **B**: frozen AI-written rule, unchanged, at 20 ms per decision.
- **B-timer**: same B, but add 1,000 ms before the first bin call after a retry returns. No change to B's acceptance rule.
- **Immediate**: observe the pickup area, repeat once if obstructed, retry at measured X if present. If no part is visible in a clear crop, check the bin instead. Never infer a delivery from an empty crop. If both pickup views are blocked, request help. Check the bin until the first usable reading or budget exhaustion. Accept one positive, otherwise request help.
- **Delayed**: same as Immediate but add 1,000 ms before the first post-retry bin call. This is the primary proposed timer rule. The timer starts when control returns, not at a hidden bin-entry event. Its duration is the original dwell requirement, not a fitted offset. No extra delay for the already completed initial cycle.
- **Two-read**: same pickup rule as Immediate. Require two positive bin captures at least 500 ticks apart, including for first-pick successes. Defer the next bin request as needed to meet the spacing. A negative or exhausted budget means help. Obstructed readings do not count as evidence. Two samples cannot prove uninterrupted containment between them.

## Measures

Primary: verified by the time of the claim without help, per scheduled branch. Also report the original endpoint (done and physically delivered by deadline), physical deliveries, first misses recovered, early and false claims, help, timeout, sensor calls, and terminal times. Count paired gains and losses versus B and isolate timer effects within each policy. Check for any changed physical verdict or retry target rather than assuming identical motion. Report how often the last positive capture itself preceded verification. The judge still tracks all eight corners every 2 ms for a continuous second through the deadline. Stop on missing or inconsistent logs. Do not infer safety or optimal timing outside the tested workcell. The partial sensor alternates occlusions, so repeated reads on that tool are unusually informative. A single positive noisy occupancy reading is not an independent dwell measurement.
