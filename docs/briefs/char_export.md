# Brief: char_export (Blender -> FBX character, skeleton and film clips)

Read first: `docs/SPEC.md` v2 sections 0, 1, 3, 4; `docs/INTERFACES.md` A-C; the readers' reports
`docs/reference/char_motion.md` and `docs/reference/char_export_test.md` (they measured everything below).
Start from the proven test exporter `Tools/reference/char_export_test/export_test.py` (688 bones, 0.57 mm match, UE import OK).

## Deliver, in this order (Milestone 1 needs items 1-3 first)
1. `Tools/blender/char/rj_skeleton.py` (within your first ~40 minutes; announce it by creating
   `SourceArt/character/SKELETON_READY` with the module's version): builds the SAME armature and bind pose from master.blend
   for every script: bone names (SPEC 1.1 incl. `ik_foot_l/r` under `root`), rest pose, centimetre units, axis settings,
   helpers to write an action at 120 fps from per-frame bone matrices (Action.fcurve_ensure_for_datablock +
   keyframe_points.foreach_set; layered actions), to compute the visible-surface centroid of the posed robot, and to export an
   animation-only FBX (`export_clip(...)`). Document the API at the top; afterwards add, never change.
2. `Tools/blender/char/export_character.py` -> `SourceArt/character/RJ_Character.fbx` (skeleton + 5 stage meshes + NoseBend
   shape key + named slots) + `textures/` (per stage basecolor, normal, packed mask R rough / G metal / B coat baked from
   ultra_shading's masks) + `materials.json` + `burner_sockets.json`.
3. `Tools/blender/char/export_clips.py` -> `SourceArt/character/clips/<Clip>.fbx + .json`, first the M1 set:
   `A_Run` (1-25 loop), `A_FoldLevel_L` (522-546, ends at jet-solo 545), `A_JetPose` (300), `A_UnfoldFall` (445-464),
   `A_FallPose` (464), `A_LandRoll` (465-522); then `A_FoldDive_R` (61-87) and the two derived variants:
   `A_FoldLevel_R` = W1's chain (61-87) with RIG_WORLD's dive pitch replaced by W3's 8 -> 0 deg lean profile, and
   `A_FoldDive_L` = W3's chain (522-546) with W1's pitch profile; both re-pivoted about the visible centroid so the carrier rule
   holds (char_motion's recipe). Root = carrier rule (SPEC 1.3) with the air-phase centroid held at 400 cm above root;
   `ik_foot_*` keyed to the feet (sole point under each FOOT, on the ground in stance); game-only fixes (a)-(c); every sidecar
   field of INTERFACES C (boundaries with centroid heights on both sides, switch_t, end_body at switch_t, stage intervals from
   the fade edges, events from events.json/timeline.json and the readers' notify tables, NoseBend curve, centroid track,
   foot_flat, push_foot). Export from a 120 fps scene so Interchange samples 120 fps; check frame counts.
4. `SourceArt/character/verify/`: per clip a sheet comparing the re-imported FBX (fresh factory Blender) with master.blend at
   4-6 frames (same camera, <= 1400 px wide; derived clips vs their source with the expected pitch difference) + `verify.json`
   (max vertex error of visible parts per frame, stage visibility per frame, the A_Run loop seam, the A_LandRoll-end vs
   A_Run-start junction, centroid continuity across each boundary).
5. `SourceArt/character/README.md`: files, frame ranges, fixes, derived-clip method, known limits.

## Rules
- Read-only sources: `~/RobotUltraBlender/master/v5_rev5/` and the Blender project on the Desktop (iCloud).
- Headless Blender only: `Tools/memgate_opt.sh run --need 6 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup <blend> --python <script>`.
  Never the Blender with a UI (PID 74017). Long runs in the background with a .pid file in your folder; poll briefly.
- Write a simple complete version early, then improve in small steps.
- Images you Read: <= 1600 px, <= 15 in total. No Unreal launches (ue_content imports).
- Structured report: files, measured numbers, fixes applied, open problems.
