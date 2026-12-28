# Building PRAGMATA Android 0.41

This is an Android host, launcher and on-device preparation toolchain. No game files or device secrets are required to build it.

## Sources

This repository holds all fork-specific Android files under `overlay/`, exact replacements for existing files under `patches/` and the build and test tools. The unmodified base tree is [PRAGMATA Android Lab 9cdb99244787](https://github.com/KintsugiVK/pragmata-android-lab/tree/9cdb99244787d919b218b8ffdb1dc5939e2636f7), a Banana Native v0.3.53-preview and AnkaNative derivative. The [0.41 release](https://github.com/Zbes/pragmata-native/releases/tag/0.41) also includes a combined source archive with the base and changes. See the upstream [reproducibility guide](https://github.com/KintsugiVK/pragmata-android-lab/blob/9cdb99244787d919b218b8ffdb1dc5939e2636f7/docs/REPRODUCIBILITY.md), [notices](NOTICE.md), [MIT license](LICENSE) and [GNU GPL](COPYING).

The Vulkan C2 binding path adapts the approach in [Elden Native 4b27fa28](https://github.com/0xm3trix/elden-native/commit/4b27fa280a5610ec08bc937db817cd44bc2e2103) to this host. Descriptor bytes, including padding and overlapping image slots, are checked against the previous implementation. No Elden-specific shader, memory layout or thermal policy is applied.

## From a fresh checkout

Use Linux, JDK 17, Android API 36, Build Tools 35 and 36, NDK 28.2.13676358, CMake 3.22.1, Ninja, zsh, .NET SDK 10 and Python 3.14. Set ANDROID_HOME to the SDK and put its command-line tools on PATH. Install packages listed in the Android workflow. Use a fresh, writable folder for each build.

```sh
git clone --branch 0.41 https://github.com/Zbes/pragmata-native.git
cd pragmata-native
git clone https://github.com/KintsugiVK/pragmata-android-lab.git runtime
git -C runtime checkout --detach 9cdb99244787d919b218b8ffdb1dc5939e2636f7
python3 -m pip install fonttools lz4 'capstone>=5,<6' zbic
python3 tools/apply.py
python3 tools/check_drivers.py runtime
python3 tools/check_vrs.py runtime
python3 tools/check_qshader.py runtime
python3 tools/check_prg32.py runtime
python3 tools/check_qstage.py runtime
python3 tools/check_prewarm.py runtime
python3 tools/check_save.py runtime
python3 tools/check_trace.py runtime
python3 tools/check_qmodule.py runtime
python3 tools/check_update.py runtime
python3 tools/check_softmap.py runtime
python3 tools/check_gmem.py runtime
python3 tools/check_retry.py runtime
python3 tools/check_fault.py runtime
python3 tools/check_life.py runtime
python3 tools/check_protect.py runtime
python3 tools/check_stream.py runtime
python3 tools/check_boundary.py runtime
python3 tools/check_depth.py runtime
python3 tools/check_depth_sync.py runtime
bash tools/qopt/test.sh
bash tools/qopt/sources.sh
gcc -std=c11 -I runtime tools/test_profiles.c -lm -o /tmp/prg-host && /tmp/prg-host
aarch64-linux-gnu-gcc -std=c11 -static -I runtime tools/test_profiles.c -lm -o /tmp/prg-arm && qemu-aarch64 /tmp/prg-arm
python3 tools/check_c2.py runtime
(cd runtime && python3 -m unittest -v dm.tools.tests.test_android_gametask dm.tools.tests.test_android_preparetext dm.tools.tests.test_android_driverzip dm.tools.tests.test_android_signer)
bash tools/build.sh
```

The combined source archive already contains the patched `runtime/` tree. When using that archive, omit the two clones, checkout and `tools/apply.py`. The patcher checks the pinned revision and every replacement anchor, and decodes the launcher WebP without re-encoding it. Set `PRAGMATA_SOURCE_PACK=1` to build the packer dependencies from source using the lab's `android/ondevice/build.sh`. The normal build verifies the SHA-256 and signature of [PRAGMATA Native 0.1.3-native](https://github.com/huseyinzol07/pragmata-native/releases/tag/v0.1.3-native) and reuses the six ARM64 packer libraries and Python runtime only. The shader translator tree ID is checked before Gradle runs. The launcher, profile, host, preparation scripts and configuration are built here. The NPU module is off.

The result is the unsigned APK `out/port.bin`. Sign your own build with Android SDK apksigner and your own Android key. The private release key is not part of this repository. APKs signed by another key cannot replace an installed release of the same package. For a fresh Android 14 emulator the UI test is `python3 tools/smoke.py /path/to/signed.apk`. This test changes the virtual screen size and rotation. For an upgrade test, pass the previous signed APK as a second argument. Use a disposable emulator, since the test uninstalls the app between the upgrade and clean-install checks.

## Device validation

Target hardware is the Lenovo Y700 4th generation in balanced mode. The first-run defaults are GSR2 NEXT, 720p reconstructed output, 30 FPS game cap, optimized RE profile and frame generation disabled. Check the effective options and logged GPU path before comparing scenes. For 1080p modes compare the requested input to `[PRG-HD] evaluated` and `[PRG-HD] present`. The probe validates the exact title, module build, initializer and both size records. A different build can retain a half-resolution scene. Measure repeat runs after preparation on the same game build, driver and power mode. Report frame times and stalls separately. The build and UI checks do not exercise gameplay, game saves, driver compatibility or sustained hardware performance.


`tools/drive_smoke.py` runs after the signed upgrade and clean-install test on an empty Android 14 Actions emulator. It uses synthetic logs and a local Android document provider. It tests the picker, process restart, replacement with a shorter log, cancellation and recovery. Google account sign-in, cloud sync and real gameplay require device testing.

## 0.41 checks

Compare Handheld and Docked on the same installed Turnip driver. Both must request a 720p canvas with GSR2 NEXT and SGSR 1 presentation, 512 shadow size, 64 AO, 65% mesh LOD, a 30 FPS game cap, VRS off and frame generation off. Check for 640 × 360 or 960 × 540 evaluated inputs and a fitted 1920 × 1080 image. Confirm that manual 720p and VRS remain selectable. A previous manual configuration can appear as Custom after an upgrade.

On a Turnip timeout, pair `Turnip timeout:` with the matching `GPU hang: slot` log. The extra line requires a tracked automatic split and timestamps indicating a later unfinished part in the same slot generation. A closed pass reports zero dimensions. This diagnostic does not change command submission, timing thresholds or GPU work. A submission boundary alone does not identify a failing draw.

## Stock driver checks carried forward from 0.40

Run `python3 tools/check_depth_sync.py runtime` after applying the patches. Both 0.39 modes on the Y700 stopped reporting progress before the same 512×512 depth pass. Alternate logged `changed=0`. The two compute pipeline errors (`-13`) remain unresolved. Retest both modes on the same stock Qualcomm driver and save each log separately.

- In Standard, check `PRG QCOM depth sync` for `copied=1` on a matching depth load. Compare the GPU markers before and after the one-texel read with the pass-end marker.
- In Alternate, check `PRG QCOM depth compiler` for `noCache=1 disableOpt=1 result=0 fallback=0`. This requests a different compilation policy for the matching graphics pipeline. Check whether the original settings were retried.
- Compare `PRG QCOM depth draw` in both logs. Confirm the scene actually loads and check for missing textures and shadows on the tablet.

Run `python3 tools/check_depth.py runtime` after applying the overlays. Check the unchanged size of the pipeline key and the separate cache entries for dynamic, classic and late-test paths. On stock Adreno inspect `PRG QCOM depth pass` and `depth bind` for the recorded path. Plan 1 selects a preflighted classic pass. Plan 2 requests an existing late-depth twin. Plan 0 keeps the original path. Compare the same save in Standard and Alternate. Log markers alone cannot establish successful rendering.

Exercise `python3 tools/check_boundary.py runtime` on host and ARM64. The automatic split applies to Standard only, with an immediate matching compute key, an open capture window and no open render pass. It is bounded to two attempts per frame. The 512×512 markers surround the pass itself, before deferred copies. A missing marker alone cannot prove where device loss originated. Check `dceCheck` for size and effect guards, including differing opcodes.

Run `python3 tools/check_stream.py runtime` along with the soft mapping, protection and shader optimizer checks. Verify stale view replacement, typed temporary views, page invalidation, dispatch ordering and subsequent texture requests. On the tablet, compare the same loading transition using the system driver in Standard mode. Check for a short `PRG QCOM GPU trace` after the first affected dispatch, pipeline creation results, missing textures and any subsequent device loss. The Android emulator exercises installation and the launcher only.

The Android build compiles an isolated ARM64 helper from the Khronos SPIRV-Tools and SPIRV-Headers sources at the Vulkan SDK 1.4.363.0 commits in `tools/qopt/sources.sh`. The combined source includes both dependencies in `runtime/prg-deps`. The APK includes their licenses. Use a Linux x86-64 host with g++ and spirv-tools (including the static optimizer library) for the synthetic shader tests.

The targeted compute module still has a key-specific optimization pass. If the alternate pass fails validation, the original input is retried with standard passes. The final VkShaderModule hook also handles compute and fragment variants declaring GroupNonUniformClustered on the stock Qualcomm safe path, only for fixed width 64 with basic and arithmetic support and no native clustered operations. It validates both forms and lowers only supported 32-lane integer reductions, retaining the original IDs. A rejected conversion aborts module creation on this path. A matching compile begin/end sequence number and thread ID identify which calls returned. An unmatched entry is a lead, not a diagnosis.

The in-app updater accepts only stable Zbes/pragmata-native releases with an exact tag, APK URL, SHA-256 and pinned release certificate. The host tests exercise the version and verification rules. The signed Android smoke test opens and cancels the update dialog, and checks in-place installation over 0.40 and a clean installation.

On stock Qualcomm with no native sparse aliasing, check for `PRG QCOM SAFE software mapping`, nonzero virtual GMEM ranges and successful bindings. The fallback retains the validated page table. Single Vulkan buffer bindings still need contiguous physical storage. A full address table, an invalid range or a failed native bind must remain observable. Compare skipped draw counts at the same point in the game. Drain recorded work before retiring a physical pool used by software aliases, without waiting under the pool locks. Keep the shader table generation with each asynchronous bitmap. Check the two compute keys that failed in both 0.39 modes for `dce`, `dceCheck` and `writeOnly`. A zero count means that no eligible stores were removed. Standard skips the redundant flag-only retry. Alternate uses a private structured input with pointer-only integer folding when possible, enables one diagnostic retry and records extra GPU progress. Both avoid the optional pointer-chain and material load rewrites. Caches use separate .q36 and .q36a suffixes. A fault report describes the ranges still present after device loss, so a match alone cannot identify the faulting shader.

Inspect `PRG QCOM SAFE rewrite` for the mode, input/output word counts and transformations. A successful Vulkan pipeline logs `compute end` with result 0. A validated shader is not a guarantee of driver compatibility. Report the mode and log if the device still exits. Turnip uses a separate path. Compare the last pipeline save and next launch's prewarm counts with the same driver and settings. A processed checkpoint only means that the save worker handled the request. Check actual writes and any I/O errors too.


Run `python3 tools/check_qshader.py runtime` and `python3 tools/check_prg32.py runtime` after applying the patch set. The latter exercises the guard from the production frame generator and validates compute shader transformations on x86-64 and AArch64. Verify `[PRG-HD] evaluated: 960x540 -> 1280x720` and a fitted 1920x1080 image. `[PRG-CS]` reports the active driver path and actual folds. A zero count means the shader did not match. No GPU time saving is assumed.

For 1080p runs inspect the engine resolution and fitted output, actual per-draw VRS counters, and the sampled `gpu prof:` breakdown. Compare identical camera, driver, thermal state and power profile. GPU queue waits overlap GPU execution. Do not add them to the GPU time. On the stock driver, check for the specific compatibility compile result before evaluating a gameplay trace. The same signing certificate and app ID are required for in-place updates.

### Frame generation

The two RGBA8 compute passes use [Ocarina Android's motion and warp shaders](https://github.com/Zbes/ocarina-native/tree/55638a4da221cb02390622698761b2b2432d2d14/dm/android/shaders) under the [included MIT license](overlay/dm/gfx/vk_android/lsfg/LICENSE.ocarina). The integration uses the existing GPL presentation chain, fences and adaptive pacing. GSR2 pairing and capability checks adapt the matching GPL source patch in [PRAGMATA Native 0.1.4](https://github.com/huseyinzol07/pragmata-native/releases/tag/v0.1.4-native) to this fork's 720p canvas and 360p, 540p and 720p inputs. The upstream patch SHA-256 is `45235681346754e7599f41f327d8972971149cf18994b80fb71d72a026212a63`. No upstream APK is needed for that change.

After applying the patches, run `bash tools/check_fg.sh` with glslc, SPIR-V Tools, Vulkan headers, Mesa lavapipe, validation layers, AArch64 GCC and QEMU. This checks the actual Lite GPU passes on synthetic pixels and the identity of GSR2 motion snapshots on host and ARM64. These tests do not measure gameplay, handling by a physical driver or compatibility with a proprietary DLL.
