"""Portable IPA metadata, tool discovery and LLVM argument regressions."""
from pathlib import Path
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'runtime'), str(ROOT/'pipeline')]
import ios_tools
import ios_setup
import ipa


class ExportTests(unittest.TestCase):
    def test_macho_link_has_explicit_device_architecture_and_platform(self):
        with tempfile.TemporaryDirectory() as tmp:
            sdk = Path(tmp); (sdk/'SDKSettings.json').write_text('{"Version":"26.2"}')
            args = ios_tools.macho_link_args('ld64.lld.exe', sdk, '15.0', ['game.o'], ['-lc++'], 'game_ios')
            self.assertEqual(args[1:7], ['-arch', 'arm64', '-platform_version', 'ios', '15.0', '26.2'])
            self.assertIn('-syslibroot', args)
            self.assertIn('-adhoc_codesign', args)
            self.assertIn('-pie', args)
            self.assertNotIn('-static', args)
            self.assertNotIn('-lmingw32', args)

    def test_sdk_zip_links_are_materialized_and_escaping_links_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); archive = root/'sdk.zip'
            def link(z, name, target):
                info = zipfile.ZipInfo(name); info.create_system = 3
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                z.writestr(info, target)
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr('Test.sdk/usr/lib/libSystem.tbd', 'stub')
                z.writestr('Test.sdk/usr/include/pthread/pthread.h', 'real header')
                link(z, 'Test.sdk/usr/include/pthread.h', 'pthread/pthread.h')
            sdk = ios_tools.extract_sdk(archive, root/'extracted')
            self.assertEqual((sdk/'usr/include/pthread.h').read_text(), 'real header')
            self.assertFalse((sdk/'usr/include/pthread.h').is_symlink())
            with zipfile.ZipFile(archive, 'w') as z: link(z, 'escape', '../outside')
            with self.assertRaises(ValueError): ios_tools.extract_sdk(archive, root/'unsafe')

    def test_failed_archive_keeps_previous_ipa(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); app = root/'Game.app'; app.mkdir()
            (app/'Game').write_bytes(b'executable')
            out = root/'Game.ipa'; out.write_bytes(b'previous export')
            with patch.object(ipa.shutil, 'copyfileobj', side_effect=OSError('disk full')):
                with self.assertRaises(OSError): ipa.archive_app(str(app), str(out), 'Game')
            self.assertEqual(out.read_bytes(), b'previous export')
            self.assertEqual(list(root.glob('*.partial-*')), [])

    def test_game_folder_reference_is_resolved_for_no_links_drives(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); data = root/'game data'; data.mkdir()
            (data/'test.bin').write_bytes(b'test data')
            fs = root/'fs'; fs.mkdir(); (fs/'app0.link').write_text('../game data\n')
            with patch.object(ipa.sys, 'platform', 'win32'):
                ipa.copy_tree(str(fs/'app0'), str(root/'packaged'))
            self.assertEqual((root/'packaged/test.bin').read_bytes(), b'test data')

    def test_archive_has_unix_executable_permissions_and_streamed_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp)/'Game.app'; app.mkdir()
            (app/'Game').write_bytes(b'executable')
            (app/'data file').write_bytes(bytes(range(256))*100)
            out = Path(tmp)/'Game.ipa'
            ipa.archive_app(str(app), str(out), 'Game')
            with zipfile.ZipFile(out) as z:
                self.assertIsNone(z.testzip())
                code = z.getinfo('Payload/Game.app/Game')
                self.assertEqual(code.create_system, 3)
                self.assertEqual(stat.S_IMODE(code.external_attr >> 16), 0o755)
                self.assertEqual(z.read('Payload/Game.app/data file'), bytes(range(256))*100)
                self.assertEqual(stat.S_IMODE(z.getinfo('Payload/Game.app/data file').external_attr >> 16), 0o644)

    def test_tool_discovery_creates_macho_linker_without_windows_target_flags(self):
        with tempfile.TemporaryDirectory(prefix='ios tools ') as tmp:
            p = Path(tmp); sdk = p/'SDK'; (sdk/'usr/lib').mkdir(parents=True)
            (sdk/'usr/lib/libSystem.tbd').write_text('test')
            (sdk/'usr/include/c++/v1').mkdir(parents=True)
            (sdk/'usr/include/c++/v1/mutex').write_text('test')
            llvm = p/'LLVM'; llvm.mkdir()
            for name in ['clang.exe', 'clang++.exe', 'ld.lld.exe']: (llvm/name).write_bytes(b'test')
            with patch.dict(os.environ, {'ATIV_IOS_SDK':str(sdk), 'ATIV_IOS_LLVM':str(llvm), 'LOCALAPPDATA':str(p)}, clear=True):
                cc, cxx, ld, found = ios_tools.windows_tools()
                self.assertEqual(Path(found), sdk.resolve())
                self.assertEqual(Path(ld).name, 'ld64.lld.exe')
                self.assertEqual(Path(ld).read_bytes(), b'test')
                self.assertEqual(Path(cc).name, 'clang.exe')

    def test_sdk_check_rejects_missing_sdk_without_saving_configuration(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'LOCALAPPDATA':tmp}, clear=True), patch.object(sys, 'platform', 'win32'):
            with self.assertRaises(SystemExit): ios_setup.check()
            self.assertFalse(ios_tools.config_path().exists())

    def test_sdk_check_requires_dependency_bundle(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sys, 'platform', 'win32'), patch.object(ios_tools, 'windows_tools'), patch.object(ios_tools, 'toolchain_dir', return_value=tmp):
            with self.assertRaises(SystemExit): ios_setup.check()
            archive = Path(tmp)/'SDL3/lib/libSDL3.a'
            archive.parent.mkdir(parents=True); archive.write_bytes(b'test')
            ios_setup.check()

    def test_invalid_setup_restores_previous_configuration(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'LOCALAPPDATA':tmp}, clear=True):
            path = ios_tools.config_path(); path.parent.mkdir(parents=True)
            previous = {'sdk':'previous-sdk', 'llvm':'previous-llvm'}
            path.write_text(json.dumps(previous))
            with self.assertRaises(SystemExit): ios_tools.setup(str(Path(tmp)/'missing'))
            self.assertEqual(json.loads(path.read_text()), previous)

    def test_sdl_flags_relocate_archive_and_keep_weak_frameworks(self):
        with tempfile.TemporaryDirectory() as tmp:
            pc = Path(tmp)/'SDL3/lib/pkgconfig'; pc.mkdir(parents=True)
            (pc/'sdl3.pc').write_text('Libs: -L/old/mac/path -lSDL3 -Wl,-framework,UIKit -Wl,-weak_framework,CoreHaptics')
            flags = ios_tools.static_sdl_flags(tmp)
            self.assertEqual(flags, [str(Path(tmp)/'SDL3/lib/libSDL3.a'), '-framework', 'UIKit', '-weak_framework', 'CoreHaptics'])

    @unittest.skipUnless(shutil.which('clang'), 'clang is required for the response-file parser test')
    def test_response_file_preserves_spaces_and_macro_quotes(self):
        with tempfile.TemporaryDirectory(prefix='ipa arguments ') as tmp:
            p = Path(tmp); source = p/'source file.c'; source.write_text('VALUE\n')
            argv = [shutil.which('clang'), '-x', 'c', '-E', '-P', '-DVALUE="two words"', str(source)]
            result = subprocess.run(ios_tools.response_args(argv, p/'link.rsp'), capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.strip(), '"two words"')


if __name__ == '__main__': unittest.main()
