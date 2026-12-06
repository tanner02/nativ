#!/usr/bin/env python3
"""Scalar immediate writes preserve adjacent LDST pointer registers."""
from pathlib import Path
import subprocess,os,tempfile,sys
root=Path(__file__).resolve().parents[2]
code=r'''
#include "usse_spirv.h"
#include "usse.c"
#include <assert.h>
uint8_t *recomp_mem;
int main(void) {
 UOp code[3]={0};
 for(int i=0;i<3;i++){code[i].reps=1;code[i].mask=15;code[i].repmode=RM_EXTERNAL;}
 /* PA3 = PA0 * 16 + SA70; LIMM PA2,0x10c00; load four words using PA3. */
 UOp *mad=&code[0];mad->op=OP_I32MAD;mad->sub=1;mad->sub2=2;
 mad->dst=(UOperand){.bank=BK_PA,.num=3,.type=TY_S32};
 mad->s0=(UOperand){.bank=BK_PA,.type=TY_S32};
 mad->s1=(UOperand){.bank=BK_IMM,.num=16,.type=TY_S32};
 mad->s2=(UOperand){.bank=BK_SA,.num=70,.type=TY_S32};
 UOp *imm=&code[1];imm->op=OP_LIMM;imm->dst=(UOperand){.bank=BK_PA,.num=2,.type=TY_U32};imm->imm=0x10c00;
 UOp *ld=&code[2];ld->op=OP_LDST;ld->reps=4;ld->args[3]=4;
 ld->dst=(UOperand){.bank=BK_TEMP,.num=6,.type=TY_U32};
 ld->s0=(UOperand){.bank=BK_PA,.num=3,.type=TY_U32};
 ld->s1=(UOperand){.bank=BK_PA,.num=2,.type=TY_U32};ld->s2=(UOperand){.bank=BK_IMM,.type=TY_U32};
 UsseProgram p={0};p.addr=0x1000;p.supported=1;p.prim=code;p.nprim=3;p.sec_entry=p.prim_entry=-1;
 uint32_t sa[256]={0};int units[16],nsmp;
 /* Adjacent scalar writes preserve pointer provenance; writing PA3 destroys it. */
 for(int reg=0;reg<6;reg++) {
  imm->dst.num=reg;
  SpirvModule m=usse_spirv_translate(&p,&p.vl,&p.fl,sa,16,units,&nsmp,0,0,0,0);
  assert(m.ok==(reg!=3));
  if(m.ok){assert(m.nldst_sa==1);assert(m.ldst_sa[0]==70);}
  usse_spirv_free(&m);
 }
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-ldst-pointer-') as tmp:
 d=Path(tmp);src=d/'test.c';exe=d/'test';src.write_text(code)
 inc=[root/'runtime'/x for x in ('gfx','core','platform')]+[root/'recompiler',root]
 cmd=[os.environ.get('CC','clang'),'-O2']+[a for p in inc for a in ('-I',str(p))]
 subprocess.run(cmd+[str(src),str(root/'runtime/gfx/usse_spirv.c'),'-lm','-o',str(exe)],check=True)
 subprocess.run([str(exe)],check=True,timeout=10)
print('USSE LDST: adjacent immediate writes and real pointer clobbers passed')
