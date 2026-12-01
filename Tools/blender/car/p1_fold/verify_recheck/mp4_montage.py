import sys
from PIL import Image, ImageDraw
js = [int(x) for x in sys.argv[2].split(',')]; t0 = 1.5833333333333335; fs = 0.41666666666666663
ims = [Image.open(f'mp4fr/j{j:02d}.png').convert('RGB') for j in js]; W, H = ims[0].size
cols = 3; rows = (len(js) + cols - 1) // cols
out = Image.new('RGB', (W * cols, H * rows), 'white')
for i, (j, im) in enumerate(zip(js, ims)):
    d = ImageDraw.Draw(im); ct = j / 24 - t0; d.rectangle([0, H - 30, 420, H], fill='white'); d.text((6, H - 26), f'mp4 j{j} clip_t {ct:.3f} shot {(ct - fs) * 24:.1f}', fill=(200, 0, 0))
    out.paste(im, ((i % cols) * W, (i // cols) * H))
out.save(sys.argv[1]); print(out.size)
