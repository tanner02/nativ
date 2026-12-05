#!/usr/bin/env python3
"""Check real GPU transfer routing, depth ownership, sample mapping and capture sync.

SDL calls are stubbed; hardware rendering is validated separately on the phone.
"""
from pathlib import Path
import subprocess,tempfile,os
root=Path(__file__).resolve().parents[2]
s=(root/'runtime/gfx/gfx_gpu.c').read_text();s=s[s.index('static int depth_transfer_publish('):s.index('int gfx_gpu_transfer_downscale(')]
prefix=r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef int SDL_GPUTextureFormat; typedef void SDL_GPUCommandBuffer; typedef void SDL_GPURenderPass;
typedef struct {uint32_t key,w,h,ds_stride,fmt;uint8_t type,sx,sy,msx,msy;void *tex,*stored;int gpu_newer,stored_ok;uint64_t gen,zgen,pre_hash;} DepthEntry;
typedef struct {uint32_t data,format,width,height,stride,type;int depth;uint32_t ds_data,ds_stride,ds_format;int ds_force_store;} GfxTarget;
typedef struct {uint32_t addr,width,height;void *color;int sx,sy,kind,cpu_dirty,gpu_dirty;uint64_t gen,prev_drawn_frame,drawn_frame,used;} TargetEntry;
typedef struct {uint32_t off_bytes,tex_stride,tgt_stride,tex_bpp,tgt_bpp,mode,tgt_w,tgt_h,swz[4],scale,scale_y,ms_x,ms_y,vfmt;} ViewU;
#define MAXDEPTHG 2
static DepthEntry depthsg[MAXDEPTHG];static TargetEntry dest,*scene_entry;static int scene_open,capturing,downloads,readbacks,submits,flushes;
static uint64_t write_clock,gpu_frame_no=1,target_clock;static const char *sync_why;
static ViewU seen;static void *seen_src;static GfxTarget target;
static void *gpu(void){return (void*)1;}
static TargetEntry *get_target(const GfxTarget *t){target=*t;dest.addr=t->data;dest.width=t->width;dest.height=t->height;dest.sx=depthsg[0].sx;dest.sy=depthsg[0].sy;dest.color=(void*)3;return &dest;}
static SDL_GPUTextureFormat kind_format(int k){return k;}
static void *view_pipeline_general(int d,int f){return (void*)1;}
static void batch_flush(const char*s){flushes++;}
static void *SDL_AcquireGPUCommandBuffer(void*g){return (void*)1;}
static void view_pass(void*c,void*d,void*s,int depth,const ViewU*u){seen=*u;seen_src=s;}
static void SDL_SubmitGPUCommandBuffer(void*c){submits++;}
static void box_all(TargetEntry*d){}
static int gfxcap_active(void){return capturing;}
static void target_download_to_guest(TargetEntry*d){downloads++;}
static void readback_enqueue(TargetEntry*d){readbacks++;}
typedef struct {void *texture;int load_op,store_op,stencil_load_op,stencil_store_op,clear_stencil;} SDL_GPUDepthStencilTargetInfo;
typedef struct {void *texture,*sampler;} SDL_GPUTextureSamplerBinding;
#define SDL_GPU_LOADOP_DONT_CARE 0
#define SDL_GPU_LOADOP_CLEAR 1
#define SDL_GPU_STOREOP_STORE 0
static void *preload_pipeline(int bit){return (void*)1;}
static void *nearest_sampler(void){return (void*)1;}
static DepthEntry *depth_entry_for(const GfxTarget*t,int sx,int sy,int*fresh){
 DepthEntry *e=&depthsg[1];e->key=t->ds_data;e->w=t->width;e->h=t->height;e->ds_stride=t->ds_stride;e->fmt=t->ds_format;e->tex=(void*)4;e->sx=sx;e->sy=sy;e->msx=e->msy=1;return e;
}
static void *SDL_BeginGPURenderPass(void*c,void*a,int n,const SDL_GPUDepthStencilTargetInfo*d){return (void*)1;}
static void SDL_BindGPUGraphicsPipeline(void*r,void*p){}
static void SDL_BindGPUFragmentSamplers(void*r,int first,const SDL_GPUTextureSamplerBinding*b,int n){}
static void SDL_DrawGPUPrimitives(void*r,int a,int b,int c,int d){}
static void SDL_EndGPURenderPass(void*r){}
'''
suffix=r'''
int main(void){
 depthsg[0]=(DepthEntry){.key=0x100000,.w=640,.h=368,.ds_stride=1280,.fmt=0x02444000,.sx=1,.sy=1,.msx=2,.msy=2,.tex=(void*)1,.stored=(void*)2,.gpu_newer=1,.stored_ok=1,.gen=4};
 if(!gfx_gpu_transfer_depth_copy(0x100000,640,368,5120,0x400000,1280))return 1;
 if(seen_src!=(void*)2||seen.tex_stride!=1280||seen.tgt_stride!=1280||seen.tex_bpp!=4||seen.tgt_bpp!=2||seen.mode!=1||seen.ms_x!=2||seen.ms_y!=2)return 2;
 if(target.format!=0x40800000||target.width!=640||target.height!=368||!dest.gpu_dirty||dest.cpu_dirty||submits!=2||flushes!=1||readbacks!=0||downloads!=0)return 3;
 /* Existing depth-view shader's address expression must select native pixel (x,y). */
 for(uint32_t y=0;y<368;y++)for(uint32_t x=0;x<640;x++){
  uint32_t b=seen.off_bytes+(y*seen.tex_stride+x)*seen.tex_bpp,pix=b/seen.tgt_bpp;
  if((pix%seen.tgt_stride)/seen.ms_x!=x||(pix/seen.tgt_stride)/seen.ms_y!=y)return 4;
 }
 depthsg[1]=(DepthEntry){.key=0x400000,.w=640,.h=368,.ds_stride=640,.fmt=0x02444000,.tex=(void*)4,.gpu_newer=1,.stored_ok=1};
 capturing=1;
 if(!gfx_gpu_transfer_depth_copy(0x100000,640,368,5120,0x400000,1280)||downloads!=1||readbacks!=0)return 5;
 if(!depthsg[1].gpu_newer||depthsg[1].stored_ok||depthsg[1].gen!=dest.gen)return 11;
 depthsg[0].gpu_newer=0;
 if(gfx_gpu_transfer_depth_copy(0x100000,640,368,5120,0x400000,1280))return 6;
 depthsg[0].gpu_newer=1;
 if(gfx_gpu_transfer_depth_copy(0x100000,640,369,5120,0x400000,1280))return 7;
 if(gfx_gpu_transfer_depth_copy(0x100000,640,368,5120,0x100100,1280))return 8;
 if(gfx_gpu_transfer_depth_copy(0x100000,640,368,5120,0x400000,1296))return 9;
 depthsg[0].type=1;
 if(gfx_gpu_transfer_depth_copy(0x100000,640,368,5120,0x400000,1280))return 10;
 puts("GPU depth transfer: ownership, 2x2 sample mapping, exact bounds and capture sync passed");return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-depth-transfer-') as tmp:
 p=Path(tmp)/'test.c';b=Path(tmp)/'test';p.write_text(prefix+s+suffix)
 subprocess.run([os.environ.get('CC','clang'),'-O2',str(p),'-o',str(b)],check=True)
 subprocess.run([str(b)],check=True,timeout=10)
