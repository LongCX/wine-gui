import shutil, struct, subprocess
import pytest
from winegui import environment, library, lnk, pe, setup
from winegui.library import Program
from test_pe import ico


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    return tmp_path


def test_library_keeps_apps_and_ids_apart():
    a, b = library.new("Đồ hoạ Máy tính"), library.new("Đồ hoạ Máy tính", "game")
    assert (a.id, b.id) == ("do-hoa-may-tinh", "do-hoa-may-tinh-2")
    assert library.all_apps() == []                 # not installed yet
    b.programs = [Program("Vẽ", "C:\\ve.exe", "--x")]
    b.save()
    again = library.load(b.id)
    assert again == b and again.programs[0].arguments == "--x" and library.all_apps() == [b]
    b.delete()
    assert library.all_apps() == [] and not b.folder.exists()


def test_cut_off_installations_are_cleaned_up(monkeypatch):
    done, cut_off, busy = library.new("Xong"), library.new("Dở"), library.new("Đang cài")
    done.programs = [Program("x", "C:\\x.exe")]
    done.save()
    monkeypatch.setattr(library.registry, "in_use", lambda prefix: prefix == busy.prefix)
    library.remove_leftovers()
    assert done.folder.exists() and busy.folder.exists() and not cut_off.folder.exists()


def test_apps_from_a_newer_version_still_load():
    app = library.new("X")
    file = app.folder / "app.json"
    file.write_text(file.read_text().replace('"id"', '"later": 1, "id"'))
    assert library.load(app.id).name == "X"


def make_lnk(target, name="x", arguments="", folder="", icon="", icon_index=0):
    """The parts of a .lnk that programs' installers write."""
    wide = target.encode("utf-16-le") + b"\0\0"
    ansi = target.encode("cp1252", "replace") + b"\0"
    header = 0x24
    local, suffix = header, header + len(ansi)
    local_wide = suffix + 1
    suffix_wide = local_wide + len(wide)
    size = suffix_wide + 2
    info = struct.pack("<9I", size, header, 1, 0, local, 0, suffix, local_wide, suffix_wide) + ansi + b"\0" + wide + b"\0\0"
    strings = b"".join(struct.pack("<H", len(t)) + t.encode("utf-16-le") for t in (folder, arguments, *[icon] * bool(icon)))
    header = struct.pack("<I16sI", 0x4C, b"\1\x14\2\0\0\0\0\0\xc0\0\0\0\0\0\0F", 2 | 0x10 | 0x20 | 0x40 * bool(icon) | 0x80)
    return (header.ljust(0x38, b"\0") + struct.pack("<i", icon_index)).ljust(0x4C, b"\0") + info + strings


def test_reads_shortcuts(tmp_path):
    (tmp_path / "Trò chơi.lnk").write_bytes(make_lnk("C:\\Trò chơi\\game.exe", arguments='-lang "tiếng Việt"', folder="C:\\Trò chơi"))
    s = lnk.read(tmp_path / "Trò chơi.lnk")
    assert (s.name, s.target, s.folder) == ("Trò chơi", "C:\\Trò chơi\\game.exe", "C:\\Trò chơi")
    assert lnk.split_arguments(s.arguments) == ["-lang", "tiếng Việt"]
    (tmp_path / "bad.lnk").write_bytes(b"L\0\0\0")
    assert lnk.read(tmp_path / "bad.lnk").target == ""


@pytest.mark.parametrize("line, parts", [
    ("", []), ("a b", ["a", "b"]), ('"a b" c', ["a b", "c"]), (r'"C:\a\\" x', ["C:\\a\\", "x"]), (r"C:\a\b", [r"C:\a\b"]), (r'\"a\"', ['"a"']), ('"" z', ["", "z"])])
def test_splits_arguments_like_windows(line, parts):
    assert lnk.split_arguments(line) == parts


