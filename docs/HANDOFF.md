# Robot Jet World — HANDOFF (start here)

Last updated: **Mon Nov 30 2026, 6:25 PM EST** (the Lambo finish round, P68-P71; JC's P71 wrapped it up at this stage).
Update this file at every milestone.
Why it exists: JC asked (P50, 7:30 PM) for documentation complete enough that an agent taking over halfway has the full context, in
case this session runs out of usage (weekly plan usage was 91 % at 7:40 PM, resets Sun Nov 29 ~11:00 AM EST; extra usage OFF).

**Now (Mon Nov 30, 6:25 PM): the Lamborghini is finished to this stage (JC's P71: "Focus only on this issue and then wrap it up,
commit, push").** `lambo` is merged into `master` (a fast-forward) and both are on GitHub (private,
https://github.com/jc-able/robot-jet-world). The game has both transformers: it starts as the character last played (a first launch: the
Lamborghini robot); `-rjchar=car` / `-rjchar=jet` pick one, `Play Lamborghini (dev build).command` in the repo root starts the car; Tab / D-pad Up switches between the jet robot and the Lamborghini robot
in one session. The Mac app `Build/RobotJetWorld.app` is still the jet's P55 package (no new app this round: it needs ~30 GB free).
Open: the independent check's eleven smaller findings (`docs/status/check_lambo_final.md`) with a first version of each parked as a
patch (`docs/status/lambo_repair_cpp_wip.patch`, notes in `lambo_repair_cpp.md`: apply, then the jet's 58 runs + the car suite +
rendered runs before it goes in); the jet's own items (section 6). Story and numbers: DEVLOG Chapter 8.

## 1. What this is
An Unreal Engine 5.9 open world (`~/RobotJetWorld`, git; on GitHub since Sun Nov 29; since Mon Nov 30 `master` = both transformers,
`lambo` merged into it) where JC plays his approved film robot
(the v5.3 robot / jet from `~/Desktop/BlenderProjects/RobotTransformation_ColorMatch`, master `v5_rev5`) and switches between the
humanoid robot and the fighter jet with the film's own fold / unfold, in a 16 km world. He plays it on this Mac (M5 Max, 128 GB)
with his **Xbox Wireless Controller** (Bluetooth, paired). Started Thu Nov 26 9:37 PM EST (JC's P39). A second transformer, the
Miami Blue Lamborghini, followed Sat-Sun (section 8).

## 2. Where things are
| What | Where |
|---|---|
| JC's words, every prompt verbatim (P39-P67) | `docs/devlog/PROMPTS.md` |
| Devlog (YouTube-ready; privacy rules apply) | `docs/devlog/` (DEVLOG, PROMPTS, DECISIONS, TIMELINE, MEDIA_INDEX, VIDEO_OUTLINE, `check_devlog.py`) |
| Spec v2.1 + P40 override block (section 0) | `docs/SPEC.md`, `docs/INTERFACES.md` |
| P44 spec (controls, combat, enemies, crash, falls, rolls) | `docs/SPEC_V3_P44.md` (702 lines), lead reading `docs/P44_PLAN.md` |
| C++ API, flags, bot scenarios, CSV columns, every round's notes | `docs/build/cpp_interfaces.md` (sections P40, P41, P44, P45, P46 anim, P46 camera + AI, P46 repair) |
| Round briefs | `docs/briefs/` (p40, p41, p45 = fix round 1, p46 = fix round 2, p47_crash = the crash round, p48_sound; all done) |
| Agent status files (each role writes its own) | `docs/status/<role>.md` |
| Player guide | `HOW_TO_PLAY.md` (the jet, P44 controls); the Lamborghini: "Play it" in `docs/status/lambo_ingame_v0.md` |
| Workflow scripts | `Tools/workflows/robotjet_p47_crash.js` (the crash round, run Fri night) |
| Engine helpers (always use these) | `Tools/ue/` (`build_editor.sh`, `run_game.sh`, `run_py.sh`, `ue_lock.py`, `content/*.py`) |
| Tests | `Tools/test/run_scenarios.sh <prefix> [scenario:quit[:map]...]`, `check_rules.py` (+ `rules_p44_*`, `rules_p46_*`) |
| Captures | `Tools/capture/` (v7 method: `queue_takes_v7.sh`, `encode_take_v7.sh`, `build_soundtrack_v7.py`, `sheet_v7.py`; `foot_slide_v8.py`, `pose_pop_v9.py`); outputs + READMEs in `Saved/Capture/` |
| Packaging | `Tools/package/package_mac.sh <tag>` then `Tools/package/finish_app.sh --clean` -> `Build/RobotJetWorld.app` |
| Audio | `Tools/audio/` (`gen_p44.py` ElevenLabs pattern, `build_audio.py`), `SourceArt/audio/cues.json`, `generated/SOURCES.json` (every generation + credits) |
| Character / clips | `SourceArt/character/`, Tripo record `SourceArt/character/loco/TRIPO_P44.md`, Blender tools `Tools/blender/loco/` |
| Project memory (for new sessions) | `<the author's session memory note>` |

## 3. Jet game state, Fri Nov 27 7:50 PM to Sat 1:49 AM (a record; the current state is "Now" at the top)
- **Code:** HEAD `32d1c40` (fix round 2 repair). Since the last packaged app (P41 build): P44 build (controls, combat, enemies,
  crash, Tripo clips, FX, audio), fix round 1 (`535f618`: the animation blend had been inverted since v1; blaster arm; crash
  camera), fix round 2 (`7a613f3`, `cbd16a9` camera + AI; `c7a6cc8`, `8c58690` anim; `4dc9cf7` check tools; `32d1c40` repair).
- **The app** `Build/RobotJetWorld.app` was PACKAGED Sat 1:45 AM with everything (P44 controls/combat/enemies, fix rounds 1-2,
  crash physics, gun sounds); HEAD `4b372b9` + docs; codesign valid; a windowed test launch exited cleanly. NOT YET OPENED for JC:
  at 1:49 AM the screen was locked (full screen hangs while locked) and his Xbox controller was off.
- **In flight (background workflows of the lead session; if that session died they died with it):**
  1. DONE 8:21 PM — fix round 2's last re-check `recheck:v10` (workflow `wf_<run id>`): no rule fails, nothing regressed
     (headless 52 scenarios 0 FAIL; 17 renders pass rules 8/16/22-26); fixed on renders: punch-combo pop, jet coming apart when
     hit, static falls, pad reversal skid, aim-turn clicks, melee camera swing, regen, perf (2048x1152 p95 15.9 ms), run chest roll
     +-10 -> +-5 deg. Still open = JC's excluded items (knockdown overlap; landing foot drag 0.8-4.2 m; enemy jets 25-39 s between
     bursts) + small ones (player jet fires little in the bot take F; punch / get-up feet slide 34-53 cm; fast standing turn-and-go
     spins; no A_Pivot clip). Takes `Saved/Capture/v10_take{C,D,E,F}_*.mp4` (+ `_phone`), README v10 section, commit `4ed8bbe`.
  2. DONE 7:47 PM — P48 gun sounds made offline (commit `7ab8962`; workflow `wf_<run id>`): heavy arm-gun shot (6 variants),
     a 30 mm-style `jet_guns` loop on an exact 20 rounds/s grid + tail, NEW `bullet_hit_metal` (8 variants, 4 with ricochet),
     bullet impacts on concrete; ElevenLabs 293 credits. Review PASS by measurement (nobody has heard them); its medium findings
     (pitch randomisation missing in C++, synthetic ricochet whines may sound sci-fi) are in the crash round's p48_audio_int item 4.
     NOT IMPORTED YET (the game still plays the old sounds). Demo `SourceArt/audio/demo_p48_guns.m4a` SENT to JC at 7:48 PM —
     use his reaction if he gives one.
  3. Skill update for JC's P51 (7:42 PM, "update the transformers skill with the latest changes that we've added so far"):
     workflow `wf_<run id>` (writer -> accuracy + privacy review; no engine use): `transformer-character-animation`
     gets the film's v5-v5.3 lessons + a new optional step "playable in Unreal"; the shareable copy in the robot project's
     `docs/devlog/skill/` is mirrored, re-zipped, privacy-checked and pushed. DONE 8:00 PM: robot repo commits `727107b`,
     `98e1df7`, review fixes `80d79d0` (pushed). Status: `docs/status/tca_skill.md` (+ `_review.md`). WHEN THE CRASH ROUND AND THE
     GUN SOUNDS ARE CHECKED: update `references/07-playable-in-unreal.md` sections 6 (crash physics), 8 (gun sounds) and 13 (status)
     in `transformer-character-animation`, then rsync it to the robot repo's `docs/devlog/skill/
     transformer-character-animation/`, rebuild the `.skill` zip (`zip -q -r -X -D`, 104 files, no folder entries), run that repo's
     `docs/devlog/check_devlog.py --extra .devlog_tools/private_literals.txt`, and push with `push_batches.sh`.
- **DONE 1:42 AM: the crash round** (`docs/briefs/p47_crash.md`; script `Tools/workflows/robotjet_p47_crash.js`; workflow
  `wf_<run id>`): p47_crash (impact physics bounce, back-first fall, quick transform, ragdoll preferred, fallback by 10:30 PM)
  || p48_audio_int (import the P48 sounds + metal-hit cue + pitch randomisation + real ricochets) -> check_v11 + v11 takes ->
  repair + recheck v12 only if needed. Journal: `<the lead session's transcript>/
  subagents/workflows/wf_<run id>/journal.jsonl`; agents write `docs/status/<role>.md`. A NEW session cannot resume this run
  (resume is same-session only): read the status files + `git log`, then re-run only the missing roles with the same prompts
  (copy them from the script) or the whole script if nothing landed.

## 4. What was left on Sat 1:49 AM, in order (a record; what happened next is in section 7)
1. (done) v10 re-check read: no regressions; JC's excluded items stay open (section 6).
2. Read the P48 sound result (and its review). Send JC the demo `SourceArt/audio/demo_p48_guns.m4a` (SendUserFile, < 30 MiB) with
   one line on what plays when — nobody here can hear, his ear decides.
3. (done 1:42 AM; v12 re-check PASS) The crash round: `Workflow({scriptPath: "~/RobotJetWorld/Tools/workflows/robotjet_p47_crash.js"})`
   (p47_crash || p48_audio_int -> check_v11 + capture -> repair + recheck only if needed). Ragdoll is preferred (JC P47); if it
   is not stable by ~10:30 PM the brief says to ship the same physics kinematically and say so.
4. (done 1:45 AM) Package: `Tools/package/package_mac.sh p48` (background; poll
   `Saved/PackageLogs/p48.status` for `DONE rc=0`), then `Tools/package/finish_app.sh --clean`. Verify: codesign OK, a short
   windowed launch works.
5. NEXT: open it for JC when he is back (screen unlocked): make sure no old copy runs (`ps -axo pid,command | grep RobotJetWorld.app`; quit only that pid), `open
   ~/RobotJetWorld/Build/RobotJetWorld.app` (full screen works when the screen is unlocked; the backup is
   `Build/Play Robot Jet World (windowed).command`). Check the controller: `system_profiler SPBluetoothDataType | awk '/^      (Connected|Not Connected):/{s=$0} /Xbox Wireless Controller/{print s}'`
   prints the section it is listed under ("Not Connected:" at 7:45 PM = switched off): ask JC to press the Xbox button, then re-check.
6. (done 1:47 AM: Chapters 5-6, media, timeline, totals) Devlog: finish Chapter 5 in `docs/devlog/DEVLOG.md` (marked IN PROGRESS), add Chapter 6 for P45-P49 (crash physics, ragdoll,
   gun sounds), MEDIA_INDEX rows (+ before/after: the waving arm `Saved/Capture/v7_takeD_combat.mp4` ~12.9 s vs the new aim
   camera; crash camera pair already added), TIMELINE, the at-a-glance totals; run
   `python3 docs/devlog/check_devlog.py --extra .devlog_tools/private_literals.txt` (must print OK); commit.
7. Report to JC: what changed since he played (controls, no sway, falls, easy jet, combat, enemies, rolls, crash physics, gun
   sounds), the phone videos (`*_phone.mp4` <= 28 MiB) via SendUserFile, credits (Tripo 215 in P44: 1,115 -> 900; ElevenLabs:
   3,332 in P40-P41, 600 in P44, P48 from SOURCES.json), open items (section 6), and time + tokens:
   `python3 session_stats.py <transcript> --since 2026-11-27T02:37:00Z` (lead transcript
   `<the lead session's transcript>/`; add a new session's transcript if one
   took over).
