"""Windows integration. Only explicit user actions call power and startup."""
import ctypes as c
import os, sys, shutil, time, subprocess
from pathlib import Path

ticks = None


def monitor(directory):
    global ticks
    info = dict(cpu=os.environ.get('PROCESSOR_IDENTIFIER','CPU'), cores=os.cpu_count(),
                free=round(shutil.disk_usage(directory).free/2**30,1),load=None,ram=None)
    if sys.platform!='win32':
        return info
    mem=(c.c_uint64*8)()
    mem[0]=64
    kernel=c.windll.kernel32
    if kernel.GlobalMemoryStatusEx(c.byref(mem)):
        info.update(ram=round(mem[1]/2**30,1),used=round((mem[1]-mem[2])/2**30,1))
    idle,kernel_time,user=[c.c_uint64() for _ in range(3)]
    if kernel.GetSystemTimes(c.byref(idle),c.byref(kernel_time),c.byref(user)):
        total=kernel_time.value+user.value
        if ticks and total>ticks[0]:
            info['load']=round(100*(1-(idle.value-ticks[1])/(total-ticks[0])))
        ticks=(total,idle.value)
    display=c.create_string_buffer(840)
    c.c_uint32.from_buffer(display).value=840
    if c.windll.user32.EnumDisplayDevicesW(None,0,display,0):
        info['gpu']=c.wstring_at(c.addressof(display)+68)
    return info


def startup(enabled=None):
    if sys.platform!='win32':
        return False
    import winreg as reg
    key=r'Software\Microsoft\Windows\CurrentVersion\Run'
    command=subprocess.list2cmdline([sys.executable,str(Path(__file__).with_name('nova.py').resolve())])
    with reg.CreateKeyEx(reg.HKEY_CURRENT_USER,key,0,reg.KEY_READ | (reg.KEY_SET_VALUE if enabled is not None else 0)) as k:
        try:
            current=reg.QueryValueEx(k,'NovaGameConsole')[0]
        except FileNotFoundError:
            current=''
        if enabled is None:
            return current==command
        if enabled:
            reg.SetValueEx(k,'NovaGameConsole',0,reg.REG_SZ,command)
        elif current==command:
            reg.DeleteValue(k,'NovaGameConsole')
        return enabled


def power(win,mode):
    from PyQt5.QtWidgets import QMessageBox
    label={'off':'Выключить компьютер','restart':'Перезагрузить компьютер','sleep':'Перейти в спящий режим'}[mode]
    if QMessageBox.question(win,'NOVA',label+'? Сохраните открытые документы.',
                            QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
        return
    if mode=='sleep':
        if not c.windll.powrprof.SetSuspendState(False,False,False):
            raise OSError('Не удалось включить сон')
    else:
        exe=Path(os.environ['SystemRoot'])/'System32/shutdown.exe'
        subprocess.run([str(exe),'/s' if mode=='off' else '/r','/t','0'],check=True,creationflags=0x08000000)


def volume(direction):
    code={'up':175,'down':174,'mute':173}[direction]
    for flag in (0,2):
        c.windll.user32.keybd_event(code,0,flag,0)


def screenshot(win,directory):
    from PyQt5.QtCore import QTimer
    from PyQt5.QtWidgets import QApplication
    folder=directory/'Screenshots'
    folder.mkdir(exist_ok=True)
    name=folder/time.strftime('NOVA-%Y%m%d-%H%M%S.png')
    def snap():
        ok=QApplication.primaryScreen().grabWindow(0).save(str(name))
        win.restore()
        win.evaluate_js("error('Снимок сохранён в NOVA / Screenshots')" if ok else "error('Не удалось сделать снимок')")
    if win.api.current:
        win.resume()
    else:
        win.minimize()
    QTimer.singleShot(1200,snap)


def icon(path):
    from PyQt5.QtCore import QFileInfo,QBuffer,QIODevice
    from PyQt5.QtWidgets import QFileIconProvider
    pix=QFileIconProvider().icon(QFileInfo(path)).pixmap(256,256)
    buf=QBuffer()
    buf.open(QIODevice.WriteOnly)
    if pix.save(buf,'PNG'):
        from io import BytesIO
        from artstore import artwork
        return artwork(BytesIO(bytes(buf.data())))
    return ''


def scan(folder):
    candidates=[]
    for root,dirs,files in os.walk(folder):
        dirs[:]=[d for d in dirs if not d.startswith('.') and not os.path.islink(os.path.join(root,d))]
        if len(Path(root).relative_to(folder).parts)>=5:
            dirs.clear()
        for file in files:
            if file.lower().endswith('.exe') and not file.lower().startswith(('unins','setup','install','crashreport')):
                candidates.append(str(Path(root)/file))
                if len(candidates)>=250:
                    return candidates
    return sorted(candidates)


def edge(url,profile,environment):
    for base in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'):
        if base not in environment:
            continue
        exe=Path(environment[base])/'Microsoft/Edge/Application/msedge.exe'
        if exe.is_file():
            return subprocess.Popen([str(exe),'--user-data-dir='+str(profile),'--no-first-run','--app='+url],env=environment)
    raise OSError('Edge не найден. Выберите системный браузер.')


def sensors():
    try:
        path=Path(os.environ['SystemRoot'])/'System32/wbem/wmic.exe'
        result=subprocess.check_output([str(path),r'/namespace:\\root\OpenHardwareMonitor','path','Sensor','where',
            "SensorType='Temperature'",'get','Name,Value'],timeout=3,creationflags=0x08000000)
        return result.decode('mbcs','replace').strip() or 'Нет данных датчиков'
    except (KeyError,OSError,subprocess.SubprocessError):
        return 'Датчики недоступны. Для чтения температуры нужны Open Hardware Monitor и WMIC.'
