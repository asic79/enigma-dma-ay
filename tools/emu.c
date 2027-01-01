/* A small Amstrad Plus for testing the player: Z80 with CPC timing (in NOPs), ASIC sound DMA,
   programmable raster interrupt, cartridge paging, AY registers.  No picture, no sound.
   emu CART FRAMES LINES CPU [FRAME]
   LINES: registers 8, 9, 10 after every scan line.  CPU: NOPs from the interrupt until the
   border turns to the idle colour, one int a frame.  FRAME: profile that frame into build/prof.bin.
   DMA words other than LOAD do nothing here (the player uses no PAUSE, LOOP, INT or STOP).
   Needs z80.h / z80.c of github.com/superzazu/z80 (tools/get_deps.sh). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "z80.h"
static uint8_t cart[32][16384],ram[65536],asic[16384],psg[16];static int npages;
static uint8_t rmr=0,rmr2=0,upg=1,ppiA,psel;
static uint16_t sar[3];static uint8_t dcsr;static int line,sub;
static int border;static z80 z;
static int asicon(){return ((rmr2>>3)&3)==3;}
static uint8_t rb(void*u,uint16_t a){
 if(a<0x4000&&!(rmr&4))return cart[rmr2&7][a];
 if(a>=0xC000&&!(rmr&8))return cart[upg&31][a&0x3fff];
 if((a&0xC000)==0x4000&&asicon())return asic[a&0x3fff];
 return ram[a];}
static void wb(void*u,uint16_t a,uint8_t v){
 if((a&0xC000)==0x4000&&asicon()){int o=a&0x3fff;asic[o]=v;
  if(o>=0x2C00&&o<0x2C0C){int c=(o>>2)&3,r=o&3;if(r==0)sar[c]=(sar[c]&0xff00)|(v&0xfe);if(r==1)sar[c]=(sar[c]&255)|v<<8;}
  if(o==0x2C0F)dcsr=v&7;return;}
 ram[a]=v;}
static uint8_t pin(z80*c,uint8_t p){return 0xff;}
static void pout(z80*c,uint8_t p,uint8_t v){uint8_t h=c->b;
 if((h&0xC0)==0x40){static int pen;if((v&0xE0)==0xA0)rmr2=v&31;else if((v&0xC0)==0x80)rmr=v&31;else if((v&0xC0)==0)pen=v;else if(pen&16)border=v&31;}
 if(!(h&0x20))upg=v&0x80?v&31:(v==7?3:1);
 if((h&0xFF)==0xF4)ppiA=v;if((h&0xFF)==0xF6){if((v&0xC0)==0xC0)psel=ppiA&15;if((v&0xC0)==0x80)psg[psel]=ppiA;}}
static long prof[65536];
static int nops(uint8_t*o,int t,int halted){
 if(halted)return 1;int n=(t+3)/4;uint8_t a=o[0];
 if(a==0xDD||a==0xFD){uint8_t b=o[1];
  if(b==0xE5)return 5;if(b==0xE3)return 7;if(b==0x36)return 6;if(b==0x34||b==0x35)return 6;if(b==0xE1)return 4; if(b==0x22||b==0x2A)return 6;if(b==0x21)return 4;if(b==0x23||b==0x2B)return 3;
  if((b&0xCF)==9)return 4;if(b==0xCB)return (o[3]&0xC0)==0x40?6:7;if(b==0xE9)return 2;if(b==0xF9)return 3;
  if(t>=19)return 5;return n;}
 if(a==0xED){uint8_t b=o[1];if((b&0xC7)==0x41||(b&0xC7)==0x40)return 4;if((b&0xC7)==0x43)return 6;if((b&0xE4)==0xA0)return t>16?6:5;if((b&0xC7)==0x42)return 4;return n;}
 if(a==0xCB)return (o[1]&7)==6?((o[1]&0xC0)==0x40?3:4):2;
 if((a&0xCF)==0xC5||(a&0xC7)==0xC7)return 4;
 if((a&0xC7)==0xC0)return t>5?4:2;
 if(a==0xE3)return 6;if(a==0x22||a==0x2A)return 5;if(a==0xD3)return 3;
 return n;}
int main(int ac,char**av){
 FILE*f=fopen(av[1],"rb");static uint8_t b[1<<20];int len=fread(b,1,sizeof b,f);fclose(f);
 for(int i=12;i<len;){uint32_t s=b[i+4]|b[i+5]<<8|b[i+6]<<16|b[i+7]<<24;if(b[i]=='c'&&b[i+1]=='b'){int k=(b[i+2]-48)*10+b[i+3]-48;if(k<32){memcpy(cart[k],b+i+8,s>16384?16384:s);if(k>=npages)npages=k+1;}}i+=8+s+(s&1);}
 long frames=atol(av[2]);FILE*o=fopen(av[3],"wb"),*c=fopen(av[4],"wb");
 z80_init(&z);z.read_byte=rb;z.write_byte=wb;z.port_in=pin;z.port_out=pout;z.pc=0;
 for(int i=0;i<65536;i++)ram[i]=rand();
 long fr=0;int started=0,irqpend=0;long T=0,tstart=0;
 uint8_t lv[3];
 while(fr<frames){
  uint8_t op[4];for(int k=0;k<4;k++)op[k]=rb(0,z.pc+k);
  int h=z.halted;unsigned long c0=z.cyc;uint16_t pc0=z.pc;
  int bd=border;
  z80_step(&z);
  int n=(z.int_pending==0&&irqpend==2)?(irqpend=0,5):nops(op,z.cyc-c0,h);
  if(irqpend==1&&!z.int_pending){irqpend=0;n=5;}
  if(started&&bd==4&&border==0x14){int32_t q=T-tstart;fwrite(&q,4,1,c);}
  if(ac>5&&fr>=atol(av[5])&&fr<atol(av[5])+1)prof[pc0]+=n;
  T+=n;sub+=n;
  while(sub>=64){sub-=64;line++;if(line==312){line=0;}
   int L=line;
   for(int k=0;k<3;k++)if(dcsr>>k&1){uint16_t w=ram[sar[k]]|ram[(uint16_t)(sar[k]+1)]<<8;sar[k]+=2;
     int hi=w>>12;if(hi==0)psg[(w>>8)&15]=w;}
   if(started){lv[0]=psg[8]&15;lv[1]=psg[9]&15;lv[2]=psg[10]&15;fwrite(lv,1,3,o);}
   if(L==asic[0x2800]&&asic[0x2800]){z80_gen_int(&z,0xff);irqpend=1;tstart=T;if(dcsr)started=1;if(started)fr++;}
  }}
 fclose(o);fclose(c);
 if(ac>5){f=fopen("build/prof.bin","wb");fwrite(prof,8,65536,f);fclose(f);}
 f=fopen("build/ram.bin","wb");fwrite(ram,1,65536,f);fclose(f);return 0;}
