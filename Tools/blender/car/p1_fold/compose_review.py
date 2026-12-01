"""P1 review media from render_review.py frames (PIL + ffmpeg; run with /opt/homebrew/bin/python3).
  compose_review.py <render_dir> <out_dir> <variant>
Writes per push foot: p1_strip_<W>_<variant>.jpg (side over front, every 1/24 s, ground line, events),
p1_<W>_<variant>.mp4 (real speed, 960x540 H.264, centroid path in red), and p1_compare_fold_a_<variant>.jpg
(the 13 shot frames of W_L under the matching fold_a_ground frames, lab = 11 + 6.9167 n -> video frame 101 + 6.9167 n).
Deletes the PNG frame folders after encoding."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
_RJ_HOME = _rj_os.path.expanduser("~")
import sys, os, json, subprocess, shutil
from PIL import Image, ImageDraw, ImageFont
RD, OD, VAR = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OD, exist_ok=True)
info = json.load(open(os.path.join(RD, 'frames.json')))
REF = f'{_RJ_HOME}/MiamiBlueTransformer/02_reference/stride/drafts/fold_a_ground.mp4'
try: FONT = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 15); FONTB = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf', 17)
except Exception: FONT = FONTB = ImageFont.load_default()
Z0_Y = lambda h, scale, w: int(h / 2 + 2.55 / (scale * h / w) * h)      # pixel row of z = 0 (camera at z 2.55, ortho)
NAMES = {'footstep': 'push foot down', 'lower_start': 'lower_start (toe-off)', 'fold_start': 'fold_start (robot key)',
         'front_contact': 'FRONT tyres down', 'rear_contact': 'REAR tyres down', 'car_key': 'car key (vz 0)'}

def events_at(ev, t, half):
    return [NAMES[k] for k in NAMES if k in ev and abs(ev[k] - t) <= half + 1e-9]

def strip(W):
    d = info[W]; ev = d['events']; rows = d['strip']
    cw, chh = 320, 200; per = 7
    cells = []
    for r in rows:
        k = r['k']; t = r['clip_t']
        s = Image.open(os.path.join(RD, f'strip_{W}', f'side_{k:03d}.png')); f = Image.open(os.path.join(RD, f'strip_{W}', f'front_{k:03d}.png'))
        for im in (s, f):
            dr = ImageDraw.Draw(im); y0 = Z0_Y(im.height, 10.0, im.width); dr.line([(0, y0), (im.width, y0)], fill=(20, 20, 20), width=2)
        s = s.resize((cw, chh)); f = f.resize((cw, chh))
        c = Image.new('RGB', (cw, 2 * chh + 44), (245, 245, 245)); c.paste(s, (0, 44)); c.paste(f, (0, 44 + chh))
        dr = ImageDraw.Draw(c)
        shot = (t - ev['fold_start']) * 24
        lab = f't {t:.3f} s' + (f'   shot {shot:+.0f}' if -0.01 < shot < 12.01 else '')
        dr.text((6, 3), lab, fill=(0, 0, 0), font=FONTB)
        e = events_at(ev, t, 1 / 48)
        if e: dr.text((6, 23), ', '.join(e), fill=(190, 0, 0), font=FONT)
        cells.append(c)
    nr = (len(cells) + per - 1) // per
    sheet = Image.new('RGB', (per * cw, nr * (2 * chh + 44) + 40), (255, 255, 255))
    for i, c in enumerate(cells): sheet.paste(c, ((i % per) * cw, 40 + (i // per) * (2 * chh + 44)))
    ImageDraw.Draw(sheet).text((8, 8), f'P1 box proxy {W} (push {d["push"]}), variant {VAR}: every 1/24 s from A_Run loop index k to the car key + 4; '
                               f'side (robot forward = left) over front; black line = ground z 0, red = centroid path', fill=(0, 0, 0), font=FONTB)
    out = os.path.join(OD, f'p1_strip_{W}_{VAR}.jpg'); sheet.save(out, quality=88); return out

def compare():
    d = info['W_L']; ev = d['events']; k0 = int(round(ev['fold_start'] * 24))
    tmp = os.path.join(RD, 'ref'); os.makedirs(tmp, exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', REF, '-vf', 'crop=470:420:375:40', '-start_number', '1', os.path.join(tmp, 'r_%03d.png')], check=True)
    cw = 220; cells = []
    for n in range(13):
        vf = int(round(101 + 6.9167 * n))
        a = Image.open(os.path.join(tmp, f'r_{vf:03d}.png')).resize((cw, int(cw * 420 / 470)))
        b = Image.open(os.path.join(RD, 'strip_W_L', f'side_{k0 + n:03d}.png'))
        dr = ImageDraw.Draw(b); y0 = Z0_Y(b.height, 10.0, b.width); dr.line([(0, y0), (b.width, y0)], fill=(20, 20, 20), width=2)
        b = b.resize((cw, int(cw * b.height / b.width)))
        c = Image.new('RGB', (cw, 40 + a.height + b.height), (245, 245, 245)); c.paste(a, (0, 40)); c.paste(b, (0, 40 + a.height))
        dr = ImageDraw.Draw(c); dr.text((4, 2), f'shot {n}  |  video f{vf}', fill=(0, 0, 0), font=FONTB)
        e = events_at(ev, ev['fold_start'] + n / 24, 1 / 48)
        if e: dr.text((4, 21), ', '.join(e), fill=(190, 0, 0), font=FONT)
        cells.append(c)
    sheet = Image.new('RGB', (13 * cw, cells[0].height + 34), (255, 255, 255))
    for i, c in enumerate(cells): sheet.paste(c, (i * cw, 34))
    ImageDraw.Draw(sheet).text((6, 8), 'fold_a_ground side panel (top, frame = 101 + 6.9167 n) vs P1 proxy W_L side (bottom), shot frames 0-12 of the 0.5 s window; measured contacts: front f141 = shot 5.8, rear f143 = shot 6.1', fill=(0, 0, 0), font=FONTB)
    out = os.path.join(OD, f'p1_compare_fold_a_{VAR}.jpg'); sheet.save(out, quality=88)
    shutil.rmtree(tmp); return out

def video(W):
    d = info[W]; ev = d['events']
    for r in d['mp4']:
        p = os.path.join(RD, f'mp4_{W}', f'f_{r["j"]:04d}.png'); im = Image.open(p).convert('RGB'); dr = ImageDraw.Draw(im)
        y0 = Z0_Y(im.height, 11.0, im.width); dr.line([(0, y0), (im.width, y0)], fill=(20, 20, 20), width=2)
        t = r['clip_t']; seg = 'run' if t < 0 else ('fold' if t <= ev['car_key'] + 1e-6 else 'car hold')
        dr.text((12, 10), f'P1 box proxy {W} (push {d["push"]}), {VAR}   real speed   clip t {t:+.3f} s   [{seg}]', fill=(0, 0, 0), font=FONTB)
        e = events_at(ev, t, 1 / 48)
        if e: dr.text((12, 34), ', '.join(e), fill=(190, 0, 0), font=FONTB)
        dr.text((12, im.height - 26), 'red line = visible-centroid path (drawn beside the body); black = ground; camera follows the root at v_c', fill=(60, 60, 60), font=FONT)
        im.save(p)
    out = os.path.join(OD, f'p1_{W}_{VAR}.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '24', '-i', os.path.join(RD, f'mp4_{W}', 'f_%04d.png'), '-c:v', 'libx264',
                    '-pix_fmt', 'yuv420p', '-crf', '22', '-vf', 'scale=960:540', out], check=True)
    return out

outs = [strip('W_L'), strip('W_R'), compare(), video('W_L'), video('W_R')]
for W in ('W_L', 'W_R'): shutil.rmtree(os.path.join(RD, f'mp4_{W}'), ignore_errors=True)
print('\n'.join(outs))
