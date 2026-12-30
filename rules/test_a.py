import unittest

from supervisor_a import supervise


def reply(**reading):
    return {"stop": None, "reading": reading}


EMPTY = reply(occluded=False, occupied=False)
FULL = reply(occluded=False, occupied=True)
VISIBLE = reply(occluded=False, part_xy_mm=[12, -120])
HELP = {"tool": "request_help"}
DONE = {"tool": "done"}


class Decisions(unittest.TestCase):
    def setUp(self):
        self.agent = supervise()
        self.assertEqual(next(self.agent), {"tool": "check_bin"})

    def test_bin_priority_and_single_positive(self):
        self.assertEqual(self.agent.send(FULL), DONE)

    def test_repeat_at_center(self):
        self.assertEqual(self.agent.send(EMPTY), {"tool": "observe"})
        self.assertEqual(self.agent.send(VISIBLE), {"tool": "pick", "target_x": 0})
        self.assertEqual(
            self.agent.send({"stop": None, "stage": "returning"}), {"tool": "check_bin"}
        )
        self.assertEqual(self.agent.send(FULL), DONE)

    def test_no_third_pick(self):
        self.agent.send(EMPTY)
        self.agent.send(VISIBLE)
        self.agent.send({"stop": None})
        self.assertEqual(self.agent.send(EMPTY), HELP)

    def test_missing(self):
        self.agent.send(EMPTY)
        self.assertEqual(self.agent.send(reply(occluded=False, part_xy_mm=None)), HELP)

    def test_occluded_bin(self):
        self.assertEqual(self.agent.send(reply(occluded=True, occupied=None)), HELP)

    def test_occluded_table(self):
        self.agent.send(EMPTY)
        self.assertEqual(self.agent.send(reply(occluded=True, part_xy_mm=None)), HELP)

    def test_deadline(self):
        with self.assertRaises(StopIteration):
            self.agent.send({"stop": "timeout"})