8. Update the project memory file and this HANDOFF.

## 5. Rules (JC's and the project's)
- Engine work only through `Tools/ue` helpers (exclusive project lock: `ue_lock.py --wait N` exits 75 when busy; memgate checks RAM);
  run long jobs in the background and poll; commandlets need `-AllowCommandletRendering`, never `-nullrhi` for materials/landscape.
- Never `pkill` / `killall` by name; stop only PIDs you started (two past incidents). Never touch JC's own Blender.
- Commit only your own files with explicit paths. Never print keys (ElevenLabs key: Keychain helper, see `Tools/audio/gen_p44.py`;
  Tripo: never read `~/.tripo/config.json`).
- Devlog after every milestone; the devlog folder may be shown on YouTube: no emails, user paths, IDs, keys, IPs.
- Review / check / critic agents run on Opus. Headless rules are not enough: verify motion on RENDERED runs (fix round 2 lesson).
- JC wants: game feel like a normal third-person game, no body sway, natural animations, easy flying, physics that makes sense.
- End every task report with time + token stats. Phone files <= 30 MiB. Do not re-ask questions JC passed over (the v5.3 4K of the
  film; Q2-Q6 of SPEC section 0.1).
- Credits: Tripo only for JC-requested work (P44 cap was 230); ElevenLabs / Higgsfield allowed for sounds (P41).

