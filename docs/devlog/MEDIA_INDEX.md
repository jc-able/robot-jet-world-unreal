# Robot Jet World · Media index

Before/after screenshots and test clips for every change. JPEG, quality 80, at most 1600 px wide, in `media/<NN_chapter>/`. Pairs taken from
the identical camera/scene are marked **same view** (they work as wipe or slider transitions). When no true "before" exists the
row says so. Nothing here shows an email, account, device ID, key or private path.

**Clips** (MP4, H.264 + AAC, 1280x720, with a poster JPEG of the same name) are cut with the devlog skill's `clips.py` from the
test bot's rendered captures (the game itself at 1920x1080, 30 fps, with the offline soundtrack); the full takes stay in the game
folder under `Saved/Capture/` (not in git). The bot drives the robot and the jet, not a person. Every poster was looked at for
private details.

<!-- SECTION TEMPLATE
## NN_chapter: <title> · [DEVLOG Chapter N](DEVLOG.md#chapter-N)
**When:** … **Context:** …

| # | File | Type | Caption |
|---|---|---|---|
-->

### 02_first_playable (Chapter 2)
| # | file | type | caption |
|---|---|---|---|
| 1 | [`01_after_first_ingame_run.jpg`](media/02_first_playable/01_after_first_ingame_run.jpg) | AFTER (no true before exists) | 12:21 AM: the first rendered frame of the film's robot running in Unreal (grey-box tower roof, the control card top right, foot dust) |
| 2 | [`02_after_first_ingame_fold.jpg`](media/02_first_playable/02_after_first_ingame_fold.jpg) | AFTER (no true before exists) | Mid-fold off the tower, from behind: stage #34 forming the jet; the HUD reads 74 km/h (the film's 20.5 m/s run speed carried into the fold) at 242 m |
| 3 | [`03_after_world_street_run.jpg`](media/02_first_playable/03_after_world_street_run.jpg) | AFTER (no true before exists) | L_World: the robot runs down the film's avenue after the unfold and roll (parked cars, trees, crosswalk); the street is still too bright (exposure fix in the next pass) |
| 4 | [`04_before_camera_follow_fix.jpg`](media/02_first_playable/04_before_camera_follow_fix.jpg) | BEFORE | BEFORE (12:45 AM): keyboard held-input probe; holding A, D or S leaves the robot running across or toward the camera, leaning ~30 deg |
| 5 | [`05_after_camera_follow_fix.jpg`](media/02_first_playable/05_after_camera_follow_fix.jpg) | AFTER | AFTER (1:16 AM): holding S from rest; the camera swings behind the robot within ~1.6 s; visible lean capped at 20 deg |
| 6 | [`06_pair_camera_follow_fix.jpg`](media/02_first_playable/06_pair_camera_follow_fix.jpg) | BEFORE + AFTER card | The camera follow fix, before and after |

### 03_film_look (Chapter 3)
| # | file | type | caption |
|---|---|---|---|
| 1 | [`01_before_film_look.jpg`](media/03_film_look/01_before_film_look.jpg) | BEFORE | 2:49 AM: film (left) vs game (right): the game warm sepia, the robot near-black |
| 2 | [`02_after_film_look.jpg`](media/03_film_look/02_after_film_look.jpg) | AFTER | 5:47 AM: film vs game at 12 matching moments: the film's cool city and navy robot |
| 3 | [`03_after_final_app_run.jpg`](media/03_film_look/03_after_final_app_run.jpg) | AFTER | ~6:52 AM: the final Mac app playing the film loop |
| 4 | [`04_before_film_look_motion.mp4`](media/03_film_look/04_before_film_look_motion.mp4) (poster [`04_before_film_look_motion.jpg`](media/03_film_look/04_before_film_look_motion.jpg)) | BEFORE clip (**same scripted moment**, bot run) · 0:15 · 1280x720 · 6.7 MB | BEFORE (Fri 2:49 AM check, M2 take A): the test bot flies down the avenue, unfolds, rolls and runs on; the whole city warm sepia, the robot near-black · **Public copy: the soundtrack is replaced by silence** (it held library sound effects, Epidemic Sound, whose licence does not allow passing the files on; see THIRD_PARTY_NOTICES.md) |
| 5 | [`05_after_film_look_motion.mp4`](media/03_film_look/05_after_film_look_motion.mp4) (poster [`05_after_film_look_motion.jpg`](media/03_film_look/05_after_film_look_motion.jpg)) | AFTER clip (**same scripted moment**, bot run) · 0:15 · 1280x720 · 7.3 MB | AFTER (v4 take A, delivered 6:53 AM): the same film sequence in the film's cool blue-grey city with the steel-blue robot · **Public copy: the soundtrack is replaced by silence** (it held library sound effects, Epidemic Sound, whose licence does not allow passing the files on; see THIRD_PARTY_NOTICES.md) |

