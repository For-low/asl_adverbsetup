"""Drive the Trakr with the laptop keyboard over the network SDK (AI walking mode). Standalone, one file.

  python3 examples/keyboard_drive.py            real robot (192.168.3.50:15251), robot must show [SOCKETS] Hearing
  python3 examples/keyboard_drive.py --mock     fake robot, no hardware (uses mock_sdk/)

CONNECTING MAKES THE ROBOT STAND UP. Clear 2 m around it and keep a second person at the robot's POWER SWITCH:
the handheld controller does NOT stop the robot in network mode.

Every key press = one pulse: that command for 3 s, then zero by itself. Holding a key keeps it going.
  w / s or up / down     forward / backward          a / d   step left / right
  j / l or left / right  turn left / right           1 2 3 4 speed level (0.05 0.10 0.15 0.20 m/s, 0.10 0.20 0.25 0.30 rad/s)
  SPACE or Esc = STOP     x = SIT (when stopped; the robot will not stand again until the program restarts)
  q twice = quit and leave the robot STANDING     Ctrl-C = zero speed and quit
Limits: 0.2 m/s and 0.3 rad/s commanded (the robot turns up to about 1.7 x faster than commanded)."""
import argparse, os, queue, select, sys, threading, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
IP, PORT, HZ = "192.168.3.50", 15251, 400
VEL = {"yaw": 2, "right": 3, "fwd": 4}            # plan.torso.vel index of each command
LIN = [0.05, 0.10, 0.15, 0.20]; YAW = [0.10, 0.20, 0.25, 0.30]; LIM = np.array([0.2, 0.2, 0.3])
DIRS = {"w": (1, 0, 0), "s": (-1, 0, 0), "a": (0, -1, 0), "d": (0, 1, 0), "j": (0, 0, 1), "l": (0, 0, -1)}
ARROWS = {"A": "w", "B": "s", "C": "l", "D": "j"}
ACC = np.array([0.4, 0.4, 1.0])                    # command ramp per second
PULSE = 3.0


class Keys:
    """Single key presses from the terminal (Linux), on a background thread."""
    def __init__(self):
        import termios, tty
        self.q = queue.Queue(); self.stop = False
        self.fd = sys.stdin.fileno(); self.old = termios.tcgetattr(self.fd); tty.setcbreak(self.fd)
        termios.tcflush(self.fd, termios.TCIFLUSH)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        while not self.stop:
            if select.select([self.fd], [], [], 0.1)[0]:
                for ch in os.read(self.fd, 64).decode(errors="ignore"):
                    self.q.put(ch)

    def get(self):
        try:
            k = self.q.get_nowait()
        except queue.Empty:
            return None
        if k == "\x1b":                            # arrow keys arrive as Esc [ A..D
            nxt = []
            for _ in range(2):
                try:
                    nxt.append(self.q.get(timeout=0.03))
                except queue.Empty:
                    break
            if nxt and nxt[0] in "[O":
                return ARROWS.get(nxt[1] if len(nxt) > 1 else "", None)
        return k.lower() if k.isalpha() else k

    def close(self):
        import termios
        self.stop = True; termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)


