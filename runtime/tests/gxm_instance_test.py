#!/usr/bin/env python3
"""Exercise the draw observers' index-wrap and per-instance stream lowering."""
from pathlib import Path
import subprocess,tempfile,os
root=Path(__file__).resolve().parents[2]
s=(root/'runtime/gfx/gxm_sony.c').read_text()
handlers=s[s.index('static void o_draw(Cpu *c)'):s.index('/* sceGxmDrawPrecomputed')]
code=r'''
#include "gfx.h"
#include <assert.h>
#include <string.h>
#include <stdio.h>
typedef struct {uint32_t r[16];} Cpu;
static uint32_t args[2], calls;
#define A0 (c->r[0])
#define A1 (c->r[1])
#define A2 (c->r[2])
#define A3 (c->r[3])
#define STK(i) args[i]
static void streams_of(uint32_t cx,uint32_t *s){for(int i=0;i<16;i++)s[i]=0x1000+i*0x1000;}
static void draw(uint32_t cx,const uint32_t *s,uint32_t prim,uint32_t format,uint32_t indices,uint32_t count,uint32_t instance){
 assert(cx==1 && prim==0 && format==0 && indices==0x100);
 assert(instance==calls && count==args[1]);
 /* One vertex stream plus both 16- and 32-bit instance-indexed streams. */
 GfxDraw d={0};d.nstream=3;d.stride[0]=20;d.stride[1]=48;d.stride[2]=60;
 memcpy(d.stream,s,sizeof d.stream);uint16_t source[16]={1,2,3};
 gfx_instance_streams(&d,source,instance);
 assert(d.instance_id==instance && d.stream[0]==0x1000 && d.stride[0]==20);
 assert(d.stream[1]==0x2000+48*instance && d.stride[1]==0);
 assert(d.stream[2]==0x3000+60*instance && d.stride[2]==0);
 const uint16_t ix[6]={0,1,2,2,3,0};
 for(uint32_t k=0;k<count;k++)assert(ix[k]<4); /* only the reused six-index buffer */
 calls++;
}
'''+handlers+r'''
int main(void){
 Cpu c={{1,0,0,0x100}};
 args[0]=18;args[1]=6;o_draw_instanced(&c);assert(calls==3);
 calls=0;args[0]=19;o_draw_instanced(&c);assert(calls==3);
 calls=0;args[1]=0;o_draw_instanced(&c);assert(calls==0);
 args[0]=5;args[1]=6;o_draw_instanced(&c);assert(calls==0);
 args[0]=args[1]=6;o_draw(&c);assert(calls==1);
 puts("GXM instancing: index reuse, record selection, ordinary draws and zero wrap passed");
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-instance-') as tmp:
 p=Path(tmp)/'test.c';b=Path(tmp)/'test';p.write_text(code)
 subprocess.run([os.environ.get('CC','clang'),'-O2','-Wall','-I',str(root/'runtime/gfx'),str(p),'-o',str(b)],check=True)
 subprocess.run([str(b)],check=True,timeout=10)