## 6. Known open issues (JC chose to leave these for now, P46: "only include the crash")
1. After a punch-combo knockdown the downed enemy lies at the player's feet and gets up into him (bodies overlap).
2. Heavy landings: the crossfade drags the reach foot (~0.8-2.1 m).
3. Enemy jets can wait long between attack runs (38 s gap seen in `first_minutes`).
4. Smaller: standing-punch footwork slides 48-61 cm; get-up-to-walk hand-off slides ~0.5 m; frame time at 3456x2234 windowed p95
   17.9 ms (city roof views); rule 22 does not judge water falls; rules 25 / 26 use projected boxes (approximate).

## 8. Second transformer: the Miami Blue Lamborghini (started Sat Nov 28, JC's P56-P58) - v0 Sun Nov 29 (P64); FINISHED TO THIS STAGE Mon Nov 30 (P68-P71)
JC asked for a Lamborghini that transforms into a humanoid robot, added to this game next to the jet robot, with the transformation
in stride (P58). The whole pipeline lives OUTSIDE this repo until the game step: START `~/MiamiBlueTransformer/STATE.md` (credits,
approvals, running workflows, next step) and the spec `~/MiamiBlueTransformer/12_game/spec/SPEC_LAMBO.md`. Game-side work so far:
phase 0 baseline (`Tools/test/suite_jet.txt`, `golden_diff.py`, `docs/status/lambo_phase0.md`), phase 0b seeded bot-run RNG
(`6f8f7cf`, `docs/status/lambo_phase0b.md`), phase 1 C++ seams (`7effff9`..`8412c71`, `docs/status/lambo_phase1.md`; jet
bit-identical 58/58 + 3 renders). Golden set `Saved/RJTest/golden_jet/` (re-made from p1b, D38; backup in
`~/MiamiBlueTransformer/12_game/golden_jet_backup/`, pre-phase-1 set in `.../golden_jet_p0b_a/`). From phase 2 on the car work
lives on branch `lambo` (master = 8412c71 stays shippable); merge at the G2 checkpoint.
The jet's behaviour must stay unchanged (the 58-scenario suite + golden CSV diff gate every car change). Devlog: Chapter 7.
**Final state (Sun 2:55 PM, JC's P64: wrap up, no more checks):** the real Lamborghini is in the game as v0 on branch `lambo`
(f1743f0): `-rjchar=car` or `Play Lamborghini (dev build).command`; robot on foot (5 retargeted moves + stand-ins), round 8's jump
fold, Drive on the real car, the hop unfold. Status + re-run commands: `docs/status/lambo_ingame_v0.md` (game),
`lambo_export_v0.md` (export r8B), `lambo_p10.md` (fold master), `lambo_p2.md` (retarget). To change the fold later: build a chain
round, run `Tools/blender/car/master/car_master.py <chain> --out <dir>`, re-export with `Tools/blender/car/export/run_car_export.sh`,
re-import with `Tools/ue/content/import_car_robot.py`. Open list: DEVLOG Chapter 7 "Wrap-up". Unchecked: the jet's 58-scenario gate
after 0094e0a and f1743f0 (car-only branches). GitHub (private): https://github.com/jc-able/robot-jet-world (`master` = jet, `lambo` =
car, not merged).

