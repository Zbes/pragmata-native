"""Smoke-test a fresh Android 14 AVD. No game or storage permission required."""
import re
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PKG = "dev.pragmata.zbes"
MAIN = PKG + "/dev.nxnative.android.MainActivity"
DUMP = "/data/local/tmp/pragmata-smoke.xml"
PICK = "게임 파일 선택"


def adb(*args, timeout=15, binary=False):
    p = subprocess.run(["adb", *args], capture_output=True, timeout=timeout, check=True)
    return p.stdout if binary else p.stdout.decode("utf-8", "replace").strip()


def sh(*args, timeout=15):
    return adb("shell", *args, timeout=timeout)


def start():
    output = sh("am", "start", "-W", "-n", MAIN, timeout=45)
    if "Status: ok" not in output:
        raise RuntimeError(output)


def screen(name, portrait=False):
    png = adb("exec-out", "screencap", "-p", binary=True)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    w, h = struct.unpack(">II", png[16:24])
    assert (h > w) == portrait, (name, w, h)
    Path("/tmp", name + ".png").write_bytes(png)


def wait(*labels, portrait=False):
    last = ""
    for _ in range(12):
        time.sleep(0.4)
        try:
            result = sh("uiautomator", "dump", DUMP, timeout=10)
            if "dumped to" not in result.lower():
                last = result
                continue
            root = ET.fromstring(adb("exec-out", "cat", DUMP, binary=True))
        except (ET.ParseError, subprocess.SubprocessError) as e:
            last = str(e)
            continue
        points = {}
        for n in root.iter("node"):
            if n.get("package") != PKG:
                continue
            box = re.findall(r"-?\d+", n.get("bounds", ""))
            if len(box) != 4:
                continue
            x, y, u, v = map(int, box)
            if u <= x or v <= y:
                continue
            for key in ("text", "content-desc"):
                value = n.get(key, "").strip()
                if value:
                    # The last column mirrors the active setting as a read-only heading.
                    # Keep the earlier control in the center column.
                    points.setdefault(value, ((x + u) // 2, (y + v) // 2))
        rotation = root.get("rotation")
        if all(label in points for label in labels) and rotation in (None, "0" if portrait else "1"):
            return points
        if not points:
            focus = sh("dumpsys","window")
            if "Application Not Responding: com.google.android.apps.nexuslauncher" in focus:
                print("Waiting for the Android system launcher to finish booting")
                for node in root.iter("node"):
                    if node.get("text")=="Close app" and node.get("package")=="android":
                        x,y,u,v = map(int,re.findall(r"\d+",node.get("bounds")))
                        sh("input","tap",str((x+u)//2),str((y+v)//2))
                        break
                time.sleep(3)
        last = (rotation, list(points)[:55])
    raise RuntimeError(f"Expected {labels}, last UI: {last}")


def tap(ui, label):
    x, y = ui[label]
    sh("input", "tap", str(x), str(y))


def check_picker():
    for _ in range(15):
        time.sleep(0.4)
        windows = sh("dumpsys", "window")
        activities = sh("dumpsys", "activity", "activities")
        focus = next((s for s in windows.splitlines() if "mCurrentFocus=" in s), "")
        if "/" not in focus:
            focus = next((s for s in activities.splitlines()
                          if "topResumedActivity=" in s or "mResumedActivity:" in s), "")
        if "/" not in focus or PKG in focus:
            continue
        if "android.intent.action.OPEN_DOCUMENT" in activities or "documentsui" in focus.lower():
            print("PASS: Android document picker opened", focus.strip())
            return
    raise RuntimeError("No focused document picker: " + focus)


sh("wm", "dismiss-keyguard")
sh("wm", "user-rotation", "lock", "1")
# With a previous APK, persist a non-default value before installing this build.
if len(sys.argv) == 3:
    assert "Success" in adb("install", "-t", sys.argv[2], timeout=150)
    start()
    tap(wait("30 FPS", "원작 540p", "540p → 1080p", PICK), "30 FPS")
    wait("40 FPS")
    sh("am", "force-stop", PKG)
    uid = sh("pm", "list", "packages", "-U", PKG)
    assert "uid:" in uid and PKG in uid
    assert "Success" in adb("install", "-r", "-t", sys.argv[1], timeout=150)
    assert sh("pm", "list", "packages", "-U", PKG) == uid
    start()
    wait("40 FPS", "540p → 1080p", "GSR2 NEXT", "SGSR 1", "조작·언어", "데이터", "시스템", PICK)
    print("PASS: 0.40 to 0.41 in-place upgrade retained UID, language and 40 FPS")
    # This device is disposable and contains no game data.
    assert sh("pm", "uninstall", PKG) == "Success"
install = adb("install", "-t", sys.argv[1], timeout=150)
assert "Success" in install, install
start()
home = wait("독 540p", "GSR2 NEXT", "SGSR 1", "540p → 1080p", "30 FPS", "프레임 레이트", "3D → 출력 해상도", "그래픽", "조작·언어", PICK)
assert "상세 설정" not in home
assert "프리셋" in home and "8 Elite 프리셋" not in home
screen("home")
print("PASS: fresh Korean launcher, 540p to 1080p / 30 FPS")
tap(home, "30 FPS")
wait("40 FPS")
sh("am", "force-stop", PKG)
start()
ui = wait("40 FPS", "540p → 1080p")
for a, b in zip((40, 45, 60, 20), (45, 60, 20, 30)):
    tap(ui, f"{a} FPS")
    ui = wait(f"{b} FPS", "조작·언어")
print("PASS: FPS persisted across restart and cycled back to 30")
ui = wait("독 540p", "540p → 1080p", "사용 안 함", "30 FPS", "세부 조정")
tap(ui, "세부 조정")
tap(wait("그림자 해상도", "512 px", "64", "퀄컴 호환 모드", "기본 변환", "셰이더 준비 대기"), "기본 변환")
tap(wait("대체 변환", "셰이더 준비 대기"), "셰이더 준비 대기")
sh("am", "force-stop", PKG)
start()
tap(wait("세부 조정", "30 FPS"), "세부 조정")
tap(wait("대체 변환", "셰이더 준비 대기", "켜기"), "대체 변환")
tap(wait("퀄컴 호환 모드", "사용 안 함", "셰이더 준비 대기"), "퀄컴 호환 모드")
tap(wait("기본 변환", "셰이더 준비 대기"), "셰이더 준비 대기")
tap(wait("기본 변환", "그래픽", "끄기"), "그래픽")
print("PASS: Qualcomm standard/alternate/off, shader wait and persistence")
ui = wait("독 540p", "프레임 생성")
screen("elite")
tap(ui,"프레임 생성")
ui = wait("경량 ×2","프레임 생성")
tap(ui,"프레임 생성")
ui = wait("GSR2 ×2","30 FPS","GSR2 NEXT","프레임 생성")
screen("duet")
tap(ui,"이전 프레임 생성")
ui = wait("경량 ×2","이전 프레임 생성")
tap(ui,"이전 프레임 생성")
ui = wait("독 540p","사용 안 함")
print("PASS: GSR2 x2 offered on GSR2 at 30 FPS")
tap(ui, "독 540p")
ui = wait("휴대 360p", "360p → 1080p", "GSR2 NEXT", "SGSR 1", "30 FPS", "사용 안 함")
screen("handheld")
tap(ui, "휴대 360p")
ui = wait("독 540p", "540p → 1080p", "GSR2 NEXT", "SGSR 1", "30 FPS", "사용 안 함")
print("PASS: matched handheld and docked presets cycle")
tap(ui, "540p → 1080p")
ui = wait("사용자 설정", "720p → 1080p", "이전 3D 업스케일링")
tap(ui, "이전 3D 업스케일링")
ui = wait("사용자 설정", "720p → 1080p", "원본 1:1", "SGSR 1", "프레임 생성", "사용 안 함")
screen("gsr1")
tap(ui,"프레임 생성")
ui = wait("경량 ×2", "사용자 설정", "SGSR 1")
sh("am", "force-stop", PKG)
start()
ui = wait("경량 ×2", "사용자 설정", "720p → 1080p", "SGSR 1")
tap(ui,"프레임 생성")
wait("LSFG", "파일 선택")
sh("input","keyevent","KEYCODE_BACK")
ui = wait("경량 ×2", "프레임 생성")
screen("litefg")
tap(ui, "이전 프레임 생성")
ui = wait("사용자 설정", "사용 안 함", "SGSR 1", "이전 프리셋")
print("PASS: Lite x2 retained across restart, missing LSFG prompts and cancellation preserves prior choice")
tap(ui, "이전 프리셋")
ui = wait("독 540p", "540p → 1080p", "세로형", "HUD 미리보기")
tap(ui,"HUD 미리보기")
ui=wait("성능 HUD 예시","가로형 적용")
screen("hudv")
tap(ui,"가로형 적용")
ui=wait("가로형","HUD 미리보기")
tap(ui,"HUD 미리보기")
ui=wait("성능 HUD 예시","세로형 적용")
screen("hudh")
sh("input","keyevent","KEYCODE_BACK")
ui=wait("세부 조정","가로형")
print("PASS: manual 720p and GSR1, vertical and horizontal HUD previews")
tap(ui, "세부 조정")
ui = wait("그림자 해상도", "512 px", "64")
tap(ui, "512 px")
ui = wait("768 px", "64")
screen("detail")
tap(ui, "그래픽")
ui = wait("사용자 설정", "540p → 1080p", "30 FPS")
sh("am", "force-stop", PKG)
start()
ui = wait("사용자 설정", "540p → 1080p", "30 FPS","가로형")
tap(ui, "세부 조정")
ui = wait("768 px", "64")
print("PASS: two presets, manual shadow override and persistence")
tap(ui, "조작·언어")
ui = wait("게임 언어", "런처 언어", "한국어", "그래픽", "컨트롤러 진동", "버튼 배치")
screen("lang")
assert "메뉴 효과음" not in ui
tap(ui, "시스템")
ui = wait("바로 실행", "실행 설정 초기화", "업데이트 확인", "데이터")
assert "앱 상세 설정" not in ui
screen("system")
tap(ui, "업데이트 확인")
wait("앱 업데이트")
screen("update")
sh("input", "keyevent", "KEYCODE_BACK")
ui = wait("바로 실행", "업데이트 확인", "데이터")
assert "앱 업데이트" not in ui
print("PASS: in-app update dialog and return to System")
tap(ui, "데이터")
ui = wait("폴더에서 추가", "Google Drive로 로그 전송", "로그 내보내기", PICK, "그래픽")
assert "게임 관리" not in ui
screen("data")
print("PASS: five single-title tabs, game recovery and no general settings")
tap(ui, "그래픽")
tap(wait("30 FPS", PICK), PICK)
check_picker()
sh("input", "keyevent", "KEYCODE_BACK")
wait("그래픽", PICK)
sh("wm", "user-rotation", "lock", "0")
wait("그래픽", "조작·언어", "시스템", PICK, portrait=True)
screen("portrait", portrait=True)
print("PASS: language settings, picker return and portrait controls")
