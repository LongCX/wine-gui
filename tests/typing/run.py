#!/usr/bin/env python3
"""Type through fcitx5 into a Windows program under Wine, for real, and compare what arrives.

Every case gets a private X server, D-Bus, fcitx5 and window, so cases run side by side. The keys are
pressed with XTEST like a person would; the Windows program can be made slow on purpose, because
that is when letters get lost.

    tests/typing/run.py                 all cases, with the fix
    tests/typing/run.py --without-fix   the same cases on plain Wine, to see the bug
    tests/typing/run.py -k xwl          only cases whose name contains "xwl"

Needs: wine, xvfb, xdotool, openbox, x11-utils, dbus, fcitx5, gcc (with -m32), mingw-w64, and the input
methods under test: fcitx5-ngosen (https://github.com/ngosen/ngosen), fcitx5-unikey, fcitx5-hangul.
"""
import argparse, concurrent.futures as cf, os, re, shutil, subprocess, sys, tempfile, time, unicodedata as ud
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "fonts"))
import old_vietnamese
VIET = ("Tiếng Việt gõ bằng Ngó Sen trong phần mềm chạy rất mượt, không mất chữ nào nhé. "
        "Người dùng được thưởng thức những buổi chiều đẹp trời ở Đà Nẵng.")
KOREAN = "안녕하세요 반갑습니다 ", "dkssudgktpdy qksrkqtmqslek "

# name: input method, its mode, session type (x11 or xwl = X11 program on Wayland), control, ms busy per
# message, ms between keys, 32-bit program, composition shown inside the program; for programs from before Unicode the
# encoding that is set in the input method, how it is written, and the locale that decides on the code page of Windows
CASES = {
    "sen-x11-idle":        dict(session="x11", busy=0, delay=60),
    "sen-x11-busy":        dict(session="x11", busy=25, delay=60),
    "sen-xwl-busy":        dict(session="xwl", busy=25, delay=60),
    "sen-xwl-very-busy":   dict(session="xwl", busy=50, delay=80),
    "sen-xwl-fast":        dict(session="xwl", busy=0, delay=30),
    "sen-xwl-rich":        dict(session="xwl", busy=25, delay=60, control="rich"),
    "sen-x11-32bit":       dict(session="x11", busy=25, delay=60, bits=32),
    "old-tcvn3":           dict(control="old", busy=25, bits=32, charset="TCVN3 (ABC)", encode=old_vietnamese.tcvn3),
    "old-vni":             dict(control="old", busy=25, bits=32, charset="VNI Windows", encode=old_vietnamese.vni),
    "preedit-busy":        dict(mode="Preedit", busy=25, delay=60),
    "preedit-very-busy":   dict(mode="Preedit", busy=50, delay=80),
    "preedit-inline-busy": dict(mode="Preedit", busy=25, delay=60, inline=True),
    "unikey-busy":         dict(im="unikey", busy=25, delay=60),
    "unikey-inline-busy":  dict(im="unikey", busy=25, delay=60, inline=True),
    "hangul-busy":         dict(im="hangul", busy=25, delay=60, text=KOREAN),
    "hangul-inline-busy":  dict(im="hangul", busy=25, delay=60, text=KOREAN, inline=True),
}

TONES = {"\u0301": "s", "\u0300": "f", "\u0309": "r", "\u0303": "x", "\u0323": "j"}
SHAPES = {"a\u0306": "w", "a\u0302": "a", "e\u0302": "e", "o\u0302": "o", "o\u031b": "w", "u\u031b": "w"}


def telex(text):
    """The Telex keys for Vietnamese text, tone last, the way most people type."""
    def word(match):
        out = tone = ""
        for ch in match[0]:
            if ch in "đĐ":
                out += "dd" if ch == "đ" else "Dd"
                continue
            base, *marks = ud.normalize("NFD", ch)
            out += base
            for mark in marks:
                if mark in TONES:
                    tone = TONES[mark]
                else:
                    out += SHAPES[base.lower() + mark]
        return out.replace("uwow", "uow").replace("Uwow", "Uow") + tone
    return re.sub(r"[^\W\d_]+", word, text)


