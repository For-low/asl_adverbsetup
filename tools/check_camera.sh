#!/usr/bin/env bash
# READ-ONLY check: does the robot computer see a camera on USB, and which tools exist to read it?
# Nothing is installed, changed or written. Does not open the camera. Run from the LAPTOP:
#   ssh quad@192.168.3.50 'bash -s' < tools/check_camera.sh
s() { echo; echo "\$ $*"; timeout 20 "$@" 2>&1; }
s lsusb
s lsusb -t
s sh -c 'for d in /sys/bus/usb/devices/*; do [ -f "$d/idVendor" ] && echo "$(basename $d)  $(cat $d/idVendor):$(cat $d/idProduct)  $(cat $d/manufacturer 2>/dev/null) / $(cat $d/product 2>/dev/null)  speed $(cat $d/speed 2>/dev/null) Mb/s"; done'
s sh -c 'ls -l /dev/video* /dev/media* 2>&1; ls -l /dev/v4l/by-id/ /dev/v4l/by-path/ 2>&1'
s sh -c 'for v in /sys/class/video4linux/*; do [ -e "$v/name" ] && echo "$(basename $v): $(cat $v/name)"; done'
s sh -c 'lsmod | grep -i -E "uvc|videodev|realsense|hid_sensor" || echo "no camera driver modules loaded"'
s sh -c 'journalctl -k --no-pager -n 3000 2>/dev/null | grep -i -E "usb .*(new|disconnect|product|manufacturer)|uvc|video|realsense|over-current|cannot enumerate" | tail -40 || dmesg 2>&1 | tail -5'
s sh -c 'for t in v4l2-ctl ffmpeg gst-launch-1.0 rs-enumerate-devices realsense-viewer python3; do printf "%-22s %s\n" "$t" "$(command -v $t || echo missing)"; done'
s python3 -c 'import cv2; print("opencv", cv2.__version__)'
s python3 -c 'import pyrealsense2 as rs; print("pyrealsense2", rs.__version__)'
s groups
