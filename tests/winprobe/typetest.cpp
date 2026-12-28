// typetest - a window with one edit control, used to check typing through a Linux input method.
//
// usage: typetest.exe OUT.txt [edit|rich|old] [busy_ms]
//   OUT.txt   gets the text whenever it changes, and OUT.txt.log every keyboard/IME message. It is in UTF-8, or for
//             "old", a program without Unicode, the bytes that the program sees
//   busy_ms   how long the program is busy after each key, like a heavy app that redraws a lot
//
// x86_64-w64-mingw32-g++ -std=c++17 -O1 -municode -mwindows -static -o typetest.exe typetest.cpp -lgdi32 -limm32
#define NOMINMAX
#include <windows.h>
#include <imm.h>
#include <cstdio>
#include <string>

static WNDPROC old_proc;
static std::wstring out;
static FILE *logfile;
static int busy;
static bool old;

static std::string utf8(const std::wstring &s)
{
    std::string r(s.size() * 3 + 1, 0);
    r.resize(WideCharToMultiByte(CP_UTF8, 0, s.data(), (int)s.size(), &r[0], (int)r.size(), nullptr, nullptr));
    return r;
}

static void save(HWND edit)
{
    std::wstring text(GetWindowTextLengthW(edit) + 1, 0);
    text.resize(GetWindowTextW(edit, &text[0], (int)text.size()));
    std::string bytes = utf8(text);
    if (old)
    {
        bytes.assign(GetWindowTextLengthA(edit) + 1, 0);
        bytes.resize(GetWindowTextA(edit, &bytes[0], (int)bytes.size()));
    }
    FILE *f = _wfopen((out + L".tmp").c_str(), L"wb");
    fwrite(bytes.data(), 1, bytes.size(), f);
    fclose(f);
    MoveFileExW((out + L".tmp").c_str(), out.c_str(), MOVEFILE_REPLACE_EXISTING);
}

static LRESULT CALLBACK edit_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    const char *name = nullptr;
    switch (msg)
    {
    case WM_KEYDOWN: name = "KEYDOWN"; break;
    case WM_CHAR: name = "CHAR"; break;
    case WM_IME_STARTCOMPOSITION: name = "IME_START"; break;
    case WM_IME_COMPOSITION: name = (lp & GCS_RESULTSTR) ? "IME_RESULT" : "IME_COMP"; break;
    case WM_IME_ENDCOMPOSITION: name = "IME_END"; break;
    }
    if (name)
    {
        fprintf(logfile, "%6lu %-10s %04x %s\n", GetTickCount() % 1000000, name, (unsigned)wp,
                msg == WM_CHAR && wp > 32 ? utf8(std::wstring(1, (WCHAR)wp)).c_str() : "");
        fflush(logfile);
    }
    LRESULT ret = old ? CallWindowProcA(old_proc, hwnd, msg, wp, lp) : CallWindowProcW(old_proc, hwnd, msg, wp, lp);
    if (msg == WM_CHAR || msg == WM_IME_COMPOSITION || msg == WM_KEYDOWN)
    {
        if (busy && msg != WM_IME_COMPOSITION) Sleep(busy);
        save(hwnd);
    }
    return ret;
}

static LRESULT CALLBACK main_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    static HWND edit;
    switch (msg)
    {
    case WM_CREATE:
    {
        const WCHAR *cls = (const WCHAR *)((CREATESTRUCTW *)lp)->lpCreateParams;
        edit = CreateWindowExW(0, cls, L"", WS_CHILD | WS_VISIBLE | ES_MULTILINE | ES_AUTOVSCROLL | WS_VSCROLL, 0, 0, 600, 300,
                               hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);
        SendMessageW(edit, WM_SETFONT, (WPARAM)CreateFontW(-18, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 0, 0, old ? L".VnTime" : L"Tahoma"), TRUE);
        old_proc = (WNDPROC)(old ? SetWindowLongPtrA : SetWindowLongPtrW)(edit, GWLP_WNDPROC, (LONG_PTR)edit_proc);
        return 0;
    }
    case WM_SETFOCUS: SetFocus(edit); return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, WCHAR *, int)
{
    int argc;
    WCHAR **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    out = argc > 1 ? argv[1] : L"typetest.txt";
    bool rich = argc > 2 && !lstrcmpW(argv[2], L"rich");
    old = argc > 2 && !lstrcmpW(argv[2], L"old");
    busy = argc > 3 ? _wtoi(argv[3]) : 0;
    logfile = _wfopen((out + L".log").c_str(), L"w");
    if (rich) LoadLibraryW(L"riched20.dll");
    WNDCLASSW wc = { 0, main_proc, 0, 0, inst, nullptr, LoadCursorW(nullptr, IDC_ARROW), (HBRUSH)(COLOR_WINDOW + 1), nullptr, L"TypeTest" };
    RegisterClassW(&wc);
    HWND hwnd = CreateWindowW(L"TypeTest", L"typetest", WS_OVERLAPPEDWINDOW, 40, 40, 640, 360, nullptr, nullptr, inst,
                              (void *)(rich ? L"RichEdit20W" : L"EDIT"));
    ShowWindow(hwnd, SW_SHOW);
    SetForegroundWindow(hwnd);
    for (MSG m; (old ? GetMessageA : GetMessageW)(&m, nullptr, 0, 0) > 0;) { TranslateMessage(&m); (old ? DispatchMessageA : DispatchMessageW)(&m); }
    return 0;
}
