#!/usr/bin/env bash
set -euo pipefail
out=$1
root=$PWD
bash tools/qopt/sources.sh
dep="$root/runtime/prg-deps/spirv-tools"
cmake -S tools/qopt -B "$out" -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$ANDROID_NDK_HOME/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-33 -DANDROID_STL=c++_static \
  -DCMAKE_BUILD_TYPE=MinSizeRel -DPRG_SPV_TOOLS="$dep"
cmake --build "$out" --target prg_spv -j 4
bin="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
dest=runtime/android/app/src/main
mkdir -p "$dest/jniLibs/arm64-v8a" "$dest/assets/prg-licenses"
lib="$dest/jniLibs/arm64-v8a/libprg_spv.so"
"$bin/llvm-strip" -o "$lib" "$out/libprg_spv.so"
"$bin/llvm-nm" -D "$lib" | grep ' T prg_spv_rewrite$'
cp "$dep/LICENSE" "$dest/assets/prg-licenses/SPIRV-Tools.txt"
cp "$dep/external/spirv-headers/LICENSE" "$dest/assets/prg-licenses/SPIRV-Headers.txt"
echo "PASS: arm64 SPIR-V compiler adapter and licenses"
