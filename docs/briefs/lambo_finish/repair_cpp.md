# Role "repair_cpp" (wave 3b): the C++ and test repairs from the independent check

Lead: the Mon Nov 30 2026 session (JC's P68 "Go ahead and complete the project."). Status file: `docs/status/lambo_repair_cpp.md`.
Rules: `docs/briefs/lambo_finish/BASE.md` (all of it, including the silent-run rule of JC's P69), the plan `PLAN.md`.
Start from the check's findings: `docs/status/check_lambo_final.md` (each failure has a repro), evidence in
`~/MiamiBlueTransformer/12_game/check_final/` (sheets, renders, its tools `render_one.sh`, `run_gate.sh`, `perf_runs.sh`). Then the
builders' status files `lambo_transforms.md` and `lambo_world.md` (how the code works, how to re-run).

## Owns
All C++ (`Source/**`), `Config/*.ini`, `Tools/test/**`, the "Lambo finish" section of `docs/build/cpp_interfaces.md`. NOT the
car's content or the import scripts: the **midlook** role (next to you) owns the stage-34 look, the patch step, `reimport_car.sh`
and `import_car_robot.py` this round, and may re-import the car while you work (mid3 textures / materials; if it ever changes the
clips' timing it tells the lead first). Share the engine through the lock; hold it only as long as a step needs.

## Work, in this order (each: the fix, the check's repro re-run, a rendered run you LOOK at, numbers, commit)
1. **Wheels keep spinning through the unfold** (check failure 2; spec 2.7 / rule 35 "the spin KEEPS running through an unfold"):
   while a car stage is shown in the unfold (and from `fold_start` in the fold if spec F5 says so), spin the wheels from the real
   ground speed and keep the spin-blur rims consistent (`RJCarCharacter.cpp` ~726 `FillWheelPose` returns outside Drive today).
   Give rule 35's unfold clause a real check on the transform scenarios (the Drive-gate skip in `rules_car.py` hid it).
2. **Water on the real car** (failure 6; A18 default "auto-unfold"): deep water auto-unfolds the car into the robot (the spec's
   path; the code still says "phase 4 builds the auto-unfold"), never a dead stop (33.5 m/s -> 0 in 0.03 s); the V12 follows. Put
   `car_water:34:W:car` (the real car) in `suite_car.txt`.
3. **The crash camera after a big drop** (failure 4; rule 27 (i), spec 39 <= 45 deg/s after a crash): the car robot off the
   L_World tower roof, air fold, 240 m fall, drop crash: cam yaw 94 -> 178 deg in 0.1 s. Fix it (car path; if the cause is shared
   with the jet, rule J must stay identical) and keep this case in a scenario (item 4's car_first_minutes).
4. **The spec's missing scenarios** (failure 5; SPEC_LAMBO 4.5): car_fold_walk_L / _R, car_fold_air, car_probe_pad / _kb,
   car_first_minutes, car_topspeed_hold, car_gap, with their 4.5 gates, into `suite_car.txt`; fix what they find (the check's
   substitutes found items 3, 6 and 9 of its list).
5. **Tyre smoke** (failure 3; rule 38 "smoke + squeal while slip > 8 deg", 5.5 "a drift with tyre smoke"): never built. Light grey
   smoke from the sliding tyres' contact patches (rear in a drift, all four in a slide), the rate from the slip, fitting the look
   (not the brown dust); a CSV column the rule reads; the 38b PENDING rows become real results.
6. **Landing pops on the car robot** (failure 9): the 31 deg one-frame twist at a touchdown next to a wall (the jet's `landings` on
   `-rjchar=car`, case 7, t 38.50 headless / 39.18 rendered), the heavy landings' foot_l 86 cm one-frame jump (t 20.58 / 24.98), the
   A_LandRoll -> A_Run +2.8 cm step (t 31.95). Car only unless rule J stays identical.
7. **The switch camera: a cut on the dip's black frame** (failure 10; lead decision D73): when the picture comes back the new
   character's normal chase view is already in place; no 0.4 s blend from the old view (it opened on a cropped close-up of the jet).
8. **The car guns readable from the chase camera** (failure 11): muzzle flashes (and the jet guns' tracers if the car has none)
   that the chase camera sees: a flash where the camera can see it and a short light on the body. Check it on car_enemies renders.
9. **Honest tests** (failure 7): (b) rule 24 on car rows: the 25 cm limit scaled with the band (spec 4.1: 15.3 cm), rule 17's 50 cm
   likewise; fix what then fails (car_enemies t 0.75-0.90, a walk start, 16 cm). (d) rule 39t back to the literal camera height step
   (15 cm per frame, spec 39): make the unfold camera meet it (smooth its height), not the rule. (e) item 1. 42e may not pass with "0
   steady rows". Every test change: say what the rule means and show it on a render.
10. **The engine in the air** (check note): after a fold the sound holds 3,800 rpm while the model says 1,000. Make the game and the
    model (`lambo_sound.md` "The engine model", `Tools/audio/engine_car.py`) agree; say which you changed and why.
11. **The long fall after a high air fold** (check note 13): from 240 m the car dives nose-first for ~6 s and the chase camera sees
    only its black underbody. A falling car keeps roughly its attitude (no pitch toward the velocity like the jet): level it gently
    and keep the camera above and behind it. Car only.
12. **The 75 PENDING rows**: each becomes a real PASS / FAIL (a rule that reads the data) or is removed with the reason in your
    status (stale "phase 5" rows for things this round built: 42b, 38b; the proxy's crash rows judged on the real car).

## Not yours (the lead decided; leave as is)
The car's grey-box colour numbers (check failure 8: the sheet's front view is lit brighter than the studio's; the street look matches
JC's sheets and stays), performance (failure 12: the car is not slower than the jet on the same scene; an idle-machine run waits).

## Gates before your final commit
Rule J (58 scenarios + golden diff exact, jetdef 5/5) after the last shared-code change; the WHOLE car suite with the new scenarios at
0 FAIL and 0 unexplained PENDING; rendered runs you looked at for every item (the wheels from the side through an unfold, a drift's
smoke, the drop crash's camera, the switch cut, the muzzle flashes, water, the landing near a wall). Re-run the check's repros with
its own tools where they exist. An independent re-check follows you: never call a look you did not see a pass.

## Final message (<= 250 words)
Verdict, commits, per item the number before / after, what is left, what the lead must decide.
