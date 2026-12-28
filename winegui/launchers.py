"""Entries in the desktop's app menu, and starting programs."""
import os
import shutil
import subprocess
import sys
import time

from . import environment, lnk, paths, pe, wine
from .i18n import tr

BATCH = (".bat", ".cmd")


def _command():
    """How to start Wine GUI itself from a launcher."""
    installed = shutil.which("wine-gui")
    return installed or f"{sys.executable} {paths.ROOT / 'wine-gui'}"


def _file(app, index):
    return paths.applications() / (f"wine-gui-{app.id}.desktop" if index == 0 else f"wine-gui-{app.id}-{index}.desktop")


def _text(value):
    return value.replace("\\", "\\\\").replace("\n", " ")


def update(app):
    remove(app)
    if not app.menu:
        return
    paths.applications().mkdir(parents=True, exist_ok=True)
    for index, program in enumerate(app.programs):
        # Wine names windows after the .exe, and a console belongs to conhost.exe
        window = "conhost.exe" if _needs_console(app, program.path) else program.path.rsplit("\\", 1)[-1].lower()
        file = _file(app, index)
        file.write_text("\n".join([
            "[Desktop Entry]", "Type=Application",
            f"Name={_text(app.name if index == 0 else program.name)}",
            "Comment=Run with Wine GUI", "Comment[vi]=Chạy bằng Wine GUI",
            f"Exec={_command()} run {app.id}" + (f" {index}" if index else ""),
            f"Icon={app.program_icon(index) if app.program_icon(index).exists() else 'io.github.LongCX.WineGui'}",
            f"Categories={'Game;' if app.kind == 'game' else 'Utility;'}",
            f"StartupWMClass={window}", "StartupNotify=true", ""]), encoding="utf-8")
    _refresh()


def remove(app):
    for file in paths.applications().glob(f"wine-gui-{app.id}*.desktop"):
        if file.name == f"wine-gui-{app.id}.desktop" or file.stem.removeprefix(f"wine-gui-{app.id}-").isdigit():
            file.unlink()
    _refresh()


def _refresh():
    if shutil.which("update-desktop-database") and paths.applications().is_dir():
        subprocess.run(["update-desktop-database", str(paths.applications())], stderr=subprocess.DEVNULL)


def _needs_console(app, path):
    return path.lower().endswith(BATCH) or pe.is_console(wine.unix_path(app.prefix, path))


def _arguments(app, path, arguments, name):
    """(what to tell Wine, variables for it) to run a file."""
    if path.lower().endswith(".lnk"):
        return ["start", "/wait", path], {}
    if not _needs_console(app, path):
        return [path, *lnk.split_arguments(arguments)], {}
    variables = {"WINEGUI_NAME": name, "WINEGUI_PROGRAM": path, "WINEGUI_ARGUMENTS": arguments}
    if path.lower().endswith(BATCH):
        variables["WINEGUI_BATCH"] = "1"
    elif not path.lower().endswith("\\cmd.exe"):
        # Windows closes the window together with the program, but most of this kind want arguments and say so in the last moment
        variables["WINEGUI_HINT"] = tr("The program has ended. You can type further commands, or close this window.")
    return ["wineconsole", "cmd", "/k", wine.windows_path(paths.DATA / "console.cmd")], variables


def command(app, index=0):
    """(arguments, working folder, variables) that start a program."""
    program = app.programs[index]
    file = wine.unix_path(app.prefix, program.path)
    arguments, variables = _arguments(app, program.path, program.arguments, app.name if index == 0 else program.name)
    folder = wine.unix_path(app.prefix, program.folder) if program.folder else file.parent
    if not folder.is_dir():
        folder = file.parent if file.parent.is_dir() else app.prefix
    line = [wine.loader(), *arguments]
    if app.kind == "game" and shutil.which("gamemoderun"):
        line.insert(0, "gamemoderun")
    return line, folder, variables


def start(app, index=0):
    """Start a program and return its process."""
    environment.make_current(app)
    line, folder, variables = command(app, index)
    with open(app.log, "wb") as log:
        log.write((" ".join([*(f"{name}={value}" for name, value in variables.items()), *line]) + "\n\n").encode())
        log.flush()
        env = wine.environment(app.prefix, app.language, {"WINEDEBUG": os.environ.get("WINEDEBUG", "fixme-all"), **variables})
        return subprocess.Popen(line, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)


def start_and_watch(app, index=0, seconds=8):
    """Start a program and wait for it. Returns its exit code if it failed right after the start, else 0."""
    second = app.running            # the program may just bring its window to the front and quit
    began = time.monotonic()
    code = start(app, index).wait()
    return code if time.monotonic() - began < seconds and not second else 0


def open_with(app, path):
    """Run one of Wine's own tools, or any other file, in the app's environment."""
    line, variables, folder = [path], {}, app.prefix / "drive_c"
    if "\\" in path:
        line, variables = _arguments(app, path, "", path.rsplit("\\", 1)[-1])
        folder = wine.unix_path(app.prefix, path).parent
    with open(app.log, "ab") as log:
        return subprocess.Popen([wine.loader(), *line], cwd=folder, env=wine.environment(app.prefix, app.language, variables),
                                stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)


