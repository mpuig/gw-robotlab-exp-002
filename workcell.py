"""Development harness. Only JSON requests and replies cross the supervisor boundary."""

import copy
import math
from dataclasses import dataclass

import mujoco as mj
import numpy as np

import sensors
from retry_probe import tape
from src.robot_lab import config, evaluation, simulation

HZ = 500
PICK = 4000
RELEASED = 2400
DEADLINE = 12000
SENSING = 50
READS = 4


@dataclass(frozen=True)
class Start:
    state: bytes
    entered: int | None
    verified: int | None
    events: tuple


class World:
    """Private physics and judge. Tick zero follows the 250 settlement steps."""

    def __init__(self, offset_mm=None, start=None):
        if mj.__version__ != "4.2.0" or mj.mj_versionString() != mj.__version__:
            raise RuntimeError("Expected MuJoCo 4.2.0")
        self.c, self.m = config.load(config.DEFAULT)
        self.window = evaluation.Window(HZ)
        self.aux = mj.MjData(self.m)
        self.corners = evaluation.SIGNS * self.m.geom("block").size
        self.commands = None
        self.events = []
        if start is None:
            state = simulation.prepare(self.m, offset_mm, 250)
            self.tick = 0
        else:
            state = np.frombuffer(start.state, dtype=np.float64).copy()
            self.tick = PICK
            self.window.enter, self.window.first = start.entered, start.verified
            self.events = list(start.events)
        self.d = simulation.restore(self.m, state)
        np.testing.assert_array_equal(simulation.snapshot(self.m, self.d), state)
        self.measure(score=start is None)

    def measure(self, score=True):
        simulation.check(self.d, 0.5 + self.tick / HZ)
        simulation.forward(self.m, self.d, self.aux)
        if self.aux.warning.number.any():
            raise RuntimeError("Scratch warning")
        part = self.aux.geom("block")
        goal = self.aux.site("interior")
        self.xyz = tuple(map(float, part.xpos))
        if not score:  # The shared boundary was scored before branching.
            return
        ok = evaluation.inside(
            self.corners,
            part.xpos,
            part.xmat.reshape(3, 3),
            goal.xpos,
            goal.xmat.reshape(3, 3),
            self.m.site("interior").size,
            self.c["geometry_epsilon_m"],
        )
        if ok != (self.window.enter is not None):
            self.events.append((self.tick, "enter" if ok else "exit"))
        if self.window.update(self.tick, ok):
            self.events.append((self.tick, "verified"))

    def move(self, x):
        self.commands = tape(self.c, x)
        self.began = self.tick

    def advance(self, ticks):
        for _ in range(min(ticks, DEADLINE - self.tick)):
            if self.commands is not None:
                k = self.tick - self.began
                if k == PICK:
                    self.commands = None
                elif k % 5 == 0:
                    self.d.ctrl[:] = self.commands[k // 5]
            mj.mj_step(self.m, self.d)
            self.tick += 1
            self.measure()


def prepare(offset_mm):
    if not math.isfinite(offset_mm) or abs(offset_mm) > 20:
        raise ValueError("Outside development range")
    world = World(offset_mm)
    world.move(0)
    world.advance(PICK)
    return Start(
        simulation.snapshot(world.m, world.d).tobytes(),
        world.window.enter,
        world.window.first,
        tuple(world.events),
    )


class Session:
    """Trusted runner. Pass only the returned dictionaries to a supervisor."""

    def __init__(self, start, view, seed):
        if view not in ("clear", "partial") or type(seed) is not int or seed < 0:
            raise ValueError("Invalid sensor schedule")
        self.world = World(start=start)
        self.first = start.verified
        self.seed, self.view = seed, view
        self.reads = {"observe": 0, "check_bin": 0}
        self.retry = None
        self.stop = None
        self.history = [{"tool": "pick", "target_x": 0, "started": 0, "returned": PICK}]

    def status(self):
        return {
            "tick": self.world.tick,
            "deadline": DEADLINE,
            "reads_left": READS - sum(self.reads.values()),
            "picks_left": int(self.retry is None),
        }

    def request(self, action, *, latency_ms):
        if self.stop is not None:
            raise RuntimeError("Session already ended")
        if (
            type(latency_ms) not in (float, int)
            or not math.isfinite(latency_ms)
            or latency_ms < 0
        ):
            raise ValueError("Invalid runner latency")
        w = self.world
        issued = w.tick
        w.advance(math.ceil(latency_ms / 2))
        arrived = w.tick
        tool = action.get("tool") if isinstance(action, dict) else None
        reply = {}
        if arrived == DEADLINE:
            self.stop = "timeout"
        elif not isinstance(tool, str) or set(action) != (
            {"tool", "target_x"} if tool == "pick" else {"tool"}
        ):
            self.stop = "invalid_request"
        elif tool in self.reads:
            if sum(self.reads.values()) >= READS:
                self.stop = "read_limit"
            else:
                reading = sensors.sample(
                    tool, self.view, self.seed, self.reads[tool], w.xyz
                )
                self.reads[tool] += 1
                w.advance(SENSING)
                if w.tick < DEADLINE:
                    reply = {"captured": arrived, "reading": reading}
        elif tool == "pick":
            x = action["target_x"]
            if self.retry is not None:
                self.stop = "pick_limit"
            elif type(x) not in (int, float) or not -100 <= x <= 60:
                self.stop = "invalid_target"
            elif w.tick + PICK > DEADLINE:
                self.stop = "insufficient_time"
            else:
                self.retry = arrived
                w.move(x)
                w.advance(RELEASED)
                reply = {"stage": "returning", "ends": arrived + PICK}
        elif tool in ("done", "request_help"):
            self.stop = tool
        else:
            self.stop = "invalid_request"
        if w.tick == DEADLINE:
            self.stop = "timeout"
        reply.update(self.status(), stop=self.stop)
        self.history.append(
            {
                "action": copy.deepcopy(action),
                "issued": issued,
                "latency_ms": latency_ms,
                "arrived": arrived,
                "reply": copy.deepcopy(reply),
            }
        )
        return reply

    def finish(self):
        if self.stop == "closed":
            raise RuntimeError("Session already ended")
        if self.stop is None:
            raise RuntimeError("Missing terminal action or timeout")
        w = self.world
        stopped = w.tick
        w.advance(DEADLINE - stopped)
        verified = w.window.first
        claim = None
        if self.stop == "done":
            claim = (
                "false"
                if verified is None
                else "early"
                if verified > stopped
                else "verified"
            )
        self.report = {
            "first_delivery": self.first,
            "retry": self.retry,
            "delivery": verified,
            "stop": self.stop,
            "stopped": stopped,
            "claim": claim,
            "deadline": w.tick,
            "events": w.events,
            "history": self.history,
        }
        self.stop = "closed"
        return self.report
