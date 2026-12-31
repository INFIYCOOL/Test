#!/usr/bin/env bash
# Two small static libraries the Termux LLVM needs that nobody ships:
#   libzstd.a      (Termux has only a shared libzstd)
#   libndkcompat.a (see compat/hash_memory.cpp)
# usage: build-extras.sh <ndk> <libdir> <workdir>
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
ndk=$1 lib=$2 work=$3
ver=1.5.7
sum=eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3
tool=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin
mkdir -p "$work/obj"
curl -fsSL -o "$work/zstd.tar.gz" \
  "https://github.com/facebook/zstd/releases/download/v$ver/zstd-$ver.tar.gz"
echo "$sum  $work/zstd.tar.gz" | sha256sum -c -
tar -xzf "$work/zstd.tar.gz" -C "$work"
src=$work/zstd-$ver/lib
for f in "$src"/common/*.c "$src"/compress/*.c "$src"/decompress/*.c; do
  "$tool/aarch64-linux-android34-clang" -O2 -fPIC -fvisibility=hidden -DZSTD_DISABLE_ASM \
    -I"$src" -I"$src/common" -c "$f" -o "$work/obj/$(basename "${f%.c}").o"
done
"$tool/llvm-ar" rcs "$lib/libzstd.a" "$work"/obj/*.o
"$tool/aarch64-linux-android34-clang++" -O2 -fPIC -std=c++17 \
  -c "$here/compat/hash_memory.cpp" -o "$work/hash_memory.o"
"$tool/llvm-ar" rcs "$lib/libndkcompat.a" "$work/hash_memory.o"
