# recheck_v12 status (independent re-check + v12 capture after the P47 repair)

Updated: Sat Nov 28 2026 ~01:50 EST. State: DONE. Verdict: PASS for the v11 findings 1-6 (ragdoll not built: brief item 4 allows
the kinematic fallback; reported open). Full write-up: the v12 section at the top of `Saved/Capture/README.md` (Saved/ is git-ignored).

## Done
1. Build current: dylib 23:50:27 > newest Source file (RJTuning.h 23:50:12), Source clean at HEAD 5ac9187; no rebuild.
2. Headless suite `v12s` (58 scenarios, list Saved/RJTest/v11s_list.txt): check_rules 0 FAIL (rule 24 43/43, probe_pad worst
   12.1 cm; rule 27 11/11). Report Saved/RJTest/v12s_rules.txt (copy Saved/Capture/v12/v12s_rules.txt).
3. 22 render runs (crash matrix game + side camera, stick, old crash_terrain, combat, start / rev / pad / first_minutes): check_rules
   0 FAIL on all CSVs (Saved/Capture/v12/v12_render_rules.txt). Crash numbers equal headless; first_minutes equal to v11.
4. Findings: (1) crash fall by speed fixed by every measure the finding used (horizontal speed +1 s head-on 3.9 / 6.4 / 9.2 m/s,
   60 deg 40 / 67 / 92; braking beyond drag <= 0.3 m/s^2; path 11 / 18 / 26 deg from vertical; touchdown 22 / 33 / 44 m out) - residual:
   poses at the same time after the hit still look alike at 145 vs 234 m/s from ~+2 s; (2) probe_pad 12.1 cm (v11 51.7);
   (3) slides 0.7-25.4 m growing with speed; (4) terrain skim lies back, limbs trailing 37 % (v11 8 %), old crash_terrain 0 %;
   (5) 0 metal hits after a kill (v11 73 / 2 / 1); (6) rule 27 PASS on all crash renders, side terrain camera 0 deg/s.
5. Takes: Saved/Capture/v12_takeE_crash_physics.mp4 (65.5 s, phone 26.2 MiB), v12_takeD_combat.mp4 (48.8 s, phone 26.3 MiB),
   v12_takeF_first_minutes.mp4 (87.0 s, phone 25.9 MiB; gameplay identical to v11 F). Sheets Saved/Capture/v12/sheets/, review
   videos v12/review/, analyses v12/analysis/. All render frames deleted (disk 28 GB free).

## Open (for the lead / JC)
Ragdoll not built; crash pose similarity at high speeds (JC's eye on take E); old crash_terrain limbs 0 % trailing + rule 27 n/j on
short skims; take D AAC peak -0.2 dBFS; v11 carry-overs (hitscan clang ahead of the tracer, enemy burst tail, crash_fall loop not
logged, enemy ambient loops) and JC's excluded items.

## Resume / repeat
README v12 "To repeat". Tools (not committed, in Saved/Capture/v12/tools/): proc_run.sh, post_v12.sh, review_mp4.sh, auto_proc.sh,
speed_diff_v12.py, dead_hits_v12.py, touchdown_pop_v12.py, case_crop_sheet.py, make_crash_sheets.sh. Driver Saved/Capture/v12_driver.sh.
