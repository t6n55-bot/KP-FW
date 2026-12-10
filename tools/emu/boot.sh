#!/bin/sh
# Boot KP 1.31 on the pentax-kp QEMU machine, headless, with QMP + MMIO log.
#   ./boot.sh RUNDIR      (writes RUNDIR/console.txt, log.txt, mmio.txt; QMP at RUNDIR/qmp.sock)
set -e
H=${KPEMU:-$HOME/Developer/rea/kp-emu}   # holds plain.bin, drives/ (respkg.py), nand.img (mknand.py), sd.img (mksd.sh)
Q=$HOME/Developer/rea/pentax-rom/qemu/build
D=${1:?rundir}; mkdir -p "$D"; D=$(cd "$D" && pwd)
cp "$H/sd.img" "$D/sd.img"          # the camera writes to its card: one copy per run
exec "$Q/qemu-system-arm" -M "pentax-kp,nand-image=$H/nand.img,mmio-log=$D/mmio.txt${MACHINE_OPTS:+,$MACHINE_OPTS}" \
  -bios "$H/plain.bin" -display none -monitor none \
  -qmp "unix:$D/qmp.sock,server,wait=off" \
  -serial file:"$D/console.txt" -d guest_errors -D "$D/log.txt" \
  -plugin "$Q/contrib/plugins/libk1hle.dylib,model=kp,dir=$H/drives" \
  -drive if=sd,format=raw,file="$D/sd.img"
