#!/bin/bash
# Build once on macOS, then distribute the arm64 archive to both exporters.
set -euo pipefail
HERE=$(cd -- "$(dirname -- "$0")" && pwd)
OUT=${1:?usage: build-library.sh output-folder [iphoneos|iphonesimulator] [architecture]}
SDKNAME=${2:-iphoneos}
ARCH=${3:-arm64}
SDK=$(xcrun --sdk "$SDKNAME" --show-sdk-path)
TARGET="$ARCH-apple-ios15.0"
[[ "$SDKNAME" != iphonesimulator ]] || TARGET="$TARGET-simulator"
mkdir -p "$OUT"
xcrun --sdk "$SDKNAME" swiftc -parse-as-library -O -whole-module-optimization \
    -target "$TARGET" -sdk "$SDK" -module-name NativMenu \
    -import-objc-header "$HERE/MenuBridge.h" -emit-object "$HERE/NativMenu.swift" -o "$OUT/NativMenu.o"
xcrun libtool -static -o "$OUT/libNativMenu.a" "$OUT/NativMenu.o"
rm "$OUT/NativMenu.o"
cp "$HERE/MenuBridge.h" "$OUT/MenuBridge.h"
SWIFT_LIB="$(dirname "$(xcrun --find swiftc)")/../lib/swift/$SDKNAME"
mkdir -p "$OUT/compat"
cp "$SWIFT_LIB"/libswiftCompatibility*.a "$OUT/compat/"
SDK_VERSION=$(xcrun --sdk "$SDKNAME" --show-sdk-version)
python3 - "$OUT" "$ARCH" "$SDKNAME" "$SDK_VERSION" <<'PYCODE'
import sys,json,pathlib,hashlib
out=pathlib.Path(sys.argv[1])
files=[out/'libNativMenu.a',*sorted((out/'compat').glob('*.a'))]
metadata=dict(version=1,abi=2,architecture=sys.argv[2],platform=sys.argv[3],minimum='15.0',sdk=sys.argv[4],
    sha256={str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
(out/'manifest.json').write_text(json.dumps(metadata,indent=2)+'\n')
PYCODE

printf '2 %s %s 15.0\n' "$ARCH" "$SDKNAME" > "$OUT/version"
echo "Built $OUT/libNativMenu.a"
