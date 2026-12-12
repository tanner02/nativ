#!/usr/bin/env bash
# Every test that needs no game and no firmware: what CI runs (.github/workflows/tests.yml), and a quick check before a
# push. dev/tests/run_all.sh [quick]: quick runs fewer recompiler inputs. Exits non-zero when any test fails; the
# summary at the end names them. The game tests (vitarecomp check, the in-place checker, dev/bench.sh) need the
# player's own copies and stay local.
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd); cd "$ROOT"
PY=${PYTHON:-$( [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3 )}
CC=${CC:-cc}
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
failed=()
step() { local name=$1; shift; echo "== $name"; if "$@"; then echo "   ok"; else echo "   FAILED"; failed+=("$name"); fi; }

step "game packs (packconf.py --check)" $PY pipeline/packconf.py --check
step "the README's games table (packconf.py --table)" $PY pipeline/packconf.py --table --check README.md
step "Steam shortcuts (steam.py selftest)" $PY pipeline/steam.py selftest
step "Vita sync against a stand-in Vita (vitasync_test.py)" $PY dev/tests/vitasync_test.py
step "copies and versions (packs.py selftest)" env PYTHONPATH=decrypt $PY pipeline/packs.py selftest
step "spin waits (spin_loads_test.py)" $PY dev/tests/spin_loads_test.py
step "function analysis (analyze_test.py)" $PY dev/tests/analyze_test.py
step "Windows IPA tools and archive metadata" $PY dev/tests/ipa_tools_test.py
native_menu_catalog_test() {
    ${CXX:-c++} -std=c++17 runtime/platform/ios/menu/tests/catalog_test.cpp -o "$TMP/native-menu-catalog" && "$TMP/native-menu-catalog" > "$TMP/native-menu-catalog.json"
}
step "SwiftUI menu library validation" $PY runtime/platform/ios/menu/tests/bundle_test.py
step "native settings catalog" native_menu_catalog_test
step "recompiler against the CPU (recomp_exec_test.py)" $PY dev/tests/recomp_exec_test.py $([ "${1:-}" = quick ] && echo 20 || echo 60)
step "recompiler on hand-written assembly (recomp_synth_test.py)" $PY dev/tests/recomp_synth_test.py

INC="-I runtime/core -I runtime/gfx -I runtime/audio -I runtime/media -I runtime/input -I runtime/net -I runtime/ui -I runtime/platform -I runtime/debug -I recompiler -I ."
unit() { local t=$1; shift; (cd runtime/tests && $CC -O1 -g -w -D_GNU_SOURCE ${INC//-I /-I ../../} "$t.c" "$@" -o "$TMP/$t") && "$TMP/$t"; }
step "kernel (kernel_test.c)" unit kernel_test -lpthread
step "touch gestures (gesture_test.c)" unit gesture_test -lm -lpthread
step "JPEG (jpeg_test.c)" unit jpeg_test
step "raw AAC frame lengths (aacframe_test.c)" unit aacframe_test
# the audio decoder: ATRAC9 always; AAC and MP3 too where libavcodec's development files are installed (CI may not have them: the test then skips those and checks they fail cleanly)
AVC=(); pkg-config --exists libavcodec libavutil 2>/dev/null && AVC=(-DRECOMP_AVCODEC $(pkg-config --cflags --libs libavcodec libavutil))
step "audio decoder (audiodec_test.c)" unit audiodec_test ${AVC[@]+"${AVC[@]}"} $ROOT/third_party/libatrac9/*.c -lm -lpthread
step "controller button bindings (padbind_test.c)" unit padbind_test ../core/settings.c -lpthread
step "message and text-input dialogs (commondlg_test.c)" unit commondlg_test -I stub -lpthread
step "NGS voice rules (ngs_rules_test.c)" unit ngs_rules_test
# Runtime regressions added with the iOS port; these use synthetic data, not game files.
for test in audio_capture audio_pacing audio_queue gfx_capture_path gfx_capture_timing gpu_depth_transfer gxm_transfer ios_motion mtl_background_task ngs_channels ngs_decode_error ngs_eq_bus ngs_lifetime usse_face_flag usse_sample_width; do
    step "$test" $PY "runtime/tests/${test}_test.py"
done
# The touch test drives real ImGui controls and needs SDL3's event headers.
if pkg-config --exists sdl3 2>/dev/null; then
    step "touch scrolling and slider intent" $PY runtime/tests/touch_scroll_test.py
    step "smooth wheel scrolling" $PY runtime/tests/wheel_scroll_test.py
    step "iOS touch cancellation on focus changes" $PY runtime/tests/ios_input_cancel_test.py
else
    echo "touch scrolling: skipped (SDL3 development headers not installed)"
fi
step "the microphone (audioin_test.c)" unit audioin_test
step "the network offline (net_offline_test.c)" unit net_offline_test -lpthread
step "PSN comparisons and offline state (np_test.c)" unit np_test -lpthread
step "trophies (trophy_test.c)" unit trophy_test -lpthread
step "a missed function's instruction set (seedmode_test.c)" unit seedmode_test

echo
if [ ${#failed[@]} -eq 0 ]; then echo "all passed"; else echo "FAILED: ${failed[*]}"; exit 1; fi
