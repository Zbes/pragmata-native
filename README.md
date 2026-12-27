# PRAGMATA Android · 0.1

[안드로이드 APK 다운로드](https://github.com/Zbes/pragmata-native/releases/download/0.1/pragmata-android-0.1.apk) · [릴리즈 노트](https://github.com/Zbes/pragmata-native/releases/tag/0.1) · [빌드와 검증](BUILDING.md) · [English](#english)

개인 소유의 게임 파일을 안드로이드 기기에서 준비하고 실행하는 비공식 앱입니다. APK에는 게임 파일, 키, 펌웨어, 외부 NPU 모델과 Lossless.dll이 들어 있지 않습니다. 게임의 한국어 지원 여부는 보유한 버전에 따라 달라집니다.

## 처음 실행하기

1. Android 13 이상의 ARM64 기기에 설치하세요. 기존 PRAGMATA Native와 앱 ID가 달라 **별도 설치**됩니다. 기존 앱에서 저장 데이터를 백업하고 새 앱에서 정상적으로 불러올 때까지 기존 앱을 보관하세요.
2. **게임 파일 선택**에서 보유한 게임을 여세요. 폴더를 사용하려면 **데이터 → 폴더에서 추가**를 선택하세요. 게임 프로필은 `0400C76024710000`, 업데이트는 `v196608` 기준입니다.
3. 기기에서 준비가 끝나면 **게임 시작**을 누르세요. 이후에도 원본 파일을 같은 위치에 유지하세요. 진행 상황을 누르면 준비 작업의 상세 화면을 볼 수 있습니다.
4. **시스템 → 바로 실행**을 켜면 다음에 앱을 새로 열 때 준비된 게임으로 들어갑니다. 실행 직후 문제가 생기면 90초 안에 앱을 다시 열어 설정 화면으로 돌아오세요.
5. 게임 중 뒤로 버튼으로 사이드 메뉴를 여세요. **런처**는 게임을 끝내고 설정으로 돌아갑니다. **종료**는 앱 전체를 닫습니다. 저장하지 않은 진행은 사라질 수 있으니 먼저 저장하세요.

런처에서는 L1/R1으로 분류를 이동하고 방향키와 선택 버튼으로 값을 바꿀 수 있습니다. 변경한 그래픽 옵션은 다음 게임 실행 시 적용됩니다. **언어**에서 런처와 게임의 언어를 따로 설정할 수 있습니다.

## Y700 4세대에서 시작할 설정

| 항목 | 처음 설치한 상태 |
| --- | --- |
| 출력 해상도 | 1280 × 720 |
| 기본 내부 3D 해상도 | 640 × 360 |
| 업스케일링 | GSR2 NEXT |
| 그래픽 프리셋 | 최적화 |
| 원본 프레임 상한 | 30 FPS |
| 프레임 생성 | 끄기 |
| 성능 HUD | 켜기 |

**720p는 확대 후 출력 크기입니다.** 30 FPS는 목표 상한입니다. 이 빌드에서 Y700 실기 플레이, 발열, 진동과 장시간 안정성은 아직 확인하지 않았습니다. 게임을 끝까지 진행한 검증도 하지 않았습니다. 기기와 드라이버에 따라 화면 오류나 종료가 발생할 수 있습니다.

먼저 같은 전력 모드에서 프레임 생성을 끈 상태로 측정하세요. **데이터 → 로그 내보내기**로 실행 기록을 공유할 수 있습니다. 로그에서 `DM_FPS_LIMIT`, `graphics scale`, `[PRG-RE]`, `DLSS stand-in`을 확인하면 실제로 선택된 설정과 확대 경로를 구분할 수 있습니다.

## 기반 코드와 변경 사항

- [PRAGMATA Native](https://github.com/huseyinzol07/pragmata-native)의 포크입니다. 원본이 안내한 [PRAGMATA Android Lab](https://github.com/KintsugiVK/pragmata-android-lab/tree/9cdb99244787d919b218b8ffdb1dc5939e2636f7)의 Android 호스트에 한국어 런처, 사이드 메뉴, 게임별 기본값을 적용했습니다. Lab은 Banana Native v0.3.53-preview, nxnative와 AnkaNative를 기반으로 합니다.
- [Elden Native 0.30의 Vulkan 변경](https://github.com/0xm3trix/elden-native/commit/4b27fa280a5610ec08bc937db817cd44bc2e2103)을 참고해 텍스처와 샘플러 데이터를 준비할 때 중복 쓰기를 줄였습니다. 게임별 셰이더와 전용 드라이버 규칙은 이식하지 않았습니다.
- [라이선스 안내](NOTICE.md) · [GPL 3.0](COPYING) · [MIT](LICENSE). 이 저장소의 안드로이드 결합 빌드는 GPL-3.0-or-later로 배포합니다. 원본 라이선스와 고지는 유지됩니다. 게임 및 로고의 권리는 각 권리자에게 있습니다.

## English

An unofficial, Korean-first Android launcher and ARM64 Vulkan host for your own game files. Requires Android 13 or newer. This package (`dev.pragmata.zbes`) installs alongside the original. Use **Language → Launcher language** to switch to English. Choose your file, prepare it locally, then launch. Quick launch is optional. Save before choosing Launcher or Quit from the side menu.

The default is GSR2 NEXT with a 640 × 360 base scene and 1280 × 720 output, Optimized quality and a 30 FPS game cap. Frame generation starts disabled. Hardware performance and full playthrough stability are unverified. No game data is included. See [BUILDING.md](BUILDING.md) for corresponding sources and reproduction steps.
