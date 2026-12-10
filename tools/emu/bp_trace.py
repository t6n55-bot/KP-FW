import socket, subprocess, sys, os, time, re
H=os.path.expanduser('~/Developer/rea/pentax/kp/kp-emu'); Q=os.path.expanduser('~/Developer/rea/pentax/pentax-rom/qemu/build')
D=sys.argv[1]; BPS=[int(x,16) for x in sys.argv[2].split(',')]; MAXHITS=int(sys.argv[3]); RUNSEC=int(sys.argv[4]); CUR=0x42f935b4
os.makedirs(D,exist_ok=True); subprocess.run(['cp',H+'/sd.img',D+'/sd.img'])
p=subprocess.Popen([Q+'/qemu-system-arm','-M',f'pentax-kp,nand-image={H}/nand.img','-bios',H+'/plain.bin','-display','none','-monitor','none',
 '-qmp',f'unix:{D}/qmp.sock,server,wait=off','-serial',f'file:{D}/console.txt','-gdb','tcp::12345','-S',
 '-plugin',Q+'/contrib/plugins/libk1hle.dylib,model=kp,dir='+H+'/drives','-drive',f'if=sd,format=raw,file={D}/sd.img'],stderr=open(D+'/err.txt','w'))
time.sleep(2)
s=socket.create_connection(('127.0.0.1',12345)); s.settimeout(RUNSEC)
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
for a in BPS: print(a,cmd(f'Z0,{a:x},4'))
send('c'); out=open(D+'/hits.txt','w'); n=0; t0=time.time()
w32=lambda h:[int.from_bytes(bytes.fromhex(h[i:i+8]),'little') for i in range(0,len(h),8)]
while n<MAXHITS:
    try: r=recv()
    except Exception as e: print('timeout',e); break
    s.sendall(b'+')
    w=w32(cmd('g')[:128]); pc=w[15]
    curve=bytes.fromhex(cmd(f'm{CUR:x},200'))
    u=[int.from_bytes(curve[i:i+2],'little') for i in range(0,512,2)]
    stk=w32(cmd(f'm{w[2]:x},20'))
    out.write(f'{time.time()-t0:.1f}s pc={pc:08x} lr={w[14]:08x} sp={w[13]:08x} r0-r3={w[0]:x},{w[1]:x},{w[2]:x},{w[3]:x} r4-r7={w[4]:x},{w[5]:x},{w[6]:x},{w[7]:x}\n  curve[0,1,32,64,128,255]={[u[i] for i in (0,1,32,64,128,255)]}\n  r2struct={[hex(x) for x in stk]}\n'); out.flush(); n+=1
    cmd(f'z0,{pc:x},4'); send('s'); recv(); s.sendall(b'+'); cmd(f'Z0,{pc:x},4'); send('c')
p.kill(); print(n,'hits')
