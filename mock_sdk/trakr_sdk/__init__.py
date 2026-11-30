"""FAKE robot for dry runs (no hardware). Mimics the vendor package, including its shared class arrays. Known response:
forward gain 0.9, right 0.8, yaw 1.1, delay 0.2 s, push N = 100 * |command|."""
import time
from collections import deque
import numpy as np
from . import motion_configs as M


class _Joint:
    pos = np.zeros(12); vel = np.zeros(12); tor = np.zeros(12); kp = np.zeros(12); kd = np.zeros(12); timestamp = 0


class _Torso:
    pos = np.zeros(6); vel = np.zeros(6); timestamp = 0


class _IMU:
    acc = np.zeros(3); gyro = np.zeros(3); mag = np.zeros(3); euler = np.zeros(3); timestamp = 0


class AlliedDataTypes:
    class Plan:
        def __init__(self):
            self.torso = _Torso(); self.joint = _Joint()

    class State:
        def __init__(self):
            self.torso = _Torso(); self.joint = _Joint(); self.imu = _IMU()


class _Master:
    shutdown = False

    def doShutDown(self):
        self.shutdown = True


class _Motion:
    def __init__(self):
        self.planner = M.TaskTypes.eGesture; self.strategy = type("S", (), {})(); self.strategy.type = M.MotionModes.eClassicalMode; self.strategy.seq = M.MotionGaits.eStance


class QuadDataTypes:
    class CONFIG_SET:
        def __init__(self):
            self.master = _Master(); self.motion = _Motion()


class Robot:
    def __init__(self, ip, port):
        self.cmd = np.zeros(6); self.hist = deque(); self.v = np.zeros(3); self.cfg = QuadDataTypes.CONFIG_SET(); self.t = None

    def setup(self, config, plan):
        return True

    def run(self):
        now = time.monotonic(); dt = 0.0 if self.t is None else now - self.t; self.t = now
        self.hist.append((now, self.cmd.copy()))
        old = np.zeros(6)
        while len(self.hist) > 1 and self.hist[1][0] <= now - 0.2:
            self.hist.popleft()
        if self.hist and self.hist[0][0] <= now - 0.2:
            old = self.hist[0][1]
        target = np.array([0.9 * old[4], 0.8 * old[3], 1.1 * old[2]])
        self.v += (target - self.v) * min(1.0, dt / 0.1)
        return True

    def getData(self, s):
        n = np.random.randn
        s.torso.vel[:] = [0, 0, self.v[2], self.v[1], self.v[0], 0]; s.torso.vel[3:5] += 0.002 * n(2)
        s.imu.gyro[:] = [0, 0, self.v[2] + 0.005 * n()]; s.imu.acc[:] = [0, 0, 9.81]
        s.joint.tor[:] = 2.0 + 30.0 * np.abs(self.v[0]) + 0.1 * n(12)
        s.torso.timestamp = int(self.t * 1e9)

    def getConfig(self, c):
        c.motion.planner = self.cfg.motion.planner; c.motion.strategy.type = self.cfg.motion.strategy.type; c.motion.strategy.seq = self.cfg.motion.strategy.seq
        return True

    def setConfig(self, c):
        self.cfg.motion.planner = c.motion.planner; self.cfg.motion.strategy.type = c.motion.strategy.type; self.cfg.motion.strategy.seq = c.motion.strategy.seq
        return True

    def setData(self, plan):
        self.cmd = np.array(plan.torso.vel, float).copy(); return True

    def getConfigStatus(self):
        return 0

    def isAlive(self):
        return True
