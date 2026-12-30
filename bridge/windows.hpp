#pragma once
#define SDL_MAIN_HANDLED
#define NOMINMAX
#include "input.hpp"
#include <winsock2.h>
#include <windows.h>
#include <windowsx.h>
#include <shellapi.h>
#include <shlobj.h>
#include <commdlg.h>
#include <SDL.h>
#include <vector>
#include <cwctype>
#include <cstring>
#include <cstdio>
using Str=std::wstring;
using std::to_wstring;
using Tick=ULONGLONG;
Str root,ini,binary,novaPath;
HWND win;
const wchar_t* title=L"NOVA Bridge";
Str base(const Str& path){return path.substr(path.find_last_of(L"\\/")+1);}
Str lower(Str x){for(auto &c:x)c=towlower(c);return x;}
Str section(const Str& path){
    if(path.empty())return L"Global";
    uint64_t h=14695981039346656037ull;
    for(wchar_t c:lower(path))h=(h^c)*1099511628211ull;
    return L"App"+to_wstring(h);
}
Str read(const Str& s,const Str& k,Str d=L""){
    wchar_t v[4096];
    GetPrivateProfileStringW(s.c_str(),k.c_str(),d.c_str(),v,4096,ini.c_str());
    return v;
}
bool saveOK=true;
void write(const Str& s,const Str& k,const Str& val){
    if(!WritePrivateProfileStringW(s.c_str(),k.c_str(),val.c_str(),ini.c_str()))saveOK=false;
}
void settings(Config& c,Str path,bool save){
    Str sec=section(path);
    if(save&&!path.empty())write(sec,L"path",path);
    auto value=[&](Str k,auto &v,int lo,int hi){
        if(save)write(sec,k,to_wstring(v));
        else v=std::clamp(int(GetPrivateProfileIntW(sec.c_str(),k.c_str(),v,ini.c_str())),lo,hi);
    };
    value(L"mode",c.mode,0,Paused);value(L"letters",c.letters,0,1);
    value(L"speed",c.speed,25,300);value(L"curve",c.curve,0,2);
    value(L"gyro",c.gyro,0,4);value(L"ramp",c.ramp,0,1000);
    value(L"square",c.square,0,1);value(L"arrows",c.arrows,0,1);
    value(L"player",c.player,1,4);
    for(int i=0;i<4;i++){
        value(L"center"+to_wstring(i),c.center[i],-8000,8000);
        if(i<2){
            value(L"dead"+to_wstring(i),c.dead[i],0,60);
            value(L"invert"+to_wstring(i),c.invert[i],0,1);
        }
    }
    for(int i=0;i<N;i++){
        if(i==Home)continue;
        value(L"key"+to_wstring(i),c.keyboard[i],0,WheelDown);
        value(L"desk"+to_wstring(i),c.desktop[i],0,WheelDown);
        value(L"xbox"+to_wstring(i),c.game[i],0,N);
    }
}
void initFiles(){
    wchar_t p[4096]{};
    GetModuleFileNameW(nullptr,p,4096);
    binary=p;root=binary.substr(0,binary.find_last_of(L"\\")+1);
    if(FAILED(SHGetFolderPathW(nullptr,CSIDL_LOCAL_APPDATA|CSIDL_FLAG_CREATE,nullptr,0,p)))ExitProcess(2);
    Str dir=Str(p)+L"\\NOVA Bridge";
    CreateDirectoryW(dir.c_str(),nullptr);
    ini=dir+L"\\profiles.ini";
    HANDLE f=CreateFileW(ini.c_str(),GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(f!=INVALID_HANDLE_VALUE){
        DWORD n;WriteFile(f,"\xff\xfe",2,&n,nullptr);CloseHandle(f);
    }
    novaPath=read(L"Global",L"nova");
    if(novaPath.empty()){
        wchar_t path[4096]{};
        if((lower(root).find(L"\\bridge\\")!=Str::npos)&&GetFullPathNameW((root+L"..\\..\\NOVA.cmd").c_str(),4096,path,nullptr)
            &&GetFileAttributesW(path)!=INVALID_FILE_ATTRIBUTES)novaPath=path;
    }
}
Str appDirectory(){return ini.substr(0,ini.find_last_of(L"\\"))+L"\\App";}
bool autorun(int set=-1){
    HKEY key;
    if(RegCreateKeyExW(HKEY_CURRENT_USER,L"Software\\Microsoft\\Windows\\CurrentVersion\\Run",0,nullptr,0,
        KEY_QUERY_VALUE|KEY_SET_VALUE,nullptr,&key,nullptr)!=ERROR_SUCCESS)return false;
    Str cmd=L"\""+binary+L"\" --tray";
    if(set==1)RegSetValueExW(key,L"NOVABridge",0,REG_SZ,(BYTE*)cmd.c_str(),(cmd.size()+1)*2);
    if(set==0)RegDeleteValueW(key,L"NOVABridge");
    wchar_t buf[4096]{};DWORD size=sizeof(buf)-2;
    bool result=RegQueryValueExW(key,L"NOVABridge",0,nullptr,(BYTE*)buf,&size)==ERROR_SUCCESS&&
        (cmd==buf||Str(buf)==L"\""+appDirectory()+L"\\NOVABridge.exe\" --tray");
    RegCloseKey(key);return result;
}
// Only invoked by the explicit installation command after the user opts in.
bool installBackground(){
    Str dir=appDirectory();
    if(!CreateDirectoryW(dir.c_str(),nullptr)&&GetLastError()!=ERROR_ALREADY_EXISTS)return false;
    if(GetFileAttributesW(dir.c_str())&FILE_ATTRIBUTE_REPARSE_POINT)return false;
    for(auto name:{L"ViGEmClient.dll",L"SDL2.dll",L"NOVABridge.exe"}){
        Str dest=dir+L"\\"+name;
        if(lower(root+name)==lower(dest))continue;
        DWORD flags=GetFileAttributesW(dest.c_str());
        if(flags!=INVALID_FILE_ATTRIBUTES&&(flags&FILE_ATTRIBUTE_REPARSE_POINT))return false;
        if(!CopyFileW((root+name).c_str(),dest.c_str(),FALSE))return false;
    }
    for(auto name:{L"README.txt",L"LICENSE-SDL.txt",L"LICENSE-ViGEmClient.txt",L"COPYING"}){
        Str dest=dir+L"\\"+name;
        if(!CopyFileW((root+L"..\\"+name).c_str(),dest.c_str(),TRUE)&&GetLastError()!=ERROR_FILE_EXISTS)return false;
    }
    if(!novaPath.empty())write(L"Global",L"nova",novaPath);
    binary=dir+L"\\NOVABridge.exe";
    return autorun(1);
}
Str processPath(HWND h,DWORD pid=0){
    if(!pid)GetWindowThreadProcessId(h,&pid);
    HANDLE proc=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,FALSE,pid);
    if(!proc)return {};
    wchar_t buf[4096];DWORD len=4096;
    bool ok=QueryFullProcessImageNameW(proc,0,buf,&len);
    CloseHandle(proc);
    return ok?Str(buf,len):Str();
}
struct Bus {
    using P=void*;using Err=uint32_t;
    static constexpr Err ok=0x20000000;
    HMODULE lib=nullptr;
    P client=nullptr,target=nullptr;
    P (*alloc)()=nullptr,(*create)()=nullptr;
    void (*freeClient)(P)=nullptr,(*drop)(P)=nullptr,(*disconnect)(P)=nullptr;
    Err (*connect)(P)=nullptr,(*add)(P,P)=nullptr,(*remove)(P,P)=nullptr,(*update)(P,P,Report)=nullptr;
    bool loaded=false,connected=false,ready=false;
    Tick retry=0;
    Err error=0;
    Report last{};
    void init(){
        lib=LoadLibraryW((root+L"ViGEmClient.dll").c_str());
        if(!lib)return;
#define FUNCTION(f,n) if(!(f=reinterpret_cast<decltype(f)>(GetProcAddress(lib,"vigem_" #n))))return
        FUNCTION(alloc,alloc);FUNCTION(freeClient,free);FUNCTION(connect,connect);
        FUNCTION(disconnect,disconnect);FUNCTION(create,target_x360_alloc);
        FUNCTION(drop,target_free);FUNCTION(add,target_add);FUNCTION(remove,target_remove);
        FUNCTION(update,target_x360_update);
#undef FUNCTION
        loaded=true;
    }
    void stop(){
        if(ready){update(client,target,{});remove(client,target);}
        if(target)drop(target);
        if(connected)disconnect(client);
        if(client)freeClient(client);
        ready=connected=false;target=client=nullptr;last={};
    }
    void send(Report r,bool required,Tick now){
        if(!required){if(client)stop();return;}
        if(!ready&&loaded&&now>=retry){
            retry=now+8000;
            client=alloc();
            connected=client&&(error=connect(client))==ok;
            if(connected)target=create();
            ready=target&&(error=add(client,target))==ok;
            if(!ready){stop();return;}
            retry=0;
        }
        if(ready&&memcmp(&r,&last,sizeof(r))){
            if((error=update(client,target,r))!=ok){stop();retry=now+4000;}
            else last=r;
        }
    }
    ~Bus(){stop();if(lib)FreeLibrary(lib);}
};
// Avoid shell Alt+F4 (the Windows shutdown dialog) and the launcher itself.
bool externalWindow(HWND h){
    if(!h||!IsWindowVisible(h)||IsIconic(h)||!IsWindowEnabled(h)||
       h==GetShellWindow()||h==GetDesktopWindow()||GetPropW(h,L"NovaBridgeHost"))return false;
    DWORD pid=0;
    if(!GetWindowThreadProcessId(h,&pid)||pid==GetCurrentProcessId())return false;
    wchar_t cls[128]{};
    if(!GetClassNameW(h,cls,128))return false;
    for(auto name:{L"Progman",L"WorkerW",L"Shell_TrayWnd",L"Shell_SecondaryTrayWnd",L"DV2ControlHost",L"Windows.UI.Core.CoreWindow"})
        if(!_wcsicmp(name,cls))return false;
    return true;
}

