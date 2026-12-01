import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
_RJ_HOME = _rj_os.path.expanduser("~")
import sys
from PIL import Image, ImageDraw
R = f"{_RJ_HOME}/RobotUltraBlender/renders/v5_rev5/"
sheets = {
 "sheet1.jpg": [("CAM_follow", 30), ("CAM_follow", 150), ("CAM_follow", 300), ("CAM_follow", 440)],
 "sheet2.jpg": [("CAM_follow", 470), ("CAM_follow", 520), ("CAM_follow", 600), ("CAM_movie1", 50)],
 "sheet3.jpg": [("CAM_movieC", 300), ("CAM_movieB", 360), ("CAM_movie2", 450), ("CAM_movie3", 540)],
}
for out, items in sheets.items():
    W, H = 800, 450
    sh = Image.new("RGB", (W * 2, H * 2))
    for i, (c, f) in enumerate(items):
        im = Image.open(f"{R}{c}/{f:04d}.png").convert("RGB").resize((W, H), Image.LANCZOS)
        d = ImageDraw.Draw(im); d.rectangle([0, 0, 190, 22], fill=(0, 0, 0)); d.text((5, 5), f"{c} f{f}", fill=(255, 255, 0))
        sh.paste(im, ((i % 2) * W, (i // 2) * H))
    sh.save(out, quality=88)
    print(out, sh.size)
