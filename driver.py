"""ViGEmBus for Windows 7 SP1. Only allow the pinned upstream installer."""
import ctypes as c
from ctypes import wintypes as w
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import uuid

VERSION = '1.16.116'
NAME = 'ViGEmBus_Setup_1.16.116.exe'
URL = 'https://github.com/nefarius/ViGEmBus/releases/download/setup-v1.16.116/' + NAME
SHA256 = '9085683a44888e8c46c30d980b3bc0da3a44ffc482a31898ad999040fb7059cd'
SIZE = 14820448
PUBLISHER = 'Nefarius Software Solutions e.U.'
PRODUCT = re.compile(r'\{[A-F0-9]{8}(?:-[A-F0-9]{4}){3}-[A-F0-9]{12}\}', re.I)
UNINSTALL = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'


def supported():
    if sys.platform != 'win32':
        return False
    os_version = sys.getwindowsversion()
    return os_version[:2] == (6, 1) and os_version.service_pack_major >= 1


def version_tuple(s):
    if not re.fullmatch(r'\d{1,5}(?:\.\d{1,5}){1,3}', s):
        return ()
    return (tuple(map(int, s.split('.'))) + (0, 0))[:3]


def installed():
    """Read machine-wide product registrations in both registry views."""
    import winreg as reg
    products = []
    for view in (reg.KEY_WOW64_64KEY, reg.KEY_WOW64_32KEY):
        flags = reg.KEY_READ | view
        try:
            with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, UNINSTALL, 0, flags) as parent:
                for index in range(reg.QueryInfoKey(parent)[0]):
                    try:
                        key = reg.EnumKey(parent, index)
                        with reg.OpenKey(parent, key, 0, flags) as item:
                            def value(field):
                                try:
                                    return str(reg.QueryValueEx(item, field)[0]).strip()
                                except OSError:
                                    return ''
                            if value('DisplayName').lower() not in (
                                    'vigem bus driver', 'nefarius virtual gamepad emulation bus driver',
                                    'virtual gamepad emulation bus driver', 'vigembus'):
                                continue
                            publisher = value('Publisher')
                            if publisher and not publisher.lower().startswith('nefarius software solutions'):
                                continue
                            version = value('DisplayVersion') or '?'
                            msi = (value('WindowsInstaller') == '1' and PRODUCT.fullmatch(key)
                                   and publisher.rstrip('.') == PUBLISHER.rstrip('.'))
                            products.append((version, key if msi else ''))
                    except OSError:
                        continue
        except OSError:
            continue
    if products:
        return max(products, key=lambda p: (version_tuple(p[0]), bool(p[1])))
    try:
        with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Services\ViGEmBus'):
            return '?', ''
    except FileNotFoundError:
        return '', ''


def system_tool(name):
    buf = c.create_unicode_buffer(1024)
    n = c.windll.kernel32.GetSystemDirectoryW(buf, len(buf))
    if not 0 < n < len(buf):
        raise OSError('Не найдена системная папка Windows')
    return str(Path(buf.value) / name)


def verify_signature(path):
    """WinVerifyTrust with Windows trust policy, timestamp and revocation checks."""
    ptr = c.c_void_p

    class File(c.Structure):
        _fields_ = [('size', w.DWORD), ('path', w.LPCWSTR), ('file', ptr), ('known', ptr)]

    class Trust(c.Structure):
        _fields_ = [('size', w.DWORD), ('policy', ptr), ('sip', ptr),
                    ('ui', w.DWORD), ('revocation', w.DWORD), ('kind', w.DWORD),
                    ('file', c.POINTER(File)), ('action', w.DWORD), ('state', ptr),
                    ('url', w.LPWSTR), ('flags', w.DWORD), ('context', w.DWORD)]

    data = File(c.sizeof(File), str(path), None, None)
    policy = Trust(c.sizeof(Trust), None, None, 2, 1, 1, c.pointer(data), 1, None, None, 0x80, 0)
    action = c.create_string_buffer(uuid.UUID('00aac56b-cd44-11d0-8cc2-00c04fc295ee').bytes_le)
    verify = c.WinDLL(system_tool('wintrust.dll')).WinVerifyTrust
    verify.argtypes = [w.HWND, ptr, c.POINTER(Trust)]
    verify.restype = c.c_long
    try:
        status = verify(w.HWND(-1), action, c.byref(policy))
        if status:
            raise ValueError('Windows не подтвердила подпись (0x%08X). Проверьте дату, Интернет и обновления Windows 7. Установка отменена.' % (status & 0xffffffff))
    finally:
        policy.action = 2
        verify(w.HWND(-1), action, c.byref(policy))