class Robot:
    def __init__(self, mock):
        sys.path.insert(0, str(ROOT / "mock_sdk") if mock else os.environ.get("TRAKR_SDK_PATH", ""))
        import trakr_sdk as sdk
        from trakr_sdk import QuadDataTypes, AlliedDataTypes
        from trakr_sdk import motion_configs as M
        self.M = M; self.robot = sdk.Robot(IP, PORT)
        self.plan = AlliedDataTypes.Plan(); self.state = AlliedDataTypes.State()
        # VENDOR TRAP: these arrays are CLASS attributes shared by plan and state, so reading the state would overwrite the
        # command. Give every object its own arrays.
        for obj in (self.plan, self.state):
            obj.torso.pos = np.zeros(6); obj.torso.vel = np.zeros(6)
            for k in ("pos", "vel", "tor", "kp", "kd"):
                setattr(obj.joint, k, np.zeros(12))
        for k in ("acc", "gyro", "mag", "euler"):
            setattr(self.state.imu, k, np.zeros(3))
        self.config = QuadDataTypes.CONFIG_SET(); self.cfg_in = QuadDataTypes.CONFIG_SET(); self.pending = False

    def connect(self):                             # robot STANDS UP here
        if not self.robot.setup(self.config, self.plan):
            raise RuntimeError("robot.setup failed: is trakr running in Mode 1 and showing [SOCKETS] Hearing?")
        for _ in range(100):
            self.tick(np.zeros(3)); time.sleep(0.005)
        self.robot.getConfig(self.config)          # change ONLY the motion settings; safety settings untouched
        self.config.motion.planner = self.M.TaskTypes.eMotion
        self.config.motion.strategy.type = self.M.MotionModes.eAIMode
        self.config.motion.strategy.seq = self.M.MotionGaits.eWalk
        self.pending = True

    def tick(self, cmd):
        v = np.zeros(6); v[VEL["fwd"]], v[VEL["right"]], v[VEL["yaw"]] = cmd
        self.plan.torso.vel = v
        if not self.robot.run():
            raise RuntimeError("connection to the robot lost")
        self.robot.getData(self.state); self.robot.getConfig(self.cfg_in)
        if self.pending:                           # send a config only once, never every loop
            self.robot.setConfig(self.config); self.pending = False
        self.robot.setData(self.plan)

    def mode(self):
        m = self.cfg_in.motion
        return "%s/%s" % (getattr(m.planner, "name", m.planner), getattr(m.strategy.type, "name", m.strategy.type))

    def sit(self):                                 # sit; it will not stand again until restarted. Never use kill().
        self.robot.getConfig(self.config); self.config.master.doShutDown(); self.pending = True
        t = time.monotonic()
        while time.monotonic() - t < 3.0:
            self.tick(np.zeros(3)); time.sleep(0.0025)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--mock", action="store_true"); a = ap.parse_args()
    print(__doc__.split("\n\n", 1)[1])
    if not a.mock and input("Type STAND and press Enter to connect (robot stands up): ").strip() != "STAND":
        return
    bot = Robot(a.mock); bot.connect(); keys = Keys()
    level = 1; target = np.zeros(3); cmd = np.zeros(3); t_end = t_stop = t_quit = -1e9; sat = False
    last = time.monotonic(); period = 1.0 / HZ; shown = 0.0
    try:
        while True:
            now = time.monotonic(); dt = now - last; last = now
            k = keys.get(); moving = now < t_end
            if k in (" ", "\x1b"):
                print("\rSTOP" + " " * 40); target[:] = 0; cmd[:] = 0; t_end = -1e9; t_stop = now
            elif k in DIRS:
                want = np.clip(np.array(DIRS[k], float) * [LIN[level], LIN[level], YAW[level]], -LIM, LIM)
                if not bot.mode().endswith("eAIMode"):
                    print("\rnot in AI mode yet (%s), try again" % bot.mode())
                else:
                    target = want; t_end = now + PULSE
            elif k in ("1", "2", "3", "4"):
                level = int(k) - 1; print("\rlevel %s: %.2f m/s, %.2f rad/s" % (k, LIN[level], YAW[level]))
            elif k == "x":
                if moving or now - t_stop < 1.0:
                    print("\rstop first (SPACE), wait 1 s, then x")
                else:
                    print("\rSIT ..."); bot.sit(); sat = True; print("SIT sent. If it still stands, support it and switch the power off."); break
            elif k == "q":
                if now - t_quit < 5.0:
                    print("\rquit: robot left STANDING"); break
                t_quit = now; print("\rq again within 5 s to quit (robot stays STANDING), or x to sit")
            if now >= t_end and np.any(target):
                target[:] = 0; t_stop = now
            cmd = cmd + np.clip(target - cmd, -ACC * dt, ACC * dt)
            if not np.any(target):
                cmd[:] = 0
            bot.tick(cmd)
            if now - shown > 0.5:
                shown = now
                print("\r  L%d  cmd fwd %+.2f right %+.2f yaw %+.2f  mode %s   " % (level + 1, *cmd, bot.mode()), end="", flush=True)
            rest = period - (time.monotonic() - now)
            if rest > 0:
                time.sleep(rest)
    except KeyboardInterrupt:
        print("\rCtrl-C")
    finally:
        if not sat:
            t = time.monotonic()
            while time.monotonic() - t < 1.0:
                try:
                    bot.tick(np.zeros(3)); time.sleep(period)
                except Exception as ex:
                    print("COULD NOT SEND ZERO: %r - switch the power off" % ex); break
            print("sent zero speed")
        keys.close()


if __name__ == "__main__":
    main()
