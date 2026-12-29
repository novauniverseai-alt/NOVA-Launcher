"""Window sizing and optional Windows hosting for launched processes."""
import ctypes as c
from ctypes import wintypes as w
import time

MODES=('classic','above','inside')
SIZES=('native','auto','double','triple','fit','integer','custom')


def options(g):
    mode=g.get('mode','inherit')
    size=g.get('size','inherit')
    if mode not in MODES+('inherit',) or size not in SIZES+('inherit',):
        raise ValueError('Выберите режим и размер окна')
    def dimension(key,default):
        raw=str(g.get(key,default)).strip()
        if not raw.isdecimal() or not 120<=int(raw)<=16384:
            raise ValueError('Ширина и высота должны быть от 120 до 16384 пикселей')
        return int(raw)
    return dict(mode=mode,size=size,ratio=g.get('ratio','auto'),anchor=g.get('anchor','center'),
                mirror=g.get('mirror','off'),monitor=g.get('monitor','current'),frame=g.get('frame','dark'),width=dimension('width',1280),height=dimension('height',720),
                aspect=g.get('aspect',True) is not False)


def resolve(game,prefs):
    config=options(game)
    if config['mode']=='inherit':
        config['mode']=prefs['mode']
    if config['size']=='inherit':
        config['size']=prefs['scale']
    return config


