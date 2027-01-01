"""[encode]: the module as three AY channels -> build/song.pkl (for pack.py) and
build/levels.npz (the volume of A, B and C on every scan line, for verify.py).

It runs an exact model of the Z80 player, in the same integer arithmetic, so what it
writes to levels.npz is what the cartridge has to play.
"""
import pickle,collections
import numpy as np
from numba import njit
from scipy.ndimage import maximum_filter1d,uniform_filter1d
from modplay import S,CLK
from fit import DAC,FS,LAG,qlev,table
_z=np.load('build/ticks.npz');T=_z['T'];rows=_z['rows'];n=len(T)
# which Amiga channel goes to A, to C, and the two that are mixed into B, by song position
def slots(o):
    if o<=4 or 57<=o<=60:return 2,3,0,1
    if 50<=o<=56:return 0,3,2,1
    return 1,3,0,2
SL=np.array([slots(o) for o,r in rows])
G=.8/254               # Amiga amplitude -> AY output; the same on all three channels
# ---------------- samples
# period at which a sample is stored ready for 15.6 kHz (the others keep their own rate)
REF={2:254,3:254,4:214,5:214,6:214,9:285,10:170,11:202,12:202,13:180,15:202,16:180}
IMG={}
TAIL=640
# further pitches stored ready-made
BAKE={(8,285):1,(8,360):1,(8,381):1,(8,640):1,(3,214):1,(3,226):1,(9,269):1}
REFK={**{s:s for s in S if s not in(1,8,14,22,24)},**{s*1000+p:s for s,p in BAKE}}
for key,s in sorted(REFK.items()):
    rp=key%1000 if key>1000 else REF.get(s)
    sm=S[s];d=sm['d'];L=len(d);ls,ll=sm['ls'],sm['ll']
    if rp:
        r=FS/(CLK/rp)
        if ll: r=round(ll*r)/ll
        m=int(round(L*r));src=np.r_[np.zeros(64),d,(np.resize(d[ls:],1024) if ll else np.zeros(1024))]
        t=np.arange(m+TAIL)/r+64
        # windowed-sinc
        W=24;c=min(1,r)*.97;i0=np.floor(t).astype(int);y=np.zeros(len(t))
        for k in range(-W,W+1):
            j=np.clip(i0+k,0,len(src)-1);x=t-(i0+k)
            y+=src[j]*c*np.sinc(c*x)*(.5+.5*np.cos(np.pi*np.clip(x/(W+1),-1,1)))
        if ll:e=int(round((ls+ll)*r));l2=int(round(ll*r));y=np.r_[y[:e],np.resize(y[e-l2:e],TAIL)]
        else:e=m;l2=0;y=np.r_[y[:m],np.zeros(TAIL)]
    else:
        r=1.;e=ls+ll if ll else L;l2=ll
        y=np.r_[d[:e],np.resize(d[ls:e],TAIL) if ll else np.zeros(TAIL)]
    IMG[key]=dict(b=np.clip(np.round(y),-128,127).astype(np.int8),r=r,end=e,ll=l2)
print('sample ROM',sum(len(x['b']) for x in IMG.values()))
VT=np.round(np.arange(32)*2/62*63.99/64*np.r_[0:128,-128:0][:,None]/2).T.astype(np.int8) # [v][s+128] ; v=31 -> full
volidx=lambda v:int(round(v/64*31))
BV=np.array([0,.01,.02,.035,.05,.07,.095,.125,.16,.2,.245,.295,.35,.41,.475,.54]);NB=16
LUT=np.array([[int(qlev(np.clip(2*G*m+BV[k],0,1))) for m in list(range(128))+list(range(-128,0))] for k in range(NB)],np.uint8)
DV=8
DIGT=np.array([[int(qlev(np.clip(G*s*(v+1)/DV+G*70*(v+1)/DV,0,1))) for s in list(range(128))+list(range(-128,0))] for v in range(DV)],np.uint8)
@njit
def adv(b,p,f,st,mode,out):  # returns new p,f
    fs=st&255;it=st>>8
    if mode==1:
        for i in range(312):out[i]=b[p+i]
        return p+312,f
    nn=312 if mode==2 else 156
    for i in range(nn):
        if mode==2:out[i]=b[p]
        else:out[2*i]=b[p];out[2*i+1]=b[p]
        f+=fs;p+=it+(f>>8);f&=255
    return p,f
