import ast
import importlib
import string

from winegui import i18n, paths


def texts_in_sources():
    for file in (paths.ROOT / "winegui").rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr" and node.args and isinstance(node.args[0], ast.Constant):
                yield node.args[0].value


def fields(text):
    return sorted(name for _, name, _, _ in string.Formatter().parse(text) if name is not None)


def test_every_text_has_a_translation_with_the_same_fields():
    assert set(texts_in_sources()) <= set(i18n.VI)
    for english, vietnamese in i18n.VI.items():
        assert fields(english) == fields(vietnamese), english


def test_language_follows_the_desktop(monkeypatch):
    monkeypatch.setenv("LANGUAGE", "vi_VN:en")
    try:
        assert importlib.reload(i18n).tr("Cancel") == "Huỷ"
    finally:
        monkeypatch.setenv("LANGUAGE", "en")
        assert importlib.reload(i18n).tr("Cancel") == "Cancel"
