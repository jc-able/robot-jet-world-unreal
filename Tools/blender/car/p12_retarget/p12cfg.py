"""p12cfg.py (lambo_p12) - the one config reader every P12 step uses (pure Python, also imported inside Blender).

A config (config/<version>.json) names the chain round, the game master folder and the output folder. Everything else is
derived here, so a later fold round re-runs the same commands with another config file:
  OUT/inputs/   snapshot of every input (copied, sha256 in SHA256SUMS.txt)     OUT/work/   regenerable (jet extracts, rest, sdf)
  OUT/clips/    the car clips                                                  OUT/checks/ the 2.9 table per clip
  OUT/media/    side-by-sides + contact sheet
Config path: env P12_CONFIG, else config/r8B.json next to this file.
Public copy: "{repo}" in a config value = this repo's root; "~" = your home folder (the chain / film inputs are not in the repo).
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
RJW = f"{RJ_ROOT}"


def load(path=None):
    path = path or os.environ.get("P12_CONFIG") or os.path.join(HERE, "config", "r8B.json")
    def _fix(v):   # public copy: {repo} = the repo root, ~ = the home folder
        if isinstance(v, str):
            return os.path.expanduser(v.replace("{repo}", RJ_ROOT)) if (v.startswith("~") or "{repo}" in v) else v
        if isinstance(v, list):
            return [_fix(x) for x in v]
        if isinstance(v, dict):
            return {k: _fix(x) for k, x in v.items()}
        return v
    C = _fix(json.load(open(path)))
    C["_path"] = os.path.abspath(path)

    def res(s):
        return s.replace("{chain_dir}", C["chain_dir"]).replace("{master_dir}", C["master_dir"])
    for k, v in list(C["inputs"].items()):
        C["inputs"][k] = [res(x) for x in v] if isinstance(v, list) else res(v)
    out = C["out"]
    C["dirs"] = {d: os.path.join(out, d) for d in ("inputs", "work", "clips", "checks", "media")}
    for d in C["dirs"].values():
        os.makedirs(d, exist_ok=True)
    IN = C["dirs"]["inputs"]
    # snapshot file names (what the steps read)
    C["snap"] = {"rig_json": f"{IN}/rig.json", "tris_43": f"{IN}/tris_43.npz", "robot_groups": f"{IN}/robot_groups.npz",
                 "membership": f"{IN}/robot_part_membership.json", "plan_config": f"{IN}/plan_config.json",
                 "poses": f"{IN}/poses.json", "robot_parts_glb": f"{IN}/robot_parts.glb", "master": f"{IN}/master",
                 "jet_sidecars": f"{IN}/jet_sidecars", "jet_sockets": f"{IN}/jet_sockets.json"}
    return C


def jet_clips(C):
    """the non-transform jet clips: {name: 'loco' | 'clips'} (SourceArt/character/{loco,clips}/*.fbx minus the excluded)"""
    root = C["jet"]["clip_root"]; out = {}
    for sub in ("loco", "clips"):
        for f in sorted(os.listdir(os.path.join(root, sub))):
            if f.startswith("A_") and f.endswith(".fbx"):
                n = f[:-4]
                if n not in C["jet"]["exclude"]:
                    out[n] = sub
    return out


def car_cfg(C):
    """H, order, parents, pivots of the car robot from the snapshot of the chain's plan config + rig.json"""
    P = json.load(open(C["snap"]["plan_config"])); R = json.load(open(C["snap"]["rig_json"]))
    return {"H": float(P["car"]["H_m"]), "order": list(P["groups"]["order"]), "parent": dict(R["parent"]),
            "pivots": {g: list(map(float, v)) for g, v in R["pivots"].items()}}
