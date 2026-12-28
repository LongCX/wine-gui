"""Making an environment, running a program's installer in it, and finding what it installed."""
import re
import subprocess
import threading
import time
from pathlib import Path

from . import components, environment, icons, launchers, lnk, needs, pe, registry, wine
from .library import Program, sort_key
from .i18n import tr

STEPS = ("environment", "fix", "components", "installer", "find", "libraries")
NOT_A_PROGRAM = re.compile(r"un-?ins|uninstall|gỡ|remove|readme|read me|help|trợ giúp|hướng dẫn|website|homepage|web site|licen[cs]e|manual|"
                           r"documentation|release notes|changelog|what'?s new|report a|feedback|repair|modify|setup|cài đặt lại", re.I)
NOT_AN_EXE = re.compile(r"unins|setup|install|update|crash|report|helper|redist|vcredist|dxsetup|dotnet|elevat|service|console|cef|notification", re.I)
MENUS = ("ProgramData/Microsoft/Windows/Start Menu", "users/*/AppData/Roaming/Microsoft/Windows/Start Menu", "users/*/Desktop")
OWN_PROGRAMS = {"windows", "common files", "internet explorer", "windows nt", "windows media player"}


class Cancelled(Exception):
    pass


class Setup:
    """One installation. `report(step, text)` is called from the thread that runs it."""

    def __init__(self, app, file, report=lambda step, text: None, info=None):
        self.app, self.file, self.report = app, Path(file), report
        self.info = info or pe.read(file)       # the user may have corrected what we detected
        self.go_on = threading.Event()          # the user says the installer is finished
        self.cancelled = threading.Event()
        self.process = None
        self.tried = set()                      # components, whether or not it went well
        self.old_encoding = None                # "TCVN3" or "VNI" if the program is from before Unicode

    def cancel(self):
        self.cancelled.set()
        self.go_on.set()
        if self.app.prefix.exists():
            wine.stop(self.app.prefix)

    def _check(self):
        if self.cancelled.is_set():
            raise Cancelled

    def run(self, wanted=()):
        """The whole thing. Returns the programs found; the caller decides which to keep."""
        self.report("environment", "")
        environment.create(self.app)
        self._check()
        self.report("fix", "")
        environment.prepare(self.app)
        self._check()
        info, problems = self.info, []
        this = Program(info.name, wine.windows_path(self.file), folder=wine.windows_path(self.file.parent))
        if info.installer:                      # it can need something before it can start itself
            wanted = [*wanted, *(c for c in needs.components(self.app, [this]) if c not in wanted and not (c == "mono" and components.MICROSOFTS_FRAMEWORK & set(wanted)))]
        for component in wanted:
            self._add("components", component, problems)
        programs = self._install(info, problems) if info.installer else [this]
        self.report("libraries", "")
        self._add_missing(programs, problems)
        environment.slim(self.app.prefix)
        self._look_for_old_fonts(programs)
        return programs, problems

    def _look_for_old_fonts(self, programs):
        files = [wine.unix_path(self.app.prefix, p.path) for p in programs]
        self.old_encoding = next(filter(None, map(needs.old_encoding, files)), None)
        if self.old_encoding and self.app.language == "auto":
            self.app.language = "old"
            try:
                registry.wait_until_free(self.app.prefix)
                environment.settings(self.app)
            except registry.Busy:               # the installer started the program; only the formats stay American
                pass

    def _add_missing(self, programs, problems):
        """Libraries that the programs cannot start without and that their installer did not bring."""
        lacking = [c for c in needs.components(self.app, programs) if c not in self.tried]
        if lacking and self.go_on.is_set() and registry.in_use(self.app.prefix):        # the installer started the program, and it is still open
            problems.append(tr("Still missing: {0}. Close the app, then install from its Libraries and fonts page.").format(', '.join(map(components.title, lacking))))
            return
        for component in lacking:
            self._add("libraries", component, problems, programs)

    def _add(self, step, component, problems, programs=None):
        self.tried.add(component)
        self.report(step, tr("Installing {0}…").format(components.title(component)))
        try:
            components.install(self.app, component, lambda text: self.report(step, text), programs)
        except components.Failed as error:
            problems.append(str(error))
        self._check()

    def _install(self, info, problems):
        """Run the installer, and once more if it gave up for want of something that we have. Returns the programs it installed."""
        before = snapshot(self.app.prefix)
        self.report("installer", "")
        for first in True, False:
            said = self._run_installer(info)
            self._check()
            missed = needs.missed_by_an_installer(self.app, said) if first else {}
            for component in missed:
                self._add("installer", component, problems)
            added = [component for component in missed if component in self.app.components]
            programs = find_programs(self.app.prefix, before, info.name)
            if programs or not added:
                break
            self.report("installer", tr("The installer stopped because {0} was missing. It has been added; start over in its window").format(', '.join(map(components.title, added))))
        self.report("find", "")
        for path in dict.fromkeys(path for component in added for path in missed[component]):
            if programs and path.lower().endswith((".ocx", ".dll")):        # the user told the installer to go on without it
                wine.register(self.app.prefix, needs.bits_of(self.app.prefix, path), path)
        return programs

    def _run_installer(self, info):
        """Returns what Wine said while it ran."""
        with open(self.app.install_log, "ab") as log:
            start = log.tell()
            self._wait_for_installer(log, start)
        return self._said_since(start)

    def _said_since(self, start):
        return self.app.install_log.read_bytes()[start:].decode(errors="replace")

    def _wait_for_installer(self, log, start):
        path = wine.windows_path(self.file)
        command = ["msiexec", "/i", path] if self.file.suffix.lower() == ".msi" else [path]
        self.process = subprocess.Popen([wine.loader(), *command], cwd=self.file.parent, stdout=log, stderr=log,
                                        env=wine.environment(self.app.prefix, self.app.language, {"WINEDEBUG": "-all,err+module"}))
        size = start
        while self.process.poll() is None:
            if self.go_on.wait(0.3):
                return
            if size != (size := self.app.install_log.stat().st_size):
                self._explain_error(start)
        # many installers hand over to a second process, or start the program when they are done
        quiet_since = None
        while not self.go_on.wait(0.5):
            if not registry.in_use(self.app.prefix):
                return
            if quiet_since is None:
                quiet_since = time.time()
            elif time.time() - quiet_since > 4:
                self.report("installer", "still-running")

    def _explain_error(self, start):
        """The installer shows a message that no one can make sense of, while we know what it is about."""
        missed = [c for c in needs.missed_by_an_installer(self.app, self._said_since(start)) if c not in self.tried]
        if missed:
            names = ", ".join(map(components.title, missed))
            self.report("installer", tr("The installer reports that {0} is missing. Just close it; Wine GUI will add {1} and open the installer again").format(names, names))