bool closeForeground(HWND h,DWORD gamePID){
    if(!h||GetForegroundWindow()!=h)return false;
    if(gamePID&&GetPropW(h,L"NovaBridgeHost")&&
       DWORD(uintptr_t(GetPropW(h,L"NovaGamePID")))==gamePID)
        return PostMessageW(h,WM_APP+232,gamePID,0)!=0;
    if(!externalWindow(h))return false;
    for(int k:{VK_MENU,VK_CONTROL,VK_SHIFT,VK_LWIN,VK_RWIN,VK_F4})
        if(GetAsyncKeyState(k)&0x8000)return false;
    INPUT seq[4]{};
    for(int i=0;i<4;i++){
        seq[i].type=INPUT_KEYBOARD;
        auto &key=seq[i].ki;
        key.wVk=i==0||i==3?VK_MENU:VK_F4;
        key.wScan=WORD(MapVirtualKeyW(key.wVk,MAPVK_VK_TO_VSC));
        key.dwFlags=i>=2?KEYEVENTF_KEYUP:0;
    }
    if(GetForegroundWindow()!=h)return false;
    UINT sent=SendInput(4,seq,sizeof(INPUT));
    if(sent>0&&sent<4){
        if(sent==2)SendInput(1,seq+2,sizeof(INPUT));
        SendInput(1,seq+3,sizeof(INPUT));
    }
    return sent==4;
}
struct Output {
    std::set<int> held;
    float dx=0,dy=0,sx=0,sy=0;
    void key(int k,bool down){
        INPUT event{};
        if(k>=MouseLeft&&k<=MouseMiddle){
            const DWORD flags[]={MOUSEEVENTF_LEFTDOWN,MOUSEEVENTF_RIGHTDOWN,MOUSEEVENTF_MIDDLEDOWN};
            event.type=INPUT_MOUSE;event.mi.dwFlags=flags[k-MouseLeft]<<(down?0:1);
        }else if(k>0&&k<=255){
            event.type=INPUT_KEYBOARD;
            event.ki.wVk=WORD(k);event.ki.wScan=WORD(MapVirtualKeyW(k,MAPVK_VK_TO_VSC));
            if((k>=33&&k<=46)||k==VK_LWIN||k>=166)event.ki.dwFlags|=KEYEVENTF_EXTENDEDKEY;
            if(!down)event.ki.dwFlags|=KEYEVENTF_KEYUP;
        }else return;
        SendInput(1,&event,sizeof(event));
    }
    void tap(int k){key(k,true);key(k,false);}
    void chord(int a,int b){key(a,true);tap(b);key(a,false);}
    void sync(const std::set<int>& want){
        for(int k:held)if(!want.count(k))key(k,false);
        for(int k:want)if(!held.count(k))key(k,true);
        held=want;
    }
    void reset(){sync({});dx=dy=sx=sy=0;}
    void special(int k){
        if(k==SwitchWindow)chord(VK_MENU,VK_TAB);
        if(k==Print)tap(VK_SNAPSHOT);
        if(k==OSK){
            wchar_t buf[MAX_PATH];GetSystemDirectoryW(buf,MAX_PATH);
            Str path=Str(buf)+L"\\osk.exe";
            BOOL wow=FALSE;
            if(IsWow64Process(GetCurrentProcess(),&wow)&&wow){
                GetWindowsDirectoryW(buf,MAX_PATH);path=Str(buf)+L"\\Sysnative\\osk.exe";
            }
            ShellExecuteW(nullptr,L"open",path.c_str(),nullptr,nullptr,SW_SHOWNORMAL);
        }
        if(k==WheelUp||k==WheelDown)mouse_event(MOUSEEVENTF_WHEEL,0,0,k==WheelUp?120:-120,0);
    }
    void move(const State& s,float dt,const Config& cfg,int mode){
        bool deskMode=mode==Desktop;
        int i=deskMode?0:2;
        float scale=dt*cfg.speed*9.f;
        if(deskMode)scale*=s.has(ZL)?.24f:s.has(ZR)?2.f:1.f;
        dx+=s.axes[i]*scale;dy+=s.axes[i+1]*scale;
        if(cfg.gyro){
            auto motion=[](float v){return std::abs(v)>.035f?v:0.f;};
            dx-=motion(s.gyro[1])*dt*cfg.gyro*340;
            dy-=motion(s.gyro[0])*dt*cfg.gyro*340;
        }
        int x=int(dx),y=int(dy);dx-=x;dy-=y;
        if(x||y)mouse_event(MOUSEEVENTF_MOVE,x,y,0,0);
        if(deskMode){
            sx+=s.axes[2]*dt*13;sy-=s.axes[3]*dt*18;
            if(int(sx)){mouse_event(MOUSEEVENTF_HWHEEL,0,0,int(sx)*120,0);sx-=int(sx);}
            if(int(sy)){mouse_event(MOUSEEVENTF_WHEEL,0,0,int(sy)*120,0);sy-=int(sy);}
        }
    }
};
