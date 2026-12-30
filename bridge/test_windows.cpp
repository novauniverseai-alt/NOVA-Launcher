// Build separately. Only run under isolated Wine without physical devices.
#define wWinMain unusedProgram
#include "main.cpp"
#undef wWinMain
#include <cstdlib>
static HWND first,second;
static SDL_Joystick *device;
static int added,removed,updates;
static Report sent;
static void check(bool ok,const char *label){
    printf("%s %s\n",ok?"OK":"FAIL",label);fflush(stdout);
    if(!ok){if(first)PostMessageW(first,WM_APP+101,0,0);exit(1);}
}
static void pump(){
    MSG m;while(PeekMessageW(&m,nullptr,0,0,PM_REMOVE)){TranslateMessage(&m);DispatchMessageW(&m);}
}
static void run(int millis){
    auto end=GetTickCount64()+millis;
    do{
        pump();
        if(GetForegroundWindow()!=first&&GetForegroundWindow()!=second)check(false,"test foreground lost");
        engine.tick(GetTickCount64());Sleep(6);
    }while(GetTickCount64()<end);
}
static void button(int id,int held,int ms){
    SDL_JoystickSetVirtualButton(device,id,held);run(ms);
}
static void focusTest(HWND h){
    SetForegroundWindow(h);Sleep(100);check(GetForegroundWindow()==h,"foreground");run(65);
}
static int count(HWND h){return SendMessageW(h,WM_APP+100,0,0);}
int main(){
    initFiles();
    SDL_SetMainReady();
    SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS,"1");
    check(SDL_Init(SDL_INIT_GAMECONTROLLER)==0,"SDL init");
    int slot=SDL_JoystickAttachVirtual(SDL_JOYSTICK_TYPE_GAMECONTROLLER,6,16,0);
    engine.pad=SDL_GameControllerOpen(slot);
    check(engine.pad!=nullptr,"virtual pad");
    device=SDL_GameControllerGetJoystick(engine.pad);
    SDL_JoystickSetVirtualAxis(device,4,-32768);SDL_JoystickSetVirtualAxis(device,5,-32768);
    win=CreateWindowW(L"STATIC",L"Test bridge",WS_OVERLAPPED,0,0,100,100,nullptr,nullptr,nullptr,nullptr);
    STARTUPINFOW si{};si.cb=sizeof(si);PROCESS_INFORMATION pi{};
    Str target=root+L"test_window.exe";
    check(CreateProcessW(target.c_str(),nullptr,nullptr,nullptr,FALSE,0,nullptr,nullptr,&si,&pi),"separate app");
    for(int i=0;i<60&&!second;i++){
        Sleep(50);first=FindWindowW(L"NovaDummy",L"First");second=FindWindowW(L"NovaDummy",L"Second");
    }
    DWORD pid=0;GetWindowThreadProcessId(first,&pid);check(pid==pi.dwProcessId&&second,"test windows belong to child");
    GetWindowThreadProcessId(second,&pid);check(pid==pi.dwProcessId,"second window PID");
    engine.hid.sample.buttons=bit(A);
    engine.routeInput(10,true);
    check(!engine.fallback,"one early HID report does not override SDL");
    engine.routeInput(40,true);
    check(engine.fallback&&engine.raw.has(A),"silent SDL recovers from passive HID");
    engine.raw={};
    engine.routeInput(600,false);
    check(!engine.fallback&&!engine.confirmed&&!engine.raw.buttons,"stale HID releases input");
    focusTest(first);
    check(engine.mode==Desktop,"fallback without bus");
    engine.link.init();
    check(engine.link.data&&SetPropW(first,L"NovaBridgeHost",HANDLE(1)),"NOVA channel");
    run(60);
    check(engine.mode==Launcher&&engine.link.data->flags==1,"idle, no false activity");
    SDL_JoystickSetVirtualAxis(device,0,24500);
    button(A,1,45);
    check(engine.link.data->buttons==bit(A)&&engine.link.data->axes[0]>16000&&
          engine.link.data->flags==5,"NOVA button and stick through shared memory");
    SDL_JoystickSetVirtualAxis(device,0,0);
    button(A,0,45);
    mobile.live=true;mobile.mode=Keyboard;
    engine.cfg.center[0]=12000;
    run(50);
    check(engine.mode==Launcher&&engine.link.data->flags==65&&!engine.link.data->axes[0],"phone idle, ignores physical stick offset");
    mobile.input.buttons=bit(ZR)|bit(X);mobile.input.axes[1]=-.75f;
    run(60);
    check(engine.link.data->flags==69&&engine.link.data->buttons==(bit(ZR)|bit(X))&&
          engine.link.data->axes[1]<-24000,"phone input through NOVA channel");
    mobile.stop();engine.cfg.center[0]=0;run(50);
    check(engine.link.data->flags==1&&!engine.link.data->buttons,"phone disconnect back to neutral USB");
    engine.overrideMode=Paused;run(50);
    check((engine.link.data->flags&34)==34&&!engine.link.data->buttons,"pause signalled");
    engine.overrideMode=Auto;
    RemovePropW(first,L"NovaBridgeHost");run(80);
    check(engine.mode==Desktop&&(engine.link.data->flags&2),"leave NOVA");
    SetCursorPos(170,190);button(A,1,120);button(A,0,70);
    printf("click count %d\n",count(first));
    check(count(first)==100000000,"mouse click in external app");
    engine.overrideMode=Keyboard;run(70);
    button(A,1,120);button(A,0,80);check(count(first)==101010000,"key press and release");
    button(Capture,1,670);check(engine.capture.armed,"Capture armed");
    focusTest(second);button(Capture,1,1350);button(Capture,0,100);
    check(count(first)==101010000&&count(second)==0,"switching windows cancels Alt+F4");
    button(Capture,1,1550);button(Capture,0,150);
    printf("Alt/F4 counts %d\n",count(second));
    check(count(second)==101,"one Alt+F4 and WM_CLOSE");
    check(!closeForeground(first,0),"reject stale target");
    check(!externalWindow(GetDesktopWindow()),"reject desktop");
    // Fake API boundary only. No kernel driver is installed in Wine.
    auto &b=engine.bus;
    b.loaded=true;b.alloc=b.create=[]()->void*{return &engine;};
    b.freeClient=b.disconnect=b.drop=[](void*){};
    b.connect=[](void*){return Bus::ok;};
    b.add=[](void*,void*){added++;return Bus::ok;};
    b.remove=[](void*,void*){removed++;return Bus::ok;};
    b.update=[](void*,void*,Report r){sent=r;updates++;return Bus::ok;};
    engine.overrideMode=Xbox;run(80);button(B,1,70);
    check(sent.buttons==4096,"XInput report");
    engine.overrideMode=Desktop;run(80);
    check(!sent.buttons&&added==1&&!removed,"neutral, same slot");
    button(B,0,50);engine.overrideMode=Xbox;run(50);button(B,1,90);
    check(sent.buttons==4096&&added==1,"XInput restored");
    button(B,0,50);engine.overrideMode=Keyboard;run(65);button(A,1,100);
    SDL_JoystickDetachVirtual(slot);run(150);
    check(!engine.pad&&count(second)==1010101,"USB disconnect releases keys");
    check(b.ready&&!removed&&!sent.buttons,"transient unplug keeps neutral Xbox");
    engine.findPad(GetTickCount64()+11000);
    check(!b.ready&&removed==1,"driver slot expires after unplug");
    engine.overrideMode=Auto;
    mobile.live=true;mobile.mode=Keyboard;run(50);
    mobile.input.buttons=bit(A);run(60);
    check(engine.mode==Keyboard&&engine.output.held.count('E'),"phone key in external window without physical pad");
    mobile.stop();run(60);
    check(engine.output.held.empty()&&!engine.connected(),"phone disconnection releases keyboard");
    engine.close();SDL_Quit();PostMessageW(first,WM_APP+101,0,0);
    WaitForSingleObject(pi.hProcess,3000);CloseHandle(pi.hThread);CloseHandle(pi.hProcess);
}
