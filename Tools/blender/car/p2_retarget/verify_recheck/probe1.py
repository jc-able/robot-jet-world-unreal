import sys; sys.argv=['x','--noselfx']
exec(open('recheck.py').read().split('# ---------------------------------------------------------------- per clip')[0])
import json, numpy as np, math
for clip in ['A_Run','A_PunchCross_R']:
    C=json.load(open(f"{P2}/clips/{clip}.json")); side=json.load(open(f"{RJW}/SourceArt/character/{SRC[clip]}/{clip}.json"))
    d=np.load(f"{P2}/work/jet_{clip}.npz"); nj=len(d['t']); nc=C['keys']; kk=((nc-1)/FPS)/((nj-1)/FPS)
    xs=np.arange(nc)/(nc-1)*(nj-1); tc=np.arange(nc)/FPS; vc=C['carrier_speed']; vj=side['carrier_speed']
    print(clip,'ff car',C['foot_flat'],'jet ff xk',{s:[(round(a*kk,3),round(b*kk,3)) for a,b in side['foot_flat'][s]] for s in 'LR'})
    for i in range(nc):
        fr=C['frames'][i]; MCi=fk(PIVC,PARC,ORDC,SC,np.array(fr[0]),{g:np.array(fr[1+k]) for k,g in enumerate(ORDC)})
        x=xs[i]; a=int(x); u=x-a; b=min(a+1,nj-1)
        MJi=fk(PIVJ,PARJ,ORDJ,SJ,d['wloc'][a]*(1-u)+d['wloc'][b]*u,{g:slerp(d['q'][a,k],d['q'][b,k],u) for k,g in enumerate(ORDJ)})
        row=[]
        for s in 'L':
            c=wpt(MCi,PIVC,f'FOOT_{s}',IKFC[s]); j=wpt(MJi,PIVJ,f'FOOT_{s}',IKFJ[s])*SR
            cw=c[1]-vc*tc[i]; jw=j[1]-vj*xs[i]/FPS*SR
            kn=(MCi[f'SHIN_{s}'][:3,3]-MCi[f'THIGH_{s}'][:3,3]); knj=(MJi[f'SHIN_{s}'][:3,3]-MJi[f'THIGH_{s}'][:3,3])*SR
            low=wpts(MCi,PIVC,f'FOOT_{s}',GV[f'FOOT_{s}'])[:,2].min()
            row.append(f"{s} relY c{c[1]*100:7.1f} j{j[1]*100:7.1f} dXY{np.linalg.norm((c-j)[:2])*100:5.1f} worldY c{cw*100:7.1f} j{jw*100:7.1f} low{low*100:5.1f} knee c({kn[1]*100:6.1f},{kn[2]*100:6.1f}) j({knj[1]*100:6.1f},{knj[2]*100:6.1f})")
        if clip=='A_Run' or i%2==0: print(f"{i:3d} t{tc[i]:.3f} "+' | '.join(row))
