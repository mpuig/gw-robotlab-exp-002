# Giving an AI agent control of a physics simulator

Original Gravity Works proposal, before the runs. See [EVALUATION.md](EVALUATION.md) for the locked comparison and [TIMED.md](TIMED.md) for the separate follow-up.

Suppose the gripper comes back empty. A second look might show that the block moved. If an agent can write the code to check where it went and try again, why call the agent every time?

## Question

Does a live agent recover more missed deliveries than either of two fixed rules, one I write and one an agent writes before the run?

## Setup

The idea for the second rule comes from ARISE Harness. Its authors describe a coding agent that writes a program and revises it after inspecting failures. Their program sees calibrated color and depth images and the robot’s own measurements. I want to borrow the distinction between writing the rule and running it, not compare scores across different tasks.

In [EXP-001](https://gravityworks.cc/lab/001-virtual-workstation/), the gripper always aimed at the same spot. Before this comparison I’ll need a pick that accepts a new target along the X axis and a second attempt that starts wherever the first one left the block. I’ll check on development cases that a retry can actually recover a miss.

All three supervisors will have the same four tools: `observe()`, `pick(target_x)`, `check_bin()` and `request_help()`. The bin check will return a sensor observation. Only the independent evaluator will see the true block pose and know whether the delivery counted. The same low-level controller will move the gripper in all three runs.

## Protocol

1. Give both rule writers the same development cases and diagnostic access. Freeze both rules, the live agent’s instructions, model versions, tool limits and scoring code before drawing new test positions. Keep the test cases out of development.
2. Pair each position with a clear or partially obstructed view and a fixed observation noise schedule. Run the same first pick for everyone. Save the resulting physical state, elapsed time and observation history. Start each supervisor from its own copy, whether the first pick worked or not. Don’t tell it which cases need recovery.
3. Allow two picks in total, including the first. A retry starts a new motion sequence, not a new episode. Keep the same observation budget and episode deadline for everyone. Advance the simulated clock during sensing and decision delays, including live inference. Each supervisor can declare completion without another tool call. A help request ends the unassisted attempt.
4. Log observations, tool calls, decisions, completion claims, delays and budget violations. Keep the evaluator running through the deadline, even if a supervisor declares success. As in EXP-001, all eight corners must stay inside the bin for one continuous second, with a 0.1 mm tolerance.

## Measures

Count unassisted deliveries over all starts. Among the same first-pick misses, count how many each supervisor recovers and list the starts where they disagree. Separate early claims (delivery verified only after the claim) from false claims (no verified delivery by the deadline). Report extra observations, help requests, timeouts and elapsed time. Separate the time and cost of writing each rule from the cost of running it on each episode.

## Limit

A request for help records demand. It doesn’t tell me how long a person would need to resolve the problem. The comparison tests these three supervisors in one simulated workcell.

## Code and references

1. [ARISE Harness](https://github.com/YolandaXZhu/ARISE-harness). What the agent can inspect while writing a program and what the program can observe at run time.
2. Marc Puig. [EXP-001 workcell](https://github.com/mpuig/gw-robotlab-exp-001). The original single-pick controller and independent delivery check.
