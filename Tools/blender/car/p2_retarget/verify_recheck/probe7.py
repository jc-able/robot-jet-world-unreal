import sys; sys.argv=['x','--noselfx']
exec(open('recheck.py').read().split('# ---------------------------------------------------------------- per clip')[0])
import json, numpy as np
for clip in ['A_Run','A_LandRoll','A_PunchCross_R','A_Walk']:
    C=json.load(open(f"{P2}/clips/{clip}.json")); d=np.load(f"{P2}/work/jet_{clip}.npz"); nj=len(d['t']); nc=C['keys']; xs=np.arange(nc)/(nc-1)*(nj-1)
    UC={s:np.array([PIVC[f'FOOT_{s}'][0],PIVC[f'FOOT_{s}'][1],SOLEC]) for s in 'LR'}; UJ={s:np.array([PIVJ[f'FOOT_{s}'][0],PIVJ[f'FOOT_{s}'][1],SOLEJ]) for s in 'LR'}
    tr={s:[] for s in 'LR'}; trj={s:[] for s in 'LR'}
    for i in range(nc):
        fr=C['frames'][i]; M=fk(PIVC,PARC,ORDC,SC,np.array(fr[0]),{g:np.array(fr[1+k]) for k,g in enumerate(ORDC)})
        x=xs[i]; a=int(x); u=x-a; b=min(a+1,nj-1)
        MJ=fk(PIVJ,PARJ,ORDJ,SJ,d['wloc'][a]*(1-u)+d['wloc'][b]*u,{g:slerp(d['q'][a,k],d['q'][b,k],u) for k,g in enumerate(ORDJ)})
        for s in 'LR':
            tr[s].append(wpt(M,PIVC,f'FOOT_{s}',UC[s])); trj[s].append(wpt(MJ,PIVJ,f'FOOT_{s}',UJ[s])*SR)
    for s in 'LR':
        c=np.array(tr[s]); j=np.array(trj[s]); off=c-j
        for a_,b_ in C['foot_flat'][s]:
            i1=int(round(b_*120)); w=slice(i1, min(nc, i1+14))
            vc=np.diff(c[w,1]); vj=np.diff(j[w,1])
            rev=[k for k in range(len(vc)) if vc[k]*vj[k]<0 and abs(vc[k])>0.5e-2]
            # reversal distance: travel against the jet's direction
            back=float(np.sum(np.abs(vc[rev]))*100) if rev else 0.0
            print(f"{clip} {s} lock end t{b_:.3f} key {i1}: under-ankle offset car-jet at lock end {np.linalg.norm(off[i1,:2])*100:5.1f} cm, 8 keys later {np.linalg.norm(off[min(nc-1,i1+8),:2])*100:5.1f} cm; keys moving against the jet's direction {len(rev)}, distance {back:4.1f} cm; car |v| max {np.abs(vc).max()*100:4.1f} cm/key vs jet {np.abs(vj).max()*100:4.1f}")
