"""[pack]: build/song.pkl -> the cartridge pages and tables the assembler includes
(build/bin/, build/pages.asm).  The formats are described in docs/DETAILS.md.
"""
import os,pickle,struct
import numpy as np
D=pickle.load(open('build/song.pkl','rb'));n=len(D['oA']);rows=D['rows']
os.makedirs('build/bin',exist_ok=True)
pages={}   # page->bytearray
class Alloc:
    def __init__(s,first):s.p=first;pages[first]=bytearray()
    def put(s,b):
        if len(pages[s.p])+len(b)>16384:s.p=max(pages)+1;pages[s.p]=bytearray()
        a=len(pages[s.p]);pages[s.p]+=b;return s.p,a
pages[0]=bytearray();pages[1]=bytearray(D['VT'].astype(np.uint8).tobytes()+D['LUT'].tobytes());pages[2]=bytearray()
IMG=D['IMG'];USED=D['USED'];VT=D['VT'];al=Alloc(3);loc={}
data={}
for (k,isP),m in USED.items():
    b=IMG[k]['b'];assert m<=len(b),(k,m,len(b));b=b[:m]
    data[(k,isP)]=(VT[31][b.astype(int)&255].astype(np.uint8) if isP else b).tobytes()
xk={(e[1][2][0],e[1][2][1]) for e in D['ev'] if e[1] and e[1][2]}
def fit(b,lim):
    for p in sorted(pages):
        if p>=3 and p<=lim and len(pages[p])+len(b)<=16384:
            a=len(pages[p]);pages[p]+=b;return p,a
    p=max(pages)+1;pages[p]=bytearray(b);return p,0
for k in sorted(xk,key=lambda k:-len(data[k])):loc[k]=fit(data[k],7);assert loc[k][0]<=7
for k in sorted(set(data)-xk,key=lambda k:-len(data[k])):loc[k]=fit(data[k],31)
print('[pack] samples',sum(map(len,data.values())))
al.p=max(pages)+1;pages[al.p]=bytearray()
other=sorted({(a,z) for d in D['deflist'] if d[0]=='S' for _,a,z in d[2] if a and z});assert len(other)<=32
def idx(a,z):return (0,z) if a==0 else (0,16+a) if z==0 else (1,other.index((a,z)))
P=[]
for d in D['deflist']:
    if d[0]=='S':
        per=d[1];b=struct.pack('<BHB',per&255,per>>8,len(d[2]))
        for o,a,z in d[2]:
            pg,ix=idx(a,z);assert (o&1)==pg and o<(512<<8)
            b+=bytes([o&255,(o>>8)&255,z<<1|o>>16,ix])
        assert len(d[2]) in(2,4)
    else:
        _,v,k,tg=d;b=bytes([k&255,k>>8,0x82+v-1,0x80,1 if tg else 0])
        if tg:
            s_,p,f=tg;l=loc[(s_,False)];b+=struct.pack('<HB',l[1]+p+0xC000,l[0])
    P.append(al.put(b))
key=[tuple(x) for x in rows];st=[0]+[i for i in range(1,n) if key[i]!=key[i-1]]+[n]
def ac(o):
    if o[0] is None:return b'\0\0\0'
    p,a=P[o[0]];return struct.pack('<HB',a+0xC000,p|o[1]<<7)
# pitch patterns, opcode pairs
pk=sorted({e[2][1:3] for e in D['ev'] if e[2]});PID={}
ptab=b''
assert not any(h==0 and k==0 for h,k in pk)
for h,k in pk:
    PID[h,k]=len(ptab)//32
    for q in (D['PH'] if h else D['PF'])[k]:ptab+=[b'\0\0',b'\x23\0',b'\x23\x23'][q]
pages[1]+=ptab;assert len(pages[1])<=16384 and len(ptab)//32<256
def evb(i):
    md,x,y=D['ev'][i];q=D['BI'][i];z=not q.any()
    if md==0 and z:return b'\x40'
    gen=bool(x) and x[1]!=256
    b=bytes([md|(8 if gen else 0)|(16 if x and x[2] else 0)|(32 if y and y[4] else 0)|(64 if z else 0)])
    b+=bytes(int(q[2*j])|int(q[2*j+1])<<4 for j in range(5))
    if x:
        v,k,tg=x
        if md>=4:b+=bytes([0x40|v])
        if gen:b+=struct.pack('<BB',k&255,k>>8)
        if tg:l=loc[tg[0],tg[1]];b+=struct.pack('<HB',l[1]+tg[2],l[0])
    if y:
        v,h,k,t,tg=y;b+=bytes([0x40|v,PID[h,k],t+10])
        if tg:l=loc[tg[0],False];b+=struct.pack('<HB',l[1]+tg[1]+0xC000,l[0])
    return b
chunk={}
def ch(b):
    if b not in chunk:chunk[b]=al.put(b)
    p,a=chunk[b];return struct.pack('<HB',a+0xC000,p)
seqs=[[] for _ in range(64)]
for a,z in zip(st,st[1:]):
    ba=b''.join(map(ac,D['oA'][a:z]));bc=b''.join(map(ac,D['oC'][a:z]));bb=b''.join(map(evb,range(a,z)))
    seqs[key[a][0]].append(bytes([z-a])+ch(ba)+ch(bc)+ch(bb))
so={};ot=b''
for q in seqs:
    b=b''.join(q)+b'\0'
    if b not in so:so[b]=al.put(b)
    p,a=so[b];ot+=struct.pack('<HB',a+0xC000,p)
tr=np.zeros(512,np.uint8)
for a in range(16):
    for z in range(16):
        if (a and z and (a,z) not in other) or a==z:continue
        pg,ix=idx(a,z)
        for f in range(8):tr[pg<<8|f<<5|ix]=D['TR'][a,z,f]
aj=np.zeros((21,16),np.uint8);aj[:,:10]=D['ADJ']&255
open('build/bin/adj.bin','wb').write(aj.tobytes())
open('build/bin/tr.bin','wb').write(tr.tobytes());open('build/bin/digt.bin','wb').write(D['DIGT'].tobytes())
open('build/bin/orders.bin','wb').write(ot)
inc=""
for p in sorted(pages):
    if p not in(0,2):open(f'build/bin/p{p}.bin','wb').write(pages[p]);inc+=f" bank {p}\n org #C000\n incbin 'bin/p{p}.bin'\n"
inc+=" bank 2\n org #C000\n incbin 'bin/p2.bin'\n"
open('build/pages.asm','w').write(inc)
print('[pack] pages',max(pages)+1,'KB',(max(pages)+1)*16,{p:len(b) for p,b in pages.items()})
print('[pack] chunks',len(chunk),sum(map(len,chunk)))
