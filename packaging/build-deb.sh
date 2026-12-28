#!/bin/bash
# Builds dist/wine-gui_VERSION_amd64.deb
#
# Needs: sudo apt install gcc gcc-multilib libx11-dev xz-utils
set -euo pipefail
cd "$(dirname "$0")/.."

version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' winegui/__init__.py)
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"
share=$root/usr/share lib=$root/usr/lib/wine-gui

packaging/build-ime.sh
mkdir -p "$lib" "$share"/{wine-gui/data/fonts,doc/wine-gui} dist
cp -r build/lib "$lib/"
install -m 755 packaging/wine-gui-setup "$lib/"
install -D -m 755 wine-gui "$root/usr/bin/wine-gui"

cp -r winegui "$share/wine-gui/"
find "$share/wine-gui" -name __pycache__ -prune -exec rm -r {} +
cp -r data/dlls data/console.cmd data/fontcheck.exe data/winetricks "$share/wine-gui/data/"
tar -C "$share/wine-gui/data/fonts" -xf data/fonts.tar.xz --no-same-owner

install -D -m 644 packaging/io.github.LongCX.WineGui.desktop -t "$share/applications"
install -D -m 644 packaging/io.github.LongCX.WineGui.metainfo.xml -t "$share/metainfo"
install -D -m 644 packaging/io.github.LongCX.WineGui.policy -t "$share/polkit-1/actions"
install -D -m 644 data/icons/io.github.LongCX.WineGui.svg -t "$share/icons/hicolor/scalable/apps"
install -D -m 644 data/icons/io.github.LongCX.WineGui-symbolic.svg -t "$share/icons/hicolor/symbolic/apps"
install -m 644 packaging/copyright LICENSES/OFL-1.1.txt "$share/doc/wine-gui/"
cp -r patches "$share/doc/wine-gui/"

find "$root" -type d -exec chmod 755 {} +
find "$share" -type f -exec chmod 644 {} +
mkdir -p "$root/DEBIAN"
cat > "$root/DEBIAN/control" <<END
Package: wine-gui
Version: $version
Architecture: amd64
Section: otherosfs
Priority: optional
Maintainer: LongCX <LongCX@users.noreply.github.com>
Homepage: https://github.com/LongCX/wine-gui
Installed-Size: $(du -sk --exclude=DEBIAN "$root" | cut -f1)
Depends: python3 (>= 3.12), python3-gi, gir1.2-gtk-4.0 (>= 4.14), gir1.2-adw-1 (>= 1.5), gir1.2-gdkpixbuf-2.0, librsvg2-common, libc6 (>= 2.34), libx11-6, fonts-noto-cjk, locales, procps, pkexec, cabextract, unzip, 7zip | p7zip-full, wget | curl, ca-certificates, zstd
Suggests: winehq-stable, gamemode
Description: install and run Windows programs with correct Vietnamese, CJK and emoji
 Wine GUI gives every Windows program an environment of its own, finds what an
 installer installed and adds it to the app menu.
 .
 It repairs how Wine shows Vietnamese, Korean, Japanese, Chinese and emoji, and
 keeps letters in order when typing with input methods such as fcitx5.
END
cat > "$root/DEBIAN/postrm" <<'END'
#!/bin/sh
set -e
# written by wine-gui-setup; without the patches there is no reason to hold Wine back
case "$1" in remove|purge) rm -f /etc/apt/preferences.d/wine-gui ;; esac
END
cat > "$root/DEBIAN/prerm" <<'END'
#!/bin/sh
set -e
# Python leaves these behind when root has run the program
find /usr/share/wine-gui -name __pycache__ -prune -exec rm -rf {} +
END
chmod 755 "$root/DEBIAN/postrm" "$root/DEBIAN/prerm"

dpkg-deb --root-owner-group -Zxz -z9 --build "$root" "dist/wine-gui_${version}_amd64.deb"
