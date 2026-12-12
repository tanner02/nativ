#!/usr/bin/env python3
"""An iOS app from a game's iOS build, as an .ipa: ipa.py <executable> <the game's build folder> <image base> [<module>...]
--name <the game's name> --title <title id> --out <a folder> [--recipes shaders.txt] [--version <a build's stamp>]

The build folder is vitarecomp's (recomp/): the image (<base>.img), the modules' (<module>.img) and fs/app0, the game's own
copy. The bundle holds them as that folder does on a Mac, where the program looks for them (runtime/platform/platform_ios.c):
the image, the modules, the shader recipes and fs/app0, the last copied whole -- links followed -- as iOS signs every file in
an app. The app is signed ad hoc (no identity, no provisioning profile) with the one entitlement a Vita's memory asks for
(com.apple.developer.kernel.increased-memory-limit: the sideloader's signature decides whether it lasts), so a sideloader
(AltStore, SideStore, Sideloadly, Xcode) re-signs and installs it as any .ipa. Nothing of the game is signed by us or leaves
the machine but into the .ipa.
"""
import argparse
import os
import plistlib
import re
import shutil
import subprocess
import sys
import stat
import zipfile


def run(argv):
    r = subprocess.run([str(a) for a in argv])
    if r.returncode: sys.exit(r.returncode)


def copy_tree(src, dst):
    """a folder copied whole, its links followed (an app's bundle holds no links): an APFS clone where the two are on one
    volume (no second copy of a game's gigabytes, a moment), else a copy"""
    # exFAT/FAT game libraries use app0.link rather than a symlink or junction.
    if not os.path.exists(src) and os.path.isfile(src + '.link'):
        with open(src + '.link', encoding='utf-8') as reference:
            target = reference.readline().strip()
        if not target: raise ValueError(f'empty game folder reference: {src}.link')
        src = os.path.normpath(os.path.join(os.path.dirname(src), target))
    if sys.platform == "darwin" and subprocess.run(["cp", "-cRL", src, dst], capture_output=True).returncode == 0: return
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, symlinks=False)


def archive_app(app, output, executable):
    """An IPA with Unix permissions even when the host filesystem is Windows."""
    temporary = output + '.partial-' + str(os.getpid())
    try:
        with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
            for folder, dirs, files in os.walk(app):
                dirs.sort()
                for name in sorted(files):
                    path = os.path.join(folder, name)
                    relative = os.path.relpath(path, app).replace(os.sep, '/')
                    mode = 0o755 if relative == executable else 0o644
                    info = zipfile.ZipInfo('Payload/' + os.path.basename(app) + '/' + relative)
                    info.create_system = 3
                    info.external_attr = (stat.S_IFREG | mode) << 16
                    info.compress_type = zipfile.ZIP_DEFLATED
                    with open(path, 'rb') as src, archive.open(info, 'w', force_zip64=True) as dst:
                        shutil.copyfileobj(src, dst, length=1024 * 1024)
        os.replace(temporary, output)
    finally:
        if os.path.exists(temporary): os.remove(temporary)


