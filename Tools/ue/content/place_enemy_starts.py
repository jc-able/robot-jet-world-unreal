"""P44 (SPEC v3 7.4 / 11.5): enemy spawn points on /Game/RobotJet/Maps/L_World. PlayerStarts tagged EnemyAir (2, over the
city), EnemyRoof (2, flat building roofs), EnemyStreet (2, open street spots), read by ARJEnemyDirector::PickSpawn.
L_Test keeps the director's auto layout (SPEC 7.4: "L_Test gets an auto layout"), so it is not touched.
The points come from Tools/ue/content/_out/enemy_starts.json, picked offline by enemy_starts_bl.py (headless Blender BVH rays on
the city export): in a fresh -run=pythonscript session the editor's line traces only see the landscape (the city's Nanite
static meshes have no physics state; _out/probe_spawn_trace.json), so traces here would pick bad spots.
Re-runnable: every start it places carries the actor tag RJEnemyStart and is removed first. Not spatially loaded (World
Partition would stream far starts out; the director iterates the loaded PlayerStarts).
Run: Tools/ue/run_py.sh Tools/ue/content/place_enemy_starts.py <tag>  -> _out/place_enemy_starts.json"""
import sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib
from rjlib import setp

E = unreal
REP = rjlib.Report("place_enemy_starts")
MAP = "/Game/RobotJet/Maps/L_World"
TAG = "RJEnemyStart"
SPAWN = (0.0, -1000.0)                     # m, the tower roof (terrain.json spawn)
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_out", "enemy_starts.json")
EAS = E.get_editor_subsystem(E.EditorActorSubsystem)
LES = E.get_editor_subsystem(E.LevelEditorSubsystem)


def place(tag, label, loc_cm, yaw):
    ps = EAS.spawn_actor_from_class(E.PlayerStart, E.Vector(*loc_cm), E.Rotator(roll=0.0, pitch=0.0, yaw=float(yaw)))
    ps.set_actor_label(label)
    setp(ps, "player_start_tag", tag, REP)
    ps.set_folder_path("World/EnemyStarts")
    ps.set_editor_property("tags", [TAG])
    setp(ps, "is_spatially_loaded", False, REP)
    return [tag, label, [round(v, 1) for v in loc_cm], round(yaw, 1)]


try:
    starts = json.load(open(SRC))["starts"]
    if not LES.load_level(MAP):
        raise RuntimeError("L_World missing")
    WPL = E.WorldPartitionBlueprintLibrary
    descs = WPL.get_actor_descs()
    WPL.load_actors([d.get_editor_property("guid") for d in descs])
    REP.log("loaded actor descs", len(descs))
    world = E.EditorLevelLibrary.get_editor_world()
    old = [a for a in EAS.get_all_level_actors() if TAG in [str(t) for t in a.tags]]
    if old:
        EAS.destroy_actors(old)
    REP.log("removed previous enemy starts", len(old))
    placed = [place(s["tag"], s["label"], [v * 100.0 for v in s["actor_loc_m"]], s["yaw_deg"]) for s in starts]
    REP.check("placed", placed)
    REP.check("counts", {t: sum(1 for s in starts if s["tag"] == t) for t in ("EnemyAir", "EnemyRoof", "EnemyStreet")})
    # read back: every enemy start in the level, distances to the player spawn
    acts = [a for a in EAS.get_all_level_actors() if isinstance(a, E.PlayerStart)]
    rb = {}
    for a in acts:
        t = str(a.get_editor_property("player_start_tag"))
        l = a.get_actor_location()
        rb[a.get_actor_label()] = {"tag": t, "loc_m": [round(l.x / 100, 1), round(l.y / 100, 1), round(l.z / 100, 1)],
                                   "dist_spawn_km": round(math.hypot(l.x / 100 - SPAWN[0], l.y / 100 - SPAWN[1]) / 1000, 2),
                                   "spatially_loaded": bool(a.get_editor_property("is_spatially_loaded"))}
    REP.check("player_starts", rb)
    REP.log("saved", LES.save_current_level())
except Exception as ex:
    REP.err("top", ex)
REP.save()
