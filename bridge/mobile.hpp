#pragma once
#include "windows.hpp"
#include <iphlpapi.h>
#include <bcrypt.h>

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
    BYTE nonce[12]{},secret[20]{};
    ULONG mask=0,local=0;
    uint32_t last=0;
    Tick deadline=0;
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
                if(lower(name).find(L"rndis")!=Str::npos||lower(name).find(L"remote ndis")!=Str::npos)
                    index=adapters.size()-1;
            }
        }
    }
    void clear(){
        live=false;deadline=0;last=0;input={};mode=Auto;peer={};
        SecureZeroMemory(nonce,sizeof nonce);
    }
    void stop(){
        clear();
        if(enabled())closesocket(sock);
        sock=INVALID_SOCKET;
        if(provider)BCryptCloseAlgorithmProvider(provider,0);
        provider=nullptr;
        SecureZeroMemory(secret,sizeof secret);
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
           ||BCryptGenRandom(nullptr,secret,sizeof secret,BCRYPT_USE_SYSTEM_PREFERRED_RNG)){
            stop();return false;
        }
        for(auto &v:secret)v="ABCDEFGHJKLMNPQRSTUVWXYZ23456789"[v&31];
        return true;
    }
    Str code()const{
        Str text;
        for(auto c:secret){
            if(text.size()%6==5)text+=L" ";
            text+=wchar_t(c);
        }
        return text;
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
    void receive(BYTE* p,int n,const sockaddr_in& from,Tick now){
        if((from.sin_addr.s_addr&mask)!=(local&mask)||!privateIP(from.sin_addr.s_addr))return;
        if(n!=32&&n!=49)return;
        if(memcmp(p,"NP1",3))return;
        BYTE expected[16];
        if(!mac(p,n-16,expected))return;
        unsigned diff=0;
        for(int i=0;i<16;i++)diff|=expected[i]^p[n-16+i];
        if(diff)return;
        if(n==32&&p[3]=='H'&&!live){
            if(BCryptGenRandom(nullptr,nonce,sizeof nonce,BCRYPT_USE_SYSTEM_PREFERRED_RNG))return;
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
        input=s;last=seq;live=true;deadline=now+300;mode=p[32];
        p[3]='A';reply(p,20);
    }
    void poll(Tick now){
        if(!enabled())return;
        if(deadline&&now>=deadline)clear();
        for(int i=0;i<32;i++){
            BYTE data[80];sockaddr_in from{};int len=sizeof from;
            int n=recvfrom(sock,(char*)data,sizeof data,0,(sockaddr*)&from,&len);
            if(n==SOCKET_ERROR)break;
            receive(data,n,from,now);
        }
    }
} mobile;