def main(argv):
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("exe"); ap.add_argument("folder"); ap.add_argument("base"); ap.add_argument("mods", nargs="*")
    ap.add_argument("--name", required=True); ap.add_argument("--title", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--recipes"); ap.add_argument("--version", default="1")
    ap.add_argument("--simulator", action="store_true", help="for the iOS Simulator: no entitlement, which a launch there can't validate without a provisioning profile")
    ap.add_argument("--team", help="an Apple developer team's ID: signed by Xcode for it instead of ad hoc, as a developer's own build (Xcode signed into the team)")
    ap.add_argument("--device", help="with --team: installed on that device after (its name or identifier, as `xcrun devicectl list devices` shows)")
    a = ap.parse_args(argv)
    if sys.platform not in ("darwin", "win32"): sys.exit("ipa.py: requires macOS or Windows")
    if sys.platform != "darwin" and (a.team or a.device or a.simulator):
        sys.exit("Windows exports an IPA for sideloading; Xcode signing/install and Simulator builds require macOS")
    name = a.name or a.title
    # the executable's own name: ASCII letters, digits, dashes (a bundle's file names are safe ones)
    exe = re.sub(r"[^A-Za-z0-9-]+", "-", name).strip("-")[:60] or "Game"
    stage = os.path.join(a.out, ".ipa" + str(os.getpid()))
    shutil.rmtree(stage, ignore_errors=True)
    app = os.path.join(stage, "Payload", exe + ".app"); os.makedirs(app)
    shutil.copyfile(os.path.join(a.folder, a.exe), os.path.join(app, exe))
    for f in [a.base + ".img"] + [m + ".img" for m in a.mods]:
        shutil.copyfile(os.path.join(a.folder, f), os.path.join(app, f))
    if a.recipes: shutil.copyfile(a.recipes, os.path.join(app, "shaders.txt"))
    # bundle any precompiled MSL shaders from the Mac build's shader_cache so the iPhone skips GXP->SPIR-V->MSL on first launch
    sc_src = os.path.join(a.folder, "shader_cache")
    if os.path.isdir(sc_src):
        sc_dst = os.path.join(app, "shader_cache")
        for fn in os.listdir(sc_src):
            if fn.endswith(".msl") or fn == "recipes.txt":
                os.makedirs(sc_dst, exist_ok=True)
                shutil.copy2(os.path.join(sc_src, fn), os.path.join(sc_dst, fn))
    copy_tree(os.path.join(a.folder, "fs", "app0"), os.path.join(app, "fs", "app0"))
    # the app's icon: the game's own on the Vita's home screen (sce_sys/icon0.png, 256 px), at the sizes a phone, a tablet and
    # their home screens ask for, with the names Info.plist's icon lists point at
    icons = []
    icon0 = os.path.join(app, "fs", "app0", "sce_sys", "icon0.png")
    if os.path.isfile(icon0):
        for iname, px in (("AppIcon29x29@2x", 58), ("AppIcon29x29@3x", 87), ("AppIcon40x40@2x", 80), ("AppIcon40x40@3x", 120), ("AppIcon60x60@2x", 120), ("AppIcon60x60@3x", 180),
                          ("AppIcon76x76~ipad", 76), ("AppIcon76x76@2x~ipad", 152), ("AppIcon83.5x83.5@2x~ipad", 167)):
            out = os.path.join(app, iname + ".png")
            if sys.platform == "darwin":
                if subprocess.run(["sips", "-z", str(px), str(px), icon0, "--out", out], capture_output=True).returncode == 0: icons.append(iname)
            else:
                from PIL import Image
                with Image.open(icon0) as image:
                    image.convert('RGBA').resize((px, px), Image.Resampling.LANCZOS).save(out)
                icons.append(iname)
    bundle_id = "org.projectnativ." + a.title.lower()
    info = {
        "CFBundleIdentifier": bundle_id, "CFBundleExecutable": exe, "CFBundleName": name,
        "CFBundleDisplayName": name, "CFBundlePackageType": "APPL", "CFBundleShortVersionString": "1.0", "CFBundleVersion": a.version,
        "LSRequiresIPhoneOS": True, "MinimumOSVersion": "15.0", "UIDeviceFamily": [1, 2],
        # the Vita's screen is landscape: the app is too, both ways round, and full screen (an iPad's windows would letterbox it into a corner).
        # The status bar's look is the view controller's (iOS's own default, so not named): SDL's, which hides it for a fullscreen window
        "UIRequiresFullScreen": True, "UIStatusBarHidden": True, "UIViewControllerBasedStatusBarAppearance": True,
        # Opt into native screen geometry. Without a launch screen iOS runs this as a legacy
        # 480x320 app, with system chrome outside the SDL view that fullscreen cannot hide.
        "UILaunchScreen": {},
        "NSMotionUsageDescription": "Use this device's motion sensors for Vita tilt and gyro controls.",
        "UISupportedInterfaceOrientations": ["UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"],
        "UISupportedInterfaceOrientations~ipad": ["UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"],
        "CADisableMinimumFrameDurationOnPhone": True,   # a ProMotion display's 120 Hz, as a Mac's
        "UIApplicationSupportsIndirectInputEvents": True,   # SDL's: a pointer on an iPad (a trackpad, a mouse) reaches the game as one
        # SDL's Bluetooth gamepads (a paired controller; the USB and the on-screen ones need nothing)
        "NSBluetoothAlwaysUsageDescription": "A paired controller plays the game over Bluetooth.",
        # the app's Documents in the Files app (On My iPhone), and to a tool over USB: session.log, a bug report's
        "UIFileSharingEnabled": True, "LSSupportsOpeningDocumentsInPlace": True,
    }
    if icons:   # (the icon files without their size suffix: iOS picks the @2x/@3x one for the screen)
        files = sorted({n.split("@")[0] for n in icons})
        info["CFBundleIcons"] = {"CFBundlePrimaryIcon": {"CFBundleIconFiles": [f for f in files if "~ipad" not in f], "UIPrerenderedIcon": False}}
        info["CFBundleIcons~ipad"] = {"CFBundlePrimaryIcon": {"CFBundleIconFiles": [f.replace("~ipad", "") for f in files], "UIPrerenderedIcon": False}}
    with open(os.path.join(app, "Info.plist"), "wb") as f: plistlib.dump(info, f)
    # the memory a Vita's (512 MB of RAM and 128 MB of video besides the app's own) is over an iPhone's usual limit, so the app asks
    # for more: com.apple.developer.kernel.increased-memory-limit, a restricted entitlement (NX2Apple's ENTITLEMENTS.md says
    # which sideloaders keep it). Where nothing re-signs the app first, an entitlement in an ad hoc signature is refused: the
    # Simulator kills the launch as a codesigning issue, a restricted one (the first launch tried there) or get-task-allow
    # alike -- so a build tried there is signed with none (--simulator)
    ent = os.path.join(stage, "entitlements.plist")
    with open(ent, "wb") as f: plistlib.dump({} if a.simulator else {"com.apple.developer.kernel.increased-memory-limit": True}, f)
    if a.team:
        signed_app = xcode_sign(stage, exe, bundle_id, a)
    elif sys.platform == "darwin":
        signed = subprocess.run(["codesign", "--force", "--sign", "-", "--timestamp=none", "--entitlements", ent, app], capture_output=True, text=True)
        if signed.returncode: print(f"ipa: not signed even ad hoc ({signed.stderr.strip().strip()}): the sideloader signs the bundle itself")
        signed_app = app
    else:
        from macho_sign import sign
        sign(os.path.join(app, exe), bundle_id, {"com.apple.developer.kernel.increased-memory-limit": True})
        signed_app = app
    ipa = os.path.join(a.out, exe + ".ipa")
    if sys.platform == "darwin" and os.path.exists(ipa): os.remove(ipa)
    # the archive's shape is an .ipa's: Payload/<the app> (a sideloader looks for nothing else)
    if sys.platform == "darwin":
        # Ad-hoc/Simulator apps already have the required Payload/<app> layout.
        # Archive that directory directly instead of staging another copy of all game data.
        payload = os.path.join(stage, "Payload")
        if os.path.normpath(os.path.dirname(signed_app)) != os.path.normpath(payload):
            payload = os.path.join(stage, "archive", "Payload"); os.makedirs(payload)
            run(["cp", "-cR", signed_app, payload])
        run(["ditto", "-c", "-k", "--keepParent", "--norsrc", payload, ipa])
    else:
        archive_app(signed_app, ipa, exe)
    print(ipa)
    if a.device: run(["xcrun", "devicectl", "device", "install", "app", "--device", a.device, signed_app])   # (the signed bundle, before its folder goes)
    shutil.rmtree(stage)
    return 0


def give_up(stage, msg):   # a failure said plainly, the folder of the attempt gone with it
    shutil.rmtree(stage, ignore_errors=True)
    sys.exit(msg)


def xcode_sign(stage, exe, bundle_id, a):
    """the bundle in <stage>/Payload, signed for the developer's team as Xcode signs one of its own: a small Xcode project is
    written around it, whose one script phase puts the program and the game's files into the app Xcode builds, and Xcode's own
    last step signs it with the team's certificate and a provisioning profile it makes for the bundle's identifier. That is
    what a device installs (an ad hoc signature it refuses). Returns the signed bundle; with the entitlement refused by the
    team's account (a free one can't have it), signed again without it, and said so."""
    proj = os.path.join(stage, "Wrap.xcodeproj"); os.makedirs(proj)
    with open(os.path.join(proj, "project.pbxproj"), "w") as f: f.write(PBX.replace("@EXE@", exe).replace("@BID@", bundle_id).replace("@TEAM@", a.team))
    # the script phase: the program as built for the device, and every file beside it, into the app Xcode made
    with open(os.path.join(stage, "bundle.sh"), "w") as f: f.write(
        '#!/bin/sh\nset -eu\nSRC="$SRCROOT/Payload/$PRODUCT_NAME.app"\ncp "$SRC/$PRODUCT_NAME" "$TARGET_BUILD_DIR/$EXECUTABLE_PATH"\n'
        'for f in "$SRC"/*; do case "$(basename "$f")" in "$PRODUCT_NAME"|Info.plist|_CodeSignature) ;; *) cp -R "$f" "$UNLOCALIZED_RESOURCES_FOLDER_PATH/" ;; esac; done\n')
    with open(os.path.join(stage, "main.m"), "w") as f: f.write("int main(void) { return 0; }\n")   # (linked, then replaced: a target needs a source)
    # a scheme of its own: a build by scheme takes a destination, and the device is the destination when the app is installed
    # on it (Xcode registers a device with the team only as the destination of a build: a new team has none, and makes no
    # profile without one)
    os.makedirs(os.path.join(proj, "xcshareddata", "xcschemes"))
    with open(os.path.join(proj, "xcshareddata", "xcschemes", "App.xcscheme"), "w") as f: f.write(SCHEME)
    app = os.path.join(stage, "Payload", exe + ".app")
    ent = os.path.join(stage, "App.entitlements")
    want = {} if a.simulator else {"com.apple.developer.kernel.increased-memory-limit": True}
    log = os.path.join(stage, "xcodebuild.log")
    for attempt in (want, {}):
        with open(ent, "wb") as f: plistlib.dump(attempt, f)
        shutil.rmtree(os.path.join(stage, "build"), ignore_errors=True)
        with open(log, "w") as f:
            how = ["-target", "App", "-destination", "generic/platform=iOS"] if not a.device else ["-scheme", "App", "-destination", "platform=iOS,id=" + a.device if re.fullmatch(r"[0-9A-Fa-f-]{20,}", a.device) else "platform=iOS,name=" + a.device]   # (Xcode names a device by its hardware identifier, devicectl by any of its names)
            r = subprocess.run(["xcodebuild", "-project", proj, "-configuration", "Release", "-sdk", "iphoneos"] + how +
                               ["-allowProvisioningUpdates", "-allowProvisioningDeviceRegistration", "SYMROOT=" + os.path.join(stage, "build"), "build"], stdout=f, stderr=subprocess.STDOUT)
        if r.returncode == 0: break
        whole = open(log, errors="replace").read()
        tail = whole.strip().splitlines()[-25:]
        if "No Accounts" in whole: give_up(stage, "ipa: Xcode has no Apple ID signed in, so it can't make a provisioning profile for the app:\n"
                                            "Xcode > Settings > Accounts > +, then again (the team's certificate is in the keychain already)")
        if attempt and any(k in whole.lower() for k in ("entitlement", "capability")):
            print("ipa: the team's account gives no increased-memory entitlement: signed without it (a heavy game may be killed for memory)")
            continue
        give_up(stage, "ipa: Xcode did not sign it:\n" + "\n".join(tail))
    return os.path.join(stage, "build", "Release-iphoneos", exe + ".app")


SCHEME = """<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion = "1500" version = "1.7">
   <BuildAction parallelizeBuildables = "YES" buildImplicitDependencies = "YES">
      <BuildActionEntries>
         <BuildActionEntry buildForTesting = "YES" buildForRunning = "YES" buildForProfiling = "YES" buildForArchiving = "YES" buildForAnalyzing = "YES">
            <BuildableReference BuildableIdentifier = "primary" BlueprintIdentifier = "A40000000000000000000001" BuildableName = "App" BlueprintName = "App" ReferencedContainer = "container:Wrap.xcodeproj">
            </BuildableReference>
         </BuildActionEntry>
      </BuildActionEntries>
   </BuildAction>
   <LaunchAction buildConfiguration = "Release" debugDocumentVersioning = "YES" allowLocationSimulation = "YES">
   </LaunchAction>
</Scheme>
"""

# an Xcode project of one application target, no frameworks and no resources of its own: Sources (main.m, replaced by
# the script), the script phase, and Xcode's own CodeSign after. Identifiers are fixed: one project, nothing to collide
PBX = """// !$*UTF8*$!
{
 archiveVersion = 1;
 classes = {};
 objectVersion = 56;
 objects = {
  A10000000000000000000001 = {isa = PBXProject; buildConfigurationList = A30000000000000000000001; compatibilityVersion = "Xcode 14.0"; developmentRegion = en; hasScannedForEncodings = 0; knownRegions = (en, Base); mainGroup = A20000000000000000000001; productRefGroup = A20000000000000000000001; projectDirPath = ""; projectRoot = ""; targets = (A40000000000000000000001); };
  A20000000000000000000001 = {isa = PBXGroup; children = (A50000000000000000000001, A60000000000000000000001, A80000000000000000000001); sourceTree = "<group>"; };
  A30000000000000000000001 = {isa = XCConfigurationList; buildConfigurations = (B10000000000000000000001); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release; };
  A40000000000000000000001 = {isa = PBXNativeTarget; buildConfigurationList = A30100000000000000000001; buildPhases = (A70000000000000000000001, A70100000000000000000001, A70200000000000000000001, A70300000000000000000001); buildRules = (); dependencies = (); name = App; productName = "@EXE@"; productReference = A80000000000000000000001; productType = "com.apple.product-type.application"; };
  A50000000000000000000001 = {isa = PBXFileReference; lastKnownFileType = sourcecode.c.objc; path = main.m; sourceTree = "<group>"; };
  A60000000000000000000001 = {isa = PBXFileReference; lastKnownFileType = text.script.sh; path = bundle.sh; sourceTree = "<group>"; };
  A80000000000000000000001 = {isa = PBXFileReference; explicitFileType = wrapper.application; includeInIndex = 0; path = "@EXE@.app"; sourceTree = BUILT_PRODUCTS_DIR; };
  A70000000000000000000001 = {isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = (A90000000000000000000001); runOnlyForDeploymentPostprocessing = 0; };
  A70100000000000000000001 = {isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0; };
  A70200000000000000000001 = {isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0; };
  A70300000000000000000001 = {isa = PBXShellScriptBuildPhase; alwaysOutOfDate = 1; buildActionMask = 2147483647; files = (); inputPaths = (); name = "The game's program and files"; outputPaths = (); runOnlyForDeploymentPostprocessing = 0; shellPath = /bin/sh; shellScript = "\\"$SRCROOT/bundle.sh\\"\\n"; };
  A90000000000000000000001 = {isa = PBXBuildFile; fileRef = A50000000000000000000001; };
  A30100000000000000000001 = {isa = XCConfigurationList; buildConfigurations = (B20000000000000000000001); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release; };
  B10000000000000000000001 = {isa = XCBuildConfiguration; name = Release; buildSettings = {SDKROOT = iphoneos; IPHONEOS_DEPLOYMENT_TARGET = "15.0"; }; };
  B20000000000000000000001 = {isa = XCBuildConfiguration; name = Release; buildSettings = {
   CODE_SIGN_ENTITLEMENTS = App.entitlements; CODE_SIGN_STYLE = Automatic; DEVELOPMENT_TEAM = "@TEAM@";
   GENERATE_INFOPLIST_FILE = NO; INFOPLIST_FILE = "Payload/@EXE@.app/Info.plist"; PRODUCT_BUNDLE_IDENTIFIER = "@BID@";
   PRODUCT_NAME = "@EXE@"; TARGETED_DEVICE_FAMILY = "1,2"; SKIP_INSTALL = YES; CURRENT_PROJECT_VERSION = 1; MARKETING_VERSION = 1.0;
   ENABLE_USER_SCRIPT_SANDBOXING = NO; }; };
 };
 rootObject = A10000000000000000000001;
}
"""

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