def run_voice(ch,sid=False):
    """returns per tick event tuples and the raw 312 sample arrays"""
    ev=[None]*n;raw=np.zeros((n,312),np.int8);vi=np.zeros(n,int)
    cur=None;p=f=0;pc=-1;alive=False
    for i in range(n):
        c=ch[i];s,tr,pos,per,vol=T[i,c];s=int(s)
        if s==0 or (sid and s in LAG):cur=None;alive=False;pc=c;continue
        sk=s if (s,int(per)) not in BAKE else s*1000+int(per)
        im=IMG.get(sk)
        if im is None:raise Exception((i,s,c))
        new=tr or sk!=cur or c!=pc
        if new:p=int(pos*im['r']);f=0;alive=True;cur=sk
        pc=c
        if not im['ll'] and p>=im['end']:alive=False
        v=max(1,int(round(vol/64*DV))) if sid else volidx(vol)
        if not alive:continue
        if v==0 or vol==0:cur=None;continue
        st=CLK/per*im['r']/FS
        mode=3 if sid else 2
        k=int(round(st*(2 if mode==3 else 1)*256))
        if not sid and k==256:mode=1
        if sid:assert not im['ll']
        if not sid:assert mode==1 or k<512,(s,per,mode,k)
        ev[i]=(v,mode,k,(sk,p,f) if new else None);vi[i]=v
        p0=p;p,f=adv(im['b'],p,f,k,mode,raw[i])
        if sid:use(sk,False,p)
        if im['ll'] and p>=im['end']:p-=im['ll']
    return ev,raw,vi

