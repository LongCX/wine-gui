#!/usr/bin/env python3
"""Build the free fonts that Wine GUI installs into every Windows environment.

Why these exist (measured with tests/winprobe and seen with tools/fontcheck on Wine 11):
  * Wine's own Tahoma has no Vietnamese letters, and it is the font behind every classic dialog.
  * Programs that look a font up by name, such as everything built on Chromium, find neither Segoe UI
    nor Segoe UI Emoji, and Liberation, which Linux offers instead of Arial and friends, asks for no
    smoothing at 9-17 pixels, exactly the sizes used on screen.
  * Wine draws a font's plain glyph when it has no colour, so in the emoji font every glyph has a layer.

  * Vietnamese programs from before Unicode are written for .VnTime or VNI-Times, which nobody may pass on.

Everything is derived from Noto, Liberation and Carlito (SIL Open Font License 1.1); the results are
OFL 1.1 too. Only advance widths follow Tahoma and Segoe UI (the latter from Microsoft's open Selawik),
so that programs keep their layout.

usage: build_fonts.py SRC_DIR OUT_DIR [ui|tahoma|sans|serif|mono|office|code|symbol|emoji|old ...]
"""
import json, os, subprocess, sys, tempfile, unicodedata as ud
from itertools import permutations

import pathops
from fontTools import subset
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.transform import Transform
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._c_m_a_p import cmap_format_4, cmap_format_12, cmap_format_14

from old_vietnamese import TCVN3, VNI_LETTERS, VNI_TONES

HERE = os.path.dirname(os.path.abspath(__file__))
UPM = 2048
VERSION = 99.0          # Wine keeps the face with the highest version, so ours must beat its built-in Tahoma
NOTO = "/usr/share/fonts/truetype/noto/"
LIBERATION = "/usr/share/fonts/truetype/liberation/"
CROSEXTRA = "/usr/share/fonts/truetype/crosextra/"

TEXT_RANGES = [(0x20, 0x7E), (0xA0, 0x24F), (0x250, 0x2FF), (0x300, 0x36F), (0x370, 0x52F),
               (0x1E00, 0x1EFF), (0x1F00, 0x1FFF), (0x2000, 0x20CF), (0x2100, 0x218F)]
SYMBOL_RANGES = [(0x2190, 0x23FF), (0x2460, 0x27BF), (0x27C0, 0x27FF), (0x2900, 0x297F), (0x2B00, 0x2BFF)]
INVISIBLE = ([0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x2060, 0xFEFF] + list(range(0x202A, 0x202F))
             + list(range(0xFE00, 0xFE10)) + list(range(0xE0020, 0xE0080)))
SCRIPTS = [("NotoSansThai", [(0x0E00, 0x0E7F)]), ("NotoSansHebrew", [(0x0590, 0x05FF), (0xFB1D, 0xFB4F)]),
           ("NotoSansArabic", [(0x0600, 0x06FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFC)])]
WGL4 = {0x2194, 0x2195, 0x25AA, 0x25AB, 0x25B6, 0x25C0, 0x263A, 0x2640, 0x2642, 0x2660, 0x2663, 0x2665, 0x2666}
TEXT_STYLE = {0x2764}   # the black emoji font draws the red heart hatched; a solid one looks better
VIET_BASE, VIET_TONE = "aăâeêioôơuưy", "\u0300\u0301\u0303\u0309\u0323"


# Fonts for programs from before Unicode: {ours: (TCVN3, VNI)}
OLD_FONTS = {"times": ("vntime", "vnitimes"), "arial": ("vnarial", "vnihelve"), "cour": ("vncour", None)}

FOREGROUND = 0xFFFF     # COLR: use the text colour


def in_ranges(cp, ranges):
    return any(a <= cp <= b for a, b in ranges)


# ---------------------------------------------------------------- outline helpers
def outline(glyphset, name, transform):
    """Outline of a glyph as a pathops.Path, components decomposed and transform applied."""
    rec = DecomposingRecordingPen(glyphset)
    glyphset[name].draw(rec)
    path = pathops.Path()
    rec.replay(TransformPen(path.getPen(glyphSet=None), transform))
    return path


def simplify(path):
    try:
        path.simplify(fix_winding=True, keep_starting_points=False)
    except pathops.PathOpsError:
        pass
    return path


def to_glyph(path):
    pen = TTGlyphPen(None)
    path.draw(Cu2QuPen(pen, 1.0, reverse_direction=False))
    return pen.glyph()


class Font:
    """Grows a TTFont glyph by glyph; finish() writes cmap, features and colour tables."""

    def __init__(self, ttfont=None):
        self.tt = ttfont
        self.order = list(ttfont.getGlyphOrder()) if ttfont else [".notdef"]
        self.cmap = dict(ttfont.getBestCmap()) if ttfont else {}
        self.glyphs, self.metrics = {}, {}
        self.names = set(self.order)
        self.liga = {}          # tuple(glyph names) -> glyph name
        self.color = {}         # glyph name -> [(layer glyph, rgba)]
        self.emoji = []         # characters that answer to VARIATION SELECTOR-16
        self.fixed = bool(ttfont and ttfont["post"].isFixedPitch)
        self._layer_cache = {}
        self.layer_names = set()

    def metrics_of(self, cp):
        name = self.cmap[cp]
        return self.metrics[name][0] if name in self.metrics else self.tt["hmtx"][name][0]

    def add(self, name, path, advance, cps=()):
        base, n = name, 1
        while name in self.names:
            name, n = f"{base}.{n}", n + 1
        glyph = to_glyph(path)
        self.glyphs[name] = glyph
        self.metrics[name] = (int(round(advance)), 0)
        self.order.append(name)
        self.names.add(name)
        for cp in cps:
            self.cmap[cp] = name
        return name

    def add_layers(self, name, layers):
        out = []
        for path, rgba in layers:
            key = tuple(map(str, path.segments))
            layer = self._layer_cache.get(key)
            if layer is None:
                layer = self.add(f"l{len(self._layer_cache):05d}", path, self.metrics[name][0])
                self._layer_cache[key] = layer
                self.layer_names.add(layer)
            out.append((layer, rgba))
        if out:
            self.color[name] = out


