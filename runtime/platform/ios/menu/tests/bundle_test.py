import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
from swiftui_menu import link_flags, bundle_directory

class BundleTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.menu=self.root/'menu';self.sdk=self.root/'sdk'
        (self.menu/'compat').mkdir(parents=True);self.sdk.mkdir()
        (self.menu/'libNativMenu.a').write_bytes(b'menu')
        (self.menu/'compat/libswiftCompatibility56.a').write_bytes(b'compat')
        (self.sdk/'SDKSettings.json').write_text(json.dumps({'Version':'26.2'}))
        self.manifest=dict(version=1,abi=2,architecture='arm64',platform='iphoneos',minimum='15.0',sdk='26.2.0',sha256={p.relative_to(self.menu).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in self.menu.rglob('*.a')})
        self.save()
    def save(self): (self.menu/'manifest.json').write_text(json.dumps(self.manifest))
    def flags(self): return link_flags(self.menu,self.sdk,'arm64','iphoneos')
    def test_packaged_menu_and_override_selection(self):
        self.assertEqual(bundle_directory(self.root/'toolchain', self.root), self.root/'ios-menu')
        self.assertEqual(bundle_directory(self.root/'toolchain', self.root, self.menu), self.menu)
        menu=self.root/'toolchain/NativMenu';menu.mkdir(parents=True)
        (menu/'manifest.json').write_text('{}')
        self.assertEqual(bundle_directory(self.root/'toolchain', self.root),menu)
    def test_valid_bundle_needs_no_swift_compiler(self):
        flags=self.flags();self.assertIn(str(self.menu/'libNativMenu.a'),flags);self.assertIn('SwiftUI',flags)
        self.assertFalse(any('swiftc' in f for f in flags))
    def test_old_bridge_rejected(self):
        self.manifest["abi"]=1;self.save()
        with self.assertRaisesRegex(ValueError,"bridge ABI"):self.flags()
    def test_corrupt_archive_stops_build(self):
        (self.menu/'libNativMenu.a').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'does not match'):self.flags()
    def test_simulator_archive_rejected_for_device(self):
        self.manifest['platform']='iphonesimulator';self.save()
        with self.assertRaisesRegex(ValueError,'architecture/platform'):self.flags()
    def test_older_sdk_rejected(self):
        (self.sdk/'SDKSettings.json').write_text(json.dumps({'Version':'18.0'}))
        with self.assertRaisesRegex(ValueError,'requires SDK'):self.flags()
    def test_missing_compatibility_lib_rejected(self):
        (self.menu/'compat/libswiftCompatibility56.a').unlink()
        with self.assertRaises(ValueError):self.flags()

if __name__=='__main__':unittest.main()
