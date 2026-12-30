// Test-only receiver on localhost. Never injects system input.
#define NOVA_LOOPBACK_TEST
#include "engine.hpp"
#include <cassert>
int main(){
    mobile.adapters.push_back({L"127.0.0.1",L"Test",0xffffffffu});
    if(!mobile.start()){puts("Failed to bind or initialise CNG");return 2;}
    auto f=fopen("test.code","wb");
    assert(f);fwrite(mobile.secret,1,20,f);fclose(f);
    Tick begin=GetTickCount64(),first=0;
    bool active=false,neutral=false;
    while(GetTickCount64()-begin<16000){
        auto now=GetTickCount64();
        mobile.poll(now);
        if(mobile.live){
            if(!first)first=now;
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
            assert(neutral&&active&&mobile.input.buttons==0&&mobile.input.axes[0]==0);
            puts("OK Android Java to Windows CNG: pairing, buttons, axes, mode, replay, invalid MAC, timeout");
            return 0;
        }
        Sleep(4);
    }
    printf("timeout: live=%d active=%d\n",mobile.live,active);
    return 3;
}
