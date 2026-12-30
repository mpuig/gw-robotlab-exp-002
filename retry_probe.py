"""Development only: can an X correction rescue a miss without resetting physics?"""

import csv
import sys

import mujoco as mj
import numpy as np

from src.robot_lab import config, controller, runner, simulation


def tape(c, target_mm):
    policy = controller.Scripted(c, "nominal")
    for i in range(1, 5):
        _, *rest = policy.points[i]
        policy.points[i] = (target_mm / 1000, *rest)
    policy.reset()
    return np.array(
        [
            policy.act(
                controller.Observation(k, (), (), policy.schedule.phase(k))
            ).targets_m
            for k in range(0, 4000, 5)
        ]
    )


def main():
    assert mj.__version__ == mj.mj_versionString() == "4.2.0"
    c, m = config.load(config.DEFAULT)
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        [
            "start_mm",
            "first_D",
            "after_x_mm",
            "retry",
            "target_mm",
            "retry_D",
            "elapsed_s",
        ]
    )
    for x in (-18, -12, 0, 12, 18):
        initial = simulation.prepare(m, x, 250)
        first = runner.Episode(m, c, initial, "nominal", str(x), x)
        result = first.run()
        assert result["valid"] and result["M"]
        np.testing.assert_array_equal(tape(c, 0), first.trace["actions"])
        state = first.trace["states"][-1].copy()
        # Privileged development diagnostic, never a supervisor observation.
        actual = float(first.trace["block_pos"][-1, 0] * 1000)
        if result["D"]:
            out.writerow([x, True, actual, "none", "", "", 8])
            continue
        assert not first.trace["inside"].any()
        for name, target in [("repeat", 0), ("oracle_x", actual)]:
            assert -100 <= target <= 60
            retry = runner.Episode(
                m, c, state.copy(), "nominal", str(x), x, actions=tape(c, target)
            )
            verdict = retry.run()
            assert verdict["valid"] and verdict["M"]
            np.testing.assert_array_equal(retry.trace["states"][0], state)
            end = simulation.restore(m, retry.trace["states"][-1])
            simulation.check(end, 16.5)  # Includes 0.5 s of initial settlement.
            out.writerow([x, False, actual, name, target, verdict["D"], 16])


if __name__ == "__main__":
    main()
