"""What this computer has and what it still lacks for running Windows programs."""
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import fix, paths, wine
from .i18n import tr

HELPER = Path("/usr/lib/wine-gui/wine-gui-setup")
UNREACHABLE = 75        # its exit code when it could not reach a server for minutes
WAITING_TEXT = "Cannot reach {0} yet. If a firewall asks, allow it. Trying again"
WAITING = re.escape(WAITING_TEXT).replace(re.escape("{0}"), "(.+)")
ROUTINE = re.compile(r"(?:Get|Hit|Ign):|Fetched |\(?Reading |Building |Selecting |Preparing |Unpacking |Setting up |Processing triggers ")    # what apt says all the time
DRIVER_LISTS = [Path("/usr/share/vulkan/icd.d"), Path("/etc/vulkan/icd.d")]
LIBRARY_FOLDERS = {"64": Path("/usr/lib/x86_64-linux-gnu"), "32": Path("/usr/lib/i386-linux-gnu")}
CARDS = Path("/sys/class/drm")
CARD_MAKERS = ("0x8086", "0x1002", "0x10de")        # Intel, AMD, NVIDIA; virtual machines show others


@dataclass
class Check:
    id: str
    title: str
    state: str              # "ok", "warning" or "missing"
    detail: str
    action: str = ""        # what the helper installs
    button: str = ""


class NotAllowed(Exception):
    """No administrator rights and no password dialog either; `command` does the same from a terminal."""

    def __init__(self, command):
        super().__init__(tr("Wine GUI was not given administrator rights. You can run this command in a terminal yourself and then open System check again:\n\n{0}").format(command))
        self.command = command


class Failed(Exception):
    """The helper gave up. `details` is what its tools said, for those who understand it."""

    def __init__(self, text, details):
        super().__init__(text)
        self.details = details


class Unreachable(Failed):
    """The net is to blame, so another try may be all it takes."""


