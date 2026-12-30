"""Local LDPlayer instances. No device discovery or global adb commands."""
import ctypes
import os
import re
import struct
import subprocess
import threading
import time
import zipfile
from pathlib import Path


def package_id(value):
    if not isinstance(value, str) or len(value)>255 or not re.fullmatch(
            r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+', value):
        raise ValueError('В APK нет корректного имени пакета Android')
    return value


def manifest_package(data):
    """Read only the manifest root's unqualified package from Android binary XML."""
    def u16(pos):
        return struct.unpack_from('<H', data, pos)[0]

    def u32(pos):
        return struct.unpack_from('<I', data, pos)[0]

    def string(index):
        if index >= count:
            raise ValueError
        pos = strings + u32(offsets + index*4)
        if utf8:
            pos += 2 if data[pos] & 0x80 else 1
            length = data[pos]
            pos += 1
            if length & 0x80:
                length = ((length & 127) << 8) | data[pos]
                pos += 1
        else:
            length = u16(pos)
            pos += 2
            if length & 0x8000:
                length = ((length & 32767) << 16) | u16(pos)
                pos += 2
            length *= 2
        if length > 1024 or pos+length > pool_end:
            raise ValueError
        return data[pos:pos+length].decode('utf-8' if utf8 else 'utf-16-le')

    if u16(0)!=3 or u16(2)!=8 or u32(4)!=len(data):
        raise ValueError
    start, count = 8, 0
    while start+8 <= len(data):
        kind, header, size = struct.unpack_from('<HHI', data, start)
        end = start+size
        if not 8 <= header <= size or end > len(data):
            raise ValueError
        if kind==1:
            if header<28 or count:
                raise ValueError
            count, offsets = u32(start+8), start+header
            utf8 = u32(start+16) & 0x100
            strings, pool_end = start+u32(start+20), end
            if not offsets+count*4 <= strings < end:
                raise ValueError
        elif kind==0x102:
            ext = start+header
            if ext+20>end or string(u32(ext+4))!='manifest':
                raise ValueError
            attr, stride, number = struct.unpack_from('<HHH', data, ext+8)
            if min(attr,stride)<20 or number>1024 or ext+attr+number*stride>end:
                raise ValueError
            for i in range(number):
                pos = ext+attr+i*stride
                if u32(pos)==0xffffffff and string(u32(pos+4))=='package' and data[pos+15]==3:
                    return package_id(string(u32(pos+16)))
            break
        start = end
    raise ValueError


def inspect_apk(path):
    path = Path(path)
    if not path.is_absolute() or path.suffix.lower()!='.apk' or not path.is_file():
        raise ValueError('Выберите отдельный файл APK')
    stat = path.stat()
    try:
        with zipfile.ZipFile(path) as z:
            entries = [f for f in z.infolist() if f.filename=='AndroidManifest.xml']
            if len(entries)!=1 or entries[0].file_size>4*1024**2 or entries[0].compress_type not in (0,8):
                raise ValueError
            package = manifest_package(z.read(entries[0]))
    except (zipfile.BadZipFile, RuntimeError, ValueError, IndexError, struct.error, EOFError) as exc:
        raise ValueError('Не удалось прочитать AndroidManifest.xml. Выберите целый APK, без XAPK или APKS.') from exc
    return dict(file=str(path), name=path.stem[:80], package=package,
                stamp=(stat.st_size,stat.st_mtime_ns))


def engine(path):
    file = Path(path)
    if not file.is_absolute() or file.name.lower() not in ('ldconsole.exe','dnconsole.exe') or not file.is_file():
        raise ValueError('Укажите ldconsole.exe или dnconsole.exe из папки установленного LDPlayer')
    return file


def instance(value):
    if not re.fullmatch('[0-9]{1,3}',str(value)):
        raise ValueError('Индекс LDPlayer должен быть от 0 до 999')
    return int(value)


class Player:
    def __init__(self, config, package, env):
        self.exe = engine(config.get('path',''))
        self.index = instance(config.get('index',0))
        self.package = package_id(package)
        self.env = env
        self.stop = threading.Event()
        self.pid = self.hwnd = 0
        self.warning = ''

    def command(self, verb, *args, timeout=15):
        target = [] if verb=='list2' else ['--index',str(self.index)]
        try:
            result = subprocess.run([str(self.exe),verb,*target,*args], cwd=str(self.exe.parent),
                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                creationflags=0x08000000 if os.name=='nt' else 0, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise ValueError('LDPlayer не отвечает. Проверьте окно эмулятора.') from exc
        if result.returncode and verb=='adb' and args[-1]=='shell pm path android':
            return ''  # The Android package manager may still be booting.
        if result.returncode:
            raise ValueError('LDPlayer не выполнил команду '+verb+'. Проверьте выбранный экземпляр и локальный ADB.')
        return result.stdout.decode('utf-8','replace')

    def status(self):
        for line in self.command('list2').splitlines():
            cols = line.strip().split(',')
            if len(cols)>=7 and cols[0]==str(self.index):
                try:
                    return int(cols[2]),int(cols[4]),int(cols[5])
                except ValueError:
                    break
        raise ValueError('LDPlayer не нашёл экземпляр №'+str(self.index)+'. Проверьте индекс в диспетчере LDPlayer.')

    def shell(self, operation, timeout=15):
        return self.command('adb','--command','shell '+operation,timeout=timeout)

    def until(self, check, seconds, problem):
        end = time.monotonic()+seconds
        while not self.stop.is_set():
            if check():
                return
            if time.monotonic()>=end:
                raise ValueError(problem)
            self.stop.wait(2)
        raise ValueError('Ожидание отменено')

    def ready(self):
        hwnd, started, pid = self.status()
        if not started or hwnd<=0 or pid<=0:
            return False
        self.hwnd, self.pid = hwnd,pid
        return True

    def installed(self):
        # A missing package may make 'pm path' exit nonzero. Query by exact
        # package name in the filtered list instead of matching a substring.
        lines = self.shell('pm list packages '+self.package).splitlines()
        return any(line.strip()=='package:'+self.package for line in lines)

    def prepare(self, apk, progress):
        if self.stop.is_set():
            raise ValueError('Ожидание отменено')
        progress('Запускаем LDPlayer…')
        if not self.ready():
            self.command('launch')
            self.until(self.ready,150,'Android не загрузился. Проверьте запуск LDPlayer вручную.')
        progress('Проверяем локальное подключение Android…')
        self.until(lambda: 'package:' in self.shell('pm path android'),45,
                   'Включите локальный ADB в настройках LDPlayer и перезапустите эмулятор.')
        if not self.installed():
            if not apk:
                raise ValueError('Приложение отсутствует в Android. Выберите APK заново в меню эмуляторов.')
            if self.stop.is_set() or inspect_apk(apk['file'])!=apk:
                raise ValueError('Файл изменился. Выберите APK заново.')
            progress('Устанавливаем APK в Android…')
            self.command('installapp','--filename',apk['file'],timeout=120)
            self.until(self.installed,90,'Не удалось подтвердить установку. Проверьте совместимость APK и свободное место в LDPlayer.')
            return 'Приложение установлено'
        if apk:
            return 'Приложение уже установлено. Подключена существующая версия.'
        if self.stop.is_set():
            raise ValueError('Ожидание отменено')
        progress('Открываем приложение…')
        result = self.shell('am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -p '+self.package,45)
        if not re.search(r'(?im)^\s*Status:\s*ok\s*$',result):
            raise ValueError('Android не подтвердил запуск. Проверьте, открывается ли приложение из меню LDPlayer.')
        return ''

    def alive(self):
        from ctypes import wintypes as w
        pid = w.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(w.HWND(self.hwnd),ctypes.byref(pid))
        return pid.value==self.pid

    def wait(self):
        # Wait on the actual emulator window, never the transient console process.
        while self.alive():
            if self.stop.wait(1):
                try:
                    if self.alive() and self.status()==(self.hwnd,1,self.pid):
                        self.command('killapp','--packagename',self.package)
                except (ValueError,OSError):
                    self.warning='Проверьте приложение в LDPlayer. Не удалось подтвердить закрытие.'
                return


class Job:
    """One pending operation. The Qt thread consumes the finished result."""
    def __init__(self, player, game, apk=None):
        self.player, self.game, self.apk = player,game,apk
        self.done = threading.Event()
        self.message = 'Подготовка…'
        self.error = ''

    def run(self):
        try:
            self.message = self.player.prepare(self.apk,lambda text:setattr(self,'message',text))
        except Exception as exc:
            self.error = str(exc) or 'Ошибка LDPlayer'
        finally:
            self.done.set()
