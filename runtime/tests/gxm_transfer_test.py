#!/usr/bin/env python3
"""Run the actual transfer observer: packed/raw bit preservation and rectangle bounds."""
from pathlib import Path
import subprocess,tempfile,os
root=Path(__file__).resolve().parents[2]
s=(root/'runtime/gfx/gxm_sony.c').read_text()
parts=[s[s.index('static int transfer_bytes('):s.index('static void transfer_log_once(')],s[s.index('static uint32_t transfer_extent('):s.index('/* sceGxmTransferDownscale(')],s[s.index('static void o_transfer_copy('):s.index('/* sceGxmTransferFill(')]]
prefix=r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
typedef struct { uint32_t r[16]; } Cpu;
static uint8_t mem[1<<22];
static uint32_t args[20],ra,rn,wa,wn;
#define A0 (c->r[0])
#define A1 (c->r[1])
#define A2 (c->r[2])
#define A3 (c->r[3])
#define STK(i) args[i]
#define G(a) (mem+(a))
static uint32_t RD32(uint32_t a){uint32_t v;memcpy(&v,G(a),4);return v;}
static uint16_t RD16(uint32_t a){uint16_t v;memcpy(&v,G(a),2);return v;}
#define RD8(a) mem[a]
static void WR32(uint32_t a,uint32_t v){memcpy(G(a),&v,4);}
static void WR16(uint32_t a,uint16_t v){memcpy(G(a),&v,2);}
#define WR8(a,v) (mem[a]=(v))
static void gfx_guest_reading(uint32_t a,uint32_t n){ra=a;rn=n;}
static void gfx_guest_writing(uint32_t a,uint32_t n){wa=a;wn=n;}
static void gfx_guest_written(uint32_t a,uint32_t n){if(a!=wa||n!=wn)abort();}
static int gfx_transfer_depth_copy(uint32_t s,uint32_t w,uint32_t h,uint32_t ss,uint32_t d,uint32_t ds){return 0;}
static int transfer_log(void){return 0;}
static uint64_t transfer_begin(void){return 0;}
static void transfer_end(const char *s,uint64_t t,uint32_t w,uint32_t h,uint32_t a,uint32_t b,uint32_t f){}
static void transfer_log_once(const char*s,uint32_t f,uint32_t t,uint32_t w,uint32_t h,int ok){}
'''
suffix=r'''
int main(void){
 Cpu c={{640,368,0,0}};
 const uint32_t src=4096,dst=1100000;
 /* The depth-sampler transfer: ABGR-tagged words to RAW32, including NaNs and sentinel bits. */
 uint32_t pattern[]={0x7fc12345,0xffffffff,0x00000000,0x3f800000,0xcdcdcdcd};
 for(uint32_t i=0;i<640*368;i++)WR32(src+i*4,pattern[i%5]);
 memset(G(dst),0xcd,640*368*4+32);
 args[1]=0x60000;args[3]=src;args[6]=640*4;
 args[7]=0x110000;args[9]=dst;args[12]=640*4;
 o_transfer_copy(&c);
 if(memcmp(G(src),G(dst),640*368*4))return 1;
 if(ra!=src||rn!=640*368*4||wa!=dst||wn!=640*368*4)return 2;
 for(int i=0;i<32;i++)if(mem[dst+640*368*4+i]!=0xcd)return 3;
 /* Partial rows with distinct offsets/strides must neither overwrite padding nor skip columns. */
 c.r[0]=3;c.r[1]=2;args[4]=1;args[5]=2;args[6]=32;args[10]=2;args[11]=1;args[12]=40;
 memset(G(dst),0xcd,160);o_transfer_copy(&c);
 for(int y=0;y<4;y++)for(int x=0;x<10;x++){
  uint32_t actual=RD32(dst+y*40+x*4);
  uint32_t want=(y>=1&&y<3&&x>=2&&x<5)?RD32(src+(y+1)*32+(x-1)*4):0xcdcdcdcd;
  if(actual!=want)return 4;
 }
 /* Layout conversion must retain exactly the same raw words. */
 c.r[0]=64;c.r[1]=64;args[2]=0x400000;args[4]=args[5]=args[10]=args[11]=0;args[6]=args[12]=256;
 o_transfer_copy(&c);
 for(int y=0;y<64;y++)for(int x=0;x<64;x++){
  uint32_t ix=((y/32)*2+x/32)*1024+(y%32)*32+x%32;
  if(RD32(dst+y*256+x*4)!=RD32(src+ix*4))return 5;
 }
 /* Exact NFS request captured on iPhone: a 2x2-MSAA D16 surface to a U16 texture.
  * The 32-bit source groups adjacent samples, and its stride skips every other row. */
 c.r[0]=640;c.r[1]=368;memset(args,0,sizeof args);
 const uint32_t resolved=2100000;
 args[1]=0x60000;args[3]=src;args[6]=5120;
 args[7]=0x40000;args[9]=resolved;args[12]=1280;
 for(int y=0;y<736;y++)for(int x=0;x<1280;x++)WR16(src+y*2560+x*2,(uint16_t)(y*79+x*13));
 memset(G(resolved),0xcd,640*368*2+32);o_transfer_copy(&c);
 for(int y=0;y<368;y++)for(int x=0;x<640;x++)if(RD16(resolved+y*1280+x*2)!=(uint16_t)((y*2)*79+(x*2)*13))return 6;
 if(ra!=src||rn!=367*5120+640*4||wa!=resolved||wn!=640*368*2)return 7;
 for(int i=0;i<32;i++)if(mem[resolved+640*368*2+i]!=0xcd)return 8;
 puts("GXM transfers: packed-to-raw words, exact bounds, offsets, tiled layout and MSAA D16 extraction passed");return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-transfer-') as tmp:
 p=Path(tmp)/'test.c';b=Path(tmp)/'test';p.write_text(prefix+'\n'.join(parts)+suffix)
 subprocess.run([os.environ.get('CC','clang'),'-O2',str(p),'-o',str(b)],check=True)
 subprocess.run([str(b)],check=True,timeout=10)
