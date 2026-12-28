import shutil, struct, subprocess
import pytest
from winegui import pe

RC = '''#include <windows.h>
1 ICON "app.ico"
1 VERSIONINFO FILEVERSION 1,2,3,4
BEGIN
 BLOCK "StringFileInfo" BEGIN BLOCK "040904b0" BEGIN
  VALUE "ProductName", "Ph\\x1EA7n m\\x1EC1m th\\x1EED"
  VALUE "FileDescription", L"Tr\\x00ECnh so\\x1EA1n th\\x1EA3o"
 END END
 BLOCK "VarFileInfo" BEGIN VALUE "Translation", 0x409, 1200 END
END
'''


def ico(sizes):
    """An .ico with plain 32-bit pictures."""
    images = []
    for size in sizes:
        pixels = bytes([size % 256, 0, 200, 255]) * size * size
        mask = bytes(((size + 31) // 32 * 4) * size)
        images.append(struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0) + pixels + mask)
    out, offset = struct.pack("<HHH", 0, 1, len(sizes)), 6 + 16 * len(sizes)
    for size, data in zip(sizes, images):
        out += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    return out + b"".join(images)


@pytest.fixture(scope="module", params=["x86_64", "i686"])
def program(request, tmp_path_factory):
    if not shutil.which(request.param + "-w64-mingw32-gcc"):
        pytest.skip("needs mingw-w64")
    folder = tmp_path_factory.mktemp(request.param)
    (folder / "app.ico").write_bytes(ico([16, 48, 32]))
    (folder / "app.rc").write_text(RC.replace('VALUE "ProductName", "', 'VALUE "ProductName", L"'))
    (folder / "app.c").write_text("int main(void) { return 0; }")
    subprocess.run([f"{request.param}-w64-mingw32-windres", "app.rc", "app.o"], cwd=folder, check=True)
    subprocess.run([f"{request.param}-w64-mingw32-gcc", "-o", "app.exe", "app.c", "app.o"], cwd=folder, check=True)
    return pe.read(folder / "app.exe"), request.param


def test_name_and_architecture(program):
    info, arch = program
    assert info.name == "Phần mềm thử"
    assert info.bits == (64 if arch == "x86_64" else 32)
    assert not info.dotnet and not info.installer


def test_description_tells_an_installer(tmp_path):
    if not shutil.which("x86_64-w64-mingw32-gcc"):
        pytest.skip("needs mingw-w64")
    (tmp_path / "app.rc").write_text(RC.replace('1 ICON "app.ico"', "").replace('VALUE "ProductName", "', 'VALUE "ProductName", L"').replace("Tr\\x00ECnh so\\x1EA1n th\\x1EA3o", "7-Zip Installer"))
    (tmp_path / "app.c").write_text("int main(void) { return 0; }")
    subprocess.run(["x86_64-w64-mingw32-windres", "app.rc", "app.o"], cwd=tmp_path, check=True)
    subprocess.run(["x86_64-w64-mingw32-gcc", "-o", "7z2408.exe", "app.c", "app.o"], cwd=tmp_path, check=True)
    assert pe.read(tmp_path / "7z2408.exe").installer


def test_largest_icon_wins(program):
    data = pe.icon(program[0].path)
    assert data[:4] == b"\0\0\1\0" and data[4:6] == b"\1\0" and data[6] == 48


def test_icon_files_and_numbered_icons(program, tmp_path):
    (tmp_path / "x.ico").write_bytes(ico([16, 64, 32]))
    assert pe.icon(tmp_path / "x.ico")[6] == 64
    assert pe.icon(program[0].path, -1)[6] == 48 and pe.icon(program[0].path, 7)[6] == 48
    (tmp_path / "hỏng.ico").write_bytes(b"\0\0\1\0\5\0")
    assert pe.icon(tmp_path / "hỏng.ico") is None


@pytest.mark.parametrize("product, name", [("OpenTTD Installer for Windows", "OpenTTD"), ("Zalo Setup", "Zalo"), ("Windows Installer", "Windows")])
def test_installer_words_are_no_part_of_the_name(product, name):
    assert pe.without_installer_words(product) == name


def test_png_from_icon(program, tmp_path):
    from winegui import icons
    icons.save(program[0].path, tmp_path / "icon.png")
    assert (tmp_path / "icon.png").read_bytes().startswith(b"\x89PNG")


@pytest.mark.parametrize("marker, name", [(b"Inno Setup Setup Data", "x.exe"), (b"Nullsoft.NSIS.exehead", "x.exe"), (b"", "KetnoiSetup.exe"), (b"", "install_zalo.exe")])
def test_recognises_installers(tmp_path, marker, name):
    (tmp_path / name).write_bytes(b"MZ" + bytes(58) + struct.pack("<I", 64) + b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, 0, 0, 0, 0, 0, 0) + bytes(100) + marker)
    assert pe.read(tmp_path / name).installer


def test_msi_and_garbage(tmp_path):
    (tmp_path / "Bộ cài.msi").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(100))
    info = pe.read(tmp_path / "Bộ cài.msi")
    assert info.installer and info.name == "Bộ cài"
    (tmp_path / "x.exe").write_bytes(b"not a program")
    with pytest.raises(pe.NotAProgram):
        pe.read(tmp_path / "x.exe")
    (tmp_path / "old.exe").write_bytes(b"MZ" + bytes(200))
    with pytest.raises(pe.NotAProgram):
        pe.read(tmp_path / "old.exe")


@pytest.mark.parametrize("file, name", [("UniKeyNT-4.6RC2-230919-win64.exe", "UniKeyNT"), ("npp.8.7.Installer.x64.exe", "npp"), ("ZaloSetup-24.10.1.exe", "Zalo"), ("7z2408-x64.exe", "7z"), ("setup.exe", "setup")])
def test_name_from_file_name(file, name):
    assert pe.tidy_name(file) == name
