"""Host-side half of verify_maps: split Saved/PyLogs/<tag>.log at the RJC[verify_maps] BEGIN/END markers and list, per map,
every error line and every load/link warning (missing packages, failed loads, MapCheck errors). Also the whole run's errors.
Usage: /opt/homebrew/bin/python3 Tools/ue/content/verify_maps_log.py <tag>   -> Tools/ue/content/_out/verify_maps_log.json"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os, re, sys

R = f"{RJ_ROOT}"
tag = sys.argv[1] if len(sys.argv) > 1 else "uc_verify"
log = open(f"{R}/Saved/PyLogs/{tag}.log", errors="replace").read().splitlines()
ERR = re.compile(r"(\bError\b|: Error:|Fatal|Ensure condition failed|Assertion failed)")
LOADW = re.compile(r"(LogLinker: Warning|Failed to load|Can't find file|missing|LogStreaming: Warning|LogUObjectGlobals: Warning"
                   r"|MapCheck: (Error|Warning)|LogNiagara\w*: (Error|Warning)|LogMaterial\w*: (Error|Warning)"
                   r"|LogPhysics: Warning|LogWorldPartition: (Error|Warning))", re.I)
BENIGN = re.compile(r"(Map check complete: 0 Error\(s\)|Warning/Error Summary|Success - \d+ error|RJC\[verify_maps\]|LogPython: .*RJC|error\(s\))")
out, cur = {"maps": {}, "outside": {"errors": [], "load_warnings": []}}, None
for line in log:
    if "Warning/Error Summary" in line:   # the end-of-run summary repeats earlier lines: stop here
        break
    m = re.search(r"RJC\[verify_maps\] (BEGIN|END) (\S+)", line)
    if m:
        cur = m.group(2).rsplit("/", 1)[-1] if m.group(1) == "BEGIN" else None
        if cur:
            out["maps"].setdefault(cur, {"errors": [], "load_warnings": []})
        continue
    if BENIGN.search(line):
        continue
    bucket = out["maps"][cur] if cur else out["outside"]
    msg = re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", line).strip()
    if ERR.search(line):
        bucket["errors"].append(msg[:400])
    elif LOADW.search(line):
        bucket["load_warnings"].append(msg[:400])
summary = [l for l in log if "Success - " in l or "Failure - " in l]
out["summary_line"] = summary[-1].strip() if summary else None
for b in list(out["maps"].values()) + [out["outside"]]:
    b["n_errors"], b["n_load_warnings"] = len(b["errors"]), len(b["load_warnings"])
    b["errors"], b["load_warnings"] = b["errors"][:60], b["load_warnings"][:60]
json.dump(out, open(f"{R}/Tools/ue/content/_out/verify_maps_log.json", "w"), indent=1)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk.startswith("n_")} for k, v in out["maps"].items()}),
      "outside:", out["outside"]["n_errors"], out["outside"]["n_load_warnings"], "|", out["summary_line"])
