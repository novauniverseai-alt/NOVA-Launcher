import ctypes as c
from ctypes import wintypes as w
import time, os, json, sys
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


def listen(win,api):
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
        return
    setup(s)
    pads={}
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
        while not stop.wait(.024 if pads else .4):
            now=time.monotonic()
            s.SDL_PumpEvents()
            s.SDL_FlushEvents(0,65535)
            if now>next_scan:
                next_scan=now+.8
                for key,p in list(pads.items()):
                    if not s.SDL_JoystickGetAttached(p['joy']):
                        close_pad(s,p)
                        del pads[key]
                for i in range(s.SDL_NumJoysticks()):
                    key=s.SDL_JoystickGetDeviceInstanceID(i)
                    if key<0 or key in pads:
                        continue
                    p=open_pad(s,i)
                    if p:
                        pads[key]=p
                api.connected=bool(pads)
            prefs=api.state['prefs']
            pid=w.DWORD()
            u.GetWindowThreadProcessId(w.HWND(u.GetForegroundWindow()),c.byref(pid))
            active=pid.value==os.getpid()
            status=[]
            directions=['','']
            duo=bool(api.arcade and api.arcade[0] in ('arena','neon','tanks','football'))
            browser=getattr(api,'webproc',None)
            web=browser and browser.pid==pid.value and browser.poll() is None
            wanted=set()
            mode=None
            if api.current and not api.safe and pid.value==api._pid:
                mode=next((g.get('keys') for g in api.state['games'] if g['id']==api.current),None)
            index=-1
            for instance,p in pads.items():
                config=prefs['devices'].get(p['model'],{})
                layout=config.get('layout',p['kind'])
                ready=bool(p['ptr'] or config.get('raw'))
                if ready:
                    index+=1
                slot=prefs.get('slots',{}).get(str(index),{})
                ptr=p['ptr']
                keys,axes,raw=read_pad(s,p,dict(config,dead=slot.get('dead',prefs['dead'])))
                pressed,p['keys']=keys-p['keys'],keys
                mapping=mapping_for(layout,prefs,config)
                if now>=report:
                    status.append(dict(name=p['name'],keys=sorted(keys),axes=axes,layout=layout,kind=p['kind'],
                                       raw=raw,model=p['model'],instance=instance,slot=index if ready else None,
                                       mapping=mapping,battery=s.SDL_JoystickCurrentPowerLevel(p['joy'])))
                if not ready or not prefs['pad']:
                    continue
                if 5 in pressed and (api.current or web):
                    win.restore()
                    if api.current:
                        win.evaluate_js('gameMenu()')
                    continue
                if web:
                    dx,dy=[int(v/2600) if abs(v)>8500 else 0 for v in axes[2:4]]
                    if dx or dy:
                        u.mouse_event(1,dx,dy,0,0)
                    if any(mapping[k]=='ok' for k in pressed):
                        u.mouse_event(2,0,0,0,0)
                        u.mouse_event(4,0,0,0,0)
                    for k in pressed:
                        combo={'back':[0xa6],'favorite':[0x74],'edit':[0x7a],'prev':[17,189],'next':[17,187]}.get(mapping[k],[])
                        if combo:
                            for code in combo:
                                u.keybd_event(code,0,0,0)
                            for code in reversed(combo):
                                u.keybd_event(code,0,2,0)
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
                x,y=[axes[i]-center[i] for i in (0,1)] if ptr else (0,0)
                d=next((mapping[k] for k in sorted(keys) if mapping[k] in ('left','right','up','down')),'')
                if not d and max(abs(x),abs(y))>slot.get('dead',prefs['dead'])*327.67:
                    d=('right' if x>0 else 'left') if abs(x)>abs(y) else ('down' if y>0 else 'up')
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
                    power=int(slot.get('rumble',10 if prefs['rumble'] else 0)*550)
                    if power and action in ('left','right','ok'):
                        s.SDL_JoystickRumble(p['joy'],power,power*3//4,45)
                    win.evaluate_js('padInput('+json.dumps(action)+','+str(index)+')')
            send_keys(wanted)
            for i,d in enumerate(directions):
                if held[i]!=d:
                    held[i]=d
                    win.evaluate_js('Arcade.direction('+json.dumps(d)+','+str(i)+')')
            if now>=report:
                api.pads=status
                summary=[{k:p[k] for k in ('name','layout','mapping','slot')} for p in status]
                if summary!=previous:
                    previous=summary
                    win.evaluate_js('controller('+json.dumps(', '.join(p['name'] for p in status))+','+json.dumps(summary)+')')
                report=now+.1
    finally:
        send_keys(set())
    for p in pads.values():
        close_pad(s,p)
    s.SDL_Quit()
