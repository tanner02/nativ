#!/usr/bin/env python3
"""Converted texture samples preserve adjacent live registers, including half lanes."""
from pathlib import Path
import os, subprocess, tempfile
root=Path(__file__).resolve().parents[2]
code=r'''
#include "gfx.h"
#include "usse_spirv.h"
#include "usse.c"
#include <assert.h>
uint8_t *recomp_mem;
static void sample(void *ctx,int unit,float u,float v,float w,float lod,float out[4]) {
 out[0]=0.5f;out[1]=0.25f;out[2]=0.75f;out[3]=1;
}
int main(int argc,char **argv) {
 GfxTexture tex={0};
 const uint32_t formats[]={0x09000000,0x09003000,0x07000000,0x07001000,0x15000000,0x0c000000};
 const int counts[]={1,4,2,4,1,4};
 for(int i=0;i<6;i++){tex.format=formats[i];assert(gfx_texture_components(&tex)==counts[i]);}
 for(int half=0;half<2;half++)for(int unit=0;unit<16;unit+=15)for(int n=1;n<=4;n++) {
  UOp op={0};op.op=OP_SMP;op.mask=15;op.reps=1;op.sub=1;op.sub3=half?2:3;
  op.dst.bank=BK_PA;op.dst.num=1;op.dst.type=TY_F32;
  op.s0.bank=BK_TEMP;op.s0.type=TY_F32;identity_swiz(op.s0.swiz);
  op.s1.bank=BK_IMM;op.s1.type=TY_U32;op.s1.num=unit;identity_swiz(op.s1.swiz);
  UsseInst inst={0};UsseDraw draw={0};Ctx cx={0};cx.t=&inst;cx.d=&draw;cx.texfn=sample;
  draw.tex_components=(uint32_t)(n&3)<<(2*unit);
  const uint32_t sentinel=0x7fa5abcd;
  for(int i=0;i<8;i++)inst.pa[i].u=sentinel;
  exec_smp(&cx,&op);
  float values[]={0.5f,0.25f,0.75f,1};
  uint32_t expected[8];for(int i=0;i<8;i++)expected[i]=sentinel;
  for(int c=0;c<n;c++) {
   if(half){unsigned shift=16*(c&1);expected[1+c/2]=(expected[1+c/2]&~(0xffffu<<shift))|((uint32_t)float_to_half(values[c])<<shift);}
   else memcpy(&expected[1+c],&values[c],4);
  }
  assert(!memcmp(expected,inst.pa,sizeof expected));
  if(argc>1&&unit==0&&n==1) {
   recomp_mem=calloc(1,0x20000);UsseProgram p={0};p.addr=0x1000;p.is_fragment=1;p.supported=1;p.prim=&op;p.nprim=1;p.prim_entry=p.sec_entry=-1;
   p.fl.color_type=TY_F32;p.fl.color_comps=4;p.fl.native_color=1;
   uint32_t sa[256]={0};int units[16],nsmp=0;
   SpirvModule m=usse_spirv_translate(&p,&p.vl,&p.fl,sa,16,units,&nsmp,0,0,0,0);
   if(!m.ok){fprintf(stderr,"%s\n",m.err);return 1;}
   char path[1024];snprintf(path,sizeof path,"%s/sample-%s.spv",argv[1],half?"f16":"f32");
   FILE *f=fopen(path,"wb");assert(f);fwrite(m.words,4,m.nwords,f);fclose(f);usse_spirv_free(&m);free(recomp_mem);
  }
 }
 assert(sizeof(UsseDrawUniforms)==1536);
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-sample-width-') as tmp:
 d=Path(tmp);src=d/'test.c';exe=d/'test';src.write_text(code)
 inc=[root/'runtime'/x for x in ('gfx','core','platform')]+[root/'recompiler',root]
 cmd=[os.environ.get('CC','clang'),'-O2']+[a for p in inc for a in ('-I',str(p))]
 subprocess.run(cmd+[str(src),str(root/'runtime/gfx/usse_spirv.c'),'-lm','-o',str(exe)],check=True)
 args=[str(exe)]
 import sys
 if len(sys.argv)>1:args.append(str(Path(sys.argv[1]).resolve()))
 subprocess.run(args,check=True,timeout=10)
print('USSE sample width: scalar/pair/RGBA, expanded swizzles, F16/F32 and adjacent raw payloads passed')
