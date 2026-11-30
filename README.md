# Addverb Trakr: lab setup guide

How to connect to, start and drive the lab's **Addverb Trakr** quadruped from a Linux laptop, and what is inside it.
Collected while working with robot **ARQ00008** (software image 1.3.3) in November 2026. Things marked *(seen)* were
checked on this robot; anything else is from the vendor documents and may differ on yours.

> **Passwords are not in this repository.** Ask the lab admin for the robot Wi-Fi password, the robot computer login and
> the Jetson login. The robot Wi-Fi password is also in the Addverb user manual (p.18).

## 1. Safety first
- **Connecting through the SDK makes the robot STAND UP.** Clear 2 m around it before you connect.
- **In network mode the handheld (DualSense) controller does NOT stop or sit the robot** *(seen)*. Keep a second person
  at the robot's **power switch** for every motion test.
- Ways to stop: zero speed from your program (SPACE in the example), sit from your program (`doShutDown()`), the power switch.
- **Never** send the SDK `kill()` (cuts actuator power, the robot drops; the vendor warns it can damage hardware), and do not
  change the safety settings (`CONFIG_SET.safety`).
- Start with small commands (0.1-0.2 m/s, 0.2 rad/s). The robot turns faster than commanded (section 7).

## 2. What is in the robot
| Part | Details |
|---|---|
| Main computer (inside the body) | Intel Core i7-1165G7 (4 cores, 8 threads), 31 GB RAM, 234 GB NVMe, no GPU. Ubuntu 22.04, Docker. Hostname `quad-Default-string`. **This runs the walking.** *(seen)* |
| Robot software | Docker image `addverb/trakr:1.3.3` (Ubuntu 20.04 inside, C++ with libtorch on the CPU, OCS2 + Pinocchio for the model-based mode). Program `trakr` *(seen)* |
| Walking policies | `/opt/trakr/share/policy/` inside the container: `policy_ppo_1.pt` (31 Mar 2026, MLP 48-256-128-64-12) and `policy_ppo_2.pt` (18 Aug 2026, MLP 48-512-256-128-64-12), TorchScript, ELU. Both load at start; which one AI mode uses is not known *(seen)* |
| Robot model | `/opt/trakr/share/urdf/trakr.urdf` and MuJoCo `/opt/trakr/share/xml/trakr.xml` (container) |
| Robot settings | `/opt/trakr/share/robot/*.yaml` (mass, gait timing, joint offsets). Stored on the host in `/home/quad/.trakr/robot`, so edits survive restarts. **Do not edit** |
| IMU | Xsens, on USB-serial (FTDI, `/dev/ttyUSB0`) |
| Motor boards | two, on Ethernet: 192.168.1.49 (robot port 192.168.1.50) and 192.168.2.49 (192.168.2.50), probably front and rear legs |
| Jetson (on the back, outside the body) | **Jetson Orin Nano Developer Kit** in a Waveshare case. **Not needed for walking.** Ethernet to the robot body, RealSense camera on its USB. Powered by the robot through a yellow XT connector: about 12.5 V measured while the robot stands. It starts by itself when power arrives (no power button: the holes marked POWER/RESET on the case hold Wi-Fi antenna connectors). Barrel jack takes 9-20 V, centre positive. Login: ask the lab admin |
| Head camera | **Intel RealSense D435i** (not D455), plugged into the Jetson, not into the main computer. The robot software has no camera code |
| Leg order | FL, FR, RL, RR; each adduction, hip, knee |

## 3. Network
- The robot makes its own Wi-Fi: **`AddverbTrakr_000xx`** (ours: `AddverbTrakr_00008`). Robot computer **192.168.3.50**,
  access point 192.168.3.1, your laptop gets an address such as 192.168.3.100.
- SDK socket: **192.168.3.50, TCP port 15251**.
- The robot Wi-Fi has no internet. To keep internet on the laptop, use a **wired** connection for internet and tell the
  robot Wi-Fi never to become the default route:
  ```bash
  nmcli con modify AddverbTrakr_00008 ipv4.never-default yes ipv4.ignore-auto-dns yes ipv6.method disabled
  ```
  Phone USB tethering at the same time was unreliable for us; a wired router worked.
- Check the link: `ping 192.168.3.50`. Wi-Fi delay varies (40-60 ms typical, spikes over 400 ms seen).

## 4. Start the robot in network mode
1. Robot **sitting**, battery on. If the default (controller) program is running, exit it with the controller: **O twice** (manual p.18).
2. Laptop on the robot Wi-Fi, then
   ```bash
   ssh quad@192.168.3.50
   ./run_docker.sh                                   # prints "Addverb Trakr Deployment Image, Version 1.3.3"
   sed -i 's/Mode: .*/Mode: 1/' /opt/trakr/share/control/interface.yaml   # 0 = PS5 controller, 1 = network, 2 = keyboard
   trakr
   ```
3. Wait until it prints **`[SOCKETS] Hearing`**: it is now waiting for your program.
4. Run your program on the laptop (section 6). When done, sit the robot, stop `trakr` (Ctrl-C) and `exit` the container.
- "Robot Already Running! Please Exit the Robot through Controller" means a container is already running.
- Switching the robot off and on returns it to controller mode (Mode 0).
- Mode 2 (keyboard) gives fixed-speed commands typed into the `trakr` terminal (manual pp.20-21), not continuous speeds.

