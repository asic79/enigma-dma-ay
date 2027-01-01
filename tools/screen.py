"""[screen]: the standalone cartridge's picture (mode 1) -> build/bin/p2.bin.
FONT=<a .ttf> sets the font; the default is DejaVu Sans Bold or Liberation Sans Bold.
"""
import glob,os
import numpy as np
from PIL import Image,ImageDraw,ImageFont
im=Image.new('P',(320,200),0);d=ImageDraw.Draw(im)
f=os.environ.get('FONT') or [x for x in glob.glob('/usr/share/fonts/**/*.ttf',recursive=True) if 'DejaVuSans-Bold' in x or 'LiberationSans-Bold.' in x][0]
F=lambda s:ImageFont.truetype(f,s);d.fontmode='1'
def c(y,t,s,k):
    w=d.textlength(t,font=F(s));d.text(((320-w)//2,y),t,fill=k,font=F(s))
c(8,'ENIGMA',44,1);c(58,'Amiga original: Firefox & Tip / Phenomena',11,2);c(73,'DMA-AY  -  15.6 kHz',11,3)
for r,t in ((12,'A sid'),(15,'B mix'),(18,'C sid')):d.text((18,r*8-3),t,fill=2,font=F(11))
a=np.array(im)
for r in (12,15,18):
    for k in range(15):a[r*8:r*8+6,(16+k*4)*4:(16+k*4+3)*4]=0
scr=np.zeros(16384,np.uint8)
for y in range(200):
    for x in range(80):
        b=0
        for p in range(4):
            v=int(a[y,x*4+p]);b|=((v&1)<<(7-p))|((v>>1&1)<<(3-p))
        scr[(y&7)*2048+(y>>3)*80+x]=b
open('build/bin/p2.bin','wb').write(scr.tobytes())
