import json
import pytest
from winegui import environment, fix, launchers, library, registry, wine
from winegui.library import Program


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    return tmp_path


@pytest.fixture
def app(monkeypatch):
    app = library.new("X")
    (app.prefix / "drive_c/windows/system32").mkdir(parents=True)
    (app.prefix / "system.reg").write_text("WINE REGISTRY Version 2\n#arch=win64\n")
    (app.prefix / "user.reg").write_text("WINE REGISTRY Version 2\n#arch=win64\n")
    monkeypatch.setattr(wine, "version", lambda: (11, 0))
    monkeypatch.setattr(wine, "library_folder", lambda arch: None)
    return app


@pytest.fixture
def linked(app, tmp_path, monkeypatch):
    """An environment that shares its libraries with a Wine that only root may change."""
    wines = tmp_path / "opt"
    wines.mkdir()
    folder = app.prefix / "drive_c/windows/system32"
    for name in ("mscoree.dll", "riched20.dll", "shell32.dll", "ole32.dll"):
        (wines / name).write_bytes(b"MZ".ljust(0x40, b"\0") + b"Wine builtin DLL" + name.encode().ljust(100, b"\0"))
        (folder / name).write_bytes((wines / name).read_bytes())
    monkeypatch.setattr(environment, "_library_folders", lambda prefix: [(folder, wines)])
    monkeypatch.setattr(environment.os, "access", lambda path, mode: False)
    return folder


def test_only_what_is_still_wines_becomes_a_link(app, linked):
    (linked / "ole32.dll").write_bytes(b"MZ".ljust((linked / "ole32.dll").stat().st_size, b"x"))       # an installer put its own there, as long as Wine's
    environment.slim(app.prefix)
    assert [f.name for f in sorted(linked.iterdir()) if f.is_symlink()] == ["shell32.dll"]


def test_installers_can_write_over_what_they_often_replace(app, linked, tmp_path):
    for file in list(linked.iterdir()):          # as version 1.0 left it
        file.unlink()
        file.symlink_to(tmp_path / "opt" / file.name)
    environment.make_replaceable(app.prefix)
    assert [f.name for f in sorted(linked.iterdir()) if f.is_symlink()] == ["ole32.dll", "shell32.dll"]
    assert (linked / "mscoree.dll").read_bytes() == (tmp_path / "opt/mscoree.dll").read_bytes()


@pytest.fixture
def boots(monkeypatch):
    calls = []
    monkeypatch.setattr(environment, "_wineboot", lambda app, option: calls.append(option))
    return calls


def test_a_new_wine_updates_an_environment_once(app, boots, monkeypatch):
    fix.apply(app.prefix)
    environment.make_current(app)
    assert boots == []
    monkeypatch.setattr(wine, "version", lambda: (12, 0))
    environment.make_current(app)
    environment.make_current(app)
    assert boots == ["-u"]


def test_a_new_wine_keeps_the_formats_for_old_programs(app, monkeypatch):
    formats = r"HKCU\Control Panel\International"
    monkeypatch.setattr(environment, "_wineboot", lambda app, option: registry.write(app.prefix, {formats: {"LocaleName": "vi-VN", "sShortDate": "dd/MM/yyyy"}}))
    app.language = "old"
    environment.make_current(app)
    assert registry.read(app.prefix, formats, "LocaleName") == "en-US" and registry.read(app.prefix, formats, "sShortDate") == "dd/MM/yyyy"


CRASHES = r"HKCU\Software\Wine\WineDbg"


def test_a_crashed_program_ends_without_waiting_for_the_user(app, monkeypatch):
    """Zalo starts its helper for calls again once that has ended, which Wine's message about the crash prevents."""
    monkeypatch.setattr(fix, "apply", lambda prefix: None)
    environment.prepare(app)
    assert registry.read(app.prefix, CRASHES, "ShowCrashDialog") == 0


def test_environments_from_before_get_that_too_unless_the_user_chose(app, boots):
    fix.apply(app.prefix)
    environment.make_current(app)
    assert boots == [] and registry.read(app.prefix, CRASHES, "ShowCrashDialog") == 0
    registry.write(app.prefix, {CRASHES: {"ShowCrashDialog": 1}})
    environment.make_current(app)
    assert registry.read(app.prefix, CRASHES, "ShowCrashDialog") == 1


def test_a_new_fix_does_not_restart_wine(app, boots):
    fix.apply(app.prefix)
    (app.prefix / fix.STAMP).write_text(json.dumps({"fingerprint": "old", "wine": [11, 0]}))
    environment.make_current(app)
    assert boots == [] and fix.is_current(app.prefix)


def test_libraries_of_a_wine_that_moved_are_linked_again(app, boots, tmp_path, monkeypatch):
    fix.apply(app.prefix)
    system32 = app.prefix / "drive_c/windows/system32"
    (system32 / "kernel32.dll").symlink_to("/gone/kernel32.dll")
    (system32 / "obsolete.dll").symlink_to("/gone/obsolete.dll")
    new = tmp_path / "new"
    new.mkdir()
    (new / "kernel32.dll").write_bytes(b"MZ" + bytes(100))
    monkeypatch.setattr(wine, "library_folder", lambda arch: new if arch == "x86_64" else None)
    environment.make_current(app)
    assert (system32 / "kernel32.dll").read_bytes() == b"MZ" + bytes(100) and not (system32 / "obsolete.dll").is_symlink()
    assert boots == ["-u"]


