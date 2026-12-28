"""How programs are started. Those for the command line need a window that Wine only opens when it is asked to."""
import shutil
import subprocess

import pytest

from winegui import launchers, library, paths, wine
from winegui.library import Program

GCC = "x86_64-w64-mingw32-gcc"


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setattr(wine, "loader", lambda: "wine")
    app = library.new("PuTTY suite")
    (app.prefix / "drive_c/PuTTY").mkdir(parents=True)
    (app.prefix / "dosdevices").mkdir()
    (app.prefix / "dosdevices/c:").symlink_to("../drive_c")
    (app.prefix / "dosdevices/z:").symlink_to("/")
    return app


@pytest.fixture
def build(app, tmp_path):
    """A real program for windows or for the command line, in the app's environment."""
    if not shutil.which(GCC):
        pytest.skip("needs mingw-w64")

    def build(name, *flags):
        (tmp_path / "x.c").write_text("int main(void) { return 0; }")
        subprocess.run([GCC, *flags, "-o", app.prefix / "drive_c/PuTTY" / name, tmp_path / "x.c"], check=True)
        return Program(name, "C:\\PuTTY\\" + name, arguments='-P 22 "a & b"')
    return build


def test_a_program_with_windows_is_started_as_it_is(app, build):
    app.programs = [build("putty.exe", "-mwindows")]
    line, folder, variables = launchers.command(app)
    assert line == ["wine", "C:\\PuTTY\\putty.exe", "-P", "22", "a & b"] and folder.samefile(app.prefix / "drive_c/PuTTY") and variables == {}


def test_a_program_for_the_command_line_gets_a_window(app, build):
    app.programs = [build("psftp.exe")]
    line, _, variables = launchers.command(app)
    assert line[:4] == ["wine", "wineconsole", "cmd", "/k"] and wine.unix_path(app.prefix, line[4]).samefile(paths.DATA / "console.cmd")
    # not on the command line, where cmd would trip over & and the like
    assert variables["WINEGUI_PROGRAM"] == "C:\\PuTTY\\psftp.exe" and variables["WINEGUI_ARGUMENTS"] == '-P 22 "a & b"' and variables["WINEGUI_NAME"] == "PuTTY suite"


def test_which_windows_stay_open(app, build):
    """That of a program, to read what it said. A prompt needs no second one, and a batch file says itself when to wait."""
    app.programs = [build("psftp.exe"), build("cmd.exe"), Program("Chạy", "C:\\Program Files (x86)\\X\\chay.BAT")]
    program, prompt, batch = (launchers.command(app, n) for n in range(3))
    assert program[0] == prompt[0] == batch[0]
    assert "WINEGUI_HINT" in program[2] and not {"WINEGUI_HINT", "WINEGUI_BATCH"} & set(prompt[2]) and "WINEGUI_BATCH" in batch[2] and "WINEGUI_HINT" not in batch[2]


def test_the_wrapper_is_safe_for_names_with_special_characters():
    """%NAME% would be read again by cmd, so that a program called "x & del y" could do harm; !NAME! is not."""
    text = (paths.DATA / "console.cmd").read_bytes()
    assert text.isascii() and text.count(b"\r\n") == text.count(b"\n")
    assert b"%WINEGUI" not in text and b"enabledelayedexpansion" in text
    assert "data/console.cmd" in (paths.ROOT / "packaging/build-deb.sh").read_text()


def test_other_files_are_opened_the_same_way(app, build, monkeypatch):
    build("psftp.exe")
    started = []
    monkeypatch.setattr(wine, "environment", lambda prefix, language, extra=None: extra or {})
    monkeypatch.setattr(launchers.subprocess, "Popen", lambda line, **options: started.append((line, options)))
    file = app.prefix / "drive_c/PuTTY/psftp.exe"
    launchers.open_with(app, wine.windows_path(file))
    launchers.open_with(app, "winecfg")
    (console, options), (tool, _) = started
    assert console[1] == "wineconsole" and options["env"]["WINEGUI_NAME"] == "psftp.exe" and options["cwd"].samefile(file.parent) and tool == ["wine", "winecfg"]


def test_the_menu_knows_the_window_of_a_console(app, build):
    app.programs = [build("putty.exe", "-mwindows"), build("psftp.exe")]
    launchers.update(app)
    first, second = (launchers._file(app, n).read_text() for n in (0, 1))
    assert "StartupWMClass=putty.exe\n" in first and "StartupWMClass=conhost.exe\n" in second
