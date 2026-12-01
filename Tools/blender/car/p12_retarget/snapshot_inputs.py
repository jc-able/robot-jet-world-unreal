#!/usr/bin/env python3
"""snapshot_inputs.py (lambo_p12) - step 0: copy every input of this round into OUT/inputs (sha256 in SHA256SUMS.txt) and
say what changed against P2's chain_copy (Saturday). Read-only on the chain, the master and the jet.

  P12_CONFIG=config/r8B.json snapshot_inputs.py            # refuses to overwrite a snapshot whose hashes differ (--force)
  snapshot_inputs.py --check                                # re-hash the snapshot (exit 1 on a mismatch)
Writes OUT/inputs/{rig.json, tris_43.npz, robot_groups.npz, robot_part_membership.json, plan_config.json, poses.json,
robot_parts.glb, master/*, jet_sidecars/*.json, jet_sockets.json, SHA256SUMS.txt, jet_fbx.sha256, inputs_report.json}.
"""
import hashlib, json, os, shutil, sys
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p12cfg

C = p12cfg.load()
IN = C["dirs"]["inputs"]; S = C["snap"]
args = sys.argv[1:]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def check():
    bad = []
    for ln in open(os.path.join(IN, "SHA256SUMS.txt")):
        h, rel = ln.strip().split("  ", 1)
        if sha(os.path.join(IN, rel)) != h:
            bad.append(rel)
    print("SNAPSHOT_CHECK", "OK" if not bad else f"MISMATCH {bad}")
    return not bad


if "--check" in args:
    sys.exit(0 if check() else 1)

pairs = [(C["inputs"][k], S[k]) for k in ("rig_json", "tris_43", "robot_groups", "membership", "plan_config", "poses",
                                          "robot_parts_glb")]
os.makedirs(S["master"], exist_ok=True); os.makedirs(S["jet_sidecars"], exist_ok=True)
for src in C["inputs"]["master_clips"]:
    pairs.append((src, os.path.join(S["master"], os.path.basename(src))))
clips = p12cfg.jet_clips(C)
for n, sub in clips.items():
    pairs.append((os.path.join(C["jet"]["clip_root"], sub, n + ".json"), os.path.join(S["jet_sidecars"], n + ".json")))
pairs.append((C["jet"]["sockets"], S["jet_sockets"]))
sums = os.path.join(IN, "SHA256SUMS.txt")
if os.path.exists(sums) and "--force" not in args:
    old = dict(reversed(l.strip().split("  ", 1)) for l in open(sums))
    diff = [os.path.relpath(d, IN) for s_, d in pairs if old.get(os.path.relpath(d, IN)) not in (None, sha(s_))]
    if diff:
        print("SNAPSHOT_EXISTS and the sources changed since:", diff, "(new round? use a new config version, or --force)")
        sys.exit(2)
lines = []
for s_, d in pairs:
    shutil.copy2(s_, d)
    lines.append(f"{sha(d)}  {os.path.relpath(d, IN)}")
open(sums, "w").write("\n".join(lines) + "\n")
# the jet FBX are large (394 MB) and owned by the jet: hashed, not copied (the extract in work/ is the frozen data)
fl = [f"{sha(os.path.join(C['jet']['clip_root'], sub, n + '.fbx'))}  {sub}/{n}.fbx" for n, sub in clips.items()]
open(os.path.join(IN, "jet_fbx.sha256"), "w").write("\n".join(fl) + "\n")

# ------------------------------------------------------------------ what changed against P2's chain_copy (Saturday)
CC = C["p2_chain_copy"]
p2 = {"rig_json": f"{CC}/blockout/chain/fitdata/rig.json", "tris_43": f"{CC}/blockout/chain/fitdata/tris_43.npz",
      "robot_groups": f"{CC}/blockout/chain/fitdata/robot_groups.npz", "membership": f"{CC}/blockout/robot_part_membership.json",
      "plan_config": f"{CC}/configs/car.json", "poses": f"{CC}/blockout/chain/poses.json", "robot_parts_glb": f"{CC}/robot_parts.glb"}
rep = {"config": C["_path"], "version": C["version"], "chain_dir": C["chain_dir"], "master_dir": C["master_dir"],
       "jet_clips": clips, "n_jet_clips": len(clips), "vs_p2_chain_copy": {}}
for k, p in p2.items():
    a, b = sha(S[k]), sha(p) if os.path.exists(p) else None
    rep["vs_p2_chain_copy"][k] = {"same_bytes": a == b, "sha_now": a[:12], "sha_p2": b[:12] if b else None}
R_now, R_p2 = json.load(open(S["rig_json"])), json.load(open(p2["rig_json"]))
pv = max(abs(a - b) for g in R_now["pivots"] for a, b in zip(R_now["pivots"][g], R_p2["pivots"][g]))
P_now, P_p2 = json.load(open(S["plan_config"])), json.load(open(p2["plan_config"]))
M_now, M_p2 = json.load(open(S["membership"])), json.load(open(p2["membership"]))
rules = {r["group"]: sorted(r["names"]) for r in P_now["grouping"]["rules"]} if "rules" in P_now.get("grouping", {}) else {}
po_now, po_p2 = json.load(open(S["poses"])), json.load(open(p2["poses"]))
W43 = po_now.get("43", {}).get("W", {})
ident = max(float(np.abs(np.array(m) - np.eye(4)).max()) for m in W43.values()) if W43 else None
rep["robot_rest"] = {
    "pivot_max_diff_chain_units": pv, "parents_same": R_now["parent"] == R_p2["parent"],
    "plan_pivots_same_as_p2_car_json": P_now["pivots"] == P_p2["pivots"], "groups_same": P_now["groups"] == P_p2["groups"],
    "H_m": P_now["car"]["H_m"], "H_m_p2": P_p2["car"]["H_m"],
    "membership_same": M_now == M_p2,
    "plan_grouping_rules_match_membership": (all(sorted(M_now.get(g, [])) == v for g, v in rules.items()) if rules else None),
    "poses_43_W_max_dev_from_identity": ident,
    "poses_43_same_as_p2": po_now.get("43") == po_p2.get("43"),
    "poses_top_keys_now": sorted(po_now), "poses_top_keys_p2": sorted(po_p2)}
src = json.load(open(os.path.join(S["master"], "chain_src.json")))
# the master clips' group order (the chain dump's), needed to read their npz Gt / Gq
cn = os.path.join(C["master_dir"], "work", "chain.npz")
if os.path.exists(cn):
    json.dump([str(x) for x in np.load(cn, allow_pickle=True)["gnames"]], open(os.path.join(S["master"], "gnames.json"), "w"))
rep["master_chain_lab"] = src
json.dump(rep, open(os.path.join(IN, "inputs_report.json"), "w"), indent=1)
print("SNAPSHOT", len(lines), "files +", len(fl), "jet fbx hashed;", json.dumps(rep["robot_rest"]))
print(json.dumps(rep["vs_p2_chain_copy"]))
