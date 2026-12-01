# Brief: ue_content (Python content build: character, test level, world, audio, FX, config)

Read first: `docs/SPEC.md` v2 (sections 1, 3, 5-8), `docs/INTERFACES.md` (all), `docs/build/cpp_interfaces.md` (the C++
classes you fill), `docs/reference/ue_python.md` (every API below verified headless in UE 5.9; scripts in
`Tools/reference/ue_python/scripts/`), `Tools/reference/char_export_test/ue_import.py` (a working Interchange import of the test
character), the engineering critique (m9, m17, M4, M13, M14) in `docs/reference/spec_critics_v1.md`.

## Deliver (re-runnable scripts in `Tools/ue/content/`; each run with `Tools/ue/run_py.sh <script> <tag>`, background, polled)
1. `import_character.py`: `RJ_Character.fbx` -> `/Game/RobotJet/Character/SKEL_RobotJet` + the five meshes (Interchange:
   DO_NOT_COMBINE, morph targets on, no physics asset from import, recompute_normals off, no materials/textures from FBX);
   `M_RobotMaster` (basecolor, normal, mask; scalars from materials.json; used_with_skeletal_mesh) + 12 instances on the named
   slots; sockets `Burner_L/R/C` on the skeleton from burner_sockets.json; bounds scale 1.5, no LOD pops. Clips onto the
   skeleton (`/Game/RobotJet/Character/Anims/`): import_only_animations, custom sample rate 120, TIMELINE range; check frames =
   duration * 120 + 1; one `URJClipData` per clip at `/Game/RobotJet/Data/Clips/DA_<Clip>` from the sidecars.
2. `build_test_level.py` (MILESTONE 1, do this right after 1): `/Game/RobotJet/Maps/L_Test`: 2 km flat ground, a 240 m box tower
   (66 x 92 m roof) with a 1.1 m parapet (RJ_Parapet), a few blocks, a 2.5 m deep water strip (RJ_Water + a wading volume),
   sky/sun/fog/post per SPEC 5, PlayerStart on the tower roof facing the edge, game mode ARJGameMode. Then `make_config.py`:
   `URJGameConfig` at `/Game/RobotJet/Data/DA_GameConfig` (meshes, clip assets by role, cues and FX when present).
3. `build_world.py`: World Partition map `/Game/RobotJet/Maps/L_World`; landscape from `SourceArt/world/terrain.json` via
   `LandscapeEditorSubsystem` (16 x 16 components, 2 sections of 127 quads, 400 cm per quad; z scale/offset from z_min/z_max;
   force the merge with get_heightmap_data before saving); auto-material with the four layers + weights; water planes from the
   terrain.json polygons (Single Layer Water, RJ_Water); sky/light/fog/post per SPEC 5; PlayerStart from terrain.json spawn;
   streaming OFF via `unreal.RJEditorLib.set_world_partition_streaming(world, False)` before saving.
4. `build_city.py`: city FBX (static; no lightmap UVs; vertex colours kept; Nanite per city_meshes.json; distance fields on;
   collision profile per class), the facade master material (world-position window grid; vertex colour R variation, G style
   index -> the style table), simple materials from the constants, instances from city_instances.json via
   `ARJInstanceActor.AddMeshInstances` with the collision class, a few actors per ~400 m cell; forest scatter (HISM) by the masks.
   After import, check: the tower footprint sits on flat ground; a lamp arm points over the road.
5. `import_audio.py`: WAVs -> SoundWaves (`/Game/RobotJet/Audio/`), loops looping, an attenuation asset, the limiter submix
   preset, one `URJAudioCues` from cues.json. `import_fx.py`: copy `~/RobotJetWorld_fx/Content/RobotJet/FX/` .uasset files into
   `Content/RobotJet/FX/` while no engine holds the project (take the lock with `Tools/ue/ue_lock.py --wait 600 cp ...`), then a
   commandlet that loads, compiles and resaves them.
6. Report the GameDefaultMap / EditorStartupMap lines (L_Test for M1, later L_World) for cpp (it owns DefaultEngine.ini).

## Rules
- Every engine step through `Tools/ue/run_py.sh` (lock + memgate; commandlet rendering on; never -nullrhi). <= 10 min per run.
- Idempotent scripts: update in place, or delete referencers + targets + `collect_garbage()` before recreating a path.
- Keep World Partition actor counts low (HISM). Report asset counts and Content size; `df` >= 30 GB before big imports.
- Write only `Tools/ue/content/` and `Content/`. Structured report at the end.
