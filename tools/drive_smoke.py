"""Drive export via a real local DocumentsProvider on a disposable Android 14 CI emulator.

Run immediately after smoke.py on the same signed app. Only synthetic data,
no network account, no permissions or test code added to the production APK.
"""
import os
import re
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PKG = "dev.pragmata.zbes"
MAIN = PKG + "/dev.nxnative.android.MainActivity"
LOGDIR = "/sdcard/Android/data/" + PKG + "/files/logs"
FILES = tuple("/sdcard/Download/PRAGMATA_latest" + ext for ext in (".txt", ".txt.txt", ""))
SEND, CHANGE = "Google Drive로 로그 전송", "전송 위치 변경"
DUMP = "/data/local/tmp/pragmata-documents.xml"
DOCS = ("com.android.documentsui", "com.google.android.documentsui")


def run(*args, check=True):
    return subprocess.run(["adb", *args], capture_output=True, timeout=18, check=check)


def sh(*args):
    return run("shell", *args).stdout.decode("utf-8", "replace").strip()


def ui():
    if "dumped to" not in sh("uiautomator", "dump", DUMP).lower():
        return []
    xml = ET.fromstring(run("exec-out", "cat", DUMP).stdout)
    result = []
    parent = {n: p for p in xml.iter("node") for n in p}
    for node in xml.iter("node"):
        attrs = node.attrib
        # The row is clickable. Its text and the matching help heading may both exist.
        button = node
        while button.attrib.get("clickable") != "true" and button in parent:
            button = parent[button]
        if button.attrib.get("clickable") != "true" or button.attrib.get("scrollable") == "true":
            button = node
        bounds = re.findall(r"-?\d+", button.attrib.get("bounds", ""))
        if len(bounds) != 4 or attrs.get("enabled") != "true":
            continue
        x, y, u, v = map(int, bounds)
        if u <= x or v <= y:
            continue
        label = (attrs.get("text") or attrs.get("content-desc") or "").strip()
        if label:
            result.append((attrs.get("package"), label, (x + u) // 2, (y + v) // 2))
    return result


def wait_for(find):
    rows = []
    for _ in range(10):
        time.sleep(0.35)
        try:
            rows = ui()
        except (ET.ParseError, subprocess.SubprocessError):
            continue
        value = find(rows)
        if value:
            return value
    raise RuntimeError("Unexpected UI: " + repr([(p, t[:55]) for p, t, _, _ in rows][:32]))


def app(*labels):
    def find(rows):
        points = {}
        # Prefer the actual menu item over the help pane repeating its label.
        for pkg, text, x, y in sorted(rows, key=lambda r: r[2]):
            if pkg == PKG:
                points.setdefault(text, (x, y))
        if all(t in points for t in labels):
            return points
    return wait_for(find)


def tap(point):
    x, y = point
    sh("input", "tap", str(x), str(y))


def picker(rows):
    docs = [(label, x, y) for pkg, label, x, y in rows if pkg in DOCS]
    if not any("PRAGMATA_latest" in label for label, _, _ in docs):
        return None
    for label, x, y in docs:
        if label.lower() in ("save", "저장"):
            return x, y


def open_save_dialog(save=False):
    # Bring the system picker fully into view on both virtual and hardware keyboards.
    def ready(rows):
        return any(p in DOCS and "PRAGMATA_latest" in t for p, t, _, _ in rows)
    wait_for(ready)
    if re.search(r"\bmInputShown=true\b", sh("dumpsys", "input_method")):
        sh("input", "keyevent", "KEYCODE_BACK")
    if save:
        return wait_for(picker)


def cancel_picker():
    open_save_dialog()
    sh("input", "keyevent", "KEYCODE_BACK")
    # Some IMEs consume the first Back and leave the picker open.
    time.sleep(0.7)
    if wait_for(lambda rows: "app" if any(p == PKG and t == SEND for p, t, _, _ in rows)
                else "picker" if any(p in DOCS for p, _, _, _ in rows) else None) == "picker":
        sh("input", "keyevent", "KEYCODE_BACK")


def start_data():
    sh("am", "force-stop", PKG)
    sh("am", "start", "-W", "-n", MAIN)
    tap(app("데이터")["데이터"])
    return app(SEND, "로그 내보내기")


def sample(name, payload):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / name
        path.write_bytes(payload)
        target = LOGDIR + "/" + name
        run("push", str(path), target)
        assert run("exec-out", "cat", target).stdout == payload
        return target


def exported(marker, paths):
    for _ in range(25):
        for path in paths:
            data = run("exec-out", "cat", path, check=False).stdout
            if marker in data:
                return path, data
        time.sleep(0.3)
    raise RuntimeError("The local SAF document was not updated")


if (not __debug__ or os.getenv("GITHUB_ACTIONS") != "true" or
        not re.fullmatch(r"emulator-\d+", run("get-serialno").stdout.decode().strip()) or
        sh("getprop", "ro.kernel.qemu") != "1"):
    raise SystemExit("Only for the disposable CI emulator")
assert sh("getprop", "ro.build.version.sdk") == "34"
for path in FILES:
    assert run("shell", "test", "-e", path, check=False).returncode == 1
sh("wm", "user-rotation", "lock", "1")
buttons = start_data()
sh("mkdir", "-p", LOGDIR)
assert not sh("ls", "-A", LOGDIR), "A fresh AVD with no user logs is required"
old = b"prg-fixture-first\n" + b"abc123\n" * 3000 + b"marker-old-tail\n"
sample("0400C76024710000-20000101-010101.log", old)
tap(buttons[SEND])
tap(open_save_dialog(save=True))
DEST, initial = exported(b"marker-old-tail", FILES)
assert b"prg-fixture-first" in initial
print("PASS: signed app saved synthetic run log via ACTION_CREATE_DOCUMENT")

tap(app(CHANGE)[CHANGE])
cancel_picker()
app(SEND, CHANGE)
assert run("exec-out", "cat", DEST).stdout == initial
print("PASS: cancelling a destination change kept the original file")

new = "prg-fixture-second · 한글\n".encode()
target = sample("0400C76024710000-20000101-010102.log", new)
buttons = start_data()
assert CHANGE in buttons
tap(buttons[SEND])
_, short = exported(b"prg-fixture-second", [DEST])
assert "한글".encode() in short and b"marker-old-tail" not in short and len(short) < len(initial)
assert run("exec-out", "cat", target).stdout == new
print("PASS: persisted grant after process restart, newest log, UTF-8 and shorter rewrite")

# Invalidate only the document that this test created on this clean emulator.
assert run("exec-out", "cat", DEST).stdout == short
# Simulate a provider path that can no longer be opened as a document.
# Use a directory at the old path so providers cannot recreate a missing file.
assert DEST in FILES and b"prg-fixture-second" in short
sh("rm", "--", DEST)
sh("mkdir", DEST)
tap(app(SEND)[SEND])
problem = app("로그를 저장하지 못했어요", "위치 다시 선택", "Drive로 공유", "취소")
tap(problem["위치 다시 선택"])
cancel_picker()
app(SEND)
assert run("exec-out", "cat", target).stdout == new
print("PASS: unwritable destination offered recovery, returned to picker and preserved source log")
