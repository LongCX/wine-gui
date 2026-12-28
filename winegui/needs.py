"""What programs need and their environment lacks.

Found in two ways: by reading which libraries a program asks for, before it ever runs, and from what
Wine says when a program or its installer does not get on.
"""
import mmap
import re
from pathlib import Path

from . import components as ready_made
from . import pe, wine

# The component that brings a library. Wine has versions of its own of most of these, but not of the
# parts with buttons and windows (MFC) and nothing at all of Visual Basic.
LIBRARIES = {
    "vcrun2022": r"mfcm?140\w*|msvcp140\w*|vcruntime140\w*|concrt140|vccorlib140|vcomp140|vcamp140",
    "vcrun2013": r"mfcm?120\w*|msvc[pr]120\w*|vccorlib120|vcomp120|vcamp120",
    "vcrun2012": r"mfcm?110\w*|msvc[pr]110\w*|vccorlib110|vcomp110|vcamp110|atl110",
    "vcrun2010": r"mfcm?100\w*|msvc[pr]100\w*|vcomp100|atl100",
    "vcrun2008": r"mfcm?90u?|msvc[mpr]90|vcomp90|atl90",
    "vcrun2005": r"mfcm?80u?|msvc[mpr]80|vcomp|atl80",
    "mfc71": r"mfc7[01]u?|msvc[ipr]7[01]",
    "mfc42": r"mfc42u?",
    "vb6run": r"msvbvm60",
    "openal": r"openal32",
    "physx": r"physxloader|physxcore",
    "d3dx9": r"d3dx9_\d+|d3dx10(?:_\d+)?|d3dx11_4[23]|d3dcompiler_4[0-3]",
    "d3dcompiler_47": r"d3dcompiler_4[67]",
}
# As the .NET tools write it, next to the program or inside it
FRAMEWORK = re.compile(rb'"name":\s*"Microsoft\.(?:NETCore|WindowsDesktop)\.App",\s*"version":\s*"(\d+)\.')
# Fonts of Vietnamese programs from before Unicode, by the encoding they are for; as plain text or as UTF-16
OLD_FONTS = {"TCVN3": re.compile(rb"\.\0?V\0?n\0?[A-Z]\0?(?:[a-z]\0?){3}"), "VNI": re.compile(rb"V\0?N\0?I\0?-\0?[A-Z]\0?(?:[a-z]\0?){2}")}
OF_WINDOWS = ("api-ms-", "ext-ms-")     # names Wine resolves without a file
IN_VAIN = re.compile(r'err:module:import_dll Library (\S+) \(which is needed by L"(.+?)"\) not found')
SAID = re.compile(r"err:module:import_dll Library (\S+) \(which is needed by |nimplemented function (\S+?\.\w{3})\.\S+ called|(Wine Mono is not installed)")


def component_with(file):
    """The component that brings a library, or None."""
    name, _, kind = file.lower().rpartition(".")
    if kind == "ocx":
        return "vb6controls" if name in ready_made.VB6_CONTROLS else None
    return next((component for component, pattern in LIBRARIES.items() if re.fullmatch(pattern, name)), None)


def _still_useful(app, component):
    return component not in app.components and not (component == "mono" and ready_made.MICROSOFTS_FRAMEWORK & set(app.components))


def components(app, programs=None):
    """The components without which these programs cannot start, as far as their files tell. By default all programs of the app."""
    found = []
    for program in app.programs if programs is None else programs:
        found += _for_program(app.prefix, wine.unix_path(app.prefix, program.path))
    return [c for c in dict.fromkeys(found) if _still_useful(app, c)]


def after_a_failure(app):
    """(components, libraries that no component has) that the last run asked for in vain."""
    text = app.log.read_text(errors="replace") if app.log.exists() else ""
    found, unknown = [], []
    for library, unfinished, mono in SAID.findall(text):
        if component := "mono" if mono else component_with(library or unfinished):
            found.append(component)
        elif library:
            unknown.append(library)
    found += components(app)
    return [c for c in dict.fromkeys(found) if _still_useful(app, c)], list(dict.fromkeys(unknown))


def old_encoding(file):
    """"TCVN3" or "VNI" if a program names fonts that keep Vietnamese in that way, None for all others."""
    try:
        with open(file, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
            return next((encoding for encoding, font in OLD_FONTS.items() if font.search(data)), None)
    except (OSError, ValueError):               # an empty file cannot be mapped
        return None


def missed_by_an_installer(app, said):
    """{component: libraries that it could not load without}, from what Wine said meanwhile. What it brought itself does not count."""
    found = {}
    for library, path in IN_VAIN.findall(said):
        component, path = component_with(library), path.replace("\\\\", "\\")
        there = {p.name.lower() for p in wine.system_folder(app.prefix, bits_of(app.prefix, path)).iterdir()}
        if component and _still_useful(app, component) and library.lower() not in there:
            found.setdefault(component, []).append(path)
    return {component: list(dict.fromkeys(paths)) for component, paths in found.items()}


def bits_of(prefix, path):
    """32 or 64 for a library, by the name that a program calls it."""
    for name in re.sub(r"(?i)\\system32\\", r"\\syswow64\\", path), path:
        try:
            return pe.library(wine.unix_path(prefix, name))[0]
        except (OSError, pe.NotAProgram):
            pass
    return 32           # taken away again by the installer; whatever misses something these days is old


def _for_program(prefix, file):
    try:
        info = pe.read(file)
    except (OSError, pe.NotAProgram):
        return []
    found = ["mono"] if info.dotnet else []
    if (version := _modern_dotnet(file)) and not ready_made.has_modern_dotnet(prefix, version, info.bits):
        found.append(f"dotnet{version}")
    return found + [c for library in _missing_libraries(Path(prefix), file, info.bits) if (c := component_with(library))]


def _modern_dotnet(file):
    """The .NET (Core 3 and later) that must be installed for a program, None if it needs none or brings its own."""
    config = file.with_suffix(".runtimeconfig.json")
    try:
        with open(config if config.exists() else file, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
            if data.find(b"includedFrameworks") >= 0 or not config.exists() and data.find(b"hostfxr") < 0:
                return None
            versions = [int(v) for v in FRAMEWORK.findall(data)]
    except (OSError, ValueError):               # an empty file cannot be mapped
        return None
    return max(versions) if versions and max(versions) >= 3 else None


def _missing_libraries(prefix, file, bits):
    """Libraries that a program asks for, itself or through those it brings along, and that are nowhere to be found."""
    there = {p.name.lower() for p in wine.system_folder(prefix, bits).iterdir()}
    own = {p.name.lower(): p for p in file.parent.iterdir()}
    todo, seen, missing = [file], set(), []
    while todo:
        for name in pe.imports(todo.pop()):
            if name in seen or name.startswith(OF_WINDOWS):
                continue
            seen.add(name)
            if name in own:
                todo.append(own[name])
            elif name not in there:
                missing.append(name)
    if "msvbvm60.dll" in seen:              # Visual Basic loads its controls later, by these names
        wanted = {m.decode().lower() for m in re.findall(rb"(?i)\b[a-z0-9]{4,8}\.ocx\b", file.read_bytes())}
        missing += sorted(wanted - there - set(own))
    if missing and "c:" in file.parts:      # some programs keep libraries in subfolders
        nearby = {p.name.lower() for p in file.parent.rglob("*") if p.suffix.lower() in (".dll", ".ocx")}
        missing = [name for name in missing if name not in nearby]
    return missing
