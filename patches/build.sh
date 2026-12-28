#!/bin/bash
# Builds the libraries in data/dlls: Wine's own gdi32, gdiplus, riched20, dwrite and d2d1 with the
# patches in this folder. They only suit the exact Wine version they are built from.
#
#   patches/build.sh          Wine 11.0
#   patches/build.sh 12.0     another version; the patches must still apply
#
# Needs: sudo apt install git make gcc flex bison gcc-mingw-w64
# Takes a few minutes and about 2 GB in build/wine.
set -euo pipefail
cd "$(dirname "$0")/.."
version=${1:-11.0}
dlls=(gdi32 gdiplus riched20 dwrite d2d1)
source=build/wine/src-$version objects=build/wine/obj-$version output=data/dlls/wine-$version

mkdir -p build/wine
[ -d "$source" ] || git clone --depth 1 --branch "wine-$version" https://gitlab.winehq.org/wine/wine.git "$source"
git -C "$source" checkout -q -- "${dlls[@]/#/dlls/}"
for patch in patches/*.patch; do git -C "$source" apply "$PWD/$patch"; done

mkdir -p "$objects"
[ -f "$objects/Makefile" ] || (cd "$objects" && "../src-$version/configure" --enable-archs=i386,x86_64 --disable-tests \
    --without-x --without-freetype --without-fontconfig --without-gnutls --without-alsa --without-pulse --without-dbus > configure.log)
targets=()
for dll in "${dlls[@]}"; do targets+=("dlls/$dll/x86_64-windows/$dll.dll" "dlls/$dll/i386-windows/$dll.dll"); done
make -C "$objects" -j"$(nproc)" "${targets[@]}"

for arch in x86_64 i386; do
    strip=${arch/i386/i686}-w64-mingw32-strip
    mkdir -p "$output/$arch"
    for dll in "${dlls[@]}"; do
        "$strip" --strip-unneeded -o "$output/$arch/$dll.dll" "$objects/dlls/$dll/$arch-windows/$dll.dll"
        # Wine recognises its own libraries by this text, which strip removes
        printf 'Wine builtin DLL' | dd of="$output/$arch/$dll.dll" bs=1 seek=64 conv=notrunc status=none
    done
done
echo "$output"