def placement(original,area,config):
    """Return a centered client rectangle in available pixels, respecting aspect."""
    ow,oh=original
    x,y,wid,hei=area
    if min(ow,oh,wid,hei)<=0:
        raise ValueError('Недоступный размер окна')
    mode=config['size']
    if mode=='integer':
        n=max(1,min(wid//ow,hei//oh))
        tw,th=ow*n,oh*n
    elif mode=='custom':
        tw,th=config['width'],config['height']
    elif mode=='fit' or (mode=='auto' and (ow<wid*.65 and oh<hei*.65)):
        tw,th=wid,hei
    else:
        factor={'double':2,'triple':3}.get(mode,1)
        tw,th=ow*factor,oh*factor
    tw,th=min(tw,wid),min(th,hei)
    if mode!='integer' and config.get('ratio') in ('4:3','16:9','16:10'):
        ow,oh=map(int,config['ratio'].split(':'))
    if config['aspect'] or mode=='integer':
        scale=min(tw/ow,th/oh)
        tw,th=max(1,round(ow*scale)),max(1,round(oh*scale))
    ax,ay={'left':(0,1),'right':(2,1),'top':(1,0),'bottom':(1,2)}.get(config.get('anchor'),(1,1))
    return x+(wid-tw)*ax//2,y+(hei-th)*ay//2,tw,th


class Monitor(c.Structure):
    _fields_=[('size',w.DWORD),('screen',w.RECT),('work',w.RECT),('flags',w.DWORD)]


def coords(r):
    return r.left,r.top,r.right-r.left,r.bottom-r.top


class GameWindow:
    """Only handle an unowned main window belonging to the exact game PID."""
    def __init__(self,pid,config,api=None):
        self.u=api or c.WinDLL('user32',use_last_error=True)
        if api is None:
            for name in ('GetWindow','GetParent','SetParent','MonitorFromWindow','GetForegroundWindow'):
                getattr(self.u,name).restype=w.HWND
        self.pid=pid
        self.config=config
        self.hwnd=None
        self.parent=None
        self.saved=None
        self.candidate=None
        self.since=0
        self.deadline=time.monotonic()+(90 if config['mode']=='inside' else 25)
        self.waiting_windowed=False
        self.corrections=[]

    def ours(self,h):
        pid=w.DWORD()
        return bool(h and self.u.GetWindowThreadProcessId(h,c.byref(pid)) and pid.value==self.pid)

    def rect(self,h,client=False):
        rect=w.RECT()
        fn=self.u.GetClientRect if client else self.u.GetWindowRect
        if not fn(h,c.byref(rect)):
            raise OSError('Окно недоступно')
        return coords(rect)

    def main_windows(self,include_minimized=False):
        choices=[]
        u=self.u
        @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
        def visit(raw,_):
            h=w.HWND(raw)
            if not self.ours(h) or not u.IsWindowVisible(h) or u.GetWindow(h,4) or (not include_minimized and u.IsIconic(h)):
                return True
            if u.GetWindowLongW(h,-20)&0x80 or (not include_minimized and u.IsHungAppWindow(h)):
                return True
            name=c.create_unicode_buffer(128)
            u.GetClassNameW(h,name,128)
            if name.value in ('#32770','ConsoleWindowClass','tooltips_class32'):
                return True
            try:
                _,_,width,height=self.rect(h,True)
                if (width>=96 and height>=72) or (include_minimized and u.IsIconic(h)):
                    choices.append((width*height,raw))
            except OSError:
                pass
            return True
        u.EnumWindows(visit,0)
        return [w.HWND(raw) for _,raw in sorted(choices,reverse=True)]

    def find(self):
        choices=self.main_windows()
        raw=choices[0].value if choices else None
        now=time.monotonic()
        if not raw or raw!=self.candidate:
            self.candidate=raw
            self.since=now
        elif now-self.since>=(.45 if self.config['mode']=='inside' else .85):
            self.hwnd=w.HWND(raw)
            return True
        return False

    def game_foreground(self,overlay=None):
        raw=self.u.GetForegroundWindow()
        return bool(raw and (raw==overlay or self.ours(w.HWND(raw))))

    def external_target(self,previous=None,overlay=None):
        if self.parent or not self.game_foreground(overlay):
            return None
        # Keep a stable anchor while the game changes focus between windows.
        if previous:
            h=w.HWND(previous)
            if (self.ours(h) and self.u.IsWindowVisible(h) and not self.u.IsIconic(h)
                    and not self.u.GetWindow(h,4)):
                return h
        choices=self.main_windows()
        return choices[0] if choices else None

    def close_game_windows(self):
        # Snapshot only the game's top-level windows. Never close a new
        # confirmation dialog created in response to the first WM_CLOSE.
        targets=self.main_windows(include_minimized=True)
        if self.parent and self.ours(self.hwnd):
            targets.insert(0,self.hwnd)
        if not targets:
            raise OSError('Окно игры не найдено. Проверьте диалог игры через Alt+Tab.')
        for h in targets:
            if self.ours(h) and not self.u.IsWindowEnabled(h):
                raise OSError('Сначала ответьте на запрос в окне игры.')
        sent=False
        for h in targets:
            if self.ours(h) and self.u.IsWindowEnabled(h):
                sent=bool(self.u.PostMessageW(h,0x0010,0,0)) or sent
        if not sent:
            raise OSError('Игра отклонила запрос. Закройте её через меню игры.')

    def request_close(self,h):
        # WM_CLOSE lets the game save or cancel. Do not terminate the process.
        if not self.ours(h) or not self.u.PostMessageW(h,0x0010,0,0):
            raise OSError('Игра отклонила закрытие. Используйте её меню выхода.')

    def work_area(self):
        info=Monitor()
        info.size=c.sizeof(info)
        mon=self.u.MonitorFromWindow(self.hwnd,2)
        target=self.config.get('monitor')
        if target in ('1','2','3') and self.config['mode']=='above':
            monitors=[]
            @c.WINFUNCTYPE(w.BOOL,w.HANDLE,w.HDC,c.POINTER(w.RECT),w.LPARAM)
            def collect(handle,dc,rect,data):
                monitors.append(handle)
                return True
            self.u.EnumDisplayMonitors(None,None,collect,0)
            if len(monitors)>=int(target):
                mon=monitors[int(target)-1]
        if not self.u.GetMonitorInfoW(w.HANDLE(mon),c.byref(info)):
            raise OSError('Не удалось определить размер монитора')
        return coords(info.screen),coords(info.work)

    def move(self,rect,flags=0,refresh=True):
        # Do not activate a game or force a frame redraw during drift correction.
        if refresh:
            flags|=0x0020|0x0040
        if not self.ours(self.hwnd) or not self.u.SetWindowPos(self.hwnd,None,*rect,flags):
            raise OSError('Игра отклонила изменение окна')

    def style(self,value):
        c.set_last_error(0)
        old=self.u.SetWindowLongW(self.hwnd,-16,c.c_long(value))
        if not old and c.get_last_error():
            raise OSError('Не удалось изменить оформление окна')

    def attach(self,parent=None):
        u,h=self.u,self.hwnd
        if not self.ours(h) or u.IsHungAppWindow(h):
            raise OSError('Игра не отвечает')
        rect=self.rect(h)
        screen,work=self.work_area()
        _,_,ow,oh=self.rect(h,True)
        self.original=(ow,oh)
        if (rect[2]>=screen[2] and rect[3]>=screen[3] or u.IsZoomed(h)) and not parent:
            raise OSError('Для настройки размера переключите игру в оконный режим')
        if parent:
            old=u.GetWindowLongW(h,-16)&0xffffffff
            self.saved=(old,rect)
            try:
                # WS_CHILD, without top-level WS_POPUP, caption and sizing frame.
                self.style((old&~0x80cf0000)|0x40000000)
                self.parent=w.HWND(parent)
                u.SetParent(h,self.parent)
                if u.GetParent(h)!=parent:
                    raise OSError('Игра не разрешила встраивание')
                self.layout()
            except Exception:
                self.detach()
                raise
        elif self.config['size']!='native' or self.config.get('monitor')!='current' or self.config.get('anchor')!='center':
            dw,dh=rect[2]-ow,rect[3]-oh
            area=work[:2]+(work[2]-dw,work[3]-dh)
            x,y,width,height=placement(self.original,area,self.config)
            if (width,height)!=self.original or self.config['size']!='auto':
                self.move((x,y,width+dw,height+dh))
        self.focus()

    def windowed(self):
        # Allow a game to finish its fullscreen intro before embedding it.
        if self.u.IsZoomed(self.hwnd):
            self.u.ShowWindowAsync(self.hwnd,9)
            return False
        screen,_=self.work_area()
        rect=self.rect(self.hwnd)
        return rect[2]<screen[2] or rect[3]<screen[3]

    def keep_inside(self):
        if not self.parent or not self.ours(self.hwnd) or self.u.IsHungAppWindow(self.hwnd):
            return
        if self.u.GetParent(self.hwnd)!=self.parent.value:
            raise OSError('Игра отсоединила окно')
        if self.u.IsIconic(self.hwnd):
            return
        area=self.rect(self.parent,True)
        if min(area[2:])<2:
            return
        target=placement(self.original,area,self.config)
        x,y,width,height=self.rect(self.hwnd)
        pt=w.POINT(x,y)
        if not self.u.ScreenToClient(self.parent,c.byref(pt)):
            return
        actual=(pt.x,pt.y,width,height)
        if all(abs(a-b)<=1 for a,b in zip(actual,target)):
            return
        now=time.monotonic()
        self.corrections=[t for t in self.corrections if now-t<3]
        if len(self.corrections)>=4:
            # Some engines enforce a fixed resolution. Center the actual size
            # without continuously triggering their resize callbacks.
            target=placement((width,height),area,dict(self.config,size='native',ratio='auto'))
            if actual[:2]!=target[:2]:
                self.move(target,0x0015,refresh=False)
            return
        self.corrections.append(now)
        self.move(target,0x0014,refresh=False)

    def layout(self):
        if self.parent and self.ours(self.hwnd):
            self.move(placement(self.original,self.rect(self.parent,True),self.config),0x14)

    def focus(self):
        if self.ours(self.hwnd):
            if self.u.IsIconic(self.hwnd):
                self.u.ShowWindowAsync(self.hwnd,9)
            if self.parent:
                self.u.SetFocus(self.hwnd)
            else:
                self.u.SetForegroundWindow(self.hwnd)

    def detach(self):
        if self.saved and self.ours(self.hwnd):
            style,rect=self.saved
            if self.parent and self.u.GetParent(self.hwnd)==self.parent.value:
                self.u.SetParent(self.hwnd,None)
                if self.u.GetParent(self.hwnd)==self.parent.value:
                    raise OSError('Сначала закройте игру через её меню')
            self.style(style)
            self.move(rect)
        self.parent=self.saved=None


class ThumbnailProperties(c.Structure):
    _fields_=[('flags',w.DWORD),('destination',w.RECT),('source',w.RECT),
              ('opacity',c.c_ubyte),('visible',w.BOOL),('client_only',w.BOOL)]


class Mirror:
    """Read-only DWM view. Keep keyboard and controller focus on the original."""
    def __init__(self,game,target):
        self.dwm=c.windll.dwmapi
        self.handle=w.HANDLE()
        if self.dwm.DwmRegisterThumbnail(w.HWND(target),game.hwnd,c.byref(self.handle)):
            raise OSError('Лупа недоступна. Проверьте Windows Aero')
        _,_,width,height=game.rect(w.HWND(target),True)
        props=ThumbnailProperties(1|4|8|16,w.RECT(0,0,width,height),w.RECT(),255,True,True)
        if self.dwm.DwmUpdateThumbnailProperties(self.handle,c.byref(props)):
            self.close()
            raise OSError('Не удалось увеличить изображение')

    def close(self):
        if self.handle:
            self.dwm.DwmUnregisterThumbnail(self.handle)
            self.handle=None
