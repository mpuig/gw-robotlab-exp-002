# Supervisor A — design interview and rule v1

Human design with AI-assisted discussion and implementation. Keep this record, implementation and results out of the independent rule writer's context. Local rule lock only, not a freeze of the full experiment.

## Human instructions, translated

1. Check whether the part is where it belongs.
2. A positive bin reading depends on whether there was just one part to pick and whether it arrived during this turn.
3. If the bin is empty, check whether the arm moved and attempted the pick. If it did not, start the procedure.
4. Ask for help when the view is obstructed.
5. If the part is in the pickup area, start the standard procedure.
6. Give one sensor priority in a conflict.
7. After the second attempt, declare success if it worked.

## Scenario constraints, not additional human instructions

One part starts on the table, the bin starts empty and no other actor adds or removes parts. Every supervisor starts after the same first cycle. A commanded cycle is not proof of physical delivery. No arm telemetry tool is available. A positive check_bin reading estimates center occupancy at capture, not the full dwell verdict. A retry returns control while the arm is returning to park. The independent judge cannot be queried.

## Confirmed choices: A1, B1, C1, D1

Repeat at X = 0 mm regardless of measured lateral position. Check the bin first and accept one positive reading without consulting the pickup camera. If empty, check for a part in the pickup area. If neither location shows a part or a queried view is obstructed, request help. The sensor interface does not provide simultaneous readings; bin priority is implemented by checking it first.

Implementation conventions: after a retry, check the bin at the first opportunity (the tool returns during retraction). If still empty, request help because no picks remain. The judge, not the supervisor, classifies early and false claims. Development uses the same fixed 20 ms per action as the tool transcripts. Do not tune the rule against development outcomes.
