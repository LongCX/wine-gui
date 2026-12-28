"""Finding Wine and starting things with it."""
import functools
import locale
import os
import re
import shutil
import subprocess
from pathlib import Path

from . import paths

LANGUAGES = {       # what programs without Unicode support should assume
    "auto": None,
    "vi": "vi_VN.UTF-8",
    "old": None,    # Vietnamese programs from before Unicode, see environment()
    "en": "en_US.UTF-8",
    "ja": "ja_JP.UTF-8",
    "ko": "ko_KR.UTF-8",
    "zh_CN": "zh_CN.UTF-8",
    "zh_TW": "zh_TW.UTF-8",
}
# What Wine keeps running besides the programs, for some seconds after the last one was closed, too
SERVICES = {"services.exe", "winedevice.exe", "plugplay.exe", "svchost.exe", "rpcss.exe", "explorer.exe", "conhost.exe", "tabtip.exe",
            "wineboot.exe", "mscorsvw.exe", "presentationfontcache.exe"}
PROC = Path("/proc")
SEARCH = ("/opt/wine-stable/bin", "/opt/wine-staging/bin", "/opt/wine-devel/bin")


@functools.lru_cache
def binary():
    """Path of the wine command, or None."""
    found = shutil.which("wine")
    if not found:
        found = next((p for d in SEARCH if (p := shutil.which("wine", path=d))), None)
    return found


@functools.lru_cache
def _version_text():
    if not binary():
        return ""
    env = {k: v for k, v in os.environ.items() if k != "LD_PRELOAD"}
    return subprocess.run([binary(), "--version"], capture_output=True, text=True, env=env).stdout


@functools.lru_cache
def version():
    """(11, 0) for "wine-11.0", or None without Wine."""
    m = re.match(r"wine-(\d+)\.(\d+)", _version_text())
    return (int(m[1]), int(m[2])) if m else None


def forget():
    """After Wine was installed or upgraded."""
    for cached in (binary, _version_text, version, patched_dlls):
        cached.cache_clear()


def library_folder(arch):
    """Where this Wine keeps its Windows libraries for "x86_64" or "i386", or None."""
    if not binary():
        return None
    base = Path(binary()).resolve().parent.parent
    for folder in (base / "lib/wine", base / "lib64/wine", Path(f"/usr/lib/{arch}-linux-gnu/wine"), Path("/usr/lib/x86_64-linux-gnu/wine"), Path("/usr/lib/wine")):
        if (folder / f"{arch}-windows").is_dir():
            return folder / f"{arch}-windows"
    return None


def best_version():
    """The newest Wine that we have text DLLs for."""
    return max(tuple(map(int, f.name.removeprefix("wine-").split("."))) for f in paths.DLLS.glob("wine-*"))


@functools.lru_cache
def patched_dlls():
    """Folder with the text DLLs built for exactly this Wine, or None."""
    if not version() or "staging" in _version_text().lower():       # Staging changes the parts they talk to
        return None
    folder = paths.DLLS / "wine-{}.{}".format(*version())
    return folder if folder.is_dir() else None


def has_locale(name):
    try:
        locale.newlocale(locale.LC_CTYPE, name)
        return True
    except (AttributeError, locale.Error):
        pass
    old = locale.setlocale(locale.LC_CTYPE)
    try:
        locale.setlocale(locale.LC_CTYPE, name)
        return True
    except locale.Error:
        return False
    finally:
        locale.setlocale(locale.LC_CTYPE, old)


def locale_dir():
    return paths.user_data() / "locale"


