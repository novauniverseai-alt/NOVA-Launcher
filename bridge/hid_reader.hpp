#pragma once
#include "switch_reports.hpp"
#include <SDL_hidapi.h>

// Passive, shared HID input. Leave USB negotiation to SDL. Never send raw
// output/feature reports, pair devices, write calibration or request rumble.
struct HidReader {
    SDL_hid_device* device=nullptr;
    State sample{};
    Tick retry=0,last=0;
    bool neutral=false;
    void close(){
        if(device)SDL_hid_close(device);
        *this={};
    }
    bool poll(Tick now){
        if(!device&&now>=retry){
            retry=now+3000;
            auto list=SDL_hid_enumerate(0x057e,0x2009);
            // With two matching devices don't mix input from different users.
            if(list&&!list->next&&list->path)
                device=SDL_hid_open_path(list->path,0);
            SDL_hid_free_enumeration(list);
        }
        if(!device)return false;
        uint8_t bytes[128];
        for(int i=0;i<32;i++){
            int n=SDL_hid_read_timeout(device,bytes,sizeof(bytes),0);
            if(n<0){close();retry=now+1000;return false;}
            if(!n)break;
            if(switchReport(bytes,n,sample)){
                last=now;
                if(!hasInput(sample))neutral=true;
            }
        }
        if(last&&now-last>500){close();retry=now+500;return false;}
        return last&&neutral;
    }
};
