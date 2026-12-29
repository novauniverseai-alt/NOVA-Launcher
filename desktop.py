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
from PyQt5.QtCore import QUrl
import weblinks


class LocalPage(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, main):
        return main and url.scheme() == 'data'


class Bridge(QObject):
    @pyqtSlot(str, str, result=str)
    def request(self, op, payload):
        return json.dumps(self.parent().api.request(op, json.loads(payload)), ensure_ascii=False)


class Desktop(QWebEngineView):
    script = pyqtSignal(str)
    bring_back = pyqtSignal()

    def __init__(self, api, html):
        super().__init__()
        self.api = api
        self.timer_save=QTimer(self)
        self.timer_save.timeout.connect(api.checkpoint)
        self.timer_save.start(30000)
        self.stop = threading.Event()
        self.game=None
        self.host=None
        self.host_active=False
        self.hotkey=False
        self.mirror=self.lens=None
        self.poll=QTimer(self)
        self.poll.setInterval(300)
        self.poll.timeout.connect(self.detect)
        self.webform=None
        self.form_poll=QTimer(self)
        self.form_poll.setInterval(350)
        self.form_poll.timeout.connect(self.check_website)
        self.setWindowTitle('NOVA 0.15')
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
 request=(op,arg)=>new Promise(resolve=>{
  channel.objects.nova.request(op,JSON.stringify(arg),data=>resolve(JSON.parse(data)))
 })
 refresh()
})
"""
        self.loadFinished.connect(self.ready)
        self.setHtml(html.replace('</body>', '<script>'+bootstrap+'</script></body>'))

    def start(self):
        if not self.api.safe and self.api.state['prefs']['full']:
            self.showFullScreen()
        else:
            self.show()

    def ready(self, ok):
        if ok and not self.api.safe and sys.platform=='win32':
            from pad import listen
            threading.Thread(target=listen,args=(self,self.api),daemon=True).start()

    def closeEvent(self, event):
        try:
            self.release()
        except OSError as exc:
            event.ignore()
            QMessageBox.warning(self,'NOVA',str(exc))
            return
        self.stop_website()
        self.api.checkpoint(True)
        if self.api.remote:
            self.api.remote.stop.set()
        self.stop.set()
        super().closeEvent(event)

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

    def pick(self, kind):
        if kind == 'folder':
            return QFileDialog.getExistingDirectory(self,'Рабочая папка')
        if kind=='export':
            return QFileDialog.getSaveFileName(self,'Экспорт','NOVA-games.json','NOVA (*.json)')[0]
        masks = {'chip':'CHIP-8 (*.ch8 *.c8)','music':'Музыка (*.ogg *.wav)','movie':'Видео (*.webm)','archive':'NOVA (*.zip)','wall':'Фон (*.png *.jpg *.jpeg *.webp *.bmp)','rom':'Файлы игр (*)','import':'NOVA (*.json)','exe':'Программы (*.exe)', 'image':'Изображения (*.png *.jpg *.jpeg *.ico *.webp *.bmp)'}
        return QFileDialog.getOpenFileName(self,'Выбрать файл','',masks[kind])[0]

    def toggle_fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def launch(self,pid,config):
        if sys.platform!='win32':
            return self.minimize()
        if self.game:
            self.release()
        self.game=GameWindow(pid,config)
        self.hotkey=bool(c.windll.user32.RegisterHotKey(w.HWND(int(self.winId())),417,0x4006,0x79))
        if config['mode']=='classic':
            self.minimize()
        if config['mode']!='classic' or config['size']!='native':
            self.poll.start()

    def nativeEvent(self,kind,message):
        if sys.platform=='win32':
            msg=w.MSG.from_address(int(message))
            if msg.message==0x0312 and msg.wParam==417:
                QTimer.singleShot(0,self.open_menu)
                return True,0
        return super().nativeEvent(kind,message)

    def open_menu(self):
        if self.api.current:
            self.foreground()
            self.execute('gameMenu()')

    def build_host(self):
        self.host=QWidget(self)
        self.host.setAttribute(Qt.WA_NativeWindow)
        self.host.setStyleSheet('background:#0c0e21;color:white;font:14px "Segoe UI";')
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
            self.surface.setGeometry(0,43,self.width(),max(1,self.height()-43))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if getattr(self,'host',None):
            self.arrange()
            if self.host_active:
                QTimer.singleShot(0,self.fit_host)

    def fit_host(self):
        if self.game and self.host_active and not self.isMinimized():
            try:
                self.game.layout()
            except OSError as exc:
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
        if self.host_active:
            if not g.ours(g.hwnd):
                self.fallback('Игра сменила окно')
            return
        if g.hwnd and g.parent:
            return
        if time.monotonic()>g.deadline:
            self.fallback('Главное окно не найдено за 25 секунд')
            return
        try:
            if not g.find():
                return
            self.poll.stop()
            if g.config['mode']=='inside':
                self.show()
                self.raise_()
                self.activateWindow()
                self.build_host()
                g.attach(int(self.surface.winId()))
                self.host_active=True
                self.poll.start()
            elif g.config['mode']=='above' and g.config.get('mirror')=='on':
                self.start_mirror(g)
            else:
                g.attach()
        except (OSError,ValueError) as exc:
            self.fallback(str(exc))

    def fallback(self,text):
        self.poll.stop()
        try:
            self.detach()
        except OSError as exc:
            text=str(exc)
        self.execute('error('+json.dumps(text+'. Проверьте окно игры через Alt+Tab.')+')')

    def detach(self):
        self.poll.stop()
        self.stop_mirror()
        if self.game:
            self.game.detach()
            self.game.config['mode']='above'
        self.host_active=False
        if self.host:
            self.host.hide()
            self.host.deleteLater()
            self.host=None

    def release(self):
        self.poll.stop()
        self.detach()
        self.game=None
        if self.hotkey:
            c.windll.user32.UnregisterHotKey(w.HWND(int(self.winId())),417)
            self.hotkey=False

    def resume(self):
        if not self.game or self.game.config['mode']=='classic':
            self.minimize()
        elif self.host and self.game.ours(self.game.hwnd):
            self.setWindowOpacity(1)
            self.host_active=True
            self.arrange()
            self.host.show()
            self.host.raise_()
            self.fit_host()
        elif not self.game.ours(self.game.hwnd):
            self.minimize()
        if self.game:
            self.game.focus()

    def close_game(self,pid):
        from pad import close_windows
        if self.game and self.game.parent:
            self.resume()
            if self.game.ours(self.game.hwnd) and self.game.u.PostMessageW(self.game.hwnd,16,0,0):
                return
            raise OSError('Закройте игру через её меню')
        close_windows(pid)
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
        if self.host:
            self.host_active=False
            self.host.hide()
        self.showFullScreen() if not self.api.safe and self.api.state['prefs']['full'] else self.showNormal()
        self.setWindowOpacity(0.90 if self.api.current and self.api.state['prefs']['overlay'] else 1)
        self.raise_()
        self.activateWindow()

    def evaluate_js(self, source):
        self.script.emit(source)

    @pyqtSlot(str)
    def execute(self, source):
        self.page().runJavaScript(source)
