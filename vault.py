"""Local save snapshots. Only traverse regular files in explicitly selected folders."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import tempfile
import time
import uuid
import zipfile


def checked(p):
    for entry in (p,*p.parents):
        if entry.is_symlink() or (entry.exists() and getattr(entry.lstat(),'st_file_attributes',0)&1024):
            raise ValueError('Выберите папку без ссылок и точек подключения')
    return p.resolve()


def separate(a,b):
    if a==b or a in b.parents or b in a.parents:
        raise ValueError('Папки должны быть раздельными')


def source(folder, data):
    p=checked(Path(folder))
    if not p.is_dir() or p==p.parent or p==Path.home().resolve():
        raise ValueError('Выберите отдельную папку сохранений игры')
    separate(p,data.resolve())
    return p


def files(root):
    total=0
    for p in root.rglob('*'):
        checked(p)
        if p.is_dir():
            continue
        if not p.is_file():
            raise ValueError('Недопустимый тип файла')
        total+=p.stat().st_size
        if total>512*1024**2:
            raise ValueError('Выберите папку сохранений до 512 МБ')
        yield p.relative_to(root)


def copy(src,dest):
    separate(src,dest)
    for rel in list(files(src)):
        target=dest/rel
        checked(target)
        target.parent.mkdir(exist_ok=True,parents=True)
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:
            tmp=Path(f.name)
        try:
            shutil.copy2(src/rel,tmp)
            tmp.replace(target)
        finally:
            tmp.unlink(missing_ok=True)


def slot(data,profile,game):
    if not all(re.fullmatch('[a-zA-Z0-9_-]+',s) for s in (profile,game)):
        raise ValueError('Недопустимый профиль или игра')
    return checked(data/'saves'/profile/game)


def versions(root):
    return sorted((p.name for p in root.glob('*') if re.fullmatch(r'\d{8}-\d{6}-[a-f0-9]{8}',p.name)
                   and p.is_dir() and checked(p).parent==root),reverse=True)


def snapshot(src,root,limit=5):
    root.mkdir(parents=True,exist_ok=True)
    name=time.strftime('%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:8]
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage=Path(tmp)/'partial'
        stage.mkdir()
        copy(src,stage)
        stage.rename(root/name)
    others=[n for n in versions(root) if n!=name]
    for old in others[max(1,int(limit))-1:]:
        shutil.rmtree(root/old)
    return name


def restore(src,root,name):
    if name not in versions(root):
        raise ValueError('Копия не найдена')
    snapshot(src,root,len(versions(root))+1)
    copy(root/name,src)


def verify(root):
    hashes=json.loads((root/'manifest.json').read_text('utf8'))
    bad=[]
    for key,value in hashes.items():
        p=root/key
        if root not in p.resolve().parents or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=value:
            bad.append(key)
    if bad:
        raise ValueError('Проверьте файлы — '+', '.join(bad[:8]))
    return str(len(hashes))+' файлов проверено'


def unpack(path,parent):
    with zipfile.ZipFile(path) as z,tempfile.TemporaryDirectory(dir=parent) as tmp:
        if sum(f.file_size for f in z.infolist())>750*1024**2:
            raise ValueError('Слишком большой архив')
        for name in z.namelist():
            if not name.startswith('NOVA7/') or '\\' in name or ':' in name or any(
                    part in ('','.','..') or part.endswith((' ','.')) or PureWindowsPath(part).is_reserved()
                    for part in name.split('/')):
                raise ValueError('Неверная структура архива')
        z.extractall(tmp)
        root=Path(tmp)/'NOVA7'
        verify(root)
        if not (root/'NOVA.cmd').is_file():
            raise ValueError('Нет NOVA.cmd')
        dest=parent/('NOVA-'+uuid.uuid4().hex[:8])
        root.rename(dest)
        return str(dest)