def _output(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def check_wine():
    version = wine.version()
    if not version:
        return Check("wine", "Wine", "missing", tr("Wine is needed to run Windows programs"), "wine", tr("Install Wine"))
    name = "Wine {}.{}".format(*version)
    if wine.patched_dlls():
        return Check("wine", "Wine", "ok", tr("{0}, matching the text patches").format(name))
    fitting = "Wine {}.{}".format(*wine.best_version())
    if version < wine.best_version():
        return Check("wine", "Wine", "warning", tr("{0} is old. {1} is more stable and shows emoji everywhere").format(name, fitting), "wine", tr("Upgrade"))
    return Check("wine", "Wine", "warning", tr("{0} is not the version the bundled patches need ({1}). Vietnamese is complete, but emoji and some Korean, Japanese and Chinese text may show as boxes").format(name, fitting))


def check_32bit():
    if not wine.version():
        return None
    if wine.library_folder("i386"):
        return Check("32bit", tr("32-bit programs"), "ok", tr("Ready"))
    return Check("32bit", tr("32-bit programs"), "missing", tr("The 32-bit part of Wine is missing; many installers will not open"), "wine", tr("Install"))


def check_fonts():
    if "Noto Sans CJK JP" in fix.system_families():
        return Check("fonts", tr("Korean, Japanese and Chinese text"), "ok", tr("Noto CJK fonts are present"))
    return Check("fonts", tr("Korean, Japanese and Chinese text"), "missing", tr("Noto CJK fonts are missing; this text will show as boxes"), "fonts", tr("Install fonts"))


def check_typing():
    modifiers = wine.input_method()
    if not modifiers:
        return Check("typing", tr("Vietnamese input"), "warning", tr("Neither fcitx5 nor IBus is running"))
    name = {"@im=fcitx": "fcitx5", "@im=ibus": "IBus"}.get(modifiers, modifiers.removeprefix("@im="))
    if paths.ime_library():
        return Check("typing", tr("Vietnamese input"), "ok", tr("Using {0}, with the fix for lost and jumping letters").format(name))
    return Check("typing", tr("Vietnamese input"), "warning", tr("Using {0}, but the fix for lost letters is missing. Reinstall Wine GUI").format(name))


def vulkan_drivers():
    """Vulkan drivers for real graphics hardware, by word size. Mesa lists the 64 and 32-bit one in a single file."""
    found = {bits: [] for bits in LIBRARY_FOLDERS}
    for file in (f for folder in DRIVER_LISTS for f in folder.glob("*.json")):
        if file.name.startswith(("lvp_", "gfxstream", "virtio")):
            continue
        try:
            library = Path(json.loads(file.read_text())["ICD"]["library_path"]).name
        except (OSError, ValueError, KeyError, TypeError):
            continue
        for bits, folder in LIBRARY_FOLDERS.items():
            if (folder / library).exists():
                found[bits].append(file.name)
    return found


def has_graphics_card():
    return any(file.read_text().strip() in CARD_MAKERS for file in CARDS.glob("card*/device/vendor"))


def has_vulkan():
    """Whether DXVK can work. Without a graphics card it draws with the processor, and Steam still runs better than without it."""
    return bool(vulkan_drivers()["64"])


def check_vulkan():
    drivers = vulkan_drivers()
    if not drivers["64"]:
        state, detail = "missing", tr("The Vulkan driver is missing; DirectX games will be slow or will not run")
    elif not drivers["32"]:
        state, detail = "warning", tr("64-bit Vulkan is present; the 32-bit one for older games is missing")
    else:
        state, detail = "ok", tr("64-bit and 32-bit Vulkan are present")
    if not has_graphics_card():
        state, detail = "warning", tr("No graphics card found. 3D games will be very slow") + (f". {detail}" if state != "ok" else "")
    complete = drivers["64"] and drivers["32"]
    return Check("vulkan", tr("Graphics for games"), state, detail, "" if complete else "vulkan", "" if complete else tr("Install"))


def all_checks():
    wine.forget()               # it may have been installed or upgraded outside of Wine GUI
    checks = (check_wine, check_32bit, check_fonts, check_typing, check_vulkan)
    return [c for check in checks if (c := check())]


def _step_text(step):
    """A step that the helper names in English, in the user's language."""
    if waiting := re.fullmatch(WAITING, step):
        return tr(WAITING_TEXT).format(tr(waiting[1]))
    return tr(step)


def progress(line):
    """What a line of the helper's output tells the user. None for the many that only matter when it fails."""
    kind, _, rest = line.partition(":")
    if kind == "step":
        return f"{_step_text(rest)}…"
    if kind in ("dlstatus", "pmstatus") and (percent := re.search(r":(\d+)(?:\.\d+)?:", rest)):
        return tr("Downloading… {0}%" if kind == "dlstatus" else "Installing… {0}%").format(percent[1])
    return None


def install(action, on_progress=lambda text: None):
    """Install something with administrator rights. Returns whether it is there now: not if the user backed out."""
    helper = str(HELPER if HELPER.exists() else paths.ROOT / "packaging/wine-gui-setup")
    as_root = os.geteuid() == 0
    process = subprocess.Popen([helper, action] if as_root else ["pkexec", helper, action], stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    shown, said = None, []
    for line in process.stdout:
        text = progress(line.rstrip())
        if text and text != shown:
            on_progress(shown := text)
        elif not text and line.strip():
            said.append(line.rstrip())
    code = process.wait()
    wine.forget()
    if code == 127 and not as_root:
        raise NotAllowed(f"sudo {helper} {action}")
    if code == 126 and not as_root:         # the password dialog was closed
        return False
    if code:
        raise _explain(code, said)
    return True


def _explain(code, said):
    details = "\n".join([line for line in said if not ROUTINE.match(line)][-12:])
    servers = re.findall(r"^E: Failed to fetch \w+://([^/\s]+)", "\n".join(said), re.M)       # apt itself
    if code == UNREACHABLE and said and (match := re.match("Cannot connect to (.+)", said[-1])):
        servers = [tr(match[1])]            # the helper
    if servers:
        return Unreachable(tr("Could not download from {0}. The network may be unstable, or a firewall is blocking it.").format(servers[0]), details)
    return Failed(tr("The system installer failed part-way. Details shows why."), details)