# ---------------------------------------------------------------- colour emoji: COLR v1 -> v0
class ColorSource:
    """Reads Noto Color Emoji (COLR v1) and flattens each emoji to plain coloured shapes."""
    SRC_IN, SOFT_LIGHT = 5, 20

    def __init__(self, path):
        self.tt = TTFont(path, lazy=True)
        self.gs, self.colr = self.tt.getGlyphSet(), self.tt["COLR"].table
        self.palette = [(c.red, c.green, c.blue, c.alpha / 255) for c in self.tt["CPAL"].palettes[0]]
        self.base = {r.BaseGlyph: r.Paint for r in self.colr.BaseGlyphList.BaseGlyphPaintRecord}
        self.cmap, self.upm = self.tt.getBestCmap(), self.tt["head"].unitsPerEm

    def _colour(self, paint):
        f = paint.Format
        if f in (2, 3):
            r, g, b, a = self.palette[paint.PaletteIndex]
            return r, g, b, a * paint.Alpha
        if 4 <= f <= 9:                                    # gradients: average over the colour line
            stops = [(s.StopOffset, *self.palette[s.PaletteIndex][:3], self.palette[s.PaletteIndex][3] * s.Alpha)
                     for s in paint.ColorLine.ColorStop]
            stops = [(0.0, *stops[0][1:])] + stops + [(1.0, *stops[-1][1:])]
            tot = [0.0] * 4
            for (o0, *c0), (o1, *c1) in zip(stops, stops[1:]):
                w = max(0.0, min(1, o1) - max(0, o0))
                a0, a1 = c0[3], c1[3]
                for i in range(3):
                    tot[i] += w * (c0[i] * a0 + c1[i] * a1) / 2
                tot[3] += w * (a0 + a1) / 2
            if tot[3] <= 0:
                return 0, 0, 0, 0
            return tuple(t / tot[3] for t in tot[:3]) + (tot[3],)
        return self._colour(paint.Paint) if hasattr(paint, "Paint") else (0, 0, 0, 0)

    def _walk(self, paint, tr):
        f = paint.Format
        if f == 1:
            for i in range(paint.FirstLayerIndex, paint.FirstLayerIndex + paint.NumLayers):
                yield from self._walk(self.colr.LayerList.Paint[i], tr)
        elif f == 10:
            yield outline(self.gs, paint.Glyph, tr), self._colour(paint.Paint)
        elif f == 11:
            yield from self._walk(self.base[paint.Glyph], tr)
        elif f == 32:
            mode = int(paint.CompositeMode)
            if mode == self.SRC_IN:                        # flag artwork cut out by the waving-flag shape
                clip = pathops.Path()
                for p, _ in self._walk(paint.BackdropPaint, tr):
                    clip = pathops.op(clip, p, pathops.PathOp.UNION)
                for p, c in self._walk(paint.SourcePaint, tr):
                    p = pathops.op(p, clip, pathops.PathOp.INTERSECTION)
                    if len(p):
                        yield p, c
            else:
                yield from self._walk(paint.BackdropPaint, tr)
                if mode != self.SOFT_LIGHT:                # soft light is only shading; v0 cannot express it
                    yield from self._walk(paint.SourcePaint, tr)
        elif hasattr(paint, "Paint"):
            yield from self._walk(paint.Paint, tr.transform(paint.getTransform()))

    def layers(self, glyph, tr, limit):
        got = []
        for path, (r, g, b, a) in self._walk(self.base[glyph], tr):
            if a <= 0.02 or not len(path):
                continue
            x0, y0, x1, y1 = path.bounds
            got.append(((x1 - x0) * (y1 - y0) * a, len(got), path, (round(r), round(g), round(b), round(a * 255))))
        if len(got) > limit:                               # drop the tiniest details, invisible at text sizes
            keep = {i for _, i, _, _ in sorted(got, key=lambda t: -t[0])[:limit]}
            got = [t for t in got if t[1] in keep]
        # merge neighbours of the same colour: fewer glyphs, identical picture
        out = []
        for _, _, path, c in got:
            if out and out[-1][1] == c and c[3] == 255:
                merged = pathops.Path(out[-1][0])
                path.draw(merged.getPen(glyphSet=None))
                out[-1] = (merged, c)
            else:
                out.append((path, c))
        return out


