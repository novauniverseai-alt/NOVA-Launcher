#!/bin/bash
set -eu
cd "$(dirname "$0")"
: "${SDLROOT:?Point SDLROOT to SDL2-2.30.12 MinGW development kit}"
: "${VGROOT:?Point VGROOT to ViGEmClient x86 and x64 folders}"
dest=${DEST:-/tmp/nova-bridge-build}
for arch in "${@:-x64}"; do
    case "$arch" in x86) triplet=i686-w64-mingw32;; x64) triplet=x86_64-w64-mingw32;; *) exit 2;; esac
    mkdir -p "$dest/$arch"
    dir="$dest/$arch"
    cp "$SDLROOT/$triplet/bin/SDL2.dll" "$VGROOT/$arch/ViGEmClient.dll" "$dir/"
    "${triplet}-windres" --preprocessor=cat icon.rc -O coff -o "$dest/$arch-icon.o"
    "${triplet}-g++-posix" -std=c++17 -O2 -Wall -Wextra -Wno-cast-function-type -static -s -municode -mwindows -DUNICODE -D_UNICODE -D_WIN32_WINNT=0x0601 ${CXXFLAGS:-} \
        -I"$SDLROOT/$triplet/include/SDL2" main.cpp "$dest/$arch-icon.o" -L"$SDLROOT/$triplet/lib" -l:libSDL2.dll.a -lwinmm -lcomdlg32 -lshell32 -ladvapi32 -lgdi32 -luser32 -lws2_32 -liphlpapi -lbcrypt -o "$dir/NOVABridge.exe"
done