def snapshot(prefix):
    """What is there before the installer runs."""
    return set(_shortcut_files(prefix)) | set(_executables(Path(prefix) / "drive_c"))


def _shortcut_files(prefix):
    for pattern in MENUS:
        yield from sorted((Path(prefix) / "drive_c").glob(pattern + "/**/*.lnk"))


def _on_drive_c(prefix, file):
    return "C:\\" + str(file.relative_to(Path(prefix) / "drive_c")).replace("/", "\\")


def _executables(drive):
    for folder in [*drive.glob("Program Files*/*"), *drive.glob("users/*/AppData/*/*"), *drive.glob("*")]:
        if folder.is_dir() and not folder.is_symlink() and folder.name.lower() not in OWN_PROGRAMS | {"program files", "program files (x86)", "users", "programdata", "microsoft"}:
            yield from (p for p in folder.rglob("*.[eE][xX][eE]") if p.is_file())


def _words(text):
    return set(re.findall(r"[a-z0-9]{2,}", sort_key(text)))


def _as_on_disk(prefix, path):
    """A shortcut may hold its target in the code page of Windows only, with "?" for letters that the code page lacks, such as
    most Vietnamese ones in 1258. No file name can contain "?", so look up which name was meant."""
    if "?" not in path or path[1:3] != ":\\":
        return path
    folder, parts = wine.unix_path(prefix, path[:3]), []
    for part in path[3:].split("\\"):
        if "?" in part:
            pattern = re.compile(re.escape(part).replace(r"\?", "."), re.I)
            found = [p.name for p in folder.iterdir() if pattern.fullmatch(p.name)] if folder.is_dir() else []
            if len(found) != 1:
                return path
            part = found[0]
        folder /= part
        parts.append(part)
    return path[:3] + "\\".join(parts)


