"""What a Windows program file says about itself: name, icon, 32 or 64 bit, .NET, installer or not."""
import mmap
import re
import struct
from dataclasses import dataclass
from pathlib import Path

RT_ICON, RT_GROUP_ICON, RT_VERSION = 3, 14, 16
INSTALLER_MARKS = (b"Inno Setup", b"Nullsoft.NSIS", b"NullsoftInst", b"InstallShield", b"WixBundle", b"Wise Installation",
                   b"Advanced Installer", b"Smart Install Maker", b"InstallAware", b"Squirrel", b"Setup Factory")
INSTALLER_NAME = re.compile(r"set-?up|install|cài|caidat|cai-dat", re.I)


class NotAProgram(Exception):
    """Not something Windows could run."""


@dataclass
class Info:
    path: Path
    name: str
    bits: int = 0
    dotnet: bool = False
    installer: bool = False


def tidy_name(file):
    """A program name from a file name like "ZaloSetup-24.10.1.exe"."""
    stem = re.sub(r"\.(exe|msi|bat|lnk)$", "", Path(file).name, flags=re.I)
    name = re.split(r"[-_. ]*(?:(?<![a-z])v?\d+(?:[._]\d+)+|(?<=[a-z])\d{3,}|(?<![a-z0-9])(?:x64|x86|win(?:32|64)|amd64|64bit|32bit)(?![a-z0-9]))", stem, maxsplit=1, flags=re.I)[0] or stem
    short = re.sub(r"[-_. ]*(?:web)?(?:set-?up|install(?:er)?)[-_. ]*$", "", name, flags=re.I)
    return (short or name).replace("_", " ").strip() or stem


def without_installer_words(name):
    return re.sub(r"\s+(?:set-?up|installer)(?:\s+for\s+windows)?$", "", name, flags=re.I)


class _File:
    def __init__(self, path):
        self.file = open(path, "rb")
        try:
            self.data = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
        except ValueError:                  # empty
            self.file.close()
            raise NotAProgram from None
        try:
            self._headers()
        except (struct.error, IndexError):
            self.close()
            raise NotAProgram from None
        except NotAProgram:
            self.close()
            raise

    def close(self):
        self.data.close()
        self.file.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _headers(self):
        d = self.data
        if d[:2] != b"MZ":
            raise NotAProgram
        pe, = struct.unpack_from("<I", d, 0x3C)
        if d[pe:pe + 4] != b"PE\0\0":
            raise NotAProgram
        self.machine, count, _, _, _, size, flags = struct.unpack_from("<HHIIIHH", d, pe + 4)
        self.is_library = bool(flags & 0x2000)
        optional = pe + 24
        self.directories, self.subsystem = [], 0
        if size:
            self.subsystem, = struct.unpack_from("<H", d, optional + 68)
            wide = struct.unpack_from("<H", d, optional)[0] == 0x20B
            first = optional + (112 if wide else 96)
            number, = struct.unpack_from("<I", d, first - 4)
            self.directories = [struct.unpack_from("<II", d, first + 8 * i) for i in range(min(number, 16))]
        self.sections = []
        for i in range(count):
            virtual_size, address, raw_size, raw = struct.unpack_from("<IIII", d, optional + size + 40 * i + 8)
            self.sections.append((address, max(virtual_size, raw_size), raw))

    def offset(self, rva):
        for address, size, raw in self.sections:
            if address <= rva < address + size:
                return rva - address + raw
        raise IndexError(rva)

    def imports(self):
        """Names of the libraries that Windows loads before the program starts, in small letters."""
        names = []
        if len(self.directories) > 1 and self.directories[1][0]:
            at = self.offset(self.directories[1][0])
            while (name := struct.unpack_from("<I", self.data, at + 12)[0]) and len(names) < 4096:
                start = self.offset(name)
                names.append(self.data[start:self.data.find(b"\0", start)].decode("ascii", "replace").lower())
                at += 20
        return names

    def resources(self, kind):
        """{id or name: bytes} of one resource type, first language only."""
        if len(self.directories) < 3 or not self.directories[2][0]:
            return {}
        base = self.offset(self.directories[2][0])
        found = {}
        for type_id, entry in self._entries(base, base):
            if type_id == kind and entry & 0x80000000:
                for name, item in self._entries(base, base + (entry & 0x7FFFFFFF)):
                    while item & 0x80000000:
                        item = next(self._entries(base, base + (item & 0x7FFFFFFF)))[1]
                    rva, size = struct.unpack_from("<II", self.data, base + item)
                    start = self.offset(rva)
                    found[name] = self.data[start:start + size]
        return found

    def _entries(self, base, table):
        names, ids = struct.unpack_from("<HH", self.data, table + 12)
        for i in range(min(names + ids, 4096)):
            name, entry = struct.unpack_from("<II", self.data, table + 16 + 8 * i)
            if name & 0x80000000:
                start = base + (name & 0x7FFFFFFF)
                length, = struct.unpack_from("<H", self.data, start)
                name = self.data[start + 2:start + 2 + 2 * length].decode("utf-16-le", "replace")
            yield name, entry