@pytest.fixture
def prefix(tmp_path):
    drive = tmp_path / "prefix/drive_c"
    for folder in ("Program Files/Common Files/x", "Program Files (x86)", "ProgramData/Microsoft/Windows/Start Menu/Programs/Zalo", "users/an/Desktop", "windows"):
        (drive / folder).mkdir(parents=True)
    (tmp_path / "prefix/dosdevices").mkdir()
    (tmp_path / "prefix/dosdevices/c:").symlink_to("../drive_c")
    return tmp_path / "prefix"


def put(prefix, path, data=b"MZ"):
    file = prefix / "drive_c" / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(data)
    return file


def test_finds_new_shortcuts_but_not_uninstallers(prefix):
    put(prefix, "Program Files/Cũ/cu.exe")
    put(prefix, "users/an/Desktop/Cũ.lnk", make_lnk("C:\\Program Files\\Cũ\\cu.exe"))
    before = setup.snapshot(prefix)
    put(prefix, "Program Files/Zalo/Zalo.exe")
    put(prefix, "Program Files/Zalo/unins000.exe")
    menu = "ProgramData/Microsoft/Windows/Start Menu/Programs/Zalo/"
    put(prefix, menu + "Zalo.lnk", make_lnk("C:\\Program Files\\Zalo\\Zalo.exe", folder="C:\\Program Files\\Zalo"))
    put(prefix, menu + "Uninstall Zalo.lnk", make_lnk("C:\\Program Files\\Zalo\\unins000.exe"))
    put(prefix, menu + "Zalo Website.lnk", make_lnk("https://zalo.me"))
    put(prefix, "users/an/Desktop/Zalo.lnk", make_lnk("C:\\Program Files\\Zalo\\Zalo.exe"))
    found = setup.find_programs(prefix, before, "Zalo")
    assert found == [Program("Zalo", "C:\\Program Files\\Zalo\\Zalo.exe", "", "C:\\Program Files\\Zalo")]


def test_best_name_comes_first(prefix):
    before = setup.snapshot(prefix)
    menu = "ProgramData/Microsoft/Windows/Start Menu/Programs/"
    for name, exe in (("Bảng tính", "calc.exe"), ("Soạn thảo Văn phòng", "writer.exe")):
        put(prefix, f"Program Files/VP/{exe}")
        put(prefix, menu + name + ".lnk", make_lnk(f"C:\\Program Files\\VP\\{exe}"))
    assert [p.name for p in setup.find_programs(prefix, before, "Văn phòng 2026")] == ["Soạn thảo Văn phòng", "Bảng tính"]


def test_without_shortcuts_the_likeliest_new_program(prefix):
    before = setup.snapshot(prefix)
    real = b"MZ" + bytes(58) + struct.pack("<I", 64) + b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, 0, 0, 0, 0, 0, 0)
    put(prefix, "Program Files (x86)/7z/7zFM.exe", real)
    put(prefix, "Program Files (x86)/7z/Uninstall.exe", real)
    put(prefix, "Program Files/Common Files/x/service.exe", real)
    assert [p.path for p in setup.find_programs(prefix, before, "7z")] == ["C:\\Program Files (x86)\\7z\\7zFM.exe"]


def test_reads_the_icon_of_a_shortcut(tmp_path):
    (tmp_path / "x.lnk").write_bytes(make_lnk("C:\\x.bat", icon="C:\\Trò chơi\\Biểu tượng.dll", icon_index=-3))
    shortcut = lnk.read(tmp_path / "x.lnk")
    assert (shortcut.target, shortcut.icon, shortcut.icon_index) == ("C:\\x.bat", "C:\\Trò chơi\\Biểu tượng.dll", -3)


@pytest.mark.parametrize("installer, program, name", [
    ("supertux", "SuperTux", "SuperTux"),
    ("OpenTTD Installer for Windows", "OpenTTD", "OpenTTD"),
    ("7-Zip", "7-Zip File Manager", "7-Zip"),
    ("Bộ Văn phòng 2026", "Soạn thảo", "Bộ Văn phòng 2026"),
    ("Trò chơi", "游戏", "Trò chơi"),
])
def test_the_program_may_know_its_name_better_than_the_installer(installer, program, name):
    assert setup.better_name(installer, program) == name


