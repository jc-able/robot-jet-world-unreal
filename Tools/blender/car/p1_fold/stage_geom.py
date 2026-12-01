"""Per-stage, per-group vertex sets for the 'nothing underground' checks (review p1 problem 4).

Stage meshes (chain_copy/blockout/chain/fitdata/tris_<s>.npz, chain frame) are labelled part -> group by
chain_copy/blockout/chain/labels_<s>.json (stage 43: rig.json via fold_core.Rig). A stage vertex v of group g follows
its group bone exactly as chain_mw does in the game master: world(t) = M_g(t) @ inv(W_s[g]) @ v.
Only the lowest point under any rotation matters, so each set keeps the vertices that are extreme along 2000
directions (a hull superset; error < 2 mm at 1 m). Output: chain_copy/derived/stage_hulls.npz (small, committed).
Usage: python3 stage_geom.py
"""
import sys, os, json
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import fold_core as fc

def fib_dirs(n=2000):
    i = np.arange(n) + 0.5; phi = np.arccos(1 - 2 * i / n); th = np.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], 1)

def extreme(V, D):
    if len(V) <= 64: return V
    return V[np.unique(np.argmax(V @ D.T, axis=0))]

def build(rig):
    D = fib_dirs(); out = {}
    for g in rig.order: out[f'43|{g}'] = extreme(rig.verts[g], D)
    for s in ('41', '42', '34', '32'):
        tr = np.load(os.path.join(fc.CC, f'blockout/chain/fitdata/tris_{s}.npz'))
        lab = json.load(open(os.path.join(fc.CC, f'blockout/chain/labels_{s}.json')))
        V, F, fp, names = tr['V'] * rig.S, tr['F'], tr['face_part'], [str(n) for n in tr['part_names']]
        grp = np.array([lab.get(n, {}).get('group', '') for n in names])
        for g in rig.order:
            pids = np.where(grp == g)[0]
            if len(pids) == 0: continue
            vi = np.unique(F[np.isin(fp, pids)].ravel())
            out[f'{s}|{g}'] = extreme(V[vi], D)
    return out

class StageGeom:
    """lowest world z of the stage-s mesh (or one group of it) under the world matrices M"""
    def __init__(self, rig, path=None):
        path = path or os.path.join(fc.CC, 'derived/stage_hulls.npz')
        d = np.load(path); self.rig = rig; self.sets = {}
        for k in d.files:
            s, g = k.split('|'); Winv = np.linalg.inv(rig.stageW[s][g]) if s != '43' else None
            self.sets.setdefault(s, {})[g] = (d[k], Winv)
    def group_lowest(self, M, s):
        """{group: lowest z} for stage s; robot stage 43 uses rest vertices (M = rest -> world)"""
        res = {}
        for g, (V, Winv) in self.sets[s].items():
            A = M[g] if Winv is None else M[g] @ Winv
            res[g] = float((V @ A[:3, :3].T + A[:3, 3])[:, 2].min())
        return res

if __name__ == '__main__':
    rig = fc.Rig(); out = build(rig)
    os.makedirs(os.path.join(fc.CC, 'derived'), exist_ok=True)
    np.savez_compressed(os.path.join(fc.CC, 'derived/stage_hulls.npz'), **{k: v.astype(np.float32) for k, v in out.items()})
    sg = StageGeom(rig)
    print('sets', len(out), 'verts', sum(len(v) for v in out.values()))
    for s in ('43', '41', '42', '34', '32'):
        L = fc.key_locals(rig) if s == '43' else fc.stage_locals(rig, s)
        M = fc.place(rig, L, np.zeros(3)); lo = sg.group_lowest(M, s)
        ty = min(rig.tyre(M, w)[2] for w in rig.wheel)
        print(s, 'groups', len(lo), 'lowest rel c', round(min(lo.values()), 3), min(lo, key=lo.get), 'proxy tyre', round(ty, 3))
