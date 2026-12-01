import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os
L = f"{RJ_ROOT}/SourceArt/character/loco"
SLOT = {"A_FallLoop": "fall_loop (v2 replaces)", "A_LandRoll_Mirror": "land_roll_mirror", "A_LandRoll_Tuck": "land_roll_tuck",
        "A_CrashFallBack": "crash_fall_back", "A_LandBack": "land_back", "A_GetUpBack": "getup_back", "A_KnockBack": "knock_back",
        "A_PunchJab_L": "punch_jab", "A_PunchCross_R": "punch_cross", "A_PunchHook_R": "punch_hook", "A_ShootAim_R": "shoot_aim",
        "A_ShootRecoil_R": "shoot_recoil", "A_HurtFlinch_F": "hurt_f", "A_HurtFlinch_L": "hurt_l", "A_HurtFlinch_R": "hurt_r",
        "A_TurnInPlace_L90": "turn_l90", "A_TurnInPlace_R90": "turn_r90", "A_TurnInPlace_L180": "turn_l180", "A_TurnInPlace_R180": "turn_r180"}
rows = []
for c, slot in SLOT.items():
    d = json.load(open(os.path.join(L, f"{c}.json")))
    ev = ", ".join(f"{e['name']}{('/' + e['side']) if e.get('side') else ''} {e['t']:.2f}" for e in d["events"] if e["name"] in
                   ("hit", "chain_in", "chain_out", "touchdown", "can_move", "flinch_peak", "liftoff", "back_touchdown", "lie", "fire", "recoil_peak", "hand_plant"))
    extra = []
    if d.get("end_body") and isinstance(d["end_body"], dict):
        extra.append(f"end yaw {d['end_body']['yaw_deg']:+.0f}")
    rows.append(f"| `{c}` | {d['duration']:.3f} s | {d['keys']} | {'yes' if d['loop'] else 'no'} | {d['carrier_speed']} | "
                f"{d.get('layer', 'full')} | `{slot}` | {ev}{'; ' + '; '.join(extra) if extra else ''} |")
print("\n".join(rows))
