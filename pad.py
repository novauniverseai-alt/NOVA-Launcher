import ctypes as c
from ctypes import wintypes as w
import time, os, json, sys, struct, mmap
from pathlib import Path


def close_windows(pid):
    u = c.windll.user32
    sent = []
    @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def visit(hwnd,_):
        p = w.DWORD()
        u.GetWindowThreadProcessId(w.HWND(hwnd),c.byref(p))
        if p.value==pid and u.IsWindowVisible(w.HWND(hwnd)):
            sent.append(u.PostMessageW(w.HWND(hwnd),16,0,0))
        return True
    u.EnumWindows(visit,0)
    if not any(sent):
        raise RuntimeError('Окно не найдено. Закройте игру через её меню.')


def setup(s):
    for name in ('GameControllerOpen','GameControllerGetJoystick','JoystickOpen'):
        getattr(s,'SDL_'+name).restype=c.c_void_p
    for name in ('GameControllerName','JoystickName'):
        getattr(s,'SDL_'+name).restype=c.c_char_p
    for name in ('GameControllerGetAxis','JoystickGetAxis'):
        getattr(s,'SDL_'+name).restype=c.c_short
    for name in ('JoystickGetProduct','JoystickGetVendor'):
        getattr(s,'SDL_'+name).restype=c.c_ushort
    for name in ('JoystickGetHat','JoystickGetButton','GameControllerGetButton'):
        getattr(s,'SDL_'+name).restype=c.c_ubyte


def family(kind,name):
    if kind in (5,11,12,13):
        return 'switch'
    if kind in (3,4,7):
        return 'ps'
    if kind in (1,2):
        return 'xbox'
    name=name.lower()
    if any(word in name for word in ('switch','nintendo','joy-con')):
        return 'switch'
    if any(word in name for word in ('playstation','dualshock','dualsense','ps4','ps5')):
        return 'ps'
    return 'xbox'


def open_pad(s,i):
    ptr=c.c_void_p(s.SDL_GameControllerOpen(i)) if s.SDL_IsGameController(i) else None
    joy=c.c_void_p(s.SDL_GameControllerGetJoystick(ptr) if ptr else s.SDL_JoystickOpen(i))
    if not joy:
        if ptr:
            s.SDL_GameControllerClose(ptr)
        return
    name=((s.SDL_GameControllerName(ptr) if ptr else s.SDL_JoystickName(joy)) or b'Gamepad').decode(errors='replace')
    counts=[max(0,min(limit,fn(joy))) for fn,limit in
            [(s.SDL_JoystickNumButtons,128),(s.SDL_JoystickNumAxes,16),(s.SDL_JoystickNumHats,4)]]
    kind=family(s.SDL_GameControllerGetType(ptr),name) if ptr else 'generic'
    model='%04x:%04x:%s:%s:%s'%(s.SDL_JoystickGetVendor(joy),s.SDL_JoystickGetProduct(joy),
                                kind,','.join(map(str,counts)),name)
    return dict(ptr=ptr,joy=joy,model=model,name=name,kind=kind,counts=counts,keys=set(),repeat=0,d='',combo=0)


def close_pad(s,p):
    if p['ptr']:
        s.SDL_GameControllerClose(p['ptr'])
    else:
        s.SDL_JoystickClose(p['joy'])


def read_pad(s,p,config):
    ptr,joy=p['ptr'],p['joy']
    if ptr:
        keys={i for i in range(21) if s.SDL_GameControllerGetButton(ptr,i)}
        axes=[s.SDL_GameControllerGetAxis(ptr,i) for i in range(6)]
        keys.update(i+17 for i in (4,5) if axes[i]>18000)
        return keys,axes,None
    buttons,naxes,hats=p['counts']
    raw=['b'+str(i) for i in range(buttons) if s.SDL_JoystickGetButton(joy,i)]
    for i in range(hats):
        value=s.SDL_JoystickGetHat(joy,i)
        raw.extend('h%d:%d'%(i,bit) for bit in (1,2,4,8) if value&bit)
    values=[s.SDL_JoystickGetAxis(joy,i) for i in range(naxes)]
    neutral=config.get('neutral',[])
    active=set(raw)
    for i,(v,zero) in enumerate(zip(values,neutral)):
        if abs(v-zero)>config.get('dead',45)*327.67:
            active.add('a%d%s'%(i,'+' if v>zero else '-'))
    keys={i for i,code in enumerate(config.get('raw',[])[:23]) if code in active}
    return keys,[0]*6,dict(pressed=raw,values=values)


