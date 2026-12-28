// fontcheck - shows the same multilingual text through every text path Windows programs use.
// Wine GUI starts it from "Text preview" so people can judge the result with their own eyes.
//
// x86_64-w64-mingw32-g++ -std=c++17 -Os -s -municode -mwindows -static -o fontcheck.exe fontcheck.cpp
//     -lgdi32 -lgdiplus -ld2d1 -ldwrite -lcomctl32 -lole32 -luuid
#define NOMINMAX
#include <windows.h>
#include <commctrl.h>
#include <richedit.h>
#include <objidl.h>
#include <gdiplus.h>
#include <d2d1.h>
#include <dwrite.h>
#include <string>

struct Row { const WCHAR *name, *text; };
static const Row rows[] = {
    { L"Tiếng Việt",  L"Nghiêng ngả, thưởng thức phở — Ữ Ợ Ẵ Ệ Ộ" },
    { L"한국어",       L"안녕하세요, 만나서 반갑습니다" },
    { L"日本語",       L"こんにちは、カタカナと漢字" },
    { L"简体中文",     L"你好，欢迎使用这个软件" },
    { L"繁體中文",     L"你好，歡迎使用這個軟體" },
    { L"Русский",    L"Здравствуйте, Їжак" },
    { L"ไทย",        L"สวัสดีครับ ยินดีต้อนรับ" },
    { L"العربية",    L"مرحبا بالعالم" },
    { L"Emoji",      L"😀 🤣 👍🏽 ❤️ 🔥 🎉 🇻🇳 👨‍👩‍👧 ✅ ⚠️" },
};
static const WCHAR SAMPLE[] = L"Tiếng Việt ẵ ữ ệ 한국어 日本語 简体 😀🇻🇳👍🏽";

static HFONT make_font(const WCHAR *face, int px, int weight = FW_NORMAL)
{
    return CreateFontW(-px, 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, face);
}

static ID2D1Factory *d2d;
static IDWriteFactory *dwrite;

static void draw_dwrite(HDC dc, const RECT &rc, const WCHAR *face, float px, const WCHAR *text)
{
    D2D1_RENDER_TARGET_PROPERTIES props = D2D1::RenderTargetProperties(D2D1_RENDER_TARGET_TYPE_DEFAULT,
        D2D1::PixelFormat(DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_IGNORE), 96, 96);
    ID2D1DCRenderTarget *rt = nullptr;
    IDWriteTextFormat *fmt = nullptr;
    ID2D1SolidColorBrush *brush = nullptr;

    if (!d2d || !dwrite || FAILED(d2d->CreateDCRenderTarget(&props, &rt))) return;
    dwrite->CreateTextFormat(face, nullptr, DWRITE_FONT_WEIGHT_NORMAL, DWRITE_FONT_STYLE_NORMAL,
                             DWRITE_FONT_STRETCH_NORMAL, px, L"vi-VN", &fmt);
    rt->BindDC(dc, &rc);
    rt->BeginDraw();
    rt->Clear(D2D1::ColorF(D2D1::ColorF::White));
    rt->CreateSolidColorBrush(D2D1::ColorF(D2D1::ColorF::Black), &brush);
    if (fmt && brush)
    {
        fmt->SetWordWrapping(DWRITE_WORD_WRAPPING_NO_WRAP);
        rt->DrawText(text, lstrlenW(text), fmt, D2D1::RectF(0, 0, float(rc.right - rc.left), float(rc.bottom - rc.top)),
                     brush, (D2D1_DRAW_TEXT_OPTIONS)4 /* ENABLE_COLOR_FONT */, DWRITE_MEASURING_MODE_NATURAL);
    }
    rt->EndDraw();
    if (brush) brush->Release();
    if (fmt) fmt->Release();
    rt->Release();
}

static void paint(HWND hwnd)
{
    static const WCHAR *const faces[] = { L"Tahoma", L"Segoe UI", L"Arial", L"Times New Roman", L"Calibri", L"Courier New" };
    PAINTSTRUCT ps;
    HDC dc = BeginPaint(hwnd, &ps);
    HFONT label = make_font(L"Segoe UI", 12), old = (HFONT)SelectObject(dc, label);
    int x = 470, y = 14;

    SetBkMode(dc, TRANSPARENT);
    auto heading = [&](const WCHAR *s) { SelectObject(dc, label); SetTextColor(dc, RGB(90, 90, 90)); TextOutW(dc, x, y, s, lstrlenW(s)); SetTextColor(dc, 0); y += 18; };

    heading(L"GDI: buttons, menus, classic programs");
    for (const WCHAR *face : faces)
    {
        HFONT f = make_font(face, 16);
        SelectObject(dc, f);
        std::wstring s = std::wstring(face) + L": " + SAMPLE;
        TextOutW(dc, x, y, s.c_str(), (int)s.size());
        SelectObject(dc, label);
        DeleteObject(f);
        y += 25;
    }
    y += 8;
    heading(L"GDI+: app .NET");
    {
        Gdiplus::Graphics g(dc);
        Gdiplus::Font f(L"Segoe UI", 16, Gdiplus::FontStyleRegular, Gdiplus::UnitPixel);
        Gdiplus::SolidBrush b(Gdiplus::Color(255, 0, 0, 0));
        g.DrawString(SAMPLE, -1, &f, Gdiplus::PointF((float)x - 3, (float)y), &b);
    }
    y += 34;
    heading(L"DirectWrite: modern programs, browsers");
    for (const WCHAR *face : { L"Segoe UI", L"Tahoma" })
    {
        RECT rc = { x, y, x + 500, y + 28 };
        draw_dwrite(dc, rc, face, 18, SAMPLE);
        y += 30;
    }
    y += 8;
    {
        WCHAR head[96];
        char bytes[64];
        wsprintfW(head, L"Old programs without Unicode (code page %u)", GetACP());
        heading(head);
        int n = WideCharToMultiByte(1258, 0, L"Ti\u00ea\u0301ng Vi\u00ea\u0323t", -1, bytes, sizeof(bytes), nullptr, nullptr) - 1;
        HFONT f = make_font(L"Tahoma", 16);
        SelectObject(dc, f);
        TextOutA(dc, x, y, bytes, n);
        SelectObject(dc, label);
        DeleteObject(f);
    }
    SelectObject(dc, old);
    DeleteObject(label);
    EndPaint(hwnd, &ps);
}

