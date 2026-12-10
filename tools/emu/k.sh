#!/bin/sh
# Drive a running boot.sh instance.
#   ./k.sh RUNDIR key KEY [ms]      press one key (QEMU sendkey name), default 300 ms, then wait 1.5 s
#   ./k.sh RUNDIR shot NAME         screendump to RUNDIR/NAME.png
#   ./k.sh RUNDIR mark TEXT         note in RUNDIR/marks.txt with the MMIO log's current line count
Q=$HOME/Developer/rea/pentax-rom/prime-iv/emulator/qmp.py
D=$(cd "$1" && pwd); S=$D/qmp.sock
case $2 in
key)  python3 -I "$Q" "$S" human-monitor-command "{\"command-line\": \"sendkey $3 ${4:-300}\"}" >/dev/null; sleep 1.5 ;;
shot) python3 -I "$Q" "$S" screendump "{\"filename\": \"$D/$3.png\", \"format\": \"png\"}" >/dev/null ;;
mark) echo "$(wc -l < "$D/mmio.txt") $3" >> "$D/marks.txt" ;;
esac
