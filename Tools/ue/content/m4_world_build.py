"""m4_world: one editor session (one lock hold) for the m4 world content:
  build_world.py   RJ_STEPS=lmat            M_Landscape (rock anti-tiling, forest floor from _gen/forest_mask.png)
  build_city.py    RJ_STEPS=facade          M_Facade (far LOD: floor bands + window-group variation)
  build_forest.py  RJ_STEPS=collider,place,check   forest (forest_gen.py) + RJ_Trunk trunk colliders
  build_world_extras.py RJ_STEPS=place,fog,check   rocks (re-scattered), PlayerStarts (new Forest start), horizon fog
Prepare first (outside Unreal): prep_world.py -> test_starts.py -> rocks.py -> forest_gen.py -> test_starts.py
Run: Tools/ue/run_py.sh Tools/ue/content/m4_world_build.py <tag>   (env RJ_M4_PARTS=world,city,forest,extras)"""
import os, runpy, sys, time
import unreal

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
PARTS = [p.strip() for p in os.environ.get("RJ_M4_PARTS", "world,city,forest,extras").split(",") if p.strip()]
PLAN = [("world", "build_world.py", {"RJ_STEPS": "lmat", "RJ_REPORT": "build_world_m4lmat"}),
        ("city", "build_city.py", {"RJ_STEPS": "facade", "RJ_REPORT": "build_city_m4facade"}),
        ("forest", "build_forest.py", {"RJ_STEPS": "collider,place,check"}),
        ("extras", "build_world_extras.py", {"RJ_STEPS": "place,fog,check"})]
for part, name, env in PLAN:
    if part not in PARTS:
        continue
    os.environ.pop("RJ_REPORT", None)
    for k, v in env.items():
        os.environ[k] = v
    t0 = time.time()
    unreal.log_warning(f"RJC[m4_world_build] start {name} {env}")
    try:
        runpy.run_path(os.path.join(D, name), run_name="__main__")
    except Exception as ex:
        unreal.log_error(f"RJC[m4_world_build] {name} raised {ex}")
    unreal.log_warning(f"RJC[m4_world_build] done {name} {time.time() - t0:.1f} s")
