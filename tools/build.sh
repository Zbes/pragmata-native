#!/usr/bin/env bash
# From the fork root, after preparing the pinned, patched lab in runtime/.
# Produces an unsigned, non-debuggable APK. Sign only after validation.
set -euo pipefail
root=$PWD
python3 tools/fg_shaders.py
cd "$root/runtime"
test -f android/app/build.gradle
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
export ANDROID_NDK_ROOT="$ANDROID_NDK_HOME"
export PATH="$ANDROID_HOME/cmake/3.22.1/bin:$PATH"
test -d "$ANDROID_NDK_HOME/toolchains/llvm/prebuilt"
work=$(mktemp -d "${RUNNER_TEMP:-/tmp}/pragmata-pack.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
stage="$work/pack/stage"
apk="$work/upstream.apk"

# Copy only the redistributable on-device packer dependencies. All launcher,
# host, profile and pack scripts are compiled or packaged from the patched lab.
stage_from_release() {
    curl -fsSL --retry 3 --max-time 180 \
        'https://github.com/huseyinzol07/pragmata-native/releases/download/v0.1.3-native/PRAGMATA-Native-0.1.3-native-arm64.apk' \
        -o "$apk" || return 1
    echo "3f9d9c0124f79caa497fc5f0cf21223e9cba5d8b258322b959574158d4a7c297  $apk" | sha256sum -c - || return 1
    "$ANDROID_HOME/build-tools/36.0.0/apksigner" verify "$apk" || return 1
    python3 - "$apk" "$stage" <<'PY'
from io import BytesIO
from pathlib import Path
from sys import argv
from zipfile import ZipFile

stage = Path(argv[2])
(stage/'lib').mkdir(parents=True)
with ZipFile(argv[1]) as src:
    for name in ('python3.14', 'nxpack', 'zbicdec', 'cra', 'dmsh_xlate', 'SPIRV-Tools-shared'):
        filename = f'lib{name}.so'
        blob = src.read(f'lib/arm64-v8a/{filename}')
        if blob[:5] != b'\x7fELF\x02' or blob[18:20] != b'\xb7\x00':
            raise ValueError(f'Not an Android arm64 library: {filename}')
        (stage/'lib'/filename).write_bytes(blob)
    with ZipFile(BytesIO(src.read('assets/pack/python.zip'))) as py:
        for info in py.infolist():
            parts = info.filename.split('/')
            if '..' in parts or not parts[0] or '\\' in info.filename:
                raise ValueError('Invalid path in Python package')
        py.extractall(stage/'python')
    if not (stage/'python/lib/python3.14/os.py').is_file():
        raise ValueError('Missing CPython standard library')
PY
}
if [[ "${PRAGMATA_SOURCE_PACK:-0}" == 1 ]] || ! stage_from_release; then
    # Do not reuse partial or mismatched downloads.
    echo 'Building the on-device packer from source'
    zsh android/ondevice/build.sh "$work/source-pack"
    stage="$work/source-pack/stage"
elif ! python3 dm/gfx/tools/xlate_tree.py --check-lib "$stage/lib/libdmsh_xlate.so"; then
    echo 'Rebuilding the translator for the pinned source tree'
    zsh dm/gfx/tools/dmsh_xlate_android/build.sh "$work/xlate" lib
    cp "$work/xlate/lib/libdmsh_xlate.so" "$stage/lib/"
fi
python3 dm/gfx/tools/xlate_tree.py --check-lib "$stage/lib/libdmsh_xlate.so"

cd "$root"
bash tools/qopt/build.sh "$work/qopt"
cd "$root/runtime/android/app"
bash gradlew --no-daemon --max-workers=3 --console=plain \
    -PnxGames=0400C76024710000 -PnxPlay=false -PnxLive=false \
    -PnxCommon=true -PnxLsfg=true -PnxFsr4Npu=false -PnxPackEngine=native \
    -PnxPackStage="$stage" -PnxPython="$(command -v python3)" \
    -PnxAppId=dev.pragmata.zbes -PnxLabel='PRAGMATA Android' \
    -PnxVersion=0.34 -PnxVersionCode=34 assembleRelease
shopt -s nullglob
files=(build/outputs/apk/release/*-unsigned.apk)
[[ ${#files[@]} == 1 ]] || { echo 'Expected one unsigned release APK' >&2; exit 1; }
bt="$ANDROID_HOME/build-tools/36.0.0"
"$bt/aapt" dump badging "${files[0]}" > "$work/badging"
grep -F "package: name='dev.pragmata.zbes' versionCode='34' versionName='0.34'" "$work/badging"
grep -F "application-label:'PRAGMATA Android'" "$work/badging"
if grep -q 'application-debuggable' "$work/badging"; then echo 'Release must not be debuggable' >&2; exit 1; fi
python3 - "${files[0]}" <<'PY'
import sys
from zipfile import ZipFile
with ZipFile(sys.argv[1]) as z:
    if any(n.upper().startswith('META-INF/') and n.upper().endswith(('.SF', '.RSA', '.EC', '.DSA')) for n in z.namelist()):
        raise SystemExit('Unexpected v1 signature')
    z.fp.seek(z.start_dir - 16)
    if z.fp.read(16) == b'APK Sig Block 42':
        raise SystemExit('Unexpected APK signing block')
    for name in ('nxhost', 'nxlaunch', 'nxprofile_0400C76024710000', 'nxpack', 'dmsh_xlate', 'prg_spv'):
        z.getinfo(f'lib/arm64-v8a/lib{name}.so')
    for name in ('python.zip','tools.zip','version.txt'):
        z.getinfo('assets/pack/'+name)
print('PASS: unsigned release host, PRAGMATA profile and native packer')
PY
mkdir -p "$root/out"
cp "${files[0]}" "$root/out/port.bin"
