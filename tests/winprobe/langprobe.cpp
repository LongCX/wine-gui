// langprobe.exe - measures which characters a Windows program would show as "tofu" (missing boxes)
// for every text API that real applications use:
//   GDI     TextOutW                      (classic Win32 / VB6 / Delphi programs)
//   EDIT    Uniscribe ScriptString*       (text boxes, what EDIT controls use)
//   GDIP    GDI+ DrawString               (.NET WinForms, older game launchers)
//   DWRITE  DirectWrite text layout       (modern apps, Chromium/Electron, Qt)
// Output: one line per face with "missing/total" for each language, machine readable with --csv.
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <usp10.h>
#include <stdio.h>
#include <string>
#include <vector>
#include <set>
#include <algorithm>
using std::min; using std::max;
#include <gdiplus.h>
#include <dwrite_2.h>

struct Lang { const char *name; const WCHAR *text; };
static const Lang LANGS[] = {
 {"vi", L"ÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚÝàáâãèéêìíòóôõùúýĂăĐđĨĩŨũƠơƯưẠạẢảẤấẦầẨẩẪẫẬậẮắẰằẲẳẴẵẶặẸẹẺẻẼẽẾếỀềỂểỄễỆệỈỉỊịỌọỎỏỐốỒồỔổỖỗỘộỚớỜờỞởỠỡỢợỤụỦủỨứỪừỬửỮữỰựỲỳỴỵỶỷỸỹ₫"},
 {"ko", L"가각간갈감강개거건걸검게겨결경계고공과관교구국군권그글금기길김나남내너년노누는니다단달당대더데도독동되두등때라란람래러런레려력로록론루류리린마만말맑맛매먼메며면명모목몸무문물미민바박반받발밝방배번벌법변별병보복본봄부북분불비빛사산살삼상새생서석선설성세소속손수순술숨쉬스습시식신실심싸아안않알앞애야약양어언얼없에여역연열영예오온올와완왕외요용우운원월위유으은을음응의이인일임입있자작잔잘장재저적전절점정제조족종주중즉지직진질집차참창책처천철첫청체초최추출충치카코크키타태터테토통투트특파판편평포표품풍프피필하학한할함합항해행향허험현형호혹화확환활황회획횟후훈휴흐흑희힘"},
 {"ja", L"あいうえおかがきぎくぐけげこごさざしじすずせぜそぞただちぢつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもやゆよらりるれろわをんアイウエオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモヤユヨラリルレロワヲンー日本語漢字仮名東京大阪京都学校電車駅戦闘開始設定保存終了画面音声言語選択峠込働畑栃榊「」。、・"},
 {"zh_CN", L"简体中文软件安装设置语言选择开始结束游戏战斗保存读取窗口声音图像网络连接错误警告确定取消帮助关于文件编辑查看工具们这国说对时会过发现学习东车马鸟鱼龙门问间闻头买卖书画"},
 {"zh_TW", L"繁體中文軟體安裝設定語言選擇開始結束遊戲戰鬥儲存讀取視窗聲音圖像網路連線錯誤警告確定取消幫助關於檔案編輯檢視工具們這國說對時會過發現學習東車馬鳥魚龍門問間聞頭買賣書畫"},
 {"other", L"РусскийЯзыкЇїЄєΕλληνικάΩωαβγไทยภาษาעבריתالعربيةéñçßøåæœŁłŠšŽžČčŘř€£¥©®™…–—“”‘’•"},
 {"symbol", L"☺☹♥♦♣♠★☆☀☁☂☎☑✓✔✗✘✂✈✉✌✍❤➜←↑→↓⇒⇔∞≠≤≥√∑■□▲▼●○◆◇♪♫⚠⚡⚙⭐✨❌❓❗"},
 {"emoji", L"😀😁😂😃😄😅😆😇😉😊😋😌😍😎😏😐😒😓😔😖😘😚😜😝😞😠😡😢😣😤😥😨😩😪😫😭😰😱😲😳😴😵😷🙂🙃🙄🙏🤔🤗🤣🥰🥳👋👌👍👎👏👪💀💔💕💖💙💚💛💜💡💢💤💥💪💬💯🎁🎂🎄🎉🎮🎵🏆🏠🐱🐶🐷🌈🌍🌙🌞🌸🌹🍀🍉🍎🍔🍕🍺🔑🔒🔔🔥🚀🚗🧡🧧🧨"},
};
static const int NL = ARRAYSIZE(LANGS);
static const WCHAR *DEFAULT_FACES[] = {L"Tahoma",L"MS Shell Dlg",L"MS Shell Dlg 2",L"Segoe UI",L"Microsoft Sans Serif",L"MS Sans Serif",L"Arial",L"Times New Roman",L"Verdana",L"Calibri",L"Courier New",L"Consolas",
 L"MS Gothic",L"MS UI Gothic",L"Meiryo",L"Yu Gothic UI",L"SimSun",L"Microsoft YaHei",L"Malgun Gothic",L"Gulim",L"Microsoft JhengHei",L"PMingLiU",L"Segoe UI Emoji",L"Segoe UI Symbol"};

