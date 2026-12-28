# PRAGMATA Android · 0.40

[안드로이드 APK 다운로드](https://github.com/Zbes/pragmata-native/releases/download/0.40/pragmata-android-0.40.apk) · [릴리즈 노트](https://github.com/Zbes/pragmata-native/releases/tag/0.40) · [빌드와 검증](BUILDING.md) · [English](#english)

개인 소유의 게임 파일을 안드로이드 기기에서 준비하고 실행하는 비공식 앱입니다. APK에는 게임 파일, 키, 펌웨어, 외부 NPU 모델과 Lossless.dll이 들어 있지 않습니다. 게임의 한국어 지원 여부는 보유한 버전에 따라 달라집니다.

## 0.40 변경 사항

### 퀄컴 시스템 드라이버의 로딩 중 멈춤 대응

Y700 4세대에서 0.39의 기본 변환과 대체 변환 모두 같은 512×512 깊이 렌더링 직전까지 GPU 기록이 남았습니다. 대체 변환은 켜졌지만 해당 구간에서 사용한 셰이더는 같았습니다(`changed=0`). 앞서 계산 파이프라인 두 개가 생성되지 않은 오류(`-13`)도 계속됐습니다. 멈춤의 원인과 0.40의 실기 효과는 아직 확인 중입니다.

- **기본 변환**은 기존 깊이 값을 불러오는 해당 구간에서 그리기 전에 깊이 버퍼의 한 픽셀을 읽습니다. 읽기 전후에 GPU 작업 순서를 맞추고 원래 깊이 값은 유지합니다.
- **대체 변환**은 해당 셰이더 조합의 그래픽 파이프라인을 만들 때만 앱 캐시를 사용하지 않고 드라이버에 최적화를 끄도록 요청합니다. 오류 코드 `-13`과 함께 파이프라인이 생성되지 않았을 때만 기존 방식으로 한 번 다시 시도합니다.
- 두 방식 모두 그리기 명령을 유지합니다. Turnip과 기본 540p → 1080p 설정은 그대로입니다.

### 퀄컴 호환 모드와 셰이더 캐시

- **세부 조정 → 퀄컴 호환 모드**에서 **기본 변환**부터 시도하세요. 로딩 중 종료되면 **데이터 → 로그 내보내기**로 첫 로그를 보관하세요. 다른 설정은 그대로 두고 **대체 변환**으로 다시 실행한 뒤 두 로그를 비교하세요. 플레이할 때는 기존에 작동한 Turnip으로 돌아갈 수 있습니다.
- **셰이더 캐시**는 자동으로 저장합니다. 같은 드라이버와 설정에서는 기존 결과를 재사용하고 새로 발견한 파이프라인을 기록합니다. 백그라운드로 이동하거나 게임을 정상 종료할 때도 저장을 요청합니다. 강제 종료와 저장 장치 오류가 있으면 마지막 변경분이 유실될 수 있습니다.
- Turnip 가속을 처음 켜면 같은 드라이버에서 이전에 사용한 파이프라인 목록을 읽어 미리 준비합니다. 컴파일된 캐시는 설정별로 구분합니다. 드라이버와 VRS 등 설정에 따라 다시 컴파일할 수 있습니다.
- **세부 조정 → 셰이더 준비 대기**를 켜면 준비되지 않은 그리기 작업을 건너뛰지 않고 기다립니다. 처음 보는 장면에서 일시적으로 끊길 수 있습니다. 검게 표시되는 물체가 보이면 이 옵션을 사용해 보세요. 두 설정 모두 캐시는 저장합니다.

## 이전 버전에서 달라진 설정

- 0.39의 기본 변환은 특정 깊이 렌더링 구간에서 전용 Vulkan 렌더 패스와 파이프라인을 먼저 준비합니다. 준비에 실패하면 기존 동적 렌더링을 사용합니다. 대체 변환은 동적 렌더링을 유지하고 깊이 검사를 나중에 하는 셰이더가 준비된 경우에만 해당 셰이더를 선택합니다.
- 0.39부터 앱 업데이트 중 GitHub의 요청 한도와 접근 거부를 구분해 안내합니다. URL과 파일 경로를 제외한 오류 분류를 로그에 남깁니다.
- 새 설치와 실행 설정 초기화의 기본은 **원작 540p**입니다. 3D 장면을 960 × 540으로 그리고 GSR2 NEXT로 1280 × 720까지 복원한 뒤 SGSR 1로 1920 × 1080에 맞춥니다. 독 모드의 입력과 출력 크기를 참고했습니다. 원작의 DLSS는 사용하지 않습니다. [원작 해상도 분석 요약](https://nintendoeverything.com/pragmata-frame-rate-resolution/)
- 빌드 워터마크와 관련 메뉴를 없앴습니다. 버전과 진단 정보는 로그에 남습니다. 가로·세로 HUD의 폭과 높이를 약 25% 줄였습니다. **그래픽 → HUD 배치**에서 전환하세요.
- 기존 558p 선택은 540p로 옮깁니다. 이전 균형 프리셋을 그대로 썼다면 그림자 해상도도 768에서 512로 바뀝니다. 다른 해상도와 직접 바꾼 세부 설정은 유지합니다.
- **Turnip 가속**에서 Adreno 830의 동일 계산 파이프라인과 내용이 같은 읽기 전용 버퍼를 재사용하고, 일부 셰이더의 반복 계산을 줄입니다. 로그의 `[PRG-CS]`에서 적용 여부를 확인하세요. 기존 12개 명령 슬롯과 여유 메모리가 충분할 때의 추가 디스크립터 세트는 유지합니다. 메모리를 최대 약 200 MiB 더 쓸 수 있습니다. 이상이 있으면 세부 조정에서 끄고 다시 실행하세요.
- 720p에서 선택적 VRS가 전체 화면 후처리를 거칠게 만드는 경우를 줄였습니다. **GPU 구간 기록**은 1080p 모드에서 240프레임마다 한 프레임을 측정합니다.

## 업데이트하기

**진행 중인 게임 준비를 마친 뒤** 0.33 이하에서는 기존 앱을 지우지 않고 0.40 APK를 직접 설치하세요. 0.34부터는 **시스템 → 업데이트 확인 → 다운로드 → 설치**로 진행하세요. 설치 권한을 요청하면 Android 설정에서 이 앱을 허용한 후 돌아와 설치를 다시 누르세요. 패키지와 저장 경로를 유지합니다. 기존 게임 파일은 이동하지 마세요.

- **그래픽**에서 프리셋, 해상도, 프레임 상한, 업스케일링, 성능 HUD, GPU 드라이버를 선택합니다.
- **세부 조정**에서 그림자, 주변광 차폐, 원거리 디테일, VRS와 퀄컴 호환 모드를 선택합니다.
- **조작·언어**에서 진동, 버튼 배치, 게임 언어와 런처 언어를 바꿉니다.
- **데이터**에서 게임 파일과 폴더, 셰이더 준비, 저장 데이터 백업·가져오기, 로그 내보내기를 관리합니다. 게임과 준비 상태에 따라 필요한 항목만 표시됩니다.
- **시스템**에서 바로 실행, 복귀 시 일시정지, 준비 중 화면 유지, 실행 설정 초기화, 업데이트 확인을 사용합니다. 업데이트 확인은 GitHub에서 최신 정식 버전을 조회합니다.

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

**그래픽 → 프리셋**에서 원작 540p를 선택하고 게임을 다시 시작하세요. 프리셋을 선택하면 프레임 생성이 꺼지고 실제 게임 프레임 상한은 30으로 바뀝니다. 드라이버, 언어와 HUD는 유지합니다.

| 프리셋 | 3D 입력 목표 | 720p 게임 화면 복원 | 1080p 표시 필터 | 그림자 | 원거리 디테일 | 선택적 VRS |
| --- | --- | --- | --- | --- | --- | --- |
| 성능 | 960 × 540 | 바이리니어 | 바이리니어 | 512 | 50% | 켜기 |
| 원작 540p (기본) | 960 × 540 | GSR2 NEXT | SGSR 1 | 512 | 65% | 끄기 |
| 화질 | 1280 × 720 | GSR2 NEXT | SGSR 1 | 768 | 80% | 끄기 |
| 저부하 | 640 × 360 | GSR2 NEXT | 바이리니어 | 512 | 50% | 켜기 |
| 720p 경량 | 1280 × 720 | 1:1 | 바이리니어 | 384 | 50% | 켜기 |
| 720p GSR1 | 1280 × 720 | 1:1 | SGSR 1 | 384 | 50% | 켜기 |

- 게임 빌드와 크기 정보가 일치해야 적용됩니다. 16:10 고해상도 태블릿은 1920 × 1200 표면 안에 1920 × 1080 영상을 맞춥니다. 세로 모드나 작은 창에서는 창 크기에 맞춥니다.
- 해상도, 3D 복원, 최종 필터, FPS와 세부 조정을 각각 바꿀 수 있습니다. **사용자 설정**은 여섯 조합과 다른 상태입니다. **세부 조정 → 엔진 기본값**은 그림자·음영·거리 값을 한 번에 다시 정합니다. VRS는 지원하는 드라이버와 해당 장면에서만 작동합니다.
- **퀄컴 호환 모드**는 기본으로 켜져 있습니다. 시스템 퀄컴 드라이버에서 초기 컴파일 충돌을 줄이기 위해 백그라운드 파이프라인 생성, 미리 컴파일, 그래픽 파이프라인 라이브러리, 일부 버퍼 최적화를 제한합니다. 처음 보는 장면에서 끊길 수 있습니다. 시스템 드라이버를 선택한 동안 호환 모드는 VRS보다 우선합니다. 설치한 Turnip을 선택하면 해당 제한을 해제합니다.
- **30 FPS는 목표입니다.** 0.40의 Y700 실기 성능, 기본 드라이버 안정성, 발열과 장시간 플레이는 미검증입니다. 같은 장소·전력 모드에서 드라이버를 고정해 비교하세요. 세부 조정으로 줄일 수 있는 부하보다 3D 픽셀 증가가 더 클 수 있습니다.
- 로그의 `[PRG-HD] source request`는 요청, `[PRG-HD] evaluated`는 실제 3D 입력과 게임 화면 크기, `[PRG-HD] present`는 최종 표시 영역입니다. `[PRG-RE]`, `DLSS stand-in`과 함께 확인하세요.

## 프레임 생성과 720p 화질

- **화질**을 다시 선택하면 720p에서 GSR2 NEXT가 계단과 깜빡임을 보정한 뒤 SGSR 1로 확대합니다. 원본 1:1은 중간 단계의 시간축 보정을 생략하므로 선이 흔들려 보일 수 있습니다.
- 프리셋을 고른 다음 **그래픽 → 프레임 생성**에서 설정하세요. 기본은 꺼짐입니다. FPS는 원래 게임 프레임이고 OUT은 생성분을 포함한 표시 속도입니다. 생성은 게임 시뮬레이션과 입력 속도를 높이지 않습니다. 지연, 잔상 또는 발열이 늘 수 있습니다.
- **경량 ×2**는 오카리나에서 사용한 두 셰이더로 최근 두 화면의 움직임을 추정합니다. 720p 게임 화면에서 처리한 뒤 확대합니다. 별도 파일이 필요 없습니다. 로그의 `[PRG-FG]`에서 생성한 횟수와 GPU 시간을 확인할 수 있습니다.
- **GSR2 ×2**는 원본 0.1.4 방식으로 깊이와 움직임을 재사용합니다. 30 FPS 상한, GSR2 NEXT 또는 Classic, 720p 게임 화면이 필요합니다. 864p는 제외됩니다. 입력 조건이 바뀌면 런처에서 꺼집니다. 장면 전환이나 처리 지연으로 자료가 맞지 않으면 원본 프레임을 표시합니다. `ASTRA DUET` 로그로 확인하세요. GSR2 ×2는 15 FPS 부근에서 생성 여부를 판단합니다. 저속으로 중단되면 최소 16 FPS로 회복된 상태가 두 측정 구간 이상, 최소 1.5초 이어져야 일반 복귀합니다. 지연과 프레임 누락에 대한 보호는 유지합니다.
- **LSFG**는 **데이터 → LSFG 파일 가져오기**에서 보유한 Lossless.dll을 가져온 후 선택합니다. 초기값은 2배, 성능, 모션 해상도 50%입니다. DLL 호환성은 게임 시작 때 확인합니다. 파일은 포함하지 않습니다.
- 방식 변경은 게임을 다시 실행해야 합니다. 사이드 메뉴에서는 현재 방식을 켜거나 끌 수 있습니다. 성능을 비교할 때는 동일한 장면과 드라이버에서 먼저 생성 없이 FPS와 GPU 시간을 기록하세요.

## 런처 배경

런처 프로세스를 새로 시작할 때 Xbox Wire의 [키아트](https://news.xbox.com/en-us/2026/04/16/pragmata-tips-launch/)와 [홍보](https://news.xbox.com/en-us/2025/06/12/pragmata-hands-on-preview/) [이미지](https://news.xbox.com/en-us/2026/03/18/pragmata-hands-on-preview-boss-weapons/) 다섯 장 중 한 장을 고릅니다. 화면을 회전하거나 탭을 바꿔도 유지됩니다. 선택한 그림이 기기에 없을 때만 Xbox Wire 이미지 서버에 HTTPS로 요청합니다. 게임 파일과 로그를 전송하지 않습니다. 기기의 앱 캐시에 최대 다섯 장을 저장합니다. 연결할 수 없으면 저장된 그림이나 기본 표지를 사용합니다. 배경 이미지의 권리는 각 권리자에게 있습니다.

## 기반 코드와 변경 사항

- [PRAGMATA Native](https://github.com/huseyinzol07/pragmata-native)의 포크입니다. 원본이 안내한 [PRAGMATA Android Lab](https://github.com/KintsugiVK/pragmata-android-lab/tree/9cdb99244787d919b218b8ffdb1dc5939e2636f7)의 Android 호스트에 한국어 런처, 사이드 메뉴, 게임별 기본값을 적용했습니다. Lab은 Banana Native v0.3.53-preview, nxnative와 AnkaNative를 기반으로 합니다.
- [Elden Native 0.31의 Vulkan 변경](https://github.com/0xm3trix/elden-native/commit/4b27fa280a5610ec08bc937db817cd44bc2e2103)을 참고해 텍스처와 샘플러 데이터를 준비할 때 중복 쓰기를 줄였습니다. 게임별 셰이더와 전용 드라이버 규칙은 이식하지 않았습니다.
- [라이선스 안내](NOTICE.md) · [GPL 3.0](COPYING) · [MIT](LICENSE). 이 저장소의 안드로이드 결합 빌드는 GPL-3.0-or-later로 배포합니다. 원본 라이선스와 고지는 유지됩니다. 게임 및 로고의 권리는 각 권리자에게 있습니다.

## English

On the Y700 with the stock Qualcomm driver, both 0.39 modes stopped reporting GPU progress just before the same 512×512 depth pass. Alternate kept the same fragment shader (`changed=0`). Two compute pipelines still failed to compile (`-13`). The cause of the hang and the effect of 0.40 on hardware remain unconfirmed.

Try **Standard** first. Before the affected pass loads depth, it reads one depth texel with barriers on either side. If loading stalls, export the log and try **Alternate** with the same settings. For the matching graphics pipeline only, Alternate bypasses the app pipeline cache and asks the driver to disable optimization. Only an unknown error (`-13`) with no pipeline triggers one retry with the original settings. Both modes keep the draw. Turnip and the 540p profile are unchanged.

An unofficial, Korean-first Android launcher and ARM64 Vulkan host for your own game files. Requires Android 13 or newer. This package (`dev.pragmata.zbes`) installs alongside the original. Use **조작·언어 → 런처 언어** to switch to English. Choose your file, prepare it locally, then launch. Quick launch is optional. Save before choosing Launcher or Quit from the side menu.

The default is Original 540p with a 960 × 540 scene, 1280 × 720 GSR2 NEXT reconstruction, 1920 × 1080 SGSR 1 display target and a 30 FPS game cap. Frame generation starts disabled. Hardware performance and full playthrough stability are unverified. No game data is included. See [BUILDING.md](BUILDING.md) for corresponding sources and reproduction steps.


**Frame generation** is off by default. Pick a preset first. Lite ×2 uses two GPU passes from Ocarina. GSR2 ×2 requires GSR2 reconstruction at a 30 FPS cap and a 720p game canvas. LSFG requires your own Lossless.dll. The HUD separates game FPS from displayed OUT. The Quality preset now uses GSR2 NEXT at 720p. Select it again to opt in after updating.

The optional **Preset** offers Performance (540p), Original 540p (GSR2 NEXT), Quality (720p), Light (360p), 720p Lite and 720p GSR1 with a 1080p display target. The last two presets keep 720p 1:1 with a 384 shadow map and differ only in the final filter (bilinear vs SGSR 1). All cap original frames at 30. Fine-tune reconstruction, display filter, shadows, AO, LOD and VRS independently. Experimental stock Qualcomm compatibility limits speculative pipeline creation and may increase first-use stalls. Compare with an installed Turnip driver. The 30 FPS target and driver behavior require device validation.

Finish preparation and install 0.40 manually if upgrading from 0.33 or earlier. Starting with 0.34, use **System → Check for updates** to download a newer stable APK and confirm installation in Android. The app checks file size, SHA-256, package, version and signing certificate. The former 558p option migrates to 540p. The watermark was removed and both HUD layouts were reduced by 25%. Use Graphics → HUD layout for horizontal and vertical views. Turnip acceleration and GPU profiling can be disabled in Detail. The stock Qualcomm compiler workaround and performance changes need validation on the device. The launcher caches promotional backgrounds from Xbox Wire on demand and falls back to local art offline. The shader ETA covers translation only.

Use **Data → Send log to Google Drive**. In Android’s file picker, choose a private Drive folder and save `PRAGMATA_latest.txt`. Subsequent manual sends overwrite that document when a persistent grant is available. Logs may include device details and paths. Check cloud sync in Drive. Use **Export log** for a separate copy.
