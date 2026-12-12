#!/bin/bash
# The iOS toolchain: the libraries an iPhone/iPad build links (runtime/build.py TARGET=ios), built from source with the
# same releases as the Mac toolchain (runtime/platform/macos/setup-toolchain.sh: SDL3, SPIRV-Cross's C API, FFmpeg's
# H.264, AAC and MP3 decoders), so the Metal source SPIRV-Cross writes and the decoders' behaviour are the same on both.
# iOS has no place for a library beside a program: everything is static, linked into the game. Built for iPhoneOS
# (arm64, the device; not the simulator) with Apple's clang and the iOS SDK from Xcode.
# Into $ATIV_IOS_TOOLCHAIN (default ~/toolchains/ativ-ios); an install keeps it at <root>/toolchain, where build.py looks first.
#   setup-toolchain.sh            on a Mac with Xcode (the iOS platform installed: `xcodebuild -downloadPlatform iOS`), cmake and
#                                 make or ninja (Homebrew's); built here once
set -euo pipefail
HERE=$(cd -- "$(dirname -- "$0")" && pwd)
SDL=3.4.16
SDL_SHA=7322236cd12090c3eb40b9728be4d49c76f66ad17d04369584d4ecad5cf77c68
SPIRV_CROSS=vulkan-sdk-1.4.363.0
SPIRV_CROSS_SHA=f708982e88b763ef5b0394ed468fc2c3628f68cdab89f2e7a946cd628c04e721
FFMPEG=7.1.1
FFMPEG_SHA=733984395e0dbbe5c046abda2dc49a5544e7e0e1e2366bba849222ae9e3a03b1
MIN=15.0   # iPhoneOS 15: SDL3 runs on less, but every device with the memory a Vita's (512 MB and more besides) is newer
ARCH=${ATIV_IOS_ARCH:-arm64}   # x86_64 with the simulator
SDKNAME=${ATIV_IOS_SDK:-iphoneos}   # iphonesimulator: the same libraries for the Simulator, where a build is tried on the Mac
# (ATIV_IOS_TOOLCHAIN=~/toolchains/ativ-ios-sim ATIV_IOS_SDK=iphonesimulator ATIV_IOS_ARCH=x86_64 ./setup-toolchain.sh builds that one beside the device's)
D=${ATIV_IOS_TOOLCHAIN:-$HOME/toolchains/ativ-ios}
SDK=$(xcrun --sdk "$SDKNAME" --show-sdk-path 2>/dev/null) || true
[[ -n $SDK && -d $SDK ]] || { echo "no $SDKNAME SDK: Xcode with its iOS platform is needed (xcodebuild -downloadPlatform iOS)"; exit 1; }
export SDK
mkdir -p "$D/dl"; cd "$D/dl"
# a download's sha256 against its pin above, so a tampered or changed archive stops the script (the Mac toolchain's own
# download of the same file is reused: the same release, the same archive)
verify() { local h; h=$(sha256sum "$1" 2>/dev/null | awk '{print $1}'); [[ -n $h ]] || h=$(shasum -a 256 "$1" | awk '{print $1}'); [[ $h == "$2" ]] && return; echo "checksum mismatch: $1 (expected $2, got $h)"; rm -f "$1"; exit 1; }
fetch() { [[ -f $2 ]] && verify "$2" "$3" && return; MAC=${ATIV_MAC_TOOLCHAIN:-$HOME/toolchains/ativ-mac}/dl; [[ -f $MAC/$2 ]] && cp "$MAC/$2" "$2" && verify "$2" "$3" && return; rm -f "$2"; curl -fL --retry 3 -o "$2.part" "$1" && verify "$2.part" "$3" && mv -f "$2.part" "$2"; }
fetch "https://github.com/libsdl-org/SDL/releases/download/release-$SDL/SDL3-$SDL.tar.gz" "SDL3-$SDL.tar.gz" "$SDL_SHA"
fetch "https://github.com/KhronosGroup/SPIRV-Cross/archive/refs/tags/$SPIRV_CROSS.tar.gz" "SPIRV-Cross-$SPIRV_CROSS.tar.gz" "$SPIRV_CROSS_SHA"
fetch "https://ffmpeg.org/releases/ffmpeg-$FFMPEG.tar.xz" "ffmpeg-$FFMPEG.tar.xz" "$FFMPEG_SHA"
cd "$D"
# the minimum iOS and the processor and SDK the libraries are built for, written before they are: a run that stops
# halfway (a download, a configure) must find its finished parts as they are the next time, not build them again
STAMP="$MIN $ARCH $SDKNAME"
if [[ $(cat min 2>/dev/null) != "$STAMP" ]]; then rm -rf SDL3 spirv-cross ffmpeg; echo "$STAMP" > min; fi   # (built for another minimum iOS: again)
GEN=; command -v ninja >/dev/null && GEN="-G Ninja"
CM=(-DCMAKE_BUILD_TYPE=Release -DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_SYSROOT=$SDKNAME -DCMAKE_OSX_DEPLOYMENT_TARGET=$MIN -DCMAKE_OSX_ARCHITECTURES=$ARCH -DCMAKE_INSTALL_LIBDIR=lib)
if [[ ! -f SDL3/lib/libSDL3.a ]]; then
  rm -rf sdl-src sdl-build; mkdir sdl-src; tar xzf "dl/SDL3-$SDL.tar.gz" -C sdl-src --strip-components 1
  cmake -S sdl-src -B sdl-build $GEN "${CM[@]}" -DCMAKE_INSTALL_PREFIX="$D/SDL3" \
    -DSDL_SHARED=OFF -DSDL_STATIC=ON -DSDL_TESTS=OFF -DSDL_EXAMPLES=OFF -DSDL_INSTALL_DOCS=OFF > sdl-configure.log
  cmake --build sdl-build -j"$(sysctl -n hw.ncpu)" > sdl-build.log 2>&1 && cmake --install sdl-build >> sdl-build.log 2>&1
