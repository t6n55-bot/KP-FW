#!/usr/bin/env python3
"""B2Y multi-axis colour (MC) block state per shot, from a pentax-kp run (mmio.txt + marks.txt + ci.json).

Usage: mcregs.py RUNDIR OUT.json [--diff]

For each "pre shotN" .. "post shotN" window it takes the B2Y register state (0x20060000..0x20060FFF)
at the FIRST B2Y start (0x20060000 <- bit 8), as ciregs.py does, and keeps the MC block
(0x20060400..0x2006076C) plus CCCTL (0x20060080). It prints the 12 sectors (A..L) of one shot
decoded as 3x3 Q10 matrices and lists every B2Y register that differs between shots.

MC layout (KP 1.31, commit FUN_4032f160; Sigma Merrill M6M has the same block at B2Y +0x500):
  MCYC1-5  +0x400  Y/Cb/Cr weights, 9-bit signed pairs (stock: 77,150,29 / -43,-85,128 / 128,-107,-21)
  MCB1-4   +0x420  hue boundaries, AB/CD word pairs (Sigma stock 0x800, 0x512, 0x2ED, 0x2ED)
  MCID1-4  +0x440  20 sector ids (Sigma: 4-bit fields; all zero = Sigma's "MCAS disabled")
  MCK<s>   +0x460 + s*0x40, 5 words: nine s16 coefficients, low half first, row-major, Q10 (0x400 = 1.0)
  MCL<s>   +0x480 + s*0x40, 3 words (meaning unknown)
  +0x750..+0x768 MCYCBALP/OF/GA/BD tail
"""
import json
import os
import sys

B2Y = 0x20060000
MC_LO, MC_HI = 0x20060400, 0x20060770


def load(run):
    wins = {}
    for line in open(os.path.join(run, 'marks.txt')):
        n, t = line.split(None, 1)
        kind, shot = t.split()
        wins.setdefault(shot, {})[kind] = int(n)
    tone = {}
    ci = os.path.join(run, 'ci.json')
    if os.path.exists(ci):
        for j in json.load(open(ci)):
            k = str(j['shot'])
            tone[k if k.startswith('shot') else 'shot' + k] = j['image_tone']
    state, snaps = {}, {}
    with open(os.path.join(run, 'mmio.txt')) as f:
        for ln, line in enumerate(f, 1):
            p = line.split()
            if len(p) < 4:
                continue
            a, v = int(p[1], 16), int(p[3], 16)
            if B2Y <= a < B2Y + 0x1000:
                state[a] = v
            if a == B2Y and v & 0x100:
                for s, w in wins.items():
                    if s not in snaps and w.get('pre', 0) <= ln <= w.get('post', -1):
                        snaps[s] = dict(state)
    return snaps, tone


def s16(x):
    return x - 0x10000 if x & 0x8000 else x


def sector(st, s):
    b = MC_LO + 0x60 + s * 0x40
    halves = []
    for i in range(5):
        w = st.get(b + 4 * i, 0)
        halves += [s16(w & 0xFFFF), s16(w >> 16)]
    return [halves[0:3], halves[3:6], halves[6:9]], [st.get(b + 0x20 + 4 * i) for i in range(3)]


def main():
    run, out = sys.argv[1], sys.argv[2]
    snaps, tone = load(run)
    order = sorted(snaps, key=lambda x: int(x[4:]))
    res = {}
    for s in order:
        st = snaps[s]
        res[s] = {'tone': tone.get(s), 'ccctl': st.get(B2Y + 0x80),
                  'mc': {hex(a): st[a] for a in range(MC_LO, MC_HI, 4) if a in st},
                  'sectors_q10': [sector(st, k)[0] for k in range(12)]}
    json.dump(res, open(out, 'w'), indent=1)
    if not order:
        print('no shot windows found')
        return
    ref = snaps[order[min(2, len(order) - 1)]]
    print('reference', order[min(2, len(order) - 1)], res[order[min(2, len(order) - 1)]]['tone'],
          'CCCTL', ref.get(B2Y + 0x80))
    for k in range(12):
        m, l = sector(ref, k)
        print(' ', 'ABCDEFGHIJKL'[k], m, 'rowsums', [sum(r) for r in m], 'L', l)
    for s in order:
        d = sorted(hex(a) for a in set(ref) | set(snaps[s])
                   if ref.get(a) != snaps[s].get(a) and (MC_LO <= a < MC_HI or a == B2Y + 0x80))
        print(s, res[s]['tone'], 'CCCTL', res[s]['ccctl'], 'MC/CCCTL diffs vs ref:', d or 'none')


if __name__ == '__main__':
    main()
