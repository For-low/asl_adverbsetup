# Addverb Trakr: quick setup

Passwords: ask the lab admin (Wi-Fi password is also in the Addverb manual, p.18).

## 1. Connect to the robot Wi-Fi
- Turn the robot on. Join the Wi-Fi **`AddverbTrakr_00008`**.
- Robot IP: **192.168.3.50**. Check: `ping 192.168.3.50`
- Want internet too? Use a LAN cable for internet, then run once:
  ```bash
  nmcli con modify AddverbTrakr_00008 ipv4.never-default yes ipv4.ignore-auto-dns yes
  ```

## 2. Start the robot (robot sitting)
```bash
ssh quad@192.168.3.50
./run_docker.sh
sed -i 's/Mode: .*/Mode: 1/' /opt/trakr/share/control/interface.yaml
trakr
```
Wait for **`[SOCKETS] Hearing`**. Now the robot waits for your laptop.

- Mode 0 = controller, 1 = laptop (network), 2 = keyboard.
- "Robot Already Running"? Exit the default program with the controller: press **O twice**.
- Power off/on resets it to controller mode.

## 3. Drive it from the laptop
```bash
python3 examples/keyboard_drive.py --mock   # practice, no robot
python3 examples/keyboard_drive.py          # real robot: it STANDS UP
```
| Key | Action |
|---|---|
| arrows / w s | forward / back |
| arrows left right / j l | turn |
| a d | sideways |
| 1 2 3 4 | speed |
| **SPACE** | **stop** |
| x | sit |
| q q | quit (stays standing) |

## 4. Safety
- Clear 2 m around the robot. It stands up when you connect.
- **The controller does NOT stop the robot in laptop mode.** Keep someone at the power switch.
- Never use the SDK `kill()`. Don't change safety settings.

## 5. What is inside
- **Main computer** (inside the body): Intel i7, 31 GB RAM, no GPU. Runs the walking. Software is in Docker (`addverb/trakr:1.3.3`).
- **Walking policy**: inside Docker at `/opt/trakr/share/policy/` (`policy_ppo_1.pt`, `policy_ppo_2.pt`).
- **Robot model**: `/opt/trakr/share/urdf/trakr.urdf` and `/opt/trakr/share/xml/trakr.xml` (MuJoCo).
- **Jetson Orin Nano** (black box on the back): not needed for walking. Gets about 12.5 V from the robot, only while the robot stands. Turns on by itself (no button).
- **Depth camera** RealSense D435i: plugged into the Jetson, not the main computer.

## 6. Install the SDK (laptop, Linux)
The SDK comes from Addverb with the robot (not public). Build it:
```bash
sudo apt install build-essential cmake libeigen3-dev
pip install pybind11 numpy
cd trakr_sdk/cpp/trakr_cpp_sdk && mkdir build && cd build
cmake -Dpybind11_DIR="$(python3 -m pybind11 --cmakedir)" .. && make -j
export TRAKR_SDK_PATH=/path/to/trakr_sdk/python
```
Not Python 3.8? Change `3.8` to your version in `cpp/trakr_cpp_sdk/CMakeLists.txt` first.

Addverb RL training code: [trakr_legged_rl](https://github.com/HumanoidAddverb/trakr_legged_rl), [gym_to_mujoco](https://github.com/HumanoidAddverb/gym_to_mujoco).

## 7. Good to know
- Speed command `plan.torso.vel`: `[4]` forward, `[3]` right, `[2]` turn.
- It does **not walk backward** from the laptop. Sideways needs more than 0.1 m/s.
- It turns about 1.5x faster than you ask.
- Python SDK bug: `plan` and `state` share arrays. Give each its own (see the example).
- `tools/` has read-only scripts to back up the robot software and check cameras.
