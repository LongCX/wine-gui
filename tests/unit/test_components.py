import hashlib
import json
import subprocess
import zipfile

import pytest

from winegui import components, library, paths, registry, wine


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setattr(wine, "loader", lambda: "wine")
    monkeypatch.setattr(wine, "environment", lambda prefix, language, extra: {"PATH": "/usr/bin:/bin", **extra})
    monkeypatch.setattr(paths, "DATA", tmp_path)
    app = library.new("X")
    app.prefix.mkdir()
    (app.prefix / "system.reg").write_text("#arch=win64")
    return app


def winetricks(text, code=0):
    (paths.DATA / "winetricks").write_text(f"cat >&2 <<'END'\n{text}\nEND\nexit {code}\n")


def test_every_component_is_in_the_lists_once():
    listed = [name for names in components.GROUPS.values() for name in names]
    assert sorted(listed) == sorted(components.COMPONENTS) and len(set(listed)) == len(listed)
    assert set(components.GAME_DEFAULTS) | set(components.VERBS) <= set(listed)


def test_several_packages_in_one_component(app):
    (paths.DATA / "winetricks").write_text('echo "$@"')
    components.install(app, "d3dx9")
    assert app.install_log.read_text() == "-q d3dx9 d3dx10 d3dx11_43 d3dcompiler_43\n" and app.components == ["d3dx9"]


def test_nothing_of_microsofts_framework_lingers(app, monkeypatch):
    """Neither the version of Windows that it was installed with nor its service that compiles for minutes."""
    done = []
    monkeypatch.setattr(wine, "run", lambda prefix, *arguments: done.append(arguments))
    monkeypatch.setattr(wine, "stop", lambda prefix: done.append("stop"))
    monkeypatch.setattr(components.environment, "settings", lambda app: done.append(app.windows))
    service, other = (rf"HKLM\System\ControlSet001\Services\clr_optimization_v4.0.30319_{bits}" for bits in (32, 64))
    registry.write(app.prefix, {service: {"Start": 2}})
    winetricks("")
    components.install(app, "openal")
    assert done == []
    components.install(app, "dotnet48")
    assert done == [("winecfg", "/v", "win10"), "stop", "win10"]
    assert registry.read(app.prefix, service, "Start") == 4 and registry.read(app.prefix, other, "Start") is None


@pytest.fixture
def microsoft(tmp_path, monkeypatch):
    """Stands in for Microsoft's servers, and for running what comes from there."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    setups, sizes = {}, []
    for bits in ("x64", "x86"):
        setups[bits] = tmp_path / f"windowsdesktop-runtime-8.0.34-win-{bits}.exe"
        setups[bits].write_text(bits)
    files = [{"name": f"windowsdesktop-runtime-win-{bits}{kind}", "rid": f"win-{bits}", "url": setups[bits].as_uri(),
              "hash": hashlib.sha512(setups[bits].read_bytes()).hexdigest().upper()} for bits in setups for kind in (".zip", ".exe")]
    releases = tmp_path / "releases.json"
    releases.write_text(json.dumps({"releases": [{"windowsdesktop": None}, {"windowsdesktop": {"files": files}}]}))
    monkeypatch.setattr(components, "DOTNET_RELEASES", releases.as_uri())

    def run(prefix, setup, *options, **_):
        sizes.append(setup[-7:-4])
        folder = "Program Files (x86)" if "x86" in setup else "Program Files"
        (prefix / "drive_c" / folder / "dotnet/shared/Microsoft.WindowsDesktop.App/8.0.34").mkdir(parents=True)
    monkeypatch.setattr(wine, "run", run)
    return setups, sizes


def test_modern_dotnet_comes_from_microsoft(app, microsoft):
    components.install(app, "dotnet8")
    assert microsoft[1] == ["x86", "x64"] and app.components == ["dotnet8"]


def test_modern_dotnet_only_in_the_size_that_is_needed(app, microsoft, monkeypatch):
    monkeypatch.setattr(components.pe, "read", lambda file: components.pe.Info(file, "x", 64))
    components.install(app, "dotnet8", programs=[library.Program("X", "C:\\x.exe")])
    assert microsoft[1] == ["x64"]


def test_a_damaged_download_is_not_run(app, microsoft):
    microsoft[0]["x86"].write_text("khác")
    with pytest.raises(components.Failed) as error:
        components.install(app, "dotnet8")
    assert "damaged" in str(error.value) and microsoft[1] == [] and app.components == []


@pytest.fixture
def visual_basic(app, tmp_path, monkeypatch):
    """Stands in for the package that Microsoft still offers. Returns the folder it goes to and what was registered."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(wine, "environment", lambda prefix, *_: {"PATH": "/usr/bin:/bin"})
    monkeypatch.setattr(wine, "server", lambda: "true")
    registered = []
    monkeypatch.setattr(wine, "run", lambda prefix, *arguments, **_: registered.append(arguments) or subprocess.CompletedProcess(arguments, 0))
    with zipfile.ZipFile(tmp_path / "vbrun60.exe", "w") as package:
        package.writestr("MSVBVM60.DLL", "bản 1998")
        package.writestr("OLEAUT32.DLL", "Wine có bản của nó")
    monkeypatch.setattr(components, "VB6_FIRST", ((tmp_path / "vbrun60.exe").as_uri(), hashlib.sha256((tmp_path / "vbrun60.exe").read_bytes()).hexdigest()))
    folder = app.prefix / "drive_c/windows/syswow64"
    folder.mkdir(parents=True)
    return folder, registered


