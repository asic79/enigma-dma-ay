"""[verify]: the cartridge against the encoder's model, scan line by scan line.
Reads what tools/emu.c recorded (build/lines.bin, build/cpu.bin) and build/levels.npz.
"""
import sys
import numpy as np
got=np.fromfile('build/lines.bin',np.uint8).reshape(-1,3);z=np.load('build/levels.npz')
ref=np.stack([z[k].reshape(-1) for k in 'ABC'],1)
bad=len(got)<len(ref)
if bad:print('only',len(got)//312,'frames recorded, the song has',len(ref)//312)
m=min(len(got),len(ref))
for k,name in enumerate('ABC'):
    b=np.nonzero(got[:m,k]!=ref[:m,k])[0];bad|=len(b)>0
    print(name,len(b),'of',m,'lines differ',[(int(x)//312,int(x)%312) for x in b[:6]] or '')
c=np.fromfile('build/cpu.bin',np.int32)
print('NOPs a frame (of 19968): mean %.0f, 99 %% under %.0f, worst %d'%(c.mean(),np.percentile(c,99),c.max()))
print('[verify]','DIVERGED' if bad else 'VERIFIED');sys.exit(bad)