def _version_strings(block):
    """The name and value pairs of a VERSIONINFO resource."""
    strings, at = {}, 0
    text = block.decode("utf-16-le", "replace")
    for name in ("ProductName", "FileDescription"):
        at = text.find(name + "\0")
        if at > 3:
            length = ord(text[at - 2])      # wValueLength, in characters
            start = (at + len(name) + 1 + 1) & ~1
            while start < len(text) and text[start] == "\0":
                start += 1
            strings[name] = text[start:start + max(length, 1)].split("\0")[0].strip()
    return strings


def read(path):
    path = Path(path)
    if path.suffix.lower() == ".msi":
        with open(path, "rb") as f:
            if f.read(8) != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
                raise NotAProgram
        return Info(path, tidy_name(path), installer=True)
    if path.suffix.lower() in (".bat", ".cmd"):
        return Info(path, path.stem)
    with _File(path) as f:
        info = Info(path, "", 64 if f.machine in (0x8664, 0xAA64) else 32)
        info.dotnet = len(f.directories) > 14 and f.directories[14][0] != 0
        try:
            blocks = f.resources(RT_VERSION)
            strings = _version_strings(next(iter(blocks.values()))) if blocks else {}
        except (struct.error, IndexError, StopIteration):
            strings = {}
        name = strings.get("ProductName") or strings.get("FileDescription") or ""
        name = re.sub(r"\s*(?:\(R\)|\(TM\)|®|™)", "", name).strip()
        info.installer = (any(INSTALLER_NAME.search(text) for text in (path.stem, strings.get("FileDescription", ""), strings.get("ProductName", "")))
                          or any(f.data.find(m) >= 0 for m in INSTALLER_MARKS))
        info.name = without_installer_words(name) if 0 < len(name) <= 60 else tidy_name(path)
    return info


def is_console(path):
    """Whether it is a program for the command line, for which Windows opens a console."""
    try:
        with _File(path) as f:
            return f.subsystem == 3
    except (NotAProgram, OSError):
        return False


def library(path):
    """(32 or 64, whether it is one for .NET) of a .dll or .ocx."""
    with _File(path) as f:
        if not f.is_library or f.machine not in (0x14C, 0x8664):
            raise NotAProgram
        return 64 if f.machine == 0x8664 else 32, len(f.directories) > 14 and f.directories[14][0] != 0


def imports(path):
    """What _File.imports() says, nothing for files that are no programs."""
    try:
        with _File(path) as f:
            return f.imports()
    except (NotAProgram, struct.error, IndexError, OSError):
        return []


def icon(path, number=0):
    """The best picture of a program's icon or of an .ico file, as an .ico file with one image. None without an icon.

    Programs can have several icons. `number` counts from 0, or is a resource number if negative, as in shortcuts.
    """
    try:
        with open(path, "rb") as f:
            if f.read(4) == b"\0\0\1\0":
                return _best_picture(_pictures_in_ico(Path(path).read_bytes()))
        with _File(path) as f:
            groups, images = f.resources(RT_GROUP_ICON), f.resources(RT_ICON)
    except (NotAProgram, struct.error, IndexError, StopIteration, OSError):
        return None
    first = [groups[-number]] if -number in groups and number < 0 else list(groups.values())[max(number, 0):]
    for group in [*first, *groups.values()]:
        if picture := _best_picture(_pictures_in_group(group, images)):
            return picture
    return None


def _pictures_in_group(group, images):
    for i in range(struct.unpack_from("<H", group, 4)[0]):
        width, height, colours, _, planes, depth, _, number = struct.unpack_from("<BBBBHHIH", group, 6 + 14 * i)
        if number in images:
            yield width, height, colours, planes, depth, images[number]


def _pictures_in_ico(data):
    for i in range(struct.unpack_from("<H", data, 4)[0]):
        width, height, colours, _, planes, depth, size, start = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
        yield width, height, colours, planes, depth, data[start:start + size]


def _best_picture(pictures):
    best = max(pictures, key=lambda p: (p[0] or 256, p[4]), default=None)       # a width of 0 means 256
    if not best:
        return None
    width, height, colours, planes, depth, data = best
    return struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", width, height, colours, 0, planes, depth, len(data), 22) + data
