"""Program icons as PNG files."""
from . import pe


def save(program, target, number=0, size=128):
    """Write the icon of a program to `target`, see pe.icon. False if it has none."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib

    data = program if isinstance(program, bytes) else pe.icon(program, number)
    if not data:
        return False
    try:
        if data[22:30] == b"\x89PNG\r\n\x1a\n":
            data = data[22:]
        loader = GdkPixbuf.PixbufLoader()
        loader.write(data)
        loader.close()
        picture = loader.get_pixbuf()
        if picture.get_width() > size:
            picture = picture.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
        picture.savev(str(target), "png", [], [])
        return True
    except (GLib.Error, AttributeError):
        return False
