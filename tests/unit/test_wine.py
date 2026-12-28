import pytest
from winegui import wine


@pytest.fixture
def installed(monkeypatch):
    def pretend(text):
        wine.forget()
        monkeypatch.setattr(wine, "_version_text", lambda: text)
        monkeypatch.setattr(wine, "binary", lambda: "/usr/bin/wine")
        wine.version.cache_clear()
        wine.patched_dlls.cache_clear()
    yield pretend
    monkeypatch.undo()
    wine.forget()


@pytest.mark.parametrize("text, version, patched", [
    ("wine-11.0\n", (11, 0), True), ("wine-11.0 (Ubuntu 11.0~repack-1)\n", (11, 0), True), ("wine-9.0 (Ubuntu 9.0~repack-4build3)\n", (9, 0), False),
    ("wine-11.0 (Staging)\n", (11, 0), False), ("wine-12.0-rc3\n", (12, 0), False), ("", None, False)])
def test_dlls_only_for_the_wine_they_were_built_for(installed, text, version, patched):
    installed(text)
    assert wine.version() == version and bool(wine.patched_dlls()) == patched


def test_the_installer_script_fetches_the_wine_that_fits():
    from winegui import paths
    script = (paths.ROOT / "packaging/wine-gui-setup").read_text()
    assert "\nWINE={}.{}\n".format(*wine.best_version()) in script


def test_paths_both_ways(tmp_path):
    (tmp_path / "dosdevices").mkdir()
    (tmp_path / "drive_c/Program Files/Trò chơi").mkdir(parents=True)
    (tmp_path / "dosdevices/c:").symlink_to("../drive_c")
    exe = tmp_path / "drive_c/Program Files/Trò chơi/Game.EXE"
    exe.touch()
    assert wine.unix_path(tmp_path, r"C:\program files\TRÒ CHƠI\game.exe").samefile(exe)
    assert wine.windows_path("/home/an/a b.exe") == r"Z:\home\an\a b.exe"
