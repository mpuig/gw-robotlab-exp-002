# EXP-002 · Paired evaluation v1

Local design lock after the five-start development runs. Those results informed the timing diagnostics. No external preregistration. No further policy, prompt or threshold selection. Compare particular implementations, not people versus models in general.

## Inventory

Hash the protocol, code, rules, dependency lock, reference model and input configuration first. Draw one OS seed. In each of 100 equal 0.4 mm strata across [−20,20) mm, sample one interior point on a 10⁻⁹ mm grid, excluding the development offsets. Draw one independent sensor seed per position and randomize execution order. Cross each start with clear and partial views, sharing the noise schedule and alternating view order. Reuse the same 4.2.0 native state, clock, delivery window and event history after one common nominal first attempt. Archive the boundary and hash. Keep the two views separate: 200 branches, not 200 independent positions. Do not substitute cases.

## Treatments

- A and B: unchanged v1 rules. Fresh isolated interpreter from public conversation only; charge the development convention of 20 ms per decision. This is a simulated allowance, not CPU time.
- C: unchanged development prompt, model alias gpt-6.3-astra, standard tier, low effort, one structured action per request. Advance by request-to-response time including transport, rounded up to 2 ms. No policy sees the judge, condition labels, seed or case ID. Up to three concurrent independent episodes, one outstanding decision per episode. Report observed latency under this load, not as a model constant. No claim of identical training, design process or costs.
- B-delay: execute B again, applying C's measured decision delays by ordinal within this branch. If B needs more decisions, repeat the last observed delay. This is a sensitivity check, not matched action semantics.
- C-fast: replay C's actions with 20 ms per decision. Do not infer what a faster agent would choose. Record sensor changes. If the recorded actions end before termination, mark censored and do not fabricate a decision. Diagnostics do not add cases.

Clock starts after settlement. First pick ends at 8 s. Deadline 24 s. One retry of 8 s, returns control at 4.8 s during retraction. Four sensor requests total at 100 ms each. No wait action. See SENSORS.md. Help is terminal and does not inject a physical intervention. The independent 500 Hz judge runs through the deadline even after a terminal action; all eight corners must stay inside for 500 consecutive intervals with 0.1 mm allowance.

## Scoring

Primary: unassisted completion = done with physical delivery by deadline, per all scheduled branches. Count early claims separately and also report the stricter verified-at-claim endpoint. A false claim has no verification by deadline. Help, timeout, invalid requests and budget violations cannot earn completion. Report physical deliveries separately, including after help. Recoveries use the common first misses as denominator. Count paired gains, losses, both and neither for each primary pair, list disagreements and separate by view. Report retry and read counts, terminal ticks, first verification ticks, last positive bin capture relative to verification, actual calls, tokens and costs. Do not collapse into one winner or infer population rates. Compare saved events and states by offline replay. Missing or censored observations remain explicit. Infrastructure errors block a complete comparison.

## Cost and stopping

EUR 10 cumulative authorization including pilot. Internal ceiling USD 7.20 including the pilot's conservative ledger charge, below EUR 10 even allowing a substantial FX and tax margin at 1.0597 USD/EUR. Standard short input/output prices $8/$40 per million tokens (December 30, 2026), no cached discount assumed. Reserve a higher cost before each submission using the original development bound, settle only a validated reply at list rates. In-flight and uncertain calls keep their reservations. Never retry or replace an ambiguous submission. Stop on ledger, service, model or protocol errors and report partial coverage. No new spending outside this run. Keep latency and billing separate from tool calls and simulated elapsed time. No model calls in offline audits.