static LRESULT CALLBACK proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    static HFONT dialog, big;
    switch (msg)
    {
    case WM_CREATE:
    {
        HINSTANCE inst = GetModuleHandleW(nullptr);
        auto add = [&](const WCHAR *cls, const WCHAR *text, DWORD style, DWORD ex, int x, int y, int w, int h, HFONT f) {
            HWND c = CreateWindowExW(ex, cls, text, WS_CHILD | WS_VISIBLE | style, x, y, w, h, hwnd, nullptr, inst, nullptr);
            SendMessageW(c, WM_SETFONT, (WPARAM)f, TRUE);
            return c;
        };
        dialog = make_font(L"MS Shell Dlg", 13);
        big = make_font(L"Segoe UI", 16);

        HWND list = add(WC_LISTVIEWW, L"", LVS_REPORT | LVS_NOSORTHEADER, WS_EX_CLIENTEDGE, 12, 12, 440, 232, big);
        LVCOLUMNW col = { LVCF_TEXT | LVCF_WIDTH };
        col.pszText = (WCHAR *)L"Language"; col.cx = 110; ListView_InsertColumn(list, 0, &col);
        col.pszText = (WCHAR *)L"Sample 📝"; col.cx = 322; ListView_InsertColumn(list, 1, &col);
        for (int i = 0; i < (int)ARRAYSIZE(rows); i++)
        {
            LVITEMW it = { LVIF_TEXT, i };
            it.pszText = (WCHAR *)rows[i].name; ListView_InsertItem(list, &it);
            ListView_SetItemText(list, i, 1, (WCHAR *)rows[i].text);
        }
        add(L"STATIC", L"Nhãn hộp thoại: Bạn có chắc muốn xoá tệp này không? 🗑️", 0, 0, 12, 254, 440, 18, dialog);
        add(L"BUTTON", L"Đồng ý 👍", BS_DEFPUSHBUTTON, 0, 12, 278, 100, 28, dialog);
        add(L"BUTTON", L"Huỷ bỏ ❌", 0, 0, 120, 278, 100, 28, dialog);
        add(L"BUTTON", L"Ghi nhớ lựa chọn ⭐", BS_AUTOCHECKBOX, 0, 232, 282, 220, 20, dialog);
        std::wstring all;
        for (const Row &r : rows) all += std::wstring(r.text) + L"\r\n";
        add(L"EDIT", all.c_str(), ES_MULTILINE | WS_VSCROLL, WS_EX_CLIENTEDGE, 12, 318, 440, 112, dialog);
        LoadLibraryW(L"riched20.dll");
        add(L"RichEdit20W", all.c_str(), ES_MULTILINE | WS_VSCROLL, WS_EX_CLIENTEDGE, 12, 440, 440, 112, big);
        return 0;
    }
    case WM_PAINT: paint(hwnd); return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, WCHAR *, int show)
{
    Gdiplus::GdiplusStartupInput in;
    ULONG_PTR token;
    WNDCLASSW wc = { 0, proc, 0, 0, inst, nullptr, LoadCursorW(nullptr, IDC_ARROW), (HBRUSH)(COLOR_WINDOW + 1), nullptr, L"WineGuiFontCheck" };

    CoInitialize(nullptr);
    InitCommonControls();
    Gdiplus::GdiplusStartup(&token, &in, nullptr);
    D2D1CreateFactory(D2D1_FACTORY_TYPE_SINGLE_THREADED, &d2d);
    DWriteCreateFactory(DWRITE_FACTORY_TYPE_SHARED, __uuidof(IDWriteFactory), (IUnknown **)&dwrite);
    RegisterClassW(&wc);
    HWND hwnd = CreateWindowW(wc.lpszClassName, L"Text preview — Tiếng Việt 한국어 日本語 中文 😀", WS_OVERLAPPEDWINDOW & ~WS_THICKFRAME,
                              CW_USEDEFAULT, CW_USEDEFAULT, 1000, 604, nullptr, nullptr, inst, nullptr);
    ShowWindow(hwnd, show);
    for (MSG m; GetMessageW(&m, nullptr, 0, 0) > 0;) { TranslateMessage(&m); DispatchMessageW(&m); }
    return 0;
}
