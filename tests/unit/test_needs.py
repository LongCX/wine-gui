import json
import shutil
import subprocess

import pytest

from winegui import library, needs, pe
from winegui.library import Program

GCC = {64: "x86_64-w64-mingw32-gcc", 32: "i686-w64-mingw32-gcc"}
needs_mingw = pytest.mark.skipif(not all(map(shutil.which, GCC.values())), reason="needs mingw-w64")


@pytest.fixture
def app(tmp_path, monkeypatch):
    prefix = tmp_path / "prefix"
    for folder in ("windows/system32", "windows/syswow64", "Program Files/X/plugins"):
        (prefix / "drive_c" / folder).mkdir(parents=True)
    (prefix / "dosdevices").mkdir()
    (prefix / "dosdevices/c:").symlink_to("../drive_c")
    for folder in ("system32", "syswow64"):
        for name in ("KERNEL32.dll", "msvcrt.dll"):
            (prefix / "drive_c/windows" / folder / name).touch()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setattr(library.App, "prefix", prefix)
    app = library.new("X")
    app.programs = [Program("X", "C:\\Program Files\\X\\x.exe")]
    return app


def build(folder, name, imports=(), bits=64, code="int main(void) { return 0; }"):
    """A real program or library that needs `imports`."""
    arguments = []
    for library_name in imports:
        stub = folder / f"stub-{library_name}"
        stub.mkdir(parents=True)
        function = "f_" + library_name.split(".")[0].lower()
        (stub / "s.c").write_text(f"__declspec(dllexport) int {function}(void) {{ return 1; }}")
        subprocess.run([GCC[bits], "-shared", "-nostdlib", "-Wl,--entry=0", "-o", library_name, "s.c", "-Wl,--out-implib,lib.a"], cwd=stub, check=True, stderr=subprocess.DEVNULL)
        code = f"int {function}(void);\n" + code.replace("return 0", f"return 0 + {function}()", 1)
        arguments.append(str(stub / "lib.a"))
    (folder / "main.c").write_text(code)
    subprocess.run([GCC[bits], *(["-shared"] if name.lower().endswith(".dll") else []), "-o", name, "main.c", *arguments], cwd=folder, check=True)
    return folder / name


@needs_mingw
@pytest.mark.parametrize("bits", [64, 32])
def test_reads_imports(tmp_path, bits):
    names = pe.imports(build(tmp_path, "a.exe", ["MFC100U.DLL"], bits))
    assert "mfc100u.dll" in names and "kernel32.dll" in names
    assert pe.imports(tmp_path / "main.c") == []


@needs_mingw
def test_finds_what_a_program_and_its_own_libraries_lack(app, tmp_path):
    folder = app.prefix / "drive_c/Program Files/X"
    shutil.copy(build(tmp_path, "x.exe", ["engine.dll", "MSVBVM60.DLL"]), folder)
    (tmp_path / "e").mkdir()
    shutil.copy(build(tmp_path / "e", "engine.dll", ["mfc90u.dll", "unheard.dll"], code="int g(void) { return 0; }"), folder)
    assert needs.components(app) == ["vb6run", "vcrun2008"]
    app.components = ["vcrun2008"]
    assert needs.components(app) == ["vb6run"]
    (app.prefix / "drive_c/windows/system32/MSVBVM60.dll").touch()
    assert needs.components(app) == []


@needs_mingw
def test_a_32_bit_program_looks_in_the_32_bit_folder(app, tmp_path):
    shutil.copy(build(tmp_path, "x.exe", ["mfc42.dll"], 32), app.prefix / "drive_c/Program Files/X")
    (app.prefix / "drive_c/windows/system32/mfc42.dll").touch()
    assert needs.components(app) == ["mfc42"]
    (app.prefix / "drive_c/windows/syswow64/mfc42.dll").touch()
    assert needs.components(app) == []


@needs_mingw
def test_libraries_in_a_subfolder_count_as_brought_along(app, tmp_path):
    folder = app.prefix / "drive_c/Program Files/X"
    shutil.copy(build(tmp_path, "x.exe", ["mfc90u.dll"]), folder)
    (folder / "Microsoft.VC90.MFC").mkdir()
    (folder / "Microsoft.VC90.MFC/mfc90u.dll").touch()
    assert needs.components(app) == []


def runtime_config(folder, **options):
    (folder / "x.runtimeconfig.json").write_text(json.dumps({"runtimeOptions": options}, indent=2))


