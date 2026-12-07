#!/usr/bin/env python3
"""Exercise the actual compatibility hooks with both callback orderings."""
import pathlib, subprocess, tempfile
root = pathlib.Path(__file__).resolve().parents[2]
source = r'''
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include "rt.h"
uint8_t *recomp_mem;
static GuestFn guest_lookup(uint32_t);
#include "game_compat.h"
static int emissions, deliveries, original_calls, listener_ready, enter_during_completion;
static Cpu call(unsigned kind, uint32_t object, uint32_t argument) {
 Cpu c={0}; c.r[0]=object; c.r[1]=argument; c.r[13]=0x100000; c.r[3]=0x12345678;
 assert(game_compat_call(&c,WRC_HOOK_BASE+8*kind+1)); return c;
}
static void deliver(void) { call(3,0x6000,0x7000); }
static void original(Cpu *c) { original_calls++; c->r[0]=0xabc; }
static void completion(Cpu *c) {
 original(c); if(listener_ready)deliver();
 if(enter_during_completion){enter_during_completion=0;call(2,0x5000,0);}
}
static void enter(Cpu *c) { original(c); listener_ready=1; }
static void delivery(Cpu *c) { original(c); deliveries++; }
static void emit(Cpu *c) { assert(c->r[1]==0x824cc0bc); emissions++; deliver(); c->r[3]=0; }
static GuestFn guest_lookup(uint32_t a) {
 if(a==wrc_functions[0])return original;
 if(a==wrc_functions[1])return completion;
 if(a==wrc_functions[2])return enter;
 if(a==wrc_functions[3])return delivery;
 if(a==0x818ff6c4)return emit;
 return 0;
}
static void reset(void) {
 memset(&wrc_menu,0,sizeof wrc_menu); emissions=deliveries=original_calls=listener_ready=enter_during_completion=0;
 WR32(0x1000+0x64,0x2000); WR32(0x2008,0x8b08870a); WR32(0x200c,0xd15e737b);
 WR32(0x3004,0x1000); WR32(0x4000,0x789c1fc2); WR32(0x4004,0x49e3ea85);
 WR32(0x5000+0x18,0x1000); WR32(0x5000+0x70,1); WR32(0x5000+0x78,0x7000);
 WR32(0x601c,0x5000); WR32(0x7000,0x997bd4a1); WR32(0x7004,0x284cfcee);
}
int main(void) {
 recomp_mem=mmap(0,1ull<<32,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0); assert(recomp_mem!=MAP_FAILED);
 for(int i=0;i<4;i++)WR32(wrc_slots[i],wrc_functions[i]|1);
 setenv("RECOMP_TITLE","OTHER",1);game_compat_install();assert(!wrc_hooks);
 setenv("RECOMP_TITLE","PCSE00411",1);WR32(wrc_slots[2],0);game_compat_install();assert(!wrc_hooks);
 WR32(wrc_slots[2],wrc_functions[2]|1);game_compat_install();assert(wrc_hooks);
 for(int i=0;i<4;i++)assert(RD32(wrc_slots[i])==(WRC_HOOK_BASE+8*i+1));
 reset();call(0,0x3000,0);call(1,0x8000,0x4000);assert(!emissions&&!deliveries);
 Cpu result=call(2,0x5000,0);assert(emissions==1&&deliveries==1&&result.r[0]==0xabc&&result.r[3]==0x12345678);
 call(2,0x5000,0);assert(emissions==1); /* repeated registration cannot replay twice */
 reset();call(0,0x3000,0);call(2,0x5000,0);call(1,0x8000,0x4000);assert(!emissions&&deliveries==1);
 reset();call(0,0x3000,0);enter_during_completion=1;call(1,0x8000,0x4000);assert(emissions==1&&deliveries==1);
 reset();call(1,0x8000,0x4000);call(2,0x5000,0);assert(!emissions); /* outside BackToMain */
 reset();call(0,0x3000,0);call(1,0x8000,0x4000);WR32(0x1064,0x2100);call(2,0x5000,0);assert(!emissions); /* cancelled */
 reset();call(0,0x3000,0);call(1,0x8000,0x4000);WR32(0x5018,0x9000);call(2,0x5000,0);assert(!emissions); /* another VM */
 WR32(0x5018,0x1000);call(2,0x5000,0);assert(emissions==1);
 reset();call(0,0x3000,0);call(1,0x8000,0x4000);deliver();call(2,0x5000,0);assert(!emissions&&deliveries==1); /* delivery during registration */
 for(int i=0;i<4;i++){reset();call(0,0x3000,0);call(1,0x8000,0x4000);call(2,0x5000,0);assert(emissions==1);}
 listener_ready=0;call(0,0x3000,0);call(1,0x8000,0x4000);call(2,0x5000,0);assert(emissions==2&&deliveries==2);
 puts("WRC4 handoff: early/late completion, one delivery, cancellation, VM isolation, register preservation and build guards passed");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    c=pathlib.Path(tmp)/'test.c'; exe=pathlib.Path(tmp)/'test'; c.write_text(source)
    subprocess.run(['cc','-O2','-pthread','-I'+str(root/'runtime/core'),'-I'+str(root/'recompiler'),str(c),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
