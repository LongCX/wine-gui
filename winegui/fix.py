"""The language fix: fonts and registry settings for one Wine environment.

What each part repairs is explained in docs/ban-va-ngon-ngu.md. Applying it twice does no harm, and
nothing here touches a font that a program or the user installed.
"""
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

from . import paths, registry, wine

STAMP = ".wine-gui-fix.json"
OURS = "WineGui"        # how the unique name inside our fonts starts

# Windows file name -> the font it stands for. The files carry neutral names and get the Windows one
# when they are copied: programs look for "Segoe UI", and some, like all of Chromium, check that the
# font they were given is really called that.
FONT_FILES = {
    "tahoma.ttf": ("Tahoma", "Regular"), "tahomabd.ttf": ("Tahoma", "Bold"),
    "segoeui.ttf": ("Segoe UI", "Regular"), "segoeuib.ttf": ("Segoe UI", "Bold"),
    "arial.ttf": ("Arial", "Regular"), "arialbd.ttf": ("Arial", "Bold"),
    "ariali.ttf": ("Arial", "Italic"), "arialbi.ttf": ("Arial", "Bold Italic"),
    "times.ttf": ("Times New Roman", "Regular"), "timesbd.ttf": ("Times New Roman", "Bold"),
    "timesi.ttf": ("Times New Roman", "Italic"), "timesbi.ttf": ("Times New Roman", "Bold Italic"),
    "cour.ttf": ("Courier New", "Regular"), "courbd.ttf": ("Courier New", "Bold"),
    "couri.ttf": ("Courier New", "Italic"), "courbi.ttf": ("Courier New", "Bold Italic"),
    "calibri.ttf": ("Calibri", "Regular"), "calibrib.ttf": ("Calibri", "Bold"),
    "calibrii.ttf": ("Calibri", "Italic"), "calibriz.ttf": ("Calibri", "Bold Italic"),
    "consola.ttf": ("Consolas", "Regular"), "consolab.ttf": ("Consolas", "Bold"),
    "seguisym.ttf": ("Segoe UI Symbol", "Regular"), "seguiemj.ttf": ("Segoe UI Emoji", "Regular"),
}
# For programs from before Unicode. In these fonts Vietnamese letters stand where others have Western ones,
# the way TCVN3 (.VnTime) and VNI (VNI-Times) arranged them. An H at the end means capitals only.
# Wine ignores every font whose name begins with a dot, so .VnTime is called VnTime and stands in for it.
FONT_FILES |= {file + ending + ".ttf": (family, style) for file, family in {
    "vntime": "VnTime", "vntimeh": "VnTimeH", "vnarial": "VnArial", "vnarialh": "VnArialH", "vnitimes": "VNI-Times", "vnihelve": "VNI-Helve",
}.items() for ending, style in (("", "Regular"), ("b", "Bold"), ("i", "Italic"), ("bi", "Bold Italic"))}
FONT_FILES |= {"vncour.ttf": ("VnCourier New", "Regular"), "vncourh.ttf": ("VnCourier NewH", "Regular")}

