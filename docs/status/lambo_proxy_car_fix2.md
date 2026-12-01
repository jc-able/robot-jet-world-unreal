# lambo_proxy_car_fix2 · status

Role: fix the builder-owned items of `MiamiBlueTransformer/12_game/spec/proxy_car_review_recheck.json` on the C7 proxy car
(file owner B4, same files as `lambo_proxy_car`), rebuild, rerun the Blender round trip, P5 and the UE clipcheck; then, as a
jet-side maintenance task with NO jet code or content change, refresh the jet's stale clipcheck reference. Branch `lambo`.
Sat Nov 28 2026 14:27-14:36. **DONE: all 5 builder items fixed, all checks PASS, jet reference refreshed.** Details of the proxy itself: `docs/status/lambo_proxy_car.md` (top rows rewritten to the current state).

## Done (proxy)
1. `run_all.sh` with no arguments runs all six steps in zsh: `steps=("$@"); (( $#steps )) || steps=(build selftest
   character clips verify p5)` (the old `${@:-a b c}` default was ONE word in zsh). Proven: the rebuild below was started as
   `zsh Tools/blender/car/proxy_car/run_all.sh` with no arguments and ran build, selftest, character, clips, verify, p5.
2. CarGun_L/_R socket rotation is computed from the HOOD pose AT THE HOLD (`export_character._gun_rotator`): socket +X = car
   forward (UE component +Y), +Z = up, as a UE FRotator (pitch 67.8315, yaw 152.4503, roll 47.8612; was a fixed yaw 90).
   proxy_sockets.json also stores `forward_ue_bone` / `up_ue_bone`. clipcheck_ue_car checks, in A_CarPose RAW and COMPRESSED:
   socket +X vs component +Y 0.00004 deg, socket +Z vs up 0.00005 deg (limit 0.1); negative control: the old yaw-90 rotator
   misses by 79.949 deg (must be > 1).
3. Each wheel PART bone has its own frame: `proxy_geom.PART_REL` turns PX_FWHEEL_L / _R / PX_RWHEEL_L / _R by 18 / 22 / 16 /
   25 deg relative to the group, about an axis perpendicular to the axle; the part mesh carries (R_group R_part)^-1, so the
   car shape is unchanged (P5 contact z 0.0001 cm, same 126.628 cm height). The spin test is now keyed as quaternions
   Q(axle_group, 2 pi f / 24) x R_part every 0.2 film frame (the 120 fps clip samples sit on the keys; delta rotations do
   not work in AXIS_ANGLE mode). wheels_proxy.json: part_axle differs from axle_bone by exactly 18 / 22 / 16 / 25 deg
   (`part_axle_vs_axle_bone_deg`). New negative control in clipcheck_ue_car: the runtime spin with the group's axle_bone in
   place of part_axle misses by 37.2 cm (min over wheels 24.27 cm; must be > 1).
4. Steer sign stated: wheels_proxy.json top-level `steer_sign` and per wheel `steer_sign_ue`: "UE: Qsteer(steer_axis_bone, +a)
   turns the FRONT of the wheel toward the car's RIGHT (component -X); left = negative". clipcheck_ue_car proves it at the
   largest steer key (RAW -28.0 deg -> front x +0.469 = left; COMPRESSED FWHEEL_R +28.0 deg -> front x -0.469 = right):
   `steer_positive_turns_right` true.
5. `docs/status/lambo_proxy_car.md`: the stale top ("8 files byte-identical", "identity" group bones at the hubs, 896 verts,
   c_car 55.75, 2 clips) is rewritten: 7 tools byte-identical to 07_chain/export_tools, export_character.py and
   export_clips.py differ; 296 verts, c_car 55.66, 4 clips, rest != hold, ik feet 2.33 / 9.03 cm off the ground (do not read).

