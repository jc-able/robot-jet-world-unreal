# Brief: fx (Niagara effects in a side project, copied into the game later)

Read first: `docs/SPEC.md` v2 sections 0, 7; `docs/INTERFACES.md` A, F (the system list and user parameters);
`docs/reference/char_export_test.md` (burner rebuild numbers from `ultra_fx.afterburner`) and `docs/reference/world_sound.md`
(effects section: dust, sparks, crack, debris, jet wash with colours, sizes, lifetimes). `docs/reference/ue_python.md` item 8:
Niagara can be authored headless through `unreal.ToolsetRegistry.execute_tool('NiagaraToolsets.NiagaraToolset_System', <Tool>,
json)` (enable NiagaraToolsets + ToolsetRegistry), saving to finish the compile, or by duplicating engine templates. JC's earlier
game built Niagara systems from Python specs: `~/Documents/Unreal Projects/MegaJamPerspectiveRunner/Tools` and
`~/PerspectiveRunnerBuild/ue_work/Tools/story/` (`fx_specs.py`, `fx_build.py`) — READ ONLY; reuse the approach.

## Deliver
1. Side project `~/RobotJetWorld_fx/` (Blueprint-only, UE 5.9; plugins Niagara, NiagaraToolsets, ToolsetRegistry,
   PythonScriptPlugin, EditorScriptingUtilities); every asset under `/Game/RobotJet/FX/`.
2. Systems (INTERFACES F) scaled for an 8 m robot and an 8 m jet: `NS_Afterburner` (mesh cone + hot disc + light; Level 0..2.6,
   Throttle 0..1; flicker, length jitter, shock diamonds every 0.9 m, end-on dimming; exhaust along local +X), `NS_FootDust`,
   `NS_SnowPuff`, `NS_Splash`, `NS_Wake`, `NS_LandDust` (Scale), `NS_Debris` (Scale; chunky meshes, ballistic, one bounce),
   `NS_Sparks` (Rate; velocity-aligned, 3400 -> 1100 K blackbody, gravity, bounce), `NS_ScrapeSparks`, `NS_JetWash` (Strength,
   bWater -> spray), `NS_WindLines` (Speed), decal material `M_Crack`.
3. A preview per system (commandlet rendering on, never -nullrhi; or a scene capture) in `Tools/fx/preview/` (<= 1280 px), and
   `Tools/fx/README.md`: systems, user parameters, attach points, and the exact .uasset files to copy into the main project's
   `Content/RobotJet/FX/`.
4. `Tools/fx/build_fx.py` (re-runnable spec -> assets).

## Rules
- Only your side project and `Tools/fx/`; never open or write the main project.
- Engine runs: `UnrealEditor-Cmd <your uproject> -run=pythonscript -script=<abs> -unattended -AllowCommandletRendering -stdout`,
  gated `Tools/memgate_opt.sh run --need 12 -- ...`; background + .pid; poll briefly; stop only
  your own PIDs. DDC path under 119 characters. Delete-and-recreate of an asset in one session needs referencers removed and
  `unreal.SystemLibrary.collect_garbage()` first (or it crashes on save).
- Images you Read: <= 1600 px, <= 15. Write a simple complete version early, then iterate. Structured report at the end.
