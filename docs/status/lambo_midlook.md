# lambo_midlook: the fold's / unfold's middle must not look like a torn car (Lambo finish round, wave 3b, role "midlook") - Mon 2026-11-30

Brief: `docs/briefs/lambo_finish/midlook.md` (+ BASE.md, PLAN.md); the lead's 17:45 (JC's P71: this is the project's last open work)
and 18:00 notes (Unreal: only what changed; renders with `render_tf.sh` like the transforms role's rtf3 = the before; 12 GB disk floor).
Problem: the check's failure 1 (`check_lambo_final.md`). Evidence: `~/MiamiBlueTransformer/12_game/midlook/`.

## Verdict: PASS - the colour pass is enough (no r9E, no motion change)
Stage 34 (mid3) alone now reads as the Lamborghini's blue panels and dark mechanics; in the 34 + 32 overlap the parts that poke
through the car body are the body's own blue (or dark where the car is dark): no grey chassis, no pale engine part, no white /
light-grey chunk (the white "skull" C3_007 and the grey door frames are gone). In the game, at real speed, chase camera, every frame:
light low-saturation pixels in the frames that draw stage 34 fall 8-20x to the level of the robot and car frames (table below).
The robot (43) and the car (32), the motion, the clips, meshes, skeleton, seams and the swaps' both-solid frame are untouched.

Commits: `5417f19` (the patch tool, look_car.py stage-34 entries, reimport_car.sh patch step, report) and the commit after it
(look_car.py `mid34` step; the two new textures + MI_Car34 / MI_Graphite34 in Unreal; the reports; this file).
**r9D is in Unreal** with the stage-34 look (look step only, 18:02; no re-import: the patch changes no FBX).

## What changed
1. `Tools/blender/car/export/patch_mid34_look.py <tag>` (new; textures only):
   - Found offline first (my ray-cast chase views of the r9D master, every pixel traced to its part / slot / texel): the grey and
     white are mid3's OWN Tripo texels (slot MS_Car34; parts C3_001 / 038 / 021 / 083 / 054 / 035, the white C3_007). At the
     34 <-> 32 meeting (the sidecars' both-solid key) 44 % of the visible pixels are mid3 poking through the car body, and mid3
     lies on the car's skin (58 % of its triangles within 3 cm; fold L / R identical within 0.3 cm, the fall 1.5 cm, unfold R / L 1.4 cm).
   - Blender (`-b` on `<tag>/_input/car_master_p10.blend`): every texel of the 34 atlas (2048 grid: 2.18 M texels, 38,560
     triangles) placed in 3D at the fold's (A_FoldDrive_L 34>32, frame 199) and the unfold's (A_UnfoldRun_R 32>34, frame 538)
     meeting; the nearest point on the car (BVH): signed distance, the car's UV and face normal -> `patched/mid34/texels.npz`.
   - python3: a texel on / outside the car's skin (signed distance > -2 cm, ramp from -4 cm) takes the car's colour class there:
     Miami Blue where the car is painted (the car's 5.3 class map, 3x3 majority) and where it pokes OUT (> 1 cm) of a dark upward
     face that is not glass / tyre / rim (the louvres: a dark chunk through the blue cover reads as a hole); else dark graphite.
     Inside the car (engine bay, chassis): pale / grey texels (not paint, V > 0.28, sat < 0.45) and the graphite section
     (M_Graphite_Mech_34) -> dark graphite. Miami Blue = hue 188.2, sat 0.97, V by mid3's own luminance rank (0.22 / 0.357 / 0.725 /
     0.953 / 0.98 at rank 0 / .1 / .5 / .9 / 1 = the car's paint); dark graphite = the look role's tint, V 0.07 / .10 / .16 / .24 / .28.
     The 5.3 mask follows (paint / graphite class). Gutters grown 8 px. -> `T_CarLook34_mid_basecolor.jpg` (4096, q95),
     `T_CarLook34_mid_mask.png` (2048), `mid34_report.json` (inputs' sha256, every number), `uv_decision.png`.
   - Texels: 888,548 pale -> 18,049 (0.2 % of the covered atlas); 1.98 M -> Miami Blue, 5.94 M -> dark graphite.
2. `Tools/ue/content/look_car.py` (stage-34 entries only): LOOK["mid34"]; `mid34_report()` (the patch counts only when it was made
   from this export: sha256 of T_MS_Car34_basecolor.jpg / _mask.png and of both outputs); steps tex + mis put both textures on
   MI_Car34 AND MI_Graphite34 (else the old look); new step `mid34` = ONLY those two textures + two instances (what ran today:
   `RJ_LOOK_STEPS=mid34,verify`); verify reports them.
3. `Tools/ue/content/reimport_car.sh`: its `patch` step runs both halves of the patch first (a future export keeps the look).
4. Unreal (18:02): new `/Game/RobotJet/Car/Materials/Textures/T_CarLook34_mid_basecolor`, `T_CarLook34_mid_mask`; MI_Car34 and
   MI_Graphite34: BaseColorTex / MaskTex -> them (scalars unchanged). Nothing else written.

## Numbers in the game (before = the transforms role's rtf3 renders = r9D as the check saw it; after = mine, same tool and settings)
`Tools/test/render_tf.sh mla <midlook/after> <scenario>:<quit>:T:car:0.0167` (RJ_RES 960x540, hidden, silent, every frame at 60 fps,
H.264 crf 28; frames deleted after the MP4). Rendered runs are paced by real frames, so each moment is matched on the transform
clip's clip_t (the after's fold came 26 frames earlier, its 16 m/s unfold 10 frames later). Metric (`midlook/tools/mp4_moments.py`,
`ml_metrics.py`): the subject's silhouette (not floor, not sky, not HUD; 2 px in from its edge), shares of its pixels:
light = sat < 0.20 and V > 0.50 (light grey / white), grey = sat < 0.20 and V 0.30-0.50, paint = hue 165-215, sat > 0.45, V > 0.25.
Frames that draw stage 34 (alone or in an overlap):

| moment | frames | light % mean (max) before -> after | grey % mean (max) before -> after | paint % | light+grey px |
|---|---|---|---|---|---|
| fold L 16 m/s (car_fold_run_L) | 7 / 7 | 1.03 (1.77) -> **0.09 (0.14)** | 4.52 (6.55) -> **2.22 (3.01)** | 12.9 -> 33.9 | 12,940 -> 5,504 |
| unfold 16 m/s (car_fold_run_R) | 11 / 11 | 0.83 (1.90) -> **0.06 (0.14)** | 3.51 (6.21) -> **1.83 (2.84)** | 10.6 -> 24.4 | 20,942 -> 9,177 |
| unfold 38 m/s (car_fold_run_L) | 7 / 7 | 0.80 (1.82) -> **0.04 (0.09)** | 3.80 (4.82) -> **2.17 (3.41)** | 9.3 -> 25.4 | 10,246 -> 5,071 |
| unfold 97 m/s (car_unfold_97) | 7 / 7 | 0.70 (1.36) -> **0.08 (0.17)** | 3.39 (4.60) -> **1.43 (2.08)** | 8.8 -> 25.7 | 4,645 -> 1,860 |
| fold R 16 m/s (car_fold_run_R) | 8 / 8 | 1.07 (1.79) -> **0.34 (1.84)** | 4.93 (10.1) -> **4.12 (9.29)** | 14.2 -> 33.5 | 16,619 -> 12,363 |
| air unfold 40 m/s (car_unfold_air) | 12 / 12 | 0.13 (0.56) -> 0.12 (0.72) | 2.14 (4.46) -> 1.20 (3.47) | 2.7 -> 6.6 | 2,942 -> 1,661 |

Reference (the same runs, frames with only the robot or only the car): robot light 0.20-0.35 % / grey 3.3-3.8 %, car light
0.05-0.10 % / grey 1.5-2.6 %. Fold R's maxima are its first fade-in frames (stage 34 / 32 dithered at 0.29 under TSR: a motion
ghost against the floor, in the before too at 0.33: grey 10.1 %); its frames at full opacity are 0.04-0.23 % light. The air unfold
is seen from below / behind and was already dark (its light % are specular highlights on the blue).
Sheets (BEFORE row over AFTER row, every frame, the same clip_t): `midlook/sheets/foldL_mid_before_after.jpg`,
`unfoldR16_mid_before_after.jpg`, `unfoldL38_mid_before_after.jpg`, `unfold97_mid_before_after.jpg` (the four moments), plus
`foldR_mid_before_after.jpg`, `unfoldair_mid_before_after.jpg`. After MP4s + render_tf sheets: `midlook/after/`.
Offline (unlit basecolor, 9 chase views + 3 of the air unfold): mid3's light / grey pixels 0 after (`midlook/data/views_*`).

## Unchanged (checked)
- Robot 43 / car 32 materials: look_car verify before (14:07) vs after (18:02): MI_Car43, MI_Car32, MI_CarLamp, MI_CarGlass,
  MI_CarTyre identical (parent, scalars, vectors, textures); the car master and the jet master signature identical; mesh slots
  identical. In the renders the robot-only / car-only frames keep their numbers (fold L robot paint 19.6 -> 19.1 %, light 0.34 ->
  0.35, grey 3.37 -> 3.32; car paint 40.7 -> 41.9 %, light 0.07 -> 0.05, grey 2.63 -> 2.58; unfold 16: car 42.3 -> 41.9 %, robot 14.0
  -> 13.7 %; `data/stage_diff_*.json`; the pixel difference there is below one frame of motion, the floor behind differs because
  the runs transform at different places).
- StageFade on every slot of every stage mesh: true (SK_CarStage34's MS_Car34 and M_Graphite_Mech_34 included).
- Jet: `git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` empty.
- Clips / meshes / skeleton: no .uasset under Anims, no SK_* / SKEL_* changed; clip check re-run 18:11 (`clipcheck_ue_car_robot.py`):
  worst part 0.0092 cm <= 0.1, 8 clips, pass (= the clips role's). Seams: the fold / unfold seams 0.000 cm and the junctions are
  the export's clip data, byte-identical (SourceArt/car/export/r9D/clips, loco: no change).
- rules_car on the after CSVs: rule 31 (the swaps' both-solid frame) PASS on fold_run_L (4 overlap windows), fold_run_R,
  unfold_air, unfold_97; 30, 39t, 44, 7, 14, 28, 33 PASS. Two FAIL rows that are the harness, not the look: fold_run_L 10r (my run
  stops at 11.6 s to spare the disk, before the run-hold after the 38 m/s unfold; rtf3's 16.7 s run passes it); unfold_air /
  unfold_97 42k "t=0.583 a robot cue in Drive: landing_light" (the bot started at 0.6 s, on the spawn's landing frame, and placed
  the car in Drive on that frame; rtf3's bot started at 0.7 s). Both before any transform; no C++ or clip was changed.

## For JC's video (`~/MiamiBlueTransformer/12_game/midlook/clips/`; 960x540 like the renders, every frame at 60 fps)
- the fold's middle (car_fold_run_L, run -> jump -> fold -> car -> landing sparks): `fold_mid_before.mp4`, `fold_mid_after.mp4`
  (3.0 s real speed, the same moment); `fold_mid_before_025x.mp4`, `fold_mid_after_025x.mp4` (the 0.3 s around the swaps at 0.25x);
  `fold_mid_side_by_side.mp4`, `fold_mid_side_by_side_025x.mp4` (before left, after right).
- the 16 m/s unfold (car_fold_run_R): `unfold16_mid_before.mp4`, `unfold16_mid_after.mp4` (2.5 s), `_025x`, `side_by_side(_025x)`.
- frame windows: `fold_mid_clips.json`, `unfold16_mid_clips.json`.

## What is left
- Nothing for the look. Seen in the after sheets: the overlap frames still show mid3's own SHAPE (blue lumps on the engine cover for
  2 frames); that is geometry (the r9D meeting), not colour, and the lead asked not to go to r9E for small gains.
- Optional: the full `reimport_car.sh r9D` on a later export runs the patch automatically (tested parts: the patch both halves,
  look_car.py tex / mis / mid34 / verify; the full re-import itself was not run today, by the lead's 18:00 note).

## Re-run
    cd ~/RobotJetWorld
    BL="Tools/memgate_opt.sh run --need 6 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1"
    $BL SourceArt/car/export/r9D/_input/car_master_p10.blend --python Tools/blender/car/export/patch_mid34_look.py -- r9D   # ~12 s
    /opt/homebrew/bin/python3 Tools/blender/car/export/patch_mid34_look.py r9D                                               # ~6 s
    RJ_CAR_TAG=r9D RJ_LOOK_STEPS=mid34,verify Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/look_car.py look_mid34      # ~30 s
    RJ_RES=960x540 RJ_MIN_FREE_GB=12 Tools/test/render_tf.sh mla ~/MiamiBlueTransformer/12_game/midlook/after car_fold_run_L:11:T:car:0.0167
    # numbers / sheets / clips (no disk but the outputs): ~/MiamiBlueTransformer/12_game/midlook/tools/mp4_moments.py metrics|sheet|clip
    #   <before mp4> <before csv> <after mp4> <after csv> <clip> <clip_t0> <clip_t1> ... (see its docstring)

## Log
- 17:17 start (HEAD 74fea67, 17 GB free). 17:20-17:40 offline analysis + the colour pass. 17:41-18:00 disk 10-13 GB (JC's
  EZRecording screen recording writes to ~/Movies): no Unreal run. 17:44 commit 5417f19.
- 17:45 lead (P71): the last open work; repair_cpp stopped; 17:59 its tree back at HEAD (only the old `?? Tools/test/__pycache__/`),
  the editor rebuilt at HEAD (rp_head rc 0, 17:55). 18:00 lead: 12 GB floor, look step only, render_tf.sh like rtf3.
- 18:02 look_car.py mid34,verify (0 errors). 18:03-18:08 renders mla_car_fold_run_L (quit 11) / _fold_run_R (14) / _unfold_air (8) /
  _unfold_97 (9): free space 12.1-12.6 GB during them, frames deleted after each MP4. 18:11 clip check pass.
