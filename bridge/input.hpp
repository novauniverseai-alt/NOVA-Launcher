#pragma once
#include <array>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <set>
#include <string>

// Button order is SDL_CONTROLLER_BUTTON_* with physical, not printed, labels.
enum Button {B,A,Y,X,Minus,Home,Plus,L3,R3,L,R,Up,Down,Left,Right,Capture,ZL,ZR,N};
enum Mode {Auto,Xbox,Desktop,Keyboard,Native,Paused,Launcher,Controls};
constexpr unsigned bit(int i){return 1u<<i;}
struct State {
    uint32_t buttons=0;
    float axes[4]{};
    float gyro[3]{};
    bool has(int i)const{return (buttons&bit(i))!=0;}
};
struct Report {
    uint16_t buttons=0;
    uint8_t lt=0,rt=0;
    int16_t lx=0,ly=0,rx=0,ry=0;
};
static_assert(sizeof(Report)==12);
enum Extra {MouseLeft=256,MouseRight,MouseMiddle,OSK,SwitchWindow,Print,WheelUp,WheelDown};
using Map=std::array<int,N>;
const Map desk={MouseRight,MouseLeft,27,13,SwitchWindow,0,91,MouseMiddle,OSK,166,167,38,40,37,39,Print,0,0};
const Map keys={32,'E','F','R',9,0,27,16,17,'Q','G',38,40,37,39,Print,MouseRight,MouseLeft};
const Map xbox={B,A,Y,X,Minus,Home,Plus,L3,R3,L,R,Up,Down,Left,Right,Capture,ZL,ZR};
const int masks[N]={4096,8192,16384,32768,32,0,16,64,128,256,512,1,2,4,8,0,0,0};
struct Config {
    int mode=Auto,dead[2]={15,15},center[4]{},speed=100,curve=0,gyro=0,ramp=0,player=1;
    bool invert[2]{},square=false,letters=false,arrows=false;
    Map keyboard=keys,desktop=desk,game=xbox;
};
inline float unit(int v){return std::clamp(v/32767.f,-1.f,1.f);}
inline void shape(float &x,float &y,int stick,const Config &c){
    x=std::clamp(x-unit(c.center[stick*2]),-1.f,1.f);
    y=std::clamp(y-unit(c.center[stick*2+1]),-1.f,1.f);
    if(c.invert[stick])y=-y;
    float len=c.square?std::max(std::abs(x),std::abs(y)):std::sqrt(x*x+y*y);
    float dead=c.dead[stick]/100.f;
    if(len<=dead){x=y=0;return;}
    float v=std::min(1.f,(len-dead)/(1-dead));
    if(c.curve==1)v=v*v;
    if(c.curve==2)v=std::sqrt(v);
    x=x*v/len;y=y*v/len;
}
inline State mapped(State s,const Config& c){
    State out=s;out.buttons=0;
    for(int i=0;i<N;i++)if(s.has(i)){
        int k=c.game[i];
        if(c.letters&&k>=0&&k<4) k^=1;
        if(k>=0&&k<N)out.buttons|=bit(k);
    }
    return out;
}
inline Report makeReport(State s,const Config& c,float dt,float &lt,float &rt){
    s=mapped(s,c);
    Report r;
    for(int i=0;i<N;i++) if(s.has(i)) r.buttons|=masks[i];
    auto trigger=[&](bool on,float& t){
        float dest=on?255.f:0.f;
        if(!c.ramp)t=dest;
        else t+=std::clamp(dest-t,-255000*dt/c.ramp,255000*dt/c.ramp);
        return uint8_t(t+0.5f);
    };
    r.lt=trigger(s.has(ZL),lt);r.rt=trigger(s.has(ZR),rt);
    r.lx=int16_t(32767*s.axes[0]);r.ly=int16_t(-32767*s.axes[1]);
    r.rx=int16_t(32767*s.axes[2]);r.ry=int16_t(-32767*s.axes[3]);
    return r;
}
inline std::set<int> heldKeys(const State &s,const Config& c,int mode){
    std::set<int> out;
    const Map& m=mode==Keyboard?c.keyboard:c.desktop;
    for(int i=0;i<N;i++) if(s.has(i)&&m[i]>0&&m[i]<=MouseMiddle)out.insert(m[i]);
    if(mode==Keyboard){
        if(s.axes[0]<-.35f)out.insert(c.arrows?37:'A');
        if(s.axes[0]>.35f)out.insert(c.arrows?39:'D');
        if(s.axes[1]<-.35f)out.insert(c.arrows?38:'W');
        if(s.axes[1]>.35f)out.insert(c.arrows?40:'S');
    }
    return out;
}
struct Gestures {
    bool used=false,combo=false;
    uint64_t homeTime=0,bothTime=0;
    uint32_t prev=0,blocked=0;
    // Return Home for the panel, Minus for a session menu, -2 for return.
    int step(State &s,uint64_t now){
        int action=-1;
        uint32_t raw=s.buttons;
        blocked&=raw;
        if(s.has(Home)){
            if(!(prev&bit(Home))){homeTime=now;used=false;}
            auto fresh=raw&~prev&~bit(Home);
            if(fresh){
                used=true;
                for(int i=0;i<N;i++)if(fresh&bit(i)){action=i;break;}
            }else if(!used&&now-homeTime>=2000){used=true;action=-2;}
            blocked|=raw;
        }else if((prev&bit(Home))&&!used)action=Home;
        if(s.has(Minus)&&s.has(Plus)&&!s.has(Home)){
            if(!bothTime)bothTime=now;
            if(!combo&&now-bothTime>=1000){action=Minus;combo=true;}
            blocked|=bit(Minus)|bit(Plus);
        }else{bothTime=0;combo=false;}
        s.buttons&=~blocked;
        prev=raw;
        return action;
    }
};

// A press belongs to precisely one foreground window. On cancellation we
// swallow the rest of the press, including the release, across focus changes.
struct CaptureHold {
    enum Result {None,Shot,Close};
    uint64_t since=0;
    bool armed=false,down=false;
    void cancel(){armed=false;}
    Result step(bool held,bool eligible,uint64_t now){
        bool start=held&&!down;
        down=held;
        if(!eligible){cancel();return None;}
        if(start){armed=true;since=now;}
        if(!armed)return None;
        if(!held){cancel();return Shot;}
        if(now-since<1200)return None;
        cancel();return Close;
    }
};

// A drifting stick must never disable HOME, the D-pad or the other stick.
struct NeutralGate {
    bool wait[2]{true,true};
    uint32_t mask=~uint32_t(0);
    void filter(State& s){
        mask&=s.buttons;
        s.buttons&=~mask;
        for(int i=0;i<2;i++){
            auto& x=s.axes[i*2];auto& y=s.axes[i*2+1];
            if(std::abs(x)<.32f&&std::abs(y)<.32f)wait[i]=false;
            if(wait[i])x=y=0;
        }
    }
};

inline bool wantsBus(int request,bool persistent){
    return request==Auto||request==Xbox||(persistent&&(request==Desktop||request==Keyboard));
}
inline bool defaultCapture(int mode,const Config& c){
    if(mode==Xbox)return c.game[Capture]==Capture;
    if(mode==Desktop)return c.desktop[Capture]==Print;
    if(mode==Keyboard)return c.keyboard[Capture]==Print;
    return false;
}
