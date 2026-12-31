#pragma once
#include "windows.hpp"
#include <iphlpapi.h>
#include <bcrypt.h>
#include "agreement.hpp"

// NOVA Pad v1. Only fixed-size authenticated controller states are accepted.
// No remote commands, key codes, paths or text. All integers are big endian.
struct MobilePad {
    static constexpr int port=38479;
    struct Adapter {Str ip,name;ULONG mask;};
    std::vector<Adapter> adapters;
    size_t index=0;
    SOCKET sock=INVALID_SOCKET;
    BCRYPT_ALG_HANDLE provider=nullptr;
    sockaddr_in peer{};
    BYTE nonce[12]{},secret[32]{},pin[5]{},phone[64]{};
    Agreement agreement;
    Str check;
    bool approved=false;
    Tick expires=0;
    void forget(){
        approved=false;expires=0;check.clear();
        SecureZeroMemory(secret,sizeof secret);
        SecureZeroMemory(phone,sizeof phone);
    }
    void approve(const Str& displayed){
        if(!displayed.empty()&&displayed==check&&GetTickCount64()<expires){
            approved=true;diagnosis=L"Разрешено. Ждём телефон…";
        }
    }
    ULONG mask=0,local=0;
    uint32_t last=0;
    Tick deadline=0,nextBeacon=0;
    bool discoverable=false;
    Str diagnosis;
    void prefer(){
        // Prefer the home LAN over RNDIS, VPNs and VM adapters.
        int best=-1;
        for(size_t i=0;i<adapters.size();++i){
            auto name=lower(adapters[i].name);
            int rank=2;
            for(auto key:{L"rndis",L"remote ndis",L"usb tether"})if(name.find(key)!=Str::npos)rank=1;
            for(auto key:{L"virtual",L"vmware",L"vpn",L"virtualbox",L"tap-"})if(name.find(key)!=Str::npos)rank=0;
            if(rank>best){index=i;best=rank;}
        }
    }
    bool live=false,wsa=false;
    State input{};
    int mode=Auto;
    bool enabled()const{return sock!=INVALID_SOCKET;}
    bool init(){
        WSADATA data{};
        if(!wsa)wsa=WSAStartup(MAKEWORD(2,2),&data)==0;
        return wsa;
    }
    static bool privateIP(ULONG ip){
        auto x=ntohl(ip);
#ifdef NOVA_LOOPBACK_TEST
        return x==0x7f000001;
#endif
        return (x>>24)==10||(x>>20)==0xac1||(x>>16)==0xc0a8;
    }
    void scan(){
        if(enabled())return;
        adapters.clear();index=0;
        if(!init())return;
        ULONG size=0;
        if(GetAdaptersInfo(nullptr,&size)!=ERROR_BUFFER_OVERFLOW)return;
        std::vector<BYTE> buf(size);
        auto first=reinterpret_cast<IP_ADAPTER_INFO*>(buf.data());
        if(GetAdaptersInfo(first,&size)!=ERROR_SUCCESS)return;
        for(auto a=first;a;a=a->Next){
            wchar_t name[256]{};
            MultiByteToWideChar(CP_ACP,0,a->Description,-1,name,255);
            for(auto v=&a->IpAddressList;v;v=v->Next){
                std::string addr=v->IpAddress.String;
                auto net=inet_addr(v->IpMask.String);
                if(!privateIP(inet_addr(addr.c_str()))||!net)continue;
                adapters.push_back({Str(addr.begin(),addr.end()),name,net});
            }
        }
        prefer();
    }
    void clear(){
        live=false;deadline=0;last=0;input={};mode=Auto;peer={};
        SecureZeroMemory(nonce,sizeof nonce);
    }
    void stop(){
        clear();diagnosis.clear();nextBeacon=0;discoverable=false;
        if(enabled())closesocket(sock);
        sock=INVALID_SOCKET;
        if(provider)BCryptCloseAlgorithmProvider(provider,0);
        provider=nullptr;agreement.reset();forget();
    }
    ~MobilePad(){stop();if(wsa)WSACleanup();}
    bool start(){
        stop();
        if(!init()||index>=adapters.size())return false;
        auto &a=adapters[index];
        sockaddr_in bindAddr{};bindAddr.sin_family=AF_INET;bindAddr.sin_port=htons(port);
        bindAddr.sin_addr.s_addr=local=inet_addr(std::string(a.ip.begin(),a.ip.end()).c_str());
        mask=a.mask;
        sock=socket(AF_INET,SOCK_DGRAM,IPPROTO_UDP);
        u_long nonblocking=1;
        BOOL exclusive=TRUE;
        if(!enabled()||setsockopt(sock,SOL_SOCKET,SO_EXCLUSIVEADDRUSE,(char*)&exclusive,sizeof exclusive)
           ||bind(sock,(sockaddr*)&bindAddr,sizeof bindAddr)||ioctlsocket(sock,FIONBIO,&nonblocking)
           ||BCryptOpenAlgorithmProvider(&provider,BCRYPT_SHA256_ALGORITHM,nullptr,BCRYPT_ALG_HANDLE_HMAC_FLAG)
           ||!agreement.create()||BCryptGenRandom(nullptr,pin,sizeof pin,BCRYPT_USE_SYSTEM_PREFERRED_RNG)){
            stop();return false;
        }
        discoverable=setsockopt(sock,SOL_SOCKET,SO_BROADCAST,(char*)&exclusive,sizeof exclusive)==0;
        for(auto &v:pin)v="ABCDEFGHJKLMNPQRSTUVWXYZ23456789"[v&31];
        return true;
    }
    Str code()const{
        return Str(pin,pin+5);
    }
    void pair(const BYTE* request,const sockaddr_in& from,Tick now){
        if(live)return;
        if(memcmp(request+4,pin,5)){
            if(check.empty())diagnosis=L"Запрос получен, но код не совпал.";
            return;
        }
        if(check.empty()){
            if(!agreement.derive(request+9,secret))return;
            BYTE label[]="NOVA Pair",digest[16];
            if(!mac(label,sizeof(label)-1,digest)){forget();return;}
            for(int i=0;i<6;i++){
                if(i==3)check+=L" ";
                const wchar_t* hex=L"0123456789ABCDEF";
                check+=hex[digest[i]>>4];check+=hex[digest[i]&15];
            }
            memcpy(phone,request+9,64);expires=now+60000;
        }
        if(memcmp(phone,request+9,64))return;
        BYTE reply[73]={'N','P','2','K'};
        memcpy(reply+4,pin,5);memcpy(reply+9,agreement.pub.xy,64);
        sendto(sock,(char*)reply,sizeof reply,0,(const sockaddr*)&from,sizeof from);
    }
    bool mac(BYTE* packet,int n,BYTE* out){
        BCRYPT_HASH_HANDLE h=nullptr;
        BYTE digest[32];
        if(BCryptCreateHash(provider,&h,nullptr,0,secret,sizeof secret,0))return false;
        bool ok=!BCryptHashData(h,packet,n,0)&&!BCryptFinishHash(h,digest,sizeof digest,0);
        BCryptDestroyHash(h);
        if(ok)memcpy(out,digest,16);
        SecureZeroMemory(digest,sizeof digest);
        return ok;
    }
    void reply(BYTE* p,int n){
        if(mac(p,n,p+n))sendto(sock,(char*)p,n+16,0,(sockaddr*)&peer,sizeof peer);
    }
    // Public lookup ID only. Authorization requires local approval and authenticated input.
    void beacon(Tick now){
        if(!discoverable||now<nextBeacon)return;
        nextBeacon=now+1000;
        sockaddr_in dst{};
        dst.sin_family=AF_INET;dst.sin_port=htons(port+1);
        dst.sin_addr.s_addr=local|~mask;
#ifndef NOVA_LOOPBACK_TEST
        if(ntohl(~mask)<3 || !privateIP(dst.sin_addr.s_addr) || !privateIP(local&mask)){
            discoverable=false;return;
        }
#endif
        BYTE data[9]={'N','P','2','B'};
        memcpy(data+4,pin,5);
        if(sendto(sock,(char*)data,sizeof data,0,(sockaddr*)&dst,sizeof dst)==SOCKET_ERROR)
            discoverable=false;
    }
    Str status()const{
        if(live)return L"Телефон подключён. Нажмите кнопку и проверьте ввод на вкладке «Обзор».";
        if(!enabled())return L"3. Включите приём в доверенной сети. На телефоне введите код ниже.";
        if(!approved&&!check.empty())return L"Сверьте отметку с телефоном. Разрешайте только при полном совпадении.";
        if(!diagnosis.empty())return diagnosis;
        return discoverable?L"Запросов нет. Проверьте сеть и доступ для Bridge в брандмауэре (UDP 38479).":
                            L"Автопоиск недоступен. Укажите на телефоне адрес ПК из строки выше.";
    }
    void receive(BYTE* p,int n,const sockaddr_in& from,Tick now){
        if(!privateIP(from.sin_addr.s_addr))return;
        bool pairing=n==73&&!memcmp(p,"NP2P",4);
        if(!pairing&&((n!=32&&n!=49)||memcmp(p,"NP1",3)))return;
        if((from.sin_addr.s_addr&mask)!=(local&mask)){
            if(!live)diagnosis=L"Телефон в другой подсети. Выберите адрес той же сети, что на телефоне.";
            return;
        }
        if(pairing){pair(p,from,now);return;}
        if(!approved)return;
        BYTE expected[16];
        if(!mac(p,n-16,expected)){
            diagnosis=L"Ошибка проверки кода Windows. Перезапустите Bridge.";return;
        }
        unsigned diff=0;
        for(int i=0;i<16;i++)diff|=expected[i]^p[n-16+i];
        if(diff){
            if(!live&&n==32&&p[3]=='H')diagnosis=L"Запрос получен, но код не совпал. Введите текущий код заново.";
            return;
        }
        if(n==32&&p[3]=='H'&&!live){
            if(BCryptGenRandom(nullptr,nonce,sizeof nonce,BCRYPT_USE_SYSTEM_PREFERRED_RNG))return;
            diagnosis=L"Код верный. Ждём ответ телефона. Проверьте доступ к локальной сети.";
            peer=from;last=0;deadline=now+1200;
            p[3]='C';memcpy(p+16,nonce,12);reply(p,28);return;
        }
        if(n!=49||p[3]!='I'||!deadline||now>=deadline||peer.sin_addr.s_addr!=from.sin_addr.s_addr||
           peer.sin_port!=from.sin_port||memcmp(p+4,nonce,12))return;
        auto integer=[p](int i){uint32_t v;memcpy(&v,p+i,4);return ntohl(v);};
        auto seq=integer(16),bits=integer(20);
        if(seq<=last||bits>=bit(N)||p[32]>Keyboard)return;
        State s{};s.buttons=bits;
        for(int i=0;i<4;i++)s.axes[i]=unit(int16_t(p[24+2*i]*256+p[25+2*i]));
        // After opening or reconnecting require a centred, released pad.
        if(!live&&hasInput(s))return;
        if(!live)diagnosis.clear();
        input=s;last=seq;live=true;deadline=now+300;mode=p[32];
        p[3]='A';reply(p,20);
    }
    void poll(Tick now){
        if(!enabled())return;
        if(!approved&&expires&&now>=expires){forget();diagnosis=L"Время подтверждения истекло.";}
        if(deadline&&now>=deadline){
            if(live)diagnosis=L"Связь потеряна. Кнопки отпущены. Ожидаем повторное подключение.";
            clear();
        }
        if(!live)beacon(now);
        for(int i=0;i<32;i++){
            BYTE data[80];sockaddr_in from{};int len=sizeof from;
            int n=recvfrom(sock,(char*)data,sizeof data,0,(sockaddr*)&from,&len);
            if(n==SOCKET_ERROR)break;
            const bool wasLive=live;
            const auto previous=input.buttons;
            receive(data,n,from,now);
            // Expose the initial neutral state and each change of buttons
            // for at least one engine tick, even after a burst of packets.
            if(live&&(!wasLive||previous!=input.buttons))break;
        }
    }
} mobile;
