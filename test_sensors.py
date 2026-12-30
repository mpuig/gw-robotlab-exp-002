import json
import unittest

from sensors import sample

PICKUP = (0.0, -0.12, 0.015)
BIN = (0.0, 0.12, 0.02)


class SensorTests(unittest.TestCase):
    def test_clear_development_first_look(self):
        for seed in range(5):
            camera = sample("observe", "clear", seed, 0, PICKUP)
            self.assertEqual(set(camera), {"pickup_area_mm", "occluded", "part_xy_mm"})
            self.assertFalse(camera["occluded"])
            self.assertIsNotNone(camera["part_xy_mm"])
            self.assertEqual(json.loads(json.dumps(camera)), camera)
            for pos, occupied in [(PICKUP, False), (BIN, True)]:
                self.assertEqual(
                    sample("check_bin", "clear", seed, 0, pos),
                    {"occluded": False, "occupied": occupied},
                )

    def test_clear_camera_noise_and_quantization(self):
        pos = (0.0124, -0.1196, 0.015)
        readings = set()
        for index in range(100):
            camera = sample("observe", "clear", 0, index, pos)
            self.assertFalse(camera["occluded"])
            xy = camera["part_xy_mm"]
            for measured, actual in zip(xy, pos[:2], strict=True):
                self.assertIs(type(measured), int)
                self.assertLessEqual(abs(measured - actual * 1000), 2.5)
            readings.add(tuple(xy))
        self.assertGreater(len(readings), 1)

    def test_outside_pickup_is_not_occlusion(self):
        for pos in [BIN, (-0.105, -0.12, 0.015), (0.065, -0.12, 0.015), (0, -0.205, 0)]:
            self.assertEqual(
                sample("observe", "clear", 0, 0, pos),
                {
                    "pickup_area_mm": {"x": [-100, 60], "y": [-200, 0]},
                    "occluded": False,
                    "part_xy_mm": None,
                },
            )

    def test_bin_uses_noisy_center_on_all_three_axes(self):
        for axis, bounds in enumerate([(-0.06, 0.06), (0.07, 0.17), (0.005, 0.065)]):
            for edge, direction in zip(bounds, (-1, 1)):
                pos = list(BIN)
                for offset, expected in [
                    (-0.003, {True}),
                    (0, {False, True}),
                    (0.003, {False}),
                ]:
                    pos[axis] = edge + direction * offset
                    readings = {
                        sample("check_bin", "clear", 0, i, tuple(pos))["occupied"]
                        for i in range(50)
                    }
                    self.assertEqual(readings, expected)

    def test_partial_alternates_and_masks_the_measurement(self):
        for tool, key, pos in [
            ("observe", "part_xy_mm", PICKUP),
            ("check_bin", "occupied", BIN),
        ]:
            for seed in range(5):
                previous = None
                for i in range(6):
                    reading = sample(tool, "partial", seed, i, pos)
                    self.assertNotEqual(reading["occluded"], previous)
                    previous = reading["occluded"]
                    if reading["occluded"]:
                        self.assertIsNone(reading[key])
                    else:
                        self.assertEqual(reading, sample(tool, "clear", seed, i, pos))

    def test_replay_independent_of_tool_order(self):
        calls = [(tool, i) for tool in ("observe", "check_bin") for i in range(6)]
        positions = {"observe": PICKUP, "check_bin": (0.06, 0.12, 0.02)}

        def replay(order):
            return {(t, i): sample(t, "partial", 0, i, positions[t]) for t, i in order}

        grouped = replay(calls)
        self.assertEqual(grouped, replay(sorted(calls, key=lambda call: call[1])))
        self.assertNotEqual(
            grouped["observe", 0]["occluded"], grouped["check_bin", 0]["occluded"]
        )

    def test_invalid_inputs(self):
        for args in [
            ("unknown", "clear", 0, 0, PICKUP),
            ("observe", "unknown", 0, 0, PICKUP),
            ("observe", "clear", 0, -1, PICKUP),
            ("check_bin", "partial", 0, 1, (0, 0, float("nan"))),
        ]:
            with self.assertRaises(ValueError):
                sample(*args)
