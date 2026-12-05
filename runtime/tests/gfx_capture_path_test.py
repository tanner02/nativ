#!/usr/bin/env python3
"""Exercise the actual capture opener from a read-only app working directory."""
from pathlib import Path
import subprocess,tempfile,os
root=Path(__file__).resolve().parents[2]
s=(root/'runtime/debug/gfx_capture.c').read_text();s=s[s.index('static void begin_if_needed(void) {'):s.index('void gfxcap_scene(')]
prefix='''#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <unistd.h>
static FILE *out; static long want=42; static int requested=1,done;
static void gfx_sync_to_guest(void){}
'''
suffix='''
int main(int argc,char **argv){
 setenv("RECOMP_CAPTURE_DIR",argv[1],1); setenv("RECOMP_CAPTURE_FILE",argv[2],1);
 begin_if_needed(); if(!out||done)return 1; fclose(out); out=0;
 requested=0;begin_if_needed();if(!out||done)return 2;fclose(out);return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-capture-path-') as tmp:
 d=Path(tmp);bundle=d/'bundle';docs=d/'Documents';bundle.mkdir();docs.mkdir();bundle.chmod(0o555)
 p=d/'test.c';b=d/'test';p.write_text(prefix+s+suffix)
 try:
  subprocess.run([os.environ.get('CC','clang'),'-O2',str(p),'-o',str(b)],check=True)
  explicit=docs/'explicit.vfc';subprocess.run([str(b),str(docs),str(explicit)],cwd=bundle,check=True,timeout=10)
  for f in [docs/'frame_42.vfc',explicit]:assert f.read_bytes()==b'VFCP\x01\0\0\0',f
  assert not list(bundle.iterdir())
 finally:bundle.chmod(0o755)
print('Graphics capture: menu output uses writable directory; explicit scripted path preserved')
