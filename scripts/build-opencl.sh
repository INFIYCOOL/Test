#!/usr/bin/env bash
# Build OpenCL (rusticl on freedreno) and the Khronos loader for Android arm64.
# usage: build-opencl.sh <mesa> <ndk> <termux-dir> <outdir>
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
src=$1 ndk=$2 termux=$(cd "$3" && pwd)
mkdir -p "$4"
out=$(cd "$4" && pwd)
TOOL=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin
LOADER_TAG=v2026.12.21

bash "$here/cross.sh" "$ndk" "$(command -v pkg-config)" "$out/cross.ini"
cat > "$out/cross-cl.ini" <<EOF
[binaries]
llvm-config = ['python3', '$here/llvm-config.py', '$termux/usr']
rust = ['rustc', '--target', 'aarch64-linux-android', '-C', 'linker=$TOOL/aarch64-linux-android34-clang']

[properties]
pkg_config_libdir = ['$termux/pkgconfig']
bindgen_clang_arguments = ['--target=aarch64-linux-android34', '--sysroot=$TOOL/../sysroot', '-resource-dir', '$("$TOOL/clang" -print-resource-dir)']
EOF

# bindgen needs a libclang for this machine; the NDK's is built against musl
: "${LIBCLANG_PATH:?set it to the directory holding libclang.so}"
export LIBCLANG_PATH

# build-machine clang and llvm-spirv, for the few built-in OpenCL kernels
: "${CLANG:=clang}" "${LLVM_SPIRV:=llvm-spirv}"
export CLANG LLVM_SPIRV
export PATH="$here/hosttools:$PATH"

bash "$here/build-extras.sh" "$ndk" "$termux/usr/lib" "$out/extras"

# fixes queued for Mesa 26.3.4, upstream Mesa's newer a5xx work, then our own changes
(cd "$src" && git apply --whitespace=nowarn "$here/../patches/mesa-26.3.4-fixes.patch" \
  "$here/../patches/opencl-a5xx-upstream.patch" &&
  python3 "$here/patch-opencl.py")

meson setup "$out/build" "$src" --cross-file "$out/cross.ini" --cross-file "$out/cross-cl.ini" \
  -Dbuildtype=release -Dplatforms=android -Dplatform-sdk-version=34 \
  -Dandroid-stub=true -Dandroid-strict=false -Dandroid-libbacktrace=disabled \
  -Degl=disabled -Dgbm=disabled -Dglx=disabled -Dopengl=false -Dgles1=disabled -Dgles2=disabled \
  -Dvulkan-drivers= -Dgallium-drivers=freedreno -Dfreedreno-kmds=kgsl \
  -Dgallium-rusticl=true -Dgallium-rusticl-enable-drivers=freedreno \
  -Dllvm=enabled -Dshared-llvm=disabled -Ddraw-use-llvm=false \
  -Dclc-llvm-dlopen=true -Dstatic-libclc=all -Dzstd=disabled -Dmesa-clc=system \
  -Dallow-fallback-for=libdrm -Dlibdrm:default_library=static
ninja -C "$out/build" -j "${JOBS:-4}"

# Khronos ICD loader as libOpenCL.so: apps call into it, it forwards to rusticl
git clone -q --depth=1 -b "$LOADER_TAG" https://github.com/KhronosGroup/OpenCL-ICD-Loader "$out/loader"
git clone -q --depth=1 -b "$LOADER_TAG" https://github.com/KhronosGroup/OpenCL-Headers "$out/headers"
python3 - "$out/loader/loader/linux/icd_linux.c" <<'EOF'
import sys
path = sys.argv[1]
text = open(path).read()
anchor = '    khrIcdVendorsEnumerateEnv();\n'
assert text.count(anchor) == 1
# apps cannot read a vendors directory on Android, so name the driver here
open(path, 'w').write(text.replace(anchor, anchor + '    khrIcdVendorAdd("libRusticlOpenCL.so");\n'))
EOF
cmake -S "$out/loader" -B "$out/loader/build" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$ndk/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-34 -DCMAKE_BUILD_TYPE=Release \
  -DOPENCL_ICD_LOADER_HEADERS_DIR="$out/headers" -DBUILD_TESTING=OFF
ninja -C "$out/loader/build"

# on-device self-test, shipped in the module
"$TOOL/aarch64-linux-android34-clang" -O2 -Wall -I "$out/headers" "$here/../test/cltest.c" \
  -L "$out/loader/build" -lOpenCL -lm -o "$out/cltest"
"$TOOL/llvm-strip" "$out/cltest"

mkdir -p "$out/lib"
cp "$out/cltest" "$out/lib/cltest"
cp -L "$out/build/src/gallium/targets/rusticl/libRusticlOpenCL.so" "$out/lib/libRusticlOpenCL.so"
cp "$out/build/src/compiler/clc/libclc_llvm.so" "$out/lib/libclc_llvm.so"
cp -L "$out/loader/build/libOpenCL.so" "$out/lib/libOpenCL.so"
for f in "$out"/lib/*.so; do
  "$TOOL/llvm-strip" --strip-unneeded "$f"
  echo "== $(basename "$f") $(stat -c %s "$f")"
  "$TOOL/llvm-readelf" -d "$f" | grep -E 'NEEDED|SONAME|RUNPATH|RPATH' || true
done
"$TOOL/llvm-nm" -D --defined-only "$out/lib/libOpenCL.so" | grep -cE ' cl[A-Z]'
"$TOOL/llvm-nm" -D --defined-only "$out/lib/libRusticlOpenCL.so" | grep -E ' clIcdGetPlatformIDsKHR$'
grep -a -q '26\.3\.3 (git-' "$out/lib/libRusticlOpenCL.so"
