# P44 plan (JC played v0.1.x on his Mac with the Xbox pad; his notes, read item by item)
JC's words: docs/devlog/PROMPTS.md P44. Readings (lead):
1. Robot controls = a normal third-person game feel (responsive camera-relative running, quick natural turns, no sluggish 0.6 g arcs).
2. NO body sway left/right when steering (remove the visible lean on the run; a human does not do that).
3. Natural falling: replace the static one-foot fall pose with Tripo fall animation(s) (+ our IK where needed).
4. Jet controls much easier (inspiration: arcade flight games that are easy to fly; e.g. Ace Combat 'Standard', GTA-style, simple
   mouse/stick flight with auto-level and assisted turns); retest with the Xbox pad.
5. Combat: robot fighting animations (punch combo, a shooting animation; Tripo presets), a robot weapon (default: a hand/arm blaster
   unless JC says otherwise), jet guns (nose cannon with tracers; missiles optional).
6. Enemies: enemy transformers (enemy robots that are also fighter jets) to playtest: simple AI (jets patrol/attack, robots fight on
   the ground), health/damage, explosions, respawn (lead additions, minimal).
7. Landing roll: THREE different roll types mixed in long roll chains (no looping look).
8. Jet hits a building -> transform into the robot, fall to the ground on its back (facing up) with a falling animation, land, then a
   stand-up animation (Tripo presets: fall/knock-down + get up), then continue.
9. Tripo presets via the CLI on the robot's rig task (10 credits each; list the available presets first).
Process: research+design round (Tripo inventory, control references + code audit, combat/enemy/crash design) -> SPEC v3 addendum ->
builders (cpp controls/combat/enemies, char anims via Tripo + Blender export, fx, audio from the originals + generation, content) ->
independent check + capture -> package -> devlog Ch 5 -> report.
