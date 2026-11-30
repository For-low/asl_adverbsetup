"""Offline test of examples/keyboard_drive.py with the fake robot. From the repo root:
  unshare -rn sh -c "ip link set lo up && python3 tests/keyboard_drive_test.py"   (no network needed)"""
import os, pty, select, sys, time, signal
def run(actions):
    pid, fd = pty.fork()
    if pid == 0:
        os.execv(sys.executable, [sys.executable, "examples/keyboard_drive.py", "--mock"])
    out = b""
    def pump(s):
        nonlocal out
        e = time.time() + s
        while time.time() < e:
            if select.select([fd], [], [], 0.05)[0]:
                try: out += os.read(fd, 4096)
                except OSError: return
    for w, k in actions:
        pump(w); os.write(fd, k)
    pump(3)
    done, st = os.waitpid(pid, os.WNOHANG)
    if not done: os.kill(pid, signal.SIGKILL); os.waitpid(pid, 0)
    return bool(done), out.decode(errors="ignore")
ok = lambda n, c: print(("PASS " if c else "FAIL ") + n)
e, o = run([(2, b"w"), (1.0, b""), (0.5, b" "), (1.5, b"x"), (4, b"")]); ok("w moves, space stops, x sits and ends", e and "fwd +0.10" in o and "STOP" in o and "SIT sent" in o)
e, o = run([(2, b"\x1b[D"), (1.0, b"4"), (0.2, b"\x1b[A"), (1.0, b"q"), (0.5, b"q")]); ok("left arrow turns, level 4 up arrow 0.20, q q quits", e and "yaw +0.20" in o and "fwd +0.20" in o and "robot left STANDING" in o and "sent zero" in o)
e, o = run([(2, b"d"), (1.0, b"\x03")]); ok("Ctrl-C sends zero", e and "right +0.10" in o and "sent zero speed" in o)
e, o = run([(2, b"w"), (0.5, b"x"), (0.5, b"q"), (0.3, b"q")]); ok("x while moving refused", "stop first" in o and e)
