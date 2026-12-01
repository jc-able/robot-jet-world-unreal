# Brief: m2_world (world polish: horizon, terrain features, rocks, test starts)

You own `Tools/world/`, `SourceArt/world/`, `Tools/ue/content/` (world and city scripts) and `Content/RobotJet/` world assets
(not Character/Data/Audio/FX). Read `docs/SPEC.md` 5, `docs/INTERFACES.md` D, `SourceArt/world/city/README.md`,
`Tools/ue/content/` (build_world.py, build_city.py, prep_world.py) and the world reports in the lead's notes below.

## Do
1. **Horizon:** beyond the landscape edge (+-8128 m) north, east and west there is only sky and fog. Add a distant mountain ring
   (low-poly static meshes 10-30 km out, heights matching the west range, a soft colour matching the haze, no collision, always
   loaded) so the horizon reads as land from altitude; extend the sea to the horizon in the south.
2. **Terrain features:** the east half is a uniform rough plateau. Add variety a jet can enjoy and a robot can explore: a lake with a
   shore, a few mesas/buttes or a ridge with a pass, a river valley; keep the city island, rivers, coast and canyon as they are
   (the city must still sit on flat ground at -0.05 m: re-run its checks). Re-run make_terrain.py -> prep_world.py ->
   build_world.py -> build_city.py and confirm the checks (tower footprint flat, lamps over roads, spawn on the roof).
3. **Rocks:** scatter CC0 rocks/cliff pieces from `~/CretaceaBlackout/assets` (copy into SourceArt/world, licence noted) on slopes
   and the mountains (HISM, RJ_World collision for big ones, RJ_Prop for small).
4. **Test starts:** PlayerStarts tagged `Street` (main avenue, facing along it), `Forest` (hilly forest ground, open enough to run),
   `Mountain` (high on the west range slope, facing the canyon), `Canyon` (in the air at the canyon mouth, facing along it), `Coast`
   (beach, facing along the shore); keep `Roof`. Write `SourceArt/world/test_starts.json` (tag, location m, yaw) so cpp's scenarios
   can use them.
5. Forest sanity: the forest is ~108k trees (~7 billion instanced Nanite triangles). Keep it unless a render run shows hitches;
   the lead measured the city at p99 12.8 ms at 1440p.

## Rules
Engine runs only through `Tools/ue/run_py.sh` (lock + memgate, background, polled; m2_cpp compiles and m2_fx copies FX under the
same lock). Headless Blender only if needed (`--factory-startup`, memgate), never the Blender with a UI (PID 74017). Idempotent
scripts. Images <= 1600 px, <= 15 Reads. Structured report incl. a top-down preview and a few rendered views (render runs through
`Tools/ue/run_game.sh <tag> render -rjmap=/Game/RobotJet/Maps/L_World -rjspawn=<tag> -rjshots=<dir> -rjshotevery=0.5 -rjquit=8`).
