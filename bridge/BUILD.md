# NOVA Bridge

Windows 7 SP1, C++17, MinGW-w64 POSIX, SDL2, ViGEmClient. The program runs in the user session. There is no driver installation in this build. See README.txt for the hardware test plan.

Download [SDL 2.30.12 MinGW development kit](https://www.libsdl.org/release/SDL2-devel-2.30.12-mingw.tar.gz) and [Nefarius.ViGEm.Client 1.16.150](https://api.nuget.org/v3-flatcontainer/nefarius.vigem.client/1.16.150/nefarius.vigem.client.1.16.150.nupkg) into a separate dependencies folder. The Python helper verifies the pinned NuGet package and both native resource hashes. It does not run the package. The Windows driver is separate.

Run from this directory under Linux with the MinGW tools in PATH.

```sh
export DEPS=/tmp/bridge-deps
echo "dddafbf0705a8cbe1f97c69680886ce147ed4d38f1d04e03523681298e081b0f  $DEPS/SDL2-devel-2.30.12-mingw.tar.gz" | sha256sum -c -
tar xzf "$DEPS/SDL2-devel-2.30.12-mingw.tar.gz" -C "$DEPS"
export SDLROOT="$DEPS/SDL2-2.30.12" VGROOT="$DEPS/client"
python3 prepare_client.py "$DEPS/nefarius.vigem.client.1.16.150.nupkg" "$VGROOT"
g++ -std=c++17 -O2 test_input.cpp -o /tmp/test-input && /tmp/test-input
bash build.sh x86 x64
DEST=/tmp/bridge-test CXXFLAGS=-DBRIDGE_TEST bash build.sh x64
```

Output is in /tmp/nova-bridge-build. Only run the test executable in a disposable Wine prefix with no real controllers. It uses SDL virtual input, exercises config persistence and writes test-result.txt. Copy the two architecture directories together with Install-Bridge.cmd, NOVA-Pad.cmd, NOVABridge.cmd, COPYING, README.txt and the licenses. For an integrated distribution put them under NOVA7/Bridge and put NOVA+Bridge.cmd next to NOVA.cmd. To build the launcher see ../package.py. The source is licensed under the repository GPLv3 terms with separate dependency notices included.

## Standalone input checks

Run `bash test_windows.sh` with SDLROOT exported. From /tmp/nova-bridge-tests run
`wine64 test_windows.exe` on an isolated test desktop with no physical gamepads.
The harness uses a virtual SDL controller and a separate two-window app. It
checks actual mouse and keyboard messages and an Alt+F4 through WM_CLOSE.
The virtual Xbox bus API is simulated for the slot retention checks. Test the
signed bus separately on real Windows. Run `python3 package.py /path/to/win7
/path/to/output/NOVA-0.22.1-Win7.zip /tmp/nova-bridge-build` from
the launcher directory to package both variants and produce the manifest.
