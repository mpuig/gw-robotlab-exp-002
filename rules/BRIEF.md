# Design a recovery rule

A simulated workcell moves one block to a bin. No other actor touches the scene. The bin starts empty. A common first 8 s pick with a 40 mm opening at X = 0 has just run. The block may have moved, been delivered, or remained in the pickup area. You do not know which. You have at most one additional pick and four sensor queries total. No simulator access. The same low-level pick runs every time with a configurable absolute world X coordinate in millimeters. The scene and the clock persist.

Development context: in a simple immediate retry probe, initial X offsets −18, −12, 0, +12 and +18 mm were tried. The middle start delivered. The other four missed and ended near −9.95, −3.83, +3.83 and +9.95 mm respectively. Repeating at 0 recovered the two inner misses. Targeting the true post-miss X recovered all four. Exact pose is NOT available at run time. Do not hardcode cases. Both clear and intermittently obscured views are possible.

Design a general rule for unassisted verified deliveries. Avoid incorrect success claims and unnecessary interventions. Report your tradeoffs; no scalar scoring formula. The independent judge requires all eight corners inside the bin for a full uninterrupted second (0.1 mm allowance). It checks through the deadline even if you stop. Claiming before that second elapses is early if delivery is later verified and false if never verified. Help ends the unassisted attempt. No special wait action.

Implement a pure standard Python 3.12 generator `supervise()` with no arguments, no imports or external state. Yield one JSON-compatible action dictionary; receive a public response dictionary via `reply = yield {...}`. The harness stops on any terminal response. Only available actions:

- `{"tool":"observe"}`: 100 ms. `reply['reading']` has `occluded` bool and `part_xy_mm` = [x,y] integers (position noise up to ±2 mm before rounding), or null if obstructed or no detection in the pickup region. X range [-100,60] mm. The block starts within ±20 mm of center.
- `{"tool":"check_bin"}`: 100 ms. `reply['reading']` has `occluded` bool and `occupied` = true/false based on noisy center occupancy or null when obstructed. Not the delivery judge. Both sensors sample on request arrival.
- `{"tool":"pick","target_x": number}`: absolute X mm in [-100,60]. Runs the 8 s retry; control returns after 4.8 s during retraction (`stage` = `returning`, `ends` = final tick). One more pick only. Needs 8 s remaining at admission.
- `{"tool":"request_help"}` ends the attempt. `{"tool":"done"}` declares success and ends the attempt.

All replies include `tick`, `reads_left`, `picks_left`, `deadline`, and `stop` (null unless terminal). Ticks are 2 ms. You begin at tick 4000 and the deadline is 12000 (24 s). Sensor replies also carry `captured` in ticks. Runner charges decision time, not user-controlled. Sensor delay and inference advance physics. Do not try to burn time. Make a single design using this information, checking it against hypothetical replies only. There is no access to the development simulator or other supervisors.
