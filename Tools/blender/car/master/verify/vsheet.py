"""checker scratch: contact sheet from an mp4 (frames f0..f1 step s, labelled with the video frame index and time)
python3 vsheet.py <mp4> <out.jpg> <f0> <f1> <step> <cols> [crop=x,y,w,h]"""
import sys, os, subprocess, shutil, glob
from PIL import Image, ImageDraw
mp4, out, f0, f1, st, cols = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
crop = None
for a in sys.argv[7:]:
    if a.startswith('crop='):
        crop = tuple(int(x) for x in a[5:].split(','))
tmp = out + '_fr'; os.makedirs(tmp, exist_ok=True)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mp4, os.path.join(tmp, '%04d.png')], check=True)
fps = float(eval(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=r_frame_rate', '-of',
                                 'csv=p=0', mp4], capture_output=True, text=True).stdout.strip()))
fs = sorted(glob.glob(os.path.join(tmp, '*.png')))
sel = list(range(f0, min(f1, len(fs) - 1) + 1, st))
ims = []
for i in sel:
    im = Image.open(fs[i])
    if crop:
        im = im.crop((crop[0], crop[1], crop[0] + crop[2], crop[1] + crop[3]))
    ims.append(im)
TW = min(1600 // cols, ims[0].width); TH = int(ims[0].height * TW / ims[0].width)
rows = (len(ims) + cols - 1) // cols
W = Image.new('RGB', (cols * TW, rows * TH), (30, 30, 30)); d = ImageDraw.Draw(W)
for n, (i, im) in enumerate(zip(sel, ims)):
    x, y = (n % cols) * TW, (n // cols) * TH
    W.paste(im.resize((TW, TH)), (x, y)); d.text((x + 3, y + 3), f'#{i} {i / fps:.3f}s', fill=(255, 255, 0))
W.save(out, quality=88)
shutil.rmtree(tmp)
print('WROTE', out, W.size, 'fps', fps, 'frames', len(fs))
