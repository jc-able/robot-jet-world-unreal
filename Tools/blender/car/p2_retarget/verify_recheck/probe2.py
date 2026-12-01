import sys; sys.argv=['x','--noselfx']
exec(open('recheck.py').read().split('# ---------------------------------------------------------------- per clip')[0])
import json, numpy as np
VCF={g: REST['car__'+g] for g in ORDC}
for clip in ['A_LandRoll','A_Run','A_Walk']:
    C=json.load(open(f"{P2}/clips/{clip}.json")); nc=C['keys']
    lo_t, lo_r = [], []
    for i in range(nc):
        fr=C['frames'][i]; M=fk(PIVC,PARC,ORDC,SC,np.array(fr[0]),{g:np.array(fr[1+k]) for k,g in enumerate(ORDC)})
        a=min((wpts(M,PIVC,g,GV[g])[:,2].min(),g) for g in ORDC); b=min((wpts(M,PIVC,g,VCF[g])[:,2].min(),g) for g in ORDC)
        lo_t.append(a); lo_r.append(b)
    it=int(np.argmin([x[0] for x in lo_t])); ir=int(np.argmin([x[0] for x in lo_r]))
    print(clip,'tris_43 lowest %.2f cm %s key %d | rest.npz full lowest %.2f cm %s key %d'%(lo_t[it][0]*100,lo_t[it][1],it,lo_r[ir][0]*100,lo_r[ir][1],ir))
    print('  keys below -1cm (rest.npz):',[ (i,round(x[0]*100,2),x[1]) for i,x in enumerate(lo_r) if x[0]<-0.01][:12])
