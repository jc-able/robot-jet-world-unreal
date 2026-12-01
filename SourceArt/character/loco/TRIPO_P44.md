# Tripo purchases for P44 (char_anims, lead's go: cap 230 credits)

JC asked for Tripo animations in P44 (SPEC_V3_P44 section 10). The lead gave the go for exactly these steps; the char_anims
agent ran them headless on Fri Nov 27 2026, 10:46-10:48 (the CLI is `--yes` without a terminal: every call below was charged
when submitted). Runner: `Tools/blender/loco/tripo/p44/run_step.sh <name> <tripo args>` (URLs stripped from the logs;
`<name>.status` holds the balance before/after each call).

Preset names were checked first with the free `tripo docs --topic commands/process` (CLI 0.4.0): every v1.0 name below is
listed under "Presets for rig v1.0 (biped only, 90+)" exactly as spelled (`press-up` with a hyphen). The v1.0 rig has no
price quote command; its cost was read from the frozen credits right after submission (25, under the 60 stop line) before
any batch was sent.

## Balance
| When | Balance | Frozen |
|---|---|---|
| before any P44 call (10:46:24) | 1115 | 0 |
| after A + B1 (10:47:01) | 1050 | 0 |
| after all five tasks (10:47:47) | **900** | 0 |
Spent in P44: **215 credits** (cap 230). Robot total so far: 75 (before P44) + 215 = 290.

## Tasks (all `success`, exit 0)
| Step | Task id | Command (all `--out-format glb --json --yes`) | Credits | Output (re-download free: `tripo task get <id> --download`) |
|---|---|---|---|---|
| A (v2.5 rig 91578ad7) | `c4f95307-e794-49a9-8a09-58c5b68a6bcd` | `tripo anim retarget 91578ad7-b974-4303-a211-b6509d26a8cf --animation preset:shoot preset:hurt preset:dive preset:turn` (root motion, as 4198eeab) | 40 | `Tools/blender/loco/tripo/p44_v25/tripo-out/retarget-18-c4f95307/model.glb` |
| B1 (v1.0 rig) | `3493ffda-438c-4547-83be-69e0f0b2ae7b` | `tripo anim rig 3f3a7883-f35c-4cdf-b4fb-0b84467027af --rig-type biped -p model=rig-v1.0` | 25 | `Tools/blender/loco/tripo/p44_v10_rig/tripo-out/rig-14-3493ffda/model.glb` |
| batch A (v1.0) | `e4e85f10-6ab2-41b6-bb2b-d232aaecb62e` | `tripo anim retarget 3493ffda-438c-4547-83be-69e0f0b2ae7b --animation preset:biped:box_01 preset:biped:box_02 preset:biped:box_03 preset:biped:front_kick_01 preset:biped:hit_to_head` | 50 | `Tools/blender/loco/tripo/p44_v10_A/tripo-out/retarget-19-e4e85f10/model.glb` |
| batch B (v1.0) | `6a6e8fb3-5e66-4074-81d5-6c7b13eae542` | `... --animation preset:biped:fire preset:biped:flip preset:biped:football_save preset:biped:hit_to_body_01 preset:biped:jump_down` | 50 | `Tools/blender/loco/tripo/p44_v10_B/tripo-out/retarget-20-6a6e8fb3/model.glb` |
| batch C (v1.0) | `cfc68ce8-b1bc-409e-8326-ca630439981e` | `... --animation preset:biped:press-up preset:biped:sit preset:biped:defeat_02 preset:biped:hit_to_side preset:biped:afraid` | 50 | `Tools/blender/loco/tripo/p44_v10_C/tripo-out/retarget-21-cfc68ce8/model.glb` |

## What came back (native 30 fps; stick sheets `Tools/blender/loco/work/p44/sheets/presets_*.png`, `preset_sheet.py`)
The v1.0 rig uses the SAME bone names as the v2.5 rig (`Root` instead of `BoneRoot`, no finger bones), so the v1.0 bone map
in `analyze_presets.py` is the v2.5 map (`BMAP_V10 = BMAP_V25`). Tables: `work/preset_<name>.json` (v2.5) and
`work/preset_v10_<name>.json` (v1.0).
| Preset | Length | Content (seen on the sheets) |
|---|---|---|
| v2.5 `dive` | 2.70 s | run-in, dive forward over the arms (1.2 s), tucked forward roll (1.8-2.1 s), up standing (2.4 s), ~18 m travel |
| v2.5 `hurt` | 13.83 s | a wounded loop sitting on the ground propped on one arm (not a standing flinch) |
| v2.5 `shoot` | 9.03 s | drops in ~1.5 s into a low crouch, aiming with the LEFT arm extended, held |
| v2.5 `turn` | 3.83 s | a ~180 deg turn in place by stepping (about 1.7 s), then standing |
| v1.0 `box_01` | 2.20 s | orthodox guard; LEFT straight jab, peak at 0.60 s -> **A_PunchJab_L** (0.38-1.10 s) |
| v1.0 `box_02` | 2.77 s | arms-down start, then a combination: L 0.9 s, R hook-arc 1.0-1.3 s, R straight 1.8 s, R held out at the end -> **A_PunchHook_R** (0.95-1.56 s), **A_PunchCross_R** (1.60-2.06 s) |
| v1.0 `box_03` | 2.53 s | LEFT hook (hand sweeps outside -> across at 0.6-0.7 s) (unused: the right hook comes from box_02, same stance) |
| v1.0 `front_kick_01` | 2.50 s | NOT a plain front kick: the body spins ~115 deg and tilts ~86 deg (a turning side kick) -> A_KickFront_R not built (phase 2) |
| v1.0 `hit_to_head` | 1.83 s | head / torso snap back 0.3-0.5 s, recovered by 1.4 s -> **A_HurtFlinch_F** |
| v1.0 `fire` | 1.50 s | standing two-arm aim, static (reference only) |
| v1.0 `flip` | 4.43 s | back flip in place (unused) |
| v1.0 `football_save` | 3.27 s | goalkeeper dive to the side and back up (no get-up from the back; unused) |
| v1.0 `hit_to_body_01` | 1.27 s | body hit, bends forward, recovered by 1.1 s (spare for A_HurtFlinch_F) |
| v1.0 `jump_down` | 3.70 s | jump down off a ledge (unused) |
| v1.0 `press-up` | 1.93 s | push-ups lying PRONE (no get-up from the back; unused) |
| v1.0 `sit` | 7.17 s | sitting on a chair (unused) |
| v1.0 `defeat_02` | 8.43 s | standing slump (unused) |
| v1.0 `hit_to_side` | 1.23 s | hit from the robot's LEFT: the head goes 0.11 (Tripo units) to its right 0.4-0.6 s, back by 1.2 s -> **A_HurtFlinch_L**, mirrored **A_HurtFlinch_R** |
| v1.0 `afraid` | 2.57 s | cowering, arms up (unused) |
As the spec warned: no preset is a get-up, a fall onto the back, a roll or a free-fall loop (the get-up candidates C were
bought as raw material and confirmed unusable for that: press-up is prone, football_save rises from a side dive); those clips
are procedural (`loco_build_p44.py`). The v2.5 `dive` (a dive forward roll) was the reference for the R3 tuck roll's shape.