# ---------------------------------------------------------------- text part
def viet_ligatures(cmap):
    """Decomposed Vietnamese (NFD, or CP1258 'letter + tone') -> the precomposed letter."""
    out = {}
    for b in VIET_BASE + VIET_BASE.upper():
        for t in ("",) + tuple(VIET_TONE):
            ch = ud.normalize("NFC", b + t)
            if len(ch) != 1 or ord(ch) not in cmap:
                continue
            letter, *marks = ud.normalize("NFD", ch)
            seqs = {(letter, *p) for p in permutations(marks)} if marks else set()
            if t and len(marks) == 2:
                seqs |= {(b, t), (ud.normalize("NFC", letter + t), marks[0] if marks[0] != t else marks[1])}
            for s in seqs:
                if len(s) > 1 and all(ord(c) in cmap for c in s):
                    out[tuple(cmap[ord(c)] for c in s)] = cmap[ord(ch)]
    return out


def arabic_forms(cmap):
    """Joining forms, taken from Unicode's own presentation form characters."""
    tags, out = {"<initial>": "init", "<medial>": "medi", "<final>": "fina"}, {}
    plain = {}
    for cp in list(range(0xFB50, 0xFBB2)) + list(range(0xFE80, 0xFEFD)):
        kind, *base = ud.decomposition(chr(cp)).split() or [""]
        if cp in cmap and kind in tags and len(base) == 1 and int(base[0], 16) in cmap:
            out.setdefault(tags[kind], []).append(((cmap[int(base[0], 16)],), cmap[cp]))
            plain[(int(base[0], 16), tags[kind])] = cmap[cp]
    for cp in range(0xFEF5, 0xFEFD):                       # lam-alef
        kind, *base = ud.decomposition(chr(cp)).split()
        lam, alef = plain.get((0x644, "init" if kind == "<isolated>" else "medi")), plain.get((int(base[1], 16), "fina"))
        if lam and alef and cp in cmap:
            out.setdefault("rlig", []).append(((lam, alef), cmap[cp]))
    return out


def build_text(vf_path, weight, scale, width_axis, widths=None, ascent=2049, descent=514):
    """Text glyphs from the Noto Sans variable font. With `widths`, every letter is drawn at the
    width-axis position whose advance equals the requested one, so stems keep their proper weight."""
    vf = TTFont(vf_path)
    cmap = vf.getBestCmap()
    k = UPM / vf["head"].unitsPerEm * scale
    font = Font()
    font.glyphs[".notdef"] = to_glyph(outline(vf.getGlyphSet(location={"wght": weight}), ".notdef", Transform(k, 0, 0, k, 0, 0)))
    font.metrics[".notdef"] = (int(600 * k), 0)
    sets = {}

    def gs(wd):
        wd = round(wd * 4) / 4
        if wd not in sets:
            sets[wd] = vf.getGlyphSet(location={"wght": weight, "wdth": wd})
        return sets[wd]

    cap_top = vf["OS/2"].sCapHeight * k
    # dialogs cut off whatever hangs below the line, so descenders must fit the descent of the original
    lowest = min(outline(gs(width_axis), cmap[ord(c)], Transform(k, 0, 0, k, 0, 0)).bounds[1] for c in "gjpqy")
    shorten = min(1.0, descent / -lowest)
    for cp in sorted(c for c in cmap if in_ranges(c, TEXT_RANGES) and c not in INVISIBLE):
        g, wd, shift = cmap[cp], width_axis, 0
        mark = ud.category(chr(cp)) in ("Mn", "Me")
        target = None
        if widths and not mark:
            target = widths.get(f"{cp:04X}") or widths.get(f"{ord(ud.normalize('NFD', chr(cp))[0]):04X}")
        if target:
            lo, hi = 62.5, 100.0
            for _ in range(8):
                wd = (lo + hi) / 2
                lo, hi = (wd, hi) if gs(wd)[g].width * k < target else (lo, wd)
            shift = (target - gs(wd)[g].width * k) / 2
        adv = 0 if mark else (target or gs(wd)[g].width * k)
        path = simplify(outline(gs(wd), g, Transform(k, 0, 0, k, shift, 0)))
        if len(path) and path.bounds[3] > ascent and cp >= 0xC0:      # keep stacked accents inside the line
            top, limit = path.bounds[3], ascent
            squash = (limit - cap_top) / (top - cap_top)
            path = move_points(path, lambda y: cap_top + (y - cap_top) * squash if y > cap_top else y)
        if shorten < 1.0 and len(path) and path.bounds[1] < 0:
            path = move_points(path, lambda y: y * shorten if y < 0 else y)
        font.add(f"uni{cp:04X}" if cp < 0x10000 else f"u{cp:X}", path, adv, [cp])
    return font


def move_points(path, move):
    out = pathops.Path()
    pen = out.getPen(glyphSet=None)
    fix = lambda p: (p[0], move(p[1]))
    for verb, pts in path.segments:
        getattr(pen, verb)(*[None if p is None else fix(p) for p in pts])
    return out


