import base64, ctypes, io, json, os, subprocess, threading, time, uuid
from pathlib import Path

import vault, sys
import console
import display
import weblinks
import android_apps
from artstore import ArtworkStore, artwork

CATALOG = {
    'spark': ('Искра', 60, 'Платформер'),
    'coil': ('Мятная змейка', 0, 'Аркада'),
    'prism': ('Призма', 30, 'Головоломка'),
    'universe': ('NOVA Universe', 0, 'Веб-приложение'),
    'chip8': ('CHIP-8', 0, 'Эмулятор'),
    'turbo': ('Turbo Road', 0, 'Гонки'),
    'defender': ('Star Defender', 10, 'Космос'),
    'neon': ('Neon Pong', 0, 'Спорт'),
    'bricks': ('Brick Storm', 0, 'Аркада'),
    'skyjump': ('Sky Jump', 0, 'Полёт'),
    'arena': ('Pixel Warriors', 10, 'Арена'),
    'spark2': ('Искра 2', 20, 'Платформер'),
    'fusion': ('Слияние', 0, 'Головоломка'),
    'mines': ('Minefield', 0, 'Логика'),
    'cyber': ('Cyber Run', 0, 'Раннер'),
    'drift': ('Neon Drift', 0, 'Гонки'),
    'tanks': ('Nova Tanks', 0, 'Дуэль'),
    'football': ('Pixel Football', 0, 'Спорт'),
    'dungeon': ('Dungeon Quest', 0, 'Приключение'),
    'night': ('Night Escape', 0, 'Приключение'),
    'blocks': ('Block World', 0, 'Песочница'),
    'colony': ('Space Colony', 0, 'Стратегия'),
    'spark3': ('Искра 3', 0, 'Платформер'),
}
ALLOWANCE = 90


def credits(owned,days=None):
    return ALLOWANCE + 5*sum(t>=300 for t in (days or {}).values()) + 10*sum(v.get("best",0)>0 and k not in ("spark","prism","coil") for k,v in owned.items()) - sum(price for key, (_, price, _) in CATALOG.items() if key in owned)


GAME_ENV = os.environ.copy()
ROOT = Path(__file__).resolve().parent
DATA = Path(os.getenv('LOCALAPPDATA', Path.home())) / 'NOVA'
WIN7=sys.platform=='win32' and sys.getwindowsversion()[:2]==(6,1)
DEFAULT = dict(compat=WIN7,devices={},copies=5,uiSize=100,showFps=False,animated=True,slots={},mode='classic',scale='native',arcadeMode='inside',arcadeScale=100,full=True, motion='normal', color='#aa93ff', swap=False, dead=45, sort='recent', pad=True,
               theme='galaxy',quality='standard',layout='row',sound=True,bridgePad=True,
               idle=5,buttons={},center=[0,0],cursor=False,overlay=False,boot=True, fps=30)


def style_fields(g):
    return dict(shape=g.get('shape') if g.get('shape') in ('original','round','square','circle','star','hex','diamond') else 'original',
                zoom=max(35,min(150,int(g.get('zoom',100)))),radius=max(0,min(50,int(g.get('radius',22)))),
                fit='cover' if g.get('fit')=='cover' else 'contain')


def identity(g):
    if g.get('kind')=='android':
        return 'android',g['package']
    if g.get('kind')=='web':
        return 'web',g['url']
    return 'exe',os.path.normcase(g['exe']),os.path.normcase(g.get('rom',''))


def validate(g):
    if g.get('kind')=='android':
        name=str(g.get('name','')).strip()[:80]
        if not name:
            raise ValueError('Введите название приложения')
        return dict(kind='android',package=android_apps.package_id(g.get('package')),
                    name=name,platform='Android',category='Приложения',description=str(g.get('description',''))[:512])
    if g.get('kind')=='web':
        return weblinks.card(g)
    exe = Path(g['exe'].strip().strip('"'))
    if not exe.is_absolute() or exe.suffix.lower() != '.exe' or not exe.is_file():
        raise ValueError('Укажите полный путь к существующему .exe')
    folder = Path(g['folder'].strip().strip('"') or exe.parent)
    if not folder.is_absolute() or not folder.is_dir():
        raise ValueError('Рабочая папка не найдена')
    if not g['name'].strip():
        raise ValueError('Введите название')
    rom = g.get('rom','').strip().strip('"')
    if rom and (not Path(rom).is_absolute() or not Path(rom).is_file()):
        raise ValueError('Проверьте путь к файлу игры для эмулятора')
    extra={k:str(g.get(k,''))[:512] for k in ('args','category','description','platform')}
    return dict(**display.options(g),**extra,rom=rom,name=g['name'].strip()[:80], exe=str(exe), folder=str(folder))


def command(game):
    cmd=[game['exe']]
    if os.name=='nt':
        return (subprocess.list2cmdline(cmd)+' '+game.get('args','')+
                (' '+subprocess.list2cmdline([game['rom']]) if game.get('rom') else '')).strip()
    import shlex
    return cmd+shlex.split(game.get('args',''))+([game['rom']] if game.get('rom') else [])


def missing(g):
    if g.get('kind')=='android':
        return False
    if g.get('kind')=='web':
        return False
    return not (Path(g['exe']).is_file() and Path(g['folder']).is_dir() and
                (not g.get('rom') or Path(g['rom']).is_file()))


