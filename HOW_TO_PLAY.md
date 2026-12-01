# Robot Jet World — how to play

You start on the film's launch-tower roof, 240 m up, as the robot. Run, jump off the edge, transform into the jet in stride, fly
anywhere in the 16 km world, and transform back to land and roll into a run. One button switches between the two, both ways.
Enemy transformers (robots on the ground, jets in the air) attack you; fight them with the arm blaster, punches and the jet's guns.

A second transformer joins it: the **Miami Blue Lamborghini robot**, which folds into a Lamborghini in stride and unfolds back into a
running robot. **Tab / pad D-pad Up** (on foot) switches between the two robots at any time.

## Start
- **Packaged app:** `RobotJetWorld.app` from the release zip (or `Build/RobotJetWorld.app` after packaging it yourself). macOS
  blocks an app that is not notarized the first time: on macOS 15 or newer open it once, then System Settings > Privacy & Security >
  **Open Anyway**; on macOS 14 or older right-click > Open. Quit from the pause menu. If full screen ever hangs, start it in a
  window: `open -a /path/to/RobotJetWorld.app --args -windowed -ResX=1600 -ResY=900` (for an app in `Build/`:
  `Build/Play Robot Jet World (windowed).command`).
- **In Unreal:** open `RobotJetWorld.uproject` with Unreal Engine 5.9 and press Play (the editor opens `L_World`).
- **Dev launchers** (repo root, after the C++ module is built): `Play Robot Jet (dev build).command` (the jet robot) and
  `Play Lamborghini (dev build).command` (the Lamborghini robot on the street, no enemies).
- **Which robot you start as:** the last one you played; the first launch starts as the Lamborghini robot on the street.
- An Xbox controller works as soon as it is connected; keyboard and mouse work at the same time. The controls card (top right)
  shows the same list in the game until your first transformation.

## Controls — on foot (robot)
| | Keyboard / mouse | Xbox pad |
|---|---|---|
| **Transform** (robot <-> jet) | **F** | **Y** |
| Run / steer | W A S D or arrow keys | left stick (a small push walks, half jogs, full runs) |
| Walk | hold Ctrl or Alt | push the stick part way |
| Jump | Space | A |
| Camera | mouse (forward = look down) | right stick (up = look down) |
| **Fire the arm blaster** (hold = automatic; it overheats) | left mouse button | RT |
| Aim (raises the blaster, slows you to a walk) | hold right mouse button | hold LT |
| **Punch** (press up to 3 times = combo) | V or middle mouse button | X |

## Controls — jet
| | Keyboard / mouse | Xbox pad |
|---|---|---|
| **Transform** back to the robot | **F** | **Y** |
| Steer | mouse: the jet flies toward the aim circle | left stick: sideways = turn (the jet banks by itself), back = nose up; let go = wings level |
| Throttle | W | RT (analog) |
| **Afterburner** (to Mach 1.2, sonic boom at Mach 1) | hold Shift | hold RT all the way, or hold A |
| Brake | S | LT (LT + stick back = tight turn) |
| **Guns** | left mouse button | X |
| Roll / yaw | A D / Q E (arrow keys = a keyboard stick) | LB RB = yaw |
| Free look | hold C | right stick |

## Controls — Lamborghini robot (on foot)
| | Keyboard / mouse | Xbox pad |
|---|---|---|
| **Transform to the car** (in stride: a quick jump, the fold in the air, the car lands and rolls on) | **F** | **Y** |
| Run / steer | W A S D | left stick |
| Walk | hold Ctrl | push the stick part way |
| Jump | Space | A |
| Camera | mouse | right stick |
| Fire the arm blaster | left mouse button | RT |
| Aim | hold right mouse button | hold LT |
| Punch (x3 combo) | V | X |
| **Switch to the jet robot** | **Tab** | **d-pad up** |

## Controls — Lamborghini (car)
| | Keyboard / mouse | Xbox pad |
|---|---|---|
| **Transform back to the robot** (while rolling: the robot lands running) | **F** | **Y** |
| Throttle | W | RT |
| Brake, then reverse | S | LT |
| Steer | A D | left stick |
| Handbrake (drift) | Space | RB |
| Camera | mouse | right stick |
| Look back | hold C | R3 |
| Guns / missile | left / right mouse button | X / B |

The switch works on foot only (not in the jet or the car); the screen dips to black for a moment and the other robot stands where
you were. In this public copy the car's engine, tyre, gear-shift, landing and crash sounds are not included (they were built from
licensed Epidemic Sound recordings that may not be passed on): the car drives silently except for its transformation sounds. See
`THIRD_PARTY_NOTICES.md` for how to add your own.

## Controls — both
| | Keyboard / mouse | Xbox pad |
|---|---|---|
| Enemies on / off | N | d-pad down |
| Back to the tower roof | R | View (tap) |
| Show / hide the controls card | H | hold View (0.6 s) |
| Invert pitch | I | |
| Pause | Esc (then Esc or Enter = resume, Q twice = quit) | Menu (then A = resume, B twice = quit) |

Missiles are built but switched off in this version (right mouse tap / B do nothing in the jet).

## What to expect
- **Robot -> jet** happens in stride: press F / Y while running and the robot takes off from its next foot and folds into the jet
  without slowing down; at a roof edge it does the film's head-first dive. From a standstill it first dashes into a run.
- **Jet -> robot** keeps your speed: the jet unfolds at the speed it is flying, the robot falls with that speed and, low over the
  ground, lands on one foot and rolls; the friction happens during the roll, so a fast landing rolls several times (three
  different roll types, never the same roll twice in a row) before the run. High up the robot falls (arms and legs moving) and
  lands hard.
- **Crashing the jet into a building** (a steep hit) turns it into the robot: it falls face-up, lands on its back and stands up.
  A glancing touch only scrapes.
- **Health:** enemy hits hurt (red edges when low); health comes back after a few seconds without hits. At zero the robot breaks
  apart and you respawn after 3 seconds.
- The camera follows from behind and slightly above, like the film's drone camera.
- Every transformation sound is cut from the original transformation videos.

## Settings
Per-player settings live in the game's `GameUserSettings.ini`, section `[/Script/RobotJetWorld.RJUserSettings]` (packaged app:
`~/Library/Containers/com.robotjetworld.RobotJetWorld/Data/Library/Application Support/Epic/RobotJetWorld/Saved/Config/Mac/`):
- `JetScheme=Standard` (default, the easy pad flying above) or `JetScheme=Expert` (the old roll-and-pull stick).
- `OnFootCameraFollow=Lazy` (default: the camera slowly swings behind you while you run straight) or `Off`.
- `PadStickDeadZone=0.15`, `MouseSensitivity=0.12`.

## Tuning switches (Config/DefaultGame.ini, section `[/Script/RobotJetWorld.RJTuning]`)
Gameplay tuning (speeds, the roll friction, the crash angle, enemy counts, `bMissiles`, ...) lives there; see `docs/SPEC_V3_P44.md`
and `docs/build/cpp_interfaces.md`.
