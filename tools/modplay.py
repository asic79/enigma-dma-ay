"""[modplay]: a tick-accurate ProTracker player for data/enigma.mod.

Imported by the other tools for the samples (S) and the clock (CLK).  Run by itself it
writes build/ticks.npz: for every 50 Hz tick and channel (sample, note on, position in
the sample, period, volume), and the order and row of every tick.
"""
import hashlib,os,struct,sys
import numpy as np
MOD='data/enigma.mod'
SHA='a6098b2db5d8651967ff9aa1bd8fd37afa3482dbd13c495f16258801d02bdefc'
if not os.path.exists(MOD):sys.exit(MOD+' is missing: see data/README.md')
D=open(MOD,'rb').read()
if hashlib.sha256(D).hexdigest()!=SHA:print('[modplay] warning: not the module this encoder was tuned for')
ORD=list(D[952:952+D[950]]);CLK=3546895.
S={};_o=1084+(max(D[952:1080])+1)*1024
for i in range(31):
    l,ft,v,ls,ll=struct.unpack('>HBBHH',D[20+30*i+22:50+30*i])
    l*=2;ls*=2;ll*=2
    if l>2:S[i+1]=dict(d=np.frombuffer(D[_o:_o+l],np.int8).astype(float),vol=v,ls=ls,ll=ll if ll>2 else 0)
    _o+=l
SIN=[0,24,49,74,97,120,141,161,180,197,212,224,235,244,250,253,255,253,250,244,235,224,212,197,180,161,141,120,97,74,49,24]
def cell(q,r,c):
    a=D[1084+q*1024+r*16+c*4:][:4];return (a[0]&0xf0)|a[2]>>4,(a[0]&15)<<8|a[1],a[2]&15,a[3]
def run():
    """per tick, per channel: (sample, trig, pos, period, vol); returns arrays"""
    ch=[dict(s=0,per=0,out=0,vol=0,pos=0.,on=False,tgt=0,tsp=0,vsp=0,vdp=0,vph=0) for _ in range(4)]
    T=[];rows=[];spd=6;o=0;r=0
    while o<len(ORD):
        q=ORD[o];cells=[cell(q,r,c) for c in range(4)];brk=False
        for c in cells:
            if c[2]==15 and c[3]:spd=c[3] if c[3]<32 else spd
            if c[2]==13:brk=True
        for t in range(spd):
            line=[]
            for h,(s,p,e,x) in zip(ch,cells):
                trig=0
                if t==0:
                    if s:h['s']=s;h['vol']=S[s]['vol'] if s in S else 0
                    if p:
                        if e in(3,5):h['tgt']=p
                        else:h['per']=p;h['pos']=0.;h['on']=True;trig=1;h['vph']=0
                    if e==3 and x:h['tsp']=x
                    if e==4:
                        if x>>4:h['vsp']=x>>4
                        if x&15:h['vdp']=x&15
                    if e==12:h['vol']=min(x,64)
                    h['out']=h['per']
                else:
                    if e in(5,6,10):
                        h['vol']=max(0,min(64,h['vol']+(x>>4 if x>>4 else -(x&15))))
                    if e in(3,5) and h['tgt']:
                        if h['per']<h['tgt']:h['per']=min(h['tgt'],h['per']+h['tsp'])
                        else:h['per']=max(h['tgt'],h['per']-h['tsp'])
                    if e==1:h['per']=max(113,h['per']-x)
                    if e==2:h['per']=min(856,h['per']+x)
                    h['out']=h['per']
                    if e in(4,6):
                        d=SIN[h['vph']&31]*h['vdp']>>7
                        h['out']=h['per']+(d if h['vph']<32 else -d);h['vph']=(h['vph']+h['vsp'])&63
                act=h['on'] and h['s'] in S and h['out']>0
                line.append((h['s'] if act else 0,trig,h['pos'],h['out'],h['vol']))
                if act:
                    sm=S[h['s']];h['pos']+=CLK/h['out']/50.
                    if sm['ll']:
                        e_=sm['ls']+sm['ll']
                        if h['pos']>=e_:h['pos']=sm['ls']+(h['pos']-e_)%sm['ll']
                    elif h['pos']>=len(sm['d']):h['on']=False
            T.append(line);rows.append((o,r))
        r+=1
        if brk or r==64:o+=1;r=0
    return np.array(T),rows
if __name__=='__main__':
    T,rows=run();os.makedirs('build',exist_ok=True)
    np.savez('build/ticks.npz',T=T,rows=np.array(rows))
    print('[modplay]',len(T),'ticks,',len(T)/50,'s')
