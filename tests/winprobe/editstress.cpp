// editstress.exe FACE [rounds] - puts ordinary text into a real EDIT control over and over.
// Exit code 0 = survived. Used to show that a font choice alone can crash programs under Wine.
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
int wmain(int c,WCHAR**v){
  const WCHAR*face=c>1?v[1]:L"Arial"; int rounds=c>2?_wtoi(v[2]):300;
  HWND w=CreateWindowW(L"EDIT",L"",WS_POPUP|WS_VISIBLE|ES_MULTILINE|ES_AUTOVSCROLL,10,10,500,300,0,0,GetModuleHandleW(0),0);
  HFONT f=CreateFontW(-15,0,0,0,400,0,0,0,DEFAULT_CHARSET,0,0,0,0,face); SendMessageW(w,WM_SETFONT,(WPARAM)f,TRUE);
  static const WCHAR *lines[]={L"The quick brown fox jumps over the lazy dog 0123456789.",L"Tiếng Việt: Đường lối, cộng hòa, nghĩa, ẩm ướt, kỹ thuật.",L"Быстрая коричневая лиса прыгает через ленивую собаку.",L"fi fl ffi ffl AV To WA — “quotes” …",L"Ελληνικά κείμενο, naïve café, Łódź, Žluťoučký kůň."};
  for(int i=0;i<rounds;i++){ WCHAR t[600]; wsprintfW(t,L"%d %s\r\n%s\r\n%s",i,lines[i%5],lines[(i+1)%5],lines[(i+2)%5]); SetWindowTextW(w,t); for(const WCHAR*p=lines[i%5];*p;p++) SendMessageW(w,WM_CHAR,*p,1); RedrawWindow(w,0,0,RDW_INVALIDATE|RDW_UPDATENOW); MSG m; while(PeekMessageW(&m,0,0,0,PM_REMOVE)){TranslateMessage(&m);DispatchMessageW(&m);} if(i%20==0){ printf("%d ",i); fflush(stdout);} }
  printf("\nSURVIVED %d rounds with %ls\n",rounds,face); return 0; }
