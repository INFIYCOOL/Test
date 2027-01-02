#!/usr/bin/env bash
# Build Turnip (Vulkan) for Android arm64. usage: build-vulkan.sh <mesa> <ndk> <outdir>
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
src=$1 ndk=$2
mkdir -p "$3"
out=$(cd "$3" && pwd)
TOOL=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin

# fixes queued for Mesa 26.3.4, then our fixes to the a5xx Vulkan code
(cd "$src" && git apply --whitespace=nowarn "$here/../patches/mesa-26.3.4-fixes.patch" \
  "$here/../patches/vulkan-a5xx-clear.patch")

bash "$here/cross.sh" "$ndk" /bin/false "$out/cross.ini"
meson setup "$out/build" "$src" --cross-file "$out/cross.ini" \
  -Dbuildtype=release -Dplatforms=android -Dplatform-sdk-version=29 \
  -Dandroid-stub=true -Dandroid-strict=false -Dandroid-libbacktrace=disabled \
  -Degl=disabled -Dgallium-drivers= -Dvulkan-drivers=freedreno -Dfreedreno-kmds=kgsl
ninja -C "$out/build"

lib=$out/libvulkan_freedreno.so
cp "$out/build/src/freedreno/vulkan/libvulkan_freedreno.so" "$lib"
"$TOOL/llvm-strip" --strip-unneeded "$lib"
"$TOOL/llvm-readelf" -d "$lib" | grep -E 'NEEDED|SONAME|RUNPATH|RPATH' || true
"$TOOL/llvm-nm" -D --defined-only "$lib" | grep -E ' (HMI|vk_icdGetInstanceProcAddr)$'
grep -a -q '26\.3\.3' "$lib"