def run_setup(path):
    """Launch the interactive vendor wizard. Windows controls the UAC prompt."""
    class Exec(c.Structure):
        _fields_ = [('size', w.DWORD), ('mask', w.ULONG), ('window', w.HWND),
                    ('verb', w.LPCWSTR), ('file', w.LPCWSTR), ('args', w.LPCWSTR),
                    ('directory', w.LPCWSTR), ('show', c.c_int), ('instance', w.HINSTANCE),
                    ('idlist', c.c_void_p), ('cls', w.LPCWSTR), ('key', w.HKEY),
                    ('hotkey', w.DWORD), ('icon', w.HANDLE), ('process', w.HANDLE)]

    info = Exec(c.sizeof(Exec), 0x140, None, 'open', str(path), None, str(path.parent), 1)
    launch = c.WinDLL('shell32', use_last_error=True).ShellExecuteExW
    launch.argtypes = [c.POINTER(Exec)]
    if not launch(c.byref(info)):
        raise c.WinError(c.get_last_error())
    if not info.process:
        return None
    handle = w.HANDLE(info.process)
    try:
        result = w.DWORD()
        if (c.windll.kernel32.WaitForSingleObject(handle, 0xffffffff) != 0 or
                not c.windll.kernel32.GetExitCodeProcess(handle, c.byref(result))):
            raise OSError('Не удалось прочитать результат установки')
        return result.value
    finally:
        c.windll.kernel32.CloseHandle(handle)


def uninstall(product):
    # Never execute registry-supplied command lines.
    if PRODUCT.fullmatch(product):
        return subprocess.call([system_tool('msiexec.exe'), '/x', product, '/norestart'])
    subprocess.Popen([system_tool('control.exe'), 'appwiz.cpl'])
    return None


def valid(path):
    if not path.is_file() or path.stat().st_size != SIZE or path.is_symlink():
        return False
    h = hashlib.sha256()
    with path.open('rb') as src:
        for block in iter(lambda: src.read(262144), b''):
            h.update(block)
    return h.hexdigest() == SHA256


class Cancelled(Exception):
    pass


def download(path, cancel, progress):
    path.parent.mkdir(parents=True, exist_ok=True)
    request = Request(URL, headers={'User-Agent': 'NOVA-Launcher/0.18'})
    with tempfile.TemporaryDirectory(dir=str(path.parent)) as tmp:
        staging = Path(tmp) / 'download.part'
        with urlopen(request, timeout=20) as response, staging.open('wb') as out:
            site = urlsplit(response.geturl())
            if site.scheme != 'https' or site.hostname not in (
                    'github.com', 'objects.githubusercontent.com', 'release-assets.githubusercontent.com'):
                raise ValueError('Неизвестный источник установщика')
            if response.headers.get('Content-Length', str(SIZE)) != str(SIZE):
                raise ValueError('Размер файла отличается от оригинала')
            while True:
                if cancel.is_set():
                    raise Cancelled()
                chunk = response.read(128*1024)
                if not chunk:
                    break
                if out.tell()+len(chunk) > SIZE:
                    raise ValueError('Превышен размер файла')
                out.write(chunk)
                progress(out.tell())
        if not valid(staging):
            raise ValueError('Файл неполный или не совпадает SHA-256. Повторите скачивание.')
        if cancel.is_set():
            raise Cancelled()
        os.replace(staging, path)


