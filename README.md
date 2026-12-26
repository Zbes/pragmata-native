<p align="center">
  <img src="assets/pragmata-native-preview.png" alt="PRAGMATA Native banner" width="100%">
  <h1 align="center">PRAGMATA Native for Android</h1>
  <p align="center"><b>Experimental Android / Vulkan / PRAGMATA laboratory build</b></p>
</p>

<p align="center">
  <a href="https://github.com/huseyinzol07/pragmata-native/releases/tag/v0.1.3-native">
    <img alt="Latest Release" src="https://img.shields.io/github/v/release/huseyinzol07/pragmata-native?include_prereleases&style=for-the-badge&label=RELEASE">
  </a>
  <img alt="Platform" src="https://img.shields.io/badge/PLATFORM-ANDROID%2013+-3ddc84?style=for-the-badge&logo=android&logoColor=white">
  <img alt="Architecture" src="https://img.shields.io/badge/ABI-arm64--v8a-e65100?style=for-the-badge">
  <img alt="GPU" src="https://img.shields.io/badge/GPU-Adreno%20830-red?style=for-the-badge">
</p>

<p align="center">
  <a href="https://github.com/huseyinzol07/pragmata-native/releases/download/v0.1.3-native/PRAGMATA-Native-0.1.3-native-arm64.apk">
    <img alt="Download APK" src="https://img.shields.io/badge/📦%20DOWNLOAD-APK-4c8eda?style=for-the-badge&logo=android&logoColor=white" height="48">
  </a>
</p>

> **⚠️ Experimental project:** An Android/Vulkan laboratory build for PRAGMATA. Primarily targeted at Snapdragon 8 Elite (SM8750 / Adreno 830), but the default frame generation runs on any Vulkan phone.

## ✨ Highlights

- 🎮 The single **PRAGMATA profile** compiled directly into the APK
- 📱 New **PRAGMATA Native** app icon and launcher design
- 🔧 Native on-device packer
- ⚡ Lossless Scaling frame generation — **LSFG**
- 🚀 **60 fps by default** — Native FG ×2 frame generation paces a light 30 fps base into a clean 60 fps output, without lowering render resolution
- 🧩 Native Vulkan frame and shader system
- 🧠 Common-host architecture
- 🖥️ PRAGMATA / RE Engine-oriented DRS and graphics tooling

## 📦 Latest release

| Item | Details |
|---|---|
| 📱 Application | PRAGMATA Native |
| 🏷️ Package | `dev.bananative.android.pragmata.lab` |
| 🔢 Version | `0.1.3-native` (versionCode 4) |
| 🧩 Architecture | `arm64-v8a` |
| 🤖 Android | 13+ (API 33+) |
| 🎯 Target SDK | API 35 |
| 📏 Size | 31,660,231 bytes |
| 🎮 Profile | PRAGMATA — `0400C76024710000` |

### 🔐 SHA-256

```text
3f9d9c0124f79caa497fc5f0cf21223e9cba5d8b258322b959574158d4a7c297
```

## 📲 Installation

### On a phone

1. Download the APK from the [Release page](https://github.com/huseyinzol07/pragmata-native/releases/tag/v0.1.3-native).
2. Allow installation from unknown apps.
3. Open the APK and install it.
4. Add your own game dump and prepare it inside the application.

### With ADB

```sh
adb install -r PRAGMATA-Native-0.1.3-native-arm64.apk
```

## 🧪 Target hardware

| Component | Target |
|---|---|
| SoC | Snapdragon 8 Elite — SM8750 |
| GPU | Adreno 830 |
| Android | API 33–35 |
| Architecture | arm64-v8a |
| Recommended RAM | 12 GB+ |

Appearance, speed and compatibility may vary on other devices.

## ⚠️ What this release does not include

- ❌ PRAGMATA game files
- ❌ ROM / NSP / NUP / encryption keys
- ❌ Firmware or proprietary NPU assets
- ❌ `Lossless.dll` or undistributable binaries

The APK contains only the experimental launcher, native host and tools.

## 📜 License

This experimental APK may be a combined **GPL-3.0-or-later** work due to LSFG, the on-device shader translator and mesh-emulation components. MIT-licensed components retain their MIT license.

Source and technical documentation:

- [PRAGMATA Android Lab](https://github.com/KintsugiVK/pragmata-android-lab)
- [nxnative](https://github.com/seedds/nxnative)
- [Release and APK download page](https://github.com/huseyinzol07/pragmata-native/releases/tag/v0.1.3-native)

## 📥 Download

<p align="center">
  <a href="https://github.com/huseyinzol07/pragmata-native/releases/download/v0.1.3-native/PRAGMATA-Native-0.1.3-native-arm64.apk">
    <b>⬇️ Download PRAGMATA Native 0.1.3-native APK</b>
  </a>
  <br><br>
  <b>31.6 MB • Android 13+ • arm64-v8a</b>
</p>
