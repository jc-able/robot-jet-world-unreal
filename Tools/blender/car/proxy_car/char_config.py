"""char_config.py - the character config of the configurable export tools (pure Python, no bpy; also used by rules_check).

Which character: the env var RJ_CHAR_CONFIG = path of a JSON file (absolute, or relative to this folder's configs/).
Unset = configs/jet.json (the Robot Jet World robot / fighter jet, exact values of the game's own tools).

Safety: the output folder (`paths.out`) may not lie inside the repo root unless RJ_ALLOW_GAME_OUT=1, so a copy of these
tools can never overwrite the game's committed SourceArt by accident.

Schema: see RESULTS.md in this folder ("Config schema") and configs/jet.json for a full example."""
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
_CACHE = {}


def _expand(p):
    """public copy: "{repo}" = the repo root, "~" = the home folder"""
    return os.path.abspath(os.path.expanduser(p.replace("{repo}", RJ_ROOT))) if isinstance(p, str) else p


def config_path():
    p = os.environ.get("RJ_CHAR_CONFIG", "jet.json")
    if not os.path.isabs(os.path.expanduser(p)) and not os.path.exists(p):
        p = os.path.join(HERE, "configs", p)
    return _expand(p)


def load(path=None):
    path = _expand(path) if path else config_path()
    if path in _CACHE:
        return _CACHE[path]
    with open(path) as fh:
        cfg = json.load(fh)
    cfg["_path"] = path
    P = cfg["paths"]
    for k in list(P):
        P[k] = _expand(P[k])
    game = _expand(f"{RJ_ROOT}")
    if os.environ.get("RJ_ALLOW_GAME_OUT") != "1":
        for k in ("out", "run_dir"):
            if P.get(k) and (P[k] + "/").startswith(game + "/"):
                raise SystemExit(f"char_config: paths.{k} = {P[k]} is inside the game ({game}); "
                                 "set RJ_ALLOW_GAME_OUT=1 to allow it")
    # derived lookups
    cfg["stage_ids"] = [s["id"] for s in cfg["stages"]]
    cfg["stage_mesh"] = {s["id"]: s["mesh"] for s in cfg["stages"]}
    cfg.setdefault("nose", None)
    cfg.setdefault("sockets", [])
    _CACHE[path] = cfg
    return cfg


def out_dirs(cfg):
    """Create and return the output folders: (out, clips, verify, verify/_data, textures, run_dir)."""
    P = cfg["paths"]
    out = P["out"]
    d = {"out": out, "clips": os.path.join(out, "clips"), "verify": os.path.join(out, "verify"),
         "vdata": os.path.join(out, "verify", "_data"), "tex": os.path.join(out, "textures"),
         "run": P.get("run_dir") or os.path.join(out, "_run")}
    for v in d.values():
        os.makedirs(v, exist_ok=True)
    return d