## Numbers (rebuild 14:31, UE 14:32-14:33)
- Blender (`verify/verify.json`): worst vertex 0.0001 / 0.0002 / 0.0001 / 0.0001 cm on A_CarPose / A_WheelSpinTest /
  A_WheelSteerTest / A_CarPoseOffsetY, frames_ok, vis match, 18 bones. selftest 18 bones, sole z L 2.33 R 9.03.
- P5 (`verify/p5_wheels.json`, master + FBX): wobble 0.000203 cm, spin angle 0.0001 deg, contact z 0.0001 cm, negative
  control 3.03 cm, steer hub 0.000123 cm, steer angle 0.000031 deg. PASS.
- UE (`verify/ue/clipcheck_ue_car.json`, pass true; fresh import `verify/ue/import_character_car_fresh.json`, then clips again):
  part bones 0.0077 cm; centroid vs sidecar 0.0068 cm; A_CarPoseOffsetY centroid y 60.0; runtime hubs 0.00011 cm, axes
  0.00008 deg; spin RAW: circles 0.00018 cm, angle 0.00007 deg, runtime part formula 0.00019 cm; COMPRESSED: 0.120 cm /
  0.211 deg / 0.163 cm; steer hub 0.01 cm, angle 0.0075 deg, group formula 0.0157 cm; WheelHub 0.00012 cm, CarGun location
  0.0001 cm. Negative controls: no hub terms 5.92 (spin) / 9.24 cm (steer), axle Y flipped 28.25 cm, axle_bone for part_axle
  24.27 cm, CarGun yaw 90 79.95 deg.
- Jet guard: `git status Content/RobotJet/Character Content/RobotJet/Data Source Config Tools/test` clean (no jet change).
  No data assets made (phase 2's drive builder does that).

## Jet clipcheck reference refresh (jet-side maintenance, NO jet code or content change)
- 14:34, under the UE lock: the jet's own `Tools/ue/content/clipcheck_prep.py` (via `ue_lock.py --wait 600`) and
  `clipcheck_ue.py` (via `run_py.sh`, log `Saved/PyLogs/lambo_proxyfix2_jetclipcheck.log`), both unchanged, against the
  current jet clips in /Game/RobotJet/Character (not re-imported).
- Result: max part error A_Run 0.008, A_FoldLevel_L 0.016, A_UnfoldFall 0.017, A_LandRoll 0.029 cm; centroid vs sidecar
  2.544 / 1.558 / 1.616 / 6.171 cm = the proxy builder's fresh-reference numbers exactly (the old committed reference read
  12.05 cm on R_165 because it predated the 11-27 00:54 jet clip re-export). No errors.
- Committed `Tools/ue/content/_out/clipcheck_ref.json` + `clipcheck_ue.json` (the new jet baseline for rule J / 2.12 "jet
  unchanged" gates). No Source/, Config/, Content/RobotJet/Character or Data change; the 58-scenario suite was therefore not
  needed (no C++ change).

## Resume / rerun
1. `zsh Tools/blender/car/proxy_car/run_all.sh` (all six steps; ~6 s; logs `SourceArt/car/proxy/_run/`).
2. `/opt/homebrew/bin/python3 Tools/ue/content/clipcheck_prep_car.py`
3. Bind pose changed (it did here: part bone rest frames): `RJ_STEPS=fresh,mesh,mat,sockets,clips Tools/ue/run_py.sh
   ~/RobotJetWorld/Tools/ue/content/import_character_car.py <tag>`, then `RJ_STEPS=clips ...` once more, then
   `Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/clipcheck_ue_car.py <tag>`.
4. Copy `Tools/ue/content/_out/*_car.json` to `SourceArt/car/proxy/verify/ue/` and delete the `_out` copies.

## Open (not this role)
- Lead: port the always-write faces.npz fix into `07_chain/export_tools/export_clips.py` before P11 (the jet's own
  `Tools/blender/char/export_clips.py` keeps its tool until the jet owner decides). The real exporter (P11) also needs the
  CarGun-from-hold rotation and the steer-sign line of this round.
- Spec editor: engineering-20 uncapped vs capped spin log. Lead: one AIRZ value (244.6 vs 244.55).
