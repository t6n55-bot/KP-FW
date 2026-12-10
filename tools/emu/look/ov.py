# boot KP in QEMU with gdbstub; optionally override curve at 0x42f935b4 after every generator return
import socket, subprocess, sys, os, time, re, json
H=os.path.expanduser('~/Developer/rea/pentax/kp/kp-emu'); Q=os.path.expanduser('~/Developer/rea/pentax/pentax-rom/qemu/build')
D, BIOS, NAND, CURVE = sys.argv[1], sys.argv[2], sys.argv[3], (sys.argv[4] if len(sys.argv) > 4 else '')
os.makedirs(D, exist_ok=True); subprocess.run(['cp', H+'/sd.img', D+'/sd.img'])
args=[Q+'/qemu-system-arm','-M',f'pentax-kp,nand-image={NAND}'+os.environ.get('SENS',''),'-bios',BIOS,'-display','none','-monitor','none',
 '-qmp',f'unix:{D}/qmp.sock,server,wait=off','-serial',f'file:{D}/console.txt','-gdb','tcp::12346','-S',
 '-plugin',Q+'/contrib/plugins/libk1hle.dylib,model=kp,dir='+H+'/drives','-drive',f'if=sd,format=raw,file={D}/sd.img']
p=subprocess.Popen(args, stderr=open(D+'/err.txt','w'))
time.sleep(2)
s=socket.create_connection(('127.0.0.1',12346)); s.settimeout(None)
cs=lambda d: sum(d.encode())%256
def send(d): s.sendall(f'${d}#{cs(d):02x}'.encode())
buf=b''
def recv():
    global buf
    while True:
        m=re.search(rb'\$([^#]*)#..',buf)
        if m: buf=buf[m.end():]; return m.group(1).decode()
        buf+=s.recv(65536)
def cmd(d): send(d); r=recv(); s.sendall(b'+'); return r
send('qSupported'); time.sleep(.3); s.recv(4096); s.sendall(b'+')
log=open(D+'/ov.txt','w')
if not CURVE:
    send('c'); recv(); sys.exit()
data=b''.join(v.to_bytes(2,'little') for v in json.load(open(CURVE))['curve_u16'])
BPS=[0x4032da98, 0x4032cfc4]
for a in BPS: cmd(f'Z0,{a:x},4')
send('c'); n=0; t0=time.time()
while True:
    r=recv(); s.sendall(b'+')
    w=cmd('g'); pc=int.from_bytes(bytes.fromhex(w[120:128]),'little')
    ok=cmd(f'M42f935b4,200:{data.hex()}')
    n+=1; log.write(f'{time.time()-t0:.1f}s hit {n} pc={pc:08x} write={ok}\n'); log.flush()
    cmd(f'z0,{pc:x},4'); send('s'); recv(); s.sendall(b'+'); cmd(f'Z0,{pc:x},4'); send('c')