static std::vector<std::wstring> split(const WCHAR *s){ std::vector<std::wstring> v; while(*s){ int n=IS_HIGH_SURROGATE(s[0])&&IS_LOW_SURROGATE(s[1])?2:1; v.push_back(std::wstring(s,n)); s+=n; } return v; }

enum { SZ = 56 };
struct Canvas { HDC dc; HBITMAP bmp; DWORD *px;
  Canvas(){ dc=CreateCompatibleDC(0); BITMAPINFO bi={{sizeof(BITMAPINFOHEADER),SZ*2,-SZ,1,32,BI_RGB}}; bmp=CreateDIBSection(dc,&bi,0,(void**)&px,0,0); SelectObject(dc,bmp); SetBkMode(dc,TRANSPARENT); SetTextColor(dc,0); }
  void clear(){ GdiFlush(); memset(px,0xff,SZ*2*SZ*4); }
  bool blank(){ GdiFlush(); for(int i=0;i<SZ*2*SZ;i++) if((px[i]&0xffffff)!=0xffffff) return false; return true; }
  std::string hash(){ GdiFlush(); return std::string((char*)px,SZ*2*SZ*4); } };

typedef void (*DrawFn)(Canvas&,const WCHAR*,int,const std::wstring&);
static void draw_gdi(Canvas&c,const WCHAR*face,int px,const std::wstring&s){ HFONT f=CreateFontW(-px,0,0,0,400,0,0,0,DEFAULT_CHARSET,0,0,ANTIALIASED_QUALITY,0,face); HGDIOBJ o=SelectObject(c.dc,f); TextOutW(c.dc,4,4,s.c_str(),(int)s.size()); SelectObject(c.dc,o); DeleteObject(f); }
static void draw_usp(Canvas&c,const WCHAR*face,int px,const std::wstring&s){ HFONT f=CreateFontW(-px,0,0,0,400,0,0,0,DEFAULT_CHARSET,0,0,ANTIALIASED_QUALITY,0,face); HGDIOBJ o=SelectObject(c.dc,f); SCRIPT_STRING_ANALYSIS a=0;
  if(ScriptStringAnalyse(c.dc,s.c_str(),(int)s.size(),(int)s.size()*2+16,-1,SSA_LINK|SSA_FALLBACK|SSA_GLYPHS,0,0,0,0,0,0,&a)==S_OK){ ScriptStringOut(a,4,4,0,0,0,0,FALSE); ScriptStringFree(&a);} SelectObject(c.dc,o); DeleteObject(f); }
