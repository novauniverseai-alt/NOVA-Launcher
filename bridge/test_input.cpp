#include "switch_reports.hpp"
#include <cassert>
#include <iostream>
int main(){
    State packet{};
    uint8_t full[]={0x30,0,0,0,0,0,0,8,128,0,8,128};
    assert(switchReport(full,12,packet)&&!hasInput(packet));
    assert(!switchReport(full,11,packet));
    for(int i=0;i<24;i++){
        constexpr int ids[]={Y,X,B,A,N,N,R,ZR,Minus,Plus,R3,L3,Home,Capture,N,N,Down,Up,Right,Left,N,N,L,ZL};
        full[3+i/8]=bit(i%8);
        assert(switchReport(full,12,packet)&&packet.buttons==(ids[i]==N?0:bit(ids[i])));
        full[3+i/8]=0;
    }
    full[6]=255;full[7]=255;full[8]=255;
    assert(switchReport(full,12,packet)&&packet.axes[0]==1&&packet.axes[1]==-1);
    uint8_t simple[]={0x3f,0,0,8,0,128,0,128,0,128,0,128};
    assert(switchReport(simple,12,packet)&&!hasInput(packet));
    simple[1]=0x82;simple[2]=0x24;simple[3]=7;simple[5]=0;
    assert(switchReport(simple,12,packet)&&packet.axes[0]==-1);
    assert(packet.buttons==(bit(A)|bit(ZR)|bit(L3)|bit(Capture)|bit(Up)|bit(Left)));
    simple[0]=0x81;
    assert(!switchReport(simple,12,packet));
    std::cout<<"USB HID 0x30 / 0x3f reports, axes, buttons, invalid data OK\n";
    Config c;float lt=0,rt=0;
    for(int i=0;i<N;i++){
        State s{bit(i)};auto r=makeReport(s,c,.01,lt,rt);
        assert(r.buttons==masks[i]&&r.lt==(i==ZL?255:0)&&r.rt==(i==ZR?255:0));
    }
    State buttons{bit(B)|bit(X)|bit(Plus)|bit(L3)|bit(R)|bit(Left)|bit(ZR)};
    auto r=makeReport(buttons,c,.01,lt,rt);
    assert(r.buttons==0x9254&&r.rt==255);
    c.letters=true;
    assert(makeReport(buttons,c,.01,lt,rt).buttons==0x6254);
    c.letters=false;c.game[A]=ZR;
    assert(makeReport({bit(A)},c,.01,lt,rt).rt==255);
    c=Config{};c.ramp=200;lt=rt=0;
    assert(makeReport({bit(ZL)},c,.1,lt,rt).lt==128);
    assert(makeReport({},c,.1,lt,rt).lt==0);
    State axes{};axes.axes[1]=-1;axes.axes[2]=1;
    auto a=makeReport(axes,c,.01,lt,rt);
    assert(a.ly==32767&&a.rx==32767);
    for(int curve=0;curve<3;curve++)for(int square=0;square<2;square++)for(int i=-100;i<=100;i++)for(int j=-100;j<=100;j++){
        c.curve=curve;c.square=square;
        float x=i/100.f,y=j/100.f;shape(x,y,0,c);
        assert(std::isfinite(x)&&std::isfinite(y)&&std::abs(x)<=1.000001f&&std::abs(y)<=1.000001f);
        if(i*i+j*j<220)assert(x==0&&y==0);
    }
    c=Config{};
    float x=.1f,y=.08f;c.center[0]=3276;shape(x,y,0,c);assert(x==0&&y==0);
    axes.buttons=bit(A)|bit(ZR)|bit(Up);
    assert(heldKeys(axes,c,Keyboard)==std::set<int>({'W','E',MouseLeft,38}));
    assert(heldKeys(axes,c,Desktop)==std::set<int>({MouseLeft,38}));
    assert(heldKeys({},c,Desktop).empty());
    Gestures gestures;
    auto step=[&](int t,uint32_t in,uint32_t expected=0){
        State input{in};int action=gestures.step(input,t);assert(input.buttons==expected);return action;
    };
    assert(step(1,bit(Home))==-1);assert(step(100,0)==Home);
    assert(step(200,bit(Home)|bit(A))==A);
    assert(step(230,bit(A))==-1);assert(step(260,0)==-1);
    assert(step(300,bit(Home))==-1);assert(step(2301,bit(Home))==-2);
    assert(step(2401,0)==-1);
    assert(step(2500,bit(Minus)|bit(Plus))==-1);
    assert(step(3500,bit(Minus)|bit(Plus))==Minus);
    assert(step(3600,bit(Minus)|bit(Plus))==-1);
    assert(step(3700,0)==-1);
    assert(step(3800,bit(A),bit(A))==-1);
    CaptureHold cap;
    assert(cap.step(true,true,0)==CaptureHold::None);
    assert(cap.step(false,true,120)==CaptureHold::Shot);
    assert(cap.step(true,true,200)==CaptureHold::None);
    assert(cap.step(true,true,1399)==CaptureHold::None);
    assert(cap.step(true,true,1400)==CaptureHold::Close);
    assert(cap.step(true,true,5000)==CaptureHold::None);
    assert(cap.step(false,true,5100)==CaptureHold::None);
    cap.step(true,true,6000);
    cap.cancel();
    assert(cap.step(true,true,8000)==CaptureHold::None);
    assert(cap.step(false,true,8001)==CaptureHold::None);
    cap.step(true,true,8500);
    cap.step(true,false,8600);
    assert(cap.step(false,true,8700)==CaptureHold::None);
    assert(defaultCapture(Xbox,c)&&defaultCapture(Desktop,c)&&!defaultCapture(Launcher,c));
    c.keyboard[Capture]='P';
    assert(!defaultCapture(Keyboard,c));
    NeutralGate gate;
    State drift{bit(B),{1,0,0,0}};
    gate.filter(drift);
    assert(!drift.buttons&&!drift.axes[0]);
    drift={bit(B)|bit(Home),{1,0,.5f,0}};
    gate.filter(drift);
    assert(drift.buttons==bit(Home)&&!drift.axes[0]&&drift.axes[2]==.5f);
    assert(wantsBus(Desktop,true)&&wantsBus(Keyboard,true)&&!wantsBus(Paused,true));
    assert(!wantsBus(Desktop,false)&&!wantsBus(Native,true));
    std::cout<<"Capture, focus guards, neutral gate and bus policy OK\n";
    std::cout<<"Mapping, triggers, 242406 stick positions, profiles and shortcuts OK\n";
}
