import sys; sys.argv=['x','--noselfx']
exec(open('recheck.py').read().split('# ---------------------------------------------------------------- per clip')[0])
import json, numpy as np
clip='A_LandRoll'; C=json.load(open(f"{P2}/clips/{clip}.json")); d=np.load(f"{P2}/work/jet_{clip}.npz"); nj=len(d['t']); nc=C['keys']; xs=np.arange(nc)/(nc-1)*(nj-1)
rows=[]
for i in range(nc):
    fr=C['frames'][i]; M=fk(PIVC,PARC,ORDC,SC,np.array(fr[0]),{g:np.array(fr[1+k]) for k,g in enumerate(ORDC)})
    x=xs[i]; a=int(x); u=x-a; b=min(a+1,nj-1)
    MJ=fk(PIVJ,PARJ,ORDJ,SJ,d['wloc'][a]*(1-u)+d['wloc'][b]*u,{g:slerp(d['q'][a,k],d['q'][b,k],u) for k,g in enumerate(ORDJ)})
    r=[]
    for MM in (M,MJ):
        for s in 'LR':
            h,k_,an=MM[f'THIGH_{s}'][:3,3],MM[f'SHIN_{s}'][:3,3],MM[f'FOOT_{s}'][:3,3]
            n=np.cross(k_-h,an-k_); r.append((ang(k_-h,an-k_), n/np.linalg.norm(n)))
    rows.append(r)
for s,ci,ji in (('L',0,2),('R',1,3)):
    tc=[ang(rows[i][ci][1],rows[i-1][ci][1]) for i in range(1,nc)]
    tj=[ang(rows[i][ji][1],rows[i-1][ji][1]) for i in range(1,nc)]
    top=sorted(range(len(tc)),key=lambda i:-tc[i])[:6]
    for i in top: print(s,'key',i+1,'car turn %.1f deg (flex %.0f) jet turn %.1f (flex %.0f)'%(tc[i],rows[i+1][ci][0],tj[i],rows[i+1][ji][0]))
