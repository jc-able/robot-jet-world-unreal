# Brief: m2_cpp (gameplay fixes after the Milestone-1 verification)

You own `Source/`, `Config/DefaultEngine.ini`, `DefaultGame.ini`, `DefaultInput.ini`, `Tools/test/`, `docs/build/cpp_interfaces.md`.
Read `docs/SPEC.md` v2.1, `docs/INTERFACES.md`, `docs/build/cpp_interfaces.md` and git log (m1fix commits 77730fe, 9eb3088). The
independent verifier's findings are quoted below; the lead's own findings follow.

## Fix, in priority order (compile with `Tools/ue/build_editor.sh`; commit after each working step)
1. **Wall hit in the air (verifier, major):** a falling or airborne robot hitting a wall at 19 m/s went from 19.2 to 0 m/s in one
   frame and slid down the pillar in the fall pose. Give it a natural response: reflect/deflect the velocity with restitution
   (~0.3 along the normal, keep ~70 % of the tangential part), a short impact pose or tumble (blend toward A_FallLoop with a body
   roll kick), sparks (NS_ScrapeSparks) + `wall_hit` cue + camera kick. Never zero the speed and slide down a wall face.
2. **Landing kind by vertical speed first (verifier):** > 12 m/s down and < 12 m/s forward -> `A_LandHeavy` (brake the remaining
   forward speed to 0 over its first 0.25 s, feet planted: an impact, not a skid); > 12 m/s down and >= 12 m/s forward -> the roll
   with impact effects scaled by the vertical speed; <= 12 m/s down: roll (>= 12 forward) or light. Update SPEC-check code/tests.
3. **Turn-first cornering (lead):** holding S from rest leaves the robot leaning a steady 20 deg for 2+ s while it runs away (a 90
   deg turn at sprint takes ~4 s at 0.6 g). When the input differs from the velocity by > 30 deg, brake at up to 14 m/s^2 toward a
   cornering speed (~7.5 m/s, so omega reaches >= 45 deg/s), turn, and re-accelerate once within 15 deg; from rest, turn first
   (walk-speed pivot) then accelerate. Sustained 20 deg lean only in real high-speed curves. Also shorten the camera follow delay
   for reversals from a standstill (input > 120 deg from facing) so the camera is behind by ~1.3 s.
4. **Dust over the camera (verifier, major):** at 25-40 m/s landings the land dust fills the screen for 0.9-1.5 s and hides the roll
   JC asked for. On your side: spawn the landing dust/debris with a Scale capped by impact speed and never above the camera height;
   pull the camera back/up ~25 % for 1 s on dusty touchdowns. (fx fixes the materials in parallel.)
5. **Rendering + look:** add `r.Shadow.Virtual.Enable=1` (Nanite city/forest; 1,262 MapCheck warnings now) and keep Lumen;
   exposure: the asphalt renders nearly as bright as the sidewalk (sRGB 193 vs 189) — the film shows dark asphalt. Clamp auto
   exposure (min/max brightness) and lower the street bias (+0.45 is too much) in the camera post-process overrides you own, and
   verify by sampling pixel values of asphalt vs sidewalk in a rendered street frame (target: asphalt clearly darker, ~sRGB 90-120).
6. **Maps:** GameDefaultMap / EditorStartupMap = `/Game/RobotJet/Maps/L_World.L_World`; `+MapsToCook` L_World and L_Test.
7. **Test starts on L_World (with m2_world):** `-rjspawn=<tag>` for PlayerStarts tagged `Roof`, `Street`, `Forest`, `Mountain`,
   `Canyon`, `Coast` (m2_world places them and lists them in `SourceArt/world/test_starts.json`; until they exist, use that JSON's
   coordinates or skip). New scenarios: `mountain_pass` (jet from `Mountain`/`Canyon`: low over the forest at 120-200 m/s and
   through the canyon, ~40 s), `forest_run` (robot on the hills from `Forest`, turns and slopes), fix `slopes` to start on real
   terrain. Investigate "robot tilted and stumbling on grass" on slopes (content agent saw it): foot IK on slopes + body height.
8. **Surface effects:** footstep/landing dust by physical material (PM_Soft grass/dirt: light dusty puff or grass bits, no brown
   smoke; PM_Snow: NS_SnowPuff; PM_Water: NS_Splash/NS_Wake; PM_Hard: NS_FootDust).
9. **Hitch check:** skip frames that took a screenshot (and the frame after) in the hitch measurement.

## Verify yourself
Headless `Tools/test/run_scenarios.sh` + `check_rules.py` (all rules pass), then rendered runs on L_World of `film`, `landings`
(needs a test start with room; use L_Test if L_World has none), `forest_run`, `mountain_pass`, `probe_kb` with contact sheets
(<= 1600 px, <= 15 image Reads). Report numbers and sheet paths.

## Rules
Engine runs only through the helpers (lock + memgate, background, poll; other agents share the lock: m2_world rebuilds L_World
and m2_fx copies FX). Commit only your files. Never pkill. Write early, iterate in small compiled steps. Structured report.
