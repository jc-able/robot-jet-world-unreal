# Brief: m1fix_char (remove the 12 cm height pop between the roof run and the street clips)

You own `Tools/blender/char/` and `SourceArt/character/` (except `loco/`), like char_export (finished; read
`SourceArt/character/README.md` and `verify/clips_log.json`). Its open problem: A_LandRoll's end and the starts of A_FoldLevel_L
and A_FoldDive_L (film frame 522, street gait) sit 12.04 cm LOWER than A_Run's start (roof gait). The game cuts A_Run ->
A_FoldLevel_L/A_FoldDive_L and crossfades A_LandRoll -> A_Run, so the body pops 12 cm.

## Do
1. In `export_clips.py`, bake a vertical offset into `body` (and the feet's ik targets where needed; feet in stance must stay on the
   ground): A_FoldLevel_L and A_FoldDive_L: +12.04 cm at t 0 easing (smoothstep) to 0 by the push touchdown (~0.083 s; both feet are
   in the air until then); A_LandRoll: 0 until the last get-up quick step's flight phase, then easing to +12.04 cm by the clip end so
   its end pose matches A_Run's start height (no foot pushed into or lifted off the ground while planted).
2. Re-export those three clips ATOMICALLY (write `<name>.tmp.fbx`/`.tmp.json`, then rename over the old files), update their sidecar
   centroid tracks, boundaries and foot_flat data accordingly, re-run your verify (sheets + verify.json) and report the new junction
   numbers (A_Run end -> FoldLevel_L start, A_Run end -> FoldDive_L start, A_LandRoll end -> A_Run start: position and angle).
3. Then re-import the character clips into Unreal with the existing content script, unchanged:
   `Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/import_character.py m1fix_char_import` (background; poll its
   `.status`; it takes the project lock and may wait for other agents). Report the import result lines for the three clips.

## Rules
Headless Blender only (`--factory-startup`, memgate `--need 6`), never the Blender with a UI (PID 74017). Don't edit other agents'
scripts. Images <= 1600 px, <= 10 Reads. Structured report at the end.