**Finish round (Mon Nov 30, P68 "Go ahead and complete the project." -> P71 "Focus only on this issue and then wrap it up"):**
plan, roles, file owners and contracts in `docs/briefs/lambo_finish/PLAN.md` (+ `BASE.md`: the agents' rules, incl. hidden AND silent
runs, P60 / P69); one status file per role in `docs/status/` (`lambo_sound`, `_moves`, `_look`, `_world`, `_fold9`, `_carmesh`,
`_clips`, `_transforms`, `check_lambo_final`, `lambo_repair_cpp`, `lambo_midlook`). The game's fold export is `r9D` (351 bones;
robot 43 -> mid3 34 -> car 32; 6 transform clips incl. `A_UnfoldFall`); `Tools/ue/content/reimport_car.sh r9D` re-imports it with
the patch steps (round tyres + glass, `patch_tyres_glass.py`; the in-between model's colour pass, `patch_mid34_look.py`). Gates:
`Tools/test/gate_tf.sh <prefix> all` (rule J 58/58 + jetdef 5/5 + the car suite, 66 items). Shared-code change told to JC: the jump
lifted the body twice at take-off (a one-frame limb pop); fixed, so the jet now jumps 26 cm lower (D70).

## 7. Progress log (newest last; add a line at every milestone)
- 7:30 PM — HANDOFF written. v10 re-check and P48 sounds running; crash round prepared (brief + workflow script), not started.
- 7:34 PM — HANDOFF, briefs, crash workflow script, devlog P45-P50 + Chapter 5 (in progress) committed (`345e0d9`); project memory points here.
- 7:44 PM — P51 skill-update workflow started (`wf_<run id>`).
- 7:49 PM — P48 sounds done (`7ab8962`, review pass), demo sent to JC; crash brief item 4 (audio) extended with the review's findings.
- 8:00 PM — transformer skill updated (film v5-v5.3 + step 12 playable in Unreal), reviewed, fixed, mirrored, pushed (`80d79d0`); game devlog Tripo total corrected to 255.
- 8:22 PM — v10 re-check done (no regressions, only JC's excluded items open); crash round started (`wf_<run id>`). Usage 92 % weekly.
- 1:42 AM — crash round done: v11 check failed (every fall looked the same: an extra sideways brake; a pad-test regression;
  metal clangs on dead targets), repair fixed all three, v12 re-check PASS (58 headless + 22 renders, 0 FAIL). No ragdoll was built
  (physics computed in code; JC's "if possible"). Takes `Saved/Capture/v12_take{D,E,F}_*.mp4`. Gun sounds imported (`a0ca079`).
- 1:45 AM — app packaged (`RJ_MIN_FREE_GB=20 Tools/package/package_mac.sh p48`: only 28 GB free, the script wanted 30) +
  `finish_app.sh --clean`. 1:47 AM devlog Ch 5-6; 1:48 AM skill status pushed (`1c699ee`). Weekly usage 94 %.
- LEFT: open the app for JC (step 5), final report with stats (step 7), and JC's follow-ups (a real ragdoll if he wants it; the
  three items he left open, section 6).
- 7:40 AM Sat — P52 ("make sure skill is updated and devlog is documented"): docs workflow `wf_<run id>` (devlog_complete || skill_final -> critic); status files `docs/status/devlog_final.md`, `skill_final.md`, `docs_critic.md`.
- 7:57 AM Sat — P52 docs done: game devlog complete (P39-P52 re-checked, Q01-Q04 in their chapters, D28-D32, outline, phase table, 11 clips incl. a same-view crash before/after); critic fixes applied (no-ragdoll told as a skipped preferred option, honest numbers). Skill final + pushed (robot repo). Game repo has NO remote: the devlog is committed locally only.
- 9:26 AM Sat — P53: game opened full screen for JC to test (pid 83337), Xbox controller connected. Next: his test notes.
- 9:29 AM Sat — P54: JC closed it by accident; reopened (pid 83454), controller connected.
- 9:35 AM Sat — P55: camera up/down flipped for the right stick + mouse (`5e78616`; jet aim / left-stick pitch unchanged); probe_pad + probe_kb 0 FAIL; app re-packaged (p55) and reopened (pid 84834), controller connected.
- 11:15 AM Sat — P56-P58: Lamborghini transformer started outside this repo (see section 8); phase 0 baseline running.
- 1:17 PM Sat — Lambo phases 0b + 1 done (jet identical); branch `lambo` created; next: phase 0.5 tables, proxy car, spec v2.3, fold proofs P1/P2.
- 5:40 PM Sat — P60: no more windows on JC's screens from test runs: `-log` removed from Tools/ue/run_game.sh (5:27 PM); render runs pass `-rjhidewin` (game windows transparent + click-through + no Dock icon; `RJ_SHOW=1` shows them); commit 3077744.
- 8:10 PM Sat — P60 final: render runs launch via Tools/ue/ue_hidden.sh (injects Tools/ue/hidewin/libRJHideWin.dylib: window alpha 0 from process start; no blink); `RJ_SHOW=1` shows the window; commit 1a6584d.
- 2:35 AM Sun — Lambo: drive on the proxy car done through repair 3 (jet 58/58 identical, car suite 928 results 0 FAIL); the fold is JC's jump (P61/D53); game master `Tools/blender/car/master/car_master.py <chain_dir> --out <dir>` (docs/status/lambo_p10.md).
- 1:20 PM Sun — Lambo jump fold rounds 6-8 done (all rules pass; a WIP clip went to JC 11:25 AM); the in-between models still read as a jumble for ~0.25 s at real speed. Round 9 (`wf_<run id>`, D58) tries 2- and 3-model folds.
- 1:45 PM Sun — Lambo character v0 (`wf_<run id>`): P11 export + P12 retarget (26 clips, shoulder-pod fix) + P13 Unreal import on round 8's fold, re-runnable on the final fold; status docs/status/lambo_export_v0.md, lambo_p12.md, lambo_p13.md.
- 2:55 PM Sun — P64: Lamborghini v0 in the game (`f1743f0`, launcher in the repo root); round 9 + checks stopped; devlog Ch 7 wrap-up; repo pushed to GitHub (private `jc-able/robot-jet-world`).
- 3:00 PM Sun — P65: the Lamborghini v0 opened full screen for JC to test.
- 5:35 PM Sun — P66-P67: a new session found the project from these docs and fixed them: DEVLOG Chapter 7 had been written inside
  the hidden chapter template, so GitHub did not show it (moved out); stale headers refreshed (this file, the devlog README, the
  at-a-glance table, TIMELINE's phase table); P66-P67, Q06 and D61 logged; pushed to `lambo` only (`master` keeps its older
  devlog until `lambo` is merged).
- 10:30 AM Mon Nov 30 — P68 "Go ahead and complete the project.": the Lambo finish round started (SPEC_LAMBO phases 3-7, round 9
  decided, merge into `master`). Plan, roles, file ownership and contracts: `docs/briefs/lambo_finish/PLAN.md` (+ `BASE.md`, the
  shared agent rules); each role writes `docs/status/lambo_<role>.md`. Wave 1 (background agents of the lead session): moves,
  fold9, sound, look, world.
- 1:15-4:00 PM Mon — wave 1 done (sound, moves, look, world, fold9 -> round 9 / r9D); carmesh (tyres, glass) and clips done; transforms
  (the C++: air unfold, the fold landing keeps its speed with sparks, stage fades, camera, V12, lamps, deny, cruise / run-hold) done
  at 4798682, gate: rule J 58/58, car suite 66 items 0 FAIL.
- 4:15 PM Mon — P69: every agent game run silent (`-nosound` in run_game.sh render + ue_hidden.sh, 30110f8).
- 5:13 PM Mon — independent check: FAIL (`docs/status/check_lambo_final.md`): the fold's middle (5-9 frames of a grey chassis) + 11
  smaller findings.
- 5:53 PM Mon — P71: only the fold's middle, then wrap up. Code repairs stopped and parked as a patch (00615ad); the in-between
  model recoloured (5417f19, b63ad80: light-grey pixels 1.03 % -> 0.09 %).
- 6:25 PM Mon — devlog Chapter 8, this file; `lambo` merged into `master`, both pushed.
