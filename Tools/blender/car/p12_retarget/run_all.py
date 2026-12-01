#!/usr/bin/env python3
"""run_all.py (lambo_p12) - the whole P12 retarget for one config, one command per step (each step also runs on its own).

  P12_CONFIG=config/r8B.json run_all.py [steps] [-j N] [-- A_Idle ...]
  steps (default all, in this order): snapshot extract rest sdf junctions retarget selfx report media
Every Blender step runs -b --factory-startup under the RAM gate; the retarget runs in waves so a clip whose end (or start) ramps
to another clip's key 0 runs after that clip (config "junctions" / "junctions_start"). Logs: _run/<step>_<clip>.log.
A later fold round: copy config/r8B.json to config/<new>.json (chain_dir, master_dir, out, version), then
  P12_CONFIG=config/<new>.json run_all.py
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p12cfg

C = p12cfg.load()
os.environ["P12_CONFIG"] = C["_path"]
args = sys.argv[1:]
only = args[args.index("--") + 1:] if "--" in args else None
if "--" in args:
    args = args[:args.index("--")]
NJ = int(args[args.index("-j") + 1]) if "-j" in args else 3
STEPS = [a for a in args if not a.startswith("-") and not a.isdigit()] or \
    ["snapshot", "extract", "rest", "sdf", "junctions", "retarget", "selfx", "report", "media"]
PY = "/opt/homebrew/bin/python3"
GATE = ["/bin/bash", f"{RJ_ROOT}/Tools/memgate_opt.sh", "run", "--need"]
BL = ["/Applications/Blender.app/Contents/MacOS/Blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python"]   # clips: a script error is a failed step
LOG = os.path.join(HERE, "_run"); os.makedirs(LOG, exist_ok=True)
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def run(tag, cmd):
    t = time.time()
    with open(os.path.join(LOG, tag + ".log"), "w") as f:
        r = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=ENV, cwd=HERE)
    print(f"STEP {tag} rc {r.returncode} {time.time() - t:.0f} s", flush=True)
    if r.returncode != 0:
        print(open(os.path.join(LOG, tag + ".log")).read()[-1500:])
    return r.returncode


clips = only or list(p12cfg.jet_clips(C))
J = dict(C.get("junctions", {})); JS = dict(C.get("junctions_start", {}))


def waves(cl):
    """clips whose junction target is in this run go after that target"""
    dep = {c: {x.partition("@")[0] for x in (J.get(c), JS.get(c)) if x} for c in cl}       # "A_Run@0.5" = A_Run at a phase
    dep = {c: {x for x in v if x in cl and x != c} for c, v in dep.items()}
    out, done = [], set()
    while len(done) < len(cl):
        w = [c for c in cl if c not in done and dep[c] <= done]
        if not w:
            raise SystemExit(f"junction cycle in {sorted(set(cl) - done)}")
        out.append(w); done |= set(w)
    return out


for st in STEPS:
    if st == "snapshot":
        run("snapshot", [PY, "snapshot_inputs.py"]) == 0 or sys.exit(1)
    elif st == "extract":
        run("extract", GATE + ["4", "--"] + BL + ["jet_extract.py", "--"] + clips) == 0 or sys.exit(1)
    elif st == "rest":
        run("rest", GATE + ["3", "--"] + BL + ["car_rest.py"]) == 0 or sys.exit(1)
    elif st == "sdf":
        run("sdf", GATE + ["4", "--"] + BL + ["sdf_build.py"]) == 0 or sys.exit(1)
    elif st == "junctions":
        run("jet_junctions", [PY, "jet_junctions.py"]) == 0 or sys.exit(1)
    elif st == "retarget":
        for wi, w in enumerate(waves(clips)):
            # split the wave into NJ Blender processes (long clips spread first)
            keys = {c: json.load(open(os.path.join(C["snap"]["jet_sidecars"], c + ".json")))["keys"] for c in w}
            buckets = [[] for _ in range(min(NJ, len(w)))]; load = [0] * len(buckets)
            for c in sorted(w, key=lambda c: -keys[c]):
                b = load.index(min(load)); buckets[b].append(c); load[b] += keys[c]
            with ThreadPoolExecutor(len(buckets)) as ex:
                rcs = list(ex.map(lambda ib: run(f"retarget_w{wi}_{ib[0]}", GATE + ["4", "--"] + BL + ["retarget_groups.py", "--"] + ib[1]),
                                  enumerate(buckets)))
            if any(rcs):
                sys.exit(1)
    elif st == "selfx":
        with ThreadPoolExecutor(NJ + 1) as ex:
            rcs = list(ex.map(lambda c: run(f"selfx_{c}", GATE + ["1", "--", PY, "selfx_check.py", c]), clips))
        if any(rcs):
            sys.exit(1)
    elif st == "report":
        run("report", [PY, "p12_report.py"]) == 0 or sys.exit(1)
    elif st == "media":
        run("media", [PY, "make_media.py", "-j", str(NJ), "--"] + clips) == 0 or sys.exit(1)
print("RUN_ALL_DONE", C["version"], STEPS)
