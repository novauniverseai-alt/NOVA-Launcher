#pragma once
#include "input.hpp"

// Only input reports from a Switch Pro Controller (057e:2009).
// Physical positions match SDL with GAMECONTROLLER_USE_BUTTON_LABELS=0.
inline bool switchReport(const uint8_t* p,int n,State& out){
    if(n<12)return false;
    State s{};
    auto decode=[&](unsigned value,std::initializer_list<int> ids){
        for(int id:ids){
            if((value&1)&&id<N)s.buttons|=bit(id);
            value>>=1;
        }
    };
    if(p[0]==0x30){
        decode(p[3],{Y,X,B,A,N,N,R,ZR});
        decode(p[4],{Minus,Plus,R3,L3,Home,Capture});
        decode(p[5],{Down,Up,Right,Left,N,N,L,ZL});
        for(int i=0;i<2;i++){
            auto b=p+6+3*i;
            int x=b[0]+((b[1]&15)<<8),y=(b[1]>>4)+(b[2]<<4);
            if(!x&&!y)return false; // uninitialised stick
            s.axes[2*i]=std::clamp((x-2048)/1450.f,-1.f,1.f);
            s.axes[2*i+1]=std::clamp((2048-y)/1450.f,-1.f,1.f);
        }
    }else if(p[0]==0x3f){
        decode(p[1],{B,A,Y,X,L,R,ZL,ZR});
        decode(p[2],{Minus,Plus,L3,R3,Home,Capture});
        unsigned hat=p[3]&15;
        if(hat>8)return false;
        constexpr int compass[]={Up,Right,Down,Left,Up};
        if(hat<8){
            s.buttons|=bit(compass[hat/2]);
            if(hat%2)s.buttons|=bit(compass[hat/2+1]);
        }
        for(int i=0;i<4;i++){
            int axis=p[4+i*2]+256*p[5+i*2];
            s.axes[i]=std::clamp((axis-32768)/16384.f,-1.f,1.f);
        }
    }else return false;
    out=s;
    return true;
}
inline bool hasInput(const State& s){
    if(s.buttons)return true;
    for(auto v:s.axes)if(std::abs(v)>.32f)return true;
    return false;
}
