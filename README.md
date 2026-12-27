# PRAGMATA Android · 0.30

[안드로이드 APK 다운로드](https://github.com/Zbes/pragmata-native/releases/download/0.30/pragmata-android-0.30.apk) · [릴리즈 노트](https://github.com/Zbes/pragmata-native/releases/tag/0.30) · [빌드와 검증](BUILDING.md) · [English](#english)

개인 소유의 게임 파일을 안드로이드 기기에서 준비하고 실행하는 비공식 앱입니다. APK에는 게임 파일, 키, 펌웨어, 외부 NPU 모델과 Lossless.dll이 들어 있지 않습니다. 게임의 한국어 지원 여부는 보유한 버전에 따라 달라집니다.

## 0.1에서 업데이트하기

**진행 중인 게임 준비를 마친 뒤** 기존 앱을 지우지 않고 0.30 APK를 설치하세요. 패키지와 저장 경로를 유지합니다. 기존 게임 파일은 이동하지 마세요.

- **그래픽**에서 프리셋, 해상도, 프레임 상한, 업스케일링, 성능 HUD, GPU 드라이버를 선택합니다.
- **세부 조정**에서 그림자, 주변광 차폐, 원거리 디테일, VRS와 퀄컴 호환 모드를 선택합니다.
- **조작·언어**에서 진동, 버튼 배치, 게임 언어와 런처 언어를 바꿉니다.
- **데이터**에서 게임 파일과 폴더, 셰이더 준비, 저장 데이터 백업·가져오기, 로그 내보내기를 관리합니다. 게임과 준비 상태에 따라 필요한 항목만 표시됩니다.
- **시스템**에서 바로 실행, 복귀 시 일시정지, 준비 중 화면 유지, 실행 설정 초기화, 업데이트 확인을 사용합니다. 업데이트 확인은 GitHub의 최신 공개 버전을 엽니다.

준비 화면의 전체 진행률은 단계별 가중치를 적용합니다. 셰이더 변환 중에는 실제 처리 속도를 바탕으로 **해당 단계**의 남은 시간을 추정합니다. 작업이 중단되면 준비 상태를 열어 사유와 복구 방법을 확인하세요. 셰이더 목록이 다를 때 세부 정보에는 비교 가능한 경우 누락·추가된 키 수가 나옵니다. 그래도 시도하면 일부 그래픽이 빠지거나 실행이 중단될 수 있습니다.

## Google Drive에 실행 로그 보내기

1. 게임을 실행한 뒤 런처에서 **데이터 → Google Drive로 로그 전송**을 누르세요.
2. 처음에는 Android 저장 화면의 왼쪽 메뉴에서 **Google Drive → 본인 계정 → 사용할 폴더**를 고른 뒤 `PRAGMATA_latest.txt`를 저장하세요. 다운로드 폴더를 선택하면 기기에만 저장됩니다.
3. Android가 쓰기 권한을 유지하면 이후 전송은 한 번의 터치로 **같은 문서를 최신 실행 로그로 덮어씁니다.** 자동 전송은 없습니다. 이전 기록을 별도 보관하려면 **로그 내보내기**를 사용하세요.
4. 대상을 바꾸려면 **전송 위치 변경**을 누르세요. 취소하면 기존 연결이 유지됩니다. 파일이 삭제되거나 권한이 만료되면 위치를 다시 선택하거나 **Drive로 공유**를 사용하세요. Drive가 저장 화면에 없다면 Drive 앱에 로그인하거나 일반 내보내기를 사용하세요.

이 기능은 실행 로그 한 개만 내보냅니다. 기기 정보와 파일 경로가 들어갈 수 있으니 개인 폴더에 저장하세요. 게임 데이터나 세이브를 보내지 않으며 앱에 계정과 폴더 ID를 넣지 않습니다. 저장 안내는 Android 저장소에 쓰기가 끝났다는 의미입니다. 업로드까지 완료됐는지는 Drive에서 확인하세요.

## 처음 실행하기

1. Android 13 이상의 ARM64 기기에 설치하세요. 기존 PRAGMATA Native와 앱 ID가 달라 **별도 설치**됩니다. 기존 앱에서 저장 데이터를 백업하고 새 앱에서 정상적으로 불러올 때까지 기존 앱을 보관하세요.
2. **게임 파일 선택**에서 보유한 게임을 여세요. 폴더를 사용하려면 **데이터 → 폴더에서 추가**를 선택하세요. 게임 프로필은 `0400C76024710000`, 업데이트는 `v196608` 기준입니다.
3. 기기에서 준비가 끝나면 **게임 시작**을 누르세요. 이후에도 원본 파일을 같은 위치에 유지하세요. 진행 상황을 누르면 준비 작업의 상세 화면을 볼 수 있습니다.
4. **시스템 → 바로 실행**을 켜면 다음에 앱을 새로 열 때 준비된 게임으로 들어갑니다. 실행 직후 문제가 생기면 90초 안에 앱을 다시 열어 설정 화면으로 돌아오세요.
5. 게임 중 뒤로 버튼으로 사이드 메뉴를 여세요. **런처**는 게임을 끝내고 설정으로 돌아갑니다. **종료**는 앱 전체를 닫습니다. 저장하지 않은 진행은 사라질 수 있으니 먼저 저장하세요.

런처에서는 L1/R1으로 분류를 이동하고 방향키와 선택 버튼으로 값을 바꿀 수 있습니다. 변경한 그래픽 옵션은 다음 게임 실행 시 적용됩니다. **조작·언어**에서 런처와 게임의 언어를 따로 설정할 수 있습니다.

## Snapdragon 8 Elite · Y700 4세대

업데이트하면 기존 설정을 유지합니다. 새 설치의 기본값은 640 × 360 → 1280 × 720, GSR2 NEXT, 엔진 최적화, 30 FPS, 성능 HUD 켜기입니다. **그래픽 → 8 Elite 프리셋**에서 먼저 성능을 선택하고 게임을 새로 실행하세요. 네 프리셋은 프레임 생성을 끄고 실제 게임 프레임 상한을 30으로 맞춥니다. 드라이버, 언어와 HUD는 유지합니다.

| 프리셋 | 3D 입력 목표 | 720p 게임 화면 복원 | 1080p 표시 필터 | 그림자 | 원거리 디테일 | 선택적 VRS |
| --- | --- | --- | --- | --- | --- | --- |
| 성능 | 992 × 558 | 바이리니어 | 바이리니어 | 512 | 50% | 켜기 |
| 균형 | 992 × 558 | GSR2 NEXT | SGSR 1 | 768 | 65% | 끄기 |
| 화질 | 1280 × 720 | 1:1 | SGSR 1 | 768 | 80% | 끄기 |
| 저부하 | 640 × 360 | GSR2 NEXT | 바이리니어 | 512 | 50% | 켜기 |

- 약 560p는 16:9에 맞춰 558p로 지정했습니다. 게임 빌드와 크기 정보가 일치해야 적용됩니다. 16:10 고해상도 태블릿은 1920 × 1200 표면 안에 1920 × 1080 영상을 맞춥니다. 세로 모드나 작은 창에서는 창 크기에 맞춥니다.
- 해상도, 3D 복원, 최종 필터, FPS와 세부 조정을 각각 바꿀 수 있습니다. **사용자 설정**은 네 조합과 다른 상태입니다. **세부 조정 → 엔진 기본값**은 그림자·음영·거리 값을 한 번에 다시 정합니다. VRS는 지원하는 드라이버와 해당 장면에서만 작동합니다.
- **퀄컴 호환 모드**는 기본으로 켜져 있습니다. 시스템 퀄컴 드라이버에서 초기 컴파일 충돌을 줄이기 위해 백그라운드 파이프라인 생성, 미리 컴파일, 그래픽 파이프라인 라이브러리, 일부 버퍼 최적화를 제한합니다. 처음 보는 장면에서 끊길 수 있습니다. 시스템 드라이버를 선택한 동안 호환 모드는 VRS보다 우선합니다. 설치한 Turnip을 선택하면 해당 제한을 해제합니다.
- **30 FPS는 목표입니다.** 0.30의 Y700 실기 성능, 기본 드라이버 안정성, 발열과 장시간 플레이는 미검증입니다. 같은 장소·전력 모드에서 드라이버를 고정해 비교하세요. 세부 조정으로 줄일 수 있는 부하보다 3D 픽셀 증가가 더 클 수 있습니다.
- 로그의 `[PRG-HD] source request`는 요청, `[PRG-HD] evaluated`는 실제 3D 입력과 게임 화면 크기, `[PRG-HD] present`는 최종 표시 영역입니다. `[PRG-RE]`, `DLSS stand-in`과 함께 확인하세요.

## 런처 배경

런처 프로세스를 새로 시작할 때 Xbox Wire의 [키아트](https://news.xbox.com/en-us/2026/04/16/pragmata-tips-launch/)와 [홍보](https://news.xbox.com/en-us/2025/06/12/pragmata-hands-on-preview/) [이미지](https://news.xbox.com/en-us/2026/03/18/pragmata-hands-on-preview-boss-weapons/) 다섯 장 중 한 장을 고릅니다. 화면을 회전하거나 탭을 바꿔도 유지됩니다. 선택한 그림이 기기에 없을 때만 Xbox Wire 이미지 서버에 HTTPS로 요청합니다. 게임 파일과 로그를 전송하지 않습니다. 기기의 앱 캐시에 최대 다섯 장을 저장합니다. 연결할 수 없으면 저장된 그림이나 기본 표지를 사용합니다. 배경 이미지의 권리는 각 권리자에게 있습니다.

## 기반 코드와 변경 사항

- [PRAGMATA Native](https://github.com/huseyinzol07/pragmata-native)의 포크입니다. 원본이 안내한 [PRAGMATA Android Lab](https://github.com/KintsugiVK/pragmata-android-lab/tree/9cdb99244787d919b218b8ffdb1dc5939e2636f7)의 Android 호스트에 한국어 런처, 사이드 메뉴, 게임별 기본값을 적용했습니다. Lab은 Banana Native v0.3.53-preview, nxnative와 AnkaNative를 기반으로 합니다.
- [Elden Native 0.30의 Vulkan 변경](https://github.com/0xm3trix/elden-native/commit/4b27fa280a5610ec08bc937db817cd44bc2e2103)을 참고해 텍스처와 샘플러 데이터를 준비할 때 중복 쓰기를 줄였습니다. 게임별 셰이더와 전용 드라이버 규칙은 이식하지 않았습니다.
- [라이선스 안내](NOTICE.md) · [GPL 3.0](COPYING) · [MIT](LICENSE). 이 저장소의 안드로이드 결합 빌드는 GPL-3.0-or-later로 배포합니다. 원본 라이선스와 고지는 유지됩니다. 게임 및 로고의 권리는 각 권리자에게 있습니다.

## English

An unofficial, Korean-first Android launcher and ARM64 Vulkan host for your own game files. Requires Android 13 or newer. This package (`dev.pragmata.zbes`) installs alongside the original. Use **조작·언어 → 런처 언어** to switch to English. Choose your file, prepare it locally, then launch. Quick launch is optional. Save before choosing Launcher or Quit from the side menu.

The default is GSR2 NEXT with a 640 × 360 base scene and 1280 × 720 output, Optimized quality and a 30 FPS game cap. Frame generation starts disabled. Hardware performance and full playthrough stability are unverified. No game data is included. See [BUILDING.md](BUILDING.md) for corresponding sources and reproduction steps.


The optional **8 Elite preset** offers Performance (558p), Balanced (558p with GSR2 NEXT), Quality (720p) and Light (360p) with a 1080p display target. All cap original frames at 30. Fine-tune reconstruction, display filter, shadows, AO, LOD and VRS independently. Experimental stock Qualcomm compatibility limits speculative pipeline creation and may increase first-use stalls. Compare with an installed Turnip driver. The 30 FPS target and driver behavior require device validation.

Finish any active preparation before installing 0.30 over 0.1. The launcher caches promotional backgrounds from Xbox Wire on demand and falls back to local art offline. The shader ETA covers translation only.

Use **Data → Send log to Google Drive**. In Android’s file picker, choose a private Drive folder and save `PRAGMATA_latest.txt`. Subsequent manual sends overwrite that document when a persistent grant is available. Logs may include device details and paths. Check cloud sync in Drive. Use **Export log** for a separate copy.
