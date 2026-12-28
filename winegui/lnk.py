"""Windows shortcuts (.lnk)."""
import re
import struct
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Shortcut:
    file: Path
    name: str
    target: str = ""        # empty when only Windows itself can resolve it (some MSI shortcuts)
    arguments: str = ""
    folder: str = ""
    icon: str = ""          # the file that has its picture, when that is not the target
    icon_index: int = 0     # counted from 0, or a resource number if negative


def _text(data, at, wide):
    if wide:
        end = at
        while data[end:end + 2] not in (b"\0\0", b""):
            end += 2
        return data[at:end].decode("utf-16-le", "replace")
    return data[at:data.index(b"\0", at)].decode("cp1258", "replace")


def read(path):
    path = Path(path)
    result = Shortcut(path, path.stem)
    data = path.read_bytes()
    if data[:4] != b"L\0\0\0":
        return result
    try:
        flags, = struct.unpack_from("<I", data, 0x14)
        result.icon_index, = struct.unpack_from("<i", data, 0x38)
        at = 0x4C
        if flags & 1:                                       # item id list
            at += 2 + struct.unpack_from("<H", data, at)[0]
        if flags & 2:                                       # link info
            size, header, info, _, local, _, suffix = struct.unpack_from("<7I", data, at)
            if info & 1:
                if header >= 0x24:
                    local_wide, suffix_wide = struct.unpack_from("<II", data, at + 0x1C)
                    result.target = _text(data, at + local_wide, True) + _text(data, at + suffix_wide, True)
                else:
                    result.target = _text(data, at + local, False) + _text(data, at + suffix, False)
            at += size
        for bit, field in ((4, None), (8, None), (0x10, "folder"), (0x20, "arguments"), (0x40, "icon")):
            if flags & bit:
                count, = struct.unpack_from("<H", data, at)
                width = 2 if flags & 0x80 else 1
                text = data[at + 2:at + 2 + count * width].decode("utf-16-le" if width == 2 else "cp1258", "replace")
                at += 2 + count * width
                if field:
                    setattr(result, field, text.rstrip("\0"))
        while at + 8 <= len(data):                          # extra blocks: the target may only be here in Unicode
            size, signature = struct.unpack_from("<II", data, at)
            if size < 8:
                break
            if signature == 0xA0000001 and (not result.target or "?" in result.target):
                expanded = _text(data, at + 8 + 260, True)
                if "%" not in expanded:
                    result.target = expanded
            at += size
    except (struct.error, ValueError, IndexError):
        pass
    return result


def split_arguments(line):
    """A Windows command line as a list, following the rules of CommandLineToArgvW."""
    out, current, quoted, started, i = [], "", False, False, 0
    while i < len(line):
        if m := re.match(r'(\\+)(")?', line[i:]):
            slashes, quote = len(m[1]), m[2]
            current += "\\" * (slashes // 2 if quote else slashes)
            i += slashes
            started = True
            if quote and slashes % 2:
                current += '"'
                i += 1
            continue
        ch = line[i]
        if ch == '"':
            quoted, started = not quoted, True
        elif ch in " \t" and not quoted:
            if started:
                out.append(current)
            current, started = "", False
        else:
            current, started = current + ch, True
        i += 1
    return out + [current] if started else out