def mapping_for(layout,prefs,config):
    mapping=['back','ok','favorite','edit','menu','menu','settings','random','click','prev','next',
             'up','down','left','right','shot','','','','','','prev','next']
    if (layout!='switch') != bool(prefs['swap']):
        mapping[:2]=mapping[:2][::-1]
    for k,v in config.get('buttons',prefs['buttons']).items():
        if k.isdecimal() and int(k)<len(mapping):
            mapping[int(k)]=v
    return mapping


def bridge_packet(data,now):
    # The producer uses an odd sequence while copying a 24-byte snapshot.
    if len(data)!=24:
        return None
    seq,stamp,live,bits,*axes=struct.unpack('<IIII4h',data)
    if not seq or seq&1 or not live&1 or live&~119 or ((now-stamp)&0xffffffff)>700:
        return None
    if live&2: # Bridge owns the pad but NOVA is not the input destination.
        return set(),[0]*6,None
    keys={i for i in range(16) if bits&(1<<i)}
    for k in (16,17):
        if bits&(1<<k):
            keys.add(k+5)
            axes.append(32767)
        else:
            axes.append(0)
    return keys,axes,None


class BridgePad:
    def __init__(self):
        self.flags=0
        self.pad=dict(ptr=None,joy=None,model='NOVA Bridge USB',name='NOVA Bridge',kind='switch',
                      keys=set(),repeat=0,d='',combo=0)
        try:
            self.view=mmap.mmap(-1,24,tagname=r'Local\NovaBridgePadV1')
        except (OSError,ValueError):
            self.view=None

    def poll(self):
        if self.view is None:
            return None
        for _ in range(3):
            snapshot=self.view[:]
            if snapshot[:4]==self.view[:4] and not snapshot[0]&1:
                now=c.windll.kernel32.GetTickCount()
                _,stamp,flags=struct.unpack_from('<III',snapshot)
                self.flags=flags if ((now-stamp)&0xffffffff)<=700 else 0
                return bridge_packet(snapshot,now)
        return None


def pad_status(p,keys,axes,raw,ready,enabled,flags=0):
    # Don't count a centred stick, idle heartbeat, or mere device enumeration.
    if raw:
        p.setdefault('baseline',raw['values'])
        moved=any(abs(a-b)>8000 for a,b in zip(raw['values'],p['baseline']))
        if raw['pressed'] or moved:p['verified']=True
    if keys or any(abs(v)>8500 for v in axes[:4]) or flags&4:
        p['verified']=True
    if not enabled:return 'disabled'
    if flags&32:return 'paused'
    if flags&2:return 'inactive'
    if not ready:return 'unmapped'
    return 'live' if p.get('verified') else 'waiting'


def stick_direction(axes,center,dead):
    x,y=(axes[i]-center[i] for i in (0,1))
    if max(abs(x),abs(y))<=dead*327.67:return ''
    return ('right' if x>0 else 'left') if abs(x)>abs(y) else ('down' if y>0 else 'up')


def log_pad(api,message):
    log=api.path.parent/'controller.log'
    try:
        if log.exists() and log.stat().st_size>65536:
            log.replace(log.with_suffix('.old'))
        with log.open('a',encoding='utf8') as fp:
            print(time.strftime('%Y-%m-%d %H:%M:%S'),message,file=fp)
    except OSError:
        pass


def bridge_window():
    if sys.platform!='win32':return None
    user=c.windll.user32
    user.FindWindowW.restype=w.HWND
    return user.FindWindowW('NOVABridgeWindow',None)


def listen(win,api):
    while not win.stop.is_set():
        try:
            poll_devices(win,api)
            return
        except Exception as exc:
            log_pad(api,'Сбой чтения: '+str(exc))
            api.connected=False
            api.pads=[]
            api.pad_error='Сбой чтения геймпада. Повтор через 3 секунды.'
            win.evaluate_js('controller("",[],true)')
            win.stop.wait(3)