fi
if [[ ! -f spirv-cross/lib/libspirv-cross-c.a ]]; then
  rm -rf spirv-src spirv-build; mkdir spirv-src; tar xzf "dl/SPIRV-Cross-$SPIRV_CROSS.tar.gz" -C spirv-src --strip-components 1
  cmake -S spirv-src -B spirv-build $GEN "${CM[@]}" -DCMAKE_INSTALL_PREFIX="$D/spirv-cross" \
    -DSPIRV_CROSS_SHARED=OFF -DSPIRV_CROSS_STATIC=ON -DSPIRV_CROSS_CLI=OFF -DSPIRV_CROSS_ENABLE_TESTS=OFF > spirv-configure.log
  cmake --build spirv-build -j"$(sysctl -n hw.ncpu)" > spirv-build.log 2>&1 && cmake --install spirv-build >> spirv-build.log 2>&1
fi
# FFmpeg's decoders: as the Mac toolchain's (its comment there: the build is stamped with them)
FF_CODECS="--enable-decoder=h264 --enable-decoder=aac --enable-decoder=mp3float --enable-parser=h264 --enable-parser=hevc"
[[ "$(cat ffmpeg/.nativ-codecs 2>/dev/null)" == "$FFMPEG $FF_CODECS" ]] || rm -rf ffmpeg
if [[ ! -f ffmpeg/lib/libavcodec.a ]]; then
  rm -rf ffmpeg-src; mkdir ffmpeg-src; tar xJf "dl/ffmpeg-$FFMPEG.tar.xz" -C ffmpeg-src --strip-components 1
  # a cross build: FFmpeg's configure is told the target, and each compile line carries the SDK (no --cpu: it would go to
  # the compiler as -mcpu=<name>, and the triple's own arm64 is the one clang takes)
  SIM=; [[ $SDKNAME == iphonesimulator ]] && SIM=-simulator
  # (x86_64's configure wants nasm for its hand-written assembly: off -- the C decoders are what's linked, on a trial build)
  ASM=--disable-x86asm; [[ $ARCH == arm64 ]] && ASM=
  F="-target $ARCH-apple-ios$MIN$SIM -isysroot $SDK"
  ( cd ffmpeg-src && ./configure --prefix="$D/ffmpeg" --cc=clang --extra-cflags="$F" --extra-ldflags="$F" \
      --enable-cross-compile --arch=$ARCH --target-os=darwin $ASM \
      --enable-static --disable-shared --enable-pic --disable-everything --disable-programs --disable-doc --disable-network --disable-autodetect \
      --disable-avdevice --disable-avformat --disable-swscale --disable-swresample --disable-avfilter --disable-debug \
      $FF_CODECS > ../ffmpeg-configure.log \
    && make -j"$(sysctl -n hw.ncpu)" > ../ffmpeg-build.log 2>&1 && make install >> ../ffmpeg-build.log 2>&1 \
    && echo "$FFMPEG $FF_CODECS" > "$D/ffmpeg/.nativ-codecs" )
fi
# their licences beside them (Apache 2.0 and the LGPL ask for the text, the LGPL for where the source is): a static
# library is part of the program, so the app's About owes them these
mkdir -p spirv-cross/share/licenses ffmpeg/share/licenses
cp spirv-src/LICENSE spirv-cross/share/licenses/LICENSE
cp ffmpeg-src/LICENSE.md ffmpeg-src/COPYING.LGPLv2.1 ffmpeg/share/licenses/
printf 'FFmpeg %s (LGPL 2.1 or later), unmodified: https://ffmpeg.org/releases/ffmpeg-%s.tar.xz\nbuilt by runtime/platform/ios/setup-toolchain.sh with only the H.264, AAC and MP3 decoders and the H.264 and HEVC parsers enabled.\n' "$FFMPEG" "$FFMPEG" > ffmpeg/share/licenses/SOURCE.txt
bash "$HERE/menu/build-library.sh" "$D/NativMenu" "$SDKNAME" "$ARCH"
ok() { [[ -f $1 ]] && echo built || echo MISSING; }
echo "toolchain: $D ($SDKNAME $MIN, $ARCH; SDL3 $SDL $(ok SDL3/lib/libSDL3.a); SPIRV-Cross $SPIRV_CROSS $(ok spirv-cross/lib/libspirv-cross-c.a); FFmpeg $FFMPEG $(ok ffmpeg/lib/libavcodec.a))"
