import pytest
from winegui import registry

SAMPLE = '''WINE REGISTRY Version 2
;; All keys relative to \\\\User\\\\S-1-5-21-0-0-0-1000

#arch=win64

[Control Panel\\\\Desktop] 1797990000
#time=1dc0000000000
"FontSmoothing"="2"
"Wallpaper"=""

[Software\\\\Wine\\\\Fonts] 1797990000
#time=1dc0000000000
"Codepages"="1258,1258"
"LogPixels"=dword:00000060
'''


@pytest.fixture
def prefix(tmp_path):
    (tmp_path / "user.reg").write_text(SAMPLE)
    (tmp_path / "system.reg").write_text("WINE REGISTRY Version 2\n;; All keys relative to \\\\Machine\n\n#arch=win64\n")
    return tmp_path


def test_reads_strings_and_numbers_whatever_the_case(prefix):
    assert registry.read(prefix, r"HKCU\Control Panel\Desktop", "FontSmoothing") == "2"
    assert registry.read(prefix, r"HKCU\software\wine\fonts", "logpixels") == 0x60
    assert registry.read(prefix, r"HKCU\Software\Wine\Fonts", "Missing") is None
    assert registry.read(prefix, r"HKCU\Nowhere", "x") is None


def test_changes_values_and_keeps_everything_else(prefix):
    registry.write(prefix, {r"HKCU\Control Panel\Desktop": {"fontsmoothing": "0", "LogPixels": 144}})
    text = (prefix / "user.reg").read_text()
    assert '"FontSmoothing"="0"' in text and '"LogPixels"=dword:00000090' in text
    assert '"Wallpaper"=""' in text and '"Codepages"="1258,1258"' in text and text.startswith("WINE REGISTRY Version 2\n")
    assert text.count("[Control Panel\\\\Desktop]") == 1


def test_adds_keys_and_removes_values(prefix):
    registry.write(prefix, {r"HKCU\Software\Wine\Fonts\Replacements": {"MS Gothic": "Noto Sans Mono CJK JP"},
                            r"HKCU\Software\Wine\Fonts": {"Codepages": None},
                            r"HKLM\Software\Microsoft\Windows NT\CurrentVersion\Fonts": {"Tahoma (TrueType)": "tahoma.ttf"}})
    assert registry.read(prefix, r"HKCU\Software\Wine\Fonts\Replacements", "MS Gothic") == "Noto Sans Mono CJK JP"
    assert registry.read(prefix, r"HKCU\Software\Wine\Fonts", "Codepages") is None
    assert registry.read(prefix, r"HKCU\Software\Wine\Fonts", "LogPixels") == 0x60
    assert "[Software\\\\Microsoft\\\\Windows NT\\\\CurrentVersion\\\\Fonts]" in (prefix / "system.reg").read_text()


def test_unicode_and_backslashes_survive(prefix):
    registry.write(prefix, {r"HKCU\Software\Thử": {"Đường dẫn": 'C:\\Trò chơi\\"A".exe'}})
    assert registry.read(prefix, r"HKCU\Software\Thử", "Đường dẫn") == 'C:\\Trò chơi\\"A".exe'
    (prefix / "user.reg").read_text(encoding="ascii")       # Wine writes these files in ASCII


def test_waits_for_wine_to_clean_up(prefix, monkeypatch):
    """After the last program Wine stays for some seconds, and that is no open program."""
    left = [True, True, False]
    monkeypatch.setattr(registry, "in_use", lambda p: left.pop(0))
    registry.wait_until_free(prefix)
    assert not left
    monkeypatch.setattr(registry, "in_use", lambda p: True)
    monkeypatch.setattr(registry, "LINGERS", 0.2)
    with pytest.raises(registry.Busy):
        registry.wait_until_free(prefix)


def test_refuses_while_the_environment_is_in_use(prefix, monkeypatch):
    monkeypatch.setattr(registry, "in_use", lambda p: True)
    with pytest.raises(registry.Busy):
        registry.write(prefix, {r"HKCU\A": {"b": "c"}})
