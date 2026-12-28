# Design

[Tiếng Việt](../design.md) · **English**

## Parts

| Where | What it does |
| --- | --- |
| `winegui/library.py` | The list of apps, one folder each in `~/.local/share/wine-gui/apps` |
| `winegui/environment.py` | Creates environments, shares Wine's libraries, updates them when Wine changes |
| `winegui/setup.py` | Runs the installer and finds what it installed |
| `winegui/fix.py` | Applies fonts and registry settings to an environment |
| `winegui/runtime.py` | A private view of Wine with the five patched text libraries |
| `winegui/launchers.py` | Starts programs and creates app menu entries |
| `winegui/needs.py` | Finds libraries a program needs and its environment lacks |
| `winegui/components.py` | Libraries installed at one click: .NET, Visual C++, Visual Basic 6, DXVK… |
| `winegui/extras.py` | Fonts and DLLs supplied by the user |
| `winegui/system.py` | The system check page |
| `winegui/i18n.py` | English and Vietnamese interface texts |
| `winegui/pe.py`, `lnk.py`, `icons.py`, `registry.py` | Readers for Windows files |
| `winegui/ui/` | GTK4 and libadwaita interface |
| `packaging/wine-gui-setup` | The only part that runs as administrator; it accepts three fixed commands |

## Main decisions

- **The system is not modified.** Patches live in the user's folder and are used only with the matching Wine version. After a Wine upgrade programs still run; only the library patches are lost.
- **Real files are never overwritten.** Genuine Microsoft fonts installed by a program or by you are kept.
- **Command-line programs run in Wine's own console** (`wineconsole`), so they do not depend on your terminal. `launchers.py` recognises them by the Subsystem field of the `.exe` and starts them through `data/console.cmd`. Names, paths and arguments travel in environment variables, because `cmd` misreads brackets and `&` on a command line.
- **Some names are relied on by other software** (a firewall that asks per app, for instance): `~/.local/share/wine-gui/apps/<id>/prefix`, `~/.local/share/wine-gui/wine/<id>`, the `name` field of `app.json`, and `Name` and `Icon` in `wine-gui-<id>.desktop`. Do not change them without need.
- **A crashed program ends at once**, without Wine's crash dialog, which keeps the process alive until someone closes it (this blocks Zalo from restarting `ZaloCall.exe`, for example). Set `ShowCrashDialog` to 1 under `HKCU\Software\Wine\WineDbg` to get the dialog back; Wine GUI keeps your choice.
- **A network failure does not mean "not available".** `wine-gui-setup` falls back to the system's Wine only when WineHQ answers 404. If the server cannot be reached it retries for two and a half minutes, long enough for a firewall prompt to be answered, then exits with code 75.
- **Programs without Unicode get a Vietnamese code page by default**, while number and date formats follow your system.

## Missing libraries

`needs.py` looks at three moments:

1. **After installation.** It reads the import tables of the `.exe` and its DLLs. For Visual Basic 6 it also searches for `.ocx` names, which are loaded only at run time; for .NET 3 and later it reads `runtimeconfig.json`.
2. **When the installer fails.** Wine's log names the library that did not load. It is added and the installer is started once more.
3. **When a program quits right after starting**, using the log and the same file checks.

Sources:

- .NET 6 and later: Microsoft's official release list, verified by SHA-512.
- Visual Basic 6: SP6 through winetricks (archive.org), or the first release still on Microsoft's server. The `.ocx` controls come from Microsoft's update package.
- .NET Framework 3.5 and 4.8: winetricks. Afterwards the chosen Windows version is restored and background compilation services are disabled.
- Everything else: the bundled winetricks.

Microsoft installers must overwrite some Wine libraries, while a slim environment only links to system files. `environment.make_replaceable()` turns those links into copies before installing, and the environment is slimmed after the last step.

User DLLs are copied to the 32-bit or 64-bit folder according to their type. Core libraries such as `kernel32` and `user32` are refused.

## When a new Wine is released

```bash
patches/build.sh 12.0                       # needs gcc-mingw-w64, flex, bison
# change the WINE= line in packaging/wine-gui-setup to 12.0
python3 -m pytest                           # checks that the two agree
tests/typing/run.py                         # real typing through fcitx5
packaging/build-deb.sh
```

## Releases

GitHub Actions ([build.yml](../../.github/workflows/build.yml)) builds the `.deb`, installs it and runs the tests on every change to `main`. If the version in the source has no tag yet, CI tags that commit and creates a release with the `.deb`. A new version, say 1.0.1, needs three changes:

- `__version__` in `winegui/__init__.py`;
- a `<release>` entry in `packaging/io.github.LongCX.WineGui.metainfo.xml`;
- a `## 1.0.1` section at the top of `CHANGELOG.md`, which becomes the release notes.

## Tests

- `python3 -m pytest`: the core, a few seconds.
- `tests/typing/run.py`: real typing through an input method, a few minutes. `--without-fix` shows Wine's bug.
- `tests/winprobe/langprobe.cpp`: counts missing characters.
- `tools/fontcheck.cpp`: the sample window opened by *Text preview*.