class DriverManager:
    def __init__(self, directory):
        self.path = Path(directory) / 'Drivers' / NAME
        self.skip = self.path.parent / 'no-auto-download'
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.attempted = False
        self.state = dict(waiting=False, phase='idle', message='', version=VERSION, size=SIZE,
                          progress=0, installed='', cached=False, supported=supported())

    def change(self, **values):
        with self.lock:
            self.state.update(values)

    def request(self, action):
        if action not in ('auto','check','download','cancel','poll','install','update','remove','clear'):
            raise ValueError('Неизвестное действие с драйвером')
        with self.lock:
            if not self.state['supported']:
                return dict(self.state, message='Эта версия ViGEmBus предназначена для Windows 7 SP1.')
            if action == 'cancel' and self.state['phase'] == 'download':
                self.cancel.set()
                self.change(message='Отмена загрузки…')
            if action in ('poll','cancel') or self.state['waiting']:
                return self.state.copy()
            if action == 'auto' and self.attempted:
                return self.state.copy()
            self.attempted = True
            self.cancel.clear()
            self.change(waiting=True, phase='check', progress=0, message='Проверка версии…')
            self.worker = threading.Thread(target=self._work, args=(action,), daemon=True)
            self.worker.start()
            return self.state.copy()

    def scan(self):
        version, product = installed()
        parsed = version_tuple(version)
        older = bool(parsed and parsed < version_tuple(VERSION))
        cached = valid(self.path)
        self.change(installed=version, cached=cached, stored=self.path.is_file(), older=older, direct=bool(product))
        return version, product, older, cached

    def disable_auto(self):
        self.skip.parent.mkdir(parents=True, exist_ok=True)
        self.skip.touch()

    def _work(self, action):
        try:
            message = self._perform(action)
            phase = 'done'
        except Cancelled:
            phase, message = 'done', 'Загрузка отменена.'
            try:
                self.disable_auto()
            except OSError:
                pass
        except Exception as exc:
            phase = 'error'
            message = ('Действие отменено в Windows.' if getattr(exc,'winerror',None)==1223
                       else str(exc) if isinstance(exc,ValueError)
                       else 'Ошибка. Проверьте подключение и доступ к папке. '+str(exc)[:180])
        self.change(waiting=False, phase=phase, message=message)

    def _perform(self, action):
        version, product, older, cached = self.scan()
        if action == 'clear':
            self.disable_auto()
            self.path.unlink(missing_ok=True)
            self.change(cached=False,stored=False)
            return 'Установщик удалён. Автозагрузка файла отключена.'
        if action == 'remove':
            if not version:
                return 'Драйвер уже удалён.'
            self.change(phase='remove', message='Подтвердите удаление в Windows…')
            result = uninstall(product)
            if result is None:
                self.disable_auto()
                return 'Выберите ViGEm Bus Driver в «Программах и компонентах». Затем нажмите «Проверить версию».'
        else:
            if version and not older:
                if not version_tuple(version):
                    return 'Версия не определена. Установка поверх существующей шины заблокирована.'
                return 'Установлена актуальная или более новая версия. Понижение версии заблокировано.'
            if action == 'check' or action == 'auto' and self.skip.exists():
                if older:
                    return 'Доступно обновление до '+VERSION+'.'
                if self.path.is_file() and not cached:
                    return 'Установщик повреждён. Удалите его или скачайте заново.'
                return 'Установщик проверен.' if cached else 'Драйвер не установлен.'
            if (action == 'update' and not older) or (action == 'install' and version):
                raise ValueError('Состояние драйвера изменилось. Проверьте версию ещё раз.')
            if not cached:
                self.change(phase='download', message='Загрузка с GitHub…')
                download(self.path,self.cancel,lambda n:self.change(progress=n))
                self.change(cached=True,stored=True)
            if action in ('auto','download'):
                return 'SHA-256 совпадает. Для установки потребуется подтверждение Windows.'
            self.change(phase='install',message='Проверка подписи Windows…')
            verify_signature(self.path)
            if not valid(self.path):
                self.change(cached=False,stored=self.path.is_file())
                raise ValueError('Файл изменился. Повторите скачивание.')
            if installed() != (version,product):
                raise ValueError('Файл или версия изменились. Проверьте состояние заново.')
            self.change(message='Завершите установку в окне ViGEmBus…')
            result = run_setup(self.path)
        after = self.scan()[0]
        if result in (1602,1223):
            return 'Действие отменено в Windows.'
        if action=='remove' and result in (0,3010,1641):
            self.disable_auto()
        if result in (3010,1641):
            return 'Для завершения перезагрузите Windows.'
        if result not in (0,None):
            raise ValueError('Установщик вернул код %s. Проверьте состояние драйвера.' % result)
        if action == 'remove' and not after:
            return 'ViGEmBus удалён.'
        if action != 'remove' and version_tuple(after) >= version_tuple(VERSION):
            return 'Установлен ViGEmBus '+after+'. Переподключите контроллер.'
        return 'Изменение не подтверждено. Завершите работу мастера и снова проверьте версию.'