# ================= B engine v2: X = step-1 voice read with POP, Y = voice with pitch slots in the mixer
def segs(i):return (0,24) if i==0 else (24+32*(i-1),32)
ADJ=np.zeros((21,10),int)
for t in range(-10,11):
    for i in range(10):ADJ[t+10,i]=int(np.sign(t))*((i+1)*abs(t)//10-i*abs(t)//10)
def pat(k,m):   # k increments spread over m steps
    return np.array([(j+1)*k//m-j*k//m for j in range(m)])
PF={k:pat(k,32) for k in range(0,65)};PH={k:pat(k,16) for k in range(0,33)}
OFF={}
for half,PP,m in ((0,PF,32),(1,PH,16)):
    for k,pt in PP.items():
        # relative read offset of every line (without adj), plus total advance
        if not half:seq=np.concatenate([pt[8:]]+[pt]*9);r=np.r_[0,np.cumsum(seq)];OFF[0,k]=(r[:-1],r[-1])
        else:
            seq=np.concatenate([pt[4:]]+[pt]*9);r=np.r_[0,np.cumsum(seq)];OFF[1,k]=(np.repeat(r[:-1],2),r[-1])
SEGL=np.repeat(np.arange(10),[24]+[32]*9)
HALF={7,8,17,18,19,20,21,23}
def chanvoice(q):   # continuous per-channel description: (s,per,vol,trig,pos)
    ch=SL[:,q];out=[None]*n;prev=(None,-1)
    for i in range(n):
        c=ch[i];s,tr,pos,per,vol=T[i,c];s=int(s)
        if s and volidx(vol)>0:
            sm=S[s]
            if sm['ll'] or pos<len(sm['d']):
                out[i]=(s,int(per),volidx(vol),bool(tr) or prev!=(s,c),pos)
        prev=(s if out[i] else None,c)
    return out
c0=chanvoice(2);c1=chanvoice(3)
def exact(v):  # image playing at exactly 1 sample per line
    s,per=v[0],v[1]
    if (s,per) in BAKE:return s*1000+per
    if s in REF and abs(CLK/per*IMG[s]['r']/FS-1)<.002:return s
    return None
USED=collections.Counter()
def use(k,isP,m):USED[(k,isP)]=max(USED[(k,isP)],int(m)+1)
ev=[None]*n;mix=np.zeros((n,312),int);cntm=collections.Counter()
X=dict(ch=None);Y=dict(ch=None)
def getimg(key):return IMG[key]['b'].astype(int)
def base_img(s):return s if s in IMG else 8285
def startp(key,v):return v[4]*IMG[key]['r']
for i in range(n):
    act=[(q,v) for q,v in ((0,c0[i]),(1,c1[i])) if v]
    P=[(q,v) for q,v in act if v[2]==31 and exact(v) is not None and v[0] in(2,3,4,5,6)]
    E1=[(q,v) for q,v in act if exact(v) is not None]
    x=y=None;gen=False
    if len(act)==1:
        if P:x=P[0]
        else:y=act[0]
    elif len(act)==2:
        if P:x=P[0]
        elif E1:x=[e for e in E1 if e[1][0]==8][0] if any(e[1][0]==8 for e in E1) else E1[0]
        else:x=act[0];gen=True
        y=[a for a in act if a[0]!=x[0]][0]
    isP=bool(P) and x is not None
    # ---- X
    xe=None;xs=None
    if x:
        q,v=x;key=exact(v) if not gen else base_img(v[0]);im=IMG[key]
        if X['ch']!=(q,key,isP,gen) or v[3]:
            X=dict(ch=(q,key,isP,gen),p=int(round(startp(key,v))),f=0,trig=True)
        else:X['trig']=X.pop('w',False)
        p=X['p'];tg=(key,isP,p) if X['trig'] else None
        img=getimg(key)
        if gen:
            k=int(round(CLK/v[1]*im['r']/FS*256*4));assert v[1]>=700,v;acc=X['f']+k*np.arange(79);ix=p+(acc>>8)
            raw=np.repeat(img[ix[:-1]],4);X['p']=int(ix[-1]);X['f']=int(acc[-1]&255)
        else:k=256;raw=img[p:p+312];X['p']=p+312
        if im['ll'] and X['p']>=im['end']:X['p']-=im['ll'];X['w']=True
        use(key,isP,(ix[:-1].max() if gen else p+311))
        xs=VT[v[2]][raw&255].astype(int);xe=(v[2],k,tg)
    else:X=dict(ch=None)
    # ---- Y
    ye=None;ys=None
    if y:
        q,v=y;s=v[0];key=exact(v);
        if key is None:key=base_img(s)
        mode_h=bool(x) and not isP and s in HALF and v[1]>=280
        im=IMG[key]
        # vibrato / slides stay on the image the note started on
        if Y['ch'] and Y['ch'][0]==q and Y['ch'][1]//1000 in(0,8,3,9) and not v[3] and Y['s']==s:key=Y['ch'][1];im=IMG[key]
        if Y['ch']!=(q,key) or v[3]:
            p=int(round(startp(key,v)));Y=dict(ch=(q,key),s=s,p=p,id=float(p),k={0:None,1:None},trig=True)
        else:Y['trig']=Y.pop('w',False)
        p=Y['p'];tg=(key,p) if Y['trig'] else None
        st=CLK/v[1]*im['r']/FS;h=int(mode_h);m=16 if h else 32
        assert st*(2 if h else 1)<2,(i,s,v,st)
        tgt=Y['id']+st*312
        k=Y['k'][h]
        t=None if k is None else int(round(tgt-p-OFF[h,k][1]))
        if t is None or abs(t)>10:
            k=int(round(st*(2 if h else 1)*m));t=int(round(tgt-p-OFF[h,k][1]))
        t=max(-10,min(10,t));Y['k'][h]=k
        ix=p+OFF[h,k][0]+np.cumsum(ADJ[t+10])[SEGL];assert ix.min()>=0
        raw=getimg(key)[np.minimum(ix,len(im['b'])-1)];assert im['ll']==0 or ix.max()<len(im['b']),(i,s,p,ix.max(),im['end'])
        Y['p']=p+OFF[h,k][1]+t;Y['id']=tgt
        if im['ll'] and Y['p']>=im['end']:Y['p']-=im['ll'];Y['id']-=im['ll'];Y['w']=True
        use(key,False,ix.max())
        ys=VT[v[2]][raw&255].astype(int);ye=(v[2],h,k,t,tg)
    else:Y=dict(ch=None)
    md=0 if not act else 1 if (x and not y) else 2 if not x else (3 if isP else 5 if ye[1] else 4)
    cntm[md,gen]+=1
    ev[i]=(md,xe,ye);mix[i]=(xs if xs is not None else 0)+(ys if ys is not None else 0)
print('modes',cntm,'mix range',mix.min(),mix.max());mx=np.clip(mix,-128,127)
yv=mx*2*G;lo=[];hi=[]
for j in range(10):
    a_,l_=segs(j);lo.append(-yv[:,a_:a_+l_].min(1));hi.append(yv[:,a_:a_+l_].max(1))
lo=np.stack(lo,1).ravel();hi=np.stack(hi,1).ravel()
b=lo+.004;ov=(b+hi)>1;b[ov]=((lo-hi+1)/2)[ov];b=np.clip(b,0,None);b[(lo==0)&(hi==0)]=0
b=uniform_filter1d(maximum_filter1d(b,7),5)
BI=np.abs(b[:,None]-BV).argmin(1).reshape(n,10)
Blev=np.zeros((n,312),np.uint8)
for j in range(10):
    a_,l_=segs(j);Blev[:,a_:a_+l_]=LUT[BI[:,j][:,None],mx[:,a_:a_+l_]&255]
# ---------------- SID voices
T2={s:table(s) for s in LAG};T1={s:table(s,False) for s in LAG}
defs={};deflist=[]
def mkdef(d):
    if d not in defs:defs[d]=len(deflist);deflist.append(d)
    return defs[d]
def sidslot(k):
    ch=SL[:,k];de,dr,dv=run_voice(ch,True);out=[None]*n;pc=-1;ps=0
    for i in range(n):
        c=ch[i];s,tr,pos,per,vol=T[i,c];s=int(s)
        if s in LAG and vol>0:
            P=LAG[s]*per/CLK*FS;t=T2[s] if P>=60 else T1[s]
            j=min(int(pos/t['hop']),len(t['lev'])-1);d1,off,d2,r=t['shape'][j]
            V=t['lev'][j]*vol/64*G;l1=int(qlev(V))
            if V<.004:out[i]=(None,0);ps=0;pc=c;continue
            l1=max(l1,1);w1=max(2.,d1*P)
            if s==22 and P>=40:
                M=int(qlev(DAC[l1]*.5));ed=[(0,0,M),(.14*P,M,l1),(.36*P,l1,M),(.5*P,M,0)]
            elif r==0 or l1<4:ed=[(0,0,l1),(w1,l1,0)]
            else:
                l2=max(1,int(qlev(DAC[l1]*r)));o=max(off*P,w1+2);w2=max(2.,d2*P);o=min(o,P-2-w2)
                ed=[(0,0,l1),(w1,l1,0),(o,0,l2),(o+w2,l2,0)] if o>=w1+2 else [(0,0,l1),(w1,l1,0)]
            Pi=int(round(P*256))
            dd=('S',Pi,tuple((int(round(a*256))&~1|int(x!=0 and z!=0),x,z) for a,x,z in ed))
            out[i]=(mkdef(dd),int(bool(tr or s!=ps or c!=pc)));ps=s
        elif de[i] is not None and de[i][0]>0:
            v,m,st,tg=de[i];out[i]=(mkdef(('D',v,st,tg)),0);ps=0
        else:
            out[i]=(None,0);ps=0
            if de[i] is not None:raise Exception('digi vol0 %d'%i) if de[i][3] else None
        pc=c
    return out,dr
TR=np.zeros((16,16,8),np.uint8)
for a in range(16):
    for z in range(16):
        for f in range(8):
            u=(f+.5)/8;TR[a,z,f]=qlev(DAC[a]*u+DAC[z]*(1-u))
def simsid(out,dr):
    L=np.zeros((n,312),np.uint8);lev=0;ph=0;dg=-1
    for i in range(n):
        o,tr=out[i]
        ls=np.full(313,-1)
        if carry_get(simsid)>=0:ls[0]=simsid.c
        simsid.c=-1
        if o is None:ls[0]=0;ph=0
        else:
            d=deflist[o]
            if d[0]=='D':ls[0:312:2]=DIGT[d[1]-1][dr[i][0:312:2].astype(int)&255];ph=0
            else:
                if tr:ph=0
                P=d[1];nx=0
                for e,(of,a,z) in enumerate(d[2]):
                    x=ph+of
                    if x>=P:x-=P
                    while x<312*256:
                        ls[x>>8]=TR[a,z,(x&255)>>5];ls[(x>>8)+1]=z;x+=P
                    if e==0:nx=x-312*256
                ph=nx
                simsid.c=ls[312]
        for q in range(312):
            if ls[q]>=0:lev=ls[q]
            L[i,q]=lev
    return L
def carry_get(f):return getattr(f,'c',-1)
oA,dA=sidslot(0);oC,dC=sidslot(1)
simsid.c=-1;Alev=simsid(oA,dA);simsid.c=-1;Clev=simsid(oC,dC)
print('defs',len(deflist),'bytes',sum(4+4*len(d[2]) if d[0]=='S' else 8 for d in deflist))
pickle.dump(dict(IMG=IMG,VT=VT,LUT=LUT,DIGT=DIGT,TR=TR,deflist=deflist,oA=oA,oC=oC,ev=ev,USED=USED,PF=PF,PH=PH,ADJ=ADJ,BI=BI,rows=rows),open('build/song.pkl','wb'))
np.savez('build/levels.npz',A=Alev,B=Blev,C=Clev)
