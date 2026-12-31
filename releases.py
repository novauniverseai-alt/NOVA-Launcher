"""Manual, side-by-side updates. Never launch downloaded programs."""
import hashlib
import json
import re
import tempfile
import threading
import urllib.request
from pathlib import Path

import vault

REPO='novauniverseai-alt/NOVA-Launcher'
VERSION=(0,22,1)
LIMIT=200*1024**2


def release(data):
    tag=data['tag_name']
    if not re.fullmatch(r'v?\d+\.\d+(?:\.\d+)?',tag):
        raise ValueError('Неизвестный номер выпуска')
    version=tag.lstrip('v')
    parts=tuple(map(int,version.split('.')))
    if parts+(0,)*(3-len(parts))<=VERSION+(0,):
        return dict(message='Новых выпусков нет')
    name='NOVA-'+version+'-Win7.zip'
    for asset in data.get('assets',[]):
        digest=asset.get('digest') or ''
        if asset['name']==name and re.fullmatch('sha256:[0-9a-f]{64}',digest):
            return dict(version=version,digest=digest[7:],url='https://github.com/'+REPO+'/releases/download/'+tag+'/'+name)
    body=data.get('body') or ''
    digest=re.findall(r'\b[0-9a-fA-F]{64}\b',body)
    if name in body and len(digest)==1:
        return dict(version=version,digest=digest[0].lower(),url='https://raw.githubusercontent.com/'+REPO+'/downloads-v'+version+'/'+name)
    return dict(message='Доступна '+version+'. Нет контрольной суммы для автоматической загрузки. Проверьте Releases на GitHub.')


def download(info,parent):
    digest=hashlib.sha256()
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'update.zip'
        with urllib.request.urlopen(info['url'],timeout=20) as stream,path.open('wb') as out:
            while True:
                chunk=stream.read(256*1024)
                if not chunk:
                    break
                if out.tell()+len(chunk)>LIMIT:
                    raise ValueError('Архив больше 200 МБ')
                digest.update(chunk)
                out.write(chunk)
        if digest.hexdigest()!=info['digest']:
            raise ValueError('Контрольная сумма не совпала. Установка отменена.')
        return vault.unpack(path,parent)


class Updater:
    def __init__(self):
        self.result={}
        self.info=None

    def request(self,action,parent):
        if action=='poll' or self.result.get('waiting'):
            return self.result
        if action not in ('check','download') or action=='download' and not self.info:
            raise ValueError('Сначала проверьте обновления')
        self.result=dict(waiting=True)

        def work():
            try:
                if action=='check':
                    self.info=None
                    url='https://api.github.com/repos/'+REPO+'/releases/latest'
                    with urllib.request.urlopen(url,timeout=12) as response:
                        data=release(json.loads(response.read(1024*1024)))
                    if 'url' in data:
                        self.info=data
                    self.result=data
                else:
                    dest=download(self.info,parent)
                    self.result=dict(message='Проверено и распаковано. Закройте NOVA и запустите NOVA.cmd из папки '+dest)
            except Exception as exc:
                self.result=dict(message='Ошибка обновления. '+str(exc))
        threading.Thread(target=work,daemon=True).start()
        return self.result
