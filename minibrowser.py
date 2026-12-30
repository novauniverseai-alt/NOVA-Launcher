"""Private iframe viewer. No QWebChannel or access to the launcher page."""
from html import escape
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLineEdit,
                             QPushButton, QLabel, QShortcut, QApplication)
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWebEngineWidgets import (QWebEngineView, QWebEnginePage,
                                      QWebEngineProfile, QWebEngineSettings)
from PyQt5.QtWebEngineCore import QWebEngineUrlRequestInterceptor
import weblinks


def frame_html(address):
    src=escape(weblinks.address(address),quote=True)
    return """<!doctype html><html lang="ru"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; frame-src https: http:">
<style>html,body,iframe{border:0;margin:0;width:100%;height:100%;display:block;background:white}</style>
<iframe title="Веб-страница" sandbox="allow-scripts allow-forms allow-same-origin allow-pointer-lock"
referrerpolicy="no-referrer" src="__SRC__"></iframe></html>""".replace("__SRC__",src)


class NetworkOnly(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self,request):
        if request.requestUrl().scheme() not in ('https','http','data','blob','about','wss','ws'):
            request.block(True)


class FramePage(QWebEnginePage):
    def __init__(self,*args):
        super().__init__(*args)
        self.wrappers={}

    def acceptNavigationRequest(self,url,kind,main):
        if main:
            return bytes(url.toEncoded()) in self.wrappers
        return url.scheme() in ('https','http','about','blob')

    def chooseFiles(self,*args):
        return []

    def createWindow(self,*args):
        return None


class MiniBrowser(QWidget):
    def __init__(self,owner,address,game_key=None):
        super().__init__(owner)
        self.setAttribute(Qt.WA_StyledBackground,True)
        self.owner=owner
        self.game_key=game_key
        self.setStyleSheet("""
            QWidget{color:#f5f5ff;background:#13152c;font:14px 'Segoe UI'}
            QPushButton,QLineEdit{padding:7px;border:1px solid #45496d;border-radius:9px;background:#252843}
            QPushButton:hover,QPushButton:focus,QLineEdit:focus{border-color:#b9adff;background:#353755}
            QPushButton#return{background:#a897ff;color:#16132b;font-weight:bold}
            QLabel{color:#c6c4dc;font-size:12px}
        """)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(8,7,8,7)
        bar=QHBoxLayout()
        bar.setSpacing(5)
        layout.addLayout(bar)
        def button(title,action,tip):
            b=QPushButton(title)
            b.clicked.connect(action)
            b.setToolTip(tip)
            bar.addWidget(b)
            return b

        self.view=QWebEngineView(self)
        self.view.setContextMenuPolicy(Qt.NoContextMenu)
        self.view.setAcceptDrops(False)
        self.profile=QWebEngineProfile(self)
        self.guard=NetworkOnly(self.profile)
        self.profile.setUrlRequestInterceptor(self.guard)
        self.profile.downloadRequested.connect(lambda item:item.cancel())
        self.page=FramePage(self.profile,self.view)
        self.view.setPage(self.page)
        settings=self.page.settings()
        for flag in (QWebEngineSettings.LocalContentCanAccessFileUrls,
                     QWebEngineSettings.JavascriptCanOpenWindows,
                     QWebEngineSettings.JavascriptCanAccessClipboard,
                     QWebEngineSettings.PluginsEnabled):
            settings.setAttribute(flag,False)
        settings.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls,True)
        self.page.featurePermissionRequested.connect(lambda origin,feature:
            self.page.setFeaturePermission(origin,feature,QWebEnginePage.PermissionDeniedByUser))
        button('‹ NOVA',self.leave,'Вернуться в библиотеку · Esc').setObjectName('return')
        self.back=button('←',self.view.back,'Назад')
        self.forward=button('→',self.view.forward,'Вперёд')
        button('↻',self.load,'Загрузить введённый адрес заново')
        self.address=QLineEdit()
        self.address.setMaxLength(4096)
        self.address.setPlaceholderText('Введите адрес сайта и нажмите Enter')
        self.address.returnPressed.connect(self.load)
        bar.addWidget(self.address,1)
        button('Перейти',self.load,'Открыть адрес во фрейме')
        button('Копировать',self.copy_address,'Скопировать введённый адрес')
        layout.addWidget(self.view,1)
        self.notice=QLabel()
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        self.view.loadFinished.connect(self.finished)
        self.view.urlChanged.connect(self.sync_address)
        for action in (QWebEnginePage.Back,QWebEnginePage.Forward):
            self.page.action(action).changed.connect(self.history_state)
        self.history_state()
        for key,handler in [('Esc',self.leave),('Ctrl+Shift+F10',self.leave),('Ctrl+L',self.focus_address)]:
            shortcut=QShortcut(QKeySequence(key),self)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(handler)
        self.setGeometry(owner.rect())
        self.show()
        self.raise_()
        self.address.setText(address)
        if address:
            self.load()
        else:
            self.notice.setText('Открывайте только знакомые сайты. Не вводите пароли в устаревшем движке Windows 7.')
            self.focus_address()

    def focus_address(self):
        self.address.setFocus()
        self.address.selectAll()

    def sync_address(self,url):
        address=self.page.wrappers.get(bytes(url.toEncoded()))
        if address:
            self.address.setText(address)
        self.history_state()

    def history_state(self,*args):
        self.back.setEnabled(self.view.history().canGoBack())
        self.forward.setEnabled(self.view.history().canGoForward())

    def finished(self,ok):
        self.history_state()
        if not ok:
            self.notice.setText('Не удалось загрузить страницу. Проверьте адрес и соединение.')
        else:
            self.notice.setText('Если сайт запрещает iframe, страница может быть пустой. Копируется исходный адрес.')

    def load(self):
        try:
            url=weblinks.address(self.address.text())
        except ValueError as exc:
            self.notice.setText(str(exc))
            return
        self.address.setText(url)
        self.notice.setText('Загрузка…')
        wrapper=QUrl.fromEncoded(b'data:text/html;charset=utf-8,'+bytes(QUrl.toPercentEncoding(frame_html(url))))
        self.page.wrappers[bytes(wrapper.toEncoded())]=url
        if wrapper==self.view.url():
            self.view.reload()
        else:
            self.view.setUrl(wrapper)
        self.view.setFocus()

    def copy_address(self):
        try:
            QApplication.clipboard().setText(weblinks.address(self.address.text()))
            self.notice.setText('Адрес скопирован')
        except ValueError as exc:
            self.notice.setText(str(exc))

    def leave(self):
        self.owner.close_browser()
