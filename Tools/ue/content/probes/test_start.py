"""probe: add (RJ_TEST_START="x_m,y_m,z_m,yaw") or remove (RJ_TEST_START=remove) a temporary PlayerStart tagged Test in L_World.
Only for rendered look checks (-rjspawn=Test); always removed afterwards (two PlayerStarts make the default pick random)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import unreal, rjlib
REP = rjlib.Report("probe_test_start")
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
try:
    arg = os.environ.get("RJ_TEST_START", "remove")
    LES.load_level("/Game/RobotJet/Maps/L_World")
    WPL = unreal.WorldPartitionBlueprintLibrary
    WPL.load_actors([d.get_editor_property("guid") for d in WPL.get_actor_descs()])
    old = [a for a in EAS.get_all_level_actors() if a.get_actor_label() == "PlayerStart_Test"]
    if old:
        EAS.destroy_actors(old)
    REP.log("removed", len(old))
    if arg != "remove":
        x, y, z, yaw = (float(v) for v in arg.split(","))
        ps = EAS.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(x * 100, y * 100, z * 100 + 405), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
        ps.set_actor_label("PlayerStart_Test")
        ps.set_editor_property("player_start_tag", "Test")
        REP.log("added", arg)
    LES.save_current_level()
    REP.check("player_starts", [a.get_actor_label() for a in EAS.get_all_level_actors() if isinstance(a, unreal.PlayerStart)])
except Exception as ex:
    REP.err("probe", ex)
REP.save()
