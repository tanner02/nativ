#!/usr/bin/env python3
"""A failed ATRAC9 granule must not emit a repeatable prefix; normal tails survive."""
from pathlib import Path
import subprocess,tempfile,os,sys
root=Path(__file__).resolve().parents[2]
code=r'''
#include "ngs.c"
#include <assert.h>
uint8_t *recomp_mem;
static uint32_t heap_at=0x10000;
uint32_t guest_alloc(uint32_t n,uint32_t align){heap_at=(heap_at+align-1)&~(align-1);uint32_t p=heap_at;heap_at+=n;assert(heap_at<64*1024*1024);return p;}
uint64_t plat_now_us(void){return 0;}
void *Atrac9GetHandle(void){return malloc(1);}
void Atrac9ReleaseHandle(void *p){free(p);}
int Atrac9InitDecoder(void *h,unsigned char *cfg){return 0;}
static int frames=1;
int Atrac9GetCodecInfo(void *h,Atrac9CodecInfo *ci){memset(ci,0,sizeof *ci);ci->channels=2;ci->frameSamples=256;ci->superframeSize=80*frames;ci->framesInSuperframe=frames;return 0;}
/* Deliberately fail the second frame after one valid, audible PCM frame. */
int Atrac9Decode(void *h,const unsigned char *in,short *pcm,int *used){if(!*in)return (int)0x82000001u;for(int i=0;i<512;i++)pcm[i]=8192;*used=80;return 0;}
static Voice *setup(int joined,int fail){
 Voice *v=&voices[0];if(v->at9)free(v->at9);free(v->pcm);memset(v,0,sizeof *v);nvoices=1;ndue=0;
 v->handle=gobj(16);v->def=DEF_SIMPLE_AT9;v->playing=1;v->frac=1;v->mod_cb[0]=0x1234;
 uint32_t pp=v->params[0]=gobj(PARAMS_SIZE),data=gobj(160);memset(G(data),1,160);if(fail)WR8(data+80,0);
 WR32(pp+A_CONFIG,0xfe);float rate=48000,scalar=1;memcpy(G(pp+A_FREQ),&rate,4);memcpy(G(pp+A_SCALAR),&scalar,4);
 WR32(pp+A_BUF(0),data);WR32(pp+A_BUF(0)+4,joined?40:fail?160:80);WR16(pp+A_BUF(0)+10,joined?1:0xffff);
 if(joined){WR32(pp+A_BUF(1),data+40);WR32(pp+A_BUF(1)+4,120);WR16(pp+A_BUF(1)+10,0xffff);}
 return v;
}
static int audible(const float *out){for(int i=0;i<1024;i++)if(out[i]!=0)return 1;return 0;}
int main(void){
 recomp_mem=calloc(1,64*1024*1024);sample_rate=48000;granularity=512;float out[1024];
 /* Repeated replay of the failed stream must never create a train of pulses. */
 for(int retry=0;retry<100;retry++){
  frames=1;Voice *v=setup(0,1);memset(out,0,sizeof out);render_at9(v,out);
  assert(!v->playing&&!audible(out));assert(ndue==1&&due[0].reason==EV_DECODE_ERROR);
 }
 /* The joined-superframe error path has the same guarantee. */
 frames=2;Voice *v=setup(1,1);memset(out,0,sizeof out);render_at9(v,out);
 assert(!v->playing&&!audible(out)&&ndue==2&&due[1].reason==EV_DECODE_ERROR);
 /* Successful PCM before a normal end remains audible (not an error). */
 frames=1;v=setup(0,0);memset(out,0,sizeof out);render_at9(v,out);
 assert(!v->playing&&audible(out)&&ndue==0);assert(out[1023]==0);
 /* A successfully joined superframe keeps its entire normal output. */
 frames=2;v=setup(1,0);memset(out,0,sizeof out);render_at9(v,out);
 assert(v->playing&&audible(out)&&out[1023]>0&&ndue==1&&due[0].reason==EV_SWAPPED);
 free(v->at9);free(v->pcm);free(recomp_mem);return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-ngs-decode-error-') as tmp:
 d=Path(tmp);src=d/'test.c';exe=d/'test';src.write_text(code)
 inc=[root/'runtime'/x for x in ('audio','core','gfx','platform')]+[root/'recompiler',root]
 cmd=[os.environ.get('CC','clang'),'-O2','-ffunction-sections','-fdata-sections']+[a for p in inc for a in ('-I',str(p))]
 cmd+=['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-Wl,--gc-sections']
 subprocess.run(cmd+[str(src),'-lm','-lpthread','-o',str(exe)],check=True)
 subprocess.run([str(exe)],check=True,timeout=20,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
print('NGS: 100 failed retries silent, joined decode errors silent, normal stream tails and successful joined frames preserved')
