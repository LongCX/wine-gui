"""The encodings that the fonts for old Vietnamese programs are built from, and that the typing tests expect."""
import importlib.util
import subprocess
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("old_vietnamese", Path(__file__).parents[2] / "fonts/old_vietnamese.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)

LETTERS = "àảãáạăằẳẵắặâầẩẫấậèẻẽéẹêềểễếệìỉĩíịòỏõóọôồổỗốộơờởỡớợùủũúụưừửữứựỳỷỹýỵđ"
SENTENCE = "Cộng hòa xã hội chủ nghĩa Việt Nam"


def test_as_everyone_knows_them():
    assert old.tcvn3(SENTENCE).decode("cp1252") == "Céng hßa x· héi chñ nghÜa ViÖt Nam"
    assert old.vni(SENTENCE).decode("cp1252") == "Coäng hoøa xaõ hoäi chuû nghóa Vieät Nam"
    assert old.vni("ĐƯỜNG").decode("cp1252") == "ÑÖÔØNG"


def test_no_two_letters_are_the_same():
    assert len({old.tcvn3(ch) for ch in LETTERS + "ĂÂÊÔƠƯĐ"}) == len(LETTERS) + 7
    assert len({old.vni(ch) for ch in LETTERS + LETTERS.upper()}) == 2 * len(LETTERS)


def test_tcvn3_is_the_one_of_the_standard():
    try:
        standard = subprocess.run(["iconv", "-f", "UTF-8", "-t", "TCVN5712-1"], input=LETTERS.encode(), capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("this system's iconv does not know it")
    assert standard == old.tcvn3(LETTERS)
