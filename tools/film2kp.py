"""Sigma DP2M film_pack recipe -> KP look: ROM matrix (rows sum 1) + 256 x u16 curve (14-bit) for the
KP curve generator output (0x42f935b4). Anchor: KP gamma index k=32 (neutral -> 119) = scene grey 0.18."""
import struct, sys, json
pack_path, film_idx_neg, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
paper = int(sys.argv[4]) if len(sys.argv) > 4 else None
b = open(pack_path, 'rb').read(); assert b[:4] == b'D2MP'
pos = 32
pos += 4*18 + 216                          # dp2q_cmcm_4, dp2q_to_mcas
neg_default = b[pos:pos+16]; pos += 16 + 256 + 768
REC = 18 + 216 + 216 + 4096*2 + 4131*2 + 4
p = neg_default[film_idx_neg] if paper is None else paper
idx = 4 + film_idx_neg*8 + p
r = pos + idx*REC
cm = struct.unpack('>9h', b[r:r+18]); lut = b[r+18+432:r+18+432+4096]
rows = [cm[0:3], cm[3:6], cm[6:9]]
g = sum(sum(x) for x in rows) / 3 / 1024
M = [[x/sum(row) for x in row] for row in rows]
def L(x):
    pos = x*2048
    if pos <= 0: return lut[0]
    if pos >= 4095: return lut[4095]
    i = int(pos); f = pos-i; return lut[i]*(1-f)+lut[i+1]*f
curve = []
for k in range(256):
    v = L(g * k * 0.18/32) * 64.25
    curve.append(min(16384, round(v)))
curve[255] = max(curve[255], curve[254])
for k in range(1, 256): curve[k] = max(curve[k], curve[k-1])
json.dump({'recipe': idx, 'paper': p, 'cmcm_q10': cm, 'gain': g, 'rom_rows': M, 'curve_u16': curve}, open(out, 'w'))
print('recipe', idx, 'paper', p, 'cmcm', cm, 'gain %.3f' % g)
print('rows', [[round(x, 4) for x in r] for r in M])
print('lut@grey0.18', L(0.18), 'curve k=0,1,16,32,64,128,192,255', [curve[k] for k in (0,1,16,32,64,128,192,255)])
print('as 8-bit', [curve[k]>>6 for k in (0,1,16,32,64,128,192,255)])