def poll_devices(win,api):
    stop = win.stop
    u = c.windll.user32
    u.GetForegroundWindow.restype = w.HWND
    os.environ['SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS']='1'
    os.environ['SDL_GAMECONTROLLER_USE_BUTTON_LABELS']='0'
    os.environ['SDL_JOYSTICK_HIDAPI_SWITCH']='1'
    dll = Path(sys.executable).parent/'lib/pygame/SDL2.dll'
    if not dll.exists():
        import pygame
        dll = Path(pygame.__file__).parent/'SDL2.dll'
    s = c.CDLL(str(dll))
    if s.SDL_Init(0x2000):
        raise OSError('SDL_Init')
    setup(s)
    pads={}
    bridge=BridgePad()
    linked=False
    # Let Bridge initialise USB before the local SDL instance opens a Pro.
    defer_until=time.monotonic()+3 if (os.getenv('NOVA_WAIT_BRIDGE') or bridge_window()) else 0
    next_scan=report=0
    previous=None
    held=['','']
    injected=set()
    def send_keys(wanted):
        for key in injected-wanted:
            u.keybd_event(key,u.MapVirtualKeyW(key,0),2+int(37<=key<=40),0)
        for key in wanted-injected:
            u.keybd_event(key,u.MapVirtualKeyW(key,0),int(37<=key<=40),0)
        injected.clear()
        injected.update(wanted)
    try:
        while not stop.wait(.008 if linked or pads else .1):
            now=time.monotonic()
            s.SDL_PumpEvents()
            s.SDL_FlushEvents(0,65535)
            prefs=api.state['prefs']
            if api.pad_reset.is_set():
                api.pad_reset.clear()
                for p in pads.values():close_pad(s,p)
                pads.clear()
                defer_until=now+2 if bridge_window() else 0
                next_scan=report=0
                bridge.pad.update(keys=set(),d='',verified=False)
                log_pad(api,'Повторный поиск')
            packet=bridge.poll() if prefs.get('bridgePad',True) else None
            if packet is not None:defer_until=0
            name='NOVA Pad' if bridge.flags&64 else 'NOVA Bridge'
            if bridge.pad['name']!=name:
                bridge.pad.update(name=name,model='NOVA Pad Android' if bridge.flags&64 else 'NOVA Bridge USB',keys=set(),d='',combo=0,verified=False)
                report=0
            if linked!=(packet is not None):
                linked=packet is not None
                next_scan=0
                bridge.pad.update(keys=set(),d='',combo=0,verified=False)
            if now>next_scan:
                next_scan=now+.8
                for key,p in list(pads.items()):
                    if not s.SDL_JoystickGetAttached(p['joy']) or (linked and p.get('pro')):
                        close_pad(s,p)
                        del pads[key]
                for i in range(s.SDL_NumJoysticks()):
                    key=s.SDL_JoystickGetDeviceInstanceID(i)
                    if key<0 or key in pads:
                        continue
                    if (linked or now<defer_until) and (s.SDL_GameControllerTypeForIndex(i)==5 or
                                   (s.SDL_JoystickGetDeviceVendor(i)&65535,s.SDL_JoystickGetDeviceProduct(i)&65535)==(0x057e,0x2009)):
                        continue
                    p=open_pad(s,i)
                    if p:
                        p['pro']=s.SDL_GameControllerTypeForIndex(i)==5 or p['model'].startswith('057e:2009:')
                        pads[key]=p
            error='Не удалось открыть Pro Controller в Bridge' if bridge.flags==8 and prefs.get('bridgePad',True) else ''
            if api.pad_error!=error:
                api.pad_error=error
                previous=None
            pid=w.DWORD()
            u.GetWindowThreadProcessId(w.HWND(u.GetForegroundWindow()),c.byref(pid))
            active=pid.value==os.getpid()
            status=[]
            directions=['','']
            duo=bool(api.arcade and api.arcade[0] in ('arena','neon','tanks','football'))
            wanted=set()
            mode=None
            if api.current and not api.safe and pid.value==api._pid:
                mode=next((g.get('keys') for g in api.state['games'] if g['id']==api.current),None)
            index=-1
            devices=[(-2,bridge.pad),*pads.items()] if linked else pads.items()
            for instance,p in devices:
                via_bridge=instance==-2
                config=prefs['devices'].get(p['model'],{})
                layout=config.get('layout',p['kind'])
                ready=via_bridge or bool(p['ptr'] or config.get('raw'))
                if ready:
                    index+=1
                slot=prefs.get('slots',{}).get(str(index),{})
                keys,axes,raw=packet if via_bridge else read_pad(s,p,dict(config,dead=slot.get('dead',prefs['dead'])))
                pressed,p['keys']=keys-p['keys'],keys
                mapping=mapping_for(layout,prefs,config)
                flags=bridge.flags if via_bridge else 0
                health=pad_status(p,keys,axes,raw,ready,prefs['pad'],flags)
                if now>=report:
                    source='Android · локальная сеть' if flags&64 else 'Bridge · HID' if flags&16 else 'Bridge · SDL' if via_bridge else 'SDL'
                    status.append(dict(name=p['name'],health=health,source=source,keys=sorted(keys),axes=axes,layout=layout,kind=p['kind'],
                                       raw=raw,model=p['model'],instance=instance,slot=index if ready else None,
                                       mapping=mapping,battery=-1 if via_bridge else s.SDL_JoystickCurrentPowerLevel(p['joy'])))
                if not ready or not prefs['pad']:
                    continue
                if via_bridge and (flags&2 or not active or win.host_active or getattr(win,'browser',None)):
                    continue
                if 5 in pressed and api.current:
                    win.restore()
                    win.evaluate_js('gameMenu()')
                    continue
                if {4,6}<=keys:
                    p['combo']=p['combo'] or now
                    if api.current and now-p['combo']>1:
                        win.restore()
                        win.evaluate_js('gameMenu()')
                        p['combo']=now+3600
                    continue
                p['combo']=0
                if index==0 and mode in ('wasd','arrows'):
                    buttons={mapping[k] for k in keys}
                    dead=slot.get('dead',prefs['dead'])*327.67
                    for axis,negative,positive in [(0,'left','right'),(1,'up','down')]:
                        delta=axes[axis]-config.get('center',prefs['center'])[axis]
                        if abs(delta)>dead:
                            buttons.add(positive if delta>0 else negative)
                    codes=[65,87,68,83] if mode=='wasd' else [37,38,39,40]
                    table=dict(zip(('left','up','right','down'),codes))
                    table.update(ok=32,back=27,edit=13)
                    wanted.update(table[k] for k in buttons if k in table)
                    dx,dy=[int(v/2600) if abs(v)>8500 else 0 for v in axes[2:4]]
                    if dx or dy:
                        u.mouse_event(1,dx,dy,0,0)
                    if any(mapping[k]=='click' for k in pressed):
                        u.mouse_event(2,0,0,0,0)
                        u.mouse_event(4,0,0,0,0)
                    continue
                if not active or win.host_active:
                    continue
                action=next((mapping[k] for k in sorted(pressed) if mapping[k]),'')
                center=config.get('center',prefs['center'] if index==0 else [0,0])
                d=next((mapping[k] for k in sorted(keys) if mapping[k] in ('left','right','up','down')),'')
                if not d and (via_bridge or p['ptr']):
                    d=stick_direction(axes,center,slot.get('dead',prefs['dead']))
                if api.arcade:
                    if duo and index>1:
                        continue
                    i=index if duo else 0
                    directions[i]=directions[i] or d
                    if action in ('left','right','down','up'):
                        action=''
                elif d and (d!=p['d'] or now>p['repeat']):
                    action=action or d
                    p['repeat']=now+(.25 if d!=p['d'] else (.065 if d in ('left','right') else .105))
                p['d']=d
                if prefs['cursor'] and not api.arcade:
                    dx,dy=[int(v/2600) if abs(v)>8500 else 0 for v in axes[2:4]]
                    if dx or dy:
                        u.mouse_event(1,dx,dy,0,0)
                    if action=='click':
                        u.mouse_event(2,0,0,0,0)
                        u.mouse_event(4,0,0,0,0)
                if action and action!='click':
                    win.evaluate_js('padInput('+json.dumps(action)+','+str(index)+')')
            send_keys(wanted)
            for i,d in enumerate(directions):
                if held[i]!=d:
                    held[i]=d
                    win.evaluate_js('Arcade.direction('+json.dumps(d)+','+str(i)+')')
            if now>=report:
                api.pads=status
                api.connected=any(p['health']=='live' for p in status)
                summary=[{k:p[k] for k in ('name','layout','mapping','slot','health','source')} for p in status]
                if summary!=previous:
                    previous=summary
                    log_pad(api,api.pad_error or ', '.join(p['source']+' '+p['health'] for p in status) or 'Нет устройств')
                    win.evaluate_js('controller('+json.dumps(', '.join(p['name'] for p in status))+','+json.dumps(summary)+','+json.dumps(bool(api.pad_error))+')')
                report=now+.1
    finally:
        if bridge.view is not None:bridge.view.close()
        send_keys(set())
        for p in pads.values():
            close_pad(s,p)
        s.SDL_Quit()
