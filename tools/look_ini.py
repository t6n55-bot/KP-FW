#!/usr/bin/env python3
"""Compile a colour look into MODS.INI patch16 lines for a KP 1.31 Custom Image slot.

Usage:
  look_ini.py KP_MAIN.bin SLOT --rom  a b c d e f g h i      [OUT.ini]
  look_ini.py KP_MAIN.bin SLOT --cc   a b c d e f g h i      [OUT.ini]
  look_ini.py KP_MAIN.bin --list

SLOT: natural bright portrait landscape vibrant flat muted reversal bleach_bypass radiant
      (ROM list 0x40B76622, 11 x 18 B; entries 0 and 5 are identity and are not offered).
--rom  the 3x3 matrix as the ROM stores it, as floats (unity 1.0; each row is normalised to sum 1.0,
       so white stays neutral). Stored as Q2.13 int16.
--cc   the wanted final B2Y CC matrix (signed 12-bit, unity 256, as captured in kp2/data/
       kp131_custom_image_b2y.json). The ROM matrix is solved as  target x inverse(Natural CC),
       because captured CC = ROM matrix x Natural's CC (COLOUR_MODES.md, section 2).

Input is the main image unpacked from your own firmware (kpfw.py unpack FW.bin main.bin sub.bin).
patch16 verifies the old value, so the INI only applies on fw 1.31. Nothing here touches a camera.
Check a look in the emulator first (COLOUR_MODES.md).
"""
import struct, sys

BASE = 0x40000000
ROM0 = 0x40B76622
SLOTS = {'natural': 0, 'bright': 1, 'portrait': 2, 'landscape': 3, 'vibrant': 4, 'flat': 6,
         'muted': 7, 'reversal': 8, 'bleach_bypass': 9, 'radiant': 10}
NATURAL_CC = [[368, -149, 37], [-44, 367, -67], [16, -128, 368]]   # captured, default params, AWB


def rom_matrix(image, idx):
    return struct.unpack_from('<9h', image, ROM0 + 18 * idx - BASE)


def inv3(m):
    (a, b, c), (d, e, f), (g, h, i) = m
    det = a*(e*i-f*h) - b*(d*i-f*g) + c*(d*h-e*g)
    if abs(det) < 1e-9:
        sys.exit('singular matrix')
    return [[(e*i-f*h)/det, (c*h-b*i)/det, (b*f-c*e)/det],
            [(f*g-d*i)/det, (a*i-c*g)/det, (c*d-a*f)/det],
            [(d*h-e*g)/det, (b*g-a*h)/det, (a*e-b*d)/det]]


def mul3(a, b):
    return [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def to_q13(rows):
    out = []
    for r in rows:
        s = sum(r)
        if abs(s) < 1e-9:
            sys.exit('row sums to zero')
        q = [round(x / s * 8192) for x in r]
        q[0] += 8192 - sum(q)               # exact row sum 8192 (neutral white)
        out += q
    if any(not -32768 <= v <= 32767 for v in out):
        sys.exit('value out of int16 range')
    return out


def lines(image, slot, rows):
    idx = SLOTS[slot]
    addr = ROM0 + 18 * idx
    new = to_q13(rows)
    old = rom_matrix(image, idx)
    if any(sum(old[r:r+3]) != 8192 for r in (0, 3, 6)):
        sys.exit('no colour matrix at 0x%08X: wrong image or firmware version' % addr)
    out = ['# %s slot <- custom look' % slot]
    for i, (o, n) in enumerate(zip(old, new)):
        if o != n:
            out.append('patch16=0x%08X,0x%04X,0x%04X' % (addr + 2 * i, o & 0xFFFF, n & 0xFFFF))
    return out


def main(argv):
    if len(argv) == 3 and argv[2] == '--list':
        img = open(argv[1], 'rb').read()
        for n, i in SLOTS.items():
            print('%-14s 0x%08X %s' % (n, ROM0 + 18 * i, rom_matrix(img, i)))
        return
    if len(argv) < 13 or argv[2] not in SLOTS or argv[3] not in ('--rom', '--cc'):
        sys.exit(__doc__)
    img = open(argv[1], 'rb').read()
    vals = [float(x) for x in argv[4:13]]
    m = [vals[0:3], vals[3:6], vals[6:9]]
    if argv[3] == '--cc':
        m = mul3(m, inv3([[float(x) for x in r] for r in NATURAL_CC]))
    txt = '\r\n'.join(lines(img, argv[2], m)) + '\r\n'
    if len(argv) == 14:
        open(argv[13], 'w', newline='').write(txt)
    print(txt)


if __name__ == '__main__':
    main(sys.argv)
