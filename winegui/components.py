"""Extra pieces some programs need. Wine Mono is installed here, the rest by the winetricks we bring along."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

from . import environment, paths, pe, registry, system, wine
from .i18n import tr

COMPONENTS = {      # id: (name, what it is for)
    "mono": (".NET Framework (Wine Mono)", tr("For most .NET programs, small and quick to install")),
    "dotnet48": (".NET Framework 4.8", tr("Microsoft's own, for when Wine Mono is not enough. Takes a few minutes")),
    "dotnet35sp1": (".NET Framework 3.5", tr("Microsoft's own, for .NET 2.0 to 3.5 programs. Takes a few minutes")),
    "dotnet10": (".NET 10", tr("For recent .NET programs")),
    "dotnet9": (".NET 9", tr("For programs that report .NET 9 missing")),
    "dotnet8": (".NET 8", tr("For programs that report .NET 8 missing")),
    "dotnet6": (".NET 6", tr("For programs that report .NET 6 missing")),
    "vcrun2022": ("Visual C++ 2015–2022", tr("Needed by a great many programs and games")),
    "vcrun2013": ("Visual C++ 2013", tr("For programs that report mfc120 or msvcr120 missing")),
    "vcrun2012": ("Visual C++ 2012", tr("For programs that report mfc110 or msvcr110 missing")),
    "vcrun2010": ("Visual C++ 2010", tr("For programs that report mfc100 or msvcr100 missing")),
    "vcrun2008": ("Visual C++ 2008", tr("For programs that report mfc90 or msvcr90 missing")),
    "vcrun2005": ("Visual C++ 2005", tr("For programs that report mfc80 or msvcr80 missing")),
    "mfc71": ("Visual C++ 2003", tr("For programs that report mfc71 missing")),
    "mfc42": ("Visual C++ 6", tr("For programs that report mfc42 missing")),
    "vb6run": ("Visual Basic 6", tr("For programs that report msvbvm60 missing")),
    "vb6controls": (tr("Visual Basic 6 controls"), tr("For programs that report an .ocx file missing, such as MSCOMCTL.OCX or MSWINSCK.OCX")),
    "dxvk": ("DXVK", tr("DirectX 8 to 11 on top of Vulkan, for smoother games")),
    "vkd3d": ("VKD3D-Proton", tr("DirectX 12 on top of Vulkan")),
    "d3dx9": (tr("Extra DirectX 9 to 11 libraries"), tr("For games that report d3dx9, d3dx10, d3dx11 or d3dcompiler_43 missing")),
    "d3dcompiler_47": (tr("DirectX shader compiler"), tr("For games that report d3dcompiler_47 missing")),
    "openal": ("OpenAL", tr("Sound for games that report OpenAL32 missing")),
    "physx": ("PhysX", tr("For games that report PhysXLoader missing")),
    "msxml": (tr("MSXML 3 and 6"), tr("For programs that fail while reading XML files")),
    "corefonts": (tr("Microsoft core fonts"), tr("The genuine Arial, Times New Roman, Verdana, Georgia…")),
    "tahoma": (tr("Genuine Tahoma"), tr("The genuine font from Microsoft")),
    "pptfonts": (tr("Genuine Office fonts"), tr("The genuine Calibri, Cambria, Candara, Consolas, Constantia, Corbel")),
}
GROUPS = {          # how the interface lists them
    ".NET": ("mono", "dotnet48", "dotnet35sp1", "dotnet10", "dotnet9", "dotnet8", "dotnet6"),
    tr("Visual C++ and Visual Basic"): ("vcrun2022", "vcrun2013", "vcrun2012", "vcrun2010", "vcrun2008", "vcrun2005", "mfc71", "mfc42", "vb6run", "vb6controls"),
    "Game": ("dxvk", "vkd3d", "d3dx9", "d3dcompiler_47", "openal", "physx"),
    tr("Other"): ("msxml",),
    tr("Microsoft fonts"): ("corefonts", "tahoma", "pptfonts"),
}
VERBS = {           # what winetricks calls them, when it is not the same or more than one
    "d3dx9": ("d3dx9", "d3dx10", "d3dx11_43", "d3dcompiler_43"),
    "msxml": ("msxml3", "msxml6"),
}
# Only archive.org still has the last Visual Basic runtime, which is where winetricks gets it. Microsoft keeps the first one, from 1998.
VB6_FIRST = ("https://download.microsoft.com/download/vb60pro/install/6/win98me/en-us/vbrun60.exe",
             "ab0220420f5af23898b6a29861d0c4e0702990d6048ea9b40dc7935c7d6228db")
VB6_PACKAGE = ("https://download.microsoft.com/download/5/6/3/5635D6A9-885E-4C80-A2E7-8A7F4488FBF1/VB60SP6-KB2708437-x86-ENU.msi",
               "350602b2e084b39c97d1394c8594b18e41ef622315d4a9635c5e8ea6aa977b5e")
VB6_CONTROLS = ("comct232", "comct332", "comctl32", "comdlg32", "dbgrid32", "dblist32", "mci32", "msadodc", "mschrt20", "mscomct2", "mscomctl", "mscomm32",
                "msdatgrd", "msdatlst", "msdatrep", "msflxgrd", "mshflxgd", "msinet", "msmapi32", "msmask32", "msrdc20", "mswinsck", "picclp32", "richtx32",
                "sysinfo", "tabctl32")
VB6_HELPERS = ("dbadapt", "msaddndr", "msbind", "mscdrun", "msdbrptr", "msrdo20", "msstdfmt", "msstkprp")     # libraries that the controls use
DOTNET_RELEASES = "https://builds.dotnet.microsoft.com/dotnet/release-metadata/{}/releases.json"
MICROSOFTS_FRAMEWORK = {"dotnet48", "dotnet35sp1"}      # either takes the place of Wine Mono
GAME_DEFAULTS = ("dxvk", "vkd3d", "vcrun2022", "d3dcompiler_47")
MOVING = {"vcrun2022"}      # Microsoft replaces this file in place, so no checksum stays right for long
PROGRESS = re.compile(r"\s*\d+K [ .,]+(?:(\d+)%)?"                       # wget
                      r"|\s*(\d+) +[\d.]+[kMG]? +\d+ +[\d.]+[kMG]? "    # curl
                      r"|\[#\w+ [^(]*\((\d+)%\)")                       # aria2


class Failed(Exception):
    """A component could not be installed; the text says why."""


def download_percent(line):
    """How far a download is, from a line wget, curl or aria2 print over and over. None for any other line."""
    match = PROGRESS.match(line)
    return match and next(filter(None, match.groups()), "")


def title(component):
    """Its name for the user. Programs can ask for a .NET that is not in the list."""
    return COMPONENTS[component][0] if component in COMPONENTS else f".NET {component.removeprefix('dotnet')}"


def install(app, component, progress=lambda text: None, programs=None):
    """Install one component into the app's environment. `programs` are the ones it is for, if they are not the app's yet."""
    environment.make_replaceable(app.prefix)
    if component == "mono":
        _install_mono(app, progress)
    elif component == "vb6run":
        _install_vb6(app, progress)
    elif component == "vb6controls":
        _install_vb6_controls(app, progress)
    elif version := re.fullmatch(r"dotnet([3-9]|[1-3]\d)", component):
        _install_modern_dotnet(app, int(version[1]), app.programs if programs is None else programs, progress)
    else:
        _winetricks(app, component, progress)
    if component in MICROSOFTS_FRAMEWORK:
        _after_microsofts_framework(app)
    if component not in app.components:
        app.components.append(component)
        app.save()


def _after_microsofts_framework(app):
    """Installing it takes an older Windows, and winetricks does not always change back. It also brings services that compile .NET
    in advance, for many minutes after every start, during which the app would seem to be running."""
    wine.run(app.prefix, "winecfg", "/v", "win10")
    wine.stop(app.prefix)
    registry.wait_until_free(app.prefix)
    # CurrentControlSet is only a link to this one, and links are not followed in the files
    services = [rf"HKLM\System\ControlSet001\Services\clr_optimization_v{version}_{bits}" for version in ("2.0.50727", "4.0.30319") for bits in (32, 64)]
    registry.write(app.prefix, {key: {"Start": 4} for key in services if registry.read(app.prefix, key, "Start") is not None})
    environment.settings(app)


def _winetricks(app, component, progress):
    extra = {"WINE": wine.loader(), "WINESERVER": wine.server(), "WINETRICKS_LATEST_VERSION_CHECK": "disabled"}
    command = ["sh", str(paths.DATA / "winetricks"), "-q", *["--force"] * (component in MOVING), *VERBS.get(component, (component,))]
    name, shown = title(component), None
    with open(app.install_log, "a") as log, subprocess.Popen(command, env=wine.environment(app.prefix, app.language, extra), cwd=app.folder,
                                                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                             text=True, errors="replace") as process:
        for line in process.stdout:
            percent = download_percent(line)
            if percent is None:
                log.write(line)
                if shown:
                    shown = None
                    progress(tr("Installing {0}…").format(name))
            elif percent and percent != shown:
                shown = percent
                progress(tr("Downloading {0}… {1}%").format(name, percent))
    if process.returncode:
        raise Failed(tr("Could not install {0}. Check the network and try again, or see the app's installation log.").format(name))


def missing_driver(app):
    """What the user should know when DXVK cannot work: 32-bit programs need a 32-bit Vulkan driver. None if all is well."""
    if not {"dxvk", "vkd3d"} & set(app.components) or system.vulkan_drivers()["32"]:
        return None
    for program in app.programs:
        try:
            if pe.read(wine.unix_path(app.prefix, program.path)).bits == 32:
                return (tr("{0} is a 32-bit program, and this computer has no 32-bit Vulkan yet, so DXVK cannot work. Open System check and press Install next to Graphics for games.").format(program.name))
        except (OSError, pe.NotAProgram):
            continue
    return None


def mono_wanted():
    """(file name, checksums) of the Wine Mono this Wine was made for, read from Wine itself."""
    folder = wine.library_folder("x86_64") or wine.library_folder("i386")
    data = (folder / "appwiz.cpl").read_bytes() if folder else b""
    match = re.search(rb"wine-mono-([\d.]+)-x86\.msi", data.replace(b"\0", b""))
    if not match:
        raise Failed(tr("Could not read which Wine Mono version this Wine needs."))
    return match[0].decode(), {m.decode() for m in re.findall(rb"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])", data)}


def _install_mono(app, progress):
    name, checksums = mono_wanted()
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "wine"   # the folder Wine uses too
    file = _fetch(f"https://dl.winehq.org/wine/wine-mono/{name.split('-')[2]}/{name}", cache / name, "sha256", checksums, "Wine Mono", progress)
    progress(tr("Installing Wine Mono…"))
    if wine.run(app.prefix, "msiexec", "/i", wine.windows_path(file), "/qn", extra={"WINEDLLOVERRIDES": "mscoree,mshtml=;winemenubuilder.exe=d"}, capture_output=True).returncode:
        raise Failed(tr("Could not install Wine Mono."))


def has_modern_dotnet(prefix, version, bits):
    folder = "Program Files (x86)" if bits == 32 else "Program Files"
    return any((Path(prefix) / "drive_c" / folder / "dotnet/shared/Microsoft.WindowsDesktop.App").glob(f"{version}.*"))


def _install_modern_dotnet(app, version, programs, progress):
    """The newest runtime of this version, for desktop programs, with the checksum that Microsoft publishes."""
    name = title(f"dotnet{version}")
    progress(tr("Looking for the latest {0}…").format(name))
    channel = "3.1" if version == 3 else f"{version}.0"
    try:
        with urllib.request.urlopen(DOTNET_RELEASES.format(channel), timeout=30) as response:
            releases = json.load(response)["releases"]
        files = next(r["windowsdesktop"]["files"] for r in releases if r.get("windowsdesktop"))
    except (OSError, ValueError, KeyError, StopIteration) as error:
        raise Failed(tr("Could not read Microsoft's list of {0} releases. Check the network and try again. ({1})").format(name, error)) from error
    for bits in _word_sizes(app, programs):
        if has_modern_dotnet(app.prefix, version, bits):
            continue
        wanted = next(f for f in files if f["rid"] == ("win-x86" if bits == 32 else "win-x64") and f["name"].endswith(".exe"))
        file = _fetch(wanted["url"], paths.cache() / wanted["url"].rsplit("/", 1)[-1], "sha512", {wanted["hash"].lower()}, name, progress)
        progress(tr("Installing {0}…").format(name))
        with open(app.install_log, "ab") as log:
            wine.run(app.prefix, wine.windows_path(file), "/install", "/quiet", "/norestart", cwd=app.folder, stdout=log, stderr=log)
        if not has_modern_dotnet(app.prefix, version, bits):
            raise Failed(tr("Could not install {0}. See the app's installation log.").format(name))


def _word_sizes(app, programs):
    """What the programs are, or both as long as there are none."""
    sizes = set()
    for program in programs:
        try:
            sizes.add(pe.read(wine.unix_path(app.prefix, program.path)).bits)
        except (OSError, pe.NotAProgram):
            continue
    return sorted(sizes & {32, 64}) or [32, 64]


def _install_vb6(app, progress):
    try:
        _winetricks(app, "vb6run", progress)
    except Failed:
        _install_from_package(app, VB6_FIRST, ["msvbvm60.dll"], title("vb6run"), progress)


def _install_vb6_controls(app, progress):
    _install_from_package(app, VB6_PACKAGE, [f"{n}.dll" for n in VB6_HELPERS] + [f"{n}.ocx" for n in VB6_CONTROLS], title("vb6controls"), progress)


def _install_from_package(app, package, wanted, name, progress):
    """Take 32-bit libraries out of a package of Microsoft and register them, without running its installer."""
    url, checksum = package
    file = _fetch(url, paths.cache() / url.rsplit("/", 1)[-1], "sha256", {checksum}, name, progress)
    progress(tr("Installing {0}…").format(name))
    target = wine.system_folder(app.prefix, 32)
    there = {p.name.lower() for p in target.iterdir()}
    with tempfile.TemporaryDirectory() as folder, open(app.install_log, "ab") as log:
        if subprocess.run(["7z", "x", "-y", f"-o{folder}", str(file)], stdout=log, stderr=log).returncode:
            raise Failed(tr("Could not unpack {0}. See the app's installation log.").format(name))
        unpacked = {p.name.lower(): p for p in Path(folder).iterdir()}
        for library in wanted:
            if library not in there:        # a program may have brought a version it was tested with
                shutil.copyfile(unpacked[library], target / library)
        wine.register(app.prefix, 32, *(f"C:\\windows\\{target.name}\\{n}" for n in wanted), cwd=app.folder, stdout=log, stderr=log)


def _fetch(url, file, algorithm, checksums, name, progress):
    """Download a file that must have one of these checksums, unless it is there already."""
    def good():
        with open(file, "rb") as f:
            return hashlib.file_digest(f, algorithm).hexdigest() in checksums

    if not (file.exists() and good()):
        file.parent.mkdir(parents=True, exist_ok=True)
        download(url, file, progress, name)
        if not good():
            file.unlink()
            raise Failed(tr("The downloaded {0} file is damaged. Please try again.").format(name))
    return file


def download(url, target, progress, name):
    partial = target.with_suffix(".part")
    try:
        with urllib.request.urlopen(url, timeout=30) as response, open(partial, "wb") as out:
            total, done = int(response.headers.get("Content-Length") or 0), 0
            while block := response.read(1 << 18):
                out.write(block)
                done += len(block)
                progress(tr("Downloading {0}… {1}%").format(name, done * 100 // total) if total else tr("Downloading {0}…").format(name))
        partial.replace(target)
    except OSError as error:
        partial.unlink(missing_ok=True)
        raise Failed(tr("Could not download {0}. Check the network and try again. ({1})").format(name, error)) from error
