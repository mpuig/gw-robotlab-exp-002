"""Marc Puig's A1/B1/C1/D1 decisions. Public observations only."""


def supervise():
    """Yield one action, then receive its public reply. Stop on any terminal reply."""
    for attempt in (1, 2):
        reply = yield {"tool": "check_bin"}
        if reply["stop"]:
            return
        reading = reply["reading"]
        if reading["occluded"] or reading["occupied"] is None:
            break
        if reading["occupied"]:
            yield {"tool": "done"}
            return
        if attempt == 2:
            break

        reply = yield {"tool": "observe"}
        if reply["stop"]:
            return
        reading = reply["reading"]
        if reading["occluded"] or reading["part_xy_mm"] is None:
            break

        reply = yield {"tool": "pick", "target_x": 0}
        if reply["stop"]:
            return

    yield {"tool": "request_help"}