# ---------------------------------------------------------------- extra glyphs shared by the UI fonts
class Extras:
    def __init__(self, src):
        self.mono = TTFont(os.path.join(src, "NotoEmoji-wght.ttf"))
        self.color_path = os.path.join(src, "NotoColorEmoji-gf-COLRv1.ttf")
        self.symbols = [TTFont(NOTO + f) for f in ("NotoSansSymbols2-Regular.ttf", "NotoSansSymbols-Regular.ttf", "NotoSansMath-Regular.ttf")]
        self._color = self._sequences = None

    @property
    def color(self):
        if self._color is None:
            self._color = ColorSource(self.color_path)
        return self._color

    @staticmethod
    def place(font, tt, gs, glyph, cp, k, cell=0):
        """Adds a glyph; with `cell` it is centred in whole cells of a monospaced font, shrunk if need be."""
        width = gs[glyph].width * k
        path = outline(gs, glyph, Transform(k, 0, 0, k, 0, 0))
        if cell:
            cells = 2 if cp >= 0x1F000 else 1
            fit = min(1.0, cells * cell / width) if width else 1.0
            if fit < 1.0 or len(path):
                path = outline(gs, glyph, Transform(k * fit, 0, 0, k * fit, (cells * cell - width * fit) / 2, 0))
            width = cells * cell
        return font.add(f"uni{cp:04X}" if cp < 0x10000 else f"u{cp:X}", path, width, [cp])

    def add_symbols(self, font, scale, cell=0, emoji=False):
        """Symbols; those that can also be emoji only if `emoji` or if every Windows text font has them."""
        can_be_emoji = set(self.mono.getBestCmap()) - WGL4
        for tt in self.symbols:
            gs, k = tt.getGlyphSet(), UPM / tt["head"].unitsPerEm * scale
            for cp, g in sorted(tt.getBestCmap().items()):
                if in_ranges(cp, SYMBOL_RANGES) and cp not in font.cmap and (emoji or cp not in can_be_emoji):
                    self.place(font, tt, gs, g, cp, k, cell)

    def add_mono_emoji(self, font, weight, em, cell=0, only_default=False):
        """Black emoji shapes; with `only_default` just the characters that are emoji unless asked otherwise."""
        gs, k = self.mono.getGlyphSet(location={"wght": weight}), UPM / self.mono["head"].unitsPerEm * em
        cmap = self.mono.getBestCmap()
        for cp, g in sorted(cmap.items()):
            if cp >= 0x203C and cp not in INVISIBLE and cp not in font.cmap and cp not in (0x2122, 0x2139) and (not only_default or ud_emoji_presentation(cp)):
                self.place(font, self.mono, gs, g, cp, k, cell)
        if only_default:
            return
        # a hand with a skin tone is the plain hand, a family or a profession its first person
        for seq, lig in self.sequences.items():
            if all(cp in font.cmap for cp in seq) and not 0x1F1E6 <= seq[0] <= 0x1F1FF and 0x20E3 not in seq:
                font.liga.setdefault(tuple(font.cmap[cp] for cp in seq), font.cmap[seq[0]])

    @property
    def sequences(self):
        """Emoji made of several characters, with their glyph in the black emoji font."""
        if self._sequences is None:
            names, self._sequences = {g: cp for cp, g in self.mono.getBestCmap().items()}, {}
            for comp, lig in ligatures(self.mono).items():
                cps = tuple(names.get(c, 0) for c in comp)
                if all(cps):
                    self._sequences[cps] = lig
        return self._sequences

    def add_invisible(self, font):
        for cp in INVISIBLE:
            if cp not in font.cmap:
                font.add(f"u{cp:X}", pathops.Path(), 0, [cp])

    def add_scripts(self, font, bold, scale=1.0):
        """Thai, Hebrew and Arabic for programs that draw text without any fallback."""
        for name, ranges in SCRIPTS:
            tt = TTFont(NOTO + name + ("-Bold.ttf" if bold else "-Regular.ttf"))
            gs, k = tt.getGlyphSet(), UPM / tt["head"].unitsPerEm * scale
            for cp, g in sorted(tt.getBestCmap().items()):
                if in_ranges(cp, ranges) and cp not in font.cmap:
                    font.add(f"uni{cp:04X}", outline(gs, g, Transform(k, 0, 0, k, 0, 0)), gs[g].width * k, [cp])

    def add_colour(self, font, em, limit, total=65000):
        """Colour layers for programs that draw with DirectWrite (Chromium, Electron, Qt, ...)."""
        src, k = self.color, UPM / self.color.upm * em
        mono_gs, mono_k = self.mono.getGlyphSet(location={"wght": 400}), UPM / self.mono["head"].unitsPerEm * em
        tr, done, used = Transform(k, 0, 0, k, 0, 0), {}, 0
        for cp, g in sorted(src.cmap.items()):
            if g not in src.base or cp not in font.cmap or cp < 0x203C:
                continue
            name, layers = font.cmap[cp], src.layers(g, tr, limit)
            font.metrics[name] = (int(round(src.gs[g].width * k)), 0)
            font.add_layers(name, layers)
            used += len(layers)
            done[g] = name
            font.emoji.append(cp)
        inv = {g: cp for cp, g in src.cmap.items()}
        for comp, lig in sorted(ligatures(src.tt).items(), key=lambda kv: (len(kv[0]), kv[0])):
            cps = [inv.get(c) for c in comp]
            if lig not in src.base or None in cps or any(c not in font.cmap for c in cps):
                continue
            if lig not in done:
                layers = src.layers(lig, tr, limit)
                if used + len(layers) > total:
                    continue
                shape = next((self.sequences[s] for s in (tuple(cps), tuple(c for c in cps if c != 0xFE0F)) if s in self.sequences), None)
                path = outline(mono_gs, shape, Transform(mono_k, 0, 0, mono_k, 0, 0)) if shape else font_path(font, font.cmap[cps[0]])
                name = font.add(f"seq{len(done)}", path, src.gs[lig].width * k)
                font.add_layers(name, layers)
                used += len(layers)
                done[lig] = name
            font.liga[tuple(font.cmap[c] for c in cps)] = done[lig]
            bare = tuple(font.cmap[c] for c in cps if c != 0xFE0F)
            if len(bare) > 1:
                font.liga.setdefault(bare, done[lig])
        for name in font.order[1:]:                        # see the note on Direct2D at the top
            if name not in font.color and not name.startswith("l0") and name not in font.layer_names:
                font.color[name] = [(name, FOREGROUND)]


