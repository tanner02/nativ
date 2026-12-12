# Native iOS settings menu

The SwiftUI menu replaces the iOS settings panel. There is no Advanced settings
handoff. Its solid system background, native scrolling, and resolution labels
(multiplier plus pixel dimensions) are retained.

| Page | Settings and information |
| --- | --- |
| Display | Resolution/match display, picture fit, widescreen, HUD placement, full-resolution world, ambient occlusion/strength, anti-aliasing/FSR, sharpening, frame generation, texture filtering, shadow filtering |
| Performance | On-screen statistics and live FPS/frame-generation counts |
| Game | Supported frame-rate, language, FOV, view/scenery/character detail, PS TV layout, online/name/server/status, volume |
| Controls | Input mode, mouse look/aim/sensitivity/inversion, shoulder mapping, touch cursor, deadzone, gyro/pose/sensitivity/recenter, camera/lamp, per-game bindings |
| Bindings/reference | Keyboard/controller capture, cancel/reset, current mappings, game controls |
| Help | Shortcuts and runtime/title information |

Capability checks and valid ranges match the original menu. Fullscreen is shown
as managed by iOS. The existing overlay still draws touch controls, guest dialogs,
shader preparation and desktop menus; it is not the normal iOS settings interface.

## Build and export

Build the library once on macOS, then copy the entire output folder to either
exporter's toolchain:

```sh
bash runtime/platform/ios/menu/build-library.sh /path/to/ios-toolchain/NativMenu
ATIV_SWIFTUI_MENU=/path/to/NativMenu \
  python3 pipeline/vitarecomp.py ipa PCSB00183 --out /path/to/export
```

Windows uses the same environment variables and links the precompiled arm64
archive and included compatibility archives with its existing LLVM linker. It
does not run Swift or require Xcode. Its iPhoneOS SDK must be at least as new as
the library's build SDK. The device deployment target remains iOS 15.

The native menu is enabled by default for iOS exports. Release downloads include
the precompiled library; the iOS toolchain setup script builds it for source users.
`RECOMP_SWIFTUI_MENU=0` selects the legacy menu for diagnostics.
The manifest verifies hashes, architecture, SDK and bridge ABI; the earlier ABI-1
prototype library is rejected. Rebuild the library for SwiftUI/ABI changes.

## Ownership and persistence

`native_menu_catalog.h` reads the real runtime owners and describes supported
rows. The same catalog validates commands and calls the existing setters and
settings persistence. There is no second preferences store. Additional standard
rows can be added in C++ without recompiling SwiftUI.

ABI 2 exchanges UTF-8 JSON snapshots and named commands. UIKit presentation and
observable state stay on the main thread. A bounded, coalescing, generation-tagged
queue sends edits to the window thread; `overlay_tick` drains it even without a
drawable. Snapshots update status/capabilities/bindings at most twice a second,
and after edits. SwiftUI protects active text/slider drafts from those updates.
Done flushes drafts before resume. Quit does the same after its confirmation.
Numeric serialization is locale-independent. Game/audio pause semantics remain
owned by the original overlay.

Controller capture uses the original SDL binding code. Hardware-keyboard capture
also accepts UIKit HID usages, converted on the window thread to SDL keys. Escape
cancels a capture, F10/Guide stay reserved, and captured presses never navigate
inactive ImGui controls. Presentation errors retain the old emergency fallback.

## Checks

```sh
python3 runtime/platform/ios/menu/tests/bundle_test.py
c++ -std=c++17 runtime/platform/ios/menu/tests/catalog_test.cpp -o /tmp/menu-catalog-test
/tmp/menu-catalog-test > /tmp/menu.json
```

Catalog tests cover the original settings inventory, capability gates, ranges,
unsupported choices, dispatch to setters, online-name validation, rebind/cancel,
and decimal-comma locales. `tests/Preview.m` renders that same emitted catalog
in a standalone simulator host, without game data. Simulator navigation, text
editing, keyboard capture and dismissal were checked. Apple and shared LLVM
Mach-O link paths were checked locally. The menu and LBP neutral motion pose were confirmed on iPhone. Windows CI checked
the packaged desktop build and the complete iOS compile, SwiftUI link, signing and
synthetic IPA export ([run](https://github.com/tanner02/nativ/actions/runs/48956541339)).
Hardware controller rebinding and an on-phone test of a Windows-exported IPA with
this menu remain unverified.
