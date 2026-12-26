# PRAGMATA Native — Android APK releases

Experimental Android APK builds of **PRAGMATA Native**, a PRAGMATA-focused fork of
[PRAGMATA Android Lab](https://github.com/KintsugiVK/pragmata-android-lab) (itself a fork of
[nxnative](https://github.com/seedds/nxnative) / Banana Native).

This repository hosts ready-to-install APK releases. The source baseline lives at
[KintsugiVK/pragmata-android-lab](https://github.com/KintsugiVK/pragmata-android-lab), commit
`9cdb99244787d919b218b8ffdb1dc5939e2636f7`; every release includes its corresponding source
snapshot and patch.

## Latest release — v0.1.2-native

| | |
|---|---|
| APK | [`PRAGMATA-Native-0.1.2-native-arm64.apk`](https://github.com/huseyinzol07/pragmata-native/releases/download/v0.1.2-native/PRAGMATA-Native-0.1.2-native-arm64.apk) |
| Size | 31,643,847 bytes |
| SHA-256 | `24fe7e1d81ade46b3dfeeb3d1012a5e36257ed5571506f47c425389ad700658a` |
| Source snapshot | [`PRAGMATA-Native-0.1.2-native-source.zip`](https://github.com/huseyinzol07/pragmata-native/releases/download/v0.1.2-native/PRAGMATA-Native-0.1.2-native-source.zip) |
| Package | `dev.bananative.android.pragmata.lab` (label **PRAGMATA Native**) |
| Version | `0.1.2-native` (versionCode 3) |
| ABI / Android | `arm64-v8a` only · Android 13+ (minSdk 33, targetSdk 35) |
| Game profile | PRAGMATA (`0400C76024710000`) only |
| Signing certificate SHA-256 | `fa1812c979ce01d3e95721cb72b941e591db5ae1cae9f5eacd177897eb456d9a` (`CN=PRAGMATA Lab Local Build`) |

### What's new in 0.1.2-native

- Rebranded launcher: label **PRAGMATA Native**, new icon, and drifting PRAGMATA key-art background.
- Single-game build: only the PRAGMATA (`0400C76024710000`) profile is compiled in.
- Common-host layout (`libnxhost.so` + `libnxprofile_0400C76024710000.so`), native on-device
  packer, Lossless Scaling frame generation enabled.
- Packer and shader-test updates; 73 selected Python tests and the embedded packer JNI test pass.
- No game files, shaders, keys or firmware included.

### Install

```sh
adb install -r PRAGMATA-Native-0.1.2-native-arm64.apk
```

Or copy the APK to the phone and open it. This is an experimental lab build targeting
Snapdragon 8 Elite (SM8750 / Adreno 830); add your own game dump and prepare it on-device.
Provided as-is, without support.

## License and credits

The APK is a **GPL-3.0-or-later** combined work (LSFG frame generation, the shader translator,
compute mesh emulation; see `android/NOTICE.md` in the source snapshot). The MIT parts keep
their MIT license (`LICENSE`).

- Source baseline: <https://github.com/KintsugiVK/pragmata-android-lab> @ `9cdb99244787d919b218b8ffdb1dc5939e2636f7`
- Source snapshot for this release: `PRAGMATA-Native-0.1.2-native-source.zip` (modified tree +
  `pragmata-native-0.1.2.patch` + `PRAGMATA-NATIVE-BUILD.md` + `SOURCE-MANIFEST.sha256`)
- Credits: seedds / nxnative, Banana Native, KintsugiVK / PRAGMATA Android Lab, EddizEge /
  AnkaNative, Eden / LSFG, Ryujinx contributors and the projects listed in `android/NOTICE.md`.
