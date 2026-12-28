"""Reading and changing a Wine registry through its files.

Much faster than starting regedit, and it works for environments that belong to another Wine version
(Bottles, Lutris), which ours must not touch. Only valid while no program runs there.
"""
import fcntl
import os
import re
import struct
import time
from pathlib import Path

HIVES = {"HKCU": "user.reg", "HKLM": "system.reg"}
LINGERS = 8             # seconds; Wine itself stays for three to five after the last program was closed


class Busy(Exception):
    """A program is still running in the environment."""


def in_use(prefix):
    """Whether a wineserver runs for this environment."""
    try:
        info = os.stat(prefix)
        lock = Path(f"/tmp/.wine-{os.getuid()}") / f"server-{info.st_dev:x}-{info.st_ino:x}" / "lock"
        with open(lock, "rb") as f:
            # ask who holds the lock instead of taking it, so that no wineserver ever sees ours
            query = struct.pack("hhqqi4x", fcntl.F_WRLCK, os.SEEK_SET, 0, 0, 0)
            kind = struct.unpack("hhqqi4x", fcntl.fcntl(f, fcntl.F_GETLK, query))[0]
            return kind != fcntl.F_UNLCK
    except OSError:
        return False


def wait_until_free(prefix):
    """Raises Busy if a program is really open, not just Wine cleaning up."""
    end = time.monotonic() + LINGERS
    while in_use(prefix):
        if time.monotonic() >= end:
            raise Busy
        time.sleep(0.1)


def _escape(text, quote=False):
    out = []
    for unit in struct.unpack(f"<{len(text.encode('utf-16-le')) // 2}H", text.encode("utf-16-le")):
        ch = chr(unit)
        if ch == "\\" or (quote and ch == '"') or (not quote and ch in "[]"):
            out.append("\\" + ch)
        elif 32 <= unit < 127:
            out.append(ch)
        else:
            out.append(f"\\x{unit:04x}")
    return "".join(out)


def _unescape(text):
    raw = re.sub(r"\\x([0-9a-fA-F]{1,4})|\\(.)", lambda m: chr(int(m[1], 16)) if m[1] else {"n": "\n", "r": "\r", "t": "\t", "0": "\0"}.get(m[2], m[2]), text)
    return raw.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def _split(key):
    hive, _, path = key.partition("\\")
    return HIVES[hive.upper()], path


def _value(text):
    if text.startswith("dword:"):
        return int(text[6:], 16)
    if m := re.match(r'(?:str\(\w+\):)?"(.*)"$', text, re.S):
        return _unescape(m[1])
    return text


def _format(value):
    return f"dword:{value:08x}" if isinstance(value, int) else f'"{_escape(value, quote=True)}"'


_VALUE = re.compile(r'^"((?:[^"\\]|\\.)*)"=(.*)$', re.S)


def read(prefix, key, name):
    """A string or a number, None if it is not there."""
    file, path = _split(key)
    wanted, inside = path.lower(), False
    try:
        with open(Path(prefix) / file, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip("\r\n")
                if line.startswith("["):
                    inside = _unescape(line[1:line.rindex("]")]).lower() == wanted
                elif inside and (m := _VALUE.match(line)) and _unescape(m[1]).lower() == name.lower():
                    return _value(m[2])
    except OSError:
        pass
    return None


def write(prefix, changes):
    """changes: {r"HKCU\\key": {"name": "text", number or None to remove}}"""
    if in_use(prefix):
        raise Busy
    by_file = {}
    for key, values in changes.items():
        file, path = _split(key)
        by_file.setdefault(file, {})[path] = values
    for file, keys in by_file.items():
        _write_file(Path(prefix) / file, keys)


def _write_file(file, keys):
    lines = file.read_text(encoding="utf-8", errors="surrogateescape").split("\n")
    todo = {path.lower(): (path, {n.lower(): (n, v) for n, v in values.items()}) for path, values in keys.items()}
    out, pending = [], None

    def finish_key():
        """New values go after the last line of the key, before the blank line that ends it."""
        at = len(out)
        while at and not out[at - 1].strip():
            at -= 1
        out[at:at] = [f'"{_escape(n, quote=True)}"={_format(v)}' for n, v in pending.values() if v is not None]

    continued = skipping = False
    for line in lines:
        if continued:                       # hex data goes on over several lines
            if not skipping:
                out.append(line)
            continued = line.endswith("\\")
            continue
        if line.startswith("["):
            if pending:
                finish_key()
            pending = dict(todo.pop(_unescape(line[1:line.rindex("]")]).lower(), (None, {}))[1])
        elif pending and (m := _VALUE.match(line)):
            change = pending.pop(_unescape(m[1]).lower(), None)
            continued = line.endswith("\\") and m[2].startswith("hex")
            if change:
                skipping = continued
                if change[1] is not None:
                    out.append(f'"{m[1]}"={_format(change[1])}')
                continue
            skipping = False
        out.append(line)
    if pending:
        finish_key()
    while out and not out[-1].strip():
        out.pop()
    for path, values in todo.values():
        out += ["", f"[{_escape(path)}] {int(time.time())}"]
        out += [f'"{_escape(n, quote=True)}"={_format(v)}' for n, v in values.values() if v is not None]
    temporary = file.with_suffix(".reg.new")
    temporary.write_text("\n".join(out) + "\n", encoding="utf-8", errors="surrogateescape")
    temporary.replace(file)