def ligatures(tt):
    out = {}
    for lookup in tt["GSUB"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            if sub.LookupType == 4:
                for first, ligs in sub.ligatures.items():
                    for lig in ligs:
                        out[(first, *lig.Component)] = lig.LigGlyph
    return out


def font_path(font, name):
    path = pathops.Path()
    glyph = font.glyphs.get(name)
    if glyph is not None and glyph.numberOfContours > 0:
        glyph.draw(path.getPen(glyphSet=None), None)
    return path


_EP = None


def ud_emoji_presentation(cp):
    """True for characters that are colourful by default (Unicode Emoji_Presentation)."""
    global _EP
    if _EP is None:
        s = ("231A 231B 23E9-23EC 23F0 23F3 25FD 25FE 2614 2615 2648-2653 267F 2693 26A1 26AA 26AB 26BD 26BE 26C4 26C5 26CE 26D4 26EA "
             "26F2 26F3 26F5 26FA 26FD 2705 270A 270B 2728 274C 274E 2753-2755 2757 2795-2797 27B0 27BF 2B1B 2B1C 2B50 2B55")
        _EP = set()
        for part in s.split():
            a, _, b = part.partition("-")
            _EP.update(range(int(a, 16), int(b or a, 16) + 1))
    return cp in _EP or cp >= 0x1F000


# ---------------------------------------------------------------- writing
def finish(font, out, family, bold, metrics, copyright_, autohint=False, italic=False):
    if font.tt is None:
        fb = FontBuilder(UPM, isTTF=True)
        fb.setupGlyphOrder(font.order)
        fb.setupCharacterMap({0x20: font.cmap.get(0x20, ".notdef")})
        fb.setupGlyf(font.glyphs)
        glyf = fb.font["glyf"]
        fb.setupHorizontalMetrics({n: (font.metrics[n][0], getattr(glyf[n], "xMin", 0) if glyf[n].numberOfContours else 0) for n in font.order})
        fb.setupHorizontalHeader(ascent=metrics["asc"], descent=-metrics["desc"], lineGap=0)
        fb.setupNameTable({})
        fb.setupOS2()
        fb.setupPost(keepGlyphNames=False)
        tt = fb.font
    else:
        tt = font.tt
        tt.setGlyphOrder(font.order)
        glyf, hmtx = tt["glyf"], tt["hmtx"]
        glyf.glyphOrder = font.order
        for n, g in font.glyphs.items():
            if g.numberOfContours:
                g.recalcBounds(glyf)
            glyf.glyphs[n] = g
        for n, (adv, _) in font.metrics.items():
            g = glyf.glyphs[n]
            hmtx.metrics[n] = (adv, getattr(g, "xMin", 0) if getattr(g, "numberOfContours", 0) else 0)
        for tag in ("GSUB", "GPOS", "GDEF", "kern", "DSIG", "VDMX", "hdmx", "LTSH", "FFTM", "PCLT", "MATH", "STAT", "meta"):
            if tag in tt:
                del tt[tag]
        tt["post"].formatType = 3.0
    # cmap: BMP + full range
    cm = tt["cmap"]
    cm.tableVersion, cm.tables = 0, []
    bmp = {c: g for c, g in font.cmap.items() if c < 0x10000}
    for cls, fmt, plat, enc, table in ((cmap_format_4, 4, 0, 3, bmp), (cmap_format_12, 12, 0, 4, font.cmap),
                                       (cmap_format_4, 4, 3, 1, bmp), (cmap_format_12, 12, 3, 10, font.cmap)):
        sub = cls(fmt)
        sub.platformID, sub.platEncID, sub.language, sub.format, sub.cmap = plat, enc, 0, fmt, table
        if fmt == 12:
            sub.reserved = sub.length = sub.nGroups = 0
        cm.tables.append(sub)
    if font.emoji:              # without this Chromium takes "❤️" for something the font does not have
        sub = cmap_format_14(14)
        sub.platformID, sub.platEncID, sub.language, sub.format, sub.cmap = 0, 5, 0xFF, 14, {}
        # naming a glyph now and then splits long runs, of which fontTools can only write 256 at a time
        sub.uvsDict = {0xFE0F: [(cp, None if cp % 200 else font.cmap[cp]) for cp in sorted({*font.emoji, *map(ord, "0123456789#*")})]}
        cm.tables.append(sub)
    # names
    style = " ".join(["Bold"] * bold + ["Italic"] * italic) or "Regular"
    name = tt["name"]
    name.names = []
    for nid, text in ((0, copyright_), (1, family), (2, style), (3, f"WineGui {family} {style} {VERSION:.3f}"),
                      (4, family + ("" if style == "Regular" else " " + style)), (5, f"Version {VERSION:.3f}"),
                      (6, family.replace(" ", "") + "-" + style.replace(" ", "")), (8, "Wine GUI"),
                      (13, "This Font Software is licensed under the SIL Open Font License, Version 1.1."),
                      (14, "https://openfontlicense.org")):
        name.setName(text, nid, 3, 1, 0x409)
    head, os2 = tt["head"], tt["OS/2"]
    head.fontRevision, head.unitsPerEm = VERSION, UPM
    head.macStyle = bold * 1 + italic * 2
    os2.version = 4
    os2.usWeightClass, os2.usWidthClass, os2.fsType = (700 if bold else 400), 5, 0
    os2.fsSelection = bold * 0x20 + italic * 0x01 or 0x40
    os2.achVendID = "WGUI"
    if metrics:   # otherwise the source font's own, which already match the font it stands in for
        os2.usWinAscent, os2.usWinDescent = metrics["asc"], metrics["desc"]
        os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = metrics.get("typo", (metrics["asc"], -metrics["desc"], 0))
        tt["hhea"].ascent, tt["hhea"].descent, tt["hhea"].lineGap = metrics["asc"], -metrics["desc"], 0
        os2.sxHeight, os2.sCapHeight = metrics["xh"], metrics["cap"]
    os2.usDefaultChar, os2.usBreakChar, os2.usMaxContext = 0, 32, 8
    os2.usFirstCharIndex, os2.usLastCharIndex = min(font.cmap), min(max(font.cmap), 0xFFFF)
    lower = [font_adv(tt, font, ord(c)) for c in "abcdefghijklmnopqrstuvwxyz"]
    os2.xAvgCharWidth = int(sum(lower) / 26) if all(lower) else UPM
    if font.tt is None or not os2.panose.bFamilyType:
        p = os2.panose
        p.bFamilyType, p.bSerifStyle, p.bWeight, p.bProportion = 2, 11, (8 if bold else 6), (9 if font.fixed else 4)
        p.bContrast, p.bStrokeVariation, p.bArmStyle, p.bLetterForm, p.bMidline, p.bXHeight = 3, 5, 4, 4, 2, 4
    tt["post"].isFixedPitch = int(font.fixed)
    os2.recalcUnicodeRanges(tt)
    # Latin 1/2, Cyrillic, Greek, Turkish, Baltic and - the point of all this - Vietnamese (bit 8)
    cp = 0b1_1001_1111 if ord("ế") in font.cmap else 1
    cp |= (0x0E01 in font.cmap) << 16 | (0x05D0 in font.cmap) << 5 | (0x0627 in font.cmap) << 6
    os2.ulCodePageRange1, os2.ulCodePageRange2 = cp, 0
    # features
    viet = viet_ligatures(font.cmap)
    ligas = {**viet, **font.liga}
    joining = arabic_forms(font.cmap)
    marks = sorted({g for c, g in font.cmap.items() if ud.category(chr(c)) == "Mn" and c < 0x3000})
    if ligas:
        rules = "\n".join(f"  sub {' '.join(s)} by {l};" for s, l in sorted(ligas.items(), key=lambda kv: -len(kv[0])))
        fea = f"feature ccmp {{\n{rules}\n}} ccmp;\n"
        if marks:
            fea += f"table GDEF {{ GlyphClassDef , , [{' '.join(marks)}], ; }} GDEF;\n"
        for tag, subs in joining.items():
            fea += f"feature {tag} {{\n" + "\n".join(f"  sub {' '.join(s)} by {g};" for s, g in subs) + f"\n}} {tag};\n"
        fea = ("languagesystem DFLT dflt; languagesystem latn dflt; languagesystem latn VIT;\n"
               + ("languagesystem arab dflt;\n" if joining else "") + fea)
        addOpenTypeFeaturesFromString(tt, fea)
    # colour
    if font.color:
        palette, index = [], {}
        records = {}
        for g, layers in font.color.items():
            records[g] = []
            for layer, rgba in layers:
                if rgba == FOREGROUND:
                    records[g].append((layer, FOREGROUND))
                    continue
                if rgba not in index:
                    index[rgba] = len(palette)
                    palette.append(rgba)
                records[g].append((layer, index[rgba]))
        from fontTools.colorLib.builder import buildCOLR, buildCPAL
        tt["COLR"] = buildCOLR(records, version=0, glyphMap=tt.getReverseGlyphMap())
        tt["CPAL"] = buildCPAL([[tuple(v / 255 for v in c) for c in palette]])
    gasp = newTable("gasp")
    gasp.version, gasp.gaspRange = 1, {0xFFFF: 0x000F}
    tt["gasp"] = gasp
    if autohint:
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, "a.ttf"), os.path.join(d, "b.ttf")
            tt.save(a)
            subprocess.run(["ttfautohint", "-l", "8", "-r", "50", "-G", "200", "-x", "14", "-D", "latn", "-f", "none", "-a", "qsq", "-X", "", "-W", a, b], check=True)
            os.replace(b, out)
        return
    tt.save(out)
    print(f"{os.path.basename(out):16s} {os.path.getsize(out)/1e6:5.2f} MB  {len(font.order):6d} glyphs  {len(font.cmap):5d} chars  {len(font.color):5d} colour  {len(ligas):5d} sequences", flush=True)


