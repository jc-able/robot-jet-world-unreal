import sys; sys.argv=['x','--noselfx']
exec(open('recheck.py').read().split('# ---------------------------------------------------------------- per clip')[0])
for k in [("FWHEEL_L","UPPERARM_L"),("FWHEEL_R","UPPERARM_R"),("HOOD","UPPERARM_L"),("HOOD","UPPERARM_R"),("SHOULDER_L","UPPERARM_L"),("SHOULDER_R","UPPERARM_R")]:
    a,b=k
    for x,y in ((a,b),(b,a)):
        n=int(REST_IN[(x,y)].sum()); d=float(REST_D[(x,y)].max()*SC*100) if n else 0
        print(f"rest: {y} verts inside {x}: {n} of {len(GV[y])}, deepest {d:.2f} cm")
