#!/usr/bin/env python3
"""Emit MODS.INI patch16 lines that put KF v1.33 Custom Image matrices into KP 1.31 slots.

Usage: ci_matrix_ini.py KP_MAIN.bin KF_MAIN.bin [OUT.ini]
Both inputs are main images unpacked from your own firmware files
(kpfw.py unpack FW.bin main.bin sub.bin). No firmware data is stored here.
patch16 verifies the old value, so the INI only applies on fw 1.31.
Matrices are 9 x int16, Q2.13, each row sums to 8192. See COLOUR_MODES.md, section 2.
"""
import struct, sys

BASE = 0x40000000       # load address of the main image
KP_SLOTS = {'bright': 0x40B76634, 'vibrant': 0x40B7666A, 'bleach_bypass': 0x40B766C4}
KF_LOOKS = {'katen': 0x40A27D18, 'kyushu': 0x40A27D2A, 'fuyuno': 0x40A27D3C}
ASSIGN = {'bright': 'katen', 'vibrant': 'kyushu', 'bleach_bypass': 'fuyuno'}

def matrix(image, addr):
    m = struct.unpack_from('<9h', image, addr - BASE)
    if any(sum(m[r:r+3]) != 8192 for r in (0, 3, 6)):
        sys.exit('no colour matrix at 0x%08X: wrong image or firmware version' % addr)
    return m

def lines(kp, kf):
    out = []
    for slot, look in ASSIGN.items():
        out.append(f'# {slot} slot <- KF {look}')
        pairs = zip(matrix(kp, KP_SLOTS[slot]), matrix(kf, KF_LOOKS[look]))
        for i, (o, n) in enumerate(pairs):
            out.append('patch16=0x%08X,0x%04X,0x%04X' % (KP_SLOTS[slot] + 2 * i, o & 0xFFFF, n & 0xFFFF))
    return out

if __name__ == '__main__':
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    kp, kf = (open(a, 'rb').read() for a in sys.argv[1:3])
    txt = '\r\n'.join(lines(kp, kf)) + '\r\n'
    if len(sys.argv) == 4:
        open(sys.argv[3], 'w', newline='').write(txt)
    print(txt)
