from supervisor_b import supervise


def trace(views, bins, expected, *, target=None, delays=()):
    policy = supervise()
    action = next(policy)
    tick, reads, picks = 4000, 4, 1
    for index, view in enumerate(views):
        assert action == {"tool": "observe"}
        tick += delays[index] if index < len(delays) else 0
        reads -= 1
        reading = {"occluded": view == "blocked",
                   "part_xy_mm": [view, 1] if isinstance(view, int) else None}
        action = policy.send(dict(tick=tick + 50, captured=tick, reading=reading,
                                  reads_left=reads, picks_left=picks, deadline=12000, stop=None))
        tick += 50
    if target is not None:
        assert action == {"tool": "pick", "target_x": target}
        assert tick <= 8000 and -100 <= target <= 60
        picks = 0
        action = policy.send(dict(tick=tick + 2400, stage="returning", ends=tick + 4000,
                                  reads_left=reads, picks_left=picks, deadline=12000, stop=None))
        tick += 2400
    for index, occupied in enumerate(bins, len(views)):
        assert action == {"tool": "check_bin"} and reads > 0
        tick += delays[index] if index < len(delays) else 0
        reads -= 1
        reading = {"occluded": occupied is None, "occupied": occupied}
        action = policy.send(dict(tick=tick + 50, captured=tick, reading=reading,
                                  reads_left=reads, picks_left=picks, deadline=12000, stop=None))
        tick += 50
    assert action == {"tool": expected}, action


trace([None], [True, None, None], "done")
trace([None], [False, True, True], "done")
trace([None], [True, True, False], "request_help")
trace(["blocked", "blocked"], [None, None], "request_help")
trace(["blocked", None], [False], "request_help")
trace(["blocked", -7], [True, True], "done", target=-7)
trace([6], [True, None, True], "done", target=6)
trace([0], [None, True, None], "request_help", target=0)
trace([5], [False, True, True], "request_help", target=5)
trace([5], [False, True, True], "done", target=5, delays=(0, 0, 0, 450))
trace([-2], [True, True, False], "request_help", target=-2, delays=(0, 0, 449))
trace([-2], [True, True], "done", target=-2, delays=(0, 0, 450))
trace([4], [], "request_help", delays=(4000,))
