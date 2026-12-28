"""wine-gui: the interface, and the commands that launchers and scripts use."""
import argparse
import shutil
import subprocess
import sys

from . import __version__, components, fix, launchers, library, needs, registry
from .i18n import tr


def _notify(title, text):
    print(f"{title}: {text}", file=sys.stderr)
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "Wine GUI", "-i", "io.github.LongCX.WineGui", title, text])


def run(app_id, index=0):
    try:
        app = library.load(app_id)
        app.programs[index]
    except (OSError, ValueError, IndexError):
        _notify(tr("App not found"), tr("It may have been removed. Open Wine GUI to see the list."))
        return 1
    try:
        code = launchers.start_and_watch(app, index)
    except OSError as error:
        _notify(tr("Could not open {0}").format(app.name), str(error))
        return 1
    if code:
        names, files = needs.after_a_failure(app)
        if lacking := [*map(components.title, names), *files]:
            _notify(tr("{0} is missing {1}").format(app.name, ', '.join(lacking)), tr("Open Wine GUI, pick the app and go to Libraries and fonts."))
        else:
            _notify(tr("{0} closed unexpectedly").format(app.name), tr("Open Wine GUI, pick the app and read its log."))
    return code


def apply_fix(folder):
    if not fix.is_prefix(folder):
        print(tr("{0} is not a Wine environment (drive_c or system.reg is missing).").format(folder), file=sys.stderr)
        return 1
    try:
        fonts = fix.apply(folder)
    except registry.Busy:
        print(tr("Close every Windows program in this environment first."), file=sys.stderr)
        return 1
    print(tr("Added {0} fonts and the language settings to {1}.").format(len(fonts), folder))
    return 0


def main():
    parser = argparse.ArgumentParser(prog="wine-gui", description=tr("Install and run Windows programs and games on Linux."),
                                     epilog=tr("Commands: run ID [NUMBER] opens an installed app, list shows them, fix FOLDER adds the language fix to an existing Wine environment."))
    parser.add_argument("--version", action="version", version=f"Wine GUI {__version__}")
    parser.add_argument("arguments", nargs="*", metavar=tr("FILE or COMMAND"))
    arguments = parser.parse_args().arguments
    match arguments:
        case ["run", app_id]:
            return run(app_id)
        case ["run", app_id, index] if index.isdigit():
            return run(app_id, int(index))
        case ["list"]:
            for app in library.all_apps():
                print(f"{app.id}\t{app.name}")
            return 0
        case ["fix", folder]:
            return apply_fix(folder)
    from .ui import application
    return application.main(arguments)


if __name__ == "__main__":
    sys.exit(main())
