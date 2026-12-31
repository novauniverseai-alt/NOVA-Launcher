#pragma once
#include "windows.hpp"
#include "hid_reader.hpp"
#include "mobile.hpp"
const wchar_t* modes[]={L"Авто",L"Xbox 360",L"Рабочий стол",L"Клавиатура",L"Оригинал",L"Пауза",L"NOVA",L"Настройки"};
const wchar_t* names[]={L"B",L"A",L"Y",L"X",L"−",L"HOME",L"+",L"L3",L"R3",L"L",L"R",L"↑",L"↓",L"←",L"→",L"Capture",L"ZL",L"ZR",L"Нет"};
struct Link {
    HANDLE handle=nullptr;
    struct Data {uint32_t count,stamp,flags,buttons;int16_t axes[4];};
    static_assert(sizeof(Data)==24);
    Data* data=nullptr;
    void init(){
        handle=CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,24,L"Local\\NovaBridgePadV1");
        if(handle)data=(Data*)MapViewOfFile(handle,FILE_MAP_WRITE,0,0,24);
    }
    void publish(uint32_t on,const State &s){
        if(!data)return;
        auto count=(volatile LONG*)&data->count;
        InterlockedExchange(count,(data->count+1)|1);
        data->stamp=GetTickCount();data->flags=on;data->buttons=s.buttons;
        for(int i=0;i<4;i++)data->axes[i]=int16_t(s.axes[i]*32767);
        InterlockedIncrement(count);
    }
    ~Link(){
        publish(false,{});
        if(data)UnmapViewOfFile(data);
        if(handle)CloseHandle(handle);
    }
};
HWND novaWindow(){
    HWND h=FindWindowW(nullptr,L"NOVA 0.22.1");
    if(!h)h=FindWindowW(nullptr,L"NOVA 0.22");
    if(!h)h=FindWindowW(nullptr,L"NOVA 0.21");
    if(!h)h=FindWindowW(nullptr,L"NOVA 0.20");
    if(!h)h=FindWindowW(nullptr,L"NOVA 0.19");
    if(!h)h=FindWindowW(nullptr,L"NOVA 0.18");
    return h&&GetPropW(h,L"NovaBridgeHost")?h:nullptr;
}
void raiseWindow(HWND h){
    if(!h)return;
    if(IsIconic(h))ShowWindowAsync(h,SW_RESTORE);
    SetForegroundWindow(h);
}
void goNova(bool launch){
    HWND h=novaWindow();
    if(h){
        raiseWindow(h);
        PostMessageW(h,WM_APP+231,0,0);
    }else if(launch&&!novaPath.empty()&&lower(base(novaPath))==L"nova.cmd"){
        Str dir=novaPath.substr(0,novaPath.find_last_of(L"\\"));
        ShellExecuteW(win,L"open",novaPath.c_str(),nullptr,dir.c_str(),SW_HIDE);
    }
}
int automatic(Str app){
    const Str x=lower(base(app));
    if(x.empty())return Paused;
    for(auto name:{L"explorer.exe",L"chrome.exe",L"firefox.exe",L"msedge.exe",L"opera.exe",L"iexplore.exe",
        L"brave.exe",L"vivaldi.exe",L"notepad.exe",L"control.exe",L"wordpad.exe",L"wmplayer.exe",
        L"taskmgr.exe",L"vlc.exe",L"mspaint.exe",L"calc.exe"})if(x==name)return Desktop;
    return Xbox;
}
struct Engine {
    SDL_GameController* pad=nullptr;
    State raw{},state{};
    HidReader hid;
    bool fallback=false,confirmed=false;
    bool connected()const{return pad||fallback||mobile.live;}
    bool inputError=false;
    Tick mismatch=0;
    void routeInput(Tick now,bool fresh){
        if(fallback&&!fresh){
            fallback=confirmed=false;
            reset();
            if(!pad)close(now);
        }
        // Don't replace a working calibrated SDL device just because one
        // USB packet arrived between SDL_PumpEvents and the HID read.
        if(!fresh||hasInput(raw)||!hasInput(hid.sample))mismatch=0;
        else if(!mismatch)mismatch=now;
        if(!fallback&&fresh&&(!pad||(mismatch&&now-mismatch>=24))){
            fallback=true;
            inputError=false;
            unplugDeadline=0;
        }
        if(fallback)raw=hid.sample;
        if(hasInput(raw))confirmed=true;
    }
    void selectInput(Tick now){
        bool allowHid=!pad||(SDL_JoystickGetVendor(SDL_GameControllerGetJoystick(pad))==0x057e&&
                            SDL_JoystickGetProduct(SDL_GameControllerGetJoystick(pad))==0x2009);
        routeInput(now,allowHid&&hid.poll(now));
    }
    bool gyro=false,gyroOn=false,persistent=true,longClose=true;
    NeutralGate gate;
    CaptureHold capture;
    int autoMode=Paused;
    DWORD gamePID=0;
    int found=0,mode=Paused,overrideMode=Auto,charge=0;
    Tick scan=0,last=0,nextBattery=0,unplugDeadline=0;
    HWND focus=nullptr;
    Config global,cfg;
    Str app,label;
    Bus bus;
    Output output;
    Gestures gestures;
    Link link;
    float lt=0,rt=0;
    unsigned previous=0;
    int led=0;
    void reset(){
        output.reset();gate={};capture.cancel();gestures={};lt=rt=0;previous=0;
        if(bus.ready)bus.send({},true,GetTickCount64());
    }
    void close(Tick disconnectTime=0){
        reset();
        unplugDeadline=disconnectTime&&persistent&&bus.ready?disconnectTime+10000:0;
        if(!unplugDeadline)bus.stop();
        link.publish(false,{});
        hid.close();fallback=confirmed=inputError=false;mismatch=0;
        if(pad)SDL_GameControllerClose(pad);
        pad=nullptr;state=raw={};gestures={};gyro=gyroOn=false;led=0;
        nextBattery=scan=0;charge=0;
    }
    void findPad(Tick now){
        if(pad&&!SDL_GameControllerGetAttached(pad))close(now);
        if(unplugDeadline&&now>=unplugDeadline){bus.stop();unplugDeadline=0;}
        if(pad||fallback||now<scan)return;
        inputError=false;
        scan=now+850;
        found=SDL_NumJoysticks();
        for(int i=0;i<found;i++){
            if(!SDL_IsGameController(i))continue;
            if(SDL_GameControllerTypeForIndex(i)!=SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_PRO&&
                !(SDL_JoystickGetDeviceVendor(i)==0x057e&&SDL_JoystickGetDeviceProduct(i)==0x2009))continue;
            pad=SDL_GameControllerOpen(i);
            if(!pad){inputError=true;continue;}
            gyro=SDL_GameControllerHasSensor(pad,SDL_SENSOR_GYRO);
            unplugDeadline=0;bus.retry=0;gate={};break;
        }
    }
    void change(HWND h,DWORD pid){
        capture.cancel();
        Str path=processPath(h,pid);
        bool same=focus&&focus!=win&&h!=win&&gamePID==pid&&!path.empty()&&path==app;
        focus=h;gamePID=pid;
        if(same)return;
        reset();
        if(path==binary||h==win)return;
        app=path;label=base(app);autoMode=automatic(path);
        cfg=global;
        if(!app.empty()&&lower(read(section(app),L"path"))==lower(app))settings(cfg,app,false);

    }
    void reload(){
        global=Config{};settings(global,L"",false);
        persistent=read(L"Global",L"persistent",L"1")==L"1";
        longClose=read(L"Global",L"longClose",L"1")==L"1";
        cfg=global;focus=nullptr;bus.retry=0;led=0;reset();
    }
    void readPad(Tick now){
        raw={};
        if(!pad)return;
        if(now>=nextBattery){
            nextBattery=now+2000;
            charge=SDL_JoystickCurrentPowerLevel(SDL_GameControllerGetJoystick(pad));
        }
        if(led!=cfg.player){
            led=cfg.player;SDL_GameControllerSetPlayerIndex(pad,led-1);
        }
        bool enable=gyro&&cfg.gyro;
        if(enable!=gyroOn){
            gyroOn=enable;
            if(SDL_GameControllerSetSensorEnabled(pad,SDL_SENSOR_GYRO,enable?SDL_TRUE:SDL_FALSE)<0)gyro=gyroOn=false;
        }
        if(gyroOn)SDL_GameControllerGetSensorData(pad,SDL_SENSOR_GYRO,raw.gyro,3);
        for(int i=0;i<=Capture;i++)if(SDL_GameControllerGetButton(pad,SDL_GameControllerButton(i)))raw.buttons|=bit(i);
        for(int i=0;i<4;i++)raw.axes[i]=unit(SDL_GameControllerGetAxis(pad,SDL_GameControllerAxis(i)));
        if(SDL_GameControllerGetAxis(pad,SDL_CONTROLLER_AXIS_TRIGGERLEFT)>15000)raw.buttons|=bit(ZL);
        if(SDL_GameControllerGetAxis(pad,SDL_CONTROLLER_AXIS_TRIGGERRIGHT)>15000)raw.buttons|=bit(ZR);
    }
    void tick(Tick now);
} engine;
