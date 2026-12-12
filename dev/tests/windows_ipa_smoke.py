"""Build the complete runtime and package it with synthetic data on Windows."""
from pathlib import Path
import json
import os
import plistlib
import struct
import subprocess
import sys
import zipfile

source_root = Path(__file__).resolve().parents[2]
root = Path(os.environ.get('NATIV_TEST_INSTALL', source_root))
folder = source_root / 'build' / 'windows ipa smoke'
folder.mkdir(parents=True, exist_ok=True)
source = folder / 'game.c'
source.write_text('''#include "rt.h"
GuestFn recomp_lookup(uint32_t a) { (void)a; return 0; }
const char *recomp_import_name(uint32_t a) { (void)a; return 0; }
int recomp_is_arm(uint32_t a) { (void)a; return 0; }
''')
# The launcher builds a Windows runtime before IPA export; exercise that target too.
# Its compatibility macros differ from iOS (notably the POSIX sync() shim).
subprocess.run([sys.executable, str(root/'runtime/build.py'), str(source.with_suffix('')),
                str(folder/'game_windows.exe')],
               env=dict(os.environ, TARGET='windows', JOBS='2'), check=True)
assert (folder/'game_windows.exe').read_bytes()[:2] == b'MZ'
env = dict(os.environ, TARGET='ios', JOBS='2')
subprocess.run([sys.executable, str(root/'runtime/build.py'), str(source.with_suffix('')),
                str(folder/'game_ios')], env=env, check=True)
binary = (folder/'game_ios').read_bytes()
magic, cpu, _, kind = struct.unpack_from('<IIII', binary)
assert (magic, cpu, kind) == (0xfeedfacf, 0x100000c, 2)
# The exported runtime advertises phone motion: verify it links the bridge.
assert b'/System/Library/Frameworks/CoreMotion.framework/CoreMotion' in binary
assert b'_ios_motion_init' in binary and b'_ios_motion_poll' in binary
# Exercise the release default, not an opt-in environment variable.
assert b'/System/Library/Frameworks/SwiftUI.framework/SwiftUI' in binary
assert b'_nativ_menu_present' in binary and b'_nativ_ios_menu_sync' in binary
(folder/'game.img').write_bytes(bytes(4096))
app0 = folder/'fs/app0'; app0.mkdir(parents=True, exist_ok=True)
(app0/'synthetic.txt').write_text('Synthetic data. No game or firmware.')
subprocess.run([sys.executable, str(root/'pipeline/ipa.py'), 'game_ios', str(folder), 'game',
                '--name', 'Nativ Windows Export Test', '--title', 'TEST00001', '--out', str(folder)], check=True)
ipa = folder/'Nativ-Windows-Export-Test.ipa'
with zipfile.ZipFile(ipa) as archive:
    assert archive.testzip() is None
    name = 'Payload/Nativ-Windows-Export-Test.app/'
    info = plistlib.loads(archive.read(name+'Info.plist'))
    assert info['UILaunchScreen'] == {} and info['UIFileSharingEnabled']
    assert info.get('NSMotionUsageDescription')
    assert archive.getinfo(name+info['CFBundleExecutable']).external_attr >> 16 & 0o777 == 0o755
    assert archive.read(name+'fs/app0/synthetic.txt').startswith(b'Synthetic data.')
manifest = {'host': sys.platform, 'python': sys.version, 'synthetic': True,
            'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()}
(folder/'build-manifest.json').write_text(json.dumps(manifest, indent=2))
print('PASS: full Windows-hosted iOS runtime compiled, linked and packaged with synthetic data')