def width(png):
    return struct.unpack(">I", png.read_bytes()[16:20])[0]


@pytest.fixture
def installed(prefix, monkeypatch):
    """An app that lives in `prefix`."""
    monkeypatch.setattr(library.App, "prefix", prefix)
    return library.new("X")


def test_an_icon_comes_from_the_shortcut_first(installed, prefix):
    put(prefix, "Program Files/X/app.bat")
    put(prefix, "Program Files/X/khac.ico", ico([32]))
    put(prefix, "ProgramData/Microsoft/Windows/Start Menu/Programs/X.lnk", make_lnk("C:\\Program Files\\X\\app.bat", icon="C:\\Program Files\\X\\khac.ico"))
    put(prefix, "Program Files/X/x.ico", ico([48]))
    setup.finish(installed, [Program("X", "C:\\Program Files\\X\\app.bat")])
    assert width(installed.icon) == 32


def test_an_icon_file_near_the_program_is_better_than_none(installed, prefix):
    put(prefix, "Program Files/SuperTux/bin/supertux2.exe")
    put(prefix, "Program Files/SuperTux/bin/uninstall.ico", ico([16]))
    put(prefix, "Program Files/SuperTux/supertux-nightly.ico", ico([24]))
    put(prefix, "Program Files/SuperTux/supertux.ico", ico([48]))
    setup.finish(installed, [Program("SuperTux", "C:\\Program Files\\SuperTux\\bin\\supertux2.exe")])
    assert width(installed.icon) == 48


def test_no_icon_at_all_is_fine(installed, prefix):
    put(prefix, "Program Files/X/x.exe")
    put(prefix, "Program Files/X/uninstall.ico", ico([16]))
    setup.finish(installed, [Program("X", "C:\\Program Files\\X\\x.exe")])
    assert not installed.icon.exists()


def test_shortcut_only_windows_can_resolve_is_kept(prefix):
    before = setup.snapshot(prefix)
    menu = "ProgramData/Microsoft/Windows/Start Menu/Programs/"
    put(prefix, menu + "Word.lnk", b"L\0\0\0" + bytes(80))
    found = setup.find_programs(prefix, before, "Word")
    assert found[0].path.endswith("\\Start Menu\\Programs\\Word.lnk")


@pytest.mark.skipif(not shutil.which("x86_64-w64-mingw32-gcc"), reason="needs mingw-w64")
def test_dropping_debug_data_leaves_a_valid_library(tmp_path):
    (tmp_path / "x.c").write_text("__declspec(dllexport) int answer(void) { return 42; }")
    subprocess.run(["x86_64-w64-mingw32-gcc", "-gdwarf", "-shared", "-o", "x.dll", "x.c"], cwd=tmp_path, check=True)
    file = tmp_path / "x.dll"
    data = bytearray(file.read_bytes())
    data[0x40:0x50] = b"Wine builtin DLL"
    file.write_bytes(data)
    environment._drop_debug_data(file)
    assert file.stat().st_size < len(data) / 2
    out = subprocess.run(["x86_64-w64-mingw32-objdump", "-h", "-p", file], capture_output=True, text=True, check=True).stdout
    assert ".debug" not in out and "answer" in out
    assert pe.read(tmp_path / "x.dll").bits == 64
    size = file.stat().st_size
    environment._drop_debug_data(file)
    assert file.stat().st_size == size


