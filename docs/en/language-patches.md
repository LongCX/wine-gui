# Language patches and the Vietnamese typing fix

[Tiếng Việt](../language-patches.md) · **English**

Where the problems are in Wine 11.0, and what each part of the patch set repairs.

## Missing characters

`tests/winprobe/langprobe.cpp` asks Wine, character by character, whether it can draw each one through Windows' text APIs. Characters **missing** with the Tahoma font:

| Text API | Used by | Characters | Wine 11.0 | Wine GUI |
| --- | --- | --- | --- | --- |
| GDI | buttons, menus, lists | Vietnamese (135) | 96 | 0 |
| | | Korean (284), Japanese (190), Chinese (83) | all | 0 |
| | | emoji (105) | all | 0 |
| GDI+ | .NET programs | Vietnamese | 92 | 0 |
| | | emoji | all | 0 |
| DirectWrite | Electron, modern programs | Vietnamese | 96 | 0 |
| | | emoji | all | 0, in colour |

Measured for this release with the 64-bit probe, Wine 11.0 in an Ubuntu 24.04 container.

## Fonts (`fonts/`, `winegui/fix.py`)

- **Wine's Tahoma has no Vietnamese**, yet it is the default dialog font and the source other fonts borrow from. A replacement with the same widths and full Vietnamese is included.
- **Segoe UI, Consolas, Segoe UI Emoji and others do not exist on Linux.** Free substitutes are provided.
- **Chromium rejects fonts whose names do not match.** Files carry neutral names and receive Windows names only when copied into an environment.
- **Your genuine fonts always win** over the substitutes.
- **Wine drops Tahoma from its font list** when it sees its own copy replaced, after which every Electron app exits at start. `fix.py` removes the note that causes this.

## Wine libraries (`patches/`, `data/dlls/`)

| Patch | Repairs |
| --- | --- |
| `wine-gdi32-emoji` | GDI looks up each half of a surrogate pair and cannot draw emoji; combined emoji are blanked; combining Vietnamese marks of code page 1258 programs; clipped lines in multi-line fields; the `.VnTime` letter "ư" vanishing in edit fields. |
| `wine-gdiplus-emoji` | The same for .NET programs. |
| `wine-riched20-fallback` | Rich edit controls do not borrow glyphs from other fonts. |
| `wine-dwrite-fallback` | DirectWrite's fallback table has no entry for Vietnamese, symbols or emoji. |
| `wine-d2d1-nocolor` | Text disappears when the font has colour but the text run does not ask for it. |

The patches apply to Wine 11.0 and 12.0-rc3.

`winegui/runtime.py` leaves the installed Wine alone. It builds, in `~/.local/share/wine-gui/wine`, a folder of links to it plus the five patched libraries, and runs programs from there.

## Vietnamese software from before Unicode

Old accounting and tax programs send bytes and rely on a font with its own letter table. Without it "Phiếu thu tiền mặt" shows as "PhiÕu thu tiÒn mÆt".

![Top: before. Bottom: after](../images/chu-cu.png)

- **Substitute fonts** for `.VnTime`, `.VnTimeH`, `.VnArial`, `.VnArialH`, `.VnCourier New` (TCVN3) and `VNI-Times`, `VNI-Helve` (VNI), built by `fonts/build_fonts.py old` from Liberation. Related families reuse them, so letters are right but the style differs.
- **Wine ignores fonts whose names start with a dot**, so the fonts are named without it and registered as substitutes.
- **TCVN3's "ư" sits on the soft hyphen**, which Uniscribe always hides; `wine-gdi32-emoji` shows it again.
- **Typing into these programs** needs a Western Windows code page. The *Old Vietnamese* language sets `LC_CTYPE` and `LC_MESSAGES` to English while dates and numbers still follow your system. It is chosen automatically when a program mentions these fonts. Your input method must output the matching character set.

VNI draws tone marks as separate characters over the previous letter, placed for an average vowel width, so they can sit slightly off on narrow or wide letters.

## Vietnamese typing (`ime/winegui-ime.c`)

Input methods without an underline, such as Ngó Sen, erase with Backspace and send the accented letter. In Wine this breaks when the program is busy, because of two bugs:

1. **libX11 reorders events.** Keys and text returned by the input method are put at the *front* of the queue, and only one is remembered.
2. **Wine lets text overtake keys.** Input method text travels as messages, keys as hardware input, and messages are always delivered first.

A small library loaded with Wine restores the order and types text as Unicode keys, as UniKey does on Windows. For composition shown inside the field (IBus, or fcitx5 with *Use On The Spot*) it holds a new key until the previous one has been received.

The following was recorded during development with `tests/typing/run.py`, which presses real keys through fcitx5 into a Windows program; it has not been re-run for this release. Wrong words out of a 30-word sentence, one run each:

| Case (Ngó Sen, Gõ Sen mode) | Wine 11.0 | With the fix |
| --- | --- | --- |
| X11 session, idle program | 14 | 0 |
| X11 session, busy program | 14 | 0 |
| Wayland session, busy program | 22 | 0 |
| Wayland session, very fast typing | 30 | 0 |
| Rich edit control | 30 | 0 |
| 32-bit program | 10 | 0 |
| `.VnTime` program, TCVN3 | 21 | 0 |
| `VNI-Times` program, VNI | 30 | 0 |

Disable for comparison with `WINEGUI_IME=0`; trace with `WINEGUI_IME=debug`.
