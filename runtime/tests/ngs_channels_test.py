#!/usr/bin/env python3
"""Exercise rack channel counts with the real NGS handlers and NFS's leaked row."""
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
void Atrac9ReleaseHandle(void *p){free(p);}
static uint32_t rack(int kind,int channels,int ok){
 uint32_t def=gobj(16),desc=gobj(24),out=gobj(4);WR32(def,kind);WR32(desc,def);WR32(desc+4,1);WR32(desc+8,channels);
 Cpu c={0};c.r[0]=1;c.r[2]=desc;c.r[3]=out;h_rack_init(&c);assert((c.r[0]==0)==ok);if(!ok)assert(!RD32(out));return RD32(out);
}
static Voice *at(uint32_t r){return voice_of(RD32(r+8));}
static Patch *patch(Voice *a,Voice *b,float aa,float ab,float ba,float bb){
 uint32_t setup=gobj(20),out=gobj(4),mat=gobj(16);WR32(setup,a->handle);WR32(setup+12,b->handle);
 Cpu c={0};c.r[0]=setup;c.r[1]=out;h_patch_create(&c);assert(!c.r[0]);uint32_t h=RD32(out);
 float matrix[4]={aa,ab,ba,bb};memcpy(G(mat),matrix,sizeof matrix);c=(Cpu){0};c.r[0]=h;c.r[1]=mat;h_patch_volumes(&c);assert(!c.r[0]);return patch_of(h);
}
static void clear(void){for(int i=0;i<nvoices;i++)if(voices[i].acc)memset(voices[i].acc,0,2*4096*sizeof(float));}
static void near(float a,float b){assert(isfinite(a)&&fabsf(a-b)<1e-7f);}
int main(void){
 recomp_mem=calloc(1,64*1024*1024);
 uint32_t m=rack(DEF_MASTER,2,1),mono=rack(DEF_SIMPLE_AT9,1,1),stereo=rack(DEF_SIMPLE_AT9,2,1),bus=rack(DEF_MIXER,1,1),mm=rack(DEF_MASTER,1,1);
 Voice *master=at(m),*mv=at(mono),*sv=at(stereo),*mb=at(bus);
 assert(mv->channels==1&&sv->channels==2);
 /* Captured NFS mono-voice matrix: the unused right row remains at unity. */
 Patch *p=patch(mv,master,.0002901f,.0004529f,0,1);float in[4]={.5f,.5f,-.25f,-.25f};
 route(mv,in,2);near(master->acc[0],.5f*.0002901f);near(master->acc[1],.5f*.0004529f);near(master->acc[3],-.25f*.0004529f);
 /* Muting the one real channel must mute both output speakers completely. */
 clear();p->vol[0][0]=p->vol[0][1]=0;route(mv,in,2);for(int i=0;i<4;i++)near(master->acc[i],0);
 /* No use of an absent channel, even if scratch/matrix padding contains NaN. */
 clear();p->vol[1][0]=p->vol[1][1]=NAN;in[1]=in[3]=NAN;route(mv,in,2);for(int i=0;i<4;i++)near(master->acc[i],0);
 p->active=0;
 /* Actual stereo routing retains both channels and the cross-channel terms. */
 p=patch(sv,master,.1f,.2f,.3f,.4f);float two[2]={.25f,-.125f};clear();route(sv,two,1);near(master->acc[0],-.0125f);near(master->acc[1],0);p->active=0;
 /* A mono destination has no right accumulator to forward down its bus chain. */
 p=patch(sv,mb,.5f,1,.25f,1);Patch *q=patch(mb,master,.5f,.75f,0,1);two[0]=.25f;two[1]=.5f;
 clear();route(sv,two,1);near(mb->acc[0],.25f);near(mb->acc[1],0);mix_buses(1);near(master->acc[0],.125f);near(master->acc[1],.1875f);
 /* PatchGetInfo exposes the actual counts, not a hard-coded stereo pair. */
 uint32_t info=gobj(24);Cpu c={0};c.r[0]=p->handle;c.r[1]=info;h_patch_info(&c);assert(!c.r[0]&&RD32(info)==2&&RD32(info+4)==1);
 c=(Cpu){0};c.r[0]=q->handle;c.r[1]=info;h_patch_info(&c);assert(!c.r[0]&&RD32(info)==1&&RD32(info+4)==2);
 /* Mono master readback packs real samples, not interleaved scratch padding. */
 Voice *mono_master=at(mm);mono_master->mix[0]=100;mono_master->mix[1]=999;mono_master->mix[2]=-200;mono_master->mix[3]=999;
 uint32_t output=gobj(8);WR32(output+4,0xcafef00d);c=(Cpu){0};c.r[0]=mono_master->handle;c.r[2]=output;c.r[3]=4;h_voice_state(&c);
 assert((int16_t)RD16(output)==100&&(int16_t)RD16(output+2)==-200&&RD32(output+4)==0xcafef00d);
 /* Reusing a mono slot for a stereo rack restores its channel count. */
 uint32_t old=mv->handle;c=(Cpu){0};c.r[0]=mono;h_rack_release(&c);assert(!c.r[0]);uint32_t replacement=rack(DEF_SIMPLE_AT9,2,1);assert(at(replacement)->channels==2&&at(replacement)->handle!=old);
 int before=nvoices;rack(DEF_MIXER,0,0);rack(DEF_MIXER,3,0);assert(nvoices==before);
 free(recomp_mem);return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-ngs-channels-') as tmp:
 d=Path(tmp);src=d/'test.c';exe=d/'test';src.write_text(code)
 inc=[root/'runtime'/x for x in ('audio','core','gfx','platform')]+[root/'recompiler',root]
 cmd=[os.environ.get('CC','clang'),'-O2','-ffunction-sections','-fdata-sections']+[a for p in inc for a in ('-I',str(p))]
 cmd+=['-Wl,-dead_strip'] if sys.platform=='darwin' else ['-Wl,--gc-sections']
 subprocess.run(cmd+[str(src),'-lm','-lpthread','-o',str(exe)],check=True)
 subprocess.run([str(exe)],check=True,timeout=20,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
print('NGS: captured mono pan matrix, muted mono silence, unused NaN row, stereo crossfeed, mono bus chain, patch channel counts, mono readback and rack reuse passed')
