# PRAGMATA Android · 0.31

[안드로이드 APK 다운로드](https://github.com/Zbes/pragmata-native/releases/download/0.31/pragmata-android-0.31.apk) · [릴리즈 노트](https://github.com/Zbes/pragmata-native/releases/tag/0.31) · [빌드와 검증](BUILDING.md) · [English](#english)

개인 소유의 게임 파일을 안드로이드 기기에서 준비하고 실행하는 비공식 앱입니다. APK에는 게임 파일, 키, 펌웨어, 외부 NPU 모델과 Lossless.dll이 들어 있지 않습니다. 게임의 한국어 지원 여부는 보유한 버전에 따라 달라집니다.

## 0.31 변경 사항

- 기존 PRAGMATA Android 설치에 덮어 설치합니다. 0.30에서 선택한 프리셋과 개별 설정을 유지합니다. **그래픽 → 8 Elite 프리셋 → 720p 경량**은 3D 해상도를 유지하고 그림자와 복원 비용을 줄입니다. **720p GSR1**은 경량과 같은 설정으로 최종 확대에만 SGSR 1을 사용합니다. 두 프리셋 모두 GSR2를 끕니다. 같은 드라이버와 장면에서 비교하세요. 직접 바꾼 설정은 프리셋을 다시 선택하면 해당 조합으로 돌아갑니다.
- **그래픽 → HUD 배치** 또는 게임 중 **사이드 메뉴 → 화면 → 가로형 성능 HUD**에서 세로형과 가로형을 전환합니다. HUD 미리보기는 예시 값입니다. 실제 FPS와 GPU 시간은 게임에서 확인하세요. 가로로 좁은 창에서는 일부 항목이 생략됩니다.
- 앱 정보, 빌드 표시, 테마 아이콘, 알림과 공유 제목을 PRAGMATA에 맞췄습니다. 앱 데이터 경로와 라이선스 표기는 유지합니다.
- **퀄컴 호환 모드**는 시스템 드라이버에서 컴파일 중 종료가 반복된 계산 셰이더 하나를 앱 캐시 없이 최적화 해제 요청으로 컴파일합니다. 로그의 `PRG QCOM SAFE compute begin/end`로 결과를 확인합니다. 실기에서 검증 전이므로 계속 종료되면 기존 Turnip을 선택하세요.
- **Turnip 가속**은 1080p 모드에서 읽기 전용 렌더 타깃의 불필요한 저장을 줄이고 명령 버퍼 슬롯을 12개로 늘립니다. 총 메모리 11 GiB 이상, 가용 2 GiB 이상이고 저메모리 상태가 아닐 때 텍스처 교체 시 동기화 대기를 줄이는 추가 디스크립터 세트를 요청합니다. 최대 약 200 MiB가 더 필요할 수 있습니다. 입력 지연, 깨짐이나 불안정이 나타나면 세부 조정에서 끄고 다시 실행하세요.
- **선택적 VRS**는 기존 432p 위주 규칙을 보완해 360p, 558p, 720p의 특정 색상 패스도 검사합니다. 로그의 `[PRG-VRS]`에 적용량을 기록합니다. **GPU 구간 기록**은 1080p 모드에서 240프레임마다 한 프레임을 샘플링합니다. 기록한 프레임에는 부하가 추가될 수 있습니다. 두 옵션은 세부 조정에서 바꿀 수 있습니다.

## 업데이트하기

**진행 중인 게임 준비를 마친 뒤** 기존 앱을 지우지 않고 0.31 APK를 설치하세요. 패키지와 저장 경로를 유지합니다. 기존 게임 파일은 이동하지 마세요.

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

업데이트하면 기존 설정을 유지합니다. 새 설치의 기본값은 640 × 360 → 1280 × 720, GSR2 NEXT, 엔진 최적화, 30 FPS, 성능 HUD 켜기입니다. **그래픽 → 8 Elite 프리셋**에서 먼저 성능을 선택하고 게임을 새로 실행하세요. 여섯 프리셋은 프레임 생성을 끄고 실제 게임 프레임 상한을 30으로 맞춥니다. 드라이버, 언어와 HUD는 유지합니다.

| 프리셋 | 3D 입력 목표 | 720p 게임 화면 복원 | 1080p 표시 필터 | 그림자 | 원거리 디테일 | 선택적 VRS |
| --- | --- | --- | --- | --- | --- | --- |
| 성능 | 992 × 558 | 바이리니어 | 바이리니어 | 512 | 50% | 켜기 |
| 균형 | 992 × 558 | GSR2 NEXT | SGSR 1 | 768 | 65% | 끄기 |
| 화질 | 1280 × 720 | GSR2 NEXT | SGSR 1 | 768 | 80% | 끄기 |
| 저부하 | 640 × 360 | GSR2 NEXT | 바이리니어 | 512 | 50% | 켜기 |
| 720p 경량 | 1280 × 720 | 1:1 | 바이리니어 | 384 | 50% | 켜기 |
| 720p GSR1 | 1280 × 720 | 1:1 | SGSR 1 | 384 | 50% | 켜기 |

- 약 560p는 16:9에 맞춰 558p로 지정했습니다. 게임 빌드와 크기 정보가 일치해야 적용됩니다. 16:10 고해상도 태블릿은 1920 × 1200 표면 안에 1920 × 1080 영상을 맞춥니다. 세로 모드나 작은 창에서는 창 크기에 맞춥니다.
- 해상도, 3D 복원, 최종 필터, FPS와 세부 조정을 각각 바꿀 수 있습니다. **사용자 설정**은 여섯 조합과 다른 상태입니다. **세부 조정 → 엔진 기본값**은 그림자·음영·거리 값을 한 번에 다시 정합니다. VRS는 지원하는 드라이버와 해당 장면에서만 작동합니다.
- **퀄컴 호환 모드**는 기본으로 켜져 있습니다. 시스템 퀄컴 드라이버에서 초기 컴파일 충돌을 줄이기 위해 백그라운드 파이프라인 생성, 미리 컴파일, 그래픽 파이프라인 라이브러리, 일부 버퍼 최적화를 제한합니다. 처음 보는 장면에서 끊길 수 있습니다. 시스템 드라이버를 선택한 동안 호환 모드는 VRS보다 우선합니다. 설치한 Turnip을 선택하면 해당 제한을 해제합니다.
- **30 FPS는 목표입니다.** 0.31의 Y700 실기 성능, 기본 드라이버 안정성, 발열과 장시간 플레이는 미검증입니다. 같은 장소·전력 모드에서 드라이버를 고정해 비교하세요. 세부 조정으로 줄일 수 있는 부하보다 3D 픽셀 증가가 더 클 수 있습니다.
- 로그의 `[PRG-HD] source request`는 요청, `[PRG-HD] evaluated`는 실제 3D 입력과 게임 화면 크기, `[PRG-HD] present`는 최종 표시 영역입니다. `[PRG-RE]`, `DLSS stand-in`과 함께 확인하세요.

## 프레임 생성과 720p 화질

- **화질**을 다시 선택하면 720p에서 GSR2 NEXT가 계단과 깜빡임을 보정한 뒤 SGSR 1로 확대합니다. 0.30의 기존 설정은 유지됩니다. 원본 1:1은 중간 단계의 시간축 보정을 생략하므로 선이 흔들려 보일 수 있습니다.
- 프리셋을 고른 다음 **그래픽 → 프레임 생성**에서 설정하세요. 기본은 꺼짐입니다. FPS는 원래 게임 프레임이고 OUT은 생성분을 포함한 표시 속도입니다. 생성은 게임 시뮬레이션과 입력 속도를 높이지 않습니다. 지연, 잔상 또는 발열이 늘 수 있습니다.
- **경량 ×2**는 오카리나에서 사용한 두 셰이더로 최근 두 화면의 움직임을 추정합니다. 720p 게임 화면에서 처리한 뒤 확대합니다. 별도 파일이 필요 없습니다. 로그의 `[PRG-FG]`에서 생성한 횟수와 GPU 시간을 확인할 수 있습니다.
- **GSR2 ×2**는 원본 0.1.4 방식으로 깊이와 움직임을 재사용합니다. 30 FPS 상한, GSR2 NEXT 또는 Classic, 720p 게임 화면이 필요합니다. 864p는 제외됩니다. 입력 조건이 바뀌면 런처에서 꺼집니다. 장면 전환이나 처리 지연으로 자료가 맞지 않으면 원본 프레임을 표시합니다. `ASTRA DUET` 로그로 확인하세요.
- **LSFG**는 **데이터 → LSFG 파일 가져오기**에서 보유한 Lossless.dll을 가져온 후 선택합니다. 초기값은 2배, 성능, 모션 해상도 50%입니다. DLL 호환성은 게임 시작 때 확인합니다. 파일은 포함하지 않습니다.
- 방식 변경은 게임을 다시 실행해야 합니다. 사이드 메뉴에서는 현재 방식을 켜거나 끌 수 있습니다. 성능을 비교할 때는 동일한 장면과 드라이버에서 먼저 생성 없이 FPS와 GPU 시간을 기록하세요.

## 런처 배경

런처 프로세스를 새로 시작할 때 Xbox Wire의 [키아트](https://news.xbox.com/en-us/2026/04/16/pragmata-tips-launch/)와 [홍보](https://news.xbox.com/en-us/2025/06/12/pragmata-hands-on-preview/) [이미지](https://news.xbox.com/en-us/2026/03/18/pragmata-hands-on-preview-boss-weapons/) 다섯 장 중 한 장을 고릅니다. 화면을 회전하거나 탭을 바꿔도 유지됩니다. 선택한 그림이 기기에 없을 때만 Xbox Wire 이미지 서버에 HTTPS로 요청합니다. 게임 파일과 로그를 전송하지 않습니다. 기기의 앱 캐시에 최대 다섯 장을 저장합니다. 연결할 수 없으면 저장된 그림이나 기본 표지를 사용합니다. 배경 이미지의 권리는 각 권리자에게 있습니다.

## 기반 코드와 변경 사항

- [PRAGMATA Native](https://github.com/huseyinzol07/pragmata-native)의 포크입니다. 원본이 안내한 [PRAGMATA Android Lab](https://github.com/KintsugiVK/pragmata-android-lab/tree/9cdb99244787d919b218b8ffdb1dc5939e2636f7)의 Android 호스트에 한국어 런처, 사이드 메뉴, 게임별 기본값을 적용했습니다. Lab은 Banana Native v0.3.53-preview, nxnative와 AnkaNative를 기반으로 합니다.
- [Elden Native 0.31의 Vulkan 변경](https://github.com/0xm3trix/elden-native/commit/4b27fa280a5610ec08bc937db817cd44bc2e2103)을 참고해 텍스처와 샘플러 데이터를 준비할 때 중복 쓰기를 줄였습니다. 게임별 셰이더와 전용 드라이버 규칙은 이식하지 않았습니다.
- [라이선스 안내](NOTICE.md) · [GPL 3.0](COPYING) · [MIT](LICENSE). 이 저장소의 안드로이드 결합 빌드는 GPL-3.0-or-later로 배포합니다. 원본 라이선스와 고지는 유지됩니다. 게임 및 로고의 권리는 각 권리자에게 있습니다.

## English

An unofficial, Korean-first Android launcher and ARM64 Vulkan host for your own game files. Requires Android 13 or newer. This package (`dev.pragmata.zbes`) installs alongside the original. Use **조작·언어 → 런처 언어** to switch to English. Choose your file, prepare it locally, then launch. Quick launch is optional. Save before choosing Launcher or Quit from the side menu.

The default is GSR2 NEXT with a 640 × 360 base scene and 1280 × 720 output, Optimized quality and a 30 FPS game cap. Frame generation starts disabled. Hardware performance and full playthrough stability are unverified. No game data is included. See [BUILDING.md](BUILDING.md) for corresponding sources and reproduction steps.


**Frame generation** is off by default. Pick a preset first. Lite ×2 uses two GPU passes from Ocarina. GSR2 ×2 requires GSR2 reconstruction at a 30 FPS cap and a 720p game canvas. LSFG requires your own Lossless.dll. The HUD separates game FPS from displayed OUT. The Quality preset now uses GSR2 NEXT at 720p. Select it again to opt in after updating.

The optional **8 Elite preset** offers Performance (558p), Balanced (558p with GSR2 NEXT), Quality (720p), Light (360p), 720p Lite and 720p GSR1 with a 1080p display target. The last two presets keep 720p 1:1 with a 384 shadow map and differ only in the final filter (bilinear vs SGSR 1). All cap original frames at 30. Fine-tune reconstruction, display filter, shadows, AO, LOD and VRS independently. Experimental stock Qualcomm compatibility limits speculative pipeline creation and may increase first-use stalls. Compare with an installed Turnip driver. The 30 FPS target and driver behavior require device validation.

Finish preparation before installing 0.31 over 0.30. Use Graphics → HUD layout for horizontal and vertical views. Turnip acceleration and GPU profiling can be disabled in Detail. The stock Qualcomm compiler workaround and performance changes need validation on the device. The launcher caches promotional backgrounds from Xbox Wire on demand and falls back to local art offline. The shader ETA covers translation only.

Use **Data → Send log to Google Drive**. In Android’s file picker, choose a private Drive folder and save `PRAGMATA_latest.txt`. Subsequent manual sends overwrite that document when a persistent grant is available. Logs may include device details and paths. Check cloud sync in Drive. Use **Export log** for a separate copy.
