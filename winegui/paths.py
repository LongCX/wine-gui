"""Where things live."""
import functools
import hashlib
import os
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # /usr/share/wine-gui once installed
DATA = ROOT / "data"
DLLS = DATA / "dlls"
FONTCHECK = DATA / "fontcheck.exe"


def _xdg(variable, default):
    return Path(os.environ.get(variable) or Path.home() / default)


def user_data():
    return _xdg("XDG_DATA_HOME", ".local/share") / "wine-gui"


def cache():
    return _xdg("XDG_CACHE_HOME", ".cache") / "wine-gui"


@functools.lru_cache
def fonts():
    """Folder with the fonts. The package unpacks them; from a source tree they are unpacked on first use."""
    if (DATA / "fonts").is_dir():
        return DATA / "fonts"
    archive = DATA / "fonts.tar.xz"
    folder = cache() / f"fonts-{hashlib.sha256(archive.read_bytes()).hexdigest()[:12]}"
    if not folder.is_dir():
        partial = folder.with_suffix(f".{os.getpid()}")
        with tarfile.open(archive) as tar:
            tar.extractall(partial, filter="data")
        partial.rename(folder)
    return folder


def applications():
    """Where launchers go so that Ubuntu's app menu shows them."""
    return _xdg("XDG_DATA_HOME", ".local/share") / "applications"


def ime_library():
    """The typing fix, as an LD_PRELOAD value that suits 64-bit and 32-bit programs, or None."""
    for base in (Path("/usr/lib/wine-gui"), ROOT / "build"):
        if (base / "lib/x86_64-linux-gnu/libwinegui-ime.so").exists():
            return f"{base}/$LIB/libwinegui-ime.so"
    return None
