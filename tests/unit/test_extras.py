import struct
import subprocess

import pytest

from winegui import extras, fix, library, paths, registry, wine
from winegui.library import Program
from test_needs import build, needs_mingw

FONTS = r"HKLM\Software\Microsoft\Windows NT\CurrentVersion\Fonts"
OVERRIDES = r"HKCU\Software\Wine\DllOverrides"


@pytest.fixture
def app(tmp_path, monkeypatch):
    prefix = tmp_path / "prefix"
    for folder in ("windows/system32", "windows/syswow64", "windows/Fonts", "Program Files/X"):
        (prefix / "drive_c" / folder).mkdir(parents=True)
    (prefix / "dosdevices").mkdir()
    (prefix / "dosdevices/c:").symlink_to("../drive_c")
    for file in ("system.reg", "user.reg"):
        (prefix / file).write_text("WINE REGISTRY Version 2\n#arch=win64\n")
    for bits, folder in (("64", "x86_64-windows"), ("32", "i386-windows")):
        (tmp_path / "wine" / folder).mkdir(parents=True)
        (tmp_path / "wine" / folder / "riched20.dll").write_text(f"Wine {bits}")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setattr(library.App, "prefix", prefix)
    monkeypatch.setattr(wine, "library_folder", lambda arch: tmp_path / "wine" / f"{arch}-windows")
    monkeypatch.setattr(wine, "version", lambda: (11, 0))
    monkeypatch.setattr(wine, "wait_until_idle", lambda prefix: None)
    calls = []
    monkeypatch.setattr(wine, "run", lambda prefix, *args, **_: calls.append(args) or subprocess.CompletedProcess(args, 0))
    app = library.new("X")
    app.programs = [Program("X", "C:\\Program Files\\X\\x.exe")]
    app.calls = calls
    return app


def font(folder, file, family, style="Regular"):
    """One of our fonts, called something else and no longer marked as ours."""
    data = fix.named((paths.fonts() / "arial.ttf").read_bytes(), family, style)
    ours = f"{fix.OURS};".encode("utf-16-be")
    (folder / file).write_bytes(data.replace(ours, "Another;".encode("utf-16-be")))
    return folder / file


def test_a_font_becomes_part_of_the_environment(app, tmp_path):
    names = extras.add_fonts(app, [font(tmp_path, "Chu Viet.TTF", "Chữ Việt"), font(tmp_path, "cvb.ttf", "Chữ Việt", "Bold")])
    assert names == ["Chữ Việt", "Chữ Việt Bold"]
    assert (app.prefix / "drive_c/windows/Fonts/chu viet.ttf").exists()
    assert registry.read(app.prefix, FONTS, "Chữ Việt (TrueType)") == "chu viet.ttf"
    assert library.load(app.id).fonts == {"chu viet.ttf": "Chữ Việt", "cvb.ttf": "Chữ Việt Bold"}
    extras.remove_font(app, "chu viet.ttf")
    assert not (app.prefix / "drive_c/windows/Fonts/chu viet.ttf").exists()
    assert registry.read(app.prefix, FONTS, "Chữ Việt (TrueType)") is None and list(app.fonts) == ["cvb.ttf"]


def test_the_real_font_takes_the_place_of_ours(app, tmp_path):
    fix.apply(app.prefix)
    arial = app.prefix / "drive_c/windows/Fonts/arialbd.ttf"
    assert fix.is_ours(arial)
    extras.add_fonts(app, [font(tmp_path, "Arial that dam.ttf", "Arial", "Bold")])
    assert not fix.is_ours(arial) and registry.read(app.prefix, FONTS, "Arial Bold (TrueType)") == "arialbd.ttf"
    fix.apply(app.prefix)
    assert not fix.is_ours(arial)
    extras.remove_font(app, "arialbd.ttf")
    assert fix.is_ours(arial) and registry.read(app.prefix, FONTS, "Arial Bold (TrueType)") == "arialbd.ttf"


def test_fonts_with_a_dot_in_front(app, tmp_path):
    """Wine ignores them, and they are what old Vietnamese programs use."""
    fix.apply(app.prefix)
    old = r"HKCU\Software\Wine\Fonts\Replacements"
    folder = app.prefix / "drive_c/windows/Fonts"
    assert registry.read(app.prefix, old, ".VnTime") == "VnTime" and registry.read(app.prefix, old, ".VnCentury SchoolbookH") == "VnTimeH"
    assert extras.add_fonts(app, [font(tmp_path, "THOI.TTF", ".VnTime"), font(tmp_path, "koala.ttf", ".VnKoala")]) == [".VnTime", ".VnKoala"]
    assert fix.names((folder / "vntime.ttf").read_bytes())[1] == "VnTime" and not fix.is_ours(folder / "vntime.ttf")
    assert registry.read(app.prefix, old, ".VnKoala") == "VnKoala" and fix.names((folder / "koala.ttf").read_bytes())[4] == "VnKoala"
    extras.remove_font(app, "vntime.ttf")
    assert fix.is_ours(folder / "vntime.ttf")


