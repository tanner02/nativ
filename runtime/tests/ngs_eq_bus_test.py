#!/usr/bin/env python3
"""Check game-requested engine EQ gains through the actual bus mixer."""
from pathlib import Path
import subprocess,tempfile,os,sys
root=Path(__file__).resolve().parents[2]
code=r'''
#include "ngs.c"
#include <assert.h>
uint8_t *recomp_mem;
static uint32_t heap_at=0x10000;
uint32_t guest_alloc(uint32_t n,uint32_t align){heap_at=(heap_at+align-1)&~(align-1);uint32_t p=heap_at;heap_at+=n;assert(heap_at<64*1024*1024);return p;}
void Atrac9ReleaseHandle(void *p){free(p);}
static Voice *rack(int kind){uint32_t def=gobj(16),desc=gobj(24),out=gobj(4);WR32(def,kind);WR32(desc,def);WR32(desc+4,1);WR32(desc+8,2);Cpu c={0};c.r[2]=desc;c.r[3]=out;h_rack_init(&c);assert(!c.r[0]);return voice_of(RD32(RD32(out)+8));}
static void eq(Voice *v,float hz,float q,float db){uint32_t p=v->params[1];WR32(p+8,6);memcpy(G(p+12),&hz,4);memcpy(G(p+16),&q,4);memcpy(G(p+20),&db,4);}
static double run(Voice *v,Voice *m,float hz){double a=0,b=0;for(int block=0;block<12;block++){memset(m->acc,0,4096*2*sizeof(float));for(int i=0;i<512;i++){float x=.05f*sinf(2*(float)M_PI*hz*(block*512+i)/48000);v->acc[2*i]=v->acc[2*i+1]=x;if(block>=4)a+=(double)x*x;}mix_buses(512);if(block>=4)for(int i=0;i<512;i++)b+=(double)m->acc[2*i]*m->acc[2*i];}return sqrt(b/a);}
int main(void){recomp_mem=calloc(1,64*1024*1024);sample_rate=48000;Voice *m=rack(DEF_MASTER),*v=rack(DEF_EQ);Patch *p=&patches[npatches++];p->active=1;p->src=v->handle;p->dst=m->handle;p->vol[0][0]=p->vol[1][1]=1;
 /* Captured engine parameters use typed module 1 with an unwritten descriptor. */
 eq(v,1500,.5f,3.52183f);assert(RD32(v->params[1])==0);double gain=run(v,m,1500);assert(fabs(gain-1.5)<.003);
 eq(v,9750,.5f,6.0206f);gain=run(v,m,9750);assert(fabs(gain-2)<.01);
 v->bypass[1]=2;assert(fabs(run(v,m,9750)-1)<1e-6);v->bypass[1]=0;
 WR32(v->params[1]+8,0);assert(fabs(run(v,m,9750)-1)<1e-6);
 memset(v->acc,0,4096*2*sizeof(float));memset(m->acc,0,4096*2*sizeof(float));mix_buses(512);for(int i=0;i<1024;i++)assert(m->acc[i]==0);
 /* The same storage on an ordinary mixer must remain a pass-through. */
 v->def=DEF_MIXER;eq(v,1500,.5f,3.52183f);assert(fabs(run(v,m,1500)-1)<1e-6);
 return 0;}
'''
with tempfile.TemporaryDirectory(prefix='nativ-ngs-eq-') as tmp:
 d=Path(tmp);src=d/'test.c';exe=d/'test';src.write_text(code)
 inc=[root/'runtime'/x for x in ('audio','core','gfx','platform')]+[root/'recompiler',root]
 cmd=[os.environ.get('CC','clang'),'-O2','-ffunction-sections','-fdata-sections']+[a for p in inc for a in ('-I',str(p))]
 cmd+=['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-Wl,--gc-sections']
 subprocess.run(cmd+[str(src),'-lm','-lpthread','-o',str(exe)],check=True);subprocess.run([str(exe)],check=True,timeout=20,stderr=subprocess.PIPE)
print('NGS EQ buses: captured +3.52/+6.02 dB gains, bypass, disabled filters, silent tails and ordinary mixers passed')
