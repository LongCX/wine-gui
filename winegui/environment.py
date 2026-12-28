"""One Wine environment per app: making it, keeping it small, keeping it up to date."""
import fnmatch
import os
import shutil
import struct
import subprocess
from pathlib import Path

from . import fix, registry, wine
from .i18n import tr

# Libraries that programs bring along and write over; the list is the one Valve's Proton uses.
OFTEN_REPLACED = ("d3dcompiler_*", "d3dcsx*", "d3dx*", "x3daudio*", "xactengine*", "xapofx*", "xaudio*", "xinput*", "atl1*", "concrt1*",
                  "msvcp1*", "msvcr1*", "vcamp1*", "vcomp1*", "vccorlib1*", "vcruntime1*", "api-ms-win-crt-*", "ucrtbase*",
                  "d3d8*", "d3d9*", "d3d10*", "d3d11*", "d3d12*", "dxgi*", "gdiplus*", "riched20*",
                  "mscoree.dll", "dxva2.dll", "evr.dll", "uiautomationcore.dll")        # by Microsoft's .NET Framework


class Failed(Exception):
    """Shown to the user as is."""


def create(app):
    """A fresh Wine environment for the app, with real copies of everything. Call slim() when no installer will run any more."""
    if fix.is_prefix(app.prefix):
        return
    app.prefix.parent.mkdir(parents=True, exist_ok=True)
    result = _wineboot(app, "-i")
    if not fix.is_prefix(app.prefix):
        raise Failed(tr("Wine could not create a new environment. ") + result.stderr.strip()[-300:])


def _wineboot(app, option):
    language = "auto" if app.language == "old" else app.language        # see settings()
    env = wine.environment(app.prefix, language, {"WINEDLLOVERRIDES": "mscoree,mshtml=;winemenubuilder.exe=d", "DISPLAY": "", "WAYLAND_DISPLAY": ""})
    result = subprocess.run([wine.loader(), "wineboot", option], env=env, capture_output=True, text=True, errors="replace")
    wine.wait_until_idle(app.prefix)
    return result


def make_current(app):
    """Bring an environment up to date after an upgrade of Wine or Wine GUI. Does nothing while programs run in it."""
    if registry.in_use(app.prefix):
        return
    lost = [(link, source) for folder, source in _library_folders(app.prefix) for link in folder.glob("*") if link.is_symlink() and not link.exists()]
    for link, source in lost:                   # they pointed into a Wine that is gone
        link.unlink()
        if source and (source / link.name).is_file():
            shutil.copyfile(source / link.name, link)
    other_wine = lost or fix.stamp(app.prefix).get("wine") != list(wine.version() or ())
    if other_wine:
        _wineboot(app, "-u")
        slim(app.prefix)
        settings(app)                           # wineboot may have changed the formats
    if other_wine or not fix.is_current(app.prefix):
        fix.apply(app.prefix)                   # also notes the version of Wine
    _let_crashed_programs_end(app.prefix)


def _library_folders(prefix):
    """Where the environment keeps Wine's libraries, and where Wine itself has them."""
    windows = Path(prefix) / "drive_c/windows"
    if fix.architecture(prefix) == "win32":
        return [(windows / "system32", wine.library_folder("i386"))]
    return [(windows / "system32", wine.library_folder("x86_64")), (windows / "syswow64", wine.library_folder("i386"))]


def _often_replaced(file):
    return any(fnmatch.fnmatch(file.name.lower(), pattern) for pattern in OFTEN_REPLACED)


def make_replaceable(prefix):
    """Give the environment copies of what installers often replace. They cannot write through a link to root's files."""
    for folder, _ in _library_folders(prefix):
        for link in folder.glob("*"):
            if link.is_symlink() and _often_replaced(link) and link.is_file():
                copy = link.with_name(link.name + ".copy")
                shutil.copyfile(link, copy)
                copy.replace(link)


