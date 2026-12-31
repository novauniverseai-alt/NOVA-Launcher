"""Local Qt 5 shell for Windows 7 SP1."""
import json
import os
import sys
import threading
import time
import ctypes as c
from ctypes import wintypes as w
from display import GameWindow, Mirror, placement
from pathlib import Path

qt = Path(sys.executable).parent / 'lib/PyQt5/Qt5'
if qt.is_dir():
    dll_path = os.add_dll_directory(str(qt / 'bin'))
    os.environ['QTWEBENGINEPROCESS_PATH'] = str(qt / 'bin/QtWebEngineProcess.exe')
    os.environ['QTWEBENGINE_RESOURCES_PATH'] = str(qt / 'resources')
    os.environ['QTWEBENGINE_LOCALES_PATH'] = str(qt / 'translations/qtwebengine_locales')
    os.environ['QT_QPA_PLATFORM_PLUGIN_PATH'] = str(qt / 'plugins/platforms')
os.environ['QTWEBENGINE_CHROMIUM_FLAGS'] = '--disable-gpu'
os.environ.setdefault('QT_OPENGL', 'software')

from PyQt5.QtCore import Qt, QObject, pyqtSignal, pyqtSlot, QFile, QTimer
from PyQt5.QtWidgets import QApplication as Application, QFileDialog, QWidget, QPushButton, QLabel, QMessageBox
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEnginePage, QWebEngineSettings
from PyQt5.QtWebChannel import QWebChannel
from PyQt5.QtGui import QColor, QDesktopServices
from PyQt5.QtCore import QUrl, QPoint, QFileInfo
import weblinks


class LocalPage(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, main):
        return main and url.scheme() == 'data'


class Bridge(QObject):
    # Send each unchanged artwork string just once per page, even for owned games.
    def __init__(self,parent):
        super().__init__(parent)
        self.sent={}
        self.serial=0

    def encode(self,result):
        if not isinstance(result,dict) or 'games' not in result:
            return result
        active={}
        added={}
        def pack(record):
            out=record.copy()
            for field in ('wall','image','logo','background','photo'):
                data=record.get(field)
                if not isinstance(data,str) or not data.startswith('data:image/'):
                    continue
                key=self.sent.get(data) or active.get(data)
                if not key:
                    self.serial+=1
                    key=str(self.serial)
                    added[key]=data
                active[data]=key
                out[field]={'asset':key}
            return out
        snapshot=pack(result)
        snapshot['games']=[pack(g) for g in result['games']]
        snapshot['owned']={k:pack(g) for k,g in result.get('owned',{}).items()}
        snapshot['_assets']=added
        self.sent=active
        return snapshot

    @pyqtSlot(str, str, result=str)
    def request(self, op, payload):
        if op=='initial':
            self.sent.clear()
            op='get'
        return json.dumps(self.encode(self.parent().api.request(op, json.loads(payload))),ensure_ascii=False)


class GameExitButton(QPushButton):
    """Two clicks to request a normal close. Never activate the overlay."""
    def __init__(self,callback,parent=None):
        super().__init__(parent)
        if parent is None:
            self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint |
                                Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.setAttribute(Qt.WA_QuitOnClose,False)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedSize(94,31)
        self.setStyleSheet("""
            QPushButton {background:#292445;color:#f6f3ff;border:1px solid #aa94ff;
                         border-radius:10px;font: bold 13px "Segoe UI";}
            QPushButton:hover {background:#564780;}
            QPushButton[armed="true"] {background:#842f50;border-color:#ff9eb2;}
        """)
        self.setToolTip('Закрыть игру и вернуться в NOVA. Нажмите дважды для подтверждения.')
        self.action=callback
        self.expiry=QTimer(self)
        self.expiry.setSingleShot(True)
        self.expiry.timeout.connect(self.reset)
        self.clicked.connect(self.press_exit)
        self.reset()

    def nativeEvent(self,kind,message):
        if sys.platform=='win32' and self.isWindow():
            msg=w.MSG.from_address(int(message))
            if msg.message==0x0021:  # WM_MOUSEACTIVATE: accept the click without taking focus.
                return True,3
        return super().nativeEvent(kind,message)

    def display(self,armed):
        self.setText('Закрыть?' if armed else '×  NOVA')
        self.setProperty('armed',armed)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def reset(self):
        self.expiry.stop()
        self.display(False)

    def hideEvent(self,event):
        self.reset()
        super().hideEvent(event)

    def press_exit(self):
        if not self.expiry.isActive():
            self.display(True)
            self.expiry.start(3500)
            return
        self.reset()
        self.action()