class Library:
    def __init__(self, directory):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / 'library.json'
        self.artwork=ArtworkStore(directory)
        self.state = dict(games=[], prefs=DEFAULT.copy())
        if not self.path.exists() and sys.platform=='win32':
            ram=console.monitor(directory).get('ram')
            if ram and ram<=2.5:
                self.state['prefs'].update(quality='eco',motion='off',animated=False,boot=False)
        if self.path.exists():
            try:
                self.state = self.artwork.read(self.path)
            except (ValueError,UnicodeError):
                self.state=self.artwork.read(self.path.with_suffix('.bak'))
                self.path.replace(directory/('damaged-'+uuid.uuid4().hex+'.json'))
                self.path.write_text(json.dumps(self.state),'utf8')
                (directory/'repair.log').write_text('Восстановлена предыдущая копия библиотеки','utf8')
            before=directory/'library-before-0.16.json'
            if self.state.get('version') not in ('0.16','0.17','0.18','0.19','0.20','0.21','0.22','0.22.1') and not before.exists():
                import shutil
                shutil.copyfile(self.path,before)
            original=directory/'library-before-0.13.json'
            if 'uiSize' not in self.state.get('prefs',{}) and not original.exists():
                import shutil
                shutil.copyfile(self.path,original)
            backup=directory/'library-before-0.9.json'
            if 'player' not in self.state and not backup.exists():
                import shutil
                shutil.copyfile(self.path,backup)
            self.state['prefs'] = {**DEFAULT, **self.state['prefs']}
            assert isinstance(self.state['games'], list)
        self.state.setdefault('player',dict(id='main',name='Игрок 1',avatar='✦'))
        self.state.setdefault('others',[])
        self.selection_path=directory/'selection.json'
        try:
            marker=json.loads(self.selection_path.read_text('utf8'))
            if (marker['player']==self.state['player']['id'] and self.path.exists()
                    and marker['revision']==self.path.stat().st_mtime_ns):
                self.state['selected']=marker['id']
        except (OSError,ValueError,KeyError,TypeError):
            pass
        self.safe=os.getenv('NOVA_SAFE')=='1'
        self.started=0
        self.arcade=None
        self.pads=[]
        self.pad_error=''
        self.pad_reset=threading.Event()
        self.connected=False
        self.scan_result=None
        self.autorun=console.startup()
        self.lock = threading.RLock()
        self.current = None
        self.images = {}
        self.remote=None
        self.updater=None
        self.driver_manager=None
        self.android_job=None
        self.android_player=None
        self.apk_choice=None
        self.clock=None

    def _commit(self, **changes):
        updated = {**self.state, **changes, 'version':'0.22.1'}
        if 'others' not in changes:
            before=self.state['games']+list(self.state.get('owned',{}).values())
            after=updated['games']+list(updated.get('owned',{}).values())
            delta=sum(g['seconds'] for g in after)-sum(g['seconds'] for g in before)
            if delta>0 and len(before)==len(after):
                day=time.strftime('%Y-%m-%d')
                days=updated.get('days',{})
                updated['days']={**days,day:days.get(day,0)+delta}
        games=updated['games']+list(updated.get('owned',{}).values())
        unlocked=set(updated.get('unlocked',[]))
        count=sum(bool(g.get('last')) for g in games)
        if count: unlocked.add('first')
        if count>=5: unlocked.add('five')
        if len(games)>=10: unlocked.add('ten')
        if updated.get('designed'): unlocked.add('design')
        if self.connected: unlocked.add('pad')
        updated['unlocked']=sorted(unlocked)
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.artwork.pack(updated),ensure_ascii=False), 'utf8')
        if self.path.exists():
            import shutil
            shutil.copyfile(self.path, self.path.with_suffix('.bak'))
        tmp.replace(self.path)
        self.state = updated

    def _snapshot(self):
        out={k:v for k,v in self.state.items() if k not in ('others','games')}
        out['safe']=self.safe
        if self.safe:
            out.update(prefs=dict(DEFAULT,quality='eco',motion='off',full=False,boot=False),brand='NOVA',logo='',photo='',background='',movie=False)
        out['games']=[dict(g,missing=missing(g)) for g in self.state['games']]
        owned=self.state.get('owned',{})
        out['credits']=credits(owned,self.state.get('days'))
        out['leaders']={k:sorted([[p['player']['name'],p['owned'][k]['best']] for p in [self.state]+self.state['others'] if k in p.get('owned',{})], key=lambda a:-a[1])[:3] for k in CATALOG}
        out['catalog']=[dict(id=key,name=name,price=price,genre=genre) for key,(name,price,genre) in CATALOG.items()]
        for key,stats in owned.items():
            if not stats.get('installed',True): continue
            name,_,genre=CATALOG[key]
            out['games'].append(dict(stats,id=key,name=name,builtin=True,platform='NOVA',category=genre,missing=False))
        if self.clock:
            key,stamp=self.clock
            out['timer']=key
            out['asOf']=time.time()
            for g in out['games']:
                if g['id']==key:
                    g['seconds']+=max(0,int(time.monotonic()-stamp))
        return dict(out,current=self.current,started=self.started,autorun=self.autorun,
                    profiles=[x['player'] for x in self.state['others']],connected=self.connected)

    def _profile(self,arg):
        if self.current:
            raise ValueError('Сначала закройте игру')
        self.checkpoint(True)
        if self.remote:
            self.remote.stop.set()
        self.apk_choice=None
        old={k:v for k,v in self.state.items() if k!='others'}
        other=self.state['others']
        if arg.get('id'):
            new=next(x for x in other if x['player']['id']==arg['id'])
            other=[x for x in other if x is not new]
        else:
            name=arg['name'].strip()[:24]
            if not name:
                raise ValueError('Введите имя')
            player=dict(name=name,avatar=arg['avatar'][:4],id=uuid.uuid4().hex)
            if arg.get('rename'):
                self._commit(player=dict(player,id=old['player']['id'],title=old['player'].get('title','')))
                return
            new=dict(player=player,prefs=DEFAULT.copy(),games=[dict(g,autoSave=False,saveDir='',fav=False,last=0,seconds=0,plays=0) for g in old['games']])
        new=dict(new,prefs={**DEFAULT,**new['prefs']},others=other+[old])
        toggle=any(old['prefs'][k]!=new['prefs'][k] for k in ('full','compat'))
        self._commit(**dict(dict(selected='',android={},gs={},designed=False,unlocked=[],owned={},wish=[],days={},order=[],brand='NOVA',logo='',photo='',background='',movie=False),**new))
        if toggle:
            window.toggle_fullscreen()

    def _import(self,path):
        if Path(path).stat().st_size>50*1024**2:
            raise ValueError('Файл больше 50 МБ')
        entries=json.loads(Path(path).read_text('utf8'))['games']
        games=self.state['games'].copy()
        for g in entries:
            clean=validate(g)
            if any(identity(x)==identity(clean) for x in games):
                continue
            for key in ('image','wall'):
                raw=g.get(key,'')
                if raw:
                    clean[key]=artwork(io.BytesIO(base64.b64decode(raw.split(',',1)[1],validate=True)),key=='wall')
                else:
                    clean[key]=''
            games.append(dict(**clean,**style_fields(g),id=uuid.uuid4().hex,fav=bool(g.get('fav')),seconds=max(0,int(g.get('seconds',0))),last=0,review=True))
        self._commit(games=games)


    def _change(self, key, **changes):
        self._commit(games=[{**g, **changes} if g['id']==key else g for g in self.state['games']])

    def checkpoint(self,stop=False):
        """Record only the uncredited interval, even after edits or a slow frame."""
        with self.lock:
            if not self.clock:
                return
            key,stamp=self.clock
            delta=max(0,int(time.monotonic()-stamp))
            if delta:
                owned=self.state.get('owned',{})
                if key in owned:
                    self._commit(owned={**owned,key:dict(owned[key],seconds=owned[key]['seconds']+delta)})
                else:
                    g=next((g for g in self.state['games'] if g['id']==key),None)
                    if g:
                        self._change(key,seconds=g['seconds']+delta)
            self.clock=None if stop else (key,stamp+delta)

    def open_frame(self,address='',key=None):
        if self.safe or self.current or self.arcade:
            raise ValueError('Браузер доступен из библиотеки в обычном режиме')
        url=weblinks.address(address) if address else ''
        if key:
            self.checkpoint(True)
        window.open_browser(url,key)
        if key:
            self.clock=(key,time.monotonic())

    def gs_action(self,op,slot):
        if slot not in ('steam','torrent'):
            raise ValueError('Неизвестная программа GS')
        if self.safe or self.current or self.arcade:
            raise ValueError('Откройте GS из библиотеки в обычном режиме')
        paths=self.state.get('gs',{}).copy()
        if op=='gsClear':
            paths.pop(slot,None)
        else:
            value=window.pick('gs') if op=='gsPick' else paths.get(slot)
            if not value and op=='gsPick':
                return None
            path=Path(value or '')
            if not path.is_absolute() or path.suffix.lower() not in ('.exe','.lnk') or not path.is_file():
                raise ValueError('Выберите существующий EXE или ярлык Windows (.lnk)')
            if path.suffix.lower()=='.lnk':
                target=Path(window.shortcut_target(str(path)))
                if not target.is_absolute() or target.suffix.lower()!='.exe' or not target.is_file():
                    raise ValueError('Ярлык должен указывать на существующий EXE')
            if op=='gsLaunch':
                if path.suffix.lower()=='.lnk':
                    # Let Windows apply the shortcut's arguments and working directory.
                    os.startfile(str(path))
                else:
                    subprocess.Popen([str(path)],cwd=str(path.parent),env=GAME_ENV)
                return True
            paths[slot]=str(path)
        self._commit(gs=paths)
        return paths

    def arcade_save(self,arg,finish):
        if not self.arcade or arg['id']!=self.arcade[0]:
            raise ValueError('Нет активной игры')
        key,start=self.arcade
        owned=self.state['owned']
        prev=owned[key]
        elapsed=max(0,min(round(time.monotonic()-start),round(arg['time'])))
        record=dict(prev,seconds=prev['seconds']+max(0,elapsed-self.paid),plays=prev['plays']+int(not self.played),
                    last=time.time(),best=max(prev['best'],int(arg['score'])))
        self._commit(owned={**owned,key:record},selected=key)
        self.paid=max(self.paid,elapsed)
        self.played=True
        if finish:
            self.arcade=None

    def rom_catalog(self,platform):
        exts={'NES':'nes','SNES':'sfc smc','Mega Drive':'md gen','PS1':'cue chd pbp','PS2':'iso chd',
              'PSP':'iso cso','Game Boy Advance':'gba','Nintendo 64':'n64 z64 v64','Game Boy':'gb gbc'}
        formats=exts[platform].split()
        exe=window.pick('exe')
        if not exe:
            return None
        path=window.pick('folder')
        if not path:
            return None
        games=list(self.state['games'])
        known={identity(g) for g in games}
        count=0
        for base,dirs,names in os.walk(path):
            dirs[:]=[d for d in dirs if not d.startswith('.') and not (getattr((Path(base)/d).lstat(),'st_file_attributes',0)&1024)]
            if len(Path(base).relative_to(path).parts)>=4:
                dirs.clear()
            for name in sorted(names):
                rom=Path(base)/name
                if rom.suffix.lower()[1:] not in formats or not rom.is_file():
                    continue
                g=validate(dict(exe=exe,folder='',rom=str(rom),name=rom.stem,platform=platform,category=platform))
                if identity(g) in known:
                    continue
                known.add(identity(g))
                img=''
                for ext in ['.png','.jpg','.webp','.ico']:
                    if rom.with_suffix(ext).is_file():
                        try:
                            img=artwork(rom.with_suffix(ext))
                        except (OSError,ValueError):
                            continue
                        break
                games.append(dict(g,id=uuid.uuid4().hex,seconds=0,last=0,fav=False,image=img,wall=''))
                count+=1
                if count>=100:
                    break
            if count>=100:
                break
        if not count:
            raise ValueError('Новых игр нет. Форматы — '+', '.join(formats))
        self._commit(games=games)
        return dict(self._snapshot(),added=count)

    def _android(self,op,arg):
        if self.safe or self.current or self.arcade:
            raise ValueError('Откройте Android в обычном режиме и закройте активную игру')
        if op=='apkPoll' or op=='apkCancel':
            job=self.android_job
            if not job:
                raise ValueError('Нет операции Android')
            if op=='apkCancel' and not job.done.is_set():
                job.player.stop.set()
            if not job.done.is_set():
                return dict(androidPending=True,message=job.message)
            self.android_job=None
            if job.error:
                raise ValueError(job.error)
            if job.player.stop.is_set():
                raise ValueError('Ожидание отменено. Проверьте состояние приложения в LDPlayer.')
            game=job.game
            if job.apk:
                old=next((g for g in self.state['games'] if identity(g)==identity(game)),None)
                if old:
                    self._change(old['id'],review=False,name=game['name'])
                    key=old['id']
                else:
                    key=uuid.uuid4().hex
                    card=dict(game,id=key,image='',wall='',fav=False,seconds=0,last=0)
                    self._commit(games=self.state['games']+[card],selected=key)
                return dict(self._snapshot(),saved=key,androidNotice=job.message)
            player=job.player
            self.checkpoint(True)
            self.android_player=player
            self._pid=player.pid
            self.current=game['id']
            self.clock=(self.current,time.monotonic())
            self.started=time.time()
            self.state['selected']=self.current
            try:
                window.launch(player.pid,dict(display.options(dict(mode='classic',size='native')),androidWindow=player.hwnd))
                threading.Thread(target=self._wait,args=(game,player),daemon=True).start()
            except Exception:
                self.android_player=self.current=self.clock=None
                window.restore()
                raise
            return self._snapshot()
        config=self.state.get('android',{})
        if op=='apkEngine':
            path=window.pick('android')
            if not path:
                return None
            config=dict(path=str(android_apps.engine(path)),index=config.get('index',0))
            self._commit(android=config)
            return config
        if op=='apkIndex':
            config=dict(config,index=android_apps.instance(arg))
            self._commit(android=config)
            return config
        if op=='apkPick':
            self.apk_choice=None
            path=window.pick('apk')
            if not path:
                return None
            self.apk_choice=android_apps.inspect_apk(path)
            return self.apk_choice
        apk=None
        if op=='apkInstall':
            apk=self.apk_choice
            if not apk or apk['package']!=arg.get('package'):
                raise ValueError('Выберите APK заново')
            game=validate(dict(kind='android',package=apk['package'],name=arg['name']))
        else:
            game=arg
        player=android_apps.Player(config,game['package'],GAME_ENV)
        job=android_apps.Job(player,game,apk)
        threading.Thread(target=job.run,daemon=True).start()
        self.android_job=job
        self.apk_choice=None
        return dict(androidPending=True,message=job.message)

    def request(self, op, arg=None):
        try:
            with self.lock:
                if self.android_job and op not in ('apkPoll','apkCancel','padStatus','get','monitor','discard','remember'):
                    raise ValueError('Дождитесь завершения операции Android')
                if op in ('apkEngine','apkIndex','apkPick','apkInstall','apkCancel','apkPoll'):
                    return self._android(op,arg)
            if op=='browser':
                self.open_frame(arg)
                return True
            if op in ('gsPick','gsClear','gsLaunch'):
                with self.lock:
                    return self.gs_action(op,arg)
            if op=='driver':
                if self.safe:
                    raise ValueError('Управление драйвером отключено в безопасном режиме')
                if arg in ('install','update','remove') and (self.current or self.arcade or self.clock):
                    raise ValueError('Перед изменением драйвера завершите игру или веб-сеанс.')
                if self.driver_manager is None:
                    from driver import DriverManager
                    self.driver_manager=DriverManager(self.path.parent)
                return self.driver_manager.request(arg)
            if op=='release':
                if self.safe:
                    raise ValueError('Недоступно в безопасном режиме')
                if self.updater is None:
                    from releases import Updater
                    self.updater=Updater()
                return self.updater.request(arg,ROOT.parent)
            if op=='phone':
                if self.safe:
                    raise ValueError('Недоступно в безопасном режиме')
                if arg=='stop' and self.remote:
                    self.remote.stop.set()
                if arg is True and not (self.remote and self.remote.active()):
                    from remote import Remote
                    self.remote=Remote(window.evaluate_js)
                if self.remote and self.remote.active():
                    return dict(address=self.remote.address,pin=self.remote.pin)
                return dict(address='')
            if op=='webForm':
                window.start_website()
                return True
            if op=='cancelForm':
                window.stop_website()
                return True
            if op=='sensors':
                return console.sensors()
            if op=='monitor':
                return console.monitor(self.path.parent)
            if op in ('padReset','bridgeStart','mobilePad','padStatus'):
                from pad import bridge_window
                hwnd=bridge_window()
                modern=bool(hwnd and ctypes.windll.user32.GetPropW(ctypes.c_void_p(hwnd),'NovaBridgeV3'))
                if op=='padStatus':
                    return dict(pads=self.pads,error=self.pad_error,bridge='ready' if modern else 'old' if hwnd else 'off')
                if self.safe or self.current or self.arcade:
                    raise ValueError('Вернитесь в библиотеку в обычном режиме')
                if op in ('bridgeStart','mobilePad'):
                    if hwnd and op=='mobilePad':
                        if not modern:raise ValueError('Завершите старый Bridge в трее и откройте NOVA Pad заново.')
                        if not ctypes.windll.user32.PostMessageW(ctypes.c_void_p(hwnd),0x111,505,0):
                            raise OSError('Откройте Bridge в трее и выберите вкладку «Телефон»')
                        return True
                    if hwnd:
                        raise ValueError('Bridge уже запущен. Проверьте значок в трее.')
                    arch='x64' if os.getenv('PROCESSOR_ARCHITEW6432') or os.getenv('PROCESSOR_ARCHITECTURE')=='AMD64' else 'x86'
                    exe=ROOT/'Bridge'/arch/'NOVABridge.exe'
                    if sys.platform!='win32' or not exe.is_file():
                        raise ValueError('Распакуйте комплект NOVA с Bridge для Windows')
                    params=[str(exe)]+(['--phone'] if op=='mobilePad' else [])
                    subprocess.Popen(params,cwd=str(exe.parent),env=GAME_ENV)
                elif modern:
                    ctypes.windll.user32.PostMessageW(ctypes.c_void_p(hwnd),0x111,504,0)
                self.pad_reset.set()
                return True
            if op=='pads':
                return self.pads
            if op=='volume':
                console.volume(arg)
                return True
            if op=='scan':
                path=window.pick('folder')
                if not path:
                    return None
                self.scan_result=None
                def worker():
                    self.scan_result=console.scan(path)
                threading.Thread(target=worker,daemon=True).start()
                return True
            if op=='results':
                return self.scan_result
            if op=='trimIcon':
                if not isinstance(arg,str) or not arg.startswith('data:image/png;base64,'):
                    raise ValueError('Сначала выберите изображение')
                img=artwork(io.BytesIO(base64.b64decode(arg.split(',',1)[1],validate=True)))
                self.images[img]=True
                return img
            if op=='icon':
                if Path(arg).suffix.lower()!='.exe' or not Path(arg).is_file():
                    raise ValueError('Сначала выберите программу')
                img=console.icon(arg)
                self.images[img]=True
                return img
            if op == 'pick':
                path = window.pick(arg)
                if not path:
                    return None
                if arg in ('image','wall'):
                    img = artwork(path,arg=='wall')
                    self.images[img]=True
                    return img
                return path
            with self.lock:
                games = self.state['games']
                if op=='discard':
                    self.images.clear()
                    return True
                if self.clock and not self.current and (op=='recover' or op in ('delete','removeArcade') and self.clock[0]==arg):
                    self.checkpoint(True)
                    games=self.state['games']
                owned=self.state.get('owned',{})
                if self.arcade and op not in ('finish','checkpoint','get','remember'):
                    raise ValueError('Сначала завершите встроенную игру')
                if op=='stopWeb' and not self.current:
                    self.checkpoint(True)
                elif op=='universe':
                    if self.current or 'universe' not in owned or not owned['universe'].get('installed',True):
                        raise ValueError('Сначала добавьте NOVA Universe')
                    self.open_frame('https://nova-universe-ai.vercel.app/','universe')
                    prev=self.state['owned']['universe']
                    self._commit(owned={**self.state['owned'],'universe':dict(prev,last=time.time(),plays=prev['plays']+1)},selected='universe')
                elif op=='branding':
                    logo=self.state.get('logo','')
                    if arg.get('reset'):
                        logo=''
                    elif arg.get('choose'):
                        path=window.pick('image')
                        if path:
                            logo=artwork(path)
                    self._commit(logo=logo,brand=arg['name'].strip()[:18] or 'NOVA')
                elif op=='customize':
                    key=arg['id']
                    old=owned.get(key) or next(g for g in games if g['id']==key)
                    changes=style_fields(arg)
                    changes['description']=str(arg.get('description',''))[:512]
                    for k in ('image','wall'):
                        raw=arg.get(k,'')
                        if raw and raw!=old.get(k) and raw not in self.images:
                            raise ValueError('Выберите изображение заново')
                        changes[k]=raw
                    if key in owned:
                        self._commit(owned={**owned,key:dict(old,**changes)})
                    else:
                        self._change(key,**changes)
                    self.images.clear()
                elif op=='chip':
                    path=window.pick('chip')
                    if not path:
                        return None
                    if not 2<=Path(path).stat().st_size<=3584:
                        raise ValueError('Поддерживаются программы CHIP-8 до 3584 байт')
                    return list(Path(path).read_bytes())
                elif op=='romCatalog':
                    return self.rom_catalog(arg)
                elif op=='gallery':
                    folder=self.path.parent/'Screenshots'
                    return [dict(name=p.stem,image=artwork(p,True)) for p in sorted(folder.glob('NOVA-*.png'),reverse=True)[int(arg):int(arg)+4]]
                elif op=='music':
                    path=window.pick('music')
                    if not path:
                        return None
                    p=Path(path)
                    if p.suffix.lower() not in ('.wav','.ogg') or p.stat().st_size>16*1024**2:
                        raise ValueError('Выберите OGG или WAV до 16 МБ')
                    return dict(name=p.stem,src='data:audio/'+p.suffix[1:].lower()+';base64,'+base64.b64encode(p.read_bytes()).decode())
                elif op=='saves':
                    if self.current:
                        raise ValueError('Сначала закройте игру')
                    g=next(g for g in games if g['id']==arg['id'] and g.get('kind')!='web')
                    root=vault.slot(self.path.parent,self.state['player']['id'],g['id'])
                    action=arg['action']
                    if action=='select':
                        path=window.pick('folder')
                        if path:
                            self._change(g['id'],saveDir=str(vault.source(path,self.path.parent)),autoSave=False)
                    elif action=='auto':
                        self._change(g['id'],autoSave=not g.get('autoSave'))
                    elif action=='list':
                        return vault.versions(root)
                    else:
                        src=vault.source(g['saveDir'],self.path.parent)
                        if action=='snapshot':
                            vault.snapshot(src,root,self.state['prefs']['copies'])
                        elif action=='restore':
                            vault.restore(src,root,arg['version'])
                        elif action=='usb':
                            path=window.pick('folder')
                            if path:
                                dst=vault.checked(Path(path))/('NOVA-'+self.state['player']['id'])/g['id']
                                vault.separate(src,vault.checked(dst))
                                vault.snapshot(src,dst,10000)
                elif op=='themeFile':
                    if arg in ('photo','background'):
                        path=window.pick('image')
                        if path:
                            self._commit(**{arg:artwork(path,arg=='background')})
                    elif arg=='clear':
                        self._commit(photo='',background='',movie='')
                    elif arg=='movie':
                        path=window.pick('movie')
                        if path:
                            if Path(path).stat().st_size>8*1024**2 or Path(path).suffix.lower()!='.webm':
                                raise ValueError('Выберите WebM до 8 МБ')
                            dest=self.path.parent/(self.state['player']['id']+'.webm')
                            dest.write_bytes(Path(path).read_bytes())
                            self._commit(movie=True)
                elif op=='movie':
                    path=self.path.parent/(self.state['player']['id']+'.webm')
                    if self.state.get('movie') and path.is_file() and path.stat().st_size<=8*1024**2:
                        return 'data:video/webm;base64,'+base64.b64encode(path.read_bytes()).decode()
                    return ''
                elif op=='order':
                    self._commit(order=arg,prefs=dict(self.state['prefs'],sort='manual'))
                elif op=='check':
                    return vault.verify(ROOT)
                elif op=='install':
                    path=window.pick('archive')
                    return vault.unpack(path,ROOT.parent) if path else ''
                elif op=='cache':
                    window.page().profile().clearHttpCache()
                    return 'Кэш интерфейса очищен'
                elif op=='logs':
                    return '\n'.join(p.read_text('utf8',errors='replace')[-1600:] for p in self.path.parent.glob('*.log')) or 'Ошибок нет'
                elif op=='recover':
                    if self.current:
                        raise ValueError('Сначала закройте игру')
                    prior=self.artwork.read(self.path.with_suffix('.bak'))
                    if not isinstance(prior['games'],list) or 'player' not in prior:
                        raise ValueError('Некорректная копия')
                    prior['prefs']={**DEFAULT,**prior['prefs']}
                    self._commit(**dict(dict(selected='',android={},gs={},designed=False,unlocked=[],owned={},wish=[],days={},order=[],brand='NOVA',logo='',photo='',background='',movie=False),**prior))
                elif op=='wish' and arg in CATALOG:
                    self._commit(wish=sorted(set(self.state.get('wish',[]))^{arg}))
                elif op=='removeArcade' and arg in owned:
                    self._commit(owned={**owned,arg:dict(owned[arg],installed=False)})
                elif op=='buy':
                    if arg not in CATALOG or self.current:
                        raise ValueError('Игра недоступна')
                    if arg not in owned:
                        if credits(owned,self.state.get('days'))<CATALOG[arg][1]:
                            raise ValueError('Не хватает монет')
                        record=dict(seconds=0,plays=0,best=0,fav=False,last=0)
                        self._commit(owned={**owned,arg:record},selected=arg)
                    else:
                        self._commit(owned={**owned,arg:dict(owned[arg],installed=True)},selected=arg)
                elif op=='begin':
                    if arg not in owned or not owned[arg].get('installed',True) or self.current:
                        raise ValueError('Сначала добавьте игру из магазина')
                    self.checkpoint(True)
                    self.paid=0; self.played=False
                    self.arcade=(arg,time.monotonic())
                    return True
                elif op in ('finish','checkpoint'):
                    self.arcade_save(arg,op=='finish')
                    if op=='checkpoint':
                        return True
                elif op=='fav' and arg in owned:
                    self._commit(owned={**owned,arg:dict(owned[arg],fav=not owned[arg]['fav'])})
                elif op=='title':
                    self._commit(player=dict(self.state['player'],title=str(arg).strip()[:24]))
                elif op=='profile':
                    self._profile(arg)
                elif op=='remember':
                    if arg and arg!=self.state.get('selected') and (arg in owned or any(g['id']==arg for g in games)):
                        # Navigation must not rewrite the library and its backup.
                        self.state['selected']=arg
                        marker=dict(id=arg,player=self.state['player']['id'],revision=self.path.stat().st_mtime_ns)
                        tmp=self.selection_path.with_suffix('.tmp')
                        tmp.write_text(json.dumps(marker),'utf8')
                        tmp.replace(self.selection_path)
                    return True
                elif op=='export':
                    dest=window.pick('export')
                    if dest:
                        if Path(dest).resolve() in (self.path.resolve(),self.path.with_suffix('.bak').resolve(),(self.path.parent/'library-before-0.9.json').resolve(),(self.path.parent/'library-before-0.13.json').resolve()):
                            raise ValueError('Выберите другой файл')
                        cards=[{k:v for k,v in g.items() if k not in ('saveDir','autoSave')} for g in games]
                        Path(dest).write_text(json.dumps(dict(games=cards),ensure_ascii=False),'utf8')
                    return bool(dest)
                elif op=='import':
                    path=window.pick('import')
                    if path:
                        self._import(path)
                elif op=='startup':
                    self.autorun=console.startup(bool(arg))
                elif op=='power':
                    if self.current:
                        raise ValueError('Сначала закройте игру')
                    console.power(window,arg)
                elif op=='desktop':
                    window.minimize()
                elif op=='shot':
                    console.screenshot(window,self.path.parent)
                    return True
                elif op == 'prefs':
                    if self.safe:
                        raise ValueError('Перезапустите NOVA в обычном режиме')
                    prefs = {k:arg.get(k,self.state['prefs'][k]) for k in DEFAULT}
                    if (prefs['mode'] not in display.MODES or prefs['scale'] not in display.SIZES[:-1]
                            or prefs['arcadeMode'] not in ('above','inside') or prefs['arcadeScale'] not in (70,85,100)):
                        raise ValueError('Неизвестный режим окна')
                    toggle=any(prefs[k]!=self.state['prefs'][k] for k in ('full','compat'))
                    overrides={}
                    if arg.get('applyWindowToAll'):
                        overrides['games']=[dict(g,mode='inherit',size='inherit') if not g.get('kind') else g for g in games]
                    self._commit(**overrides,prefs=prefs,designed=self.state.get('designed',False) or any(prefs[k]!=self.state['prefs'][k] for k in ('theme','color','layout')))
                    if toggle:
                        window.toggle_fullscreen()
                elif op == 'save':
                    values = validate(arg)
                    old = next((g for g in games if g['id']==arg.get('id')), None)
                    if arg.get('id') and not old:
                        raise ValueError('Карточка уже удалена')
                    if values.get('kind')=='android' and (not old or old.get('package')!=values['package']):
                        raise ValueError('Добавляйте приложения через выбор APK')
                    if old and old.get('kind')!=values.get('kind'):
                        raise ValueError('Для другого типа игры создайте новую карточку')
                    if any(g!=old and identity(g)==identity(values) for g in games):
                        raise ValueError('Эта игра уже есть в библиотеке')
                    wall=arg.get('wall','')
                    if wall and wall not in self.images and (not old or old.get('wall')!=wall):
                        raise ValueError('Выберите фон заново')
                    values.update(wall=wall,review=False,**style_fields(arg))
                    if not values.get('kind'):
                        values['keys']=arg.get('keys') if arg.get('keys') in ('arrows','wasd') else 'off'
                    img = arg.get('image','')
                    if not img and not old and not values.get('kind') and os.name=='nt' and not arg.get('blank'):
                        try:
                            img=console.icon(values['exe'])
                        except Exception:
                            img=''
                        self.images[img]=True
                    if img and img not in self.images and (not old or old['image']!=img):
                        raise ValueError('Выберите обложку заново')
                    saved=old['id'] if old else uuid.uuid4().hex
                    if old:
                        self._change(saved, **values, image=img)
                    else:
                        self._commit(games=games+[dict(**values,image=img,id=saved,fav=False,seconds=0,last=0)],selected=saved)
                    self.images.clear()
                    return dict(self._snapshot(),saved=saved)
                elif op in ('delete','fav','play'):
                    game = next(g for g in games if g['id']==arg)
                    if op=='fav':
                        self._change(arg,fav=not game['fav'])
                    elif op=='delete':
                        if self.current==arg:
                            raise ValueError('Сначала закройте игру')
                        self._commit(games=[g for g in games if g!=game])
                    else:
                        if self.current:
                            raise ValueError('Игра уже запущена')
                        if game.get('review'):
                            raise ValueError('Проверьте карточку через «Изменить» и сохраните её')
                        v = validate(game)
                        if v.get('kind')=='android':
                            return self._android('play',game)
                        if v.get('kind')=='web':
                            self.open_frame(v['url'],arg)
                            self._change(arg,last=time.time(),plays=game.get('plays',0)+1)
                            return self._snapshot()
                        self.checkpoint(True)
                        proc = subprocess.Popen(command(v),executable=v['exe'],cwd=v['folder'],env=GAME_ENV)
                        self._pid = proc.pid
                        self.current = arg
                        self.clock=(arg,time.monotonic())
                        self.started=time.time()
                        self.state['selected']=arg
                        threading.Thread(target=self._wait,args=(game,proc),daemon=True).start()
                        window.launch(proc.pid,display.options({ 'mode':'classic','size':'native'}) if self.safe else display.resolve(v,self.state['prefs']))
                elif op in ('embed','detach') and self.android_player:
                    raise ValueError('LDPlayer работает в отдельном окне')
                elif op=='embed' and self.current and not self.safe:
                    window.retry_inside()
                elif op=='detach' and self.current:
                    window.detach()
                    window.resume()
                elif op=='close' and self.current:
                    if self.android_player:
                        self.android_player.stop.set()
                    else:
                        window.close_game(self._pid)
                elif op=='resume' and self.current:
                    window.resume()
                elif op=='exit':
                    window.close()
                return self._snapshot()
        except Exception as e:
            return {'error':str(e) or 'Не удалось выполнить действие'}

    def _wait(self,game,proc):
        proc.wait()
        with self.lock:
            self.current = None
            self.android_player=None
            try:
                self.checkpoint(True)
                if game.get('autoSave') and game.get('saveDir') and not self.safe:
                    try:
                        data=self.path.parent
                        vault.snapshot(vault.source(game['saveDir'],data),vault.slot(data,self.state['player']['id'],game['id']),self.state['prefs']['copies'])
                    except Exception as exc:
                        (self.path.parent/'backup.log').write_text(str(exc),'utf8')
                        window.evaluate_js("error('Не удалось скопировать сохранения. Проверьте журнал.')")
                self._change(game['id'],last=time.time(),plays=game.get('plays',0)+1)
            finally:
                window.restore()
                warning=proc.warning if isinstance(proc,android_apps.Player) else ''
                window.evaluate_js('sessionEnded('+json.dumps(warning)+')')