def font_adv(tt, font, cp):
    g = font.cmap.get(cp)
    return tt["hmtx"][g][0] if g else 0


NOTO_COPY = "Copyright 2022 The Noto Project Authors (https://github.com/notofonts, https://github.com/googlefonts/noto-emoji). Modified for Wine GUI."
LIB_COPY = "Digitized data copyright (c) 2010 Google Corporation. Copyright (c) 2012 Red Hat, Inc. Copyright 2022 The Noto Project Authors. Modified and renamed for Wine GUI."
CARLITO_COPY = "Copyright (c) 2013, tyPoland Lukasz Dziedzic. Copyright 2022 The Noto Project Authors. Modified and renamed for Wine GUI."

STYLES = {"": (False, False), "bd": (True, False), "i": (False, True), "bi": (True, True)}
UI_METRICS = dict(asc=2210, desc=514, typo=(1491, -431, 307), xh=1055, cap=1406)
# built from a font that already has the right widths: Windows file name -> source file
RENAMED = {
    "sans": ("WineGui Sans", LIB_COPY, {"arial.ttf": "LiberationSans-Regular", "arialbd.ttf": "LiberationSans-Bold",
             "ariali.ttf": "LiberationSans-Italic", "arialbi.ttf": "LiberationSans-BoldItalic"}),
    "serif": ("WineGui Serif", LIB_COPY, {"times.ttf": "LiberationSerif-Regular", "timesbd.ttf": "LiberationSerif-Bold",
              "timesi.ttf": "LiberationSerif-Italic", "timesbi.ttf": "LiberationSerif-BoldItalic"}),
    "mono": ("WineGui Mono", LIB_COPY, {"cour.ttf": "LiberationMono-Regular", "courbd.ttf": "LiberationMono-Bold",
             "couri.ttf": "LiberationMono-Italic", "courbi.ttf": "LiberationMono-BoldItalic"}),
    "office": ("WineGui Office", CARLITO_COPY, {"calibri.ttf": "Carlito-Regular", "calibrib.ttf": "Carlito-Bold",
               "calibrii.ttf": "Carlito-Italic", "calibriz.ttf": "Carlito-BoldItalic"}),
}


