#!/usr/bin/env python3
"""Per-fragment facing reaches USSE global reads on both shader backends."""
from pathlib import Path
import subprocess,os,tempfile,sys
root=Path(__file__).resolve().parents[2]
code=r'''
#include "usse_spirv.h"
#include "usse.c"
#include <assert.h>
uint8_t *recomp_mem;
int main(int argc,char **argv){
 recomp_mem=calloc(1,0x20000);
 UOp op={0};op.op=OP_VPCK;op.mask=1;op.reps=1;op.repmode=RM_EXTERNAL;
 op.dst.bank=BK_O;op.dst.type=TY_F32;
 op.s1.bank=BK_GLOBAL;op.s1.num=16;op.s1.type=TY_U32;
 op.s2.bank=BK_IMM;op.s2.type=TY_U32;
 UsseProgram p={0};p.addr=0x1000;p.is_fragment=1;p.supported=1;p.prim=&op;p.nprim=1;p.sec_entry=p.prim_entry=-1;
 p.fl.color_type=TY_F32;p.fl.color_comps=4;p.fl.native_color=1;
 for(int side=0;side<2;side++){
  UsseInst inst={0};UsseDraw draw={0};inst.front_facing=side;
  usse_run_primary(&p,&inst,&draw,0,0);
  assert(inst.o[0].f==(float)side);
  /* Unknown globals stay zero rather than aliasing the face flag. */
  op.s1.num=17;usse_run_primary(&p,&inst,&draw,0,0);assert(inst.o[0].f==0);op.s1.num=16;
 }
 if(argc>1){
  uint32_t sa[256]={0};int units[16],nsmp=0;
  SpirvModule m=usse_spirv_translate(&p,&p.vl,&p.fl,sa,16,units,&nsmp,0,0,0,0);
  if(!m.ok){fprintf(stderr,"%s\n",m.err);return 1;}
  FILE *f=fopen(argv[1],"wb");assert(f);fwrite(m.words,4,m.nwords,f);fclose(f);usse_spirv_free(&m);
 }
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-face-flag-') as tmp:
 d=Path(tmp);src=d/'test.c';exe=d/'test';src.write_text(code)
 inc=[root/'runtime'/x for x in ('gfx','core','platform')]+[root/'recompiler',root]
 cmd=[os.environ.get('CC','clang'),'-O2']+[a for p in inc for a in ('-I',str(p))]
 subprocess.run(cmd+[str(src),str(root/'runtime/gfx/usse_spirv.c'),'-lm','-o',str(exe)],check=True)
 subprocess.run([str(exe)]+([str(Path(sys.argv[1]).resolve())] if len(sys.argv)>1 else []),check=True,timeout=10)
print('USSE facing: front/back flag and unknown-global fallback passed')
