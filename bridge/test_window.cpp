// Dedicated child process for the Wine integration test. Never opens user data.
#define UNICODE
#include <windows.h>
struct Counts {int alt=0,close=0,down=0,up=0,click=0;};
Counts counts[2];
HWND handles[2];
LRESULT CALLBACK handler(HWND h,UINT m,WPARAM w,LPARAM l){
    auto& n=counts[h==handles[1]];
    if(m==WM_SYSKEYDOWN&&w==VK_F4&&(l&(1u<<29)))n.alt++;
    if(m==WM_KEYDOWN&&w=='E')n.down++;
    if(m==WM_KEYUP&&w=='E')n.up++;
    if(m==WM_LBUTTONDOWN)n.click++;
    if(m==WM_CLOSE){n.close++;return 0;}
    if(m==WM_APP+100)return n.close+100*n.alt+10000*n.down+1000000*n.up+100000000*n.click;
    if(m==WM_APP+101){PostQuitMessage(0);return 0;}
    return DefWindowProc(h,m,w,l);
}
int main(){
    WNDCLASS wc{};wc.lpfnWndProc=handler;wc.hInstance=GetModuleHandle(nullptr);wc.lpszClassName=L"NovaDummy";
    RegisterClass(&wc);
    for(int i=0;i<2;i++)
        handles[i]=CreateWindow(wc.lpszClassName,i?L"Second":L"First",
            WS_VISIBLE|WS_OVERLAPPEDWINDOW,30+400*i,60,360,320,nullptr,nullptr,wc.hInstance,nullptr);
    MSG m;
    while(GetMessage(&m,nullptr,0,0)>0){TranslateMessage(&m);DispatchMessage(&m);}
}
