# Role "midlook" (wave 3b, next to repair_cpp): the middle of the fold and unfold must not look like a torn car

Lead: the Mon Nov 30 2026 session (JC's P68 "Go ahead and complete the project."). Status file: `docs/status/lambo_midlook.md`.
Rules: `docs/briefs/lambo_finish/BASE.md` (all of it, including the silent-run rule of JC's P69), the plan `PLAN.md`.

## The problem (the independent check's failure 1, `docs/status/check_lambo_final.md`)
In every fold and unfold, for 5-9 frames, centre screen and full size from the chase camera, JC would see:
- stage 34 (mid3) alone: a GREY exposed chassis or engine bay with pale parts and dark door frames standing up;
- the 34 + 32 overlap: the car body with torn grey / white chunks poking through its engine cover.

That breaks JC's "natural" and "nothing pops" (P61, P40-P48).

Repro sheets in `~/MiamiBlueTransformer/12_game/check_final/sheets/`:
- `foldL_everyframe_mid.jpg`: car_fold_run_L t 6.52-6.77, every frame;
- `unfoldR16_swaps.jpg`: car_fold_run_R, the unfold at 16 m/s, t 11.90-12.03;
- `unfoldL38_4x4.jpg`: 10.13-10.20;
- `unfold97_4x4.jpg`: 3.00-3.07.

The check's render command is in its status, section "Failures". Background:
- `docs/status/lambo_fold9.md`, `~/MiamiBlueTransformer/07_chain/car/judge9.md` and `recheck9.md`: round 9 chose D = robot 43 -> mid3 34 -> car 32. A short grey mid3 frame was a known risk (D67).
- `lambo_look.md`: the car master, `StageFade`, the graphite detail textures `T_CarLook34_*`, `look_car.py`.
- `lambo_carmesh.md`: the patch step every export goes through.

## Goal
At real speed from the chase camera, the middle reads as the Lamborghini's own blue panels and dark mechanics folding. Not allowed:
- a grey bare chassis;
- a pale engine part;
- light grey or white chunks through the car body.

Leave these unchanged:
- the robot (43) and the car (32): their look matches JC's sheets;
- the motion;
- the seams (0.000 cm);
- the swaps' both-solid frame (rule 31).

## Owns (this round)
- stage 34's look: its texture and material values; in `Tools/ue/content/look_car.py` only stage 34's entries and new stage-34 textures;
- the patch step `Tools/blender/car/export/patch_tyres_glass.py`, and a new patch of yours for stage 34 if you need one;
- `SourceArt/car/export/<tag>/patched/**`;
- `Tools/ue/content/reimport_car.sh` and `import_car_robot.py`;
- your evidence folder `~/MiamiBlueTransformer/12_game/midlook/`.

No C++: the repair_cpp role owns all of `Source/**` and `Tools/test/**` next to you. Share the engine through the lock, and hold it only as long as a step needs.

## Way of working
1. Look first. Find which mid3 parts and texels read as grey or pale in those frames: the part ids, the texel areas, and their
   values against the car's paint and the graphite.
2. **Try the colour pass first; it changes no motion.** Re-colour stage 34's grey and pale regions toward where they would be on
   the car: Miami Blue paint on outer panels, the dark graphite of the look role on mechanics. Use texels or material slots, through
   the patch step or look_car.py, so every future export keeps it. Check the overlap frames too: mid3's parts outside the car body's
   surface must not read as torn chunks.
3. Re-import r9D with the patch (`reimport_car.sh r9D`). Then:
   - run the clip check (<= 0.1 cm);
   - confirm the seams;
   - render the four repro moments every frame (hidden, silent);
   - make before / after sheets at the same moments;
   - measure the share of light, low-saturation pixels inside the car's silhouette, before and after, per moment.
4. Only if the colour pass is not enough: shorten stage 34's alone / overlap windows in the master (`Tools/blender/car/master/**`;
   a new export tag `r9E` with every fold gate of fold9's status re-run).
   - Tell the lead BEFORE that import: it changes clips the repair_cpp role is testing on.
   - Do not start a round 10 (no new models, no paid APIs).
5. Write your status as you go: the commits, the numbers, how to re-run.

## Proof
- The before / after sheets of the four moments, at 1280x720, every frame, from the chase camera.
- The pixel numbers.
- The clip check.
- The seams.
- `git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` empty (the jet untouched).
- The robot and car stages unchanged: show a robot frame and a car frame, before = after.

The independent re-check judges it after you.

## Final message (<= 250 words)
Your verdict, the commits, the before / after numbers per moment, which tag is in Unreal, and what is left.