@pytest.fixture
def locales(monkeypatch):
    """Which locales the system has; returns the ones that were built."""
    built = []
    monkeypatch.setattr(wine, "has_locale", lambda name: name in ("en_US.UTF-8", "vi_VN.UTF-8") and name not in missing)
    monkeypatch.setattr(wine, "_build_locale", lambda name: built.append(name))
    monkeypatch.setattr(wine, "input_method", lambda: None)
    for name in ("LC_ALL", "LC_CTYPE", "LC_TIME", "LOCPATH"):
        monkeypatch.delenv(name, raising=False)
    missing = set()
    built.append(missing)
    return built


def test_vietnamese_code_page_without_changing_the_users_formats(app, locales, monkeypatch):
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    env = wine.environment(app.prefix)
    assert env["LC_CTYPE"] == "vi_VN.UTF-8" and env["LANG"] == "en_US.UTF-8" and "LC_ALL" not in env and "LOCPATH" not in env
    assert wine.environment(app.prefix, "ja")["LC_ALL"] == "ja_JP.UTF-8"


def test_programs_for_old_vietnamese_fonts_get_a_western_windows(app, locales, monkeypatch):
    """Their letters stand in the places of Western ones, and Wine converts what is typed by the language of the messages."""
    monkeypatch.setenv("LC_ALL", "vi_VN.UTF-8")
    env = wine.environment(app.prefix, "old")
    assert env["LANG"] == "vi_VN.UTF-8" and env["LC_CTYPE"] == env["LC_MESSAGES"] == "en_US.UTF-8" and "LC_ALL" not in env


def test_the_formats_of_the_user_stay_in_a_western_windows(app):
    formats = r"HKCU\Control Panel\International"
    registry.write(app.prefix, {formats: {"LocaleName": "vi-VN", "Locale": "0000042a", "sShortDate": "dd/MM/yyyy"}})
    app.language = "old"
    environment.settings(app)
    assert registry.read(app.prefix, formats, "LocaleName") == "en-US" and registry.read(app.prefix, formats, "sShortDate") == "dd/MM/yyyy"
    app.language = "auto"
    environment.settings(app)               # without the name Wine writes everything anew
    assert registry.read(app.prefix, formats, "LocaleName") is None
    registry.write(app.prefix, {formats: {"LocaleName": "en-US"}})
    environment.settings(app)               # that is what the user has
    assert registry.read(app.prefix, formats, "LocaleName") == "en-US"


def test_a_new_environment_starts_with_the_formats_of_the_user(app, monkeypatch):
    seen = []
    monkeypatch.setattr(wine, "environment", lambda prefix, language, extra: seen.append(language) or {})
    monkeypatch.setattr(wine, "loader", lambda: "true")
    monkeypatch.setattr(wine, "wait_until_idle", lambda prefix: None)
    monkeypatch.setattr(fix, "is_prefix", lambda prefix: bool(seen))
    app.language = "old"
    environment.create(app)
    assert seen == ["auto"]


def test_a_missing_locale_does_not_hide_the_others(app, locales, monkeypatch):
    """glibc ignores its archive of locales once LOCPATH is set, so all that are in use must be in our folder."""
    locales[0].add("vi_VN.UTF-8")
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    env = wine.environment(app.prefix)
    assert set(locales[1:]) == {"vi_VN.UTF-8", "en_US.UTF-8"} and env["LOCPATH"].startswith(str(wine.locale_dir()))


class Process:
    def wait(self):
        return 3


def test_wine_cleaning_up_is_no_open_program(app, tmp_path, monkeypatch):
    monkeypatch.setattr(wine, "PROC", tmp_path / "proc")
    monkeypatch.setattr(library.registry, "in_use", lambda prefix: True)

    def process(number, line, prefix=app.prefix):
        folder = tmp_path / "proc" / str(number)
        folder.mkdir(parents=True)
        (folder / "environ").write_bytes(f"HOME=/x\0WINEPREFIX={prefix}\0A=1".encode())
        (folder / "cmdline").write_bytes(line.encode())
    process(1, "C:\\windows\\system32\\services.exe")
    process(2, "/opt/wine/bin/wineserver")
    process(3, "C:\\windows\\system32\\explorer.exe\0/desktop")
    process(4, "")                                                  # has ended, no one asked for the result yet
    process(5, "C:\\Other\\other.exe", tmp_path / "another")
    process(6, "bash")
    assert not app.running and app.in_use
    process(7, "C:\\X\\Tính tiền.EXE\0x")
    process(8, "winecfg.exe")
    assert app.running and sorted(wine.open_programs(app.prefix)) == ["Tính tiền.EXE", "winecfg.exe"]


def test_failing_at_once_is_reported_unless_it_was_running_already(app, monkeypatch):
    app.programs = [Program("x", "C:\\x.exe")]
    monkeypatch.setattr(launchers, "start", lambda app, index: Process())
    running = []
    monkeypatch.setattr(library.registry, "in_use", lambda prefix: True)
    monkeypatch.setattr(wine, "open_programs", lambda prefix: running)
    assert launchers.start_and_watch(app) == 3
    running.append("x.exe")
    assert launchers.start_and_watch(app) == 0
