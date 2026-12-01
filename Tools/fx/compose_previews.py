#!/usr/bin/env python3
"""Compose the raw preview captures (~/RobotJetWorld_fx/Saved/FXPreview/<System>__<i>_<label>.png, 640x360) into one
labelled sheet per system in Tools/fx/preview/<System>.png (2 x 2 grid, 1280 x 720 at most)."""
import glob
import json
import os
import re

from PIL import Image, ImageDraw, ImageFont

RAW = os.path.expanduser('~/RobotJetWorld_fx/Saved/FXPreview')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'preview')
CAPTIONS = {
    'NS_Afterburner': ['Level 1 (normal flight), close', 'Level 1, wide', 'Level 2.5 AFTERBURNER, wide', 'Level 3 AFTERBURNER, wide',
                       'Level 2.5, from behind-side', 'Level 2.5, near end-on'],
    'NS_VaporCone': ['side, t 0.08 s (snap on)', 'side, t 0.25 s', 'side, t 0.45 s (fading back)', 'side, t 0.62 s (gone)',
                     'drone camera behind-above, t 0.15 s', 'front 3/4, t 0.30 s'],
    'NS_JetWash': ['Strength 1, t 1.0 s', 'Strength 1, t 2.5 s, BACKLIT', 'Strength 0.35', 'Strength 1, bWater = spray'],
    'NS_WindLines': ['Speed 160 m/s', 'Speed 230 m/s'],
    'M_Crack': ['decal from above (r 4.6 m)', 'decal, low angle'],
    'NS_FootDust': ['frontlit, Scale 1, t 0.4 s', 'frontlit, Scale 1.6 (push-off), t 0.9 s', 'BACKLIT, Scale 1, t 0.4 s', 'BACKLIT, Scale 1.6, t 0.9 s'],
    'NS_FootGrass': ['frontlit, Scale 1, t 0.3 s', 'frontlit, Scale 1.6 (push-off), t 0.8 s', 'BACKLIT, Scale 1, t 0.3 s', 'BACKLIT, Scale 1.6, t 0.8 s'],
    'NS_SnowPuff': ['frontlit, t 0.4 s', 'frontlit, t 0.9 s', 'BACKLIT, t 0.4 s', 'BACKLIT, t 0.9 s'],
    'NS_LandDust': ['Scale 3 (25-40 m/s), frontlit, t 0.3 s', 'Scale 3, frontlit, t 1.2 s', 'Scale 3, BACKLIT, t 0.3 s', 'Scale 3, BACKLIT, t 1.2 s'],
    'NS_LandDust_Cam': ['game camera 7.5 m behind, inside the cloud: t 0.3 s', 'inside the cloud, t 0.6 s', 'inside the cloud, t 1.0 s', 'inside the cloud, t 1.6 s'],
    'NS_Debris': ['Scale 3, frontlit, t 0.5 s', 'Scale 3, frontlit, t 1.5 s', 'Scale 3, BACKLIT, t 0.5 s', 'Scale 3, BACKLIT, t 1.5 s'],
    # P44
    'NS_BlasterBolt': ['600 m/s, 1 frame (1/30 s) after the shot', '600 m/s, 2 frames after', 'slowed 10x: side', 'slowed 10x: from behind the muzzle'],
    'NS_Tracer_Jet': ['1200 m/s, 1 frame (1/30 s) after the shot', '1200 m/s, 2 frames after', 'slowed 10x: side', 'slowed 10x: from behind'],
    'NS_BlasterMuzzle': ['t 1/30 s', 't 2/30 s', 't 0.1 s', 'front 3/4, t 1/30 s'],
    'NS_JetMuzzle': ['Fire 1, t 0.3 s', 'Fire 1, t 0.5 s', 'Fire 1, front 3/4', 'Fire 0 (off)'],
    'NS_BlasterImpact': ['wall (normal 3/4 to camera), hard, t 1/30 s', 'hard, t 0.15 s', 'hard, t 0.4 s', 'hard, t 1.0 s'],
    'NS_BlasterImpact_Ground': ['ground, hard, t 0.15 s', 'ground, soft, t 0.15 s', 'ground, soft, t 0.6 s', 'water, t 0.3 s'],
    'NS_GunImpact': ['wall, hard, t 1/30 s', 'hard, t 0.1 s', 'hard, t 0.3 s', 'hard, t 0.7 s'],
    'NS_GunImpact_Ground': ['ground, hard, t 0.1 s', 'ground, soft, t 0.2 s', 'ground, soft, t 0.5 s', 'water, t 0.3 s'],
    'NS_PunchImpact': ['Scale 1, t 1/30 s (side; punch to the right)', 'Scale 1, t 0.1 s', 'Scale 1.6 (hit 3), t 0.1 s', 'Scale 1.6, front 3/4, t 0.1 s',
                       'Scale 1.6, t 0.25 s', 'Scale 1, t 0.6 s'],
    'NS_CrashImpact': ['facade 15 m up, t 0.07 s', 't 0.4 s', 't 1.2 s', 't 2.5 s', 'Glass 1, t 0.4 s', 'Glass 1, t 1.2 s'],
    'NS_Explosion_Big': ['Ground 1, t 0.1 s (70 m away)', 't 0.4 s', 't 1.2 s', 't 2.5 s', 't 5.0 s', 't 9.0 s'],
    'NS_Explosion_Big_Air': ['in the air, Velocity 80 m/s +X, t 0.4 s', 't 1.5 s', 't 3.0 s', 't 6.0 s'],
    'NS_DamageSmoke': ['Intensity 1, owner at 20 m/s, t 1.5 s', 'Intensity 1, t 2.5 s', 'Intensity 0.4, t 2.5 s'],
    'NS_DamageSmoke_Fast': ['Intensity 1, owner at 200 m/s, wide', 'close behind the owner'],
    'NS_MissileTrail': ['missile at 450 m/s, t 0.5 s', 't 1.0 s (missile gone, trail stays)', 'close, t 0.5 s'],
    'NS_OverheatVent': ['t 0.2 s', 't 0.6 s', 't 1.2 s', 't 2.0 s'],
    'M_ScorchDecal': ['scorch decal from above (1.3 m)', 'scorch decal, low angle'],
}


