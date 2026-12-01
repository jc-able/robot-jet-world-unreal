"""P1: measure the front and rear tyre contact frames on fold_a_ground.mp4 (side panel).
Tyres = dark (max RGB < 75), roughly round blobs inside the side mask; contact = the tyre's lowest pixel
is within TOL px of the silhouette's support line (the lowest pixel of the other tyre / of the whole silhouette)."""
import numpy as np, json, sys
from PIL import Image
REF = sys.argv[1]; MASKS = sys.argv[2]; OUT = sys.argv[3]
S = np.load(MASKS)['side']

def components(b):
    lab = -np.ones(b.shape, int); comps = []
    ys, xs = np.nonzero(b)
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0] >= 0: continue
        k = len(comps); st = [(y0, x0)]; lab[y0, x0] = k; pts = []
        while st:
            y, x = st.pop(); pts.append((y, x))
            for dy, dx in ((1,0),(-1,0),(0,1),(0,-1)):
                yy, xx = y+dy, x+dx
                if 0 <= yy < b.shape[0] and 0 <= xx < b.shape[1] and b[yy, xx] and lab[yy, xx] < 0:
                    lab[yy, xx] = k; st.append((yy, xx))
        comps.append(np.array(pts))
    return comps

res = {}
for f in range(110, 194):
    a = np.asarray(Image.open(f'{REF}/f_{f:03d}.png').convert('RGB')).astype(int)
    m = S[f-1]
    dark = (a.max(2) < 75) & m
    # 1-px erosion against specks
    er = dark.copy(); er[1:-1,1:-1] = dark[1:-1,1:-1] & dark[:-2,1:-1] & dark[2:,1:-1] & dark[1:-1,:-2] & dark[1:-1,2:]
    blobs = []
    for p in components(er):
        if len(p) < 200: continue
        h = p[:,0].max()-p[:,0].min()+1; w = p[:,1].max()-p[:,1].min()+1
        if h < 22 or not (0.45 < w/h < 1.7): continue
        blobs.append(dict(x=float(p[:,1].mean()), yc=float(p[:,0].mean()), ybot=int(p[:,0].max())+1, w=int(w), h=int(h), n=int(len(p)), fill=round(len(p)/(w*h),2)))
    blobs.sort(key=lambda c: c['x'])
    silbot = int(np.nonzero(m.any(1))[0].max())
    res[f] = dict(blobs=blobs, silbot=silbot)
json.dump(res, open(OUT, 'w'), indent=0)
for f, r in res.items():
    print(f, 'silbot', r['silbot'], [(round(b['x']), b['ybot'], b['w'], b['h'], b['fill']) for b in r['blobs']])
