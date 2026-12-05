#!/usr/bin/env python3
"""Exercise actual NGS racks, routing and bus mixing across repeated car changes."""
from pathlib import Path
import subprocess,tempfile,os
root=Path(__file__).resolve().parents[2]
code=r'''
#include "ngs.c"
#include <assert.h>
uint8_t *recomp_mem;
static uint32_t heap_at=0x10000;
uint32_t guest_alloc(uint32_t n,uint32_t align){heap_at=(heap_at+align-1)&~(align-1);uint32_t p=heap_at;heap_at+=n;assert(heap_at<64*1024*1024);return p;}
void Atrac9ReleaseHandle(void *p){free(p);}
static uint32_t rack(int kind,int count,int success){
 uint32_t def=gobj(16),desc=gobj(24),out=gobj(4);WR32(def,kind);WR32(desc,def);WR32(desc+4,count);WR32(desc+8,2);WR32(desc+20,0xcafe1234);
 Cpu c={0};c.r[0]=1;c.r[2]=desc;c.r[3]=out;h_rack_init(&c);
 assert((c.r[0]==0)==success);if(!success)assert(!RD32(out));return RD32(out);
}
static Voice *at(uint32_t r,int i){return voice_of(RD32(r+8+4*i));}
static void release(uint32_t r,uint32_t cb){Cpu c={0};c.r[0]=r;c.r[1]=cb;h_rack_release(&c);assert(!c.r[0]);}
static void patch(Voice *a,Voice *b){assert(npatches<1024);Patch *p=&patches[npatches++];memset(p,0,sizeof *p);p->active=1;p->src=a->handle;p->dst=b->handle;p->vol[0][0]=p->vol[1][1]=1;}
static void clear_acc(void){for(int i=0;i<nvoices;i++)if(voices[i].acc)memset(voices[i].acc,0,2*4096*sizeof(float));}
int main(void){
 recomp_mem=calloc(1,64*1024*1024);
 /* A reverse-ordered chain beyond the old 64-bus cutoff: gain must stay unity. */
 uint32_t m=rack(DEF_MASTER,1,1),chain=rack(DEF_MIXER,128,1);Voice *master=at(m,0);
 patch(at(chain,0),master);for(int i=1;i<128;i++)patch(at(chain,i),at(chain,i-1));
 at(chain,127)->acc[0]=.25f;at(chain,127)->acc[1]=-.125f;mix_buses(1);
 assert(master->acc[0]==.25f&&master->acc[1]==-.125f);
 clear_acc();at(chain,80)->paused=1;at(chain,127)->acc[0]=.25f;mix_buses(1);assert(master->acc[0]==0);
 at(chain,80)->paused=0;
 /* Rack destruction removes every incoming/outgoing patch and stale callbacks. */
 uint32_t stale=at(chain,0)->handle,params=at(chain,0)->params[0];
 due[ndue++]=(Due){1,stale,chain,0,0,0,0,0};release(chain,0);
 assert(!voice_of(stale)&&!voice_of(0)&&ndue==0);for(int i=0;i<npatches;i++)assert(!patches[i].active);
 uint32_t reuse=rack(DEF_MIXER,1,1);assert(at(reuse,0)->handle!=stale&&at(reuse,0)->params[0]==params);release(reuse,0);
 /* More than 512 cumulative voice creations must reuse released slots and keep mixing. */
 for(int turn=0;turn<100;turn++){
  uint32_t car=rack(DEF_MIXER,12,1);npatches=0;patch(at(car,0),master);for(int i=1;i<12;i++)patch(at(car,i),at(car,i-1));
  clear_acc();at(car,11)->acc[0]=.25f;mix_buses(1);assert(master->acc[0]==.25f);release(car,0);assert(nvoices==1);
 }
 /* Asynchronous release completes at the next update, with the rack's user data. */
 uint32_t async=rack(DEF_MIXER,1,1);stale=at(async,0)->handle;release(async,0x12345678);
 assert(voice_of(stale)&&nrack_releases==1&&ndue==0);release_pending_racks();
 assert(!voice_of(stale)&&nrack_releases==0&&ndue==1);assert(due[0].fn==0x12345678&&due[0].voice==0&&due[0].rack==async&&due[0].ud==0xcafe1234);ndue=0;

 /* A released patch handle must never change or remove the next car's route. */
 npatches=0;
 uint32_t car=rack(DEF_MIXER,1,1),setup=gobj(20),out=gobj(4),matrix=gobj(16);
 WR32(setup,at(car,0)->handle);WR32(setup+12,master->handle);
 Cpu pc={0};pc.r[0]=setup;pc.r[1]=out;h_patch_create(&pc);assert(!pc.r[0]);uint32_t oldpatch=RD32(out);
 release(car,0);assert(!patch_of(oldpatch));
 car=rack(DEF_MIXER,1,1);WR32(setup,at(car,0)->handle);
 pc=(Cpu){0};pc.r[0]=setup;pc.r[1]=out;h_patch_create(&pc);assert(!pc.r[0]);uint32_t freshpatch=RD32(out);
 assert(freshpatch!=oldpatch&&npatches==1);Patch *fresh=patch_of(freshpatch);assert(fresh&&fresh->vol[0][0]==1);
 pc=(Cpu){0};pc.r[0]=oldpatch;pc.r[1]=matrix;h_patch_volumes(&pc);assert(pc.r[0]!=0&&fresh->vol[0][0]==1);
 pc=(Cpu){0};pc.r[0]=oldpatch;h_patch_remove(&pc);assert(pc.r[0]!=0&&patch_of(freshpatch)==fresh);
 pc=(Cpu){0};pc.r[0]=oldpatch;h_patch_info(&pc);assert(pc.r[0]!=0);
 pc=(Cpu){0};pc.r[0]=at(car,0)->handle;pc.r[3]=out;h_voice_output_patch(&pc);assert(!pc.r[0]&&RD32(out)==freshpatch);
 clear_acc();at(car,0)->acc[0]=.25f;mix_buses(1);assert(master->acc[0]==.25f);
 pc=(Cpu){0};pc.r[0]=freshpatch;h_patch_remove(&pc);assert(!pc.r[0]&&!patch_of(freshpatch));
 release(car,0);
 release(m,0);assert(nvoices==0);
 /* Capacity failure returns an error, never a successful rack with missing voices. */
 uint32_t full=rack(DEF_MIXER,512,1);rack(DEF_MIXER,1,0);assert(nvoices==512);release(full,0);assert(nvoices==0);
 free(recomp_mem);return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-ngs-lifetime-') as tmp:
 d=Path(tmp);src=d/'test.c';exe=d/'test';src.write_text(code)
 inc=[root/'runtime'/x for x in ('audio','core','gfx','platform')]+[root/'recompiler',root]
 cmd=[os.environ.get('CC','clang'),'-O2','-ffunction-sections','-fdata-sections']+[a for p in inc for a in ('-I',str(p))]
 import sys
 cmd+=['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-Wl,--gc-sections']
 subprocess.run(cmd+[str(src),'-lm','-lpthread','-o',str(exe)],check=True)
 subprocess.run([str(exe)],check=True,timeout=20,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
print('NGS: 128-bus unity gain, paused-bus silence, 100 car-rack replacements, stale voice/patch handles rejected, deferred release and capacity errors passed')
