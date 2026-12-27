"""Apply the reviewed Android changes to the pinned lab tree, checking every anchor."""
import base64, hashlib, json, subprocess
from pathlib import Path
root = Path(__file__).resolve().parents[1]
lab = root / 'runtime'
pin = '9cdb99244787d919b218b8ffdb1dc5939e2636f7'
if subprocess.check_output(['git','rev-parse','HEAD'],cwd=lab,text=True).strip()!=pin:
    raise SystemExit('Check out KintsugiVK/pragmata-android-lab at '+pin+' in runtime/')
def resolve(path):
    f=(lab/path).resolve()
    if not f.is_relative_to(lab.resolve()): raise ValueError(path)
    return f
for patch in sorted((root/'patches').glob('*.json')):
    for path, edits in json.loads(patch.read_text(encoding='utf8')).items():
        f=resolve(path)
        s=f.read_text('utf8')
        if isinstance(edits, dict):
            # Large launcher removals use [first line (1-based), count, prefix, replacement].
            # Validate the entire original blob, including the sections being removed.
            data = s.encode('utf8')
            blob = hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()
            if blob != edits['blob']: raise ValueError((patch, path, blob))
            lines = s.split('\n')
            limit = len(lines)
            for first, count, anchor, replacement in reversed(edits['ranges']):
                i = first - 1
                if i < 0 or count < 0 or i+count > limit or not lines[i].startswith(anchor):
                    raise ValueError((patch, path, first, anchor))
                lines[i:i+count] = replacement.split('\n') if replacement else []
                limit = i
            s = '\n'.join(lines)
        else:
            for before, after in edits:
                if s.count(before)!=1: raise ValueError((patch, path, before[:90], s.count(before)))
                s=s.replace(before,after)
        f.write_text(s,encoding='utf8',newline='\n')
        print('Applied',patch.name,path)
for src in (root/'overlay').rglob('*'):
    if not src.is_file(): continue
    out=resolve(src.relative_to(root/'overlay'))
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(src.read_bytes())
icon = root/'assets/pragmata.webp.b64'
if icon.is_file():
    data=base64.b64decode(''.join(icon.read_text('ascii').split()),validate=True)
    assert hashlib.sha256(data).hexdigest()=='b15c39fdcf0e93323ebea28f4d439752ad165c87b6cdad3daf05df5ba6712bde'
    out=resolve('android/app/src/main/res/drawable-nodpi/pragmata.webp')
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(data)