def hinted_text(source, weight, scale, wdth, widths, metrics, bold):
    text = build_text(source, weight, scale, wdth, widths, metrics["asc"], metrics["desc"])
    with tempfile.TemporaryDirectory() as d:
        tmp = os.path.join(d, "t.ttf")
        finish(text, tmp, "tmp", bold, metrics, "", autohint=True)
        tt = TTFont(tmp)
        tt.ensureDecompiled()
    f = Font(tt)
    f.cmap = {cp: tt.getGlyphOrder()[text.order.index(g)] for cp, g in text.cmap.items()}
    f.glyphs = {}
    return f


def complete(ex, font, bold, cell=0):
    """What every text font gets besides its letters. No emoji, as on Windows: a program that finds
    them here never looks for the coloured ones."""
    ex.add_invisible(font)
    ex.add_scripts(font, bold)
    ex.add_symbols(font, 0.95, cell)


# ---------------------------------------------------------------- Vietnamese before Unicode
def old_vietnamese(out):
    """.VnTime and VNI-Times from the fonts for Times New Roman and so on, which must be in `out` already."""
    for base, (tcvn, vni) in OLD_FONTS.items():
        for ending, new in ("", ""), ("bd", "b"), ("i", "i"), ("bi", "bi"):
            source = f"{out}/{base}{ending}.ttf"
            if base == "cour" and new:
                continue                    # Windows makes these up well enough
            tt = TTFont(source)
            glyphs = tt.getBestCmap()
            western = {cp: glyphs[cp] for cp in [*range(0x20, 0x7F), *range(0xA0, 0x100)]}
            small = western | {code: glyphs[ord(letter)] for letter, code in TCVN3.items()}
            save_old(tt, small, f"{out}/{tcvn}{new}.ttf")
            capital = {cp: glyphs[ord(chr(cp).upper())] if chr(cp).isascii() else name for cp, name in western.items()}
            capital |= {code: glyphs[ord(letter.upper())] for letter, code in TCVN3.items()}
            save_old(TTFont(source), capital, f"{out}/{tcvn}h{new}.ttf")
            if vni:
                tt = TTFont(source)
                codes = western | {ord(place): glyphs[ord(letter)] for letter, place in VNI_LETTERS.items()}
                codes |= {ord(place.upper()): glyphs[ord(letter.upper())] for letter, place in VNI_LETTERS.items()}
                for letter, place in VNI_TONES.items():
                    for change in str.lower, str.upper:
                        codes[ord(change(place))] = tone_glyph(tt, glyphs, change(ud.normalize("NFC", letter)))
                save_old(tt, codes, f"{out}/{vni}{new}.ttf")


def tone_glyph(tt, glyphs, letter):
    """What a letter has more than its base, as a glyph without width that falls on the letter before it."""
    plain = ud.normalize("NFD", letter)[0]
    over = "a" if "\u0306" in ud.normalize("NFD", letter) else "aeo" if "\u0302" in ud.normalize("NFD", letter) else "aeouy"
    width = lambda ch: tt["hmtx"][glyphs[ord(ch)]][0]
    middle = sum(width(ch.upper() if letter.isupper() else ch) for ch in over) / len(over) / 2
    shapes, move = tt.getGlyphSet(), Transform(1, 0, 0, 1, -middle - width(plain) / 2, 0)
    tone = pathops.op(outline(shapes, glyphs[ord(letter)], move), outline(shapes, glyphs[ord(plain)], move), pathops.PathOp.DIFFERENCE)
    kept = pathops.Path()
    for contour in tone.contours:
        if abs(contour.area) > 2000:        # hairlines where the two letters are not exactly alike
            contour.draw(kept.getPen())
    name = f"tone{ord(letter):04X}"
    tt["glyf"][name] = to_glyph(kept)
    tt["glyf"][name].recalcBounds(tt["glyf"])
    tt["hmtx"][name] = (0, tt["glyf"][name].xMin)
    return name