def test_visual_basic_when_the_archive_is_not_there(app, visual_basic):
    folder, registered = visual_basic
    winetricks("web.archive.org: không kết nối được", code=1)
    components.install(app, "vb6run")
    assert [p.name for p in folder.iterdir()] == ["msvbvm60.dll"] and app.components == ["vb6run"]
    assert registered == [("C:\\windows\\syswow64\\regsvr32.exe", "/s", "C:\\windows\\syswow64\\msvbvm60.dll")]


def test_visual_basic_that_a_program_brought_stays(app, visual_basic):
    folder, _ = visual_basic
    (folder / "MSVBVM60.dll").write_text("bản mới hơn")
    winetricks("", code=1)
    components.install(app, "vb6run")
    assert [p.read_text() for p in folder.iterdir()] == ["bản mới hơn"]


def test_downloads_become_progress_and_stay_out_of_the_logs(app):
    app.log.write_text("lần chạy trước")
    winetricks("""Executing load_dxvk
     0K .......... .......... .......... .......... ..........  0% 5.35M 2s
  1350K .......... .......... .......... .......... .......... 10% 22.8M 2s
  1400K .......... .......... .......... .......... .......... 10% 22.9M 2s
 13500K .......... ....                                       100% 30.1M=0.5s
2026-12-23 (22.1 MB/s) - 'dxvk.tar.gz' saved [13838745/13838745]""")
    seen = []
    components.install(app, "dxvk", seen.append)
    assert seen == ["Downloading DXVK… 0%", "Downloading DXVK… 10%", "Downloading DXVK… 100%", "Installing DXVK…"]
    assert app.install_log.read_text().splitlines() == ["Executing load_dxvk", "2026-12-23 (22.1 MB/s) - 'dxvk.tar.gz' saved [13838745/13838745]"]
    assert app.log.read_text() == "lần chạy trước"
    assert library.load(app.id).components == ["dxvk"]


@pytest.mark.parametrize("line, percent", [
    ("  1350K .......... .......... .......... .......... .......... 10% 22.8M 2s", "10"),     # wget
    ("    50K .......... ..........                                    12.3M", ""),             # wget without a size
    ("  5 40.9M    5 2176k    0     0  4352k      0  0:00:09 --:--:--  0:00:09 4352k", "5"),    # curl
    ("[#2089b0 400KiB/33MiB(1%) CN:1 DL:115KiB ETA:4m51s]", "1"),                               # aria2
    ("Length: 13838745 (13M) [application/octet-stream]", None),
    ("0024:err:module:import_dll Library x.dll not found", None),
    ("100 files copied", None),
])
def test_recognizes_what_download_tools_print(line, percent):
    assert components.download_percent(line) == percent


def test_it_does_not_matter_where_wine_gui_was_started(app, tmp_path, monkeypatch):
    (tmp_path / "gone").mkdir()
    monkeypatch.chdir(tmp_path / "gone")
    (tmp_path / "gone").rmdir()
    (paths.DATA / "winetricks").write_text('cd "$(pwd)" && pwd')        # it goes back to where it was started
    components.install(app, "dxvk")
    assert app.install_log.read_text() == f"{app.folder}\n"


def test_a_failure_points_to_the_right_log(app):
    winetricks("404 Not Found", 1)
    with pytest.raises(components.Failed) as error:
        components.install(app, "dxvk")
    assert "installation log" in str(error.value) and app.components == []
    assert app.install_log.read_text() == "404 Not Found\n"


@pytest.mark.parametrize("wanted, bits, drivers, warned", [
    (["dxvk"], 32, [], True),
    (["dxvk"], 32, ["radeon_icd.json"], False),
    (["dxvk"], 64, [], False),
    (["vcrun2022"], 32, [], False),
])
def test_dxvk_without_a_driver_is_explained(app, monkeypatch, wanted, bits, drivers, warned):
    app.components, app.programs = wanted, [library.Program("Trò chơi", "C:\\x.exe")]
    monkeypatch.setattr(components.system, "vulkan_drivers", lambda: {"64": ["radeon_icd.json"], "32": drivers})
    monkeypatch.setattr(components.pe, "read", lambda file: components.pe.Info(file, "x", bits))
    text = components.missing_driver(app)
    assert ("Trò chơi" in text and "System check" in text) if warned else text is None
