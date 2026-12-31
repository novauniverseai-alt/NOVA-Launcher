// Test-only receiver on localhost. Never injects system input.
#define NOVA_LOOPBACK_TEST
#include "engine.hpp"
#include <cassert>
// Replay actual WebView touch snapshots forwarded by the Java transport.
static int remapTest(){
    const unsigned buttons[]={bit(A),0,bit(X),0,bit(X)};
    const int windowsKeys[]={'E',0,'R',0,'R'};
    size_t step=0;
    const auto start=GetTickCount64();
    while(GetTickCount64()-start<16000){
        const auto now=GetTickCount64();
        mobile.poll(now);
        auto held=heldKeys(mobile.input,Config{},Keyboard);
        if(!mobile.live){
            if(step==5 && held.empty() && !mobile.input.buttons){
                puts("OK disconnect during X released R");return 0;
            }
            if(step)break;
        }else if(step<5 && mobile.input.buttons==buttons[step]){
            assert(mobile.mode==Keyboard);
            auto key=windowsKeys[step];
            assert(held==(key?std::set<int>{key}:std::set<int>{}));
            printf("OK step %u, Windows keyboard %c\n",unsigned(step+1),key?key:'-');
            step++;
        }else if(mobile.input.buttons!=(step?buttons[step-1]:0))break;
        Sleep(4);
    }
    printf("FAIL after step %u\n",unsigned(step));return 1;
}

// Drop the live session while X stays down, then wait for a new press of B.
static int edgeTest(){
    Tick start=GetTickCount64();
    int taps=0;
    bool dropped=false,returned=false,repeated=false,newPress=false,wasA=false;
    while(GetTickCount64()-start<16000){
        mobile.poll(GetTickCount64());
        if(mobile.live){
            bool a=mobile.input.has(A);
            if(a&&!wasA)++taps;
            wasA=a;
            if(!dropped&&mobile.input.has(X)){
                dropped=true;
                mobile.clear();
            }else if(dropped){
                returned=true;
                repeated|=mobile.input.has(X);
                if(mobile.input.has(B))newPress=true;
                if(newPress&&!mobile.input.buttons)break;
            }
        }
        Sleep(2);
    }
    printf("2ms taps %d/20, reconnect %d, stale X %d, new B %d, released %d\n",
           taps,returned,repeated,newPress,!mobile.input.buttons);
    return taps==20&&returned&&!repeated&&newPress&&!mobile.input.buttons?0:1;
}

int main(int argc,char** argv){
    mobile.adapters.push_back({L"192.168.42.2",L"Remote NDIS",0xffffffffu});
    mobile.adapters.push_back({L"127.0.0.1",L"Test Wi-Fi",0xffffffffu});
    mobile.prefer();
    assert(mobile.index==1);
    if(!mobile.start()){puts("Failed to bind or initialise CNG");return 2;}
    assert(mobile.code().size()==5&&!mobile.approved);
    auto f=fopen("test.code","wb");
    assert(f);fwrite(mobile.pin,1,5,f);fclose(f);
    Tick timeout=GetTickCount64()+18000;
    while(!mobile.approved&&GetTickCount64()<timeout){
        mobile.poll(GetTickCount64());
        assert(!mobile.live);
        if(!mobile.check.empty()){
            mobile.approve(L"wrong");
            assert(!mobile.approved);
            char text[14]{};
            FILE* mark=fopen("test.mark","rb");
            if(mark){
                auto size=fread(text,1,13,mark);fclose(mark);
                if(size==13)mobile.approve(Str(text,text+13));
            }
        }
        Sleep(4);
    }
    assert(mobile.approved);
    if(argc==2 && !strcmp(argv[1],"--remap"))return remapTest();
    if(argc==2 && !strcmp(argv[1],"--edge"))return edgeTest();
    Tick begin=GetTickCount64(),first=0;
    bool active=false,neutral=false;
    while(GetTickCount64()-begin<16000){
        auto now=GetTickCount64();
        mobile.poll(now);
        if(mobile.live){
            if(!first){
                first=now;
                assert(!hasInput(mobile.input));
            }
            if(!mobile.input.buttons&&mobile.input.axes[0]==0)neutral=true;
            if(mobile.input.has(A)&&mobile.input.has(ZR)&&mobile.input.axes[0]>.7&&
                mobile.input.axes[3]<-.6&&mobile.mode==Xbox)active=true;
            // Invalid packets and replayed sequence numbers must do nothing.
            if(active){
                BYTE bytes[80]={'N','P','1','I'};
                memcpy(bytes+4,mobile.nonce,12);
                auto seq=htonl(mobile.last);
                memcpy(bytes+16,&seq,4);
                assert(mobile.mac(bytes,33,bytes+33));
                auto prev=mobile.last;
                mobile.receive(bytes,49,mobile.peer,now);
                assert(mobile.last==prev&&mobile.input.has(A));
                seq=htonl(prev+100);
                memcpy(bytes+16,&seq,4);
                mobile.receive(bytes,49,mobile.peer,now);
                assert(mobile.last==prev&&mobile.input.has(A));
            }
        }else if(first){
            printf("neutral %d active %d released %u %.2f\n",neutral,active,mobile.input.buttons,mobile.input.axes[0]);fflush(stdout);
            assert(neutral&&active&&mobile.input.buttons==0&&mobile.input.axes[0]==0);
            puts("OK Android Java to Windows CNG: pairing, buttons, axes, mode, replay, invalid MAC, timeout");
            return 0;
        }
        Sleep(4);
    }
    printf("timeout: live=%d active=%d\n",mobile.live,active);
    return 3;
}
