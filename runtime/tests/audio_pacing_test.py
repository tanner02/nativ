#!/usr/bin/env python3
"""Exercise the real port clock against batched hardware pulls and a four-slot ring."""
from pathlib import Path
import os, subprocess, tempfile
root = Path(__file__).resolve().parents[2]
s = (root / 'runtime/gfx/display.c').read_text()
helper = s[s.index('static void audio_wait_host('):s.index('/* sceAudioOutReleasePort(')]
prefix = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <unistd.h>
static uint64_t ticks, port_next[8];
static int read_pos, write_pos, frontier, serial, ring[4];
typedef struct { uint32_t r[4]; } Cpu;
#define A0 (c->r[0])
#define A1 (c->r[1])
#define RET(v) (c->r[0] = (v))
#define G(v) (&ring[((v)-1)/1024])
static uint32_t port_len[8] = {256}, port_ch[8] = {2}, port_freq[8] = {48000};
static int port_dev[8] = {1}, expected, errors;
static uint32_t port_vol[8][2] = {{0x8000,0x8000}};
static int clock_fixed(void) { return 0; }
static void audio_wait_guest(uint32_t i,uint64_t len) {}
static void wav_write(uint32_t i, const void *p) { errors += *(const int *)p != expected; }
static void audio_output(int dev,const void *p,uint32_t bytes);

static uint64_t now_us(void) { return ticks; }
static int sched_block_begin(void) { return 0; }
static void sched_block_end(void) {}
static void mixer(void) {
 while (write_pos != frontier) { ring[write_pos] = serial++; write_pos = (write_pos + 1) % 4; }
}
static int fake_sleep(useconds_t us) { ticks += us; mixer(); return 0; }
#define usleep fake_sleep
static int available; static uint64_t next_pull;
static void audio_output(int dev,const void *p,uint32_t bytes) {
 if (--available == 0) {
  if (ticks < next_pull) fake_sleep((useconds_t)(next_pull - ticks));
  next_pull += 21333; available = 4;
 }
}
'''
suffix = r'''
static int run(int paced) {
 ticks = 1; port_next[0] = 0;
 read_pos = write_pos = serial = 0; frontier = 3; mixer();
 next_pull = 21333; available = 4; errors = 0;
 for (int i = 0; i < 1800; ++i) {
  /* The guest hands the current slot to the output import before it blocks. */
  expected = i;
  if (paced) {
   Cpu c = {{1,1 + read_pos * 1024}}; h_audio_output(&c);
   if (c.r[0] != 256) return -2;
  } else { wav_write(0, &ring[read_pos]); audio_output(1, &ring[read_pos], 1024); }
  read_pos = (read_pos + 1) % 4;
  frontier = (frontier + 1) % 4; /* guest signals its mixer after output returns */
 }
 if (paced && (ticks < 9500000 || ticks > 9700000)) return -1;
 return errors;
}
int main(void) {
 int before = run(0), after = run(1);
 printf("four-slot ring: %d stale blocks without pacing, %d with pacing\n", before, after);
 if (before < 100 || after != 0) return 1;
 /* Independent ports, and a long interruption must not produce an unbounded burst. */
 ticks += 1000000; audio_wait_host(0, 5333);
 uint64_t t = ticks; audio_wait_host(0, 5333);
 if (ticks - t != 5333) return 2;
 audio_wait_host(1, 23219); t = ticks; audio_wait_host(1, 23219);
 if (ticks - t != 23219) return 3;
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-port-clock-') as tmp:
    source = Path(tmp) / 'probe.c'; binary = Path(tmp) / 'probe'
    source.write_text(prefix + helper + suffix)
    subprocess.run([os.environ.get('CC', 'clang'), '-O2', str(source), '-lm', '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, timeout=10)
