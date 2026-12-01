# The film's city for Unreal (world_export)

Built by `Tools/world/export_city.py` (headless Blender 5.2.2, `--factory-startup`) from a working copy of city v7
(`~/RobotUltraBlender/city/city.blend`, read only; the copy lives in `Tools/world/_work/`). Checked by
`Tools/world/verify_city.py` (results in `verify.json`). The terrain is in `../terrain.json`, built by
`Tools/world/make_terrain.py`; both scripts share `Tools/world/layout.py`.

## Coordinates (read this first)
- Every file is in **final UE world metres**: Blender (x, y, z) -> UE (x, -y - 950, z). The city offset (-950 m on UE Y)
  is already applied. `city_offset_m` in terrain.json is informational. Nothing is moved after import.
- **FBX axes are Blender's**: `axis_forward 'Y'`, `axis_up 'Z'`, metres (`apply_unit_scale`, `FBX_SCALE_NONE`), the same
  axis setting as the character. UE's FBX importer turns a file vertex (x, y, z) into UE (x, -y, z) x 100 cm.
  The static meshes are written as file (x, y + 950, z), so after import they sit at their final place with the actor
  at the origin (keep the pivot at the origin: transform vertex to absolute ON, no recentring).
- Protos are in their own local frame (origin at the base, Blender local, mirrored by the importer the same way).
- `city_instances.json` holds **UE-space** 3x4 row-major matrices `[m00,m01,m02,tx, m10,m11,m12,ty, m20,m21,m22,tz]`
  (metres; rotation and scale in the 3x3), computed as `S * T(0, +950, 0) * M_blender * S` with `S = diag(1, -1, 1)`.
  So yaw_UE = -rotz_Blender. Apply them to the imported proto meshes directly (`ARJInstanceActor::AddMeshInstances`).
- Vertex colours are **LINEAR** floats in the FBX (`colors_type='LINEAR'`): import with sRGB conversion off.

## Files
| folder | meshes | tris | collision | Nanite |
|---|---|---|---|---|
| `buildings/SM_City_Bld_<cell>.fbx` | 216 (400 m cells) | 81,594 | RJ_World | on |
| `parapets/SM_City_Parapet_<cell>.fbx` + `SM_City_TowerParapet` | 49 | 155,360 | RJ_Parapet | on |
| `ground/SM_City_Ground_<cell>.fbx` (800 m cells) | 79 | 7,522 | RJ_World | on |
| `tower/SM_City_Tower.fbx` (core, fins, roof equipment, mast) | 1 | 4,146 | RJ_World | on |
| `tower/SM_City_TowerBeacons.fbx` | 1 | 50 | None | on |
| `street/SM_City_Decal_<cell>.fbx` (lane paint, manholes) | 18 | 38,700 | None | off |
| `street/SM_City_Signs_<cell>.fbx` (signage, awnings, billboards) | 11 | 2,130 | RJ_Prop | on |
| `protos/<proto>.fbx` (each of the 40 protos once) | 40 | 600,904 | per proto | on |

Static total 289,502 triangles. `city_meshes.json` lists every FBX with mesh name, kind, collision class, Nanite flag,
triangle count, UE bounds and material slots, plus the import settings (no lightmap UVs, vertex colours Replace,
distance fields on).

What went where:
- **Buildings**: the 342 block meshes (3,882 buildings with their 0.15 m sidewalk slabs) split per building and merged per
  400 m cell; the far-city boxes kept with |X| <= 2,060 m and UE Y <= 5,690 m (1,630 kept, 2,029 dropped: beyond the
  far shores or past the quay); the 9 landmark supertalls whole (45 parts), each in its own cell.
- **Parapets**: every building's 0.9 m roof lip (15,528 lip boxes) is its own mesh set, `RJ_Parapet` (the robot runs off
  roofs, the jet and camera hit them). The tower's 1.1 m parapet is `SM_City_TowerParapet`.
- **Ground**: STREET_ground (the 16 x 11 km asphalt box) is **dropped**. New asphalt ground at z 0 (100 m quads) covers
  the island (|X| <= 762, Y -3,560..5,700), the far shores (|X| 1,408..2,070, same Y) and two pads under the landmarks
  outside them; plus STREET_tower_plaza and STREET_median; plus the river banks: the film's island embankments
  (|X| 762..790) and matching far-shore walls (|X| 1,380..1,408), both deepened to the river bed (z -4.5..0.15,
  Y -3,550..5,700), and the quay (Y 5,700..5,720, |X| <= 2,070, open at the two river mouths). The film's RIVER_* water
  boxes are not exported: water surfaces come from terrain.json `water` polygons (z -1.5).

## Instances (`city_instances.json`)
One entry per (proto, group): `proto`, `fbx`, `collision`, `cull_m`, `group`, `family`, `dressing`, `optional`, `count`,
`transforms`. 32,915 instances in all:

| group | count | notes |
|---|---|---|
| film_roof_props | 17,633 | 10 roof-prop kinds from the GN point cloud (pid / rotz / scl) |
| film_tower_roof_props | 16 | the tower roof's GN props |
| film_trees | 1,686 | 562 trees x (wood, leaves, pit) |
| film_lamps / film_signals | 160 / 160 | main avenue |
| film_furniture | 132 | 6 kinds from the GN points |
| film_parked_cars | 426 | 213 parked cars x (body, parts) |
| film_traffic_f1 | 566 | 283 film traffic cars frozen at frame 1, **optional** (Q4 default: no moving traffic; they read as stopped traffic in the outer lanes; drop the group for empty lanes) |
| dress_lamps | 4,416 | `dressing: true` |
| dress_trees | 1,692 | 564 trees x 3 parts, `dressing: true` |
| dress_parked_cars | 6,028 | 3,014 cars x (body, parts), `dressing: true` |

Collision per proto (SPEC 2.8): buildings, tower, walls, water towers and roof bulkheads RJ_World; parapets RJ_Parapet;
cars (bodies), trees (wood and leaves), lamps, signals, furniture and the small roof props RJ_Prop; car parts (wheels,
lights) and tree pits None. Use simple collision (box / convex) for every proto, never complex-as-simple on the
70k-triangle leaves. `cull_m`: roof props 1,200 (water towers / bulkheads 3,000), trees 3,000, cars and lamps 1,500,
furniture 500.

Procedural dressing (`dressing: true`, seed 4065) of the film's bare streets, following the film's own rules:
- **Lamps** every 40 m at the kerb, 0.6 m onto the sidewalk, arm over the road, both kerbs staggered 20 m: the four side
  avenues (|X| 256..284 and 526..554) and every cross street (18 m wide, between the block rows).
- **Trees** every 16 m, 2.6 m from the kerb, on the 6 m sidewalk side of each side avenue (the other side and the
  cross streets have 4 m sidewalks: too narrow for crowns), random species, yaw and scale 0.85..1.15.
- **Parked cars** in the kerb lane (1.25 m from the kerb), 7 m slots: 28 % taken on the side avenues, 10 % on the cross
  streets; kinds sedan 40 %, SUV 27 %, van 15 %, taxi 14 %, bus 4 %; headings copied from the film's parked cars
  (right-hand traffic). They add ~164 M instanced triangles; thin them by `cull_m` or by the `dressing` flag if the
  performance gate needs it.

Instanced triangles: ~270 M in all (trees 76 M, cars 190 M, roof props 3.3 M), which needs Nanite on trees and cars.

## Materials (`city_materials.json`)
- **One facade material** (slot `M_Facade`) for all 9 film styles + the tower glass: vertex colour R = `brand` (per
  building 0..1), G = style index / 10 (decode `round(G * 10)`: 0 glass_blue, 1 glass_teal, 2 glass_dark,
  3 glass_silver, 4 stone_beige, 5 stone_grey, 6 brick_red, 7 brick_brown, 8 concrete_white, 9 TOWER_glass). The style
  table carries the exact build_city.py values (parsed from the file), with the window-grid formulas: in UE world metres
  `h = X - Y - 950`, `gsc = 0.88 + 0.3 * brand`, `u = h / (gsc * bay)`, `v = Z / (gsc * floor)`, ground floor (z < 4.6 m)
  4 m storefront bays.
- All other slots keep the film's material names (60), with their Principled constants or `procedural` + a fallback
  colour. Asphalt, sidewalk and roofs should use the world-aligned CC0 textures in `../textures/` (`textures.json`).

## The spawn
terrain.json `spawn` (the single source): `loc_m [0, -1000, 240]`, `yaw_deg 90`. That is Blender (0, 50, 240): the launch
tower roof, in the 20 m run lane, ~46 m before the parapet (the film's roof run start, build_ultra.py), facing UE +Y = the
film's run direction toward the roof edge at UE Y -938 and the hero avenue beyond it.

## Checks (verify.json)
- **Tower footprint on flat ground**: tower UE X -33..33, Y -1029..-937, base z 0; the terrain under the whole footprint
  is -0.05 m (exactly 5 cm below the street meshes). OK.
- **Lamp arms over the road**: all 4,576 lamps (160 film + 4,416 dressing) have the arm tip (local (3, 0, 9)) over a
  road and the base on a sidewalk; 0 bad. Example film lamp: base (18.6, -909.98, 0.15) -> tip (15.6, -909.98, 9.15),
  over the avenue (|X| < 18).
- **Street-level instances** (15,266): 0 buried, 0 floating more than 0.4 m (median trees stand on the 0.32 m median
  kerb), 0 in water polygons.
- **Static meshes**: at 314 meshes' sampled ground-level vertices the terrain never rises above the mesh.
- **Protos**: 40 exported, 40 instanced, none unknown.
- FBX round-trip (re-imported in Blender): metres, positions with the offset, colours exact in linear (G 0.0..0.9).
