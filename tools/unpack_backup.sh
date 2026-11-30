#!/usr/bin/env bash
# On the LAPTOP: unpack a robot backup into robot_backup/, check it for secrets, print a summary.
#   bash tools/unpack_backup.sh robot_backup/trakr_backup_YYYYmmdd_HHMMSS.tar.gz
set -eu
cd "$(dirname "$0")/.."
F=$1; D=robot_backup/$(basename "$F" .tar.gz); mkdir -p "$D"; tar -xzf "$F" -C "$D"
echo "== unpacked to $D ($(du -sh "$D" | cut -f1))"
echo "== lines that may hold secrets (check them; keep robot_backup/ out of git):"
grep -r -n -I -i -E "pass(word|wd)?\s*[:=]|psk|secret|token|api_?key" "$D" | grep -v -E "^\S+:\s*\\$ " | head -20 || echo "   none found"
echo "== policies"; python3 -I tools/inspect_policy.py $(find "$D" -path "*share/policy/*.pt") 2>&1 || true
echo "== robot model files"; find "$D" -iname "*.urdf" -o -iname "*.xml" -o -iname "*.stl" -o -iname "*.dae" | head -20
echo "== settings files"; find "$D/container" -path "*share*" -iname "*.yaml" -o -iname "*.yml" -o -iname "*.json" -o -iname "*.info" | head -40
