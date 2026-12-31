#pragma once
#include "engine.hpp"
#include <functional>
using Action=std::function<void()>;
constexpr COLORREF bg=RGB(12,16,32),surface=RGB(23,29,50),line=RGB(42,50,77),
    ink=RGB(244,246,255),soft=RGB(172,185,213),accent=RGB(168,151,255),mint=RGB(84,229,174),gold=RGB(255,209,102);
const wchar_t* tabs[]={L"Обзор",L"Кнопки",L"Стики",L"Профили",L"Система",L"Телефон"};
struct Hit{RECT rect;Action run;};
struct Panel {
    std::vector<Hit> hits;
    HWND previous=nullptr;
    Str profile,hint;
    int tab=0,mapType=1,capture=-1,select=0;
    Config edit;
    bool menu=false,boot=false,dialog=false;
    Tick until=0,repeat=0;
    int direction=0;
    HDC dc;
    HFONT fonts[4]{};
    void init(){
        int sizes[]={15,17,20,28};
        for(int i=0;i<4;i++)
            fonts[i]=CreateFontW(-sizes[i],0,0,0,i>=2?700:500,0,0,0,DEFAULT_CHARSET,0,0,CLEARTYPE_QUALITY,0,L"Segoe UI");
        boot=autorun();edit=engine.global;
    }
    void drawText(int x,int y,int w,int h,const Str& s,COLORREF color=ink,int font=1,bool center=false){
        RECT r{x,y,x+w,y+h};
        SelectObject(dc,fonts[font]);SetTextColor(dc,color);
        DrawTextW(dc,s.c_str(),-1,&r,DT_SINGLELINE|DT_NOPREFIX|DT_VCENTER|DT_END_ELLIPSIS|(center?DT_CENTER:DT_LEFT));
    }
    void box(int x,int y,int w,int h,COLORREF c,int radius=14){
        HBRUSH b=CreateSolidBrush(c);auto old=SelectObject(dc,b);
        RoundRect(dc,x,y,x+w,y+h,radius,radius);SelectObject(dc,old);DeleteObject(b);
    }
    void btn(int x,int y,int w,int h,Str label,Action run,bool chosen=false,int font=1){
        bool focus=int(hits.size())==select;
        if(focus)box(x-2,y-2,w+4,h+4,ink);
        box(x,y,w,h,chosen?accent:focus?RGB(63,66,104):line);
        drawText(x+5,y,w-10,h,label,chosen?bg:ink,font,true);
        hits.push_back({{x,y,x+w,y+h},run});
    }
    void say(Str s){hint=s;until=GetTickCount64()+3700;}
    void refresh(){InvalidateRect(win,nullptr,FALSE);}
    void load(Str path){
        profile=path;edit=engine.global;
        if(!path.empty())settings(edit,path,false);
        capture=-1;
    }
    void commit(){
        saveOK=true;settings(edit,profile,true);engine.reload();
        say(saveOK?L"Сохранено  •  "+(profile.empty()?Str(L"Общие настройки"):base(profile)):L"Не удалось записать profiles.ini");
    }
    Str choose(bool nova){
        wchar_t path[2048]{};OPENFILENAMEW o{};o.lStructSize=sizeof(o);o.hwndOwner=win;
        o.lpstrFilter=nova?L"NOVA.cmd\0NOVA.cmd\0\0":L"Программы (*.exe)\0*.exe\0\0";
        o.lpstrFile=path;o.nMaxFile=2048;o.Flags=OFN_FILEMUSTEXIST|OFN_NOCHANGEDIR|OFN_PATHMUSTEXIST;
        dialog=true;engine.reset();
        bool ok=GetOpenFileNameW(&o);dialog=false;
        return ok?Str(path):Str();
    }
    void hide(bool restore=true){
        menu=false;capture=-1;engine.reset();
        ShowWindow(win,SW_HIDE);
        SetWindowPos(win,HWND_NOTOPMOST,0,0,0,0,SWP_NOSIZE|SWP_NOMOVE|SWP_NOACTIVATE);
        if(restore&&previous&&IsWindow(previous))raiseWindow(previous);
        previous=nullptr;
    }
    void show(bool quick=false){
        if(dialog)return;
        HWND h=GetForegroundWindow();
        if(h!=win&&h)previous=h;
        menu=quick;capture=-1;tab=0;select=quick?0:6;engine.reset();
        RECT rc{};SystemParametersInfoW(SPI_GETWORKAREA,0,&rc,0);
        int wide=quick?400:884,high=quick?492:550;
        float ratio=std::min({1.f,(rc.right-rc.left-12)/float(wide),(rc.bottom-rc.top-44)/float(high)});
        RECT r{0,0,LONG(wide*ratio),LONG(high*ratio)};
        AdjustWindowRect(&r,GetWindowLongW(win,GWL_STYLE),FALSE);
        int w=r.right-r.left,t=r.bottom-r.top;
        SetWindowPos(win,quick?HWND_TOPMOST:HWND_NOTOPMOST,(rc.left+rc.right-w)/2,(rc.top+rc.bottom-t)/2,w,t,SWP_SHOWWINDOW);
        if(IsIconic(win))ShowWindow(win,SW_RESTORE);
        SetForegroundWindow(win);refresh();
    }
    void showMobile(){
        show();tab=5;select=5;mobile.scan();refresh();
    }
    void phone(){
        bool on=mobile.enabled();
        drawText(42,93,448,45,L"NOVA Pad   /   Wi-Fi + USB",ink,3);
        drawText(535,99,315,32,mobile.live?L"Телефон подключён":on?L"Ожидание телефона":L"Приём выключен",mobile.live?mint:gold,1,true);
        drawText(42,147,796,26,L"1. Подключите ПК и телефон к одному роутеру или включите USB-модем.",soft);
        drawText(42,180,800,26,L"2. Нажмите на адрес для смены сети. Для Wi-Fi выберите Wi-Fi или Ethernet.",soft);
        Str ip=mobile.adapters.empty()?L"Нет частной сети":mobile.adapters[mobile.index].ip;
        if(!mobile.adapters.empty())ip+=L"   /   "+mobile.adapters[mobile.index].name;
        btn(42,224,563,44,ip,[this]{
            if(mobile.enabled())say(L"Сначала выключите приём");
            else if(!mobile.adapters.empty())mobile.index=(mobile.index+1)%mobile.adapters.size();
        });
        btn(618,224,218,44,L"Обновить список",[this]{if(!mobile.enabled())mobile.scan();else say(L"Сначала выключите приём");});
        drawText(42,286,798,30,mobile.status(),on&&!mobile.live?gold:soft,0);
        box(42,326,794,64,bg,15);
        if(on&&!mobile.approved&&!mobile.check.empty()){
            auto mark=mobile.check;
            drawText(54,330,450,56,mark,mint,3,true);
            btn(510,335,310,46,L"Совпадает · Разрешить",[mark]{mobile.approve(mark);},true);
        }else drawText(58,330,760,56,on?(mobile.live?L"Сверните Bridge для игры":mobile.code()):L"Код появится после включения приёма",on?mint:soft,on?3:1,true);
        btn(42,411,390,46,on?L"Отключить и сбросить код":L"Включить приём",[this]{
            if(mobile.enabled()){mobile.stop();engine.reset();}
            else if(!mobile.start())say(L"Не удалось открыть UDP 38479. Проверьте адрес сети.");
        },on);
        btn(448,411,388,46,L"Вернуться в NOVA",[this]{hide(false);goNova(true);});
    }
    void quickMenu(){
        drawText(24,16,352,40,L"NOVA   /   Bridge",ink,3);
        drawText(24,58,352,24,engine.label.empty()?L"Быстрое меню":engine.label,soft);
        int y=91;
        auto row=[&](Str text,Action f){btn(24,y,352,36,text,f);y+=41;};
        row(L"Продолжить",[this]{hide();});
        row(L"Вернуться в NOVA",[this]{hide(false);goNova(true);});
        for(int i=0;i<=Keyboard;i++)row(Str(L"Режим   ·   ")+modes[i],[this,i]{engine.overrideMode=i;hide();});
        for(int i=0;i<3;i++)btn(24+119*i,y,114,36,i==0?L"Звук −":i==1?L"Без звука":L"Звук +",
            [i]{engine.output.tap(i==0?VK_VOLUME_DOWN:i==1?VK_VOLUME_MUTE:VK_VOLUME_UP);},false,0);
        y+=41;
        row(L"Настройки",[this]{show();});
        row(L"Меню выхода из игры в NOVA",[this]{if(novaWindow()){hide(false);goNova(false);}else say(L"Запустите игру через NOVA");});
        drawText(20,467,360,22,GetTickCount64()<until?hint:L"A   Выбрать       B   Назад",soft,0,true);
    }
    void controller(){
        auto s=engine.raw;
        auto stick=[&](int x,int y,int k){
            box(x-32,y-32,64,64,bg,64);
            box(x-23+int(s.axes[k]*14),y-23+int(s.axes[k+1]*14),46,46,s.has(k?R3:L3)?mint:line,46);
            drawText(x-23,y-20,46,40,k?L"R":L"L",soft,0,true);
        };
        auto dot=[&](int x,int y,int k,int d=30){
            box(x-d/2,y-d/2,d,d,s.has(k)?mint:line,d);
            drawText(x-d/2,y-d/2,d,d,k==Home?L"H":k==Capture?L"●":names[k],s.has(k)?bg:ink,0,true);
        };
        box(44,160,370,174,RGB(35,42,68),112);
        for(int i:{ZL,ZR,L,R}){
            int x=i==ZL||i==L?78:298,y=i>=ZL?106:134;
            box(x,y,82,25,s.has(i)?mint:line);
            drawText(x,y,82,25,names[i],s.has(i)?bg:soft,0,true);
        }
        stick(108,215,0);stick(285,279,2);
        dot(351,186,X);dot(320,216,Y);dot(382,216,A);dot(351,246,B);
        dot(167,246,Up);dot(139,274,Left);dot(195,274,Right);dot(167,302,Down);
        dot(179,194,Minus);dot(279,194,Plus);dot(247,226,Home);dot(211,226,Capture);
    }
    void overview(){
        controller();
        drawText(45,351,372,27,engine.connected()?(engine.confirmed?L"Ввод подтверждён":L"Нажмите кнопку или сдвиньте стик"):engine.inputError?L"Ошибка открытия USB":L"Подключите Pro Controller по USB",engine.confirmed?mint:gold,2,true);
        Str charge=engine.charge==SDL_JOYSTICK_POWER_WIRED?L"USB":engine.charge==SDL_JOYSTICK_POWER_FULL?L"Заряжен":
            engine.charge==SDL_JOYSTICK_POWER_MEDIUM?L"Средний заряд":engine.charge==SDL_JOYSTICK_POWER_LOW?L"Низкий заряд":L"Заряд неизвестен";
        drawText(34,384,390,25,mobile.live?L"NOVA Pad   ·   Android":engine.fallback?L"Резервный ввод HID":engine.connected()?charge+Str(L"   ·   Игрок ")+to_wstring(engine.led):L"Нужен кабель с передачей данных",soft,0,true);
        drawText(452,104,384,28,L"Режим ввода",ink,2);
        for(int i=0;i<6;i++)btn(452+(i%2)*196,144+(i/2)*49,184,40,modes[i],[this,i]{
            edit.mode=i;engine.overrideMode=Auto;commit();
        },edit.mode==i);
        drawText(452,302,384,27,engine.bus.ready?L"Xbox 360   ·   подключён":!engine.bus.loaded?L"Не загружена ViGEmClient.dll":
            engine.bus.error&&engine.bus.error!=Bus::ok?L"Xbox недоступен   ·   проверьте ViGEmBus":L"Xbox 360   ·   ожидание",engine.bus.ready?mint:gold,1);
        drawText(452,340,384,26,Str(L"Временный режим   ·   ")+(engine.overrideMode==Auto?L"нет":modes[engine.overrideMode]),soft,0);
        btn(452,382,380,40,L"Проверить в Windows   /   joy.cpl",[]{ShellExecuteW(win,L"open",L"joy.cpl",nullptr,nullptr,SW_SHOW);});
        drawText(44,431,805,34,engine.longClose?L"Capture 1,2 с   ·   Alt + F4       HOME + A   ·   Xbox       HOME + B   ·   мышь":L"HOME   ·   меню       HOME + A   ·   Xbox       HOME + B   ·   мышь       HOME + Y   ·   авто",soft);
    }
    Str keyName(int key){
        if(!key)return L"Нет";
        if(key>=MouseLeft&&key<=WheelDown){
            const wchar_t* t[]={L"ЛКМ",L"ПКМ",L"Колесо",L"Клавиатура",L"Alt + Tab",L"Снимок",L"Прокрутка ↑",L"Прокрутка ↓"};
            return t[key-MouseLeft];
        }
        wchar_t buf[64]{};
        GetKeyNameTextW((MapVirtualKeyW(key,MAPVK_VK_TO_VSC)<<16)|((key>=33&&key<=46)||key>=166?1<<24:0),buf,64);
        return *buf?Str(buf):L"VK "+to_wstring(key);
    }
    Map& bindings(){return mapType==0?edit.game:mapType==1?edit.keyboard:edit.desktop;}
    void bind(int code){
        if(capture<0)return;
        bindings()[capture]=code;capture=-1;commit();
    }
    Str xboxName(int i)const{
        const wchar_t* labels[]={L"A",L"B",L"X",L"Y",L"Back",L"HOME",L"Start",L"LS",L"RS",L"LB",L"RB",L"↑",L"↓",L"←",L"→",L"Снимок",L"LT",L"RT",L"Нет"};
        return labels[edit.letters&&i<4?i^1:i];
    }
    void buttons(){
        for(int j=0;j<3;j++)btn(37+j*205,98,195,37,modes[j==0?Xbox:j==1?Keyboard:Desktop],[this,j]{mapType=j;capture=-1;},mapType==j);
        btn(660,98,185,37,L"Сбросить кнопки",[this]{bindings()=mapType==0?xbox:mapType==1?keys:desk;capture=-1;commit();});
        for(int i=0;i<N;i++){
            int x=36+(i/6)*275,y=149+(i%6)*44;
            drawText(x,y,79,35,names[i],engine.raw.has(i)?mint:ink,1,true);
            int v=bindings()[i];
            if(i==Home){drawText(x+85,y,176,35,L"Меню NOVA",soft,0,true);continue;}
            btn(x+84,y,172,35,capture==i?L"Нажмите…":mapType==0?xboxName(v):keyName(v),[this,i]{
                if(mapType==0){
                    int& k=edit.game[i];do{k=(k+1)%(N+1);}while(k==Home);commit();
                }else capture=i;
            },capture==i,0);
        }
        if(capture>=0){
            for(int i=0;i<9;i++)btn(36+91*i,421,87,38,i==8?L"Нет":i==3?L"Экран. кл.":i==6?L"Вверх":i==7?L"Вниз":keyName(MouseLeft+i),[this,i]{bind(i==8?0:MouseLeft+i);},false,0);
        }else if(mapType==0)
            btn(37,421,410,38,edit.letters?L"Совпадают буквы A/B и X/Y":L"Совпадает расположение кнопок",[this]{edit.letters=!edit.letters;commit();});
        else drawText(39,417,810,50,L"Выберите кнопку и нажмите клавишу на клавиатуре или выберите действие мыши.",soft);
    }
    void sticks(){
        auto row=[&](int n,Str label,Str val,Action a){
            int x=n%2?455:35,y=104+(n/2)*59;
            drawText(x,y,206,44,label,soft);
            btn(x+201,y,187,43,val,[this,a]{a();commit();});
        };
        for(int i=0;i<2;i++){
            Str side=i?L"Правый":L"Левый";
            row(i,side+L"  ·  зона",to_wstring(edit.dead[i])+L" %",[this,i]{edit.dead[i]=(edit.dead[i]+5)%65;});
            row(i+2,side+L"  ·  ось Y",edit.invert[i]?L"Обратная":L"Обычная",[this,i]{edit.invert[i]=!edit.invert[i];});
        }
        row(4,L"Отклик",edit.curve==0?L"Линейный":edit.curve==1?L"Плавный":L"Быстрый",[this]{edit.curve=(edit.curve+1)%3;});
        row(5,L"Форма диапазона",edit.square?L"Квадрат":L"Круг",[this]{edit.square=!edit.square;});
        row(6,L"Скорость мыши",to_wstring(edit.speed)+L" %",[this]{edit.speed=edit.speed>=300?25:edit.speed+25;});
        row(7,L"Гироскоп → мышь",edit.gyro?to_wstring(edit.gyro)+L"×":L"Выкл.",[this]{edit.gyro=(edit.gyro+1)%5;});
        row(8,L"Разгон ZL / ZR",edit.ramp?to_wstring(edit.ramp)+L" мс":L"Мгновенно",[this]{edit.ramp=(edit.ramp+100)%600;});
        row(9,L"Номер игрока",to_wstring(edit.player),[this]{edit.player=1+edit.player%4;});
        btn(35,408,390,42,L"Отпустите стики и нажмите для калибровки",[this]{
            if(!engine.connected()){say(L"Контроллер отключён");return;}
            for(auto v:engine.raw.axes)if(std::abs(v)>.24f){say(L"Отпустите оба стика");return;}
            for(int i=0;i<4;i++)edit.center[i]=int(engine.raw.axes[i]*32767);
            commit();
        },false,0);
        btn(455,408,388,42,edit.arrows?L"Движение  ·  стрелки":L"Движение  ·  WASD",[this]{edit.arrows=!edit.arrows;commit();});
    }
    void profiles(){
        drawText(38,103,800,30,profile.empty()?L"Общие настройки":profile,ink,2);
        btn(37,146,215,42,L"Общие",[this]{load(L"");},profile.empty());
        btn(265,146,272,42,L"Выбрать программу…",[this]{
            Str path=choose(false);if(path.empty())return;
            load(path);commit();
        });
        btn(551,146,290,42,L"Удалить профиль EXE",[this]{
            if(profile.empty())return;
            WritePrivateProfileStringW(section(profile).c_str(),nullptr,nullptr,ini.c_str());
            load(L"");engine.reload();say(L"Применяются общие настройки");
        });
        drawText(38,203,810,40,L"Профиль сохраняется по полному пути. Откройте тот же EXE для редактирования.",soft);
        drawText(38,253,810,33,L"Шаблоны для клавиатуры и мыши",ink,2);
        const wchar_t* genre[]={L"Шутер",L"Платформер",L"Гонки",L"Файтинг",L"RPG",L"Стрелки"};
        for(int i=0;i<6;i++)btn(37+272*(i%3),302+(i/3)*52,260,42,genre[i],[this,i]{
            edit.keyboard=keys;edit.mode=Keyboard;edit.arrows=i==1||i==3||i==5;
            auto& m=edit.keyboard;
            if(i==1){m[A]='X';m[B]='Z';m[Y]='C';m[X]=VK_RETURN;}
            if(i==2){m[ZR]='W';m[ZL]='S';m[A]=VK_SPACE;m[B]=VK_SHIFT;}
            if(i==3){m[A]='K';m[B]='J';m[X]='I';m[Y]='U';m[L]='O';m[R]='L';}
            if(i==4){m[A]='E';m[B]=VK_SPACE;m[X]='I';m[Y]='M';}
            if(i==5){m[A]=VK_RETURN;m[B]=VK_ESCAPE;m[X]=VK_SPACE;m[Y]=VK_TAB;}
            engine.overrideMode=Auto;commit();
        });
        drawText(38,418,805,36,L"Шаблон заменяет клавиши текущего профиля. Другие профили сохраняются.",gold,0);
    }
    void system(){
        drawText(37,98,812,34,L"Windows 7 SP1   /   "+Str(sizeof(void*)==8?L"x64":L"x86")+L"     •     SDL 2.30.12     •     Bridge 3.2",ink,2);
        btn(37,148,391,44,boot?L"Автозапуск включён":L"Запускать при входе в Windows",[this]{boot=autorun(!boot);},boot);
        btn(447,148,395,44,L"Выбрать NOVA.cmd…",[this]{
            Str path=choose(true);
            if(lower(base(path))==L"nova.cmd"){novaPath=path;write(L"Global",L"nova",path);}
        });
        drawText(37,202,800,30,novaPath.empty()?L"Лаунчер не выбран. Bridge может работать отдельно.":novaPath,soft);
        drawText(37,246,800,30,L"Устройств SDL   "+to_wstring(engine.found)+L"      Гироскоп   "+(engine.gyro?L"есть":L"—")+L"      Канал NOVA   "+(novaWindow()?L"готов":L"—"),ink);
        wchar_t info[120];
        swprintf(info,120,L"ViGEmClient   %ls     •     код ViGEm   0x%08X",engine.bus.loaded?L"OK":L"—",engine.bus.error);
        drawText(37,280,800,30,info,soft);
        drawText(37,313,800,32,L"Xbox требует ViGEmBus 1.16. Без драйвера режим «Авто» использует мышь.",soft);
        btn(37,354,259,42,L"Переподключить",[]{engine.close();engine.bus.retry=0;});
        btn(309,354,259,42,L"Папка настроек",[]{
            Str dir=ini.substr(0,ini.find_last_of(L"\\"));
            ShellExecuteW(win,L"open",dir.c_str(),nullptr,nullptr,SW_SHOW);
        });
        auto option=[this](int x,Str name,const wchar_t* key,bool value){
            btn(x,411,391,43,name+(value?L"   ·   Вкл.":L"   ·   Выкл."),[this,key,value]{
                saveOK=true;write(L"Global",key,value?L"0":L"1");engine.reload();
                say(saveOK?L"Настройка сохранена":L"Ошибка сохранения");
            },value);
        };
        option(37,L"Сохранять подключение Xbox",L"persistent",engine.persistent);
        option(447,L"Capture 1,2 с  →  Alt + F4",L"longClose",engine.longClose);
        btn(581,354,259,42,L"Завершить Bridge",[]{PostMessageW(win,WM_COMMAND,502,0);});
    }
    void paint(){
        PAINTSTRUCT ps;HDC target=BeginPaint(win,&ps);
        int w=menu?400:884,h=menu?492:550;
        dc=CreateCompatibleDC(target);
        HBITMAP bitmap=CreateCompatibleBitmap(target,w,h);
        auto old=SelectObject(dc,bitmap);
        SelectObject(dc,GetStockObject(NULL_PEN));SetBkMode(dc,TRANSPARENT);
        box(0,0,w,h,bg,0);hits.clear();
        if(menu)quickMenu();
        else{
            drawText(26,12,227,52,L"NOVA  /  Bridge",ink,3);
            for(int i=0;i<6;i++)btn(230+i*106,19,99,38,tabs[i],[this,i]{tab=i;select=i;capture=-1;if(i==5)mobile.scan();},tab==i,0);
            box(18,78,848,403,surface,24);
            switch(tab){
                case 0:overview();break;case 1:buttons();break;case 2:sticks();break;
                case 3:profiles();break;case 4:system();break;case 5:phone();break;
            }
            drawText(27,493,660,40,GetTickCount64()<until?hint:tab==5?Str(L"Поиск ПК по коду • Если поиск не сработал, введите IP вручную."):(profile.empty()?L"Общие настройки":base(profile))+Str(L"    /    Сохранение автоматически"),soft,0);
            btn(700,493,165,39,L"Свернуть в трей",[this]{hide();});
        }
        RECT rc;GetClientRect(win,&rc);SetStretchBltMode(target,HALFTONE);
        SetBrushOrgEx(target,0,0,nullptr);
        StretchBlt(target,0,0,rc.right,rc.bottom,dc,0,0,w,h,SRCCOPY);
        SelectObject(dc,old);DeleteObject(bitmap);DeleteDC(dc);EndPaint(win,&ps);
    }
    void activate(int k){
        if(k<0||k>=int(hits.size()))return;
        select=k;auto action=hits[k].run;action();refresh();
    }
    void click(int x,int y){
        RECT r;GetClientRect(win,&r);if(!r.right||!r.bottom)return;
        POINT p{x*(menu?400:884)/r.right,y*(menu?492:550)/r.bottom};
        for(size_t i=0;i<hits.size();i++)if(PtInRect(&hits[i].rect,p)){activate(i);return;}
    }
    void move(int d){
        int count=hits.size();if(!count)return;
        select=(select+d+count)%count;refresh();
    }
    void controllerInput(const State& s,unsigned pressed,Tick now){
        int d=(s.has(Down)||s.has(Right)||s.axes[1]>.55)?1:(s.has(Up)||s.has(Left)||s.axes[1]<-.55)?-1:0;
        if(d&&(d!=direction||now>=repeat)){move(d);repeat=now+(d==direction?120:340);}
        direction=d;
        if(pressed&bit(A))activate(select);
        if(pressed&bit(B)){if(capture>=0)capture=-1;else hide();}
    }
} panel;
