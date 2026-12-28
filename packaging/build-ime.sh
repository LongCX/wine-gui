#!/bin/bash
# Builds the typing fix (ime/winegui-ime.c) for 64-bit and 32-bit Wine into build/lib
set -euo pipefail
cd "$(dirname "$0")/.."
for target in x86_64:-m64 i386:-m32; do
    folder=build/lib/${target%:*}-linux-gnu
    mkdir -p "$folder"
    gcc "${target#*:}" -O2 -Wall -Wextra -Wno-unused-parameter -shared -fPIC -pthread -s -Wl,-z,relro,-z,now -o "$folder/libwinegui-ime.so" ime/winegui-ime.c
done