static void draw_gdip(Canvas&c,const WCHAR*face,int px,const std::wstring&s){ Gdiplus::Graphics g(c.dc); g.SetTextRenderingHint(Gdiplus::TextRenderingHintAntiAlias); Gdiplus::FontFamily ff(face); Gdiplus::SolidBrush b(Gdiplus::Color(255,0,0,0));
  if(ff.GetLastStatus()!=Gdiplus::Ok) return; Gdiplus::Font f(&ff,(Gdiplus::REAL)px,Gdiplus::FontStyleRegular,Gdiplus::UnitPixel); g.DrawString(s.c_str(),(int)s.size(),&f,Gdiplus::PointF(4,4),&b); }

// A character counts as missing when it draws nothing, or draws exactly what a never-assigned code point draws.
static int missing_pixels(Canvas&c,DrawFn fn,const WCHAR*face,const std::vector<std::wstring>&chars,std::wstring*bad){
  static const WCHAR *never[]={L"\x0378",L"\xFFFE",L"\xD83F\xDFFE",L"\xDBBF\xDFFE",L"\xE0F0",L"\xD83D"};
  std::set<std::string> tofu; for(auto n:never){ c.clear(); fn(c,face,28,n); tofu.insert(c.hash()); }
  int m=0; for(auto&s:chars){ c.clear(); fn(c,face,28,s); if(c.blank()||tofu.count(c.hash())){ m++; if(bad&&bad->size()<24) *bad+=s; } } return m; }

struct Sink : IDWriteTextRenderer { bool zero=false, any=false, colour=false; IDWriteFactory2*f2=nullptr;
  HRESULT STDMETHODCALLTYPE QueryInterface(REFIID,void**p){*p=this;return S_OK;} ULONG STDMETHODCALLTYPE AddRef(){return 2;} ULONG STDMETHODCALLTYPE Release(){return 1;}
  HRESULT STDMETHODCALLTYPE IsPixelSnappingDisabled(void*,BOOL*b){*b=FALSE;return S_OK;} HRESULT STDMETHODCALLTYPE GetCurrentTransform(void*,DWRITE_MATRIX*m){*m={1,0,0,1,0,0};return S_OK;} HRESULT STDMETHODCALLTYPE GetPixelsPerDip(void*,FLOAT*p){*p=1;return S_OK;}
  HRESULT STDMETHODCALLTYPE DrawGlyphRun(void*,FLOAT x,FLOAT y,DWRITE_MEASURING_MODE mm,const DWRITE_GLYPH_RUN*r,const DWRITE_GLYPH_RUN_DESCRIPTION*d,IUnknown*){ for(UINT i=0;i<r->glyphCount;i++){ any=true; if(!r->glyphIndices[i]) zero=true; }
    if(f2){ IDWriteColorGlyphRunEnumerator*e=nullptr; if(f2->TranslateColorGlyphRun(x,y,r,d,mm,nullptr,0,&e)==S_OK&&e){ colour=true; e->Release(); } } return S_OK; }
  HRESULT STDMETHODCALLTYPE DrawUnderline(void*,FLOAT,FLOAT,const DWRITE_UNDERLINE*,IUnknown*){return S_OK;} HRESULT STDMETHODCALLTYPE DrawStrikethrough(void*,FLOAT,FLOAT,const DWRITE_STRIKETHROUGH*,IUnknown*){return S_OK;} HRESULT STDMETHODCALLTYPE DrawInlineObject(void*,FLOAT,FLOAT,IDWriteInlineObject*,BOOL,BOOL,IUnknown*){return S_OK;} };

