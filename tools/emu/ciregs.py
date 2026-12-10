#!/usr/bin/env python3
"""Per-shot B2Y colour/tone state from a pentax-kp mmio-log + marks.txt + the card's JPEGs.

    ciregs.py RUNDIR OUT.json

For each "pre shotN" .. "post shotN" window, at the FIRST B2Y start (0x20060000 bit 8; the
second pass reprograms a fixed matrix): the last value written to each register
(CC1-CC5, CCCTL, YC1-YC5, YBLEND, tone control 0x20060800-1C), the B2Y gamma LUTs
0x24123500/600/700/800 (256 B each) and the tone-control u16 table at 0x24120800.
State carries over from before the window (registers keep their value), so the
replay runs from line 1. Labels come from each JPEG's Exif ImageTone (exiftool).
"""
import json, re, subprocess, sys, glob, os

run, out = sys.argv[1], sys.argv[2]
marks = []
for l in open(os.path.join(run, 'marks.txt')):
    n, txt = l.split(None, 1)
    marks.append((int(n), txt.strip()))
win = {}
for n, t in marks:
    k, s = t.split()
    win.setdefault(s, {})[k] = n

jpgs = sorted(glob.glob(os.path.join(run, 'jpg', 'IMGP*.JPG')))
tones = subprocess.run(['exiftool', '-s3', '-ImageTone'] + jpgs, capture_output=True, text=True).stdout
tones = [l.strip() for l in tones.splitlines() if l.strip() and not l.startswith('=')]

REG = {0x200600A0: 'CC1', 0x200600A4: 'CC2', 0x200600A8: 'CC3', 0x200600AC: 'CC4', 0x200600B0: 'CC5',
       0x20060840: 'YC1', 0x20060844: 'YC2', 0x20060848: 'YC3', 0x2006084C: 'YC4', 0x20060850: 'YC5',
       0x20060860: 'YBLEND', 0x20060800: 'TGCTL', 0x20060804: 'GAMLVRG', 0x20060808: 'GAMLVB',
       0x2006080C: 'TCTBLCTL', 0x20060810: 'TCYC', 0x20060818: 'TCEP1', 0x2006081C: 'TCEP2'}
for a in range(0x200600C0, 0x200600DC, 4):
    REG.setdefault(a, 'CC_%X' % (a & 0xFF))
TABLES = {'gamma0': (0x24123500, 0x100), 'gamma1': (0x24123600, 0x100), 'gamma2': (0x24123700, 0x100),
          'gamma3': (0x24123800, 0x100), 'tone_u16': (0x24120800, 0x1000)}

mem = {}        # byte address -> value (tables)
regs = {}       # register -> (value, lr)
written = {}    # per window: set of register names written in it
ends = sorted((w['post'], s) for s, w in win.items())
starts = {w['pre']: s for s, w in win.items()}
snap = {}
cur = None
with open(os.path.join(run, 'mmio.txt')) as f:
    ei = 0
    for ln, l in enumerate(f, 1):
        p = l.split()
        if len(p) < 5:
            continue
        a, sz, v, lr = int(p[1], 16), int(p[2]), int(p[3], 16), p[4]
        if ln in starts:
            cur = starts[ln]; written[cur] = set()
        if a in REG:
            regs[REG[a]] = (v, lr)
            if cur: written[cur].add(REG[a])
        if 0x24120800 <= a < 0x24124000:
            for i in range(sz):
                mem[a + i] = (v >> (8 * i)) & 0xFF
        if cur and a == 0x20060000 and v & 0x100:          # B2Y start: one snapshot per pass
            snap.setdefault(cur, []).append(({k: v for k, (v, _) in regs.items()}, dict(mem)))
        while ei < len(ends) and ln >= ends[ei][0]:
            cur = None; ei += 1


def s12(x):
    x &= 0xFFF
    return x - 0x1000 if x & 0x800 else x


def cc_matrix(r):
    w = [r.get('CC%d' % i, 0) for i in range(1, 6)]
    m = []
    for x in w[:4]:
        m += [s12(x), s12(x >> 16)]
    m.append(s12(w[4]))
    return [m[0:3], m[3:6], m[6:9]]


res = []
for i, s in enumerate(sorted(snap, key=lambda s: int(s[4:]))):
    passes = snap[s]
    r, m = passes[0]
    tab = {}
    for name, (base, n) in TABLES.items():
        b = [m.get(base + j) for j in range(n)]
        if name == 'tone_u16':
            tab[name] = [None if b[2*j] is None else b[2*j] | (b[2*j+1] << 8) for j in range(n // 2)]
        else:
            tab[name] = b
    res.append({'shot': s, 'file': os.path.basename(jpgs[i]) if i < len(jpgs) else None,
                'image_tone': tones[i] if i < len(tones) else None,
                'written_in_window': sorted(written.get(s, ())),
                'regs': {k: '0x%08X' % v for k, v in sorted(r.items())},
                'b2y_passes': len(passes),
                'cc_matrix_s12': cc_matrix(r),
                'pass2_cc_matrix_s12': cc_matrix(passes[1][0]) if len(passes) > 1 else None,
                'tables': tab})
json.dump(res, open(out, 'w'), indent=1)
for e in res:
    mtx = e['cc_matrix_s12']
    print('%-7s %-17s CC %s  rowsums %s  TCYC %s  TGCTL %s' % (
        e['shot'], e['image_tone'], mtx, [sum(row) for row in mtx],
        e['regs'].get('TCYC'), e['regs'].get('TGCTL')))