def save_old(tt, codes, file):
    """Keep only these glyphs, under these codes."""
    for byte in range(0x80, 0x100):
        western = bytes([byte]).decode("cp1252", "ignore")
        name = codes.get(ord(western)) if western else None
        if name is None and western and ord(western) in tt.getBestCmap():
            name = codes[ord(western)] = tt.getBestCmap()[ord(western)]
        if name:                            # the same byte in a program that runs with the Vietnamese code page, or as a symbol
            codes[ord(bytes([byte]).decode("cp1258", "replace"))] = codes[0xF000 + byte] = name
    codes.pop(0xFFFD, None)
    table = cmap_format_4(4)
    table.platformID, table.platEncID, table.language, table.cmap = 3, 1, 0, codes
    tt["cmap"].tables = [table]
    options = subset.Options(layout_features=[], name_IDs=["*"], name_languages=["*"], notdef_outline=True, glyph_names=False, hinting=True)
    options.drop_tables += ["GSUB", "GPOS", "GDEF", "DSIG", "kern"]
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=codes)
    subsetter.subset(tt)
    tt["OS/2"].ulCodePageRange1, tt["OS/2"].ulCodePageRange2 = 1, 0     # Western: with "Vietnamese" Windows would translate the text
    tt.save(file)


def build(kind, src, out):
    os.makedirs(out, exist_ok=True)
    if kind == "old":
        return old_vietnamese(out)
    ex = Extras(src)
    noto_sans, noto_mono = (os.path.join(src, f) for f in ("NotoSans-wdth-wght.ttf", "NotoSansMono-wdth-wght.ttf"))
    widths = json.load(open(os.path.join(HERE, "widths.json")))
    if kind in RENAMED:
        family, copyright_, files = RENAMED[kind]
        for file, source in files.items():
            tt = TTFont((CROSEXTRA if kind == "office" else LIBERATION) + source + ".ttf")
            tt.ensureDecompiled()
            f = Font(tt)
            bold, italic = "Bold" in source, "Italic" in source
            complete(ex, f, bold, f.metrics_of(0x20) if kind == "mono" else 0)
            finish(f, os.path.join(out, file), family, bold, None, copyright_, italic=italic)
    elif kind == "tahoma":
        m = dict(asc=2049, desc=423, typo=(1566, -423, 59), xh=1117, cap=1489)
        for bold, file in ((False, "tahoma.ttf"), (True, "tahomabd.ttf")):
            f = hinted_text(noto_sans, 700 if bold else 400, 1.02, 87.5, widths["tahoma"]["bold" if bold else "regular"], m, bold)
            complete(ex, f, bold)
            finish(f, os.path.join(out, file), "Tahoma", bold, m, NOTO_COPY)
    elif kind == "ui":
        for bold, file in ((False, "segoeui.ttf"), (True, "segoeuib.ttf")):
            f = hinted_text(noto_sans, 700 if bold else 400, 0.965, 94, widths["segoeui"]["bold" if bold else "regular"], UI_METRICS, bold)
            complete(ex, f, bold)
            finish(f, os.path.join(out, file), "WineGui UI", bold, UI_METRICS, NOTO_COPY)
    elif kind == "code":
        m, cell = dict(asc=1884, desc=514, typo=(1521, -527, 350), xh=1004, cap=1307), 1126   # 0.55 em
        for bold, file in ((False, "consola.ttf"), (True, "consolab.ttf")):
            f = hinted_text(noto_mono, 700 if bold else 400, 0.92, 98, dict.fromkeys((f"{c:04X}" for c in range(0x20, 0x2190)), cell), m, bold)
            f.fixed = True
            complete(ex, f, bold, cell)
            finish(f, os.path.join(out, file), "WineGui Code", bold, m, NOTO_COPY)
    elif kind == "symbol":
        f = hinted_text(noto_sans, 400, 0.965, 94, widths["segoeui"]["regular"], UI_METRICS, False)
        ex.add_invisible(f); ex.add_mono_emoji(f, 400, 0.95, only_default=True); ex.add_symbols(f, 1.0, emoji=True); ex.add_mono_emoji(f, 400, 0.95)
        finish(f, os.path.join(out, "seguisym.ttf"), "WineGui Symbols", False, UI_METRICS, NOTO_COPY)
    elif kind == "emoji":
        f = build_text(noto_sans, 400, 0.965, 94, widths["segoeui"]["regular"], UI_METRICS["asc"])
        ex.add_invisible(f)
        for tt in ex.symbols:
            for cp in TEXT_STYLE & set(tt.getBestCmap()) - set(f.cmap):
                ex.place(f, tt, tt.getGlyphSet(), tt.getBestCmap()[cp], cp, UPM / tt["head"].unitsPerEm)
        gs, k = ex.mono.getGlyphSet(location={"wght": 400}), UPM / ex.mono["head"].unitsPerEm
        if 0x20E3 not in f.cmap:
            f.add("uni20E3", outline(gs, ex.mono.getBestCmap()[0x20E3], Transform(k, 0, 0, k, 0, 0)), 0, [0x20E3])
        ex.add_mono_emoji(f, 400, 1.0)
        f.liga.clear()
        ex.add_colour(f, 1.0, 26)
        finish(f, os.path.join(out, "seguiemj.ttf"), "WineGui Emoji", False, UI_METRICS, NOTO_COPY)
    else:
        sys.exit(f"unknown font {kind}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    for kind in sys.argv[3:] or ("ui", "tahoma", "sans", "serif", "mono", "office", "code", "symbol", "emoji", "old"):
        build(kind, sys.argv[1], sys.argv[2])