# Windows font -> the one that stands in for it. Wine ignores an entry once the real font is installed.
REPLACEMENTS = {
    "Segoe UI": ("Segoe UI Light", "Segoe UI Semilight", "Segoe UI Semibold", "Segoe UI Black", "Segoe UI Variable",
                 "Segoe UI Variable Text", "Segoe UI Variable Display", "Trebuchet MS", "Candara", "Corbel", "Leelawadee UI"),
    "Arial": ("Arial Unicode MS", "Helvetica", "Microsoft Sans Serif"),
    "Times New Roman": ("Times", "Cambria", "Georgia", "Constantia", "Palatino Linotype", "Book Antiqua"),
    "Courier New": ("Lucida Console",),
    "Calibri": ("Calibri Light",),
    "Consolas": ("Cascadia Code", "Cascadia Mono"),
    "DejaVu Sans": ("Verdana",),
    "Noto Sans CJK JP": ("MS PGothic", "MS UI Gothic", "Meiryo", "Meiryo UI", "Yu Gothic", "Yu Gothic UI", "Yu Gothic Medium"),
    "Noto Sans Mono CJK JP": ("MS Gothic",),
    "Noto Serif CJK JP": ("MS Mincho", "MS PMincho", "Yu Mincho"),
    "Noto Sans CJK SC": ("SimSun", "SimHei", "Microsoft YaHei", "Microsoft YaHei UI", "DengXian"),
    "Noto Sans Mono CJK SC": ("NSimSun",),
    "Noto Serif CJK SC": ("KaiTi", "FangSong"),
    "Noto Sans CJK TC": ("PMingLiU", "Microsoft JhengHei", "Microsoft JhengHei UI"),
    "Noto Sans Mono CJK TC": ("MingLiU",),
    "Noto Sans CJK KR": ("Gulim", "Dotum", "Malgun Gothic"),
    "Noto Sans Mono CJK KR": ("GulimChe", "DotumChe"),
    "Noto Serif CJK KR": ("Batang", "BatangChe", "Gungsuh"),
}
for _target, _names in {
    "VnTime": (".VnTime", ".VnBodoni", ".VnBook-Antiqua", ".VnCentury Schoolbook", ".VnClarendon", ".VnGaramond", ".VnSouthern", ".VnTifani Heavy"),
    "VnArial": (".VnArial", ".VnArial Narrow", ".VnAvant", ".VnGothic", ".VnHelvetIns", ".VnMS Sans Serif", ".VnSans Serif", ".VnTahoma", ".VnTeknical", ".VnUniverse", ".VnVerdana", ".VnVogue"),
    "VnCourier New": (".VnCourier New", ".VnCourier"),
}.items():
    REPLACEMENTS |= {_target: _names, _target + "H": tuple(name + "H" for name in _names)}
REPLACEMENTS |= {
    "VNI-Times": ("VNI-Book", "VNI-Centur", "VNI-Garam", "VNI-Palatin"),
    "VNI-Helve": ("VNI-Aptima", "VNI-Avo", "VNI-Couri", "VNI-Franko", "VNI-Helve-Condense", "VNI-Swiss-Condense", "VNI-Tekon", "VNI-Univer"),
}
# Some distributions package the serif fonts separately, and a name that leads nowhere is worse than sans.
SERIF_FALLBACK = {"Noto Serif CJK JP": "Noto Sans CJK JP", "Noto Serif CJK SC": "Noto Sans CJK SC", "Noto Serif CJK KR": "Noto Sans CJK KR"}


def system_families():
    out = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True).stdout
    return {name.strip() for line in out.splitlines() for name in line.split(",")}


def registry_changes(installed, families):
    """`installed` are the font files we put into the environment."""
    families = families | {family for family, _ in FONT_FILES.values()}
    replacements = {}
    for target, names in REPLACEMENTS.items():
        if target not in families:
            target = SERIF_FALLBACK.get(target, "")
        replacements |= dict.fromkeys(names, target if target in families else None)
    listed = {}
    for file in installed:
        family, style = FONT_FILES[file]
        listed[f"{family}{'' if style == 'Regular' else ' ' + style} (TrueType)"] = file
    return {
        r"HKCU\Software\Wine\Fonts\Replacements": replacements,
        # Uniscribe files characters above U+FFFF under script 0
        r"HKCU\Software\Wine\Uniscribe\Fallback": {"0": "Segoe UI Emoji"},
        # DirectWrite only knows fonts that are listed here
        r"HKLM\Software\Microsoft\Windows NT\CurrentVersion\Fonts": listed,
        # Wine's note of fonts it listed there itself. It would take our Tahoma off the list, together
        # with its own that ours replaces, and Chromium does not start without Tahoma.
        r"HKCU\Software\Wine\Fonts\External Fonts": dict.fromkeys(listed),
        # smooth letters
        r"HKCU\Control Panel\Desktop": {"FontSmoothing": "2", "FontSmoothingType": 1, "FontSmoothingGamma": 1400, "FontSmoothingOrientation": 1},
    }


def fingerprint():
    """Changes when the fix does, so that environments are updated."""
    digest = hashlib.sha256(json.dumps([REPLACEMENTS, FONT_FILES], sort_keys=True).encode())
    for file in sorted(paths.fonts().glob("*.ttf")):
        digest.update(f"{file.name}:{file.stat().st_size}:{int(file.stat().st_mtime)}".encode())
    return digest.hexdigest()[:16]


def stamp(prefix):
    try:
        return json.loads((Path(prefix) / STAMP).read_text())
    except (OSError, ValueError):
        return {}


def is_current(prefix):
    return stamp(prefix).get("fingerprint") == fingerprint()


