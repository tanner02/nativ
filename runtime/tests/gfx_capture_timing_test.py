#!/usr/bin/env python3
"""Exercise the recorder across repeated paused presents and a real drawn frame."""
from pathlib import Path
import os, subprocess, tempfile, struct
root = Path(__file__).resolve().parents[2]
source = (root/'runtime/debug/gfx_capture.c').read_text()
for header in ('rt.h', 'hle.h', 'gfx.h', 'gfx_capture.h'):
    source = source.replace(f'#include "{header}"', '')
prefix = '''#include <stdint.h>
typedef struct { uint32_t data; } GfxTarget;
typedef struct { uint32_t data; } GfxDraw;
static void gfx_sync_to_guest(void) {}
static int guest_mem_ranges(uint32_t *lo, uint32_t *hi, int cap) { return 0; }
#define G(a) ((unsigned char *)(uintptr_t)(a))
'''
suffix = '''
int main(int argc, char **argv) {
 setenv("RECOMP_CAPTURE_DIR", argv[1], 1);
 setenv("RECOMP_CAPTURE_FRAMES", argc > 2 && argv[2][0] == '2' ? "2" : "1", 1);
 setenv("RECOMP_CAPTURE_WAIT_DRAW", "1", 1);
 if (argc > 2 && argv[2][0] != '2') { setenv("RECOMP_CAPTURE", "0", 1); }
 else { gfxcap_request(); }
 gfxcap_present(0, 960, 544, 960, 0);
 if (argc > 2 && argv[2][0] != '2') return !done; /* scripted empty frames must still complete */
 for (int i=0; i<3; ++i) {
  GfxTarget target={0}; gfxcap_scene(&target);
  gfxcap_end_scene(); gfxcap_present(0,960,544,960,0);
  if (done) return 1;
 }
 GfxTarget target={0}; GfxDraw draw={123};
 gfxcap_scene(&target); gfxcap_draw(&draw); gfxcap_end_scene();
 gfxcap_present(0,960,544,960,0);
 if (argc > 2 && argv[2][0] == '2') {
  if (done) return 2;
  gfxcap_present(0,960,544,960,0); /* another blank present must not consume frame two */
  if (done) return 3;
  gfxcap_scene(&target); gfxcap_draw(&draw); gfxcap_end_scene();
  gfxcap_present(0,960,544,960,0);
 }
 return !done;
}
'''
with tempfile.TemporaryDirectory(prefix='nativ-capture-timing-') as tmp:
    d=Path(tmp); c=d/'test.c'; exe=d/'test'; c.write_text(prefix+source+suffix)
    subprocess.run([os.environ.get('CC','clang'),'-O2',str(c),'-lz','-o',str(exe)],check=True)
    for mode in ('manual', '2', 'scripted'):
        scripted=mode=='scripted'; expected_frames=2 if mode=='2' else 1
        output=d/mode; output.mkdir()
        subprocess.run([str(exe),str(output)]+([mode] if mode!='manual' else []),check=True,timeout=10)
        files=list(output.glob('*.vfc')); assert len(files)==1
        data=files[0].read_bytes(); assert data[:8]==b'VFCP\x01\0\0\0'
        tags=[]; offset=8
        while offset<len(data):
            tag=data[offset:offset+4]; size=struct.unpack_from('<I',data,offset+4)[0]
            tags.append(tag); offset+=8+size
        assert tags.count(b'PRES')==expected_frames and tags[-1]==b'DONE', tags
        assert tags.count(b'DRW2')==(0 if scripted else expected_frames), tags
print('Graphics capture: manual capture waits for draws; scripted empty frames preserved')
