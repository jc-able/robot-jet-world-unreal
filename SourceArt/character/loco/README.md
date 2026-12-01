# Locomotion clips (char_locomotion)

New clips the film does not have, on the shared 691-bone skeleton of `../RJ_Character.fbx` (rj_skeleton 1.0).
Animation-only FBX, 120 fps, frames 0..keys-1, centimetres, UE axes as in `../clips/`. Sidecars follow INTERFACES C
(same fields as `../clips/*.json`, plus `foot_contact`).

| Clip | Duration | Keys | Loop | carrier_speed | What |
|---|---|---|---|---|---|
| `A_Idle` | 8.0 s | 961 | yes | 0 | feet planted, one slow weight shift L->R, two breaths, small chest turn, head look |
| `A_Walk` | 2.35 s | 283 | yes | 3.5 m/s | one stride cycle, 0.851 steps/s, 8.225 m stride, heel-strike / flat / toe-off feet |
| `A_FallLoop` | 2.4 s | 289 | yes | 0 | falls > 1 s: film fall pose (464) eased toward a two-legged brace, subtle limb motion |
| `A_LandHeavy` | 1.5 s | 181 | no | 0 | > 12 m/s down: two feet + right fist absorb, deep crouch, rise to standing |
| `A_LandLight` | 0.5 s | 61 | no | 0 | small drops: knees absorb 0.4 m, back up by 0.5 s |

## Conventions
- root keyed identity (in place); move the actor at `carrier_speed` (walk play rate = v / 3.5). Only stage 43 is visible.
- Loops: the last key equals the first (keys - 1 frames = one cycle), as in `A_Run`.
- `A_Walk` phase 0 = LEFT heel strike (`footstep` L at 0.0, R at 1.175). `A_Run`'s left footstep is at 0.0833 of its cycle,
  so for the walk/run phase blend use phase_walk = phase_run - 0.0833.
- `foot_flat` = sole flat on the ground (lock the foot there). `foot_contact` = heel strike -> toe-off, including the heel
  rocker (foot pivots about its heel) and the heel rise (pivots about its toe).
- Landings: t 0 = touchdown on both feet at the idle stance (soles at x +-0.95 m). Boundary at t 0 `touchdown`
  `centroid_above_root_cm` [400 (air), height at touchdown]. Both landings END ON `A_Idle` FRAME 0 exactly (same soles,
  same pose), so the game can cut to the idle; crossfade into `A_Run` / `A_Walk` to move on. Body falling at 9 m/s (heavy)
  / 4 m/s (light) at t 0.
- `A_FallLoop`: air phase, the visible centroid held exactly 400 cm above root every frame. Enter it by crossfade from
  `A_FallPose` (it starts close to that pose).
- Events: walk `footstep` L/R; heavy `touchdown`, `hand_plant` (R) at 0.17 s, `getup` at 0.76 s; light `touchdown`.

## Source of the motion
- Upper body: Tripo presets retargeted on the robot's existing rig task `91578ad7` (v2.5, biped) in one call
  (task `4198eeab`: `preset:idle`, `preset:walk`, `preset:fall`, `preset:jump`, 40 credits). Mapped like the film's
  `ultra_motion._run_upper_gait`: TORSO takes the preset CHEST's world turn / rock / pitch (scaled), the arms take the preset's
  locals under the chest (as deltas from their cycle mean, about our own neutral arm), head kept level, Froude time x2.11.
- Legs: the film's leg IK (`leg_ik` + the v5.2 pole frame + the v5.3 planted-knee rule, closed on FK to < 1 mm). Walk body
  height = pendulum root (per frame the highest body that keeps the stance legs within 0.985 of full reach, low-passed).
- `preset:fall` is a knock-down (the character topples onto the ground) and `preset:jump` is repeated small in-place hops;
  only the fall's first second of arm flail is used (A_FallLoop arms); the jump was not usable as motion data.

## Rebuild
`Tools/blender/loco/`: `extract_tripo.py` + `analyze_presets.py` (preset tables), `dump_master.py` (rig + part centroids from
the master, read only), `loco_build.py` (poses + numbers), `loco_export.py` (rj_skeleton -> FBX + sidecars),
`loco_verify.py` (fresh-Blender FBX re-import check + tiles), `loco_apply.py` (keys the clips on the empties rig of a scratch
master copy, `work/loco_scratch.blend`, + colour tiles), `compose_sheet.py`. One-shot: `work/run/all.sh`.

## Verify (`verify/`)
- `<Clip>_fbx_sheet.png`: the re-imported FBX driving `SK_Robot43` (front row, side row).
- `<Clip>_rig_sheet.png`: the same poses on the film's empties rig (left limbs blue, right orange).
- `fbx_check.json`, `export_log.json`: bone round-trip error, ik_foot slide / height inside `foot_flat`, build numbers.

