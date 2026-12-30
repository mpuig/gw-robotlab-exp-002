def supervise():
    read_ticks = 50
    pick_ticks = 4000
    dwell_ticks = 500

    reply = yield {"tool": "observe"}
    if reply["stop"] is not None:
        return

    # Retry a blocked view once, reserving two checks for a possible retry.
    if (reply["reading"]["occluded"] and reply["reads_left"] >= 3
            and reply["deadline"] - reply["tick"] > read_ticks):
        reply = yield {"tool": "observe"}
        if reply["stop"] is not None:
            return

    view = reply["reading"]
    xy = None if view["occluded"] else view["part_xy_mm"]
    retried = xy is not None
    if retried:
        # Keep one sensor interval of headroom for admission latency.
        if (not reply["picks_left"] or reply["reads_left"] < 2
                or reply["deadline"] - reply["tick"] < pick_ticks + read_ticks):
            yield {"tool": "request_help"}
            return
        target = max(-100, min(60, xy[0]))
        reply = yield {"tool": "pick", "target_x": target}
        if reply["stop"] is not None:
            return

    saw_empty = False
    positives = 0
    first_positive = None
    while reply["reads_left"] and reply["deadline"] - reply["tick"] > read_ticks:
        if reply["reads_left"] == 1 and not positives and (retried or saw_empty):
            break  # A lone positive could not change the decision.
        reply = yield {"tool": "check_bin"}
        if reply["stop"] is not None:
            return
        view = reply["reading"]
        if view["occluded"] or view["occupied"] is None:
            continue
        if not view["occupied"]:
            saw_empty = True
            positives = 0
            first_positive = None
            continue

        if first_positive is None:
            first_positive = reply["captured"]
        positives += 1
        if reply["captured"] - first_positive >= dwell_ticks:
            yield {"tool": "done"}
            return

    # Short spans are estimates, not dwell measurements. A fresh empty bin
    # during retraction makes a subsequent arrival too recent to trust.
    if retried:
        confident = positives >= 2 and not saw_empty
    else:
        confident = positives >= 2 or (positives == 1 and not saw_empty)
    yield {"tool": "done" if confident else "request_help"}
