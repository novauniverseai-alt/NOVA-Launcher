#include "panel.hpp"
constexpr UINT TRAY=WM_APP+52;
NOTIFYICONDATAW icon{};
UINT taskbar;
void Engine::tick(Tick now){
    float dt=last?std::min(.04f,(now-last)/1000.f):.005f;last=now;
    SDL_PumpEvents();SDL_FlushEvents(SDL_FIRSTEVENT,SDL_LASTEVENT);
    static bool phoneActive=false;
    mobile.poll(now);
    if(phoneActive!=mobile.live){
        reset();confirmed=false;phoneActive=mobile.live;
        if(mobile.live)unplugDeadline=0;
        if(!mobile.live&&!pad&&!fallback)close(now);
    }
    if(!mobile.live)findPad(now);
    HWND h=GetForegroundWindow();
    bool host=h&&GetPropW(h,L"NovaBridgeHost");
    DWORD pid=host?DWORD(uintptr_t(GetPropW(h,L"NovaGamePID"))):0;
    if(h!=focus||gamePID!=pid)change(h,pid);
    if(mobile.live){
        raw=mobile.input;
        if(hasInput(raw))confirmed=true;
    }else{
        readPad(now);
        selectInput(now);
    }
    if(!connected()){
        link.publish(inputError?8:0,{});
        return;
    }
    int request=overrideMode?overrideMode:cfg.mode;
    if(mobile.live&&mobile.mode&&!overrideMode&&request!=Paused)request=mobile.mode;
    bool required=wantsBus(request,persistent);
    if(!bus.ready||!required)bus.send({},required,now);
    int newMode=request==Auto?autoMode:request;
    if(request==Auto&&newMode==Xbox&&!bus.ready)newMode=Desktop;
    bool nova=host&&!pid;
    if(nova&&request!=Paused)newMode=GetPropW(h,L"NovaBrowser")?Desktop:Launcher;
    if(!h||panel.dialog)newMode=Paused;
    if(h==win||panel.menu)newMode=Controls;
    if(newMode!=mode){reset();mode=newMode;}
    state=raw;
    // The phone has its own calibrated centre, sensitivity and dead zone.
    if(!mobile.live){
        shape(state.axes[0],state.axes[1],0,cfg);
        shape(state.axes[2],state.axes[3],1,cfg);
    }
    gate.filter(state);
    int action=gestures.step(state,now);
    bool dedicated=longClose&&defaultCapture(mode,cfg);
    bool eligible=dedicated&&!panel.dialog&&!panel.menu&&action==-1&&
        !(raw.buttons&~bit(Capture))&&(!raw.has(Capture)||state.has(Capture));
    auto event=capture.step(raw.has(Capture),eligible,now);
    if(dedicated)state.buttons&=~bit(Capture);
    if(event==CaptureHold::Shot)output.special(Print);
    if(event==CaptureHold::Close){
        reset();state={};
        closeForeground(h,pid);
    }
    if(action!=-1&&!panel.dialog){
        if(panel.menu&&(action==Minus||action==-2||action==Capture))panel.hide(false);
        switch(action){
            case Home:if(h==win||panel.menu)panel.hide();else panel.show(true);break;
            case A:overrideMode=Xbox;break;
            case B:overrideMode=Desktop;break;
            case X:overrideMode=Keyboard;break;
            case Y:overrideMode=Auto;break;
            case Up:output.tap(VK_VOLUME_UP);break;
            case Down:output.tap(VK_VOLUME_DOWN);break;
            case Right:output.tap(VK_MEDIA_NEXT_TRACK);break;
            case Left:output.tap(VK_MEDIA_PREV_TRACK);break;
            case L:output.tap(VK_VOLUME_MUTE);break;
            case R:output.tap(VK_MEDIA_PLAY_PAUSE);break;
            case R3:output.special(OSK);break;
            case L3:output.chord(VK_LWIN,'D');break;
            case Capture:case -2:goNova(true);break;
            case Plus:panel.show();break;
            case Minus:if(novaWindow())goNova(false);else panel.show(true);break;
        }
        reset();state={};
    }
    unsigned pressed=state.buttons&~previous;previous=state.buttons;
    if(raw.has(Home)){state={};pressed=0;}
    // bit 0 = connected, 1 = not routed to NOVA, 2 = actual input seen,
    // 3 = failed to open, 4 = passive HID, 5 = deliberately paused, 6 = phone.
    unsigned flags=1|(mode==Launcher?0:2)|(confirmed?4:0)|(mobile.live?64:fallback?16:0)|(mode==Paused?32:0);
    link.publish(flags,mode==Launcher?state:State{});
    // Keep the same system controller slot while keyboard/mouse profiles are active.
    Report report{};
    if(mode==Xbox){
        report=makeReport(state,cfg,dt,lt,rt);
        if(mapped(state,cfg).has(Capture)&&!mapped(State{state.buttons&~pressed},cfg).has(Capture))output.special(Print);
    }
    if(bus.ready)bus.send(report,required,now);
    if(mode==Controls&&!panel.dialog)panel.controllerInput(state,pressed,now);
    if(mode==Desktop||mode==Keyboard){
        output.sync(heldKeys(state,cfg,mode));
        auto& bindings=mode==Desktop?cfg.desktop:cfg.keyboard;
        for(int i=0;i<N;i++)if(pressed&bit(i))output.special(bindings[i]);
        output.move(state,dt,cfg,mode);
    }
}
LRESULT CALLBACK proc(HWND h,UINT msg,WPARAM wp,LPARAM lp){
    if(msg==taskbar&&taskbar){Shell_NotifyIconW(NIM_ADD,&icon);return 0;}
    switch(msg){
        case WM_PAINT:if(win){panel.paint();return 0;}break;
        case WM_ERASEBKGND:return 1;
        case WM_LBUTTONUP:panel.click(GET_X_LPARAM(lp),GET_Y_LPARAM(lp));return 0;
        case WM_KEYDOWN:
            if(panel.capture>=0){
                panel.bind(int(wp));panel.refresh();
            }else if(wp==VK_ESCAPE)panel.hide();
            else if(wp==VK_RETURN||wp==VK_SPACE){if(!(lp&(1L<<30)))panel.activate(panel.select);}
            else if(wp==VK_TAB||wp==VK_DOWN||wp==VK_RIGHT)panel.move(1);
            else if(wp==VK_UP||wp==VK_LEFT)panel.move(-1);
            return 0;
        case WM_HOTKEY:engine.overrideMode=Paused;engine.reset();panel.show();panel.say(L"Вывод приостановлен. Выберите режим для продолжения.");return 0;
        case WM_POWERBROADCAST:
            if(wp==PBT_APMSUSPEND||wp==PBT_APMRESUMEAUTOMATIC){mobile.stop();engine.close();}
            return TRUE;
        case TRAY:
            if(lp==WM_LBUTTONUP)panel.show();
            if(lp==WM_RBUTTONUP){
                POINT p;GetCursorPos(&p);SetForegroundWindow(h);
                HMENU menu=CreatePopupMenu();
                AppendMenuW(menu,MF_STRING,501,L"Открыть NOVA Bridge");
                AppendMenuW(menu,MF_STRING,503,L"Приостановить вывод");
                AppendMenuW(menu,MF_STRING,502,L"Выход");
                engine.reset();TrackPopupMenu(menu,TPM_RIGHTBUTTON,p.x,p.y,0,h,nullptr);DestroyMenu(menu);
            }
            return 0;
        case WM_COMMAND:
            if(wp==504){engine.close();engine.overrideMode=Auto;engine.bus.retry=0;return 0;}
            if(wp==501)panel.show();
            if(wp==505)panel.showMobile();
            if(wp==502)DestroyWindow(h);
            if(wp==503){engine.overrideMode=Paused;engine.reset();}
            return 0;
        case WM_CLOSE:panel.hide();return 0;
        case WM_SIZE:if(wp==SIZE_MINIMIZED&&win)panel.hide(false);return 0;
        case WM_DESTROY:PostQuitMessage(0);return 0;
        case WM_QUERYENDSESSION:engine.reset();return TRUE;
    }
    return DefWindowProcW(h,msg,wp,lp);
}
int WINAPI wWinMain(HINSTANCE instance,HINSTANCE,LPWSTR args,int){
    SetDllDirectoryW(L"");SetProcessDPIAware();
    HANDLE guard=CreateMutexW(nullptr,FALSE,L"Local\\NOVABridgeStandalone");
    if(!guard||GetLastError()==ERROR_ALREADY_EXISTS){
        HWND other=FindWindowW(L"NOVABridgeWindow",nullptr);
        if(Str(args)==L"--install"){
            MessageBoxW(nullptr,L"Завершите Bridge в трее перед установкой.",title,MB_ICONINFORMATION);
            return 3;
        }
        if(other&&!GetPropW(other,L"NovaBridgeV3")){
            MessageBoxW(nullptr,L"Открыта старая версия Bridge. Закройте её в трее и запустите NOVA+Bridge.cmd заново.",title,MB_ICONINFORMATION);
            return 3;
        }
        if(other&&Str(args)!=L"--tray"){PostMessageW(other,WM_COMMAND,Str(args)==L"--phone"?505:501,0);SetForegroundWindow(other);}
        return 0;
    }
    initFiles();
    if(Str(args)==L"--install"){
        if(MessageBoxW(nullptr,L"Скопировать Bridge в локальную папку пользователя и запускать в трее при входе в Windows?\n\nДрайвер ViGEmBus устанавливается отдельно.",title,MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2)!=IDYES)return 0;
        if(!installBackground()){
            MessageBoxW(nullptr,L"Не удалось установить Bridge. Проверьте доступ к папке и распакуйте архив полностью.",title,MB_ICONERROR);
            return 4;
        }
        CloseHandle(guard);
        if(INT_PTR(ShellExecuteW(nullptr,L"open",binary.c_str(),L"--tray",nullptr,SW_SHOWNORMAL))<=32){
            MessageBoxW(nullptr,L"Bridge установлен. Войдите в Windows заново для запуска.",title,MB_ICONINFORMATION);
        }else MessageBoxW(nullptr,L"Bridge запущен в трее. Лаунчер можно закрыть. Отключить автозапуск можно во вкладке «Система».",title,MB_ICONINFORMATION);
        return 0;
    }
    SDL_SetMainReady();
    SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS,"1");
    SDL_SetHint(SDL_HINT_GAMECONTROLLER_USE_BUTTON_LABELS,"0");
    SDL_SetHint(SDL_HINT_JOYSTICK_HIDAPI_SWITCH,"1");
    SDL_SetHint(SDL_HINT_JOYSTICK_HIDAPI_SWITCH_PLAYER_LED,"1");
    if(SDL_Init(SDL_INIT_GAMECONTROLLER|SDL_INIT_SENSOR)){
        MessageBoxA(nullptr,SDL_GetError(),"NOVA Bridge / SDL",MB_ICONERROR);return 1;
    }
    engine.bus.init();engine.link.init();engine.reload();
    WNDCLASSW wc{};wc.hInstance=instance;wc.lpszClassName=L"NOVABridgeWindow";wc.lpfnWndProc=proc;
    wc.hCursor=LoadCursor(nullptr,IDC_ARROW);wc.hIcon=LoadIconW(instance,MAKEINTRESOURCEW(1));
    if(!wc.hIcon)wc.hIcon=LoadIconW(nullptr,IDI_APPLICATION);
    RegisterClassW(&wc);
    win=CreateWindowW(wc.lpszClassName,title,WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX,
        CW_USEDEFAULT,CW_USEDEFAULT,880,550,nullptr,nullptr,instance,nullptr);
    if(!win)return 2;
    SetPropW(win,L"NovaBridgeV3",HANDLE(1));
    panel.init();taskbar=RegisterWindowMessageW(L"TaskbarCreated");
    icon.cbSize=sizeof(icon);icon.hWnd=win;icon.uID=1;icon.uFlags=NIF_ICON|NIF_MESSAGE|NIF_TIP;
    icon.uCallbackMessage=TRAY;icon.hIcon=wc.hIcon;lstrcpyW(icon.szTip,title);
    bool tray=Shell_NotifyIconW(NIM_ADD,&icon);
    RegisterHotKey(win,1,MOD_CONTROL|MOD_SHIFT|MOD_NOREPEAT,VK_F9);
    if(Str(args)==L"--phone")panel.showMobile();
    else if(!tray||Str(args)!=L"--tray")panel.show();