def _build_locale(name):
    target = locale_dir() / name
    if not target.is_dir():
        locale_dir().mkdir(parents=True, exist_ok=True)
        subprocess.run(["localedef", "--no-archive", "-i", name.split(".")[0], "-f", "UTF-8", str(target)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _provide_locales(env):
    """Make every locale in these variables usable, without root when the system lacks one."""
    names = {v for k, v in env.items() if (k == "LANG" or k.startswith("LC_")) and v not in ("", "C", "POSIX", "C.UTF-8", "C.utf8")}
    if all(has_locale(name) for name in names):
        return
    for name in names:              # glibc no longer looks into the system's archive once LOCPATH is set
        _build_locale(name)
    env["LOCPATH"] = f"{locale_dir()}:/usr/lib/locale"


def input_method():
    """XMODIFIERS for the running input method when the desktop did not set it (GNOME on Wayland)."""
    if os.environ.get("XMODIFIERS"):
        return os.environ["XMODIFIERS"]
    for process, name in (("fcitx5", "fcitx"), ("fcitx", "fcitx"), ("ibus-daemon", "ibus")):
        if subprocess.run(["pgrep", "-x", "-u", str(os.getuid()), process], stdout=subprocess.DEVNULL).returncode == 0:
            return f"@im={name}"
    return None


def environment(prefix, language="auto", extra=None):
    """The environment variables for a program in this prefix."""
    env = dict(os.environ)
    for name in ("WINEDLLOVERRIDES", "WINEARCH", "WINEDEBUG", "LD_PRELOAD"):
        env.pop(name, None)
    env["WINEPREFIX"] = str(prefix)
    env["WINEDEBUG"] = "-all"
    if binary():
        env["PATH"] = f"{Path(loader()).parent}:{env.get('PATH', '/usr/bin:/bin')}"

    env["WINEDLLOVERRIDES"] = "winemenubuilder.exe=d"   # also off in the registry, but that is written after the first start

    # The code page of old programs follows LC_CTYPE. "auto" leaves number and date formats alone. Programs for .VnTime
    # and VNI-Times put Vietnamese letters in the places of Western ones, so they need a Western Windows; what is typed
    # goes through the code page that belongs to LC_MESSAGES. environment.settings() keeps the formats for them.
    name = LANGUAGES.get(language)
    if name:
        env["LC_ALL"] = env["LANG"] = name
    else:
        if env.get("LC_ALL"):
            env["LANG"] = env["LC_ALL"]
        env.pop("LC_ALL", None)
        env["LC_CTYPE"] = LANGUAGES["vi"]
        if language == "old":
            env["LC_CTYPE"] = env["LC_MESSAGES"] = LANGUAGES["en"]
    _provide_locales(env)

    if modifiers := input_method():
        env["XMODIFIERS"] = modifiers
        if library := paths.ime_library():
            env["LD_PRELOAD"] = library
    env.update(extra or {})
    return env


def loader():
    """The wine command to start programs with; binary() is the one that is installed."""
    from . import runtime
    return runtime.loader()


def server():
    return str(Path(loader()).parent / "wineserver")


def run(prefix, *args, language="auto", extra=None, **kwargs):
    """Run `wine args` and wait for it."""
    return subprocess.run([loader(), *map(str, args)], env=environment(prefix, language, extra), **kwargs)


def wait_until_idle(prefix):
    subprocess.run([server(), "-w"], env=environment(prefix))


def stop(prefix):
    """Close every program in this prefix."""
    subprocess.run([server(), "-k"], env=environment(prefix), stderr=subprocess.DEVNULL)


def open_programs(prefix):
    """The Windows programs that run in this environment, without Wine's own services."""
    ours, found = f"WINEPREFIX={prefix}".encode(), []
    for process in PROC.glob("[0-9]*"):
        try:
            if ours in (process / "environ").read_bytes().split(b"\0"):
                path = (process / "cmdline").read_bytes().split(b"\0")[0].decode(errors="replace")
                if "\\" in path or path.lower().endswith(".exe"):
                    found.append(path.rsplit("\\", 1)[-1])
        except OSError:                         # it has ended, or belongs to someone else
            continue
    return [name for name in found if name.lower() not in SERVICES]


def system_folder(prefix, bits):
    """Where the 32-bit or 64-bit libraries of Windows are. To a 32-bit program its own folder is called system32, too."""
    windows = Path(prefix) / "drive_c/windows"
    return windows / ("syswow64" if bits == 32 and (windows / "syswow64").is_dir() else "system32")


def register(prefix, bits, *libraries, options=(), **kwargs):
    """Let libraries write themselves into the registry, as installers do with .ocx files. Returns 0 if all of them did."""
    tool = f"C:\\windows\\{system_folder(prefix, bits).name}\\regsvr32.exe"
    code = run(prefix, tool, *options, "/s", *libraries, **kwargs).returncode
    wait_until_idle(prefix)
    return code


def windows_path(path):
    """/home/an/a b.exe -> Z:\\home\\an\\a b.exe"""
    return "Z:" + str(Path(path).absolute()).replace("/", "\\")


def unix_path(prefix, path):
    r"""C:\Program Files\x.exe -> the file in this prefix, whatever the case of its name."""
    drive, rest = path[:2].lower(), path[2:].replace("\\", "/").strip("/")
    current = Path(prefix) / "dosdevices" / drive
    for part in filter(None, rest.split("/")):
        step = current / part
        if not step.exists() and current.is_dir():
            step = next((p for p in current.iterdir() if p.name.lower() == part.lower()), step)
        current = step
    return current