def font(sz):
    for p in ('/System/Library/Fonts/Supplemental/Arial.ttf', '/System/Library/Fonts/Helvetica.ttc'):
        try:
            return ImageFont.truetype(p, sz)
        except Exception:  # noqa: BLE001
            pass
    return ImageFont.load_default()


def main():
    os.makedirs(OUT, exist_ok=True)
    groups = {}
    for p in sorted(glob.glob(os.path.join(RAW, '*__*'))):
        name = os.path.basename(p)
        name = name[:-4] if name.endswith('.png') else name
        sysn, rest = name.split('__', 1)
        groups.setdefault(sysn, []).append((rest, p))
    f1, f2 = font(22), font(16)
    made = []
    for sysn, items in groups.items():
        if sysn == 'calib' or sysn.startswith('zz'):
            continue
        items.sort(key=lambda x: int(re.match(r'(\d+)', x[0]).group(1)))
        n = len(items)
        cols = 2
        rows = (n + 1) // 2
        sheet = Image.new('RGB', (640 * cols, 360 * rows), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        caps = CAPTIONS.get(sysn)
        for i, (rest, p) in enumerate(items):
            im = Image.open(p).convert('RGB').resize((640, 360))
            x, y = (i % cols) * 640, (i // cols) * 360
            sheet.paste(im, (x, y))
            label = caps[i] if caps and i < len(caps) else re.sub(r'^\d+_t', 't = ', rest) + (' s' if '_t' in rest else '')
            d.rectangle([x, y + 330, x + 640, y + 360], fill=(0, 0, 0))
            d.text((x + 10, y + 334), label, fill=(255, 255, 255), font=f2)
        d.text((12, 8), sysn, fill=(255, 255, 255), font=f1, stroke_width=2, stroke_fill=(0, 0, 0))
        out = os.path.join(OUT, sysn + '.png')
        sheet.save(out, optimize=True)
        made.append(out)
    print(json.dumps(made, indent=1))


if __name__ == '__main__':
    main()
