# world_sound

## Summary
The world, sound and effects inventory is done: the film's city, look, sounds and effects are reusable, but nothing in the city carries over as plain textured meshes.

The city in master v5_rev5 is city v7, built by build_city.py into ~/RobotUltraBlender/city/city.blend and appended by ultra_scene.append_city. It has about 66M instanced triangles: 562 trees at about 67k each, 496 cars at 50k to 116k each, 17,633 GN roof props, and 342 block meshes holding 3,882 buildings (257k triangles). All 74 city materials are procedural, there are no image textures, and no city mesh has a UV layer. The facades are pure math on object/world position plus a per-face float attribute called "brand". So the facades should be ported as one world-position material in Unreal, not baked.

Only the main avenue is dressed. It is 36 m of road with 6 lanes plus 6 m sidewalks, and it has the props, lane paint and traffic. Side avenues and cross streets are bare asphalt. The island is 1.5 x 4.7 km (|x| up to 760 m, y from -3300 to 1400), with rivers on both sides and a box-building far city out to y -7500. The launch tower roof is at 240 m (footprint x ±32, y -12..78) and its mast reaches 285.6 m.

I measured the look exactly:
- **Sun:** strength 4.6, colour (1, .90, .76), 59.3° elevation, light travelling (0.22, 0.46, -0.86) in Blender, which is UE pitch -59.3°, yaw -64.4°.
- **Sky:** multiple-scattering sky texture at 0.30.
- **Haze:** depth haze toward (0.55, 0.62, 0.72), reaching 28% at 1 km.
- **Grade:** AgX Medium High Contrast, white balance 6800 K, a grade, bloom and vignette.
- **Robot fills:** two fill lights that light only the robot.

Sound has three sources:
- **Original-video cuts:** 50 cuts from the original videos (48 kHz / 24-bit mono, measured), with v5 picks for each event.
- **Library sounds:** 17 Epidemic library sounds, with the film's own trim and loop points.
- **Local search:** no local jet-engine loops exist outside the film's own sources.

I cut 9 seamless proof-of-concept game loops from the film's sources and seam-checked them: jet roar, turbine whine, idle and high whistle, original jet bed, fall wind, high-altitude gusts and city ambience. I also wrote a game cue list with the film's levels.

The effects are fully specified from ultra_fx.py and ultra_fxplan.py, with colours, sizes, lifetimes and counts. Heat haze and vapour were dropped from the final film.

Other assets worth reusing:
- CC0 Poly Haven HDRIs, rocks, foliage and textures in ~/CretaceaBlackout/assets.
- The Nuketown kit's vehicles, props and two aircraft.
- A Meshy stealth jet.
- The Nuketown UE project, as prior art for C++ pooled effects, the audio test and the Mac gamepad.

I built no UE test project (size 0). My folder is about 39 MB, most of it the loops (34 MB).

## Findings
### City: which build
The CITY in master v5_rev5 is city v7 from blender_ultra/build_city.py (v7 = 16:41 Nov 25), file ~/RobotUltraBlender/city/city.blend (= city_v7.blend, 16 MB), appended (link=False) by ultra_scene.append_city when build_ultra.py runs with --city. v7 adds no lit-window speckle, per-building roof types, lit shop interiors and 9 far landmark supertalls (FAR_landmarks is present in the master).

*Evidence:* ~/RobotUltraBlender/city/manifest.json: "blend": city.blend (= city_v7.blend), "version": "v7"; build_ultra.py:1294-1303; ultra_scene.py:16-31; LOG.md lines 105-124; probe_city.json name_prefixes CITY_BUILDINGS includes FAR_landmarks

### City: collections and counts (measured)
Collections:
- CITY_TOWER: 6 meshes, 4,276 tris.
- CITY_BUILDINGS: 352 meshes, 257,204 tris. That is 342 block meshes BLD_E/W{0,1,2}_<y> (each merges several of the 3,882 buildings), 3 FAR_* far-city meshes, FAR_landmarks, rivers/embankments and the ROOF_props point cloud.
- CITY_STREET: 27 meshes, 41,510 tris (STREET_paint alone 35,020), plus 882 collection-instance empties: trees 562 (tree_0 142 / tree_1 149 / tree_2 161 / tree_3 110), streetlights 160, traffic lights 160.
- CITY_TRAFFIC: 496 empties instancing car protos (sedan 191, SUV 133, taxi 95, van 64, bus 13). 283 of them are keyframed.
- CITY_SKY: CITY_Sun.
- CITY_PROTOS: 40 meshes, 600,904 tris, excluded from the view layer.

The depsgraph has 20,779 instances.

*Evidence:* probe_city.py run headless on master v5_rev5 -> probe_city.json (collections, instances_total 20779)

### City: prototype polycounts
Prototype meshes:
- **Roof props:** 10 kinds of 14-822 tris (ac_small 78, ac_med 216, ac_large 296, water_tower 822, bulkhead 40, vents 280, solar 154, antenna 110, skylight 14, mushroom 94). They are GN-instanced 17,633 times (plus 16 on the tower) from point attributes pid / rotz / scl.
- **Trees:** 4 species with opaque mesh leaves of 48,000-72,800 tris, wood 1,664-2,456 tris, pit 130 tris.
- **Street props:** streetlight 50, traffic light 136.
- **Cars (body + parts):** sedan 47,520+2,972, SUV 46,816+2,972, taxi 47,520+2,982, van 55,968+2,972, bus 112,992+2,900.
- **Street furniture:** 6 kinds of 60-376 tris (hydrant, bin, bench, news box, bollards, shelter), 132 instances from GN points.

Instanced total is about 66M tris: trees about 37.6M, cars about 26.3M, roof props about 1.5M faces, buildings 0.26M.

*Evidence:* probe_city.json protos + instances (e.g. tree_1_leaves 70,720 tris x 149; car_bus 112,992); probe_city2.json roofprop_points: ROOF_props verts 17633 attrs pid/rotz/scl

### City: materials, textures and UVs
All 74 city materials are procedural Blender node trees. There are no image textures; the only 24 images in the master are the robot's Tripo maps. NO city mesh has a UV layer (buildings, street, cars, trees, roof props, tower).

Facade materials (FAC_* and TOWER_glass) have 202-237 nodes:
- Object coordinates with a window grid of u = (x+y)/(bay*gsc), v = z/(floor*gsc).
- A FACE-domain float attribute 'brand' gives per-building grid scale, tint and random windows.
- Camera Data distance fades the brick/ashlar detail out beyond about 60 m.
- Windows are shader-painted (bump only). Daylight v7 has no lit-window emission.
- Ground-floor storefronts have shader shop interiors with an emission 2.5 light strip.

Emissive strengths: PROP_signal_green 20, TOWER_beacon 30, PROP_lamp_glass 2, CAR_taillight / taxi sign 1.5, headlight 0.6, billboards and ad panels 0.22.

Trees use a FACE attribute 'leafrand'. CAR_paint and ROOF_hvac_grime use Object Info random.

*Evidence:* probe_city.json materials/images; probe_city2.json mesh_attrs: uv_layers [] for BLD_E0_-812, FAR_*, STREET_*, car_sedan, tree_0_leaves, rp_03_water_tower, TOWER_core; build_city.py:1-8 ("No downloads, no images"), mat_facade build_city.py:232-300

