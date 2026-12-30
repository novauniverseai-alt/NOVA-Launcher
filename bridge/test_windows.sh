#!/bin/bash
set -eu
cd "$(dirname "$0")"
dest=${DEST:-/tmp/nova-bridge-tests}
mkdir -p "$dest"
triplet=x86_64-w64-mingw32
cp "$SDLROOT/$triplet/bin/SDL2.dll" "$dest/"
"$triplet-g++-posix" -static -std=c++17 test_window.cpp -o "$dest/test_window.exe"
for test in test_windows test_mobile; do
"$triplet-g++-posix" -std=c++17 -O1 -static -DUNICODE -D_UNICODE -D_WIN32_WINNT=0x0601 \
    -I"$SDLROOT/$triplet/include/SDL2" "$test.cpp" -L"$SDLROOT/$triplet/lib" -l:libSDL2.dll.a -lwinmm -lcomdlg32 -lshell32 -ladvapi32 -lgdi32 -luser32 -lws2_32 -liphlpapi -lbcrypt -o "$dest/$test.exe"
done
