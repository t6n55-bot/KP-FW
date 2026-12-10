import sys, re, struct
d = open(sys.argv[1], 'rb').read(); outp = sys.argv[2]; n = 0
for m in re.finditer(rb'\xff\xd8\xff\xe1..Exif', d, re.S):
    i = m.start(); p = i + 2
    while p < len(d) - 4 and d[p] == 0xff:
        mk = d[p+1]; ln = struct.unpack('>H', d[p+2:p+4])[0]
        if mk == 0xda: break
        p += 2 + ln
    else: continue
    e = d.find(b'\xff\xd9', p)
    while e != -1 and d[e-1] == 0xff: e = d.find(b'\xff\xd9', e+2)
    if e == -1: continue
    j = d[i:e+2]
    tone = re.search(rb'(?:Bright|Natural|Portrait|Landscape|Vibrant|Radiant|Muted|Flat|Bleach|Reversal|Monochrome|Cross)', j[:65536])
    open(f'{outp}{n}.jpg', 'wb').write(j); print(n, hex(i), len(j), tone.group().decode() if tone else '?'); n += 1
