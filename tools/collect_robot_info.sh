#!/usr/bin/env bash
# READ-ONLY copy of the Trakr robot software and specs, streamed straight to the LAPTOP.
# Nothing is written to the robot's disk, nothing is installed, no setting is changed, nothing is started or stopped.
#
# Before: robot SITTING, `trakr` NOT running. Terminal A: ssh quad@192.168.3.50 ; ./run_docker.sh  (stay at the root@ prompt).
# Then, in a LAPTOP terminal (it asks for the robot password once):
#   ssh quad@192.168.3.50 'bash -s' < tools/collect_robot_info.sh > robot_backup/trakr_backup.tar.gz
#   ssh quad@192.168.3.50 'FULL=1 bash -s' < tools/collect_robot_info.sh > robot_backup/trakr_backup_full.tar.gz
#       FULL=1 also copies all of /opt/trakr (programs and libraries), not only /opt/trakr/share
# Progress messages appear on the screen; the archive goes into the file on the laptop.
#
# What it does on the robot: runs read-only commands (list, print versions, read files) on the robot computer and,
# with `docker exec`, inside the already running container. File copies are read with `tar` and sent over ssh.
# A small working folder is kept in RAM (/dev/shm) for the text reports and is deleted at the end.
# Passwords, keys, shadow files and Wi-Fi settings are never collected.
set -u
TRAKR=${TRAKR:-/opt/trakr}                      # path inside the container (changed only for the laptop test)
OUT=$(mktemp -d /dev/shm/trakr_info.XXXXXX) || { echo "cannot make a RAM folder" >&2; exit 1; }
trap 'rm -rf "$OUT"' EXIT
mkdir -p "$OUT/host" "$OUT/container"
log() { echo "== $*" >&2; }
run() { local f=$1; shift; { echo "\$ $*"; timeout 60 "$@"; echo; } >> "$OUT/$f" 2>&1; }
export PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1

log "1/3 robot computer (host): specs"
H=host/system.txt
run $H uname -a
run $H cat /etc/os-release
run $H hostnamectl status
run $H lscpu
run $H free -h
run $H df -h
run $H lsblk -o NAME,SIZE,TYPE,MODEL
run $H cat /proc/device-tree/model          # exists only on a Jetson / ARM board
run $H ls /etc/nv_tegra_release             # Jetson marker
run $H lspci
run $H lsusb
run $H nvidia-smi -L
run $H ip -brief addr
run $H python3 --version
run $H uptime
run $H ls -la "$HOME"
run $H systemctl list-units --type=service --state=running --no-pager
run $H sh -c 'systemctl list-unit-files --no-pager | grep -i -E "trakr|quad|robot|docker"'
for f in "$HOME"/*.sh; do [ -f "$f" ] && cat "$f" > "$OUT/host/$(basename "$f").txt" 2>/dev/null; done   # start scripts (read)
D=host/docker.txt
run $D docker version
run $D docker images --digests
run $D docker ps -a

C=$(timeout 20 docker ps --format '{{.Names}}' 2>/dev/null | head -1)
if [ -z "$C" ]; then
  log "*** No running container found (or no docker permission). Only host information is saved."
  log "    Start ./run_docker.sh in another ssh terminal and run again for the container part."
else
  IMG=$(docker inspect --format '{{.Config.Image}}' "$C")
  log "2/3 container $C (image $IMG): versions and file lists (read-only commands)"
  run $D docker inspect "$C"
  run $D docker image inspect "$IMG"
  run $D docker history --no-trunc "$IMG"
  X=container/system.txt
  ex() { run $X docker exec -e PYTHONDONTWRITEBYTECODE=1 -e PIP_DISABLE_PIP_VERSION_CHECK=1 -e PIP_NO_CACHE_DIR=1 "$C" sh -c "$1"; }
  ex 'cat /etc/os-release; uname -a; nproc; head -3 /proc/meminfo'
  ex 'python3 --version; python3 -m pip list 2>/dev/null'
  ex 'python3 -c "import torch; print(\"torch\", torch.__version__, \"cuda\", torch.cuda.is_available())"'
  ex 'ls /opt /usr/local/lib'
  ex 'env | grep -i -E "ros|ld_library|path|trakr" | grep -v -i -E "pass|key|token|secret"'
  ex 'which trakr; ls -la "$(which trakr)" 2>/dev/null; ldd "$(which trakr)" 2>/dev/null'
  ex 'dpkg -l 2>/dev/null | grep -i -E "ros|torch|onnx|pinocchio|ocs2|eigen|boost|casadi|cppad|trakr|addverb"'
  ex "du -sh $TRAKR $TRAKR/* 2>/dev/null"
  ex "find $TRAKR -maxdepth 4 -printf '%TY-%Tm-%Td %10s %p\n' 2>/dev/null | sort -k3"
  ex "md5sum $TRAKR/share/policy/* 2>/dev/null"
  FREE=$(df -k --output=avail /dev/shm | tail -1)
  WHAT=share; [ "${FULL:-0}" = 1 ] && WHAT=all
  SRC=$TRAKR/share; [ "$WHAT" = all ] && SRC=$TRAKR
  NEED=$(docker exec "$C" du -sk "$SRC" 2>/dev/null | cut -f1)
  LIMIT=$((FREE / 2)); [ "$LIMIT" -gt 4194304 ] && LIMIT=4194304     # at most 4 GB of RAM and at most half of what is free
  if [ -z "$NEED" ] || [ "$NEED" -gt "$LIMIT" ]; then
    log "*** $SRC is ${NEED:-?} kB, RAM folder has $FREE kB free: NOT copied. Host and version reports are still saved."
  else
    log "3/3 copying $SRC ($((NEED / 1024)) MB) by reading it with tar"
    docker exec "$C" tar -cf - -C "$(dirname "$SRC")" "$(basename "$SRC")" 2>> "$OUT/container/copy_errors.txt" \
      | tar -xf - -C "$OUT/container" 2>> "$OUT/container/copy_errors.txt"
  fi
fi

# never keep anything that looks like a secret
find "$OUT" -type f \( -iname "*shadow*" -o -iname "*id_rsa*" -o -iname "*id_ed25519*" -o -iname "*.pem" -o -iname "*.key" \
  -o -iname "*wpa*" -o -iname "*hostapd*" -o -iname "*.nmconnection" \) -print -delete >&2
log "sending the archive to the laptop"
tar -czf - -C "$OUT" .
log "done. Robot RAM folder removed."