@needs_mingw
def test_modern_dotnet_programs(app, tmp_path):
    folder = app.prefix / "drive_c/Program Files/X"
    shutil.copy(build(tmp_path, "x.exe"), folder)
    assert needs.components(app) == []
    runtime_config(folder, tfm="net8.0", frameworks=[{"name": "Microsoft.NETCore.App", "version": "8.0.0"}, {"name": "Microsoft.WindowsDesktop.App", "version": "8.0.0"}])
    assert needs.components(app) == ["dotnet8"]
    (app.prefix / "drive_c/Program Files (x86)/dotnet/shared/Microsoft.WindowsDesktop.App/8.0.34").mkdir(parents=True)
    assert needs.components(app) == ["dotnet8"]         # that one is for 32-bit programs
    (app.prefix / "drive_c/Program Files/dotnet/shared/Microsoft.WindowsDesktop.App/8.0.34").mkdir(parents=True)
    assert needs.components(app) == []
    (folder / "x.runtimeconfig.json").write_text("")
    assert needs.components(app) == []
    runtime_config(folder, tfm="net9.0", includedFrameworks=[{"name": "Microsoft.NETCore.App", "version": "9.0.1"}])
    assert needs.components(app) == []                  # brings its own


@needs_mingw
def test_dotnet_programs_in_a_single_file(app, tmp_path):
    file = app.prefix / "drive_c/Program Files/X/x.exe"
    shutil.copy(build(tmp_path, "x.exe"), file)
    with open(file, "ab") as f:
        f.write(b'hostfxr ... "framework": {\r\n      "name": "Microsoft.WindowsDesktop.App",\r\n      "version": "10.0.0"\r\n    }')
    assert needs.components(app) == ["dotnet10"]


def test_what_wine_says_when_a_program_does_not_start(app):
    app.log.write_text('''0024:err:module:import_dll Library MFC100U.DLL (which is needed by L"C:\\\\Program Files\\\\X\\\\plugins\\\\a.dll") not found
0024:err:module:import_dll Library secret.dll (which is needed by L"C:\\\\Program Files\\\\X\\\\x.exe") not found
0024:err:module:loader_init Importing dlls for L"C:\\\\Program Files\\\\X\\\\x.exe" failed, status c0000135
wine: Unimplemented function MSVCP140.dll.??0task called at address 00007FFB2C1D3F2E (thread 0024), starting debugger...
0030:err:mscoree:CLRRuntimeInfo_GetRuntimeHost Wine Mono is not installed
''')
    assert needs.after_a_failure(app) == (["vcrun2010", "vcrun2022", "mono"], ["secret.dll"])
    app.components = ["vcrun2010", "vcrun2022", "dotnet48"]
    assert needs.after_a_failure(app) == ([], ["secret.dll"])


@needs_mingw
def test_what_an_installer_could_not_load(app, tmp_path):
    windows = app.prefix / "drive_c/windows"
    shutil.copy(build(tmp_path, "wheel.dll", bits=32), windows / "syswow64/wheel.ocx")
    said = "".join(f'0024:err:module:import_dll Library {name} (which is needed by L"C:\\\\windows\\\\System32\\\\{by}") not found\n'
                   for name, by in (("MSVBVM60.DLL", "wheel.ocx"), ("MSVBVM60.DLL", "wheel.ocx"), ("MSVBVM60.DLL", "gone.ocx"), ("MFC42.DLL", "a.dll"), ("lạ.dll", "b.dll")))
    assert needs.missed_by_an_installer(app, said) == {"vb6run": ["C:\\windows\\System32\\wheel.ocx", "C:\\windows\\System32\\gone.ocx"],
                                                        "mfc42": ["C:\\windows\\System32\\a.dll"]}
    (windows / "syswow64/msvbvm60.dll").touch()             # the installer brought it after all
    (windows / "system32/mfc42.dll").touch()                # of no use to a 32-bit one
    assert list(needs.missed_by_an_installer(app, said)) == ["mfc42"]


@pytest.mark.parametrize("text, encoding", [
    (b"\0MS Sans Serif\0.VnTime\0", "TCVN3"),
    ("Font.Name.VnArialH".encode("utf-16-le"), "TCVN3"),
    (b"VNI-Times", "VNI"),
    (b"x.VnT .Vnxyz UNI-Times VNI-abc", None),
    (b"", None),
])
def test_fonts_from_before_unicode(tmp_path, text, encoding):
    (tmp_path / "x.exe").write_bytes(text)
    assert needs.old_encoding(tmp_path / "x.exe") == encoding


def test_nothing_to_find_in_an_empty_log(app):
    assert needs.after_a_failure(app) == ([], [])


@pytest.mark.parametrize("file, component", [
    ("MFC140U.dll", "vcrun2022"), ("vcruntime140_1.dll", "vcrun2022"), ("msvcp120.dll", "vcrun2013"), ("mfc110u.dll", "vcrun2012"), ("mfc80.dll", "vcrun2005"),
    ("mfc71.dll", "mfc71"), ("mfc42u.dll", "mfc42"), ("msvbvm60.dll", "vb6run"), ("OpenAL32.dll", "openal"), ("PhysXLoader.dll", "physx"),
    ("d3dx9_43.dll", "d3dx9"), ("mscomctl.ocx", "vb6controls"), ("qt5core.dll", None), ("mfcxyz.dll", None),
])
def test_which_component_has_a_library(file, component):
    assert needs.component_with(file) == component