def find_programs(prefix, before, name):
    """New shortcuts in the Start menu and on the desktop; without any, the likeliest new .exe."""
    drive = Path(prefix) / "drive_c"
    found, seen = [], set()
    for file in _shortcut_files(prefix):
        if file in before:
            continue
        shortcut = lnk.read(file)
        if NOT_A_PROGRAM.search(shortcut.name):
            continue
        target = _as_on_disk(prefix, shortcut.target)
        if target and not (target.lower().endswith((".exe", ".bat", ".cmd")) and wine.unix_path(prefix, target).is_file()):
            if not target.lower().endswith((".exe", ".bat", ".cmd")):
                continue                    # a document or a web page
            target = ""
        key = (target.lower(), shortcut.arguments) if target else str(file)
        if key in seen or (target and NOT_AN_EXE.search(target.rsplit("\\", 1)[-1]) and "setup" in target.lower()):
            continue
        seen.add(key)
        found.append(Program(shortcut.name, target or _on_drive_c(prefix, file), shortcut.arguments if target else "", shortcut.folder if target else ""))
    if found:
        wanted = _words(name)
        found.sort(key=lambda p: (-len(wanted & _words(p.name)), len(p.name)))
        return found
    new = [p for p in set(_executables(drive)) - before if not NOT_AN_EXE.search(p.stem)]
    wanted = _words(name)
    new.sort(key=lambda p: (-len(wanted & _words(p.stem)), len(p.parts), -p.stat().st_size))
    out = []
    for file in new[:8]:
        try:
            out.append(Program(pe.read(file).name, _on_drive_c(prefix, file)))
        except pe.NotAProgram:
            pass
    return out


def better_name(installer, program):
    """The program's own name if it says the same as the installer's in fewer or better written words."""
    words = _words(program)
    return program if words and words <= _words(installer) else installer


def _icon_sources(prefix, program):
    """(file, number) of what may hold a program's icon: its shortcut, itself, or an .ico of that name next to it."""
    for file in _shortcut_files(prefix):
        shortcut = lnk.read(file)
        if shortcut.icon and shortcut.name == program.name and program.path in (shortcut.target, _on_drive_c(prefix, file)):
            yield wine.unix_path(prefix, shortcut.icon), shortcut.icon_index
    source = wine.unix_path(prefix, program.path)
    yield source, 0
    wanted, near = _words(program.name) | _words(source.stem), []
    for folder in (source.parent, source.parent.parent):        # the program may be in a "bin" folder
        near += [f for f in folder.glob("*.[iI][cC][oO]") if _words(f.stem) & wanted]
    yield from ((f, 0) for f in sorted(near, key=lambda f: len(_words(f.stem) - wanted)))


def finish(app, programs, file=None):
    """Keep these programs, make icons and launchers."""
    app.programs = programs
    for index, program in enumerate(programs):
        target = app.icon if index == 0 else app.folder / f"icon-{index}.png"
        for source, number in _icon_sources(app.prefix, program):
            if icons.save(source, target, number):
                break
    if not app.icon.exists() and file:
        icons.save(file, app.icon)
    app.save()
    launchers.update(app)


def remove(app):
    """Delete the app with everything in its environment."""
    wine.stop(app.prefix)
    launchers.remove(app)
    app.delete()
