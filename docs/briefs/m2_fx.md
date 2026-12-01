# Brief: m2_fx (effects fixes after the in-game look)

You own the side project `~/RobotJetWorld_fx/` and `Tools/fx/` (the fx agent built them; read `Tools/fx/README.md`), and you may
run `Tools/ue/content/import_fx.sh <tag>` to copy the rebuilt assets into the main project (it takes the project lock; read the
script first, do not edit it). Read `docs/SPEC.md` 7 and `docs/INTERFACES.md` F.

## Fix (from rendered game runs)
1. **Black smoke:** foot and landing dust render as dark black smoke whenever backlit or in shadow (verifier). Dust must stay
   tan-grey: raise the material's ambient/emissive floor or use a translucency lighting mode that reads lit from behind; clamp its
   minimum luminance near the ground albedo (dust colour (0.42, 0.385, 0.335)).
2. **Dust covering the camera:** at 25-40 m/s landings NS_LandDust/NS_Debris fill the screen for 0.9-1.5 s. Add a camera-distance
   fade in the dust materials (fade out inside ~3-5 m of the camera), cap sprite size and the cloud's rise (the cloud should hug the
   ground, rise at most ~the robot's height), and make `Scale` sub-linear.
3. **Afterburner:** blown out to white in the preview; tune so the colour ramp and shock diamonds read in daylight under the game's
   auto exposure (an orange-yellow core toward a blue-violet tip, as in real afterburners and the film's (1, .58, .28) light).
4. **Grass footsteps:** a light dust/grass-bit puff for PM_Soft (not brown smoke) — a variant system `NS_FootGrass` (add it to
   README and tell the lead the asset path; cpp maps surfaces).
5. Rebuild with `Tools/fx/build_fx.py`, preview (backlit and frontlit views for every dust system, and a camera-inside-the-cloud
   view), then copy into the main project with `import_fx.sh` and confirm 0 load/compile errors.

## Rules
Only your paths (+ the import script run). Engine runs gated by memgate, background, polled; never pkill. Images <= 1600 px,
<= 15 Reads. Structured report.
