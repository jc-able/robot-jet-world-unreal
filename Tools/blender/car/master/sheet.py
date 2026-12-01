"""sheet.py (lambo_p10) - a contact sheet of a frame range of the preview/master blend (render_review.py stills, PIL grid).
python3 sheet.py <blend> <out.jpg> <f0> <f1> <step> <cam>[,<cam>] [sparks.json] [per_row] [tile_w]   (frames deleted after composing)"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import sys, os, subprocess, shutil, glob
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
blend, out, f0, f1, step, cams = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
sp = sys.argv[7] if len(sys.argv) > 7 else ''
tmp = out + '_frames'
TW, TH = (480, 270) if (len(sys.argv) > 8 and int(sys.argv[8]) <= 5) else (320, 180)
if len(sys.argv) > 9:                      # tile width (16:9), e.g. 266 x 6 per row = a 1600 px sheet
    TW = int(sys.argv[9]); TH = TW * 9 // 16
cmd = ['/bin/bash', f'{RJ_ROOT}/Tools/memgate_opt.sh', 'run', '--need', '6', '--',
       '/Applications/Blender.app/Contents/MacOS/Blender', '-b', '--factory-startup', blend, '--python',
       os.path.join(HERE, 'render_review.py'), '--', tmp, 's', str(f0), str(f1), cams, str(step), sp]
subprocess.run(cmd, stdout=open(out + '.log', 'w'), stderr=subprocess.STDOUT, check=True)
rows = []
for c in cams.split(','):
    fs = sorted(glob.glob(os.path.join(tmp, f's_{c}', '*.png')))
    rows.append([Image.open(f).resize((TW, TH)) for f in fs])
nc = max(len(r) for r in rows); per = int(sys.argv[8]) if len(sys.argv) > 8 else 8
lines = []
for r in rows:
    for i in range(0, len(r), per):
        lines.append((r[i:i + per], i))
W = Image.new('RGB', (per * TW, len(lines) * TH), (40, 40, 40)); d = ImageDraw.Draw(W)
for y, (r, i0) in enumerate(lines):
    for x, im in enumerate(r):
        W.paste(im, (x * TW, y * TH)); d.text((x * TW + 4, y * TH + 4), f'f{f0 + (i0 + x) * step}', fill=(255, 255, 0))
W.save(out, quality=85)
shutil.rmtree(tmp); os.remove(out + '.log')
print('WROTE', out, W.size)