def shell_html(safe=False):
    # Keep the Qt page self-contained. Only inline the bundled images once.
    html = (ROOT/'index.html').read_text('utf8')
    for name in ['style.css','console.css','scene.js','app.js','arcade.js']:
        html = html.replace('/*'+name+'*/',(ROOT/name).read_text('utf8'))
    pack={}
    if not safe:
        for key in ('horizon','spark3','drift','coil','blocks','night','colony'):
            file=ROOT/'visuals'/(key+'.webp')
            if file.is_file():
                pack[key]='data:image/webp;base64,'+base64.b64encode(file.read_bytes()).decode('ascii')
    return html.replace('/*artPack*/{}', json.dumps(pack))


def run():
    global window
    from desktop import Application as QApplication, Desktop, QLabel, Qt
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication(['NOVA'])
    loading=QLabel('<b style="font-size:32pt">✦ N O V A</b><br><br>Загрузка библиотеки…')
    loading.setWindowFlags(Qt.SplashScreen | Qt.FramelessWindowHint)
    loading.setAlignment(Qt.AlignCenter)
    loading.setStyleSheet('background:#151831;color:#d6caff;font:14pt "Segoe UI";')
    loading.resize(400,185)
    loading.show()
    app.processEvents()
    api = Library(DATA)
    html = shell_html(api.safe)
    if api.safe or not api.state['prefs']['boot']:
        html=html.replace('id="loading16"', 'id="loading16" hidden')
    window = Desktop(api, html)
    window.loadFinished.connect(lambda ok: loading.close())
    window.start()
    app.exec_()


if __name__=='__main__':
    try:
        mutex = ctypes.windll.kernel32.CreateMutexW(None,False,'Local\\NovaGameLibraryV1')
        if ctypes.windll.kernel32.GetLastError()==183:
            raise RuntimeError('NOVA уже открыта')
        run()
    except Exception as exc:
        import traceback
        DATA.mkdir(parents=True,exist_ok=True)
        (DATA/'error.log').write_text(traceback.format_exc(),'utf8')
        ctypes.windll.user32.MessageBoxW(None,str(exc)+'\n'+str(DATA/'error.log'),'NOVA',16)
