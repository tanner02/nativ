"""Package the source changes and precompiled iOS menu for a Windows export test."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('bundle',type=Path)
parser.add_argument('output',type=Path)
args=parser.parse_args()
repo=Path(__file__).resolve().parents[4]
manifest=json.loads((args.bundle/'manifest.json').read_text())
if manifest.get('abi')!=2 or manifest.get('architecture')!='arm64' or manifest.get('platform')!='iphoneos':parser.error('expected an ABI-2 arm64 iPhoneOS bundle')
for name,digest in manifest['sha256'].items():
    p=(args.bundle/name).resolve()
    if not p.is_relative_to(args.bundle.resolve()) or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:parser.error('bundle integrity check failed')
files=['runtime/input/motion.c','runtime/gfx/display.c','runtime/build.py','runtime/swiftui_menu.py','runtime/ui/overlay.cpp','runtime/ui/overlay.h','runtime/ui/window.c']
folder=repo/'runtime/platform/ios/menu'
files += [str(p.relative_to(repo)) for p in folder.glob('*.h')]
files += ['runtime/platform/ios/menu/ios_menu.m','runtime/platform/ios/menu/NativMenu.swift','runtime/platform/ios/menu/README.md']
cmd='''@echo off
setlocal
set "RECOMP_SWIFTUI_MENU=1"
set "ATIV_SWIFTUI_MENU=%~dp0ios-menu"
if exist "%~dp0nativ.exe" (
  start "" "%~dp0nativ.exe"
  exit /b 0
)
if exist "%~dp0Project Nativ.exe" (
  start "" "%~dp0Project Nativ.exe"
  exit /b 0
)
echo Place this patch beside nativ.exe in a copy of your Windows Nativ folder.
pause
exit /b 1
'''
readme='''Windows SwiftUI settings test

1. Copy your Windows Nativ installation, then extract this ZIP into that copy.
2. Close Nativ and run Start Nativ with SwiftUI menu.cmd from the copy.
3. Export an IPA as usual using your configured iPhoneOS SDK (26.2 or newer).
4. Install it and test the full native menu, setting persistence and game/audio resume.

This replaces the previous test patch. It uses ABI 2 and includes all native
settings pages and bindings. The included library avoids a Swift installation
on Windows. The desktop launcher remains on its current framework.

The patch is based on the e529336 Windows/iOS branch. It contains no game data,
firmware, licences or SDK. It is an experimental test package, not a release.
'''
with zipfile.ZipFile(args.output,'w',zipfile.ZIP_DEFLATED) as z:
    for name in files:z.write(repo/name,name)
    for name in [*manifest['sha256'],'MenuBridge.h','manifest.json','version']:z.write(args.bundle/name,'ios-menu/'+name)
    z.writestr('Start Nativ with SwiftUI menu.cmd',cmd.replace('\n','\r\n'))
    z.writestr('SwiftUI test instructions.txt',readme.replace('\n','\r\n'))
with zipfile.ZipFile(args.output) as z:
    if z.testzip():raise RuntimeError('ZIP integrity check failed')
print(args.output)