@pytest.fixture
def flow(tmp_path, monkeypatch):
    """Runs an installation in which only the order of things is real."""
    log, lacking, busy = [], {}, []

    def create(app):
        log.append("create")
        (app.prefix / "drive_c/windows/syswow64").mkdir(parents=True)
        (app.prefix / "dosdevices").mkdir()
        (app.prefix / "dosdevices/z:").symlink_to("/")
    monkeypatch.setattr(setup.environment, "create", create)
    monkeypatch.setattr(setup.environment, "prepare", lambda app: log.append("fix"))
    monkeypatch.setattr(setup.environment, "slim", lambda prefix: log.append("slim"))
    monkeypatch.setattr(setup.Setup, "_run_installer", lambda self, info: log.append("installer") or "")
    monkeypatch.setattr(setup, "find_programs", lambda prefix, before, name: [Program("Bảng tính", "C:\\calc.exe")])
    monkeypatch.setattr(setup.wine, "register", lambda prefix, bits, *files: log.append(files))
    monkeypatch.setattr(setup.needs, "components", lambda app, programs: lacking.get(programs[0].path, []) if programs else [])
    monkeypatch.setattr(setup.registry, "in_use", lambda prefix: bool(busy))

    def install(app, component, progress=None, programs=None):
        log.append(component)
        busy.append("Wine stays for a few seconds")
        if component == "vb6run":
            raise setup.components.Failed("không có mạng")
        app.components.append(component)
    monkeypatch.setattr(setup.components, "install", install)

    def run(installer, wanted=()):
        file = tmp_path / "x.exe"
        file.touch()
        programs, problems = setup.Setup(library.new("X"), file, info=pe.Info(file, "X", 32, installer=installer)).run(wanted)
        return [p.name for p in programs], problems
    run.log, run.lacking, run.busy, run.file = log, lacking, busy, "Z:" + str(tmp_path / "x.exe").replace("/", "\\")
    return run


def test_what_is_missing_is_added_after_the_installer(flow):
    flow.lacking["C:\\calc.exe"] = ["vcrun2010", "vb6run", "vcrun2008"]
    assert flow(True, ["dxvk"]) == (["Bảng tính"], ["không có mạng"])
    assert flow.log == ["create", "fix", "dxvk", "installer", "vcrun2010", "vb6run", "vcrun2008", "slim"]


def test_an_installer_can_need_something_itself(flow):
    flow.lacking[flow.file] = ["mono", "mfc42"]
    flow(True, ["mono"])
    assert flow.log == ["create", "fix", "mono", "mfc42", "installer", "slim"]


SAID = 'err:module:import_dll Library MFC42.DLL (which is needed by L"C:\\\\windows\\\\system32\\\\wheel.ocx") not found\n'


def test_an_installer_that_gave_up_gets_another_chance(flow, monkeypatch):
    """Every Windows has some libraries that Wine lacks, so installers do not bring them."""
    def installer(self, info):
        flow.log.append("installer")
        return "" if "mfc42" in flow.log else SAID
    monkeypatch.setattr(setup.Setup, "_run_installer", installer)
    monkeypatch.setattr(setup, "find_programs", lambda *_: [Program("X", "C:\\calc.exe")] if "mfc42" in flow.log and flow.log[-1] == "installer" else [])
    assert flow(True) == (["X"], [])
    assert flow.log == ["create", "fix", "installer", "mfc42", "installer", "slim"]


def test_an_installer_is_not_repeated_in_vain(flow, monkeypatch):
    monkeypatch.setattr(setup.Setup, "_run_installer", lambda self, info: flow.log.append("installer") or SAID.replace("MFC42", "MSVBVM60"))
    monkeypatch.setattr(setup, "find_programs", lambda *_: [])
    assert flow(True) == ([], ["không có mạng"]) and flow.log.count("installer") == 1


def test_what_failed_is_not_tried_twice(flow, monkeypatch):
    flow.lacking["C:\\calc.exe"] = ["vb6run"]
    monkeypatch.setattr(setup.Setup, "_run_installer", lambda self, info: SAID.replace("MFC42", "MSVBVM60"))
    assert flow(True) == (["Bảng tính"], ["không có mạng"]) and flow.log.count("vb6run") == 1


def test_what_an_installer_could_not_register_is_done_later(flow, monkeypatch):
    """The user told it to go on without."""
    monkeypatch.setattr(setup.Setup, "_run_installer", lambda self, info: flow.log.append("installer") or SAID)
    flow(True)
    assert flow.log == ["create", "fix", "installer", "mfc42", ("C:\\windows\\system32\\wheel.ocx",), "slim"]