#ifdef BRIDGE_TEST
    int slot=SDL_JoystickAttachVirtual(SDL_JOYSTICK_TYPE_GAMECONTROLLER,6,16,0);
    engine.pad=SDL_GameControllerOpen(slot);
    if(!engine.pad)return 12;
    SDL_Joystick *sim=SDL_GameControllerGetJoystick(engine.pad);
    SDL_JoystickSetVirtualAxis(sim,4,-32768);SDL_JoystickSetVirtualAxis(sim,5,-32768);
    Tick start=GetTickCount64();
    bool sawA=false,sawStick=false,sawMenu=false,sawKey=false;
    Config test;test.mode=Desktop;test.keyboard[A]='T';test.dead[0]=27;
    settings(test,L"C:\\Games\\Тест.exe",true);
    Config saved;settings(saved,L"C:\\Games\\Тест.exe",false);
    if(saved.keyboard[A]!='T'||saved.mode!=Desktop||saved.dead[0]!=27)return 15;
    WritePrivateProfileStringW(section(L"C:\\Games\\Тест.exe").c_str(),nullptr,nullptr,ini.c_str());
#endif
    MSG msg;Tick paint=0;
    bool running=true,precision=false;
    while(running){
        while(PeekMessageW(&msg,nullptr,0,0,PM_REMOVE)){
            if(msg.message==WM_QUIT){running=false;break;}
            TranslateMessage(&msg);DispatchMessageW(&msg);
        }
        if(!running)break;
        auto now=GetTickCount64();
        engine.tick(now);
#ifdef BRIDGE_TEST
        auto elapsed=now-start;
        if(elapsed>2450&&elapsed<4600)panel.tab=1+int(elapsed-2450)/550;
        if(engine.pad){
            SDL_JoystickSetVirtualButton(sim,Y,elapsed>500&&elapsed<900);
            SDL_JoystickSetVirtualAxis(sim,0,elapsed>1200&&elapsed<4200?22000:0);
            SDL_JoystickSetVirtualButton(sim,Home,elapsed>4800&&elapsed<5050);
            sawA|=engine.raw.has(Y);sawStick|=engine.raw.axes[0]>.5f;
            sawMenu|=elapsed>5100&&!IsWindowVisible(win);
        }
        if(elapsed>5500&&elapsed<6500&&!IsWindowVisible(win)&&!sawKey){
            panel.show(true);
            engine.output.sync({VK_SHIFT});
            engine.reset();sawKey=engine.output.held.empty();
        }
        if(elapsed>6800){
            SDL_JoystickDetachVirtual(slot);
            engine.tick(now+10);
            FILE* f=fopen("test-result.txt","w");
            if(f){fprintf(f,"button=%d stick=%d menu=%d detached=%d dll=%d reset=%d profile=1\n",sawA,sawStick,sawMenu,!engine.pad,engine.bus.loaded,sawKey);fclose(f);}
            DestroyWindow(win);continue;
        }
#endif
        if(precision!=engine.connected()){
            precision=engine.connected();if(precision)timeBeginPeriod(1);else timeEndPeriod(1);
        }
        if(now>=paint&&IsWindowVisible(win)&&!IsIconic(win)){
            panel.refresh();paint=now+(engine.connected()?40:300);
        }
        MsgWaitForMultipleObjectsEx(0,nullptr,engine.connected()?4:mobile.enabled()?20:120,QS_ALLINPUT,MWMO_INPUTAVAILABLE);
    }
    if(precision)timeEndPeriod(1);
    engine.close();SDL_Quit();
    Shell_NotifyIconW(NIM_DELETE,&icon);
    for(auto font:panel.fonts)DeleteObject(font);
    CloseHandle(guard);
    return 0;
}
