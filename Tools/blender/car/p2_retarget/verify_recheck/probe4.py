import sys; sys.argv=['x','--noselfx']
exec(open('recheck.py').read().split('# ---------------------------------------------------------------- per clip')[0])
import json, numpy as np
clip='A_LandRoll'; C=json.load(open(f"{P2}/clips/{clip}.json")); d=np.load(f"{P2}/work/jet_{clip}.npz"); nj=len(d['t']); nc=C['keys']; xs=np.arange(nc)/(nc-1)*(nj-1)
for i in range(36,66):
    fr=C['frames'][i]; M=fk(PIVC,PARC,ORDC,SC,np.array(fr[0]),{g:np.array(fr[1+k]) for k,g in enumerate(ORDC)})
    x=xs[i]; a=int(x); u=x-a; b=min(a+1,nj-1)
    MJ=fk(PIVJ,PARJ,ORDJ,SJ,d['wloc'][a]*(1-u)+d['wloc'][b]*u,{g:slerp(d['q'][a,k],d['q'][b,k],u) for k,g in enumerate(ORDJ)})
    cl=sorted((wpts(M,PIVC,g,GV[g])[:,2].min()*100,g) for g in ORDC)[:2]
    jl=sorted((wpts(MJ,PIVJ,g,VJ[g])[:,2].min()*100*SR,g) for g in ORDJ)[:2]
    print(f"k{i} t{i/120:.3f} car {cl[0][1]:>10s} {cl[0][0]:6.2f}  {cl[1][1]:>10s} {cl[1][0]:6.2f} | jet {jl[0][1]:>10s} {jl[0][0]:6.2f} {jl[1][1]:>10s} {jl[1][0]:6.2f} | torso z c {M['TORSO'][2,3]*100:6.1f} j {MJ['TORSO'][2,3]*100*SR:6.1f} lift-drop {C['lift_cm'][i]-C['reach_drop_cm'][i]:6.1f}")
