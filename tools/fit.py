"""[fit]: finds the AY pulse wave that sounds most like an Amiga sample.

table(sample) cuts the sample into pieces of one tick (1/50 s), measures the energy around
each harmonic, and picks a level and a shape (one or two pulses a cycle) for every piece.
Also here: the AY's 16 output levels and the samples' cycle lengths.
"""
import numpy as np
from modplay import S,CLK
# the AY's output for volume 0-15
DAC=np.array([0,.0099947,.0144503,.0210575,.0307012,.0455482,.0644999,.1073625,.1265888,.2049897,.2922103,.3728389,.4925307,.6353246,.8055848,1.])
FS=15625.              # one DMA write a scan line
# samples played as pulse waves: length of a cycle in sample bytes
LAG={1:158.830,7:39.984,8:142.085,14:31.568,17:127.342,18:127.462,19:127.623,20:127.445,22:31.622,23:31.763,24:31.699}
qlev=lambda a:np.abs(DAC-np.asarray(a)[...,None]).argmin(-1)
def aw(f):
    f=np.maximum(f,1.);f2=f*f
    return 1.26*12194**2*f2*f2/((f2+20.6**2)*np.sqrt((f2+107.7**2)*(f2+737.9**2))*(f2+12194**2))
# ---- candidate waves: up to two pulses per cycle: (d1, off, d2, r)
def lib():
    c=[(d,0,0,0.) for d in np.r_[np.arange(.03,.2,.01),np.arange(.2,.51,.02)]]
    for d1 in (.04,.06,.09,.13,.18,.24,.31,.4):
        for d2 in (.04,.06,.09,.13,.18,.24,.31,.4):
            for off in np.arange(.1,.95,.05):
                if off<d1+.02 or off+d2>.98:continue
                for r in (.35,.5,.7,1.):c.append((d1,off,d2,r))
    return np.array(c)
LIB=lib();K=48;kk=np.arange(1,K+1)
def spec(c):
    f=lambda d,o:(1-np.exp(-2j*np.pi*np.outer(d,kk)))/(2j*np.pi*kk)*np.exp(-2j*np.pi*np.outer(o,kk))
    return 2*np.abs(f(c[:,0],c[:,1]*0)+c[:,3:4]*f(c[:,2],c[:,1]))
LS=spec(LIB)   # amplitude of harmonics for p-p level 1
def table(s,two=True):
    sm=S[s];d=sm['d'];L=LAG[s];n=len(d);pers=REFP[s]
    hop=CLK/pers/50;W=int(max(3*L,1.5*hop));N=int(np.ceil(n/hop));out=[]
    dd=np.r_[d,d[sm['ls']:sm['ls']+sm['ll']],np.zeros(W*2)] if sm['ll'] else np.r_[d,np.zeros(W*2)]
    if sm['ll'] and sm['ll']<W*2:dd=np.r_[d,np.tile(d[sm['ls']:],20)]
    f0=CLK/pers/L;w=np.hanning(W);A=[]
    for i in range(N):
        a=int(max(0,(i+.5)*hop-W/2));x=dd[a:a+W]*w[:len(dd[a:a+W])]
        NF=16384;X=np.abs(np.fft.rfft(x,NF))**2;edges=np.clip(((kk[:,None]+np.array([-.5,.5]))*NF/L).round().astype(int),0,NF//2)
        cs=np.r_[0,np.cumsum(X)];A.append(np.sqrt((cs[edges[:,1]]-cs[edges[:,0]])*2/NF*2/(w**2).sum()))
    A=np.array(A);wt=aw(f0*kk)*(f0*kk<6500)*1.0;wt=np.maximum(wt,.25*(kk<=2));A=np.where(f0*kk<CLK/pers/2,A,0)
    use=np.ones(len(LIB),bool) if two else LIB[:,3]==0
    lb=LS[use];cand=LIB[use]
    # best scale per candidate in compressed domain
    P=.5;Ap=A**P;Lp=lb**P
    num=(Ap*wt)@Lp.T;den=(Lp**2*wt).sum(1);sc=num/den
    err=((Ap**2*wt).sum(1)[:,None]-num**2/den)/((Ap**2*wt).sum(1)[:,None]+1e-9)
    # viterbi for smooth shapes
    top=np.unique(np.argsort(err.mean(0))[:150]);tt=np.unique(np.r_[top,np.argsort(err,1)[:,:25].ravel()])
    e=err[:,tt];c=cand[tt];q=np.stack([c[:,0]*2,c[:,1]*(c[:,3]>0),c[:,2]*2*(c[:,3]>0),c[:,3]*.6],1)
    J=np.abs(q[:,None]-q[None]).sum(2)*.12
    D=e[0].copy();bk=[]
    for i in range(1,N):
        m=D[:,None]+J;b=m.argmin(0);bk.append(b);D=m[b,np.arange(len(b))]+e[i]
    p=[D.argmin()]
    for b in bk[::-1]:p.append(b[p[-1]])
    p=p[::-1];ix=np.array(p)
    lev=sc[np.arange(N),tt[ix]]**(1/P)  # p-p in sample units
    # correct to equal A-weighted energy (avoid too quiet / loud)
    syn=lev[:,None]*lb[tt[ix]];wa=np.maximum(aw(f0*kk),.15);r=np.sqrt(((A*wa)**2).sum(1)/(((syn*wa)**2).sum(1)+1e-9))
    lev=lev*r
    lev=lev*BOOST.get(s,1.);return dict(hop=hop,shape=c[ix],lev=lev,err=e[np.arange(N),ix])
BOOST={22:1.2}         # sample 22 measured too quiet
# the period each sample is analysed at
REFP={1:285,7:570,8:428,14:240,17:480,18:480,19:480,20:480,22:320,23:320,24:214}
