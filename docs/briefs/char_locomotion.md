# Brief: char_locomotion (new clips the film does not have: idle, walk, fall loop, heavy and light landings)

Read first: `docs/SPEC.md` v2 sections 0, 1.3, 1.4, 2.1, 2.4, 2.5, 4 (rule 4); `docs/INTERFACES.md` A, C;
`docs/reference/char_motion.md` (the Tripo run, section 5; the run loop numbers; the landing numbers).
The game needs, looking like the same heavy 8 m robot with planted feet and the humanized core rotation (P37):
`A_Idle` (weight shifts, breathing, small chest turn, feet planted), `A_Walk` (~3.5 m/s, ~0.85 steps/s, core rotation scaled
to walking), `A_FallLoop` (subtle limb motion while falling > 1 s; centroid held 400 cm above root), `A_LandHeavy`
(impact faster than 12 m/s down: two feet + one hand absorb, then rise to standing; ~1.2-1.6 s; foot_flat + boundary
data), `A_LandLight` (soft landing from a small drop that flows into the run or idle within ~0.4 s).

## Steps
1. Tripo presets (paid, small; JC suggested Tripo presets in P38): with the signed-in `tripo` CLI, retarget onto the robot's
   existing rig task `91578ad7-b974-4303-a211-b6509d26a8cf`: `preset:idle`, `preset:walk`, and if they exist a fall and a
   jump/land preset (check `tripo docs` / `--help` for the preset names first):
   `tripo anim retarget 91578ad7-b974-4303-a211-b6509d26a8cf --animation preset:idle preset:walk ... --out-format glb --json --yes -o <dir>`
   10 credits each (+25 if the rig task expired). HARD CAP 60 credits. Record the balance before and after. Never read or print
   `~/.tripo/config.json`, never write signed URLs into files.
2. Study how the film applied the run preset: `ultra_motion._run_upper_gait` (TORSO turn x0.8 / roll x0.5, arms, head, Froude
   time x2.11) and the leg IK (`solve_leg_pole`, planted feet, `exit_bias`, the v5.1-v5.3 knee rules) in
   `~/Desktop/BlenderProjects/RobotTransformation_ColorMatch/blender_ultra/` (read only).
3. Build the clips on the empties rig of master.blend (a scratch copy saved inside your folder): upper body from the presets,
   legs from our IK (pendulum root for the walk, planted feet for the idle and landings). Seamless loops for idle/walk/fall.
4. Export with `Tools/blender/char/rj_skeleton.py` (from char_export; import it, never edit it; wait for
   `SourceArt/character/SKELETON_READY` by doing steps 1-3 first) at 120 fps to `SourceArt/character/loco/<Clip>.fbx` +
   sidecars (INTERFACES C: loop flags, carrier_speed, footstep events with sides, foot_flat, boundaries, centroid track,
   stages {"43": whole clip}).
5. Verify and report numbers: loop seams, stance foot slide (cm; target <= 2), TORSO yaw/roll amplitude per cycle (walk scaled
   to speed, reported), a front + side contact sheet per clip (<= 1400 px) in `SourceArt/character/loco/verify/`.

## Rules
- Headless Blender only (`--factory-startup`, memgate `--need 6`); never the Blender with a UI (PID 74017). Background long runs
  with a .pid in your folder. Read-only: master v5_rev5 and the Desktop project.
- Write a simple complete version early, then iterate in small steps. Images you Read: <= 1600 px, <= 15.
- Structured report incl. the credits spent and the balance before/after.
