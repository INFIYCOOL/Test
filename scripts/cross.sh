#!/usr/bin/env bash
# Write a meson cross file for Android arm64. usage: cross.sh <ndk> <pkg-config> <outfile>
set -euo pipefail
TOOL=$1/toolchains/llvm/prebuilt/linux-x86_64/bin
cat > "$3" <<EOF
[binaries]
ar = '$TOOL/llvm-ar'
c = '$TOOL/aarch64-linux-android34-clang'
cpp = ['$TOOL/aarch64-linux-android34-clang++', '-fno-exceptions', '-fno-unwind-tables', '-fno-asynchronous-unwind-tables', '--start-no-unused-arguments', '-static-libstdc++', '--end-no-unused-arguments']
c_ld = 'lld'
cpp_ld = 'lld'
strip = '$TOOL/llvm-strip'
pkg-config = '$2'

[host_machine]
system = 'android'
cpu_family = 'aarch64'
cpu = 'armv8'
endian = 'little'
EOF
