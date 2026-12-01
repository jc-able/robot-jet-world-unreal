import sys
from PIL import Image, ImageDraw
fr = list(range(136, 148)); x0, y0, x1, y1 = 427, 160, 854, 420
W, H = x1 - x0, y1 - y0
out = Image.new('RGB', (W * 4, H * 3), 'white'); d = ImageDraw.Draw(out)
for i, f in enumerate(fr):
    im = Image.open(f'ref/fr/f{f:03d}.png').convert('RGB').crop((x0, y0, x1, y1))
    dd = ImageDraw.Draw(im)
    dd.line([(0, 319 - y0), (W, 319 - y0)], fill=(255, 0, 0), width=1)   # front tyre bottom at f141 (319 px)
    dd.text((6, 4), f'f{f}', fill=(255, 0, 0))
    out.paste(im, ((i % 4) * W, (i // 4) * H))
out.save('img/ref_f136_f147.png'); print(out.size)
