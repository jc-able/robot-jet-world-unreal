# Role "check" (wave 3): the independent check of the finished Lamborghini (Opus)

Lead: the Mon Nov 30 2026 session (JC's P68 "Go ahead and complete the project."). Status file: `docs/status/check_lambo_final.md`.
Rules: `docs/briefs/lambo_finish/BASE.md` (all of it); the plan: `PLAN.md`.

## You are the checker, not a builder
- Independent: the builders' status files say what they built and how to run it; they are NOT evidence. Every verdict comes from a
  run, a number or a picture YOU made in this role. Default to FAIL; a check you did not run is not a pass.
- Read-only on code and content: never edit `Source/**`, `Content/**`, scripts or data assets, never build anything but the
  current HEAD. You write only your status file and your evidence folder `~/MiamiBlueTransformer/12_game/check_final/` (sheets,
  crops, CSV extracts; delete your own frame folders once read). Commit only your status file.
- Builders and checkers never share a window: you start at the transforms agent's final commit; nobody changes code or content
  while you run. Write that commit id at the top of your status file.

## What "done" means (JC's words rule; verbatim in `docs/devlog/PROMPTS.md` P56-P65 and BASE.md)
P58: the transformation happens in stride (robot -> car while sprinting, the car rolls on; car -> robot while rolling, the robot
lands running). P61: a quick running stride, a jump when the last foot leaves the ground, a quick tug of the legs and arms like the
jet, legs tucked (not running), the fold done in the air, the Lamborghini falls about 10 ft and lands with sparks flying, rolling
on; "it should happen really fast"; "natural". The jet build (P40-P48): a normal third-person feel, no body sway, nothing pops,
physics that makes sense, easy controls, high-calibre gunshots, bullet-on-metal hits. Plus the spec: `SPEC_LAMBO.md` 4.3 (rules
28-44 and J), 4.4 (the render-only table), 4.5 (the scenarios), 5.4 (look), 5.5 (performance); `spec_v23_notes.md` D53-D57 (the
jump fold overrides the spec's ground-fold text).

## Checks (each: PASS / FAIL with the evidence path and the numbers)
1. **Gates at HEAD**: `Tools/ue/build_editor.sh`, then rule J (the 58 jet scenarios + `Tools/test/golden_diff.py` against
   `Saved/RJTest/golden_jet/`: identical) and the WHOLE car suite (`Tools/test/suite_car.txt`: 0 FAIL). Run them yourself.
2. **Rendered runs** (`Tools/ue/run_game.sh <tag> render`, 1280x720, shots every 2nd frame) and the 4.4 render-only table:
   car_fold_run_L / _R, car_fold_walk_L, car_fold_air, car_unfold_15 / _40 / _97, car_unfold_air, car_cycle, car_drift_L,
   car_launch (rim crops at 5 / 20 / 60 / 97 m/s), car_crash_30 / _60 / _97 (one strip), car_switch (the dip), car_enemies (guns,
   hits), car_first_minutes. For each fold and unfold: a 4x4 sheet over the whole transformation and 3 frames around every
   stage swap (no see-through, no ghost, nothing appears or vanishes outside a swap); the car's speed before the jump and after
   the landing (rolling on at the run's speed); the sparks at the touchdown; the camera keeps the car in frame.
3. **JC's words, one by one**, judged on the renders at real speed from the chase camera (not on headless rules): write each phrase
   with PASS / FAIL and the frames that show it.
4. **Held-input probe** (`car_probe_pad`, `car_probe_kb`, plus your own bot holds if those miss something): the car robot AND the
   car; every direction held several seconds, a change of direction, a transform each way, a punch, a shot, a switch; shots every
   0.3 s. Look for sway, foot slide, popping, camera snaps, a stuck pose, a wrong-facing body.
5. **Sound (rule 42)** on the cue logs: every fold / lock / unfold / unfold_lock / touchdown cue plays; the engine `rpm` follows the
   car model; one `gear_shift` per gear change; squeal only while sliding; no `jet_*` loop on a car run; the parked pawn silent.
6. **Look (5.4)**: your own crops of the car and the robot (grey box and the street) beside JC's sheets
   (`~/MiamiBlueTransformer/01_concepts/vehicle_approved.png`, `robot_approved.png`) with the paint hue / sat / value numbers; head
   and tail lamps in Drive.
7. **Performance (5.5)**: car_first_minutes with 4 enemies and a fold / unfold at 40 m/s: p95 / p99 frame time at 1440p
   (`-NoVSync`, the window kept invisible as every run here: say how you measured and whether the machine was idle).

## State at hand-over (lead, Mon 16:05)
- Check the HEAD you find when you start: code and tests = 4798682 + 1f66694 (transforms, final), car content = 7f00ca5 (clips' r9D
  re-import, 14:07). Later commits are the lead's devlog only. Builders' gate (NOT evidence): tg3 on their build tf_b17: rule J 58/58,
  jetdef 5/5, the car suite 66 items 0 FAIL. Nobody else runs Unreal while you work (the engine lock is yours between steps).
- Read `docs/status/lambo_transforms.md` and `lambo_clips.md` for what changed and how to re-run (`Tools/test/gate_tf.sh`,
  `render_tf.sh`, `run_scenarios.sh` with a 5th item field `render`). New scenarios: car_unfold_air, car_jump, car_slow_roll,
  car_relatch, melee_combo:20:T:car.
- **The builders changed tests. Judge each change, do not take it on trust**: is it what the rule means, shown on a render?
  (a) rule 27 (g): the car's HEAD row is judged against the torso's back surface (the car's neck sits 49.6 cm behind the torso
  pivot); (b) rule 24: a car copy with the "foot down" band 12 x s = 7.3 cm (`rules_p46_anim_car.py`); (c) rules 42e / 42k read the
  character's def from the game log; (d) rule 39t no longer counts the body's take-off hop as a camera step. A change that only
  makes a number pass is a FAIL.
- **Thin margin**: rule 8 at the car robot's walk start is 1.76 cm of 2.0. Look at a walk start from the idle on a render (the body
  must not surge or lurch).
- **The jet changed outside the suite (shared path)**: the jump's double take-off lift is gone; the jet's centroid apex 309 -> 283 cm
  standing, air time 1.57 -> 1.53 s, the take-off body step 26 -> 12 cm. Verify on a jet jump (`car_jump` with `-rjchar=jet`; a
  render): no take-off pop, a natural jump, nothing else of the jet different. Rule J itself must still be identical.
- **Look concerns from earlier rounds** (judge them at real speed, chase camera; say whether JC would notice): the fold's middle
  (round 9 still has a short grey in-between chassis and a ~2-frame dark leg sweep, D67); the shoulder pods hinging up and out
  50-70 deg in falls, hurts and punches with dark arm parts under them reading as loose pieces; the switch camera blend (car -> jet
  opens close then pulls back: is a cut on the dip's black frame better?); whether the car guns' muzzle flashes show from the chase
  camera; the round tyres and the dark glass at a slow roll (car_slow_roll).
- Disk: ~24 GB free; start a render or a build only with >= 15 GB free, one render at a time, frames deleted once read. Images you
  Read: contact sheets at most 1600 px; up to about 40 for this role.

## Output
`docs/status/check_lambo_final.md`: the commit checked, a verdict per check, then every failure ordered by severity, each with a
repro (scenario, time, frame, numbers) a repair agent can act on without asking. Final message (<= 250 words): the overall verdict
(PASS / FAIL), the failures in one line each, the evidence folder.