---------------------------------------------------------------------------------------------------------------------
## P44 clips (char_anims, SPEC_V3_P44 11.1; Fri Nov 27 2026)
Same skeleton, units, axes and sidecar fields as above, plus per-clip extras: `layer` (full / upper), `derived_from`,
`chain` (roll clips), `roll_type`, `hit_t` / `hit_limb` / `hit_reach_m` (punches), `additive_ref`, `hit_from`,
`end_body` + `yaw_track_deg` (turns, UE yaw sign), `supine`, `can_move_t`. Tripo purchases and what each preset turned
out to contain: `TRIPO_P44.md` (215 credits; balance 1115 -> 900).

| Clip | Duration | Keys | Loop | carrier m/s | Layer | DA_GameConfig slot | Key events (s) |
|---|---|---|---|---|---|---|---|
| `A_FallLoop` | 6.000 s | 721 | yes | 0.0 | full | `fall_loop (v2 replaces)` |  |
| `A_LandRoll_Mirror` | 2.375 s | 286 | no | 20.5183 | full | `land_roll_mirror` | touchdown/L 0.00, chain_in 0.30, hand_plant/L 0.42, chain_out 0.69 |
| `A_LandRoll_Tuck` | 2.733 s | 329 | no | 20.5183 | full | `land_roll_tuck` | touchdown/R 0.00, chain_in 0.30, hand_plant/L 0.36, hand_plant/R 0.36, chain_out 1.05 |
| `A_CrashFallBack` | 6.000 s | 721 | yes | 0.0 | full | `crash_fall_back` |  |
| `A_LandBack` | 0.900 s | 109 | no | 0.0 | full | `land_back` | touchdown 0.00, lie 0.90 |
| `A_GetUpBack` | 2.000 s | 241 | no | 1.2856 | full | `getup_back` | hand_plant/R 0.50, can_move 1.60 |
| `A_KnockBack` | 1.200 s | 145 | no | -2.1427 | full | `knock_back` | hit 0.00, liftoff 0.42, back_touchdown 1.20 |
| `A_PunchJab_L` | 0.950 s | 115 | no | 0.0 | full | `punch_jab` | hit/L 0.24 |
| `A_PunchCross_R` | 0.608 s | 74 | no | 0.0 | full | `punch_cross` | hit/R 0.26 |
| `A_PunchHook_R` | 0.808 s | 98 | no | 0.0 | full | `punch_hook` | hit/R 0.33 |
| `A_ShootAim_R` | 2.000 s | 241 | yes | 0.0 | upper | `shoot_aim` |  |
| `A_ShootRecoil_R` | 0.300 s | 37 | no | 0.0 | upper | `shoot_recoil` | fire/R 0.00, recoil_peak/R 0.04 |
| `A_HurtFlinch_F` | 1.717 s | 207 | no | 0.0 | upper | `hurt_f` | hit 0.00, flinch_peak 0.48 |
| `A_HurtFlinch_L` | 1.625 s | 196 | no | 0.0 | upper | `hurt_l` | hit 0.00, flinch_peak 0.66 |
| `A_HurtFlinch_R` | 1.625 s | 196 | no | 0.0 | upper | `hurt_r` | hit 0.00, flinch_peak 0.66 |
| `A_TurnInPlace_L90` | 1.717 s | 207 | no | 0.0 | full | `turn_l90` | ; end yaw -90 |
| `A_TurnInPlace_R90` | 1.717 s | 207 | no | 0.0 | full | `turn_r90` | ; end yaw +90 |
| `A_TurnInPlace_L180` | 1.717 s | 207 | no | 0.0 | full | `turn_l180` | ; end yaw -180 |
| `A_TurnInPlace_R180` | 1.717 s | 207 | no | 0.0 | full | `turn_r180` | ; end yaw +180 |

### Conventions the game needs (cpp_combat / cpp_controls / ue_content)
- **Supine set** (`A_CrashFallBack`, `A_LandBack`, `A_GetUpBack`, end of `A_KnockBack`): the body lies face-up IN the clip
  with the head toward the actor's back (+Y Blender) and the feet toward the actor's forward; the mesh pivot stays upright
  (the RJCharacter.h note "CrashSupine ... upright (crash clips)"), the actor keeps its yaw from the fall to the get-up, and
  the get-up ends facing the actor's forward on A_Idle frame 0 (last frame == A_Idle frame 0).
