# check_v11 status (independent check + v11 capture, crash round)

Updated: Fri Nov 27 2026 ~22:58 EST. State: DONE. Verdict: FAIL (items 1 and 2 do not hold). Full write-up: the v11 section at the
top of `Saved/Capture/README.md` (Saved/ is git-ignored).

## Done
1. Build current (dylib 21:14:15 newer than every Source / Config file); headless suite `v11s` (58 scenarios, list
   `Saved/RJTest/v11s_list.txt`, rules `Saved/RJTest/v11s_rules.txt`): **1 FAIL = probe_pad rule 24** (t=62.90 foot R 51.7 cm,
   pad reversal -> 1.2 -> 9.9 m/s in 0.3 s; v10s passed). Rule 27 11/11 PASS (but blind on old crash_low case 0 and crash_terrain:
   0 judged frames).
2. Crash matrix rendered (game + side camera, 10 runs `v11r_{g,s}_{a0,a30,a60,low,terrain}`): bounce by angle, 0.27 s unfold,
   back-first fall with limbs trailing 92-100 %, back lands first, get-up clean, camera <= 46 deg/s. FAILS: the fall looks the same
   at every speed (horizontal speed <= 0.2 m/s from +1.5 s, same picture at 75 / 145 / 234 m/s; linear horizontal damping
   CrashDragH 2.0 /s brakes the 60 deg 234 m/s case at up to 406 m/s^2); slide 0.21-0.24 m in every 100 m case (no growth with
   speed); terrain hit skims upright 1 s (limbs trailing 8 %); rule 27 (h) FAIL on the head-on renders (30.0 m/s), (i) FAIL on the
   side-camera terrain render (debug camera follows a 180 deg actor yaw turn).
3. Gun sounds: shots / hits / world impacts on the right frames for player and enemies; soundtrack v11 carries enemy fire + metal
   hits. FINDING: dead targets keep absorbing rounds with bullet_hit_metal at the death point (jet_guns_target 73 / 97 after the kill).
4. Regressions: start_stop, reversal_run, aim camera, melee combo, first_minutes = v10. probe_pad rule 24 FAIL (render t=63.47 too).
5. Takes: `Saved/Capture/v11_takeE_crash_physics.mp4` (49.6 s), `v11_takeD_combat.mp4` (48.8 s), `v11_takeF_first_minutes.mp4`
   (87.0 s), each + `_phone` (26.3 / 26.3 / 25.9 MiB), -16.1 LUFS; sheets `Saved/Capture/v11/sheets/`; review videos of every render
   run `Saved/Capture/v11/review/` (frames deleted for disk space).

## Tools (committed)
Tools/capture/crash_v11.py, cam_rate_v11.py, gun_cues_v11.py, sheet_v11.py, encode_take_v11.sh, post_v11.sh.

## Left
Nothing for this role. The open findings go to the repair round (see the README v11 "Open problems").

## Resume / repeat
Commands in the README v11 "To repeat". Queues: `Saved/Capture/v11_queue_{crash,combat,reg}.txt`.