### City: facade style table (UE material instance parameters)
The 9 facade styles. Each row is name, kind, wall/frame RGB, glass RGB, bay m, floor m, win_u, win_v0, win_v1, metal.
- FAC_glass_blue: curtain, (.16,.18,.20), (.20,.30,.40), 1.5, 4.0, .05, .24, .02, .85
- FAC_glass_teal: curtain, (.20,.22,.22), (.18,.32,.32), 1.6, 3.9, .06, .20, .03, .80
- FAC_glass_dark: curtain, (.06,.06,.07), (.10,.12,.15), 1.5, 4.2, .04, .26, .02, .90
- FAC_glass_silver: curtain, (.55,.56,.57), (.30,.34,.38), 3.0, 4.0, .06, .30, .05, .75
- FAC_stone_beige: punched, (.62,.55,.45), (.06,.07,.08), 3.2, 3.6, .27, .22, .18, .35
- FAC_stone_grey: punched, (.50,.50,.48), (.06,.07,.08), 2.8, 3.5, .25, .25, .17, .35
- FAC_brick_red: punched, (.36,.17,.11), (.05,.06,.07), 2.6, 3.3, .28, .25, .20, .30
- FAC_brick_brown: punched, (.30,.21,.15), (.05,.06,.07), 2.7, 3.4, .27, .25, .20, .30
- FAC_concrete_white: punched, (.72,.71,.68), (.07,.08,.10), 2.4, 3.6, .15, .18, .10, .45

TOWER_glass is a curtain wall: (.10,.11,.12), (.16,.24,.32), bay 3.0, floor 4.0, metal .88.

The per-building grid scale is 0.88-1.18, taken from brand. The ground floor (z < 4.6 m) uses 4 m storefront bays.

*Evidence:* build_city.py:202-212 FACADE_STYLES, :1105-1106 tower glass, :238-260 grid math

### City: layout (metres, Blender, robot travels toward -Y)
Main avenue:
- Centred on x=0. Road |x|<18, sidewalks 18-24 (curb 0.15 m), building faces at |x|=24.
- 6 lanes at x ±4.25 / ±7.75 / ±11.25, parking at ±16.75.
- Planted median |x|<2.5 outside the hero zone. Double yellow only in the hero zone, y -1250..-600 (the landing is at y ≈ -837).

Street grid:
- Cross streets 18 m wide every 80 m (y -92-80k .. -110-80k).
- Block columns at |x| 18-256, 284-526 and 554-760, which gives about 28 m side avenues at |x| ≈ 270 and ≈ 540.
- Near-city blocks run from y -3300 to +1400.
- Rivers at |x| 790-1380 (embankments 762-790). Far shores at |x| 1400-3200 and far south to y -7500 are 3,659 boxes plus 9 landmark towers of 300-450 m.
- The ground is one 16 x 11 km asphalt quad at z=0.

Heights:
- Front row 60-230 m (capped at 170 m within 600 m of the tower). Block-top quartiles are 54 / 131 / 158 / 187 / 238 m.
- West blocks in the hero zone are capped so the corridor stays sunlit.

Launch tower:
- x ±32, y -12..78, roof z 240, parapet 1.1 m tall and 0.6 m thick, fins every 3 m and ledges every 4 m.
- Run lane x ±10, y -12..60 is kept clear. Water tank at (-20, 68), 45 m mast at (18, 66) with its top at 285.6 m.

Dressing: only the main avenue has lane paint, props and traffic. Lamps at x ±18.6, signals ±19.2, trees ±20.6 plus the median, all from y -23 to -3209. Cars run from y -59 to -3246.

*Evidence:* manifest.json tower/avenue/hero_zone; build_city.py:14 HERO_Y, :679-716, :694-696, :868-870, :919-924, :1111, :1185-1191, :1215 and :1229 (paint only |x|<=17.5); probe_city.json layout (tower bounds z 0-285.6, block_top_z_quartiles); probe_city2.json street_ranges/traffic_ranges

### City: traffic (film-only)
283 moving cars were each keyed with 2 BEZIER location keys from f1 to f720, so they ease in and out at 8-15 m/s average (rng.uniform(8,15)). 8 of them brake near the landing (f420-470, outer lanes) and 213 are parked. The inner lanes stay clear in the hero corridor. The game needs its own lane-following traffic, but can reuse the lane x values and the 5 car protos.

*Evidence:* probe_car.py: car_sedan_0 location y keys (1,-59.18,'BEZIER') -> (720,-450.74,'BEZIER'), frame 25 at -60.46; build_city.py:2110-2152

### City: look in frames
In the frames it reads as a sunny, slightly hazy Manhattan-like avenue:
- Brick, stone and glass facades and water towers on the roofs.
- Believable trees, cars, crosswalks and signals, and a skyline fading into blue haze.

Up close the punched windows are flat paint and the curtain walls are a clean mullion grid. The manifest's known issues: painted windows, no pedestrians, faint membrane seams and light-membrane roofs that read as plain slabs from above.

*Evidence:* Read 3 contact sheets (v5_rev5 follow f30/150/300/440/470/520/600, movie1 f50, movieC f300, movieB f360, movie2 f450, movie3 f540) + 2 crops of the 4K final (follow 540 right, 230 left); manifest.json known_issues / v7_known_issues

### Look: sun and sky
Sun and sky in the master:
- **CITY_Sun:** SUN, strength 4.6, linear colour (1.0, 0.90, 0.76), about 5,600 K by McCamy on linear sRGB, angular size 0.55°. Light travels (0.22, 0.4601, -0.8602), which is 59.3° elevation with the sun ahead of the running robot. Shadows fall back toward the follow camera and the robot is backlit.
- **UE:** (x, -y, z) gives (0.22, -0.46, -0.86), a directional-light rotator of pitch -59.3°, yaw -64.4°.
- **World:** Sky Texture MULTIPLE_SCATTERING, altitude 300 m, air 1.0, aerosol 0.7, ozone 1.0, sun disc off, Background strength 0.30.
- **Clouds:** procedural cumulus for camera rays only, coverage 0.40.

build_city.py's own SUN_DIR (0.35, 0.55, -0.76) is overridden by set_sun.

*Evidence:* probe_city.json world + lights (CITY_Sun energy 4.6, elev_deg 59.34); ultra_scene.py:334-358 set_sun defaults, :182 add_clouds; build_city.py:15

### Look: robot-only fill lights
Two suns are light-linked to the 670 robot parts only:
- **ULTRA_fill:** 2.3, (0.95, 0.97, 1.0), 8°, travelling (-0.158, -0.818, -0.554), from the camera side. UE pitch -33.6°, yaw 101°.
- **ULTRA_kick:** 1.4, (1.0, 0.93, 0.84), 4°, travelling (0.611, -0.389, -0.689). UE pitch -43.6°, yaw 32.5°.

They keep the backlit robot readable.

*Evidence:* probe_city.json lights; ultra_scene.py:236-262; build_ultra.py:1303

### Look: haze, grade and colour management
Compositor ULTRA_comp:
- **Haze:** from the Depth pass, fac = 0.6*(1-exp(-max(d-80 m,0)/1500 m)), mixed toward linear (0.55, 0.62, 0.72); the sky gets 15%. That is 6% at 250 m, 15% at 500 m, 28% at 1 km, 43% at 2 km, 51% at 3 km.
- **ASC-CDL:** slope (1.10, 1.06, 1.0), power x(1.10, 1.10, 1.08), offset (-0.012, -0.008, +0.004) for blue shadows.
- **Other nodes:** saturation 1.12; bloom threshold 0.85, strength 0.28, size 0.6; radial lens distortion -0.012 with dispersion 0.004; vignette 0.16.
- **View:** AgX with the look 'AgX - Medium High Contrast', white balance 6800 K (tint 10, the default).
- **Exposure (per camera, +0.2 on top):** follow cam -0.75 on the roof, 0 in the canyon, +0.45 on the street.
- **Render:** Cycles, motion blur shutter 0.5 (0.25-0.12 on fast moves).