- Crash chain (root convention of cpp_interfaces P44, NOT the 400 cm air rule): `A_CrashFallBack` (root = the capsule-bottom
  plane, the body where A_LandBack frame 0 has it: back on the plane, centroid ~1.2 m up) -> crossfade into `A_LandBack` at
  touchdown (frame 0 = the loop's base pose; boundary `touchdown` [125.2, 125.2] cm = continuous) -> hold its last frame for
  the lie -> `A_GetUpBack` (frame 0 == A_LandBack's last frame; events `getup` 0.85 s = the feet take the weight, `run_ok`
  (= `can_move`) 1.6 s) -> A_Idle. Knock-down: `A_KnockBack` (from A_Idle frame 0) ends EXACTLY on A_LandBack
  frame 0 (same pose and height) -> A_LandBack -> lie -> get-up.
- **Carriers that move:** `A_GetUpBack` carrier_speed +1.29 m/s (2.57 m forward: the root goes from under the lying body to
  A_Idle's root) and `A_KnockBack` **-2.14 m/s** (2.57 m BACKWARD). If the game keeps the actor still in these, the body
  will jump by that distance at the clip ends.
- **Roll types:** chain_in / chain_out events in every roll sidecar: R1 A_LandRoll uses the tuning 0.30 / 0.69 (unchanged),
  R2 `A_LandRoll_Mirror` 0.30 / 0.69, R3 `A_LandRoll_Tuck` 0.30 / 1.05 (its roll is 0.75 s: the measured contact point is
  still on the ground at the film carrier speed, median -0.05 m/s; a shorter roll skids backward). R2's get-up is mirrored
  (it ends at A_Run phase 0.5, not 0: the cpp contract says "phase 0" - either enter the run half a cycle on after an R2,
  or keep R2 out of the LAST roll of a chain). R3 = R1 exactly over 0-0.30 s; the R2/R3 tails
  inherit the film roll's own foot data (its foot_flat windows drift 30-47 cm and the film body dips 0.10-0.18 m below the
  street in the shoulder roll, as in A_LandRoll itself).
- **Punches:** full body from the Tripo boxing presets (orthodox guard, bladed stance), in place (carrier 0; the game's
  lunge moves the actor), `hit` event = the fist's farthest reach. Hits at 0.24 / 0.26 / 0.33 s, lengths 0.95 / 0.61 / 0.81 s:
  played x1.32 slower than Tripo (SPEC 5.5's x1.6 speed-up of the x2.11 Froude slow-down), so they are later and longer than
  the SPEC 5.2 table's 0.16 / 0.18 / 0.22 s; read the sidecar events, not the table. Hook_R = box_02's right hook arc (same
  stance as the cross).
- **Upper-body clips:** `A_ShootAim_R` (2 s breathing loop; right arm straight along the actor forward = the Muzzle_R line),
  `A_ShootRecoil_R` (ADDITIVE, reference frame 0 = A_ShootAim_R frame 0), `A_HurtFlinch_F/L/R` (frame 0 == A_Idle frame 0:
  additive with reference frame 0, or an override on the upper-body mask; _L = hit from the robot's left, _R from its right,
  F = the head). Their legs are A_Idle's, planted.
- **Turns in place:** the body turns INSIDE the clip (root identity); at the end add `end_body.yaw_deg` (UE sign: R = +90 /
  +180, L = -90 / -180) to the actor yaw and continue with A_Idle. Feet locked by IK between steps.
- **A_FallLoop v2** keeps the old file name (the `fall_loop` slot): 6.0 s, crossfade in from A_FallPose 0.35 s after robot-solo,
  back to A_FallPose 0.5 s before touchdown (SPEC v3 3.2).

### Not built (fallbacks stay in C++)
`A_Pivot_L/R` (no run-speed pivot source; the turn-in-place clips are standstill only), `A_KickFront_R` (Tripo front_kick_01
is a spinning side kick, phase 2), `A_StrafeWalk_L/R` (phase 2, only if the capture needs it).

### Props (`SourceArt/props/`, `Tools/blender/props/`)
`SM_ArmBlaster.fbx` (2.16 m, origin = muzzle tip, +X = firing direction, slots MS_Robot + M_BlasterGlow), `SM_Missile.fbx`
(2.57 m, origin = centre, +X = nose, slots M_Missile + M_MissileGlow), `props.json`, `props_preview.png`, `sockets.json`
(Muzzle_R on bone FOREARM_R; Gun_L / Gun_R / Gun_Nose / Missile_L / Missile_R on bone `body` measured in the jet pose = film
frame 300; UE bone space = Blender bone space with Y negated, cm; FRotator; jet extent matches burner_sockets.json).
Build: `build_props.py` (factory Blender), `props_sockets.py` (master, read only).

### Rebuild (P44)
`Tools/blender/loco/run_p44.sh [Clip ...]` = `loco_build_p44.py` (factory Blender) -> `loco_export.py` (master read only) ->
`loco_verify.py` (fresh FBX re-import: bone error <= 0.008 cm on every P44 clip, `verify/fbx_check_p44.json`,
`verify/export_log_p44.json`, `verify/<Clip>_fbx_sheet.png`). Inputs: `work/p44/film_465_522.json` (`sample_film.py` on the
master), the preset tables (`extract_tripo.py` -> `analyze_presets.py <npz> [--prefix v10_ --bmap v10]`), quick looks:
`preset_sheet.py` (Tripo stick figures), `clip_sheet.py` (built clips as point clouds, no Blender).
