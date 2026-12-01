"""m2_world: rebuild L_World in ONE editor session (one lock hold, so no other agent's run sees a half-built map):
build_world.py (landscape, water, sky, Roof start) -> build_city.py (city + forest) -> build_world_extras.py (horizon, rocks,
test starts). Each writes its own report in _out/. Prepare first (outside Unreal):
  make_terrain.py -> prep_world.py -> far_terrain.py -> test_starts.py -> rocks.py
Run: Tools/ue/run_py.sh Tools/ue/content/rebuild_world_all.py <tag>"""
import os, runpy, sys, time
import unreal

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
for name in ("build_world.py", "build_city.py", "build_world_extras.py"):
    t0 = time.time()
    unreal.log_warning(f"RJC[rebuild_world_all] start {name}")
    try:
        runpy.run_path(os.path.join(D, name), run_name="__main__")
    except Exception as ex:      # each script reports its own errors; keep going so the map is never left half built
        unreal.log_error(f"RJC[rebuild_world_all] {name} raised {ex}")
    unreal.log_warning(f"RJC[rebuild_world_all] done {name} {time.time() - t0:.1f} s")