class Desktop(QWebEngineView):
    script = pyqtSignal(str)
    bring_back = pyqtSignal()

    def __init__(self, api, html):
        super().__init__()
        self.api = api
        self.timer_save=QTimer(self)
        self.timer_save.timeout.connect(self.save_time)
        self.timer_save.start(30000)
        self.stop = threading.Event()
        self.game=None
        self.exit_target=None
        self.exit_seen=0
        self.exit_button=GameExitButton(self.exit_to_library)
        self.exit_timer=QTimer(self)
        self.exit_timer.timeout.connect(self.track_exit)
        self.host=None
        self.host_active=False
        self.hotkey=False
        self.mirror=self.lens=None
        self.poll=QTimer(self)
        self.poll.setInterval(200)
        self.poll.timeout.connect(self.detect)
        self.webform=None
        self.browser=None
        self.form_poll=QTimer(self)
        self.form_poll.setInterval(350)
        self.form_poll.timeout.connect(self.check_website)
        self.setWindowTitle('NOVA 0.22.1')
        if sys.platform=='win32':
            c.windll.user32.SetPropW(w.HWND(int(self.winId())),'NovaBridgeHost',w.HANDLE(1))
        area=Application.primaryScreen().availableGeometry()
        self.setMinimumSize(min(640,area.width()),min(400,area.height()))
        self.resize(min(1000,area.width()),min(640,area.height()))
        self.setPage(LocalPage(self))
        self.setAcceptDrops(False)
        self.setContextMenuPolicy(Qt.NoContextMenu)
        self.page().setBackgroundColor(QColor('#0b0d24'))
        for flag in (QWebEngineSettings.LocalContentCanAccessFileUrls,
                     QWebEngineSettings.LocalContentCanAccessRemoteUrls,
                     QWebEngineSettings.JavascriptCanOpenWindows):
            self.settings().setAttribute(flag, False)
        self.channel = QWebChannel(self)
        self.bridge = Bridge(self)
        self.channel.registerObject('nova', self.bridge)
        self.page().setWebChannel(self.channel)
        self.script.connect(self.execute)
        self.bring_back.connect(self.foreground)
        resource = QFile(':/qtwebchannel/qwebchannel.js')
        if not resource.open(QFile.ReadOnly):
            raise RuntimeError('Не найден QWebChannel')
        bootstrap = bytes(resource.readAll()).decode('utf8') + """
let request
new QWebChannel(qt.webChannelTransport, channel=>{
 let assets=new Map(),initial=true
 request=(op,arg)=>new Promise(resolve=>{
  if(initial&&op==='get'){op='initial';initial=false}
  channel.objects.nova.request(op,JSON.stringify(arg),data=>{
   const r=JSON.parse(data)
   if(r?._assets){
    const next=new Map()
    for(const row of [r,...r.games,...Object.values(r.owned)]){
     for(const field of ['wall','image','logo','background','photo']){
      const id=row[field]?.asset
      if(id){row[field]=r._assets[id]||assets.get(id);next.set(id,row[field])}
     }
    }
    assets=next;delete r._assets
   }
   resolve(r)
  })
 })
 refresh()
})
"""
        self.loadFinished.connect(self.ready)
        self.setHtml(html.replace('</body>', '<script>'+bootstrap+'</script></body>'))

    def start(self):
        self.toggle_fullscreen()

    def showEvent(self,event):
        super().showEvent(event)
        if sys.platform=='win32':
            # Reapply the routing marker if Qt recreated its native window.
            c.windll.user32.SetPropW(w.HWND(int(self.winId())),'NovaBridgeHost',w.HANDLE(1))

    def refresh_taskbar(self):
        if sys.platform=='win32' and sys.getwindowsversion()[:2]==(6,1):
            user=c.windll.user32
            user.FindWindowW.restype=w.HWND
            bar=user.FindWindowW('Shell_TrayWnd',None)
            if bar:
                # Queue a repaint of the shell and its children. Never erase,
                # hide, resize or restyle Explorer windows.
                user.RedrawWindow(w.HWND(bar),None,None,0x81)

    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type()==event.WindowStateChange:
            QTimer.singleShot(90,self.refresh_taskbar)

    def ready(self, ok):
        if ok and not self.api.safe and sys.platform=='win32':
            # Stage the pinned installer without blocking the Qt event loop.
            self.api.request('driver','auto')
            from pad import listen
            threading.Thread(target=listen,args=(self,self.api),daemon=True).start()

    def save_time(self):
        try:
            self.api.checkpoint()
        except OSError:
            self.execute("error('Не удалось сохранить время. Проверьте место на диске.')")

    def closeEvent(self, event):
        try:
            self.release()
        except OSError as exc:
            event.ignore()
            QMessageBox.warning(self,'NOVA',str(exc))
            return
        self.stop_website()
        try:
            self.api.checkpoint(True)
        except OSError as exc:
            QMessageBox.warning(self,'NOVA','Не удалось сохранить последнее время игры. '+str(exc))
        if self.api.remote:
            self.api.remote.stop.set()
        self.stop.set()
        super().closeEvent(event)
        self.refresh_taskbar()

    def open_browser(self,address='',game_key=None):
        from minibrowser import MiniBrowser
        if self.browser is not None:
            self.browser.raise_()
            raise ValueError('Сначала закройте открытую вкладку NOVA')
        self.browser=MiniBrowser(self,address,game_key)
        if sys.platform=='win32':
            c.windll.user32.SetPropW(w.HWND(int(self.winId())),'NovaBrowser',w.HANDLE(1))
        self.execute('browserVisible(true)')

    def close_browser(self):
        view,self.browser=self.browser,None
        if not view:
            return
        view.view.stop()
        view.hide()
        view.deleteLater()
        self.setFocus()
        if sys.platform=='win32':
            c.windll.user32.RemovePropW(w.HWND(int(self.winId())),'NovaBrowser')
        self.execute('browserVisible(false)')
        if view.game_key and self.api.clock and self.api.clock[0]==view.game_key:
            self.execute("update('stopWeb')")

    def open_web(self,address):
        url=QUrl.fromEncoded(weblinks.address(address).encode('ascii'),QUrl.StrictMode)
        if not url.isValid() or url.scheme() not in ('http','https') or not QDesktopServices.openUrl(url):
            raise OSError('Не удалось открыть браузер. Проверьте браузер по умолчанию в Windows.')

    def start_website(self):
        self.stop_website()
        self.webform=weblinks.LinkForm()
        try:
            self.open_web(self.webform.url)
        except Exception:
            self.stop_website()
            raise
        self.form_poll.start()

    def stop_website(self):
        self.form_poll.stop()
        if self.webform:
            self.webform.close()
            self.webform=None

    def check_website(self):
        if self.webform and self.webform.stopped.is_set():
            draft=self.webform.result
            self.stop_website()
            if draft:
                self.foreground()
            self.execute('websiteDraft('+json.dumps(draft)+')')

    def shortcut_target(self,path):
        return QFileInfo(path).symLinkTarget()

    def pick(self, kind):
        if kind=='gs':
            return QFileDialog.getOpenFileName(self,'Выберите программу или ярлык','',
                'Программы и ярлыки (*.exe *.lnk)',options=QFileDialog.DontResolveSymlinks)[0]
        if kind == 'folder':
            return QFileDialog.getExistingDirectory(self,'Рабочая папка')
        if kind=='export':
            return QFileDialog.getSaveFileName(self,'Экспорт','NOVA-games.json','NOVA (*.json)')[0]
        masks = {'android':'Консоль LDPlayer (ldconsole.exe dnconsole.exe)','apk':'Приложение Android (*.apk)','chip':'CHIP-8 (*.ch8 *.c8)','music':'Музыка (*.ogg *.wav)','movie':'Видео (*.webm)','archive':'NOVA (*.zip)','wall':'Фон (*.png *.jpg *.jpeg *.webp *.bmp)','rom':'Файлы игр (*)','import':'NOVA (*.json)','exe':'Программы (*.exe)', 'image':'Изображения (*.png *.jpg *.jpeg *.ico *.webp *.bmp)'}
        return QFileDialog.getOpenFileName(self,'Выбрать файл','',masks[kind])[0]

    def toggle_fullscreen(self):
        prefs=self.api.state['prefs']
        if self.api.safe or not prefs['full']:
            self.showNormal()
        elif prefs['compat']:
            self.setWindowOpacity(1)
            self.showMaximized()
        else:
            self.showFullScreen()

    def launch(self,pid,config):
        if sys.platform!='win32':
            return self.minimize()
        if self.game:
            self.release()
        self.game=GameWindow(pid,config)
        if config.get('androidWindow'):
            self.game.hwnd=w.HWND(config['androidWindow'])
            if not self.game.ours(self.game.hwnd):
                self.game=None
                raise OSError('Окно LDPlayer закрылось. Запустите приложение снова.')
        self.exit_timer.start(160)
        self.hotkey=bool(c.windll.user32.RegisterHotKey(w.HWND(int(self.winId())),417,0x4006,0x79))
        if config['mode']=='classic':
            self.minimize()
        if config.get('androidWindow'):
            self.game.focus()
        if config['mode']!='classic' or config['size']!='native':
            self.poll.start()

    def track_exit(self):
        g=self.game
        if not g or not self.api.current or self.api._pid!=g.pid:
            self.exit_timer.stop()
            self.exit_button.hide()
            self.exit_target=None
            return
        if self.exit_timer.interval()!=160:
            self.exit_timer.setInterval(160)
        b=self.exit_button
        if g.parent:
            if b.isVisible():
                b.hide()
            return
        now=time.monotonic()
        target=g.external_target(self.exit_target,int(b.winId()))
        if not target:
            # The foreground HWND may briefly be NULL or an owned popup.
            # Never act on a stale window, even during the grace period.
            if now-self.exit_seen>.65:
                b.hide()
                self.exit_target=None
            return
        self.exit_target=target.value
        try:
            x,y,width,height=g.rect(target)
        except OSError:
            self.exit_target=None
            if now-self.exit_seen>.65:
                b.hide()
            return
        self.exit_seen=now
        screen=Application.screenAt(QPoint(x+width//2,y+height//2)) or Application.primaryScreen()
        area=screen.geometry()
        # Keep the button away from the native caption and the taskbar.
        left=max(area.left(),x)
        right=min(area.right()+1,x+width)
        top=max(area.top(),y)
        bottom=min(area.bottom()+1,y+height)
        b=self.exit_button
        if right-left<b.width()+18 or bottom-top<85:
            self.exit_target=None
            b.hide()
            return
        inset=42 if g.u.GetWindowLongW(target,-16)&0x00c00000 else 12
        pos=QPoint(right-b.width()-12,top+inset)
        if b.pos()!=pos:
            b.move(pos)
        if not b.isVisible():
            b.show()
            b.raise_()
        if sys.platform=='win32':
            # Qt's topmost hint alone can lose the Z-order race to a game.
            hwnd=w.HWND(int(b.winId()))
            r=w.RECT()
            if g.u.GetWindowRect(hwnd,c.byref(r)):
                center=w.POINT((r.left+r.right)//2,(r.top+r.bottom)//2)
                g.u.WindowFromPoint.argtypes=[w.POINT]
                g.u.WindowFromPoint.restype=w.HWND
                if g.u.WindowFromPoint(center)!=hwnd.value:
                    # HWND_TOPMOST, SWP_NOMOVE | NOSIZE | NOACTIVATE.
                    g.u.SetWindowPos(hwnd,w.HWND(-1),0,0,0,0,0x13)

    def exit_to_library(self,embedded=False):
        g=self.game
        if not g or not self.api.current or self.api._pid!=g.pid:
            return
        try:
            if embedded:
                if not self.host_active or not g.parent:
                    return
            elif g.parent or not g.game_foreground(int(self.exit_button.winId())):
                return
            if self.api.android_player:
                self.api.android_player.stop.set()
            else:
                g.close_game_windows()
            self.exit_button.hide()
            self.exit_timer.start(1200)
        except OSError as exc:
            self.open_menu()
            self.execute('error('+json.dumps(str(exc))+')')
        # Library._wait restores NOVA after the game has finished saving.

    def nativeEvent(self,kind,message):
        if sys.platform=='win32':
            msg=w.MSG.from_address(int(message))
            if msg.message==0x8000+232:
                pid=int(msg.wParam)
                QTimer.singleShot(0,lambda:self.bridge_close(pid))
                return True,0
            if msg.message==0x8000+231:
                QTimer.singleShot(0,self.open_menu if self.api.current else self.foreground)
                return True,0
            if msg.message==0x0312 and msg.wParam==417:
                QTimer.singleShot(0,self.open_menu)
                return True,0
        return super().nativeEvent(kind,message)

    def bridge_close(self,pid):
        # Alt+F4 on the Qt parent would close the launcher. Ask the embedded
        # game for a standard close, rechecking ownership after the Qt event.
        g=self.game
        if (self.host_active and self.isActiveWindow() and self.api.current and g
                and g.parent and self.api._pid==g.pid==pid and g.hwnd):
            try:
                g.request_close(g.hwnd)
            except OSError as exc:
                self.open_menu()
                self.execute('error('+json.dumps(str(exc))+')')

    def open_menu(self):
        if self.api.current:
            self.foreground()
            self.execute('gameMenu()')

    def build_host(self):
        self.host=QWidget(self)
        self.host.setAttribute(Qt.WA_NativeWindow)
        self.host.setStyleSheet('background:#0c0e21;color:white;font:14px "Segoe UI";')
        self.host_exit=GameExitButton(lambda:self.exit_to_library(True),self.host)
        self.toolbar=QPushButton('‹  Меню NOVA',self.host)
        self.toolbar.setStyleSheet('background:#423875;border-radius:7px;font-weight:bold;')
        self.toolbar.clicked.connect(self.open_menu)
        self.toolbar.setGeometry(8,5,145,33)
        tip='Ctrl + Shift + F10     ·     ' if self.hotkey else ''
        self.hint=QLabel(tip+'Удерживайте Select и Start для возврата',self.host)
        self.hint.setGeometry(175,5,550,33)
        self.surface=QWidget(self.host)
        self.surface.setAttribute(Qt.WA_NativeWindow)
        self.surface.setStyleSheet('background:'+{'grey':'#2c3038','blue':'#262148'}.get(self.game.config.get('frame'),'black'))
        self.arrange()
        self.host.show()
        self.host.raise_()

    def arrange(self):
        if self.host:
            self.host.setGeometry(self.rect())
            self.host_exit.move(self.width()-106,6)
            self.hint.resize(max(0,self.width()-290),33)
            self.surface.setGeometry(0,43,self.width(),max(1,self.height()-43))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if getattr(self,'browser',None):
            self.browser.setGeometry(self.rect())
        if getattr(self,'host',None):
            self.arrange()
            if self.host_active:
                QTimer.singleShot(0,self.fit_host)

    def fit_host(self):
        if self.game and self.host_active and not self.isMinimized():
            try:
                self.game.layout()
            except (OSError,ValueError) as exc:
                self.fallback(str(exc))

    def start_mirror(self,g):
        if not self.hotkey:
            raise OSError('Для лупы нужна свободная комбинация Ctrl + Shift + F10')
        if not g.ours(g.hwnd):
            raise OSError('Окно игры недоступно')
        options=dict(g.config)
        if options['size'] in ('auto','native'):
            options['size']='fit'
        dest=placement(g.rect(g.hwnd,True)[2:],g.work_area()[1],options)
        flags=Qt.Tool|Qt.WindowDoesNotAcceptFocus|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowTransparentForInput
        self.lens=QWidget(None,flags)
        self.lens.setAttribute(Qt.WA_ShowWithoutActivating)
        self.lens.setGeometry(*dest)
        self.mirror=Mirror(g,int(self.lens.winId()))
        g.focus()
        self.poll.start()

    def stop_mirror(self):
        if self.mirror:
            self.mirror.close()
            self.mirror=None
        if self.lens:
            self.lens.hide()
            self.lens.deleteLater()
            self.lens=None

    def detect(self):
        g=self.game
        if not self.api.current or not g or self.api._pid!=g.pid:
            self.poll.stop()
            return
        if self.mirror:
            if not g.ours(g.hwnd):
                self.fallback('Игра сменила окно')
            else:
                g.u.GetForegroundWindow.restype=w.HWND
                self.lens.setVisible(g.u.GetForegroundWindow()==g.hwnd.value and not g.u.IsIconic(g.hwnd))
            return
        if g.parent:
            if not g.ours(g.hwnd):
                try:
                    self.retry_inside()
                except OSError as exc:
                    self.fallback(str(exc))
            elif self.host_active and not self.isMinimized():
                try:
                    g.keep_inside()
                except OSError as exc:
                    self.fallback(str(exc))
            return
        if time.monotonic()>g.deadline:
            self.fallback('Включите оконный режим игры и повторите встраивание' if g.waiting_windowed else 'Главное окно игры не найдено')
            return
        try:
            if not g.find():
                return
            if g.config['mode']=='inside' and not g.windowed():
                if not g.waiting_windowed:
                    g.waiting_windowed=True
                    self.execute("error('Переключите игру в оконный режим (обычно Alt+Enter). NOVA повторит встраивание.')")
                return
            self.poll.stop()
            if g.config['mode']=='inside':
                self.show()
                self.raise_()
                self.activateWindow()
                self.setWindowOpacity(1)
                self.build_host()
                g.attach(int(self.surface.winId()))
                self.set_host_active(True)
                self.exit_button.hide()
                self.poll.start()
            elif g.config['mode']=='above' and g.config.get('mirror')=='on':
                self.start_mirror(g)
            else:
                g.attach()
        except (OSError,ValueError) as exc:
            self.fallback(str(exc))

    def retry_inside(self):
        if not self.game or not self.api.current or self.api.safe:
            return
        g=self.game
        config=dict(g.config,mode='inside',mirror='off')
        self.detach()
        self.game=GameWindow(g.pid,config)
        self.setWindowOpacity(1)
        self.poll.start()

    def fallback(self,text):
        self.poll.stop()
        try:
            self.detach()
        except OSError as exc:
            text=str(exc)
        self.execute('error('+json.dumps(text+'. Проверьте окно игры через Alt+Tab.')+')')

    def set_host_active(self,active):
        self.host_active=active
        if sys.platform=='win32':
            hwnd=w.HWND(int(self.winId()))
            if active and self.game:
                c.windll.user32.SetPropW(hwnd,'NovaGamePID',w.HANDLE(self.game.pid))
            else:
                c.windll.user32.RemovePropW(hwnd,'NovaGamePID')

    def detach(self):
        self.poll.stop()
        self.stop_mirror()
        if self.game:
            self.game.detach()
            self.game.config['mode']='above'
        self.set_host_active(False)
        if self.host:
            self.host.hide()
            self.host.deleteLater()
            self.host=None

    def release(self):
        self.poll.stop()
        self.detach()
        self.exit_timer.stop()
        self.exit_button.hide()
        self.exit_target=None
        self.game=None
        if self.hotkey:
            c.windll.user32.UnregisterHotKey(w.HWND(int(self.winId())),417)
            self.hotkey=False

    def resume(self):
        if not self.game or self.game.config['mode']=='classic':
            self.minimize()
        elif self.host and self.game.ours(self.game.hwnd):
            self.setWindowOpacity(1)
            self.set_host_active(True)
            self.arrange()
            self.host.show()
            self.host.raise_()
            self.fit_host()
        elif not self.game.ours(self.game.hwnd):
            self.minimize()
        if self.game:
            self.game.focus()

    def close_game(self,pid):
        if not self.game or self.game.pid!=pid or not self.api.current:
            raise OSError('Игра уже закрыта')
        if self.game.parent:
            self.resume()
        self.game.close_game_windows()
        if not self.game.parent:
            self.minimize()

    def minimize(self):
        self.showMinimized()

    def restore(self):
        self.bring_back.emit()

    @pyqtSlot()
    def foreground(self):
        if self.lens:
            self.lens.hide()
        if not self.api.current:
            self.release()
        self.exit_button.hide()
        if self.host:
            self.set_host_active(False)
            self.host.hide()
        self.toggle_fullscreen()
        self.setWindowOpacity(0.90 if self.api.current and not self.api.state['prefs']['compat'] and self.api.state['prefs']['overlay'] else 1)
        self.raise_()
        self.activateWindow()

    def evaluate_js(self, source):
        self.script.emit(source)

    @pyqtSlot(str)
    def execute(self, source):
        if self.browser and source.startswith(('padInput(','Arcade.direction(')):
            if source.startswith(('padInput("back",','padInput("menu",')):
                self.close_browser()
            return
        self.page().runJavaScript(source)
