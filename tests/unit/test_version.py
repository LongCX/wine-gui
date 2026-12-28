from winegui import __version__, paths


def test_the_version_is_described():
    """CI releases any version that has no tag yet, with the text from the changelog."""
    assert f"\n## {__version__}\n" in (paths.ROOT / "CHANGELOG.md").read_text()
    metainfo = paths.ROOT / "packaging/io.github.LongCX.WineGui.metainfo.xml"
    assert f'<release version="{__version__}"' in metainfo.read_text()