## 5. Install the SDK on the laptop
The **Python/C++ SDK (`trakr_sdk`) comes from Addverb with the robot**; it is not public. Ask the lab admin or Addverb for
the version that matches the robot image (SDK v1.2.x worked with image 1.3.3). Linux only.
```bash
sudo apt install build-essential cmake libeigen3-dev
python3 -m pip install pybind11 numpy
cd trakr_sdk/cpp/trakr_cpp_sdk && mkdir -p build && cd build
cmake -Dpybind11_DIR="$(python3 -m pybind11 --cmakedir)" -DPython_EXECUTABLE="$(which python3)" ..
make -j"$(nproc)"                                   # builds the C++ library and the Python bindings
```
- The vendor targets **Python 3.8**. For another Python (we used 3.10), change the two `3.8` lines in
  `cpp/trakr_cpp_sdk/CMakeLists.txt` (`PYBIND11_PYTHON_VERSION`, `find_package(Python ...)`) before building.
- Then either `sudo make install` and `python3 -m pip install .` in `trakr_sdk/python` (its `setup.py` lists a bogus
  `socket` dependency: remove it if pip fails), or skip installing and point Python at the package:
  `export TRAKR_SDK_PATH=/path/to/trakr_sdk/python` (the example below uses this).
- Public Addverb RL code (training, MuJoCo playback): https://github.com/HumanoidAddverb/trakr_legged_rl and
  https://github.com/HumanoidAddverb/gym_to_mujoco . Their `policy_1.pt` files are **not** the ones on the robot.

## 6. Drive it: `examples/keyboard_drive.py`
```bash
python3 examples/keyboard_drive.py --mock      # try it first with the fake robot (no hardware)
python3 examples/keyboard_drive.py             # real robot (type STAND to connect)
```
Arrow keys or w/s = forward/back, a/d = sideways, arrows left/right or j/l = turn, 1-4 = speed level, **SPACE = stop**,
x = sit, q twice = quit (robot stays standing). Each press moves for 3 s and then stops by itself.
Offline test: `unshare -rn sh -c "ip link set lo up && python3 tests/keyboard_drive_test.py"`.

SDK facts used by the example:
- Command: `plan.torso.vel` (6 numbers): **[2] = yaw rad/s (+ anticlockwise), [3] = sideways m/s (+ right), [4] = forward m/s**; the rest 0.
- Loop at about 400 Hz: `run()`, `getData(state)`, `getConfig()`, `setConfig()` **only when something changed**, `setData(plan)`. Nothing blocking in the loop.
- **Vendor Python trap:** `plan` and `state` share class-level numpy arrays, so reading the state can overwrite your command.
  Give each object its own arrays (see the example).
- AI walking: `motion.planner = eMotion`, `strategy.type = eAIMode`, `strategy.seq = eWalk`. Classical (MPC) mode also exists.
- Sit: `config.master.doShutDown()` (it will not stand again until the program reconnects).
- `getConfigStatus()` stayed at 2 for us even though the mode changed; trust the mode read back from `getConfig()`.
- State read back: `torso.vel[0..2]` = gyro (signs of 0 and 1 flipped), `torso.vel[4]` = forward speed estimate (matched an
  external camera within about 0.01 m/s), `torso.vel[3]` = sideways, `torso.pos[5]` = body height (about 0.245 m),
  `imu.euler[2]` always 0 (no heading), joint `pos/vel/tor` x 12, battery voltage and current.

## 7. How it behaves (AI mode, flat floor, image 1.3.3)
- **Forward** works from about 0.10 m/s; the robot reaches 75-90 % of the command. 0.05 does not move it.
- **Backward: commands up to -0.20 m/s did not move it at all.** (With the controller it walks backward very slowly.)
- **Sideways:** nothing up to 0.10 m/s; about 0.6 x the command at 0.15-0.20.
- **Turning is faster than commanded:** 0.2 rad/s gives about 0.26-0.31, 0.3 gives about 0.46-0.53. +0.1 did not turn it.
- Motion starts about 0.5 s after a command; after zero it stops within about 1 s, sliding about 3 cm at 0.1 m/s.
- Our program loop reached 260-380 Hz over Wi-Fi (not 400).

## 8. Look inside the robot without changing it (`tools/`)
All read-only; nothing is written on the robot's disk, nothing installed or changed.
```bash
mkdir -p robot_backup
# robot computer specs, software versions, and a copy of /opt/trakr (policies, URDF, settings), streamed to the laptop.
# Needs ./run_docker.sh running in another ssh terminal (do not start trakr).
ssh quad@192.168.3.50 'FULL=1 bash -s' < tools/collect_robot_info.sh > robot_backup/trakr_backup_full.tar.gz
bash tools/unpack_backup.sh robot_backup/trakr_backup_full.tar.gz   # unpack, flag secrets, print policy layer sizes
ssh quad@192.168.3.50 'bash -s' < tools/check_camera.sh             # which USB devices / cameras the robot computer sees
```
Keep `robot_backup/` private (it is Addverb's software).

## 9. Open questions
- Which policy AI mode uses, and its observation order and scaling (compiled into the robot program).
- Why `getConfigStatus()` reports 2.
- Whether the Jetson power stays on when the robot sits.