int wmain(int argc,WCHAR**argv){
  bool csv=false,verbose=false; const WCHAR*only=nullptr; std::vector<const WCHAR*> faces; for(int i=1;i<argc;i++){ if(!lstrcmpW(argv[i],L"--csv")) csv=true; else if(!lstrcmpW(argv[i],L"-v")) verbose=true; else if(!lstrcmpW(argv[i],L"--only")&&i+1<argc) only=argv[++i]; else faces.push_back(argv[i]); }
  if(faces.empty()) faces.assign(DEFAULT_FACES,DEFAULT_FACES+ARRAYSIZE(DEFAULT_FACES));
  SetConsoleOutputCP(CP_UTF8); setvbuf(stdout,nullptr,_IOFBF,1<<16);
  ULONG_PTR tok; Gdiplus::GdiplusStartupInput in; Gdiplus::GdiplusStartup(&tok,&in,nullptr);
  IDWriteFactory*dw=nullptr; IDWriteFactory2*dw2=nullptr; IDWriteFontCollection*coll=nullptr; DWriteCreateFactory(DWRITE_FACTORY_TYPE_SHARED,__uuidof(IDWriteFactory),(IUnknown**)&dw); if(dw){ dw->QueryInterface(__uuidof(IDWriteFactory2),(void**)&dw2); dw->GetSystemFontCollection(&coll); }
  printf("ACP=%u\n",GetACP()); if(csv) printf("api,face,family_exists,lang,missing,total,colour\n");
  std::vector<std::vector<std::wstring>> chars; for(auto&l:LANGS) chars.push_back(split(l.text));
  Canvas c; struct { const char*n; DrawFn f; } paths[]={{"GDI",draw_gdi},{"EDIT",draw_usp},{"GDIP",draw_gdip}};
  for(auto&p:paths){ WCHAR pn[16]; MultiByteToWideChar(CP_ACP,0,p.n,-1,pn,16); if(only&&lstrcmpW(only,pn)) continue; if(!csv){ printf("\n%-7s%-24s",p.n,"face"); for(auto&l:LANGS) printf("%10s",l.name); printf("\n"); }
    for(auto face:faces){ bool ok=true; if(p.f==draw_gdip){ Gdiplus::FontFamily ff(face); ok=ff.GetLastStatus()==Gdiplus::Ok; }
      if(!csv) printf("       %-24ls",face); for(int l=0;l<NL;l++){ std::wstring bad; int m=ok?missing_pixels(c,p.f,face,chars[l],verbose?&bad:nullptr):-1;
        if(csv) printf("%s,%ls,%d,%s,%d,%d,0\n",p.n,face,ok,LANGS[l].name,m,(int)chars[l].size()); else if(!ok) printf("%10s","no-font"); else printf("%6d/%-3d",m,(int)chars[l].size()); if(verbose&&bad.size()){ char u[256]; WideCharToMultiByte(CP_UTF8,0,bad.c_str(),-1,u,256,0,0); printf("[%s]",u);} }
      if(!csv) printf("\n"); fflush(stdout); } }
  if(dw&&(!only||!lstrcmpW(only,L"DWRITE"))){ if(!csv){ printf("\n%-7s%-24s","DWRITE","face"); for(auto&l:LANGS) printf("%10s",l.name); printf("   emoji-colour\n"); }
    for(auto face:faces){ UINT32 ix; BOOL ex=FALSE; coll->FindFamilyName(face,&ix,&ex); IDWriteTextFormat*tf=nullptr; dw->CreateTextFormat(face,nullptr,DWRITE_FONT_WEIGHT_NORMAL,DWRITE_FONT_STYLE_NORMAL,DWRITE_FONT_STRETCH_NORMAL,28,L"en-us",&tf);
      if(!csv) printf("%c      %-24ls",ex?' ':'!',face); int col=0; for(int l=0;l<NL;l++){ int m=0,k=0; for(auto&s:chars[l]){ IDWriteTextLayout*tl=nullptr; dw->CreateTextLayout(s.c_str(),(UINT32)s.size(),tf,500,100,&tl); Sink sk; sk.f2=dw2; tl->Draw(nullptr,&sk,0,0); if(sk.zero||!sk.any) m++; if(sk.colour) k++; tl->Release(); }
        if(!strcmp(LANGS[l].name,"emoji")) col=k; if(csv) printf("DWRITE,%ls,%d,%s,%d,%d,%d\n",face,ex,LANGS[l].name,m,(int)chars[l].size(),k); else printf("%6d/%-3d",m,(int)chars[l].size()); }
      if(!csv) printf("   %d\n",col); fflush(stdout); if(tf) tf->Release(); } }
  else if(!dw) printf("DWRITE unavailable\n");
  fflush(stdout); return 0; }