*Evidence:* ultra_scene.py:59-170 (setup_compositor), :275-300 (AgX), :361-375 (exposure_keys); probe_city.json look (view_transform AgX, wb_temp 6800); computed haze fractions

### Look: robot shading (for consistency in UE)
Robot shading in the film:
- **Paint:** satin, roughness about 0.46 with two-scale breakup, coat 0.12 (jet skins later 0.06 coat with roughness 0.47).
- **Bare metal:** metallic 0.7, roughness 0.5, only on grey, darker texels.
- **Orange canopy:** coat 1.0, roughness 0.08.
- Specular IOR level 0.5; Tripo normal maps at 0.45 (jet skins 0.2).

*Evidence:* ultra_shading.py:3-7, 60-111

### Sound: original-video cuts (sfx_orig)
~/RobotUltraBlender/sfx_orig has 50 WAVs, 48 kHz / 24-bit mono, not normalised. Every one-shot's onset sits 60-80 ms into the file. They are bass-heavy: sub+body is 86-98% of the energy. No music or voice.

v5 picks (orig_map.json), with duration and integrated loudness:
- **Folds:** transform_5_v2_4.71 (0.65 s, -22.4 LUFS) for robot->jet in the air; transform_2_d1_s3c_2.35 (1.01 s, -21.5) for robot->jet while running; transform_1_v14_1.43 (1.05 s, -20.8) for jet->robot.
- **Locks:** lock_1 (0.60 s, W1), lock_3 (0.33 s, W3), lock_4 (0.44 s, W2).
- **Ignitions:** ignition_1 (2.50 s, -17.3) and ignition_4 (2.60 s, -18.6).
- **Landing:** impact_1 (0.63 s, -15.0) plus impact_3 debris (1.16 s).
- **Roll:** roll_1 (1.50 s, first hit at 0.104 s).
- **Steps:** step_1/3/4/5 (0.36-0.48 s).
- **Push-offs:** pushoff_2 for the roof (1.34 s) and pushoff_1 for the street (0.86 s).
- **Flight:** climb_2 (3.0 s); jetpass_1 (1.4 s, the only departure swell; no Doppler pass-by exists); jetbed_1/2/3 (2.8-3.2 s, flat to 0.6-1.2 dB, about -28 LUFS); wind_1-4 (0.6-1.6 s).

*Evidence:* sfx_orig/README.md quick picks; index.json per-file measurements (listed via python); ~/RobotUltraBlender/sound/v5/orig_map.json

### Sound: film levels and placement rules
All levels are relative to a mix mastered once to -15.5 LUFS, with a -1.3 dBTP limiter for the 4K.

**Folds and locks**
- The fold original plays at -3 dB plus a per-kind level (fold1 +7 = +4, fold2/unfold +4 = +1). Its onset lands 1 frame before the fold and it lasts up to 1.19 s. It stays full to +14 frames, then drops to -24 dB by +22.
- Servo layer -13 dB.
- The lock comes at +12 frames (+10 on the running fold) at -4 dB. If an ignition follows within 3 frames it plays at -10 dB with no metal stinger; otherwise the stinger is -17 dB.

**Ignition**
- Original -6.5 dB.
- Sub boom: impact_heavy_stone_crackle at -7.5.
- Crack: the stinger at -10.
- Roar under it: jet_fighter_pass from 5.5 s at -9.
- Turbine: from 2.0 s at -7.
- Spool-up whistle: from 8.0 s, rate 0.7->1.0, -11, 8 frames early.
- The beds dip -6 dB over the 6 frames before light-off.

**Footstep**
- Original -6.
- Library footstep slice -9 (slices at 0.04 / 4.38 / 6.69 / 9.16 s, 0.42 s long).
- Step sub: crackle at rate 0.8, -12.
- Ground rattle: junkyard from 3.25 s at -22 (street only).
- 3 frames later: servo slice (0 / 1.25 / 2.25 / 3.5 s) at -13 and armour rattle at -24.

**Push-off**
- Stinger -13, 2 frames early.
- Original -6 on the roof, -8 on the street.
- Whoosh from 0.55 s at -13, 4 frames later.

**Landing**
- Original -2.
- Debris -10.
- Sub drop at rate 0.7, -2.
- Junkyard -5.
- Settle +9 frames at -14.

**Roll**
- Original -4.
- Gated scrape -14 and metal drag -8.
- Shoulder hit -10 on its peak.
- Get-up servo (from 2.25 s) -10.

**Distance and air**
- Distance law: 0 dB inside d0 (robot 20-30 m, jet 25 m), floor -26 to -32 dB.
- Air LPF 18 kHz*exp(-d/350 m).
- Doppler on jet cues.
- Air rush: pink noise 1.5-8 kHz at -14 dB + 40*log10(max(v,32)/80).

*Evidence:* build_sound.py:165-262 (place/bed), :296-298 (og_db), :302-420 (beds), :452-612 (events); orig_map.json _levels; LOG.md v5 (SOUND_TP_MAX -1.25)

### Sound: library SFX in ~/RobotUltraBlender/sfx (Epidemic, measured)
17 MP3 files at 48 kHz, with integrated loudness and how the film used them:

**Jet**
- jet_pass_overhead: 36.4 s, -15.3 LUFS. Bed from 7-30 s; climb from 13-23 s at rate 0.92->1.12; a 90 Hz low-passed copy as sub.
- jet_turbine_flyover02: 8.1 s, -23.0. Whine loop 2.0-4.5 s.
- jet_engine_whistle_spool: 22.2 s, -24.8.
- jet_fighter_pass: 20.5 s, -23.3. A full pass-by.

**Wind and city**
- wind_freefall_soft_to_heavy: 89.7 s, -28.0. Used from 57 s.
- wind_mountain_gusts: 62.8 s, -28.9. Roof wind 32-37.5 s.
- city_street_traffic_horns: 162.5 s, -25.8. Bed from 14 s at -5 dB, then -4 / -10 / -15 / -18 dB at camera altitude 2 / 40 / 120 / 260 m, ducked 4 dB for 8 frames per step.

**Robot and impacts**
- footsteps_large_robot01: 10.7 s mono, -23.3.
- robot_servo_rotation: 5.8 s mono, -27.3.
- impact_heavy_stone_crackle: 14.0 s, -23.5.
- impact_junkyard_heavy_debris: 9.1 s, -11.2.
- impact_metal_debris_stinger: 2.5 s, -25.5.
- metal_drag_concrete: 15.3 s, -17.5.
- scrape_heavy_metal_concrete: 6.7 s, -18.6.
- car_brake_skid: 4.0 s, -19.5.
- whoosh_deep_passby_cinematic: 3.7 s, -14.4. Has a baked right pan, so fold to mono.
- robot_transformer_heavy_electro01: 8.5 s, -19.1. The v4 fold, now replaced by the originals.

