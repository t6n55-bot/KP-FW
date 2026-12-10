#!/bin/sh
# drive.sh RUN BIOS [CURVE]: boot (ov.py), function dial to C1, step to Natural by Exif feedback, keep last shot as RUN/final.jpg
cd "$(dirname "$0")"; R=$1; BIOS=$2; CUR=$3; Q=$HOME/Developer/rea/pentax/pentax-rom/prime-iv/emulator/qmp.py
key(){ python3 -I $Q $R/qmp.sock human-monitor-command "{\"command-line\": \"sendkey $1 300\"}" >/dev/null; sleep 4; }
cp nand.img nand_$R.img; rm -rf $R
python3 -I -u ov.py $R $BIOS $PWD/nand_$R.img $CUR > $R.out 2>&1 &
sleep 12
for i in 1 2 3 4 5 6; do key semicolon; done
ORDER="Bright Natural Portrait Landscape Vibrant Radiant Muted Flat Bleach_Bypass Reversal_Film Monochrome Cross_Processing"
for try in 1 2 3 4 5 6; do
  key spc; sleep 22
  python3 -I carve.py $R/sd.img $R/s >/dev/null
  last=$(ls $R/s*.jpg | sort -V | tail -1); t=$(exiftool -s3 -ImageTone "$last" | tr ' ' _)
  echo "try $try: $t"
  [ "$t" = Natural ] && { cp "$last" $R/final.jpg; break; }
  i=0; for o in $ORDER; do [ $o = $t ] && break; i=$((i+1)); done
  steps=$((i-1)); k=equal; [ $steps -lt 0 ] && { steps=$((-steps)); k=minus; }
  n=0; while [ $n -lt $steps ]; do key $k; n=$((n+1)); done
done
pkill -f qemu-system-arm