def slim(prefix):
    """Link Wine's own libraries instead of keeping 1.4 GB of copies in every environment."""
    for folder, source in _library_folders(prefix):
        may_link = source and not os.access(source, os.W_OK)    # as root a program could write through the links
        for file in folder.glob("*"):
            if file.is_symlink() or not file.is_file() or not source:
                continue
            original = source / file.name
            same = original.is_file() and original.stat().st_size == file.stat().st_size and _is_wines(file)
            if may_link and same and not _often_replaced(file):
                link = file.with_name(file.name + ".link")
                link.symlink_to(original)
                link.replace(file)
            elif same:
                _drop_debug_data(file)
    for file in (Path(prefix) / "drive_c/windows").glob("winsxs/*/*.dll"):
        _drop_debug_data(file)


def _is_wines(file):
    with open(file, "rb") as f:
        return f.read(0x50)[0x40:] == b"Wine builtin DLL"


def _drop_debug_data(file):
    """Cut the debug sections off one of Wine's own libraries. They sit at the end of the file."""
    with open(file, "r+b") as f:
        head = f.read(4096)
        if head[:2] != b"MZ" or head[0x40:0x50] != b"Wine builtin DLL":
            return
        pe, = struct.unpack_from("<I", head, 0x3C)
        count, = struct.unpack_from("<H", head, pe + 6)
        optional, table = pe + 24, pe + 24 + struct.unpack_from("<H", head, pe + 20)[0]
        sections = [struct.unpack_from("<8sIIII", head, table + 40 * i) for i in range(count) if table + 40 * i + 40 <= len(head)]
        keep = len(sections)                    # debug sections have long names, stored as "/123"
        while keep and (sections[keep - 1][0][:1] == b"/" or sections[keep - 1][0].startswith(b".debug")):
            keep -= 1
        if not 0 < keep < count or len(sections) < count:
            return
        _, virtual_size, address, _, _ = sections[keep - 1]
        alignment, = struct.unpack_from("<I", head, optional + 32)
        f.seek(pe + 6)
        f.write(struct.pack("<H", keep))
        f.seek(pe + 12)
        f.write(bytes(8))                       # symbol table
        f.seek(optional + 56)
        f.write(struct.pack("<I", (address + virtual_size + alignment - 1) // alignment * alignment))
        f.truncate(max(s[3] + s[4] for s in sections[:keep]))


def prepare(app):
    """The language fix and the app's own settings."""
    desktops = app.prefix.glob("drive_c/users/*/Desktop")
    for desktop in desktops:                    # keep installers from littering the real desktop
        if desktop.is_symlink():
            desktop.unlink()
            desktop.mkdir()
    fix.apply(app.prefix)
    settings(app)
    _let_crashed_programs_end(app.prefix)


def _let_crashed_programs_end(prefix):
    """Leave out Wine's message about a crash, unless the user has chosen. Until someone closes it the program does not end, and Zalo,
    whose helper for calls may crash at the start, only starts that again once it has ended. The log still names the crash."""
    key, name = r"HKCU\Software\Wine\WineDbg", "ShowCrashDialog"
    if registry.read(prefix, key, name) is None:
        registry.write(prefix, {key: {name: 0}})


def settings(app):
    """Windows version, scale and formats, written when nothing runs in the environment."""
    dpi = 96 * app.scale // 100
    # Wine writes the formats of the user's language into the registry whenever that language is another one than before. For the
    # language "old" it is American all of a sudden, yet dates should stay as they were, so make Wine believe that it has been here.
    international, ours = r"HKCU\Control Panel\International", "WineGuiKeepsFormats"
    formats = {}
    if app.language == "old":
        formats = {"LocaleName": "en-US", "Locale": "00000409", ours: "1"}
    elif registry.read(app.prefix, international, ours):
        formats = {"LocaleName": None, ours: None}
    registry.write(app.prefix, {
        international: formats,
        r"HKCU\Software\Wine": {"Version": app.windows},
        r"HKCU\Software\Wine\DllOverrides": {"winemenubuilder.exe": ""},       # off, we make better launchers ourselves
        r"HKCU\Control Panel\Desktop": {"LogPixels": dpi},
        r"HKCU\Software\Wine\Fonts": {"LogPixels": dpi},
    })
