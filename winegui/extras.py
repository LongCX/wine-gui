"""Fonts and libraries that the user has and an app misses, made part of its environment."""
import shutil
import struct
from pathlib import Path

from . import fix, pe, registry, wine
from .i18n import tr

REPLACEMENTS = r"HKCU\Software\Wine\Fonts\Replacements"
FONT_LIST = r"HKLM\Software\Microsoft\Windows NT\CurrentVersion\Fonts"
OVERRIDES = r"HKCU\Software\Wine\DllOverrides"
# Wine's versions of these talk to Linux. With the ones of Windows not a single program starts.
CORE = {"advapi32", "gdi32", "gdi32full", "iphlpapi", "kernel32", "kernelbase", "mmdevapi", "mswsock", "ntdll", "opengl32", "sechost", "secur32", "user32",
        "vulkan-1", "win32u", "winevulkan", "winmm", "wow64", "wow64cpu", "wow64win", "ws2_32", "wsock32"}


class Refused(Exception):
    """This file cannot be added; the text says why."""


# ------------------------------------------------------------------ fonts
def _font_names(data):
    """[(family, style, full name)] of a font file, which can be a collection."""
    if data[:4] == b"ttcf":
        starts = struct.unpack_from(f">{struct.unpack_from('>I', data, 8)[0]}I", data, 12)
    elif data[:4] in (b"\0\1\0\0", b"OTTO", b"true"):
        starts = (0,)
    else:
        raise ValueError
    found = []
    for start in starts:
        names = fix.names(data, start)
        found.append((names[1], names.get(2, "Regular"), names.get(4) or names[1]))
    return found


def add_fonts(app, files):
    """Returns their names. All or nothing: a file that is no font keeps the others out as well."""
    # The real Arial must get the file name of Arial, or the one we put there would stay in use.
    of_windows = {font: name for name, font in fix.FONT_FILES.items()}
    fonts, refused, dotted = [], [], {}
    for file in map(Path, files):
        try:
            data = file.read_bytes()
            faces = _font_names(data)
        except (OSError, ValueError, KeyError, struct.error):
            refused.append(file.name)
            continue
        name, title = None, " & ".join(f[2] for f in faces)
        if len(faces) == 1:
            family, style, _ = faces[0]
            if family.startswith("."):          # .VnTime and its relatives: Wine only takes them without the dot
                dotted[family] = family[1:]
                family = family[1:]
                data = fix.named(data, family, style, "User")
            name = of_windows.get((family, style))
        fonts.append((name or file.name.lower(), title, data))
    if refused:
        raise Refused(tr("Not TrueType or OpenType font files: {0}").format(', '.join(refused)))
    registry.wait_until_free(app.prefix)
    folder = fix.fonts_folder(app.prefix)
    there = {p.name.lower(): p for p in folder.iterdir()}
    for name, _, data in fonts:
        if old := there.get(name):
            old.unlink()
        (folder / name).write_bytes(data)
    registry.write(app.prefix, {FONT_LIST: {f"{title} (TrueType)": name for name, title, _ in fonts}, REPLACEMENTS: dotted})
    app.fonts |= {name: title for name, title, _ in fonts}
    app.save()
    return [title for _, title, _ in fonts]


def remove_font(app, name):
    registry.wait_until_free(app.prefix)
    (fix.fonts_folder(app.prefix) / name).unlink(missing_ok=True)
    title = app.fonts.pop(name)
    registry.write(app.prefix, {FONT_LIST: {f"{title} (TrueType)": None}})
    app.save()
    if name in fix.FONT_FILES:
        fix.apply(app.prefix)           # ours comes back


# ------------------------------------------------------------------ libraries
def _override(name):
    """How Wine calls a library in its settings: without .dll, but with any other ending."""
    return name.removesuffix(".dll")


def _places(app, bits):
    """(folders to copy a library to, Wine's own folder of that kind). 0 bits: a .NET library, which only counts next to the program."""
    if not bits:
        return sorted({wine.unix_path(app.prefix, p.path).parent for p in app.programs if p.path[:2].lower() == "c:" and not p.path.lower().endswith(".lnk")}), None
    return [wine.system_folder(app.prefix, bits)], wine.library_folder("i386" if bits == 32 else "x86_64")


def add_library(app, file):
    """Returns something the user should know about it, or None."""
    file, name = Path(file), Path(file).name.lower()
    try:
        bits, dotnet = pe.library(file)
    except (OSError, pe.NotAProgram):
        raise Refused(tr("“{0}” is not a .dll or .ocx file that Windows can use.").format(file.name)) from None
    if name.removesuffix(".dll") in CORE:
        raise Refused(tr("“{0}” is a core part of Windows. With another copy in place of Wine's own, no program would start any more.").format(file.name))
    bits = 0 if dotnet else bits
    folders, of_wine = _places(app, bits)
    if not folders:
        raise Refused(tr("“{0}” is a .NET library, which only works next to the program. Copy it into the program's folder.").format(file.name))
    registry.wait_until_free(app.prefix)
    for folder in folders:
        target = next((p for p in folder.iterdir() if p.name.lower() == name), folder / name)
        target.unlink(missing_ok=True)          # it can be a link to Wine's own, which must stay as it is
        shutil.copyfile(file, folder / name)
    if of_wine and (of_wine / name).exists():
        registry.write(app.prefix, {OVERRIDES: {_override(name): "native,builtin"}})
    app.libraries[name] = sorted({*app.libraries.get(name, ()), bits})
    app.save()
    if bits and b"DllRegisterServer" in file.read_bytes() and wine.register(app.prefix, bits, f"C:\\windows\\{folders[0].name}\\{name}"):
        return tr("{0} cannot register itself with Windows. It may need other libraries.").format(file.name)
    sizes = {b for p in app.programs if (b := _bits(app, p))}
    if bits and sizes and bits not in sizes:
        return tr("{0} is a {1}-bit library, but {2} is a {3}-bit program and cannot use it.").format(file.name, bits, app.name, sizes.pop())
    return None


def _bits(app, program):
    try:
        return pe.read(wine.unix_path(app.prefix, program.path)).bits
    except (OSError, pe.NotAProgram):
        return 0


def remove_library(app, name):
    registry.wait_until_free(app.prefix)
    for bits in app.libraries[name]:
        folders, of_wine = _places(app, bits)
        for folder in folders:
            file = folder / name
            if of_wine and file.exists() and b"DllUnregisterServer" in file.read_bytes():
                wine.register(app.prefix, bits, f"C:\\windows\\{folder.name}\\{name}", options=["/u"])
            file.unlink(missing_ok=True)
        if of_wine and (of_wine / name).exists():
            shutil.copyfile(of_wine / name, folders[0] / name)
    registry.write(app.prefix, {OVERRIDES: {_override(name): None}})
    del app.libraries[name]
    app.save()
