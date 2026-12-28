"""A private view of the installed Wine in which a few libraries that draw text are replaced by ours.

It is a folder of links to the Wine that apt installed, about 7 MB, made anew when that Wine changes.
Only the files by which Wine finds itself are copies. Our libraries are Wine's own with the patches in
patches/, so they are used only with the very version they were built from.
"""
import hashlib
import os
import shutil
from pathlib import Path

from . import paths, wine

SELF = ("ntdll.so", "wine", "wine64", "wine-preloader", "wine64-preloader")


def loader():
    """The wine command to start programs with."""
    if wine.patched_dlls() and wine.library_folder("x86_64"):
        try:
            return str(_view() / "bin/wine")
        except OSError:
            pass                    # a full disk must not keep programs from starting
    return wine.binary()


def is_patched():
    return loader() != wine.binary()


def _view():
    installed = Path(wine.binary()).resolve().parent.parent
    libraries = wine.library_folder("x86_64").parent
    dlls = wine.patched_dlls()
    digest = hashlib.sha256()
    for file in (installed / "bin/wine", libraries / "x86_64-unix/ntdll.so", *sorted(dlls.rglob("*.dll"))):
        status = file.stat()
        digest.update(f"{file}:{status.st_size}:{status.st_mtime_ns}".encode())
    view = paths.user_data() / "wine" / digest.hexdigest()[:12]
    if not (view / "bin/wine").is_file():
        _build(view, installed, libraries, dlls)
    return view


def _build(view, installed, libraries, dlls):
    partial = view.with_name(f"{view.name}.{os.getpid()}")
    shutil.rmtree(partial, ignore_errors=True)
    (partial / "bin").mkdir(parents=True)
    (partial / "share").symlink_to(installed / "share")
    for file in (installed / "bin").iterdir():
        (partial / "bin" / file.name).symlink_to(file)
    _own_copy(partial / "bin/wine", installed / "bin/wine")
    for folder in libraries.iterdir():
        if not folder.is_dir():
            continue
        target = partial / "lib/wine" / folder.name
        target.mkdir(parents=True)
        for file in folder.iterdir():
            (target / file.name).symlink_to(file)
        if folder.name.endswith("-unix"):
            for name in SELF:
                if (folder / name).exists():
                    _own_copy(target / name, folder / name)
    for arch in ("x86_64", "i386"):
        for file in (dlls / arch).glob("*.dll"):
            if (partial / f"lib/wine/{arch}-windows").is_dir():
                _own_copy(partial / f"lib/wine/{arch}-windows" / file.name, file)
    try:
        partial.rename(view)
    except OSError:                 # another program was faster
        shutil.rmtree(partial, ignore_errors=True)
    for old in view.parent.iterdir():
        if old != view and "." not in old.name:
            shutil.rmtree(old, ignore_errors=True)


def _own_copy(target, source):
    target.unlink(missing_ok=True)
    shutil.copy(source, target)