def build(tmp):
    """The fix and the test program, for both word sizes. Returns the LD_PRELOAD value."""
    for bits, arch, mingw, flags in ((64, "x86_64-linux-gnu", "x86_64", []), (32, "i386-linux-gnu", "i686", ["-m32"])):
        lib = tmp / "lib" / arch
        lib.mkdir(parents=True)
        subprocess.run(["gcc", *flags, "-O2", "-Wall", "-shared", "-fPIC", "-pthread", "-o", lib / "libwinegui-ime.so", ROOT / "ime/winegui-ime.c"], check=True)
        subprocess.run([f"{mingw}-w64-mingw32-g++", "-std=c++17", "-O1", "-municode", "-mwindows", "-static", "-o", tmp / f"typetest{bits}.exe",
                        ROOT / "tests/winprobe/typetest.cpp", "-lgdi32", "-limm32"], check=True, stderr=subprocess.DEVNULL)
    return f"{tmp}/$LIB/libwinegui-ime.so"


def wait_for(check, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if result := check():
            return result
        time.sleep(0.1)


def run_case(number, name, case, tmp, prefix, preload):
    opt = dict(im="ngosen", mode="Sen", session="x11", control="edit", busy=0, delay=60, bits=64, text=(VIET, None), inline=False, charset="Unicode", encode=None) | case
    expected, keys = opt["text"]
    keys = keys or telex(expected)
    home, display = tmp / name, f":{number}"
    conf = home / ".config/fcitx5/conf"
    conf.mkdir(parents=True)
    (home / "run").mkdir(mode=0o700)
    (conf.parent / "profile").write_text(
        f"[Groups/0]\nName=Default\nDefault Layout=us\nDefaultIM={opt['im']}\n\n[Groups/0/Items/0]\nName=keyboard-us\nLayout=\n\n"
        f"[Groups/0/Items/1]\nName={opt['im']}\nLayout=\n\n[GroupOrder]\n0=Default\n")
    (conf.parent / "config").write_text("[Behavior]\nActiveByDefault=True\n")
    (conf / "ngosen.conf").write_text(f"Mode={opt['mode']}\nOutputCharset={opt['charset']}\n")
    (conf / "xim.conf").write_text(f"UseOnTheSpot={opt['inline']}\n")
    own_prefix = home / "prefix"
    subprocess.run(["cp", "-a", "--reflink=auto", prefix, own_prefix], check=True)

    env = dict(PATH="/usr/bin:/bin", HOME=str(home), DISPLAY=display, LANG="vi_VN.UTF-8", LC_ALL="vi_VN.UTF-8",
               XDG_RUNTIME_DIR=str(home / "run"), XMODIFIERS="@im=fcitx")
    wine_env = env | dict(WINEPREFIX=str(own_prefix), WINEDEBUG="-all", WINEDLLOVERRIDES="mscoree,mshtml=;winemenubuilder.exe=d")
    if preload:
        wine_env["LD_PRELOAD"] = preload
    if opt["encode"]:       # as winegui/wine.py does it for the language "old"
        del wine_env["LC_ALL"]
        wine_env["LC_CTYPE"] = wine_env["LC_MESSAGES"] = opt.get("locale", "en_US.UTF-8")
        expected = opt["encode"](expected).decode("cp1252")
    procs = []

    def spawn(cmd, env, **kw):
        procs.append(subprocess.Popen(cmd, env=env, stderr=subprocess.DEVNULL, **({"stdout": subprocess.DEVNULL} | kw)))
        return procs[-1]

    def ask(*cmd):
        return subprocess.run(cmd, env=env, capture_output=True, text=True).stdout.strip()

    try:
        spawn(["Xvfb", display, "-screen", "0", "1024x700x24"], env)
        wait_for(lambda: ask("xdpyinfo"))
        bus = spawn(["dbus-daemon", "--session", "--nofork", "--print-address=1"], env, stdout=subprocess.PIPE, text=True)
        fcitx_env = env | dict(DBUS_SESSION_BUS_ADDRESS=bus.stdout.readline().strip())
        if opt["session"] == "xwl":
            fcitx_env["WAYLAND_DISPLAY"] = "wayland-none"
        spawn(["openbox"], env)
        wait_for(lambda: "window id" in ask("xprop", "-root", "_NET_SUPPORTING_WM_CHECK"))
        for _ in range(5):  # started this close to the X server, fcitx5 now and then misses it
            fcitx = spawn(["fcitx5"], fcitx_env)
            if wait_for(lambda: "fcitx" in ask("xprop", "-root", "XIM_SERVERS"), 5):
                break
            fcitx.terminate()
            fcitx.wait()
        else:
            return name, None, "fcitx5 did not start", 0

        out = home / "out.txt"
        spawn(["wine", tmp / f"typetest{opt['bits']}.exe", "Z:" + str(out).replace("/", "\\"), opt["control"], str(opt["busy"])], wine_env)
        window = wait_for(lambda: ask("xdotool", "search", "--onlyvisible", "--name", "^typetest$"), 40)
        if not window:
            return name, None, "the test program did not show", 0
        time.sleep(1)
        window = window.split()[-1]

        def focused():      # Ngó Sen sends Backspace to the window that has the focus
            ask("xdotool", "windowactivate", window)
            time.sleep(0.5)
            return ask("xdotool", "getwindowfocus") == window

        if not wait_for(focused, 30):
            return name, None, "the window did not get the focus", 0
        time.sleep(0.5)
        ask("xdotool", "type", "--delay", str(opt["delay"]), keys)
        typed_at = changed_at = time.time()
        got = None
        while time.time() < changed_at + 3:
            time.sleep(0.02)
            now = out.read_bytes() if out.exists() else b""
            if now != got:
                got, changed_at = now, time.time()
        got = got.decode("cp1252", "replace") if opt["encode"] else ud.normalize("NFC", got.decode("utf8", "replace"))
        words, typed = expected.split(), got.split()
        return name, sum(i >= len(typed) or typed[i] != w for i, w in enumerate(words)) + (got != expected and typed == words), got, changed_at - typed_at
    finally:
        subprocess.run(["wineserver", "-k"], env=wine_env, stderr=subprocess.DEVNULL)
        for p in reversed(procs):
            p.terminate()
        for p in procs:
            p.wait()
        shutil.rmtree(own_prefix, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--without-fix", action="store_true")
    parser.add_argument("-k", default="", help="only cases whose name contains this")
    parser.add_argument("-j", type=int, default=max(1, (os.cpu_count() or 2) - 1), help="cases at a time")
    parser.add_argument("--prefix", help="a ready Wine environment to copy (default: make a new one)")
    parser.add_argument("--display", type=int, default=90, help="first X display number")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="winegui-typing-") as tmp:
        tmp = Path(tmp)
        preload = build(tmp)
        prefix = args.prefix
        if not prefix:
            prefix = tmp / "prefix"
            subprocess.run(["xvfb-run", "-a", "wineboot", "-i"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env=dict(PATH="/usr/bin:/bin", HOME=str(tmp), WINEPREFIX=str(prefix), WINEDEBUG="-all", WINEDLLOVERRIDES="mscoree,mshtml="))
        failed = 0
        with cf.ThreadPoolExecutor(args.j) as pool:
            jobs = [pool.submit(run_case, args.display + i, name, case, tmp, prefix, None if args.without_fix else preload)
                    for i, (name, case) in enumerate(CASES.items()) if args.k in name]
            for job in cf.as_completed(jobs):
                name, wrong, got, lag = job.result()
                failed += wrong != 0
                print(f"{'ok  ' if wrong == 0 else 'FAIL'} {name:20s} last letter after {lag:4.1f} s", "" if wrong == 0 else f" {wrong} wrong words: {got!r}", flush=True)
    sys.exit(failed > 0)


if __name__ == "__main__":
    main()
