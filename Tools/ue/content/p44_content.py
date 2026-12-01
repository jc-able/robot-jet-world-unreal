"""P44 ue_content in ONE editor session (one lock wait instead of five). Run AFTER the fx copy and the enemy-start pick:
    Tools/memgate_opt.sh run --need 4 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
        --python Tools/ue/content/enemy_starts_bl.py                      (-> _out/enemy_starts.json)
    python3 Tools/ue/ue_lock.py --wait 3600 rsync -a --exclude NS_Probe.uasset ~/RobotJetWorld_fx/Content/RobotJet/FX/ Content/RobotJet/FX/
    Tools/ue/run_py.sh Tools/ue/content/p44_content.py p44c
Parts (env RJ_P44_PARTS, comma list, default all): fx (import_fx.py: load/compile/resave the copied FX), audio
(import_audio.py), char (import_character.py with RJ_STEPS=mat,props,sockets,clips,data and RJ_CLIPS=changed unless set),
config (make_config.py), starts (place_enemy_starts.py). Each part writes its own _out/<script>.json; this driver writes
_out/p44_content.json with each part's ok / error count / seconds."""
import os, sys, json, time, runpy, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import unreal
import rjlib

PARTS = [p.strip() for p in os.environ.get("RJ_P44_PARTS", "fx,audio,char,config,starts").split(",") if p.strip()]
SCRIPTS = {"fx": "import_fx.py", "audio": "import_audio.py", "char": "import_character.py", "config": "make_config.py",
           "starts": "place_enemy_starts.py"}
os.environ.setdefault("RJ_STEPS", "mat,props,sockets,clips,data")
os.environ.setdefault("RJ_CLIPS", "changed")
out = {"parts": {}, "started": time.strftime("%H:%M:%S"), "env": {k: os.environ.get(k) for k in ("RJ_STEPS", "RJ_CLIPS")}}
for part in PARTS:
    t0 = time.time()
    s = SCRIPTS[part]
    rep = f"{rjlib.OUT}/{s[:-3]}.json"
    try:
        unreal.log_warning(f"RJC[p44_content] part {part} ({s})")
        runpy.run_path(f"{HERE}/{s}", run_name="__main__")
        d = json.load(open(rep))
        out["parts"][part] = {"ok": d.get("ok"), "errors": len(d.get("errors", [])), "seconds": round(time.time() - t0, 1)}
    except Exception as ex:
        out["parts"][part] = {"ok": False, "exception": str(ex), "tb": traceback.format_exc()[-1500:],
                              "seconds": round(time.time() - t0, 1)}
    unreal.log_warning(f"RJC[p44_content] part {part}: {out['parts'][part]}")
out["finished"] = time.strftime("%H:%M:%S")
with open(f"{rjlib.OUT}/p44_content.json", "w") as f:
    json.dump(out, f, indent=1)
unreal.log_warning(f"RJC[p44_content] DONE {json.dumps(out['parts'])}")
