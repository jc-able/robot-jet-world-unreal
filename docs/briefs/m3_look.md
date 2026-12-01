# Brief: m3_look (make the game look like JC's approved film)

JC approved the film's look; the game currently does not have it. The independent check's side-by-side
(`Saved/Capture/sheets/film_vs_game_look.png`: film left, game right) shows: the film is COOL blue-grey with a bright steel-blue
robot catching blue sky reflections and a front fill; the game is WARM SEPIA (tan roofs, olive sky), the robot reads as a near-black
silhouette when backlit (most of the run heads toward the sun), shaded streets are nearly black, trees have black leaves and pop in,
canyon walls look like smooth banded sand, water reads near-black. Film references: `~/RobotUltraBlender/review_v53/*.mp4` (extract
frames with ffmpeg) and `docs/reference/world_sound.md` (measured film look values: sun, sky, haze, grade, robot fill lights).

## You own (this pass only)
- `Source/RobotJetWorld/Private/RJCharacterCamera.cpp` (+ its header parts): camera post-process/exposure, the camera-attached robot
  fill light, camera collision. Nobody else edits that file this pass. Compile only with `Tools/ue/build_editor.sh` (shared lock with
  m3_polish, which edits OTHER C++ files: never leave the build broken; if the build breaks in a file you do not own, wait/retry).
- `Config/DefaultEngine.ini` rendering cvars only ([/Script/Engine.RendererSettings]).
- Content scripts for lighting/post/materials: the lighting + post-process + water + landscape-material + foliage-material parts of
  `Tools/ue/content/build_world.py` / `build_city.py` / `build_world_extras.py` (m3_polish only edits `make_config.py`). Rebuild only
  what you change (lighting actors, materials), never the whole landscape unless needed.

## Targets (measure them; show side-by-side sheets vs the film, <= 1600 px, <= 20 image Reads)
1. **Grade:** cool neutral like the film (UE `WhiteTemp` 6800 WARMS the image: use ~6500 or slightly below; check tint), saturation
   modest; sky reads blue, not olive; roofs/concrete neutral grey, not tan.
2. **Robot:** steel-blue with readable shape when backlit: a camera-relative fill + kick on lighting channel 1 (film: ULTRA_fill 2.3,
   kick 1.4 in Blender units; tune for UE so the robot's mean luminance in a backlit street frame is >= ~45 % of the film's), metal
   reflections of the sky (SkyLight real-time capture on, Lumen reflections), specular highlights visible.
3. **Exposure:** sunlit asphalt sRGB ~110-125, shaded street median >= ~50 (not black); lower ExposureMinEV (~-2) or lift shadows with
   SkyLight/Lumen GI; keep the altitude compensation.
4. **Terrain/rock:** canyon and mountain cliffs read as rock (triplanar CC0 rock with normal detail, slope-based, macro variation), not
   smooth banded sand; grass/snow/sand layers believable from 100 m and 1 km.
5. **Trees:** no black leaves (two-sided foliage / subsurface, correct normals); no close pop-in in flight (raise cull distance or use
   imposters/HLOD; the forest must read as forest from the air out to several km); the camera must not sit inside canopies (dithered
   fade of foliage near the camera, or a camera-blocking profile for big trees).
6. **Water:** reads as water (blue-grey, sky reflection), not near-black, from the beach and from altitude.
7. **Camera collision:** near buildings the camera jammed into the robot or went black for ~3 s: keep a minimum boom length, lift the
   camera instead of only pulling in, never place the probe inside RJ_World geometry, fade/hide the mesh if closer than ~3 m.
8. **HUD card:** the control card must auto-hide after ~12 s even without a transform (H toggles it).

## Verify
Rendered runs on L_World (`RJ_RES=1920x1080 Tools/ue/run_game.sh <tag> render -rjmap=/Game/RobotJet/Maps/L_World -rjbot=film ...`,
`mountain_pass`, `forest_run`, `-rjspawn=Coast`, `-rjspawn=Vista`) with sheets: film vs game side by side at matching moments
(roof run, street run), numbers (asphalt, shaded street, robot luminance, sky hue). Structured report with the sheet paths.