### 04_afterburner (Chapter 4)
**When:** Fri Nov 27 2026, 10:10 AM (v6 capture, take C, one continuous bot run). **Context:** JC's P40: no braking, afterburner, sonic boom.

| # | File | Type | Caption |
|---|---|---|---|
| 1 | [`01_clip_afterburner_sonic_boom.mp4`](media/04_afterburner/01_clip_afterburner_sonic_boom.mp4) (poster [`01_clip_afterburner_sonic_boom.jpg`](media/04_afterburner/01_clip_afterburner_sonic_boom.jpg)) | clip · 0:12 · 1280x720 · 1.4 MB | v6 take C: the afterburner lights at 80 m/s, the jet accelerates at 30 m/s^2 and at 343 m/s (Mach 1) the sonic boom plays with the white vapor collar and a camera shake |
| 2 | [`02_clip_unfold_at_200.mp4`](media/04_afterburner/02_clip_unfold_at_200.mp4) (poster [`02_clip_unfold_at_200.jpg`](media/04_afterburner/02_clip_unfold_at_200.jpg)) | clip · 0:09 · 1280x720 · 1.9 MB | v6 take C: unfold pressed at 200.0 m/s 12.6 m up, no braking; touchdown at 200.0 m/s, then 12 shoulder rolls bleed the speed to the 20.5 m/s run in 3.3 s |

### 05_playtest_combat (Chapter 5)
**When:** Fri Nov 27 2026, P44 build vs fix rounds 1-2. **Context:** JC's playtest notes (controls, combat, crash).