def test_what_is_no_font_is_refused(app, tmp_path):
    (tmp_path / "x.ttf").write_text("không phải font")
    with pytest.raises(extras.Refused) as error:
        extras.add_fonts(app, [tmp_path / "x.ttf"])
    assert "x.ttf" in str(error.value) and app.fonts == {}


def test_collections_of_fonts(app, tmp_path):
    one = font(tmp_path, "1.ttf", "Một").read_bytes()
    two = font(tmp_path, "2.ttf", "Hai").read_bytes()
    start = 20
    moved = []
    for data, offset in ((one, start), (two, start + len(one))):
        data = bytearray(data)
        for i in range(struct.unpack_from(">H", data, 4)[0]):
            at = 12 + 16 * i + 8
            struct.pack_into(">I", data, at, struct.unpack_from(">I", data, at)[0] + offset)
        moved.append(bytes(data))
    (tmp_path / "bo.ttc").write_bytes(struct.pack(">4sIIII", b"ttcf", 0x10000, 2, start, start + len(one)) + b"".join(moved))
    assert extras.add_fonts(app, [tmp_path / "bo.ttc"]) == ["Một & Hai"]
    assert registry.read(app.prefix, FONTS, "Một & Hai (TrueType)") == "bo.ttc"


@needs_mingw
def test_a_library_goes_where_programs_of_its_size_look(app, tmp_path):
    for bits, folder in ((32, "syswow64"), (64, "system32")):
        (tmp_path / str(bits)).mkdir()
        extras.add_library(app, build(tmp_path / str(bits), f"Extra{bits}.dll", bits=bits, code="int g(void) { return 0; }"))
        assert (app.prefix / f"drive_c/windows/{folder}/extra{bits}.dll").exists()
    assert library.load(app.id).libraries == {"extra32.dll": [32], "extra64.dll": [64]}
    assert registry.read(app.prefix, OVERRIDES, "extra32") is None and app.calls == []


@needs_mingw
def test_one_library_in_both_sizes(app, tmp_path):
    files = [app.prefix / "drive_c/windows" / folder / "both.dll" for folder in ("system32", "syswow64")]
    for bits in (32, 64):
        (tmp_path / str(bits)).mkdir()
        extras.add_library(app, build(tmp_path / str(bits), "both.dll", bits=bits, code="int g(void) { return 0; }"))
    assert app.libraries == {"both.dll": [32, 64]} and all(f.exists() for f in files)
    extras.remove_library(app, "both.dll")
    assert app.libraries == {} and not any(f.exists() for f in files)


@needs_mingw
def test_a_library_replaces_the_one_of_wine_and_leaves_it_whole(app, tmp_path):
    original = tmp_path / "wine/x86_64-windows/riched20.dll"
    link = app.prefix / "drive_c/windows/system32/riched20.dll"
    link.symlink_to(original)
    extras.add_library(app, build(tmp_path, "RICHED20.DLL", code="int g(void) { return 0; }"))
    assert original.read_text() == "Wine 64" and not link.is_symlink() and link.read_bytes()[:2] == b"MZ"
    assert registry.read(app.prefix, OVERRIDES, "riched20") == "native,builtin"
    extras.remove_library(app, "riched20.dll")
    assert link.read_text() == "Wine 64" and registry.read(app.prefix, OVERRIDES, "riched20") is None and app.libraries == {}


@needs_mingw
def test_controls_are_registered(app, tmp_path):
    code = "__declspec(dllexport) int __stdcall DllRegisterServer(void) { return 0; }"
    build(tmp_path, "x.dll", bits=32, code=code).rename(tmp_path / "Nut.ocx")
    extras.add_library(app, tmp_path / "Nut.ocx")
    assert app.calls == [("C:\\windows\\syswow64\\regsvr32.exe", "/s", "C:\\windows\\syswow64\\nut.ocx")]


@needs_mingw
def test_libraries_that_must_not_be_replaced(app, tmp_path):
    for name in ("kernel32.dll", "ntdll.dll", "USER32.dll"):
        with pytest.raises(extras.Refused):
            extras.add_library(app, build(tmp_path, name, code="int g(void) { return 0; }"))
    with pytest.raises(extras.Refused):
        extras.add_library(app, build(tmp_path, "x.exe"))
    (tmp_path / "y.dll").write_text("không phải DLL")
    with pytest.raises(extras.Refused):
        extras.add_library(app, tmp_path / "y.dll")
    assert app.libraries == {}


def test_nothing_changes_while_the_app_runs(app, tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "in_use", lambda prefix: True)
    monkeypatch.setattr(registry, "LINGERS", 0.2)
    with pytest.raises(registry.Busy):
        extras.add_fonts(app, [font(tmp_path, "a.ttf", "A")])
    assert not (app.prefix / "drive_c/windows/Fonts/a.ttf").exists()
