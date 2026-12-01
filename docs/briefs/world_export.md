# Brief: world_export (terrain heightmap + the film's city for Unreal)

Read first: `docs/SPEC.md` v2 sections 0, 2.8, 5; `docs/INTERFACES.md` A, D (coordinates: ALL files in final UE metres);
`docs/reference/world_sound.md` (city findings: city v7 in `~/RobotUltraBlender/city/city.blend` built by `build_city.py`;
342 block meshes holding 3,882 buildings; 40 protos x 20,779 instances; procedural materials; no UVs; the 'brand' face
attribute; layout; look values) and the engineering critique M3/M14/m7/m17 in `docs/reference/spec_critics_v1.md`.
Reference scripts: `Tools/reference/world_sound/` (probe_city*.py/json).

## Deliver
1. Terrain (numpy): `Tools/world/make_terrain.py` -> `SourceArt/world/heightmap_4065.png` (16-bit, 4065 x 4065, 4 m quads =
   16.3 km, column i = UE X -8128 + 4 i, row j = UE Y -8128 + 4 j), weight masks `w_grass|w_rock|w_snow|w_sand.png` (8-bit,
   summing to 255) and `terrain.json` (INTERFACES D incl. the spawn = the launch tower roof facing the film's run direction
   toward the edge, and water polygons). Layout (SPEC 5): the film's island (Blender |x| < 760, y -3300..1400) near the centre,
   FLAT at z 0 (landscape 5 cm below the street meshes) with its rivers; far shores kept to |x| ~1.6-2 km + the landmark towers;
   the far-south city clipped at the coast; a mountain range (peaks 1.0-1.5 km, base >= 2.4 km wide) in one free sector; a
   canyon a jet can fly through; low hills; a coastline with beaches; water surfaces at -1.5 m, beds <= -3 m, reachable water
   2-3 m deep, deeper beyond the playable edge; gentle terrain near roads. Erosion-like shapes (fBm + ridged noise + simple
   thermal/hydraulic passes), no terracing. Previews (hillshade + masks + the city footprint overlaid, <= 1600 px) in
   `SourceArt/world/preview/`.
2. City (headless Blender on ONE working copy of city.blend inside your folder; never write the original):
   `Tools/world/export_city.py` -> `SourceArt/world/city/`: buildings merged per ~400 m cell + the launch tower + island ground
   and street meshes (DROP STREET_ground, the 16 x 11 km asphalt box) + kept far-city boxes + river banks, as static FBX in
   final UE metres; vertex colours LINEAR: R = the 'brand' variation, G = facade style index / 10 (ONE world-position facade
   material picks the style); each of the 40 protos once; `city_instances.json` with 3x4 matrices and a collision class per
   proto (SPEC 2.8: buildings/tower/walls RJ_World; parapets RJ_Parapet; cars, trees, lamps, signals, furniture, small roof
   props RJ_Prop); procedural dressing of the bare side avenues and cross streets (lamps every 40 m at the kerb, trees, parked
   cars) flagged `"dressing": true`; `city_meshes.json` (each FBX, collision class, Nanite flag); `city_materials.json`
   (facade style table with the exact build_city.py values, simple material constants); `README.md` (counts, triangles,
   mapping, the spawn, checks: the tower footprint on flat ground, a lamp arm pointing over the road).
3. Textures: copy the CC0 textures needed (grass, rock/cliff, snow, sand/beach, asphalt, concrete, roof) from
   `~/CretaceaBlackout/assets` into `SourceArt/world/textures/` with LICENCES.md.

## Rules
- Headless Blender only (`--factory-startup`, memgate `--need 8`; measure the full city once). Never the Blender with a UI
  (PID 74017). Background long runs with a .pid; poll briefly. Read-only: `~/RobotUltraBlender/` and the Desktop project.
- Disk is tight: one working .blend at most (delete it at the end if > 1 GB and the exports are complete).
- Images you Read: <= 1600 px, <= 15. Write a simple complete version early, then iterate. Structured report at the end.
