import struct, sys
d = open(sys.argv[1], 'rb').read(); bo = '<' if d[:2] == b'II' else '>'
u16 = lambda o: struct.unpack_from(bo+'H', d, o)[0]; u32 = lambda o: struct.unpack_from(bo+'I', d, o)[0]
TS = {3: 2, 4: 4}
def ifd(o):
    t = {}
    for i in range(u16(o)):
        e = o + 2 + 12*i; tag, typ, cnt = u16(e), u16(e+2), u32(e+4)
        sz = TS.get(typ, 1) * cnt; vo = e + 8 if sz <= 4 else u32(e+8)
        t[tag] = [ (u16 if typ == 3 else u32)(vo + TS.get(typ,1)*k) for k in range(cnt)] if typ in TS else vo
    return t
todo = [u32(4)]; found = None
while todo:
    o = todo.pop()
    if not o: continue
    t = ifd(o)
    if t.get(259, [0])[0] == 1 and t.get(254, [1])[0] == 0 and t.get(258, [0])[0] == 16: found = t
    todo += t.get(330, [])
w, h = found[256][0], found[257][0]
raw = b''.join(d[a:a+n] for a, n in zip(found[273], found[279]))
assert len(raw) == w*h*2, (len(raw), w, h)
if bo == '>':
    import array; a = array.array('H', raw); a.byteswap(); raw = a.tobytes()
open(sys.argv[2], 'wb').write(raw); print(w, h, 'bo', bo, 'strips', len(found[273]))
