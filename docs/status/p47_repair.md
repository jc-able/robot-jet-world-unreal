# p47_repair status (repair round after check v11; JC P46 / P47 / P48)

Updated: Sat Nov 28 2026 ~00:15 EST. State: DONE. Commits c5bf3cf (repair), a1e3cc7 (limb shock tuning), + this status /
cpp_interfaces verification note. Final build r47b12: headless suite r47s3 58 scenarios 0 FAIL; renders r47r2 (crash matrix game +
side camera + stick) 0 FAIL; renders r47r (build r47b11; probe_pad, jet_guns_target, blaster_aim, blaster_hip) 0 FAIL.
Evidence sheets: Saved/Capture/r47/ (render frames deleted for disk space; CSVs + cue logs in Saved/RJTest/r47r*_*).

## Fixed (numbers: docs/build/cpp_interfaces.md "P47 repair")
1. Crash fall the same at any speed (high): CrashDragH 2.0 -> 0 (air drag only), restitution 0.144 / 0.77, limb shock 0.14
   with tau 0.4 + 0.008 |v_n|. Horizontal speed 1 s after the hit head-on 3.9 / 6.4 / 9.2 m/s (v11 0.7 / 1.2 / 1.8), 60 deg
   40 / 67 / 92 (v11 7 / 13 / 19); touchdown head-on 22 / 33 / 44 m out, 60 deg 156 / 248 / 328 m along the wall; head-on limb
   motion 1.40 / 1.77 / 2.41 m/s (v11 1.24-1.36); travel 12 / 19 / 26 deg from vertical (v11 0-1).
2. probe_pad rule 24 regression (high): lifted catch-up step in TickFootLock (locomotion only), release next frame: 12.1 cm (v11 51.7).
3. No slide from 100 m (medium): slide decel 0.6 g + 0.03 v^2, no 18 m/s cap: head-on 0.6 / 1.4 / 2.6 m, 60 deg 17 / 23 / 25 m.
4. Terrain skim upright (medium): back 22 deg below the travel, align to 50 deg, spine across the travel, skim limb drive, TORSO
   reference 0.02 s after the unfold: back vs travel median 36.5 deg (v11 49), all 4 limbs behind the torso 37 % (v11 8 %), rule 27
   (f) 30/30.
5. Dead-target metal hits (medium): Hitscan ignores dead / hidden characters: 0 metal hits after the kill (render jetguns / aim /
   hip; v11 73 / 2 / 1).
6. Rule 27 (h) / (i) (medium): limb hand-over smoothstep 0.4 s (max limb speed over the torso 24-25 m/s, v11 30.0); -rjdbgcam keeps
   CrashCamYaw (side terrain render camera 0 deg/s, v11 709).
7. Rule 27 rebased: (a) new constants, (c) air-drag path, (f) ground reference + align frames judged, (h) settle by slide time,
   new (k) speed shows in the fall.

## Not done
- Ragdoll (P47 "if possible"): not built. The brief's own rule (ship kinematic if a stable ragdoll is not working by 10:30 PM)
  had already applied when this round started (23:00). Plan for a later round in the final report.
- Terrain skim: one forward hand stays within ~0.6 m of the torso plane (geometry: the torso leans only ~45 deg back from a
  horizontal travel so the back can land first).

## Resume
Build: Tools/ue/build_editor.sh <tag>. Suite: Tools/test/run_scenarios.sh <p> $(cat Saved/RJTest/v11s_list.txt).
Renders: Tools/test/r47_renders.sh <p> "<name>|T|-rjbot=<scenario> -rjquit=<s> [-rjdbgcam=90,4500,-8]" ...
Sheets: Tools/test/r47_speed_sheet.py <shots dir> <csv> <out.png> (cases x times after the hit). Evidence: Saved/Capture/r47/.
Per-case crash table: python3 Tools/test/rules_p47_crash.py <csv>; independent: Tools/capture/crash_v11.py <csv>.
