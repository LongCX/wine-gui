import json, shutil, subprocess
import pytest
from winegui import fix, paths, registry, runtime, wine


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    return tmp_path


@pytest.fixture
def prefix(tmp_path):
    prefix = tmp_path / "prefix"
    (prefix / "drive_c/windows/Fonts").mkdir(parents=True)
    (prefix / "user.reg").write_text("WINE REGISTRY Version 2\n#arch=win64\n")
    (prefix / "system.reg").write_text("WINE REGISTRY Version 2\n#arch=win64\n")
    return prefix


def test_every_font_file_exists_and_gets_its_windows_name(prefix):
    assert set(fix.apply(prefix)) == set(fix.FONT_FILES) == {f.name for f in paths.fonts().iterdir()}
    folder = prefix / "drive_c/windows/Fonts"
    names = fix.names((folder / "seguiemj.ttf").read_bytes())
    assert names[1] == names[4] == "Segoe UI Emoji" and "SIL Open Font License" in names[13]
    assert fix.names((folder / "arialbi.ttf").read_bytes())[4] == "Arial Bold Italic"
    assert fix._sum((folder / "arial.ttf").read_bytes()) == 0xB1B0AFBA       # the checksum of a whole font file
    assert registry.read(prefix, r"HKLM\Software\Microsoft\Windows NT\CurrentVersion\Fonts", "Segoe UI Bold (TrueType)") == "segoeuib.ttf"
    assert registry.read(prefix, r"HKCU\Software\Wine\Fonts\Replacements", "Segoe UI Light") == "Segoe UI"
    assert fix.is_current(prefix)


@pytest.mark.skipif(not shutil.which("fc-scan"), reason="needs fontconfig")
def test_renamed_fonts_are_valid(prefix):
    fix.apply(prefix)
    out = subprocess.run(["fc-scan", "-f", "%{family}|%{style}\n", str(prefix / "drive_c/windows/Fonts")], capture_output=True, text=True).stdout
    assert sorted(out.split("\n"))[1:] == sorted(f"{family}|{style}" for family, style in fix.FONT_FILES.values())


def test_a_real_windows_font_is_left_alone(prefix):
    real = prefix / "drive_c/windows/Fonts/ARIAL.TTF"
    real.write_bytes(fix.named((paths.fonts() / "arial.ttf").read_bytes(), "Arial", "Regular").replace("WineGui".encode("utf-16-be"), "Monotyp".encode("utf-16-be")))
    before = real.read_bytes()
    installed = fix.apply(prefix)
    assert real.read_bytes() == before and "arial.ttf" not in installed and "arialbd.ttf" in installed
    assert not (prefix / "drive_c/windows/Fonts/arial.ttf").exists()


def test_wine_does_not_take_our_fonts_off_the_list(prefix):
    external = r"HKCU\Software\Wine\Fonts\External Fonts"
    registry.write(prefix, {external: {"Tahoma (TrueType)": "Z:\\opt\\tahoma.ttf", "DejaVu Sans (TrueType)": "Z:\\usr\\DejaVuSans.ttf"}})
    fix.apply(prefix)
    assert registry.read(prefix, external, "Tahoma (TrueType)") is None
    assert registry.read(prefix, external, "DejaVu Sans (TrueType)") == "Z:\\usr\\DejaVuSans.ttf"


def test_applying_again_updates_our_own_fonts(prefix):
    fix.apply(prefix)
    (prefix / fix.STAMP).write_text(json.dumps({"fingerprint": "old"}))
    assert not fix.is_current(prefix)
    assert len(fix.apply(prefix)) == len(fix.FONT_FILES) and fix.is_current(prefix)


def fake_wine(folder):
    for file in ("bin/wine", "bin/wineserver", "share/wine/wine.inf", "lib/wine/x86_64-unix/ntdll.so", "lib/wine/x86_64-unix/wine", "lib/wine/x86_64-unix/win32u.so",
                 "lib/wine/x86_64-windows/gdi32.dll", "lib/wine/x86_64-windows/user32.dll", "lib/wine/i386-windows/gdi32.dll"):
        (folder / file).parent.mkdir(parents=True, exist_ok=True)
        (folder / file).write_text("installed")
        (folder / file).chmod(0o755)
    return folder


def test_private_view_replaces_only_our_libraries(tmp_path, monkeypatch):
    installed = fake_wine(tmp_path / "opt/wine-stable")
    monkeypatch.setattr(wine, "binary", lambda: str(installed / "bin/wine"))
    monkeypatch.setattr(wine, "patched_dlls", lambda: paths.DLLS / "wine-11.0")
    view = runtime._view()
    assert runtime.loader() == str(view / "bin/wine") and not (view / "bin/wine").is_symlink()
    libraries = view / "lib/wine"
    assert (libraries / "x86_64-windows/gdi32.dll").read_bytes()[0x40:0x50] == b"Wine builtin DLL"
    assert (libraries / "x86_64-windows/user32.dll").resolve() == installed / "lib/wine/x86_64-windows/user32.dll"
    assert not (libraries / "x86_64-unix/ntdll.so").is_symlink() and (libraries / "x86_64-unix/win32u.so").is_symlink()
    assert (view / "bin/wineserver").resolve() == installed / "bin/wineserver" and (view / "share/wine/wine.inf").exists()
    assert runtime._view() == view
    (installed / "lib/wine/x86_64-unix/ntdll.so").write_text("upgraded!")
    newer = runtime._view()
    assert newer != view and not view.exists() and (newer / "lib/wine/x86_64-unix/ntdll.so").read_text() == "upgraded!"


def test_another_wine_runs_unpatched(monkeypatch):
    monkeypatch.setattr(wine, "binary", lambda: "/usr/bin/wine")
    monkeypatch.setattr(wine, "patched_dlls", lambda: None)
    assert runtime.loader() == "/usr/bin/wine" and not runtime.is_patched()
