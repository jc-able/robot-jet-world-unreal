import sys; sys.argv=['x','--noselfx']
exec(open('recheck.py').read().split('# ---------------------------------------------------------------- per clip')[0])
import json, numpy as np
clip='A_PunchCross_R'; C=json.load(open(f"{P2}/clips/{clip}.json")); d=np.load(f"{P2}/work/jet_{clip}.npz"); nj=len(d['t']); nc=C['keys']; xs=np.arange(nc)/(nc-1)*(nj-1)
UC={s:np.array([PIVC[f'FOOT_{s}'][0],PIVC[f'FOOT_{s}'][1],SOLEC]) for s in 'LR'}; UJ={s:np.array([PIVJ[f'FOOT_{s}'][0],PIVJ[f'FOOT_{s}'][1],SOLEJ]) for s in 'LR'}
for s in 'LR':
    A=[];B=[];P=[];Q=[]
    for i in range(nc):
        fr=C['frames'][i]; M=fk(PIVC,PARC,ORDC,SC,np.array(fr[0]),{g:np.array(fr[1+k]) for k,g in enumerate(ORDC)})
        x=xs[i]; a=int(x); u=x-a; b=min(a+1,nj-1)
        MJ=fk(PIVJ,PARJ,ORDJ,SJ,d['wloc'][a]*(1-u)+d['wloc'][b]*u,{g:slerp(d['q'][a,k],d['q'][b,k],u) for k,g in enumerate(ORDJ)})
        A.append(wpt(M,PIVC,f'FOOT_{s}',UC[s])); B.append(wpt(MJ,PIVJ,f'FOOT_{s}',UJ[s])*SR)
        P.append(wpt(M,PIVC,f'FOOT_{s}',IKFC[s])); Q.append(wpt(MJ,PIVJ,f'FOOT_{s}',IKFJ[s])*SR)
    A,B,P,Q=map(np.array,(A,B,P,Q)); m=np.arange(nc)<=55
    dr=lambda T: np.linalg.norm(T[m][:,:2]-T[m][0,:2],axis=1).max()*100
    print(s,'0-0.458 s: under-ankle drift car %.1f jet x s_r %.1f | sole centroid drift car %.1f jet x s_r %.1f | sole-centroid lever car %.1f cm, jet x s_r %.1f cm'%(dr(A),dr(B),dr(P),dr(Q),np.linalg.norm((IKFC[s]-UC[s])[:2])*SC*100,np.linalg.norm((IKFJ[s]-UJ[s])[:2])*SJ*SR*100))