| # | File | Type | Caption |
|---|---|---|---|
| 1 | [`01_before_crash_camera.jpg`](media/05_playtest_combat/01_before_crash_camera.jpg) | BEFORE (**same view**) | P44 build: 2.4 s after hitting the tower, the camera stays at the impact point; only the robot's legs show at the bottom of the frame while it falls |
| 2 | [`02_after_crash_camera.jpg`](media/05_playtest_combat/02_after_crash_camera.jpg) | AFTER (**same view**) | P45 fix: the camera pulls back to 20 m and follows the robot falling face-up (same moment: 69 m up, 80 km/h) |
| 3 | [`03_pair_crash_camera.jpg`](media/05_playtest_combat/03_pair_crash_camera.jpg) | P44 BUILD + P45 FIX card | Crash camera before and after the P45 fix (same moment of the same crash) |
| 4 | [`04_before_blaster_aim.jpg`](media/05_playtest_combat/04_before_blaster_aim.jpg) | BEFORE | P44 build: firing the arm gun at the enemy ahead, the robot fills the middle of the screen and its left hand goes up beside the head like a wave (Tripo's shoot clip holds the left fist as a guard) |
| 5 | [`05_after_blaster_aim.jpg`](media/05_playtest_combat/05_after_blaster_aim.jpg) | AFTER | Fix rounds 1-2: holding aim moves the camera over the right shoulder; the right arm points at the target, the left arm stays down, the crosshair is clear of the robot |
| 6 | [`06_pair_blaster_aim.jpg`](media/05_playtest_combat/06_pair_blaster_aim.jpg) | P44 BUILD + FIX ROUND 2 card | Shooting before and after the fix rounds (similar scene, different camera) |
| 7 | [`07_clip_new_controls.mp4`](media/05_playtest_combat/07_clip_new_controls.mp4) (poster [`07_clip_new_controls.jpg`](media/05_playtest_combat/07_clip_new_controls.jpg)) | clip · 0:28 · 1280x720 · 5.2 MB | v10 take C (8:21 PM re-check, grey test level): run reversals that pivot instead of looping wide, starts and stops with no glide, then a stick-wiggle test with no body sway |
| 8 | [`08_clip_first_minutes.mp4`](media/05_playtest_combat/08_clip_first_minutes.mp4) (poster [`08_clip_first_minutes.jpg`](media/05_playtest_combat/08_clip_first_minutes.jpg)) | clip · 0:21 · 1280x720 · 4.5 MB | v10 take F, the real game from the tower roof: aim and shoot (the roof enemy fires back), a running punch and the 3-hit combo, a knockdown (the knocked-down enemy still overlaps the robot, an open item), then the fold into the jet |

### 06_crash_physics (Chapter 6)
**When:** Sat Nov 28 2026, ~1:40 AM (v12 re-check take). **Context:** JC's P46-P47 crash physics. The motion before/after is rows 5-6 (the v11 version vs the repaired v12, same crash, same camera).

| # | File | Type | Caption |
|---|---|---|---|
| 1 | [`01_after_crash_physics_sheet.jpg`](media/06_crash_physics/01_after_crash_physics_sheet.jpg) | contact sheet | Crash physics (1 frame per second of the v12 crash take): head-on and angled hits at 75-234 m/s from the game and a side camera; the bounce follows the angle and speed, the robot falls back first with the limbs trailing, lands on its back, slides and gets up |
| 2 | [`02_clip_crash_headon_75_vs_234.mp4`](media/06_crash_physics/02_clip_crash_headon_75_vs_234.mp4) (poster [`02_clip_crash_headon_75_vs_234.jpg`](media/06_crash_physics/02_clip_crash_headon_75_vs_234.jpg)) | clip · 0:15 · 1280x720 · 2.5 MB | v12 take E, fixed side camera, test level: head-on crash at 75 m/s, then at 234 m/s; the faster hit bounces farther out, the limbs trail harder, the robot lands on its back, slides and gets up |
| 3 | [`03_clip_crash_angled_60.mp4`](media/06_crash_physics/03_clip_crash_angled_60.mp4) (poster [`03_clip_crash_angled_60.jpg`](media/06_crash_physics/03_clip_crash_angled_60.jpg)) | clip · 0:10 · 1280x720 · 2.0 MB | v12 take E, game camera, test level: a 60 degree hit at 234 m/s deflects along the wall; quick unfold (0.27 s), back-first fall with the limbs trailing, touchdown about 6 s after the hit |
| 4 | [`04_clip_combat_gun_sounds.mp4`](media/06_crash_physics/04_clip_combat_gun_sounds.mp4) (poster [`04_clip_combat_gun_sounds.jpg`](media/06_crash_physics/04_clip_combat_gun_sounds.jpg)) | clip · 0:22 · 1280x720 · 3.5 MB | v12 take D (test level) with the new gun sounds: blaster aim (kill), hip fire, the jet's nose cannon at 20 rounds/s (no clangs after the kill), and an enemy jet duel |
| 5 | [`05_before_crash_234_before_repair.mp4`](media/06_crash_physics/05_before_crash_234_before_repair.mp4) (poster [`05_before_crash_234_before_repair.jpg`](media/06_crash_physics/05_before_crash_234_before_repair.jpg)) | BEFORE clip (**same view**) · 0:07 · 1280x720 · 1.1 MB | v11 check (first crash version): head-on at 234 m/s, side camera. An extra sideways brake stops the bounce within about a second, so the robot drops almost straight down in the same pose as at 75 m/s |
| 6 | [`06_after_crash_234_after_repair.mp4`](media/06_crash_physics/06_after_crash_234_after_repair.mp4) (poster [`06_after_crash_234_after_repair.jpg`](media/06_crash_physics/06_after_crash_234_after_repair.jpg)) | AFTER clip (**same view**) · 0:07 · 1280x720 · 1.2 MB | v12 re-check (after the repair, air drag only): the same crash, same camera, same moment. The robot keeps flying back from the wall, limbs thrown harder, and lands farther out |

### 07_lambo (Chapter 7)
| # | File | Type | Caption |
|---|---|---|---|
| 1 | [`01_ingame_v0_run_fold_drive_unfold.jpg`](media/07_lambo/01_ingame_v0_run_fold_drive_unfold.jpg) | contact sheet (v0, the "before" of Chapter 8) | In the game (hidden smoke run, Sun Nov 29): the robot running, the jump fold finishing, the Lamborghini driving at 50 km/h, the robot running again after the hop unfold |

### 08_lambo_finish (Chapter 8)
In-game test renders (hidden, silent; the chase camera, 960x540, every frame at 60 fps). BEFORE = round 9 (r9D) as the independent check saw it (the transforms role's final renders), AFTER = the same scenarios after the in-between model's colour pass (D74). Render runs are paced by real frames, so the same moment sits ~0.4 s apart in the two runs; the clips are aligned on it.

| # | File | Type | Caption |
|---|---|---|---|
| 1 | [`01_after_fold_middle_before_after.jpg`](media/08_lambo_finish/01_after_fold_middle_before_after.jpg) | before+after sheet (same camera, every frame) | The fold's middle at 16 m/s, every frame from the chase camera (in-game test renders, 960x540). Rows 1 and 3 BEFORE (round 9 as the check saw it): the in-between model's grey bare chassis, pale engine parts and a white chunk through the car body. Rows 2 and 4 AFTER the colour pass: the same frames read as the car's blue panels and dark mechanics; two frames still show blue lumps on the engine cover (geometry) |
| 2 | [`02_after_unfold_middle_before_after.jpg`](media/08_lambo_finish/02_after_unfold_middle_before_after.jpg) | before+after sheet (same camera, every frame) | The unfold's middle at 16 m/s (pad), every frame from the chase camera. Rows 1 and 3 BEFORE: grey engine bay and pale parts as the car opens. Rows 2 and 4 AFTER the colour pass: blue panels and dark mechanics |
| 3 | [`03_clip_fold_middle_side_by_side.mp4`](media/08_lambo_finish/03_clip_fold_middle_side_by_side.mp4) (poster [`03_clip_fold_middle_side_by_side.jpg`](media/08_lambo_finish/03_clip_fold_middle_side_by_side.jpg)) | clip · 0:03 · 1920x540 · 0.7 MB | Side by side, real speed, same camera (in-game test renders, chase camera, 60 fps): LEFT before, RIGHT after the colour pass. The robot jumps, folds in the air and the car falls; the 0.1 s in the middle no longer shows a grey bare chassis or white chunks |
| 4 | [`04_clip_fold_middle_side_by_side_slow.mp4`](media/08_lambo_finish/04_clip_fold_middle_side_by_side_slow.mp4) (poster [`04_clip_fold_middle_side_by_side_slow.jpg`](media/08_lambo_finish/04_clip_fold_middle_side_by_side_slow.jpg)) | clip · 0:01 · 1920x540 · 0.2 MB | The same fold middle at 0.25x (the 0.3 s around the swaps): LEFT before, RIGHT after |
| 5 | [`05_clip_unfold_middle_side_by_side.mp4`](media/08_lambo_finish/05_clip_unfold_middle_side_by_side.mp4) (poster [`05_clip_unfold_middle_side_by_side.jpg`](media/08_lambo_finish/05_clip_unfold_middle_side_by_side.jpg)) | clip · 0:03 · 1920x540 · 0.4 MB | The unfold at 16 m/s side by side, real speed, same camera: LEFT before, RIGHT after the colour pass |
| 6 | [`06_clip_unfold_middle_side_by_side_slow.mp4`](media/08_lambo_finish/06_clip_unfold_middle_side_by_side_slow.mp4) (poster [`06_clip_unfold_middle_side_by_side_slow.jpg`](media/08_lambo_finish/06_clip_unfold_middle_side_by_side_slow.jpg)) | clip · 0:01 · 1920x540 · 0.1 MB | The unfold's middle at 0.25x: LEFT before, RIGHT after |
