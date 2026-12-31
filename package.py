"""Build a portable archive from the Windows embedded Python distribution.

Unpack Python 3.8.10 x86 into a staging directory. Install requirements.txt
into its lib subdirectory with pip --target. Pass the staging directory
and desired output path as arguments. An optional third argument points
to the directory with the compiled Bridge x86 and x64 subdirectories.
"""
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
runtime = Path(sys.argv[1])
assert (runtime/'lib/pygame/SDL2.dll').exists()
bridge_files={}
if len(sys.argv)>3:
    out=Path(sys.argv[3])
    for arch, machine in [('x86',0x14c),('x64',0x8664)]:
        for name in ['NOVABridge.exe','ViGEmClient.dll','SDL2.dll']:
            file=out/arch/name
            content=file.read_bytes()
            pos=int.from_bytes(content[60:64],'little')
            assert content[pos:pos+6]==b'PE\0\0'+machine.to_bytes(2,'little'), file
            if name.endswith('.exe'):
                assert b'test-result.txt' not in content
            bridge_files[arch+'/'+name]=file
    for name in ['NOVABridge.cmd','NOVA-Pad.cmd','Install-Bridge.cmd','LICENSE-ViGEmClient.txt','LICENSE-SDL.txt','README.txt']:
        bridge_files[name]=root/'bridge'/name
    bridge_files['COPYING']=root/'COPYING'
    with ZipFile(Path(sys.argv[2]).parent/'NOVA-Bridge-3.2-Win7.zip','w',ZIP_DEFLATED) as standalone:
        for name,file in bridge_files.items():
            standalone.write(file,'Bridge/'+name)
with ZipFile(sys.argv[2],'w',ZIP_DEFLATED,compresslevel=1) as z:
    if bridge_files:
        z.write(root/'bridge'/'NOVA+Bridge.cmd','NOVA7/NOVA+Bridge.cmd')
        for name,file in bridge_files.items():
            z.write(file,'NOVA7/Bridge/'+name)
    for p in (root/'visuals').glob('*.webp'):
        z.write(p,'NOVA7/visuals/'+p.name)
    for p in root.iterdir():
        if p.is_file() and p.suffix in {'.py','.js','.html','.css','.txt','.cmd'} or p.name=='COPYING':
            z.write(p,'NOVA7/'+p.name)
    for p in runtime.rglob('*'):
        rel = p.relative_to(runtime)
        if not p.is_file() or '__pycache__' in rel.parts or p.name=='python38._pth':
            continue
        if len(rel.parts)>1 and rel.parts[1].startswith('pygame') and p.name!='SDL2.dll':
            continue
        if rel.parts[:2]==('lib','bin') or rel.parts[:2]==('lib','include'):
            continue
        if rel.parts[:2] == ('lib','PyQt5'):
            modules = 'Core Gui Widgets Network WebSockets WebChannel WebEngineCore WebEngineWidgets PrintSupport Positioning Qml QmlModels QmlWorkerScript Quick QuickWidgets Svg'.split()
            if len(rel.parts)==3:
                if not (p.name=='__init__.py' or p.name.startswith('sip.') or p.name in {'Qt'+m+'.pyd' for m in modules}):
                    continue
            elif rel.parts[2]!='Qt5':
                continue
            elif rel.parts[3]=='bin':
                if p.name.startswith('Qt5') and p.name not in {'Qt5'+m+'.dll' for m in modules}:
                    continue
            elif rel.parts[3]=='plugins':
                if rel.parts[4] not in ('platforms','styles','imageformats','iconengines','printsupport'):
                    continue
            elif rel.parts[3]=='translations':
                if p.name not in ('en-US.pak','ru.pak','qtbase_ru.qm'):
                    continue
            elif rel.parts[3]!='resources':
                continue
        z.write(p,'NOVA7/runtime/'+rel.as_posix())
    z.writestr('NOVA7/runtime/python38._pth','python38.zip\r\n.\r\nlib\r\n..\r\nimport site\r\n')
    z.writestr('NOVA7/runtime/lib/pygame/NOTICE.txt',"""SDL2.dll from the pygame 2.5.2 Windows distribution.
Simple DirectMedia Layer - https://www.libsdl.org/
Copyright (C) 1997-2025 Sam Lantinga <slouken@libsdl.org>

This software is provided 'as-is', without any express or implied
warranty. In no event will the authors be held liable for any damages
arising from the use of this software.

Permission is granted to anyone to use this software for any purpose,
including commercial applications, and to alter it and redistribute it
freely, subject to the following restrictions:

1. The origin of this software must not be misrepresented; you must not
   claim that you wrote the original software. If you use this software
   in a product, an acknowledgment in the product documentation would be
   appreciated but is not required.
2. Altered source versions must be plainly marked as such, and must not be
   misrepresented as being the original software.
3. This notice may not be removed or altered from any source distribution.
""")
with ZipFile(sys.argv[2]) as z:
    assert z.testzip() is None
    for name in ['pythonw.exe','python38.dll','lib/pygame/SDL2.dll','lib/PyQt5/Qt5/bin/QtWebEngineProcess.exe','lib/PyQt5/Qt5/plugins/platforms/qwindows.dll','lib/PyQt5/QtWebEngineWidgets.pyd','lib/PIL/_imaging.cp38-win32.pyd']:
        with z.open('NOVA7/runtime/'+name) as f:
            header = f.read(1024)
            pos = int.from_bytes(header[60:64],'little')
            assert header[pos:pos+6]==b'PE\0\0L\x01', name
import json, hashlib
with ZipFile(sys.argv[2]) as z:
    manifest={name[6:]:hashlib.sha256(z.read(name)).hexdigest() for name in z.namelist()}
with ZipFile(sys.argv[2],'a',ZIP_DEFLATED) as z:
    z.writestr('NOVA7/manifest.json',json.dumps(manifest))