*Evidence:* ffprobe + ffmpeg ebur128 loop over ~/RobotUltraBlender/sfx/*.mp3 (output in transcript); build_sound.py:281-285, 332-420

### Sound: loopable regions measured
Measured steady regions (0.5 s windows):
- **jet_engine_whistle_spool:**
  - 0-4.5 s steady idle whistle: -24 dB, 0.75 dB spread, about 1.5 kHz centroid.
  - 4.5-6 s spool-up.
  - 6-11.5 s steady high whistle: -20/-21 dB, 1.7-1.9 kHz.
  - 12-17 s spool-down, then a low tail.
- **jet_pass_overhead:** 12-24 s is a dark steady roar (0.8-0.9 kHz, -13..-16 dB); 6.5-11 s is bright (1.5-1.7 kHz).
- **jet_turbine_flyover02:** 2-5 s whine (2.5-2.9 kHz).
- **jetbed_2:** flat over 2.8 s (0.59 dB spread).
- **wind_freefall:** best 10 s window 47-57 s (about 300 Hz).
- **city bed:** best 20 s window 128-148 s, but it contains horns (7 dB spread).

I found no true jet-engine idle, cruise or afterburner loop anywhere on disk other than these film sources.

*Evidence:* tools/envelope.py and tools/loopscan.py output (e.g. whistle_spool 0.0-4.0 s spread 0.75 dB centroid 1534 Hz; jetbed_2 spread 0.59 dB)

### Sound: other local libraries
Other local libraries:
- **~/Desktop/YT-VIDEOS/SFX Library/Epidemic:** 46 video-edit one-shots (UI ticks and blips, whooshes, impacts, chimes). Only clock_tick is loopable, so it is useful only for menus or HUD.
- **TeslaRoadster2026 synth kit** (~/Desktop/Desktop - JC’s MacBook Pro/TeslaRoadster2026/cinematic/audio/sfx): numpy-synthesised, fully owned, sample-exact seamless loops. motor_whine 10 s (-24 LUFS), hv_hum 10 s (-30), fan_loop 10 s (-17.9), thruster_loop 8 s (-14.8), plus servo_short / servo_long / servo_whir_up / servo_whir_down, passby 3.2 s, sub_drop 3 s, and whooshes. Good stand-ins for a robot servo whine or idle hum.
- **~/Desktop/SFX CLAUDE:** 218 VARCO-generated Cretacea sounds, e.g. Storm_wind_1-3 (7.5-9.7 s mono) and Metal_shed. Its Transformer_boom files are electrical, not robots.
- **Nuketown kit audio** (Higgsfield-generated): amb_desert_wind 20.7 s (-42 LUFS), spy_plane_flyby 8 s, step_metal_1-4, land, jump.

*Evidence:* Epidemic index.json listing; TeslaRoadster sfx/manifest.json + sfx_catalog.md ('synthesised from scratch by sfx.py'); ebur128 measurements; the author's memory note (VARCO, 218 files)

### Sound: proof-of-concept game loops (written)
9 seamless loops, 48 kHz 16-bit WAV, made by crossfading the tail into the head. The seam sample jump is under the 99th-percentile sample step on all of them, and the seam 100 ms RMS stays inside the p5-p95 band.
- loop_jet_roar_cruise: 9.0 s mono, -15.2 LUFS (jet_pass_overhead 13.65-23.4 s).
- loop_jet_roar_bright: 4.0 s, -14.4.
- loop_jet_turbine_whine: 2.6 s, -22.8.
- loop_jet_whistle_idle: 4.0 s, -26.0.
- loop_jet_whistle_high: 5.0 s, -22.0.
- loop_jetbed_original: 2.4 s, -27.9 (Seedance).
- loop_wind_fall: 12 s stereo, -26.4.
- loop_wind_gusts_high: 8.55 s, -37.3.
- loop_city_street: 146 s stereo, -26.3.

*Evidence:* tools/make_loops.py output + loops/loops_report.json (e.g. cruise seam_sample_jump 0.012 vs p99 step 0.0371, seam RMS -15.2/-14.8 dB vs median -14.5)

### Effects: afterburner
Afterburner, in nozzle radii R:
- **Nozzles:** 3 per jet, the L/R foot nozzles plus a centre one. The v5.3 build measured the centre at r = 0.284 m; the foot nozzles use 0.75 of the measured rear-ring radius.
- **Plume:** an emission-only volume cone 6.5 R long, radius 0.9R tapering to 0.45R, starting 0.25R inside the nozzle.
- **Colour along the plume:** white-yellow (1.0, .86, .66) at 0, then (1.0, .62, .27) at .1, (1.0, .40, .13) at .3, (.92, .30, .14) at .55, (.80, .30, .35) at .72, and a violet tail (.55, .35, .90) at 1.
- **Core and shape:** a hot blue-white core (.62, .66, 1.0) over the first about 1.3 m; radial falloff ^3; mach diamonds every about 0.9 m (sin^5 bands).
- **View-aware emission:** x(1 - 0.88|cos(view, axis)|^1.5). End-on it is a hot core inside a translucent cone, never an opaque ball.
- **Nozzle core disc:** radius 0.5R, recessed 0.4R, white-hot (1.0, .85, .6) at the centre to orange (.9, .35, .08) at the rim.
- **Timing:** per-frame flicker 0.86-1.12; length jitter ±7%; ignition flash x2.6 over 2 frames, settling to 1.0 over 5 frames; 4-frame die-down.
- **Light:** point light (1.0, .58, .28), 800 W x (r/0.5 m)^2 x flicker, hidden from the camera.
- **When it is on:** only from ignition to the brake (engines idle while braking) and from the 2nd ignition on.
- **Removed from the final:** heat haze (hard-edged wedges) and pull-out vapour (read as a slab).

*Evidence:* ultra_fx.py:557-686 afterburner, :1569-1648 _flame_volume_material; ultra_fxplan.py:85-104; logs/v53_build.log 'FX centre nozzle ... r 0.284 m'; LOG.md lines 143-152 (black wedge / haze removed), fxplan VAPOR=False

### Effects: ground effects (footsteps, push-offs, landing)
Colours: dust (0.42, 0.385, 0.335) with anisotropy 0.25 (roof dust (0.42, 0.40, 0.37)); asphalt chips (0.055, 0.053, 0.05); concrete chips (0.25, 0.24, 0.22).

**Footstep** (street intensity 1.0, roof 0.55):
- A ground-hugging dust ring of radius 2.2+1.0i m and height 1.2+0.5i m. It expands over 12 frames, kicks back 1.5 m/s, spawns 0.3 m behind, and lives 1.5+0.5i s.
- Plus 6+6i chips of at least 7 cm, thrown back at 2.5+2i m/s, living 0.6-1.2 s.

**Push-off**
- Plant ring: radius 1.8 m (roof 1.5), 0.8 m high, 0.7 s.
- Toe-off kick: radius 2.2 (1.7), 1.2 m high, -7 m/s backwards, 0.6 s.
- 32 chips on the street (22 on the roof) at 7 m/s, thrown backwards.
- A 3-fissure crack of radius 1.3 m on the street only.

**Landing** (k = clamp(speed/34, 1, 1.25)):
- Dust ring radius 9+3k m (about 12 m), plume 4+2k m. It expands from 2 m over 18 frames, peaks at +6, is capped to 2.2 m tall from +6, thinned x0.5 from +10, and lives 2.6 s. It drifts back 0.8 m/s, staying off the roll path.
- Crack radius 4.6k m with 6 jagged fissures (dark core plus halo), a crushed centre of radius 2k m, and 14 tilted asphalt slabs of 0.3-1.3 m.
- 40k debris hulls (5 cm to 0.45 m+, slab / chunk / shard, asphalt or concrete) at 9+5k m/s along travel (bias 0.45), with one bounce, then they slide and rest.
- 50k chips at 5+4k m/s.
- A 2-frame flash: 5000 W (1.0, .52, .22) at 0.6 m (full, then 60%, then off).
- Sparks from the landing sole only, at 330k per second for 5 frames, direction (travel, +0.45 up), spread 40°, 7-20 m/s.

*Evidence:* ultra_fx.py:993-995 (colours), :1154 impact_dust, :1506-1567 impact_flash/footstep/pushoff_burst; ultra_fxplan.py:139-167; probe_city2.json fx_materials (FX_land_dust_ring_mat Color (0.42,0.385,0.335) aniso 0.25)

### Effects: sparks, roll, skid, jet wash
**Sparks (all):**
- Spheres of 6-20 mm radius (power law: many small, few big).
- Blackbody 3400 K at birth, cooling as heat^2 to 1100 K. Emission 60 x heat^1.6, clamped at 38. They turn transparent as they cool; an opaque dim spark renders as a black speck.
- Life 6-20 frames, gravity plus drag 0.02, one bounce at 0.4.
- They inherit 0.5 of the emitter's horizontal velocity and never start downward. The shutter draws the streaks.

**Roll:**
- 220 sparks per second, born only within about 1.5 frames of a ground contact; 3-11 m/s, spread 35°, life 5-12 frames, drag 0.06.
- Roll marks: a 1.2 m dark scuffed ribbon (darkness 0.85) with light scratch lines, revealed along the contact path.
- Small puffs where the shin, wing or torso hit (radius 3 m, 1.2 m high, intensity 0.25, 1.4 s).
- Get-up puff: radius 3 m, 1.4 m high, 1.8 s.

**Skid:** 260 sparks per second per sole (5-16 m/s), 0.7 m skid marks, and a low dust trail (radius 4 m, 1.8 s).

**Jet wash** (below 32 m above ground; k = (1-h/32)^1.5):
- Every 3-4 frames, a dust box behind the jet's ground point: length 6+8k m, half-width 3.5+4k m (+2 at the take-off blast), height (1.6+2.6k)(1+0.8 blast) m, life (1.3+1.0k) s.
- Shaped as two counter-rotating vortex tubes, noise-eroded, colour (0.42, 0.40, 0.37), anisotropy 0.15.
- 50-70 paper and leaf litter cards of 0.07-0.22 m.
- The take-off blast throws the dust backwards and higher.

*Evidence:* ultra_fx.py:909-990 (_spark_material, sparks), :1797-1830 jet_wash; ultra_fxplan.py:105-114, 168-240; fx/README.md v2 table

### Effects: how they are built and triggered
Everything is procedural and precomputed per event in Blender: GN-sampled ballistic tables, keyed volume domains, decals and keyed lights. Nothing can be exported to Unreal; it has to be rebuilt.

Triggers come from events.json kinds: footstep, pushoff, landing (pos, vy, vz, side), skid, roll and roll_contact, getup, jet_wash (frame/until), ignite, brake, window. Steps come every 12 frames (0.5 s) at 18.5-20.5 m/s. The robot is 8 m tall (S = 8).

FX objects in the master: FX_land 62, FX_step 35, FX_wash0 15, FX_burner 12, FX_push 12, FX_wash1 10, FX_roll 4, FX_haze 2 (deleted at render), FX_getup 1.

*Evidence:* ultra_fxplan.py docstring + add_all; events.json (footstep intervals 12 frames; landing vy -20.5 vz -7.43 side R); ultra_lib.py:16 S = 8.0; probe_city.json fx_objects; render_frames.py:20-22

### Prior art: JC's UE game built from the command line
The Nuketown UE 5.8 project (~/NuketownFPS/unreal/Nuketown, 22 GB) did effects without Niagara assets:
- A C++ pooled sprite and mesh FX system: NkVfx.cpp (ring-buffer sprite pool with sheet textures, M_FxAlpha / M_FxAdd made by Python) and NkFx.cpp (pooled emissive meshes and lights).
- The Niagara module was enabled, but no source file uses UNiagaraSystem.

It also has plain SoundWave audio with a master-submix ebur128 test (tools/fx/audio_levels.py) and Mac GameController pad support (NkPadMac.mm). Import tools live in tools/ue (import_kit.py, make_map.py).

*Evidence:* ls ~/NuketownFPS/unreal/Nuketown/Source/Nuketown/Private; grep shows Niagara only in Nuketown.Build.cs:10 and .uproject:15, no UNiagaraSystem in Source; docs/HANDOFF.md lines 87, 257

### Engine facts checked (UE 5.9)
Nanite is supported on Mac Metal SM6 (bSupportsNanite=true; SM5 is false).

The sound importer on Apple platforms is built WITH_SNDFILE_IO=1. It lists wav / aif / aiff / ogg / flac / opus / mp3. Non-16-bit WAVs, such as the 24-bit originals, are converted to 16-bit on import; without libsndfile only 16-bit WAV is accepted.

*Evidence:* /Users/Shared/Epic Games/UE_5.9/Engine/Config/Mac/DataDrivenPlatformInfo.ini:59 (SM5 false), :68-103 (METAL_SM6 bSupportsNanite=true); Engine/Source/Editor/AudioEditor/Private/Factories/SoundFactory.cpp:167-175, 406-446; AudioEditor.Build.cs:105-117

### Other assets to populate the world
Clear candidates:
- **CC0 Poly Haven in ~/CretaceaBlackout/assets:**
  - hdri, 105 MB: kloppenheim_07_puresky and kloppenheim_02_puresky 4k (clear day skies), belfast_sunset, approaching_storm, qwantani_moonrise.
  - rocks, 184 MB, GLB with textures: boulder_01, rock_face_01/02, mountainside, coastal_cliff_01, namaqualand boulders, rock_moss sets.
  - foliage, 520 MB: island_tree_01-03, shrub_01-04, grass_medium_01/02, grass_bermuda, fern.
  - textures, 298 MB: asphalt_02, concrete_*, gravel_stones, leafy_grass, rock_face_03, coast_sand_rocks_02, rocky_terrain_02.
- **Nuketown kit** (Higgsfield-generated by JC's agents; ~/Downloads/AI Vice Nuketown 3 Engines Release/... and ~/NuketownFPS/shared/kit, with 2K PBR maps):
  - Vehicles: sedan, truck cab, army truck, jeep, school bus.
  - Props: fire_hydrant, oil_barrel, wooden_crate, rock_large, bush.
  - Aircraft: veh_napalm_jet (19 m, 14,210 tris, with exhaust points) and veh_spy_plane, both usable as AI air traffic.
- **Meshy stealth jet:** ~/Documents/Codex/2026-11-15/meshy-3d-plugin-meshy-openai-curated/outputs/MegaJam_3D_Assets/160_stealth_jet_multiview/model.glb (14,235 tris, 8K basecolor, 4K normal).
- **Roadster:** JC's procedural Tesla Roadster GLB (Claude_Opus_5_5_Max_Refined_Roadster.glb), as a hero car prop.

*Evidence:* ~/CretaceaBlackout/docs/ASSET_SOURCES*.md 'Poly Haven (CC0 1.0, public domain)' table; du -sh of assets/{hdri,rocks,foliage,textures}; Nuketown kit README (Higgsfield generation) + vfx/aircraft/aircraft.json; 160_stealth_jet inspection.json

## Recommendations
- **How to move the city into Unreal**: Write one headless Blender export script (memgate, factory startup) that does five things:
1. Converts the FACE attributes 'brand' (buildings, street) and 'leafrand' (leaves) into byte colour attributes, so FBX carries them as vertex colour R.
2. Exports the 342 BLD blocks merged into World Partition cells of about 400 m, plus the tower, street meshes, FAR_* meshes and rivers, as static-mesh FBX in metres. Use the (x, -y, z) x 100 mapping, as JC's Nuketown and Super Horror Mario projects did.
3. Exports each of the 40 protos once.
4. Dumps the instance transforms to JSON: ROOF_props pid/rotz/scl points, collection-instance empties for trees, lamps, signals and cars, and STREET_furniture points.
5. Dumps the simple materials' constants (base colour, roughness, metallic, emission) to JSON.

UE then spawns HISM/ISM components per proto from that JSON, through a Python editor script or a C++ loader. (why: The city is built from 40 prototypes x 20,779 instances, and nothing is lost by exporting them once each. FBX/GLB cannot carry the GN instancing or the procedural shaders; the instance JSON and vertex colours keep the exact layout and per-building variation.)
- **Facade and city materials**: Port mat_facade as ONE UE master material:
- Compute the window grid from Absolute World Position (cm / 100): u = (x+y)/(bay*gsc), v = z/(floor*gsc), with gsc = 0.88 + 0.3*VertexColor.R.
- Make the 9 FACADE_STYLES plus TOWER_glass into material instances using the exact table values.
- Keep the ground-floor storefront band (z < 4.6 m).
- Drop the brick micro-detail; the film already fades it out beyond 60 m. If it is needed up close, use a CC0 brick normal map.

For the other procedural materials:
- **Asphalt, sidewalk, roof membrane:** use world-aligned CC0 textures (asphalt_02 and concrete in ~/CretaceaBlackout/assets/textures), or bake 2K tileables in Blender on a planar-UV plane.
- **Cars:** pick one of the 8 CAR_paint colours from PerInstanceRandom.
- **Leaves:** hue ±0.04 from PerInstanceRandom. (why: No mesh has UVs and the facades are pure position math (build_city.py:232-300). A world-position material reproduces them exactly at any distance with no texture memory, while baking would need UV unwrapping of 342 blocks and would lose the per-building variation.)
- **Polygon budget**: Turn on Nanite for the tree wood and leaves (4 species) and all car body and part meshes; Mac Metal SM6 supports it in UE 5.9.

If Nanite is off or too slow on JC's Mac:
- Decimate the leaves to about 6-8k tris and the cars to about 5-8k.
- Rely on HISM distance culling for the 17,633 roof props.

Before building on the plan, measure fps in the real window mode on an idle machine. (why: About 66M instanced triangles, mostly trees (37.6M) and cars (26.3M), are impossible without Nanite or LODs. The leaves are opaque mesh leaves, which suits Nanite.)
- **Open-world extent**: Make the film's island the detailed district: |x| < 760, y -3300 to 1400, with the launch tower and its 240 m roof as the spawn and the hero avenue as the main boulevard. Keep the rivers, far shores and landmarks as the mid backdrop. Surround it with a World Partition landscape using CC0 rock, cliff, grass and coast textures, plus CC0 rocks and trees from Cretacea, so the jet has room.

Dress the side avenues and cross streets procedurally with the same protos and lane rules: lamps every 40 m at |x_edge|+0.6, trees, parked cars at the kerb, and moving traffic on lanes. Today only the main avenue has paint, props and traffic. (why: At the film's 78 m/s level flight, or faster in an arcade jet, the 4.7 km island is crossed in about 30-60 s. Only the main avenue is dressed (probe_city2 street_ranges), so free roaming would otherwise show bare side streets.)
- **Matching the film's lighting in UE**: Directional light:
- Pitch -59.3°, yaw -64.4° (Blender direction with y flipped), colour (1.0, 0.90, 0.76) or about 5,600 K.
- Use a 0.55° source angle for soft-edged sun shadows.

Sky and fog:
- SkyAtmosphere plus a SkyLight with real-time capture, at reduced intensity so the shadows stay blue but deep (the film raised its sky fill from 0.14 to only 0.30).
- Volumetric clouds at about 0.4 coverage.
- Exponential Height Fog: start 80 m, max opacity 0.6, inscattering (0.55, 0.62, 0.72); tune the density so a street-level ray is about 28% hazed at 1 km and 43% at 2 km.

Post-process:
- White Temp 6800.
- Saturation 1.12.
- Shadows offset (-0.012, -0.008, +0.004) and a slightly higher contrast.
- Bloom intensity about 0.3 with threshold near 1.
- Vignette about 0.2-0.3.
- A small scene-fringe (chromatic aberration).

Exposure: auto exposure with an altitude-driven compensation, about -0.5 EV on roofs and high up, 0 mid-air, +0.45 on the street.

Robot fill: a camera-relative fill light (the film's ULTRA_fill 2.3 and kick 1.4) on Lighting Channel 1, with the robot mesh on channels 0 and 1. (why: These are the measured master values (probe_city.json, ultra_scene.py). The film's robot fill was light-linked from the camera side, and in a game the camera direction changes, so a camera-attached, channel-limited fill is the equivalent.)
- **Sound import and loops**: Import 16-bit 48 kHz WAVs: pre-convert the MP3s and 24-bit WAVs with ffmpeg so the import is deterministic.
- **One-shots:** use the film's sources as they are. The originals already carry 60-80 ms of pre-roll, so trigger them on the event; the film aligned by onset.
- **Loops:** pre-cut seamless files, because a UE SoundWave loops the whole file. Use the 9 loops in .../world_sound/loops as the start.

Engine in jet mode, built as a MetaSound or several AudioComponents crossfaded by throttle and speed:
- idle whistle -> high whistle, with spool-up/down one-shots on large throttle changes
- cruise roar -> bright roar (pitch 0.92-1.12 with throttle)
- turbine whine about 4 dB under the roar
- original jet bed under it
- a 90 Hz low-passed sub copy

Air rush: synthesise it in MetaSounds (pink noise, band-pass 1.5-8 kHz) at -14 dB + 40*log10(max(v,32)/80) dB.

Spatialisation:
- Attenuation inner radius = the film's d0: robot 20-30 m, jet 25 m. Natural falloff to a -26 to -32 dB floor.
- Air absorption LPF 18 kHz*exp(-d/350 m).
- Doppler on jet sources.

Master: limiter at -1 dBTP, a mix target near -16 LUFS, and the landing kept as the loudest moment, as in the film. (why: These are the exact sources and rules behind the approved v5.3 mix. The loop seams were checked, and the UE importer facts were read from the 5.9 source.)
- **Game cue list (event -> file(s) -> trim/loop -> level dB relative to the SFX bus)**: **Robot mode**
- **Footstep** (every 0.5 s at a run): step_1/3/4/5 rotated (0.45 s) at -6; footsteps_large_robot01 slice (0.04 / 4.38 / 6.69 / 9.16 s, 0.42 s) at -9; impact_heavy_stone_crackle 0-0.5 s at rate 0.8 at -12; street only, impact_junkyard from 3.25 s (0.5 s) at -22. 0.125 s later: robot_servo_rotation slice (0 / 1.25 / 2.25 / 3.5 s, 0.35 s) at -13 and junkyard 3.25 s (0.35 s) at -24.
- **Jump / push-off:** impact_metal_debris_stinger 0-1.0 s at -13 (0.08 s before the toe-off); pushoff_2 (high or roof) at -6 or pushoff_1 (street) at -8; whoosh_deep_passby from 0.55 s (1.3 s, mono-folded) at -13, about 0.17 s after.
- **Transform robot->jet:** airborne uses transform_5 at +4 then lock_1; on the ground while running uses transform_2 at +1 then lock_3. The fold sound starts 1 frame before the fold and fades -24 dB from +14 to +22 frames; servo 0-1.5 s at -13 on top. The lock comes at +12 frames (+10 on the ground) at -4, or -10 without the stinger when the ignition follows within 3 frames; otherwise add the stinger at -17.
- **Ignition** (at the fold end): ignition_1 (first) or ignition_4 (ground) for 2.4 s at -6.5; crackle 0-0.8 s at -7.5 (sub boom); stinger 0-0.6 s at -10; jet_fighter_pass from 5.5 s (1.6 s) at -9; jet_turbine_flyover02 from 2.0 s (2.5 s) at -7; jet_engine_whistle_spool from 8.0 s (0.6 s, rate 0.7->1.0) at -11, 0.33 s before. Duck the beds 6 dB over the 0.25 s before.

**Jet mode**
- **Loops:** loop_jet_roar_cruise at about -12; turbine whine at about -17; loop_jetbed_original at about -16; sub at -12 under dives and pulls only; air rush synthesised; loop_wind_fall at about -4 plus an envelope while diving.
- **Climb after a ground take-off:** climb_2 (3 s) at -7, and ramp the roar pitch 0.92->1.12.
- **Close fly-past of the camera:** jetpass_1 at -4 on the closest approach, plus crackle at rate 0.6 at -16.
- **Braking / slow-down:** spool-down = the roar at rate 1.0->0.75 over 1 s at -12, plus the whoosh from 0.5 s at -16, plus loop_wind_gusts_high for about 1.7 s at -10.

**Transform jet->robot**
- transform_1 at +1 (1 frame early), lock_4 at +12 frames at -4 plus the stinger at -17, servo at -13.
- Engine cut: the roar spools down, rate 1.0->0.6 over 0.6 s at -10.

**Landing**
- impact_1 (1.4 s) at -2; impact_3 at -10; crackle at rate 0.7 at -2 (sub drop); junkyard 0-1.4 s at -5 with a decay; junkyard from 3.25 s (0.9 s) at -14 after 0.375 s.
- Optional city reaction: car_brake_skid from 0.15 s at -14, from a nearby car.

**Roll**
- roll_1 at -4, its first hit at 0.104 s on the shoulder contact.
- scrape_heavy_metal_concrete from 0.2 s at -14 and metal_drag_concrete from 11.7 s at -8, both gated to contacts.
- Shoulder: crackle at -10 on its peak and junkyard at -15. Hand plant: stinger at -14.
- Get-up: robot_servo_rotation from 2.25 s (0.8 s) at -10.

**Ambience**
- loop_city_street at -5, then -4 / -10 / -15 / -18 dB at listener height 2 / 40 / 120 / 260 m, ducked 4 dB for 0.33 s on each robot step.
- loop_wind_gusts_high on roofs and up high at about -8.
- Robot idle: Roadster motor_whine or hv_hum at a low level, or a MetaSound hum. (why: It reproduces the approved v5.3 design (build_sound.py and orig_map.json levels) with JC's own transformation sounds as the lead layer, and adds the loops a game needs that the film never had: idle and throttle states, and continuous flight.)
- **Effects implementation route**: Rebuild only the important effects, triggered by the same events (anim notifies: footstep, pushoff, landing, roll contact, ignite, brake, low flight):
1. **Afterburner:** a mesh cone plus nozzle disc with a translucent additive material porting _flame_volume_material: the colour ramp, a radial ^3 falloff, diamonds every 0.9 m, view factor 1-0.88|dot(CameraVector, axis)|^1.5, flicker, and an ignition flash x2.6. Add a point light (1, .58, .28). Burner on above an afterburner throttle, nozzle glow only at idle.
2. **Footstep and landing dust:** lit, soft, translucent sprite rings in the film's colour (0.42, 0.385, 0.335), with the radius, height and lifetime numbers above.
3. **Sparks:** velocity-aligned sprites with a 3400->1100 K blackbody ramp, gravity, one bounce, cooling to transparent.
4. **Chips and debris:** a few convex-hull meshes with simple ballistic motion and one bounce.
5. **Crack:** a deferred decal plus about 14 tilted slab meshes. Skid and roll marks are decals.
6. **Jet wash:** puff sprites behind the ground point when below 32 m, plus paper and leaf cards.

Niagara is fine where it can be authored. If headless Niagara authoring is impractical, copy the Nuketown project's C++ pooled sprite/mesh system (NkVfx.cpp, NkFx.cpp, Python-made M_FxAlpha / M_FxAdd).

Skip heat haze and wing vapour: the film removed both. (why: The Blender effects are precomputed volumes, GN tables and keyed objects that cannot be exported. The numbers above define the approved look, and JC's earlier CLI-built UE game already proved the pooled C++ route works without the editor UI.)
- **Populating the world beyond the film**: For the surrounding landscape and sky backup, use:
- CC0 Poly Haven rocks, cliffs, mountainside, island trees, shrubs, grass and textures, plus kloppenheim_07_puresky as a fallback sky, from ~/CretaceaBlackout/assets.

For traffic variety beyond the film's 5 cars, use:
- The Nuketown kit vehicles (school bus, army truck, jeep, truck cab, sedan) and props (hydrant, barrel, crate).

For AI air traffic or wingmen, use:
- The Nuketown veh_napalm_jet / veh_spy_plane, or the Meshy stealth jet.

Copy into the game project; do not move the originals. (why: These are the only clear, already-local, licence-known assets that fit a city and landscape. The CC0 ones are free to ship; the rest are JC's own generated assets.)

## Tests run
- Headless probe of the v5.3 master's CITY (collections, unique meshes, triangles, depsgraph instances, materials, images, world, lights, colour management, compositor, FX object names): Tools/memgate_opt.sh run --need 4 -- /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup ~/RobotUltraBlender/master/v5_rev5/master.blend --python .../world_sound/probe_city.py
  -> PROBE_CITY_DONE. 20,779 instances; 74 procedural city materials; 0 city images; sun 4.6 (1,.9,.76), elevation 59.34°; AgX Medium High Contrast; white balance 6800 K.
- Second probe: prop placement ranges, UV layers and attributes on city meshes, roof-prop and furniture point attributes, FX materials: same memgate/Blender command with probe_city2.py
  -> PROBE2_DONE. uv_layers [] on every city mesh tested. FACE attribute 'brand' (and 'leafrand' on leaves). ROOF_props has 17,633 points with pid/rotz/scl. Props only at x ±18.6 / ±19.2 / ±20.6 and the median. Cars on lanes ±4.25 / 7.75 / 11.25 and parked at ±16.8.
- Traffic key check: memgate + Blender -b master.blend --python probe_car.py
  -> Each car has 2 BEZIER keys (f1 -> f720). car_sedan_0 runs y -59.18 -> -450.74, so it eases in and out.
- Loudness, duration and rate of the 17 library SFX and of other local loop candidates: ffprobe + ffmpeg -af ebur128=peak=true loops over ~/RobotUltraBlender/sfx/*.mp3, TeslaRoadster sfx, SFX CLAUDE, Nuketown audio
  -> All library files are 48 kHz. Integrated loudness ranges from -11.2 LUFS (junkyard) to -28.9 (gusts); jet_pass_overhead is -15.3 LUFS over 36.4 s. Roadster loops: motor_whine -24.0, thruster_loop -14.8.
- Steady-region and whine-pitch scan of the jet, wind and city sources: /opt/homebrew/bin/python3 tools/loopscan.py ... ; tools/envelope.py ...
  -> Whistle idle 0-4.5 s (0.75 dB spread), high 6-11.5 s. Dark roar 12-24 s. Turbine 2-5 s. jetbed_2 spread 0.59 dB. Freefall best window 47-57 s.
- Built 9 seamless proof-of-concept loops and checked the seams on a two-copy tile: /opt/homebrew/bin/python3 tools/make_loops.py .../world_sound/loops
  -> All 9 written as 16-bit 48 kHz WAV. Seam sample jump is under the 99th-percentile sample step on every loop. Seam 100 ms RMS is inside the p5-p95 band after re-picking the cruise (13.65-23.4 s) and gust (21.45-31 s) points. True peak is at or below -1.0 dBTP.
- Visual check of the city look: sheet.py (PIL): 3 contact sheets of 4 v5_rev5 960x540 frames each, plus 2 crops of the 4K final; 5 image reads in total
  -> Sunny, hazy Manhattan-like avenue. Facades read well at drone distance and are flat (painted windows) up close. Trees, cars and signals are convincing. There is a blue skyline haze.
- UE 5.9 engine facts: grep DataDrivenPlatformInfo.ini; read SoundFactory.cpp and AudioEditor.Build.cs
  -> METAL_SM6 has bSupportsNanite=true. The Apple editor has WITH_SNDFILE_IO=1, so it imports wav/aiff/ogg/flac/opus/mp3 and converts non-16-bit WAV to 16-bit.
- Search for reusable local assets and audio: find ~/Desktop ~/Downloads ~/Documents for audio (19,215 files) and models (8,529 files), filtered by keyword; read the Nuketown README and aircraft.json; read Cretacea ASSET_SOURCES
  -> Candidates are listed in the findings. There is no jet-engine loop source outside the film's own files.
- Process hygiene: ps -p 32197,33219
  -> Both background probes exited. No processes left; no UE project or editor was started (test project size 0).

## Risks
- The 17 library SFX are Epidemic Sound subscription content. Epidemic's standard licence is for video productions, and use inside a distributed game or app may not be covered. The Seedance-generated originals' terms depend on the generating service. | impact: A public or shared build could breach the licence. | mitigation: Keep them for JC's private build. Before sharing, confirm with Epidemic or replace them with owned sounds: the Roadster numpy kit, MetaSound synthesis, or VARCO/ElevenLabs generations by JC. Note that JC's transformation sounds (sfx_orig) are the ones he asked for.
- No UVs on any city mesh, and every material is procedural node math (facades 200+ nodes using a FACE attribute and Camera distance). | impact: A naive FBX import renders flat colours or default materials. Texture baking would need UV unwrapping of 342 blocks and loses the per-building variation. | mitigation: Use the world-position facade master material plus 'brand' carried as vertex colour. Use world-aligned CC0 or baked tileables for asphalt, sidewalk and roof. Turn off auto lightmap-UV generation if Lumen is used.
- About 66M instanced triangles (trees 37.6M, cars 26.3M). | impact: Low fps or memory pressure on the Mac if Nanite is off or the foliage is heavy. | mitigation: Nanite on the tree and car protos (SM6 supports it), or decimated LODs. Measure in the real window mode on an idle machine.
- Only the main avenue is dressed; side avenues and cross streets are bare asphalt between block slabs, and the ground is one flat 16 x 11 km quad. | impact: Free roaming shows an empty film set off the hero street. | mitigation: Dress the side streets procedurally from the same protos and lane rules, and add a landscape beyond the rivers. Or steer the robot gameplay to the main avenue and roofs.
- The sun is fixed to suit one run direction: the robot runs toward the sun and is backlit, which the film fixed with robot-only light-linked fills. | impact: In free play the robot can read as a dark silhouette when heading toward the sun, and the film-matched look may break. | mitigation: A camera-relative fill on Lighting Channel 1 for the robot only, plus altitude-based exposure compensation.
- None of the effects can be exported (precomputed GN tables, keyed volumes and decals), and Niagara systems are hard to author headless. | impact: The effects work can stall or end up generic. | mitigation: Rebuild the 6 key effects from the numbers given. Fall back to the Nuketown C++ pooled sprite/mesh system, which JC's earlier CLI-built UE game already proved.
- Volumetric dust like Blender's (Principled Volume domains) is expensive in real time; the film's landing frame took 137 s in Cycles at 4K. | impact: Frame spikes on landings and take-offs. | mitigation: Lit soft translucent sprite rings with a capped particle count; no heterogeneous volumes.
- Short loops repeat audibly: the original jet bed is 2.4 s and the turbine whine 2.6 s. | impact: Machine-gun repetition in long flights. | mitigation: Keep them under the 9 s cruise roar. Randomise start offsets and pitch slightly. Layer 2-3 loops of different lengths.
- UE loops a SoundWave whole, so the film's in-code crossfaded beds (bed() with loop_end) don't carry over. | impact: Clicks or gaps at loop points if raw regions are imported. | mitigation: Ship pre-cut seamless loops (proof of concept in loops/, seams checked). Pre-convert MP3 and 24-bit WAV to 16-bit WAV.
- Brand and asset rights on extra assets: the Roadster is a Tesla design; the Nuketown, Meshy and Tripo assets fall under the generating services' plan terms. | impact: Trademark or licence issues if the game is published. | mitigation: Prefer the CC0 Poly Haven and film-city assets. Treat the others as private-build content until JC decides.

## Open questions
- Is this game for JC's private play, or will builds be shared or published? That decides whether the Epidemic sounds, Seedance cuts, Roadster and generated assets can stay.
- How big should the open world be beyond the film's 1.5 x 4.7 km island: a landscape with mountains or coast and a sea for the jet, or just the island with its rivers and far shores?
- Should the side streets get props and traffic (procedural reuse of the film protos), or should the playable robot area stay on the dressed main avenue and the rooftops?
- Fixed midday sun as in the film, or a day/night cycle? The v7 materials have no lit windows in daylight, so night would need emission work.
- Should traffic react to the robot (braking and swerving like the film's 8 braking cars), and is any destruction wanted (landing craters in the street)?
- For the missing loops (a true afterburner roar loop, a robot servo whine, idle hum), should JC generate new ones in VARCO, ElevenLabs or Higgsfield? Paid tools need his OK. Or are the film-derived loops plus MetaSound synthesis enough?

## Files
- <scratchpad>/wf1/world_sound/probe_city.py
- <scratchpad>/wf1/world_sound/probe_city.json
- <scratchpad>/wf1/world_sound/probe_city2.py
- <scratchpad>/wf1/world_sound/probe_city2.json
- <scratchpad>/wf1/world_sound/probe_car.py
- <scratchpad>/wf1/world_sound/tools/loopscan.py
- <scratchpad>/wf1/world_sound/tools/envelope.py
- <scratchpad>/wf1/world_sound/tools/make_loops.py
- <scratchpad>/wf1/world_sound/loops/loops_report.json
- <scratchpad>/wf1/world_sound/loops/loop_jet_roar_cruise.wav
- <scratchpad>/wf1/world_sound/loops/loop_jet_roar_bright.wav
- <scratchpad>/wf1/world_sound/loops/loop_jet_turbine_whine.wav
- <scratchpad>/wf1/world_sound/loops/loop_jet_whistle_idle.wav
- <scratchpad>/wf1/world_sound/loops/loop_jet_whistle_high.wav
- <scratchpad>/wf1/world_sound/loops/loop_jetbed_original.wav
- <scratchpad>/wf1/world_sound/loops/loop_wind_fall.wav
- <scratchpad>/wf1/world_sound/loops/loop_wind_gusts_high.wav
- <scratchpad>/wf1/world_sound/loops/loop_city_street.wav
- <scratchpad>/wf1/world_sound/sheet1.jpg
- <scratchpad>/wf1/world_sound/sheet2.jpg
- <scratchpad>/wf1/world_sound/sheet3.jpg
- <scratchpad>/wf1/world_sound/crop_follow540_right.jpg
- <scratchpad>/wf1/world_sound/crop_follow230_left.jpg
- <scratchpad>/wf1/world_sound/audio_files.txt
- <scratchpad>/wf1/world_sound/model_files.txt
