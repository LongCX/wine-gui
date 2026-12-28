import subprocess

import pytest

from winegui import paths, system


@pytest.fixture
def helper(tmp_path, monkeypatch):
    """Stands in for pkexec and the script it starts."""
    def make(script):
        file = tmp_path / "pkexec"
        file.write_text("#!/bin/sh\n" + script)
        file.chmod(0o755)
        monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
        monkeypatch.setattr(system.os, "geteuid", lambda: 1000)
    return make


def test_closing_the_password_dialog_is_not_an_error(helper):
    helper("exit 126")
    assert system.install("wine") is False
    helper("exit 0")
    assert system.install("wine") is True


def test_no_administrator_rights_are_explained(helper):
    helper("echo 'Error getting authority' >&2; exit 127")
    with pytest.raises(system.NotAllowed) as error:
        system.install("wine")
    assert "sudo " in str(error.value) and "wine-gui-setup wine" in str(error.value)


def test_a_failure_keeps_what_apt_said_without_the_progress(helper):
    helper("echo step:Updating the package lists; echo dlstatus:1:10.5:Retrieving file 1 of 2; echo 'Get:1 http://x a'; echo 'Unpacking a ...'; echo 'E: Broken packages'; exit 100")
    shown = []
    with pytest.raises(system.Failed) as error:
        system.install("wine", shown.append)
    assert error.value.details == "E: Broken packages" and not isinstance(error.value, system.Unreachable)
    assert shown == ["Updating the package lists…", "Downloading… 10%"]


@pytest.mark.parametrize("script", [
    # the helper gave up, and something that has nothing to do with it is broken, too
    "echo 'W: Failed to fetch http://ppa.example/InRelease  Could not resolve'; echo 'Cannot connect to dl.winehq.org'; exit 75",
    # apt gave up; its own words, from version 2.8
    "echo 'E: Failed to fetch https://dl.winehq.org/wine-builds/x.deb  Connection failed [IP: 127.0.0.1 443]'; echo 'E: Some files failed to download'; exit 100",
])
def test_the_net_is_to_blame(helper, script):
    helper(script)
    with pytest.raises(system.Unreachable) as error:
        system.install("wine")
    assert "Could not download from dl.winehq.org." in str(error.value) and "firewall" in str(error.value)
    assert "Failed to fetch" in error.value.details and "Failed to fetch" not in str(error.value)


@pytest.mark.parametrize("line, text", [
    ("step:Looking for a suitable Wine", "Looking for a suitable Wine…"),
    ("dlstatus:12:37.0830:Retrieving file 12 of 245", "Downloading… 37%"),
    ("pmstatus:libc6:99.9:Installed libc6 (i386)", "Installing… 99%"),
    ("pmstatus:dpkg-exec:0.0000:Running dpkg", "Installing… 0%"),
    ("pmstatus:libc6:i386:55.5556:Configuring libc6:i386", "Installing… 55%"),
    ("Get:1 http://archive.ubuntu.com/ubuntu noble/universe amd64 cabextract", None),
    ("dlstatus:", None),
    ("", None),
])
def test_progress_in_plain_words(line, text):
    assert system.progress(line) == text


def test_the_script_reports_its_steps():
    script = paths.ROOT / "packaging/wine-gui-setup"
    assert subprocess.run(["bash", "-n", script]).returncode == 0
    assert "exec 3>&1" in script.read_text() and "APT::Status-Fd=3" in script.read_text()       # 1 breaks the scripts of packages


@pytest.fixture
def drivers(tmp_path, monkeypatch):
    """A computer with these Vulkan drivers: {name: (library as written in the .json, word sizes that are installed)}"""
    def make(installed, card=None):
        folders = {"64": tmp_path / "x86_64-linux-gnu", "32": tmp_path / "i386-linux-gnu"}
        (tmp_path / "icd.d").mkdir()
        for name, (library, sizes) in installed.items():
            (tmp_path / "icd.d" / name).write_text('{"ICD": {"library_path": "%s"}}' % library.replace("LIB", str(tmp_path)))
            for bits in sizes:
                folders[bits].mkdir(exist_ok=True)
                (folders[bits] / library.rsplit("/", 1)[-1]).touch()
        if card:
            (tmp_path / "drm/card1/device").mkdir(parents=True)
            (tmp_path / "drm/card1/device/vendor").write_text(card + "\n")
        monkeypatch.setattr(system, "DRIVER_LISTS", [tmp_path / "icd.d", tmp_path / "khong co"])
        monkeypatch.setattr(system, "LIBRARY_FOLDERS", folders)
        monkeypatch.setattr(system, "CARDS", tmp_path / "drm")
    return make


MESA = {"radeon_icd.json": ("libvulkan_radeon.so", ["64", "32"]), "lvp_icd.json": ("libvulkan_lvp.so", ["64", "32"])}


def test_one_list_can_serve_both_word_sizes(drivers):
    drivers(MESA, card="0x1002")
    assert system.vulkan_drivers() == {"64": ["radeon_icd.json"], "32": ["radeon_icd.json"]}
    assert system.check_vulkan().state == "ok"


def test_a_missing_32_bit_driver_is_noticed(drivers):
    drivers({"nvidia_icd.json": ("libGLX_nvidia.so.0", ["64"]), "intel_icd.x86_64.json": ("LIB/x86_64-linux-gnu/libvulkan_intel.so", ["64"])}, card="0x10de")
    assert sorted(system.vulkan_drivers()["64"]) == ["intel_icd.x86_64.json", "nvidia_icd.json"] and system.vulkan_drivers()["32"] == []
    assert system.has_vulkan() and system.check_vulkan().state == "warning" and system.check_vulkan().button


@pytest.mark.parametrize("card", [None, "0x1af4", "0x1234", "0x15ad"])       # nothing, or what QEMU and VMware show
def test_a_missing_graphics_card_is_mentioned(drivers, card):
    drivers(MESA, card=card)
    assert system.has_vulkan()          # DXVK then draws with the processor
    check = system.check_vulkan()
    assert "No graphics card found" in check.detail and check.state == "warning" and not check.button


def test_drivers_can_be_installed_without_a_graphics_card_too(drivers):
    drivers({"radeon_icd.json": ("libvulkan_radeon.so", ["64"])})
    check = system.check_vulkan()
    assert "No graphics card found" in check.detail and "32-bit" in check.detail and check.button
