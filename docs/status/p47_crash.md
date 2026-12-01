# p47_crash status (crash physics, JC P46 / P47)

Updated: Fri Nov 27 2026 ~9:40 PM EST. State: DONE, committed 061f9b9 (code, rules, docs) + this file. Full headless suite
p47suite2 (58 scenarios = the 52 of rs6 + 6 crash_p47_*): rule 27 PASS on all 11 P47 matrix cases and the 5 older crash scenarios,
check_rules 1 FAIL: probe_pad rule 24 (see Left / open). Renders p47r2 (game + side camera, every matrix case) with sheets in
Saved/Capture/p47/ (README there).

## Decision (ragdoll)
Shipped the brief's fallback: **kinematic physics**, not a Chaos ragdoll. Torso on the item 1 trajectory (CharacterMovement falling +
P47 drag) and the item 3 back-first frame (mesh pivot holds the TORSO bone on the frame, turning about the posed centroid); the four
limbs simulated as damped rotational pendulums driven by the air (stiffness + turbulence grow with airspeed, the impact throws them),
applied in the anim proxy. Ground = A_LandBack + friction slide + A_GetUpBack. No PhysicsAsset was built or prototyped (reasons in
docs/build/cpp_interfaces.md "P47 crash physics"). This is an open item for JC's P47 "if possible, ragdoll".

## Done
- RJTuning.h `// ==== P47-crash` block (category "P47 Crash", `bCrashPhysics` toggles back to the P44 crash).
- RJCharacterCrash.cpp: BeginCrash bounce v' = -e v_n + v_t - dv_t (token p47i=), impact cue gain by speed, unfold at length / 0.26 s
  (token p47u=), CrashP47Air (frame, pivot with rate limit + low-passed torso reference, limbs, ground align), CrashP47Log (token p47=),
  touchdown (token p47td=, actor yaw re-expressed in relative values), friction slide, get-up waits for the slide, secondary thud,
  get-up -> walk as a start from the idle stance with a long eased turn; knockdowns untouched.
- RJMovement: bCrashDrag. RJAnimInstance: CrashLimbW / CrashLimbDirCS hook. RJCharacter.cpp: crash_fall loop, drag reset.
  RJCharacterCamera.cpp: crash framing <= 45 deg/s around CrashCamYaw, the jet view holds its direction in a crash.
  RJCharacterModes.cpp: GetUpEaseLong turn. RJGameModeBotsCombat.cpp: scenarios crash_p47_a0 / a30 / a60 / low / terrain / stick.
- Tools/test/rules_p47_crash.py (rule 27 a-j) hooked in check_rules.py; rules_p44_combat rule 21 defers to rule 27 on P47 crashes.
- Tools/test/p47_renders.sh (game + side camera renders of the matrix).
- docs/build/cpp_interfaces.md section "P47 crash physics" with the measured numbers.

## Measured (suite p47s10, build p47b12/13)
Head-on 80/150/250 m/s: bounce 4.8 / 7.9 / 11.3 m/s, touchdown 8.3 / 9.8 / 11.7 m from the wall foot, drift 0.0 m. 30 deg: drift
2.8 / 7.7 / 14.6 m. 60 deg: drift 19.4 / 38.6 / 60.6 m. Transform 0.27 s. Back-first + limbs trailing 95-100 % of airborne frames.
Camera <= 58 deg/s. Crash -> get-up 7.0-7.1 s from 100 m. Stick get-up hand-off: foot slide 37 cm (was 222 cm), turn 120 deg/s.

## Left / open
- probe_pad rule 24 FAIL (suite p47suite2): foot R slid 51.7 cm at t=62.90 during a walk start that accelerates 1.2 -> 9.9 m/s in
  0.3 s after a 55 deg turn, 12 s after the crash (locomotion code, not crash code). It passed (worst 12.1 cm) with build p47b12;
  build p47b13's get-up hand-off (idle start) shifts the later walk phase so this stance lands mid-acceleration. Likely the
  walk/run blend's 9 %/frame limit lagging a fast acceleration (p46_anim area). rs6 baseline passed at another phase.
- crash_fall loop: played through Audio->SetLoop (TickLoops); the game cue log only lists enemy loops, so it is not verified in a
  log. crash_impact gain measured in p47r2: -4.6 / -2.5 / -0.3 dB at 75 / 145 / 234 m/s; crash_land once; the thud -7.3 dB.
- Chaos ragdoll (JC P47) not done.
- The fall from 100 m looks alike for every impact speed once the horizontal speed has decayed (~1.2 s): the speed shows in the
  bounce distance, the along-wall travel, the hit stop / camera kick and the limb flail right after the hit.
- crash_p47_stick: one locomotion contact slides 17 cm (foot R, first run steps) and the hand-off contact 37 cm (report only).

## Resume
Build: Tools/ue/build_editor.sh <tag>. Matrix: Tools/test/run_scenarios.sh p47sN crash_p47_a0:50 crash_p47_a30:50 crash_p47_a60:50
crash_p47_low:18 crash_p47_terrain:20 crash_p47_stick:22 ; per-case table: python3 Tools/test/rules_p47_crash.py Saved/RJTest/<csv>.
Renders: Tools/test/p47_renders.sh <prefix>; sheets: Tools/test/contact_sheet.py <shots dir> <out.png> --csv <csv> --t0 --t1 --every.
