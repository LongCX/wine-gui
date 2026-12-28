<p align="center"><img src="data/icons/io.github.LongCX.WineGui.svg" width="96" alt=""></p>

<h1 align="center">Wine GUI</h1>

<p align="center"><b>Run Windows programs on Ubuntu, with Vietnamese typing that keeps every letter and text that does not turn into boxes.</b></p>

<p align="center"><a href="README.md">Tiếng Việt</a> · <b>English</b></p>

![Dropping an installer into Wine GUI and opening the app](docs/images/en/demo.gif)

<p align="center"><sub>Installing and opening a sample program written for this demo. Shown at 2× speed.</sub></p>

Wine GUI is made first for Vietnamese users, and helps anyone who needs more than "it starts". Drop an `.exe` or `.msi` file into the window, follow the installer, and the program appears in your app menu.

## What it does well

- **Zalo.** The messenger most people in Vietnam rely on: download its Windows installer from Zalo's official site and drop it into Wine GUI. Vietnamese typing works, and it is stable in daily use. If its call helper crashes at startup, it closes at once, so Zalo does not get stuck. Calls (microphone, speaker, camera) have not been tested. Zalo is not bundled, and Wine GUI is not affiliated with Zalo or VNG.
- **Typing Vietnamese.** Input methods that type without an underline lose or swap letters in Wine when the program is busy. Wine GUI fixes this for **fcitx5** (Ngó Sen, Unikey…) and **IBus**, with nothing to configure. [How and why](docs/en/language-patches.md#vietnamese-typing-imewinegui-imec).
- **Legacy Vietnamese software.** Programs written for `.VnTime` (TCVN3) or `VNI-Times` (VNI) from before Unicode show correct text and accept typing.
- **Complete text.** Vietnamese diacritics, Korean, Japanese and Chinese characters, and colour emoji in DirectWrite programs such as Electron apps.

| Plain Wine 11 | Through Wine GUI |
| --- | --- |
| ![Before](docs/images/en/chu-truoc.png) | ![After](docs/images/en/chu-sau.png) |

- **One environment per program**, with Wine's libraries shared instead of copied.
- **Missing libraries added** (.NET, Visual C++, Visual Basic 6); DXVK, DirectX and Microsoft fonts at one click.
- **Your own fonts and DLLs** per program.
- **System check** that finds missing Wine, fonts or Vulkan and installs them.
- **English or Vietnamese interface**, following the desktop.

| Your apps | Installing | Libraries and fonts |
| --- | --- | --- |
| ![App list](docs/images/en/thu-vien.png) | ![Installing](docs/images/en/cai-dat.png) | ![Libraries and fonts](docs/images/en/thu-vien-font.png) |

## Measurements

Measured on 28 December 2026 on an Intel Core i5-12400, in an Ubuntu 24.04 container with Wine 11.0. Times are the median of 3 runs.

| One environment for one program | Plain Wine (`wineboot`) | Wine GUI |
| --- | --- | --- |
| Disk space | 1420 MiB | **182 MiB**, plus 7 MiB shared by all programs |
| Time to create | 10.5 s | 11.2 s |

For 10 programs that is about 1.8 GB instead of 13.9 GB. Creating an environment is **slightly slower**. This does not measure how fast programs run.

| Characters that **cannot be drawn** (Tahoma, GDI: buttons, menus) | Wine 11.0 | Wine GUI |
| --- | --- | --- |
| Vietnamese (135) | 96 | **0** |
| Korean, Japanese, Chinese (640) | 640 | **0** |
| Emoji (105) | 105 | **0** |

## Install

Ubuntu 24.04 or newer, 64-bit. Download the `.deb` from the [releases page](https://github.com/LongCX/wine-gui/releases/latest) and run, in the folder that holds it:

```bash
sudo apt install ./wine-gui_*_amd64.deb
```

Open **Wine GUI** from the app menu. If Wine is missing or old, press **Install Wine** (or **Upgrade**): it adds the WineHQ repository and installs the Wine version the patches are built for.

Build from source:

```bash
sudo apt install gcc gcc-multilib libx11-dev xz-utils
packaging/build-deb.sh        # writes dist/wine-gui_1.0.0_amd64.deb
```

## Use

- **Install:** drop the file into the window, or double-click an `.exe` in your file manager.
- **Games:** choose the type *Game* to enable DXVK and Visual C++.
- **Command-line programs:** *Open* shows a console in the program's folder.
- **A program reports a missing DLL, .NET or font:** open its page, then *Libraries and fonts*.
- **Typing into `.VnTime` / `VNI-Times` programs:** set your input method's character set to TCVN3 or VNI. If you get question marks, set *Language for old programs* to *Old Vietnamese*.
- **Existing Wine prefix:** *Fix an existing Wine environment…*, or `wine-gui fix ~/.wine`.

Command line: `wine-gui list`, `wine-gui run ID`, `wine-gui fix FOLDER`.

## Limitations

- Zalo voice and video calls have not been tested.
- Wine does not run everything. Use a virtual machine, for example [WinBoat](https://github.com/winboat-org/winboat), for what it cannot.
- Games with kernel-level anti-cheat (such as Valorant) do not work.
- Programs using Access databases (`.mdb`) usually fail: Microsoft's Jet library installs only into 32-bit environments, and Wine GUI creates 64-bit ones.
- The emoji and rich-text patches are built for Wine 11.0 exactly. *Install Wine* holds Wine at that version; delete `/etc/apt/preferences.d/wine-gui` to follow newer releases. With other versions Vietnamese stays complete, but some emoji and CJK text may show as boxes.
- Emoji are in colour only with DirectWrite.
- Programs without Unicode are given a Vietnamese code page by default. For other languages choose *Language for old programs*.

## Documentation

- [Language patches and the typing fix](docs/en/language-patches.md)
- [Design](docs/en/design.md)
- [Changelog](CHANGELOG.md)

## Support the project

Wine GUI is free, and every feature stays in the open version. If it saves you time, you can help in two ways:

- **[Sponsor it](https://github.com/sponsors/LongCX).** It supports the work of maintaining and testing the project.
- **Tell how your programs run.** [Reports](https://github.com/LongCX/wine-gui/issues) about real software, input methods and machines are very welcome, and so is a star.

Sponsoring is a gift. It buys neither support nor a say in what comes next.

## License

Wine GUI's own code is under [Apache-2.0](LICENSE). Bundled parts keep their licenses:

- Fonts (built from Noto, Liberation, Carlito): [SIL Open Font License 1.1](LICENSES/OFL-1.1.txt).
- Patched Wine libraries (`data/dlls`), the patches (`patches`) and winetricks: [LGPL 2.1 or later](LICENSES/LGPL-2.1.txt).
