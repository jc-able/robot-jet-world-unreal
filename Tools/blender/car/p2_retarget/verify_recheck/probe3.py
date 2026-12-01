import sys; sys.argv=['x','--noselfx']
exec(open('recheck.py').read().split('# ---------------------------------------------------------------- per clip')[0])
import json, numpy as np
clip=sys.argv_clip if hasattr(sys,'argv_clip') else 'A_LandRoll'
C=json.load(open(f"{P2}/clips/{clip}.json")); d=np.load(f"{P2}/work/jet_{clip}.npz"); nj=len(d['t']); nc=C['keys']
xs=np.arange(nc)/(nc-1)*(nj-1)
K={s:[] for s in 'LR'}; KJ={s:[] for s in 'LR'}; FL={s:[] for s in 'LR'}; FJ={s:[] for s in 'LR'}; FO={s:[] for s in 'LR'}
for i in range(nc):
    fr=C['frames'][i]; M=fk(PIVC,PARC,ORDC,SC,np.array(fr[0]),{g:np.array(fr[1+k]) for k,g in enumerate(ORDC)})
    x=xs[i]; a=int(x); u=x-a; b=min(a+1,nj-1)
    MJ=fk(PIVJ,PARJ,ORDJ,SJ,d['wloc'][a]*(1-u)+d['wloc'][b]*u,{g:slerp(d['q'][a,k],d['q'][b,k],u) for k,g in enumerate(ORDJ)})
    for s in 'LR':
        h,k_,an=M[f'THIGH_{s}'][:3,3],M[f'SHIN_{s}'][:3,3],M[f'FOOT_{s}'][:3,3]
        hj,kj,aj=MJ[f'THIGH_{s}'][:3,3],MJ[f'SHIN_{s}'][:3,3],MJ[f'FOOT_{s}'][:3,3]
        K[s].append(k_-h); KJ[s].append((kj-hj)*SR); FL[s].append(ang(k_-h,an-k_)); FJ[s].append(ang(kj-hj,aj-kj))
        FO[s].append(an-h)
for s in 'LR':
    kc=np.array(K[s])*100; kj=np.array(KJ[s])*100; ac=np.linalg.norm(np.diff(kc,2,axis=0),axis=1); aj=np.linalg.norm(np.diff(kj,2,axis=0),axis=1)
    sc=np.linalg.norm(np.diff(kc,axis=0),axis=1); sj=np.linalg.norm(np.diff(kj,axis=0),axis=1)

    print(clip,s)
    for i in range(1,nc-1):
        if ac[i-1]-max(aj[max(0,i-3):i+2])>3.0:
            lo,hi=max(1,i-3),min(nc-1,i+4)
            print(f" excess at key {i} t{i/120:.3f}: car step "+' '.join(f'{v:5.1f}' for v in sc[lo-1:hi])+' | jet step '+' '.join(f'{v:5.1f}' for v in sj[lo-1:hi])+f' | car 2nd {ac[i-1]:.1f} jet {aj[i-1]:.1f} | flex c {FL[s][i]:.0f} j {FJ[s][i]:.0f}')