def test_a_program_without_an_installer_is_looked_at_too(flow):
    flow.lacking[flow.file] = ["vcrun2010"]
    assert flow(False) == (["X"], []) and flow.log == ["create", "fix", "vcrun2010", "slim"]


def test_nothing_is_installed_under_a_program_that_runs_already(flow, monkeypatch):
    flow.lacking["C:\\calc.exe"] = ["vcrun2010"]
    monkeypatch.setattr(setup.Setup, "_run_installer", lambda self, info: flow.busy.append("the program") or self.go_on.set() or "")
    _, problems = flow(True)
    assert "vcrun2010" not in flow.log and "Visual C++ 2010" in problems[0]


@pytest.mark.parametrize("chosen, language", [("auto", "old"), ("ja", "ja")])
def test_a_program_for_old_vietnamese_fonts(flow, tmp_path, monkeypatch, chosen, language):
    """It gets a Western Windows by itself, unless the user wanted something else."""
    monkeypatch.setattr(setup.environment, "settings", lambda app: flow.log.append(app.language))
    file = tmp_path / "x.exe"
    file.write_bytes(b"..VnTime.")
    installation = setup.Setup(library.new("X", language=chosen), file, info=pe.Info(file, "X", 32, installer=False))
    installation.run()
    assert installation.app.language == language and installation.old_encoding == "TCVN3" and flow.log[-1] == ("old" if chosen == "auto" else "slim")


def test_two_apps_do_not_get_the_same_name():
    """A firewall, for one, asks about them by name."""
    def add(name, file=None):
        app = library.new(library.unique_name(name, file))
        app.programs = [Program(name, "C:\\x.exe")]
        app.save()
        return app.name
    assert add("PuTTY suite", "/x/putty.exe") == "PuTTY suite"
    assert add("PuTTY suite", "/x/psftp.exe") == "PuTTY suite (psftp)"
    assert add("putty SUITE", "/y/psftp.exe") == "putty SUITE (2)"
    assert add("KeePass", "/x/KeePass.exe") == "KeePass" and add("KeePass", "/x/KeePass.exe") == "KeePass (2)" and add("KeePass", "/x/KeePass.exe") == "KeePass (3)"
    assert add("7-Zip") == "7-Zip" and add("7-Zip") == "7-Zip (2)"               # an installer: its file is called setup or the like
    assert library.unique_name("7-Zip", but=library.all_apps()[0]) == "7-Zip"    # it may keep its own


def test_removing_an_app_keeps_the_users_own_files(tmp_path, monkeypatch):
    """Wine links Documents and others to the real folders."""
    monkeypatch.setattr(setup.wine, "stop", lambda prefix: None)
    documents = tmp_path / "home/Documents"
    documents.mkdir(parents=True)
    (documents / "thesis.txt").write_text("important")
    app = library.new("X")
    user = app.prefix / "drive_c/users/an"
    user.mkdir(parents=True)
    (user / "Documents").symlink_to(documents)
    (app.prefix / "dosdevices").mkdir()
    (app.prefix / "dosdevices/z:").symlink_to("/")
    setup.remove(app)
    assert not app.folder.exists() and (documents / "thesis.txt").read_text() == "important"


def test_shortcut_that_lost_vietnamese_letters(tmp_path):
    (tmp_path / "dosdevices").mkdir()
    (tmp_path / "drive_c/Program Files/Sổ Thu Chi").mkdir(parents=True)
    (tmp_path / "dosdevices/c:").symlink_to("../drive_c")
    assert setup._as_on_disk(tmp_path, "C:\\Program Files\\S? Thu Chi\\app.exe") == "C:\\Program Files\\Sổ Thu Chi\\app.exe"
    assert setup._as_on_disk(tmp_path, "C:\\Program Files\\K? To?n\\app.exe") == "C:\\Program Files\\K? To?n\\app.exe"
