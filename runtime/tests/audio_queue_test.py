#!/usr/bin/env python3
"""Exercise window.c's actual audio path with deterministic batched device reads.

Two 1024-frame pulls arrive together every 43 ms, with 256-frame producer
buffers. Padding the queue back to the A/V target each call inserts about four
seconds of silence per ten seconds. Require startup padding only and near-real
sample production. No game files, audio device, or wall-clock sleeps are used.
"""
from pathlib import Path
import os, shlex, subprocess, sys, tempfile
root=Path(__file__).resolve().parents[2]
s=(root/'runtime/ui/window.c').read_text(); s=s[s.index('static SDL_AudioStream *streams[8]'):s.index('/* frame generation (runtime/gfx/framegen)')]
prefix='''#include <SDL3/SDL.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int active=1;
int settings_int(const char *k,int d){return d;}
double settings_float(const char *k,double d){return d;}
static int paused;
int overlay_game_paused(void){return paused;}
int sched_block_begin(void){return 0;}
void sched_block_end(void){}
float display_frame_period_ms(void){return 1000;}
void metrics_set_audio(uint32_t q,uint32_t p,uint32_t u){}
static int queued, zero_bytes, real_bytes, ticks, nextpull=21;
static uint64_t now_us(void){return (uint64_t)ticks*1000;}
int SDL_GetAudioStreamQueued(SDL_AudioStream *s){return queued;}
bool SDL_PutAudioStreamData(SDL_AudioStream *s,const void *p,int n){
 if(*(const unsigned char*)p==0)zero_bytes+=n;else real_bytes+=n;
 queued+=n;return true;
}
bool SDL_ClearAudioStream(SDL_AudioStream *s){queued=0;return true;}
bool SDL_SetAudioStreamGain(SDL_AudioStream *s,float v){return true;}
void SDL_Delay(Uint32 ms){
 paused=0;ticks+=ms;
 while(ticks>=nextpull){queued-=8192;if(queued<0)queued=0;nextpull+=43;}
}
'''
suffix='''
int main(void){
 static unsigned char pcm[1024];memset(pcm,1,sizeof pcm);
 streams[0]=(void*)1;nstreams=1;afreq[0]=48000;achan[0]=2;adev_frames[0]=1024;
 for(int i=0;ticks<10000 && i<10000;i++)audio_output(1,pcm,sizeof pcm);
 if(ticks<10000)return 1;
 printf("time=%d real=%d silence=%d expected=%d\\n",ticks,real_bytes,zero_bytes,48000*4*10);
 if(zero_bytes != 57600 || real_bytes < 1880000 || real_bytes > 1960000)return 1;
 /* A device-rate buffer must be expressed in input-rate bytes. */
 afreq[0]=24000;adev_freq[0]=48000;av_applied[0]=300;queued=300*24*4+2048;
 int before=ticks;audio_output(1,pcm,sizeof pcm);
 if(ticks==before){fprintf(stderr,"device/input frame conversion did not pace\\n");return 1;}
 /* Pausing clears the queue, so resume must prime the A/V delay once again. */
 paused=1;audio_output(1,pcm,sizeof pcm);
 if(queued || av_applied[0] != -1)return 1;
 afreq[0]=48000;int zeros=zero_bytes;audio_output(1,pcm,sizeof pcm);
 if(zero_bytes-zeros != 57600)return 1;
 return 0;
}
'''
# No SDL library or device is used. Dead stripping drops the unused open/close paths.
# Supply SDL_CFLAGS when SDL3 is not installed through pkg-config.
flags=shlex.split(os.environ.get("SDL_CFLAGS", ""))
if not flags:
    flags=subprocess.check_output(["pkg-config", "--cflags", "sdl3"],text=True).split()
link=["-Wl,-dead_strip"] if sys.platform == "darwin" else ["-Wl,--gc-sections"]
with tempfile.TemporaryDirectory(prefix="nativ-audio-test-") as temp:
    source=Path(temp)/"probe.c"
    binary=Path(temp)/"probe"
    source.write_text(prefix+s+suffix)
    subprocess.run([os.environ.get("CC", "clang"),"-O1","-ffunction-sections",str(source),*flags,*link,"-o",str(binary)],check=True)
    subprocess.run([str(binary)],check=True,timeout=10,env={k:v for k,v in os.environ.items() if not k.startswith("RECOMP_")})