def _tables(font, start=0):
    """{tag: (position of its entry, offset, length)} of a TrueType file, or of one font in a collection."""
    count, = struct.unpack_from(">H", font, start + 4)
    entries = [struct.unpack_from(">4sIII", font, start + 12 + 16 * i) for i in range(count)]
    return {tag: (start + 12 + 16 * i, offset, length) for i, (tag, _, offset, length) in enumerate(entries)}


def names(font, start=0):
    """{name id: text} from the name table, in English if there is a choice."""
    start = _tables(font, start)[b"name"][1]
    count, strings = struct.unpack_from(">HH", font, start + 2)
    found, rank = {}, {}
    for i in range(count):
        platform, _, language, name_id, length, offset = struct.unpack_from(">6H", font, start + 6 + 12 * i)
        better = 3 if (platform, language) == (3, 0x409) else 2 if platform == 3 else 1 if platform == 1 else 0
        if better > rank.get(name_id, 0):
            text = font[start + strings + offset:start + strings + offset + length]
            found[name_id], rank[name_id] = text.decode("utf-16-be" if platform == 3 else "mac-roman", "replace"), better
    return found


def is_ours(file):
    try:
        return names(Path(file).read_bytes()).get(3, "").startswith(OURS)
    except (OSError, KeyError, struct.error):
        return False


def _sum(data):
    data = bytes(data) + bytes(-len(data) % 4)
    return sum(struct.unpack(f">{len(data) // 4}I", data)) & 0xFFFFFFFF


def named(font, family, style, mark=OURS):
    """The same font under another name. The copyright and licence texts inside stay."""
    texts = names(font)
    full = family if style == "Regular" else f"{family} {style}"
    texts |= {1: family, 2: style, 3: f"{mark};{full}", 4: full, 6: f"{family}-{style}".replace(" ", "")}
    texts.pop(16, None)
    texts.pop(17, None)
    records, strings = b"", b""
    for name_id, text in sorted(texts.items()):
        encoded = text.encode("utf-16-be")
        records += struct.pack(">6H", 3, 1, 0x409, name_id, len(encoded), len(strings))
        strings += encoded
    table = struct.pack(">HHH", 0, len(texts), 6 + len(records)) + records + strings

    out = bytearray(font) + bytes(-len(font) % 4)
    tables = _tables(font)
    struct.pack_into(">III", out, tables[b"name"][0] + 4, _sum(table), len(out), len(table))
    out += table + bytes(-len(table) % 4)
    adjustment = tables[b"head"][1] + 8
    struct.pack_into(">I", out, adjustment, 0)
    struct.pack_into(">I", out, adjustment, (0xB1B0AFBA - _sum(out)) & 0xFFFFFFFF)
    return bytes(out)


def fonts_folder(prefix):
    target = Path(prefix) / "drive_c/windows/Fonts"
    if not target.is_dir() and target.parent.is_dir():
        target = next((p for p in target.parent.iterdir() if p.name.lower() == "fonts"), target)
    target.mkdir(parents=True, exist_ok=True)
    return target


def _copy_fonts(prefix):
    """Copies our fonts, but leaves a real Windows font of the same file name alone."""
    target = fonts_folder(prefix)
    there = {p.name.lower(): p for p in target.iterdir()}
    installed = []
    for name, (family, style) in FONT_FILES.items():
        existing = there.get(name)
        if existing and not is_ours(existing):
            continue
        new = target / (name + ".new")
        new.write_bytes(named((paths.fonts() / name).read_bytes(), family, style))
        new.replace(existing or target / name)
        installed.append(name)
    return installed


def apply(prefix):
    """Put the fix into an environment that already exists. Raises registry.Busy while programs run there."""
    prefix = Path(prefix)
    registry.wait_until_free(prefix)
    fonts = _copy_fonts(prefix)
    registry.write(prefix, registry_changes(fonts, system_families()))
    (prefix / STAMP).write_text(json.dumps({"fingerprint": fingerprint(), "wine": wine.version(), "fonts": fonts}))
    return fonts


def is_prefix(folder):
    return (Path(folder) / "drive_c").is_dir() and (Path(folder) / "system.reg").is_file()


def architecture(prefix):
    """win64 or win32."""
    head = (Path(prefix) / "system.reg").read_text(errors="replace")[:500]
    m = re.search(r"#arch=(\w+)", head)
    return m[1] if m else "win64"
