# Robot Jet World

An open-world game in Unreal Engine 5.9 where you play two transforming robots. The first runs, jumps off a 240 m tower and
folds into a fighter jet in stride, flies anywhere over a 16 km world with a city, forests and mountains, and unfolds back into a
robot that lands, rolls and runs on. The second is a Miami Blue Lamborghini robot that folds into the car mid-jump, lands with
sparks and drives on, then unfolds back into a running robot. Enemy transformers attack on the ground and in the air. The game was
built by AI coding agents (Claude Code) under the author's direction; the 3D models, reference videos and many sounds were made
with AI tools. This repository is the complete project in its current form: the C++ game, the Unreal content, the tools the
agents wrote, the tests, and a devlog of every prompt, decision and number. Download it, play it, and keep building it.

## Start here (if you came from the video)

### Just want to play? (Mac)
Download `RobotJetWorld-0.2.0-macOS.zip` from the
[Releases page](https://github.com/jc-able/robot-jet-world-unreal/releases/latest), unzip it and open `RobotJetWorld.app`
(Apple silicon, macOS 14 or newer; keyboard and mouse or an Xbox controller). The app is signed ad hoc and not notarized by
Apple, so macOS blocks it the first time:
- macOS 15 or newer: double-click the app, choose **Done** in the warning, then open System Settings > Privacy & Security,
  scroll down to the line that says RobotJetWorld was blocked and click **Open Anyway**.
- macOS 14 or older: right-click the app, choose **Open**, then **Open** again.
- Or in Terminal: `xattr -dr com.apple.quarantine ~/Downloads/RobotJetWorld.app` (change the path to where you unzipped it).

It starts full screen. **Tab** (pad: **D-pad Up**) switches between the jet robot and the Lamborghini robot; **F** (pad: **Y**)
transforms. The Lamborghini's engine, tyre, gear-shift, landing and crash sounds are not included (see "Sound" below), so the
car drives silently apart from its transformation sounds.

### What you need
- **A Mac with Apple silicon.** That is the only setup this was built and tested on (macOS 26.5). Windows and Linux are
  untested: the C++ and content are standard Unreal, but the helper scripts are macOS shell scripts.
- **Unreal Engine 5.9** from the Epic Games Launcher (<https://www.unrealengine.com>). The scripts expect it in the launcher's
  default place, `/Users/Shared/Epic Games/UE_5.9`; set `RJ_UE` to your engine folder if it is elsewhere.
- **Xcode** to compile the C++ module (tested with Xcode 26.6, macOS SDK 26.5; the game targets macOS 14 or newer).
- **Python 3** for the test tools (`python3` on your PATH; numpy and Pillow for some checks), and `ffmpeg` for the rendered-run videos (set `RJ_FFMPEG` if it is not on your PATH).
- About 1.5 GB for the clone, plus 3-5 GB for Unreal's build and cache folders once you open it. No file is over 50 MB.
- Optional, only to rebuild art, animation or sound: Blender 5.2, ffmpeg, numpy and Pillow (see "The art pipeline" below).

### Open and run it
1. Clone or download this repository:
   ```sh
   git clone https://github.com/jc-able/robot-jet-world-unreal.git
   cd robot-jet-world-unreal
   ```
2. Open `RobotJetWorld.uproject` with Unreal Engine 5.9 (double-click it, or pick it in the Epic Games Launcher's Library).
   Unreal says the `RobotJetWorld` module is missing and asks to rebuild it: choose **Yes**. It compiles the C++ module with Xcode
   (a minute or two). Or build it first from a terminal:
   ```sh
   Tools/ue/build_editor.sh build1     # runs in the background; done when Saved/BuildLogs/build1.status says DONE rc=0
   ```
   To edit the C++ in Xcode, generate the project files once:
   `"/Users/Shared/Epic Games/UE_5.9/Engine/Build/BatchFiles/Mac/GenerateProjectFiles.sh" -project="$PWD/RobotJetWorld.uproject" -game`
3. The first open compiles shaders and builds Unreal's caches. On a machine that has never opened the project this can take a
   long time (tens of minutes); later opens are quick.
4. Press **Play** in the editor (the editor opens the world map `L_World`). Or, after the module is built, double-click a dev
   launcher in the repo root: `Play Robot Jet (dev build).command` (the jet robot) or `Play Lamborghini (dev build).command` (the
   Lamborghini robot on the street, no enemies). They run the editor binary in game mode, full screen, and find the project next
   to themselves.

### Package the Mac app yourself
```sh
Tools/package/package_mac.sh pkg1     # Shipping BuildCookRun in the background; poll Saved/PackageLogs/pkg1.status
Tools/package/finish_app.sh --clean   # Build/RobotJetWorld.app: name, version, Retina, strip, ad-hoc sign, verify; deletes the cook
```
`package_mac.sh` refuses to start with less than 30 GB free (`RJ_MIN_FREE_GB` changes that); `RJ_PKG_ARCHIVE=0` saves about
1.2 GB by skipping the archive copy. The app is signed ad hoc (not with an Apple Developer ID) and not notarized.
`Tools/package/run_app.sh <tag>` test-launches it with screenshots and quits by itself (window hidden and silent by default;
`RJ_SHOW=1` shows it).

### Controls
Full list: [`HOW_TO_PLAY.md`](HOW_TO_PLAY.md). In short:

| Action | Keyboard + mouse | Xbox controller |
|---|---|---|
| **Transform** (robot <-> jet, robot <-> car) | F | Y |
| **Switch robot** (on foot: jet robot <-> Lamborghini robot) | Tab | D-pad Up |
| Run / steer | W A S D | left stick |
| Jump | Space | A |
| Camera | mouse | right stick |
| Robot: fire the arm blaster / aim / punch | left mouse / hold right mouse / V | RT / hold LT / X |
| Jet: throttle / afterburner / brake | W / hold Shift / S | RT / hold RT fully or A / LT |
| Jet: guns | left mouse | X |
| Car: throttle / brake, reverse / handbrake (drift) | W / S / Space | RT / LT / RB |
| Car: guns / missile | left / right mouse | X / B |
| Enemies on / off | N | D-pad Down |
| Back to the tower roof | R | View (tap) |
| Show / hide the controls card | H | hold View |
| Pause (then Q twice = quit) | Esc | Menu (then B twice) |

### The bot test harness (`Tools/test/`)
The game has scripted bots: a bot scenario plays the game headless (no window, no sound), writes one CSV row per frame and a log
of every sound cue, and a set of rules checks the result. Run a scenario (needs the built C++ module):
```sh
Tools/test/run_scenarios.sh demo film:45:T                    # the jet robot: avenue flight, unfold, roll, run (45 s, test map)
RJ_BASE_RULES=check_rules_car.py RJ_RULES=rules_car.py \
  Tools/test/run_scenarios.sh demo car_cycle:66:T:car car_switch:60:T:car   # the car: 3 folds + 3 unfolds; 10 robot switches
```
An item is `scenario:seconds[:map[:character[:render]]]` (map `T` = the test map `L_Test`, `W` = the world `L_World`). The results
go to `Saved/RJTest/`: `<prefix>_<scenario>.csv` (per frame), `..._cues.csv` (sound cues) and `<prefix>_rules.txt` (PASS / FAIL per
rule). The full suites are `Tools/test/suite_jet.txt` (58 jet scenarios) and `Tools/test/suite_car.txt`; `Tools/test/gate_tf.sh`
runs both. `Tools/test/golden_diff.py` compares a jet run frame by frame with a saved "golden" run: make your own baseline first
with `golden_diff.py --make-golden <prefix>` (the author's golden set is not in the repository). Rendered runs with screenshots,
review videos and contact sheets: `Tools/test/render_tf.sh` and `Tools/test/render_world.sh` (the game window stays invisible:
`RJ_SHOW=1` shows it). Bot scenario names are in `Source/RobotJetWorld/Private/RJGameModeBots*.cpp`; the command-line flags
(`-rjbot`, `-rjchar`, `-rjlog`, `-rjshots`, `-rjquit`, ...) are documented in `docs/build/cpp_interfaces.md`.

Every engine run goes through `Tools/ue/` (`build_editor.sh`, `run_py.sh`, `run_game.sh`), which holds a lock (`.ue.lock` in
the repo root) so two runs never use the project at once. `RJ_MEMGATE` can name an optional RAM-gate script (the author's machine
used one); without it the commands run directly.

### The art pipeline (what needs files that are not here)
The tools that MADE the content are all here, but several need inputs that are not in this repository:
- `Tools/blender/char/`, `Tools/blender/loco/`: the jet robot's export from the author's film master (`~/RobotUltraBlender/...`,
  not included) and its Tripo animation retargets (a paid Tripo account).
- `Tools/blender/car/`: the Lamborghini's fold masters, retargets and exports from the transformer pipeline's chain files
  (`~/MiamiBlueTransformer/...`, not included). The `.blend`, `.fbx`, `.npz`, `.wav` and big image exports are not in git
  (`.gitignore`); the scripts regenerate them from those inputs.
- `Tools/world/`: the city, terrain and forest from the film's city (`city.blend`, not included).
- `Tools/audio/`: the jet's sounds are cut from the author's original videos (not included); the generated ones are in
  `SourceArt/audio/generated/`; new ElevenLabs generations need your own key (`ELEVENLABS_API_KEY`, a paid API). The car's sound
  build needs the Epidemic Sound recordings (not included, see below).
- `Tools/fx/`: the Niagara effects were built in a side project (`~/RobotJetWorld_fx`, not included); the built effects are in
  `Content/RobotJet/FX/`.
- `Tools/ue/content/`: the Unreal import and setup scripts (`Tools/ue/run_py.sh Tools/ue/content/<script>.py <tag>`); they read
  the exports above.

You do not need any of this to play, change, test or package the game: every asset the game uses is in `Content/`.

### Sound
Every sound of the jet robot is in the game. The Lamborghini's V12 engine, tyre squeal and chirp, gear shifts, landings, crash and
some body sounds were built from **Epidemic Sound** recordings that the author licensed for his own use; their licence does not
allow passing the files on, so they are **not in this repository or the app**. Their cue entries are still there, empty: the car
drives silently, apart from its transformation sounds. [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) lists the 19 recordings
(names and Epidemic ids), the cue keys each one fed, and how to plug in your own sounds.

### Known issues
From the last independent check of the Lamborghini (`docs/status/check_lambo_final.md`) and the jet's open list
(`docs/HANDOFF.md` section 6):
- The middle of the car's fold and unfold (5-9 frames) can look like a torn car body. Its colours were fixed; its shape was not.
- The wheels stop spinning during the unfold while the car still rolls (visible from the side).
- No tyre smoke when drifting.
- After a very big drop that crashes the car, the camera whips round fast.
- Deep water stops the car dead (it does not unfold by itself).
- The car's paint reads greyer than the concept sheets; its gun flashes do not show from the chase camera; the switch camera
  starts close and pulls back.
- A few car test scenarios from the spec were never written, and a few car rules are looser than the spec.
- Jet: after a knockdown the enemy can get up inside the player; heavy landings drag a foot; enemy jets sometimes wait long
  between attacks; missiles are built but switched off.
- Frame time on the big world's roof views is about 18 ms (p95, 1440p) on the test Mac.
- Headless test runs log one handled engine "ensure" about the material quality level; it is harmless.

Fixes for several of these were written but not tested; they are parked in `docs/status/lambo_repair_cpp_wip.patch`
(`git apply` it, rebuild, run the car suite; the steps are in `docs/status/lambo_repair_cpp.md`).

### How it was made: the devlog
[`docs/devlog/README.md`](docs/devlog/README.md) is the way in: every prompt word for word (`PROMPTS.md`), every decision with
its options (`DECISIONS.md`), the chapters with time, tokens and credits (`DEVLOG.md`), the timeline, and the before / after
pictures and clips in `docs/devlog/media/`. The project's state for a new session is in [`docs/HANDOFF.md`](docs/HANDOFF.md);
the design contracts are `docs/SPEC.md`, `docs/SPEC_V3_P44.md`, `docs/INTERFACES.md` and `docs/build/cpp_interfaces.md`; the
briefs each agent got are in `docs/briefs/`, and what each agent reported is in `docs/status/`.

### Licences
- **Code** (C++, scripts, tools, config): MIT No Attribution, [`LICENSE`](LICENSE). Use it for anything; no credit needed.
- **Content made for this project** (models, rigs, animations, textures, materials, effects, sounds, images, videos, devlog
  media, docs): CC0 1.0, public domain, [`LICENSE-ASSETS.md`](LICENSE-ASSETS.md).
- **Third-party and AI-generated content** (Unreal Engine, Tripo, Higgsfield / Seedance / Nano Banana, ElevenLabs, Poly Haven,
  Epidemic Sound): credited in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md), which also holds the disclaimer. Their
  commercial-use rights are set by each provider's own terms, which we do not control: check them before you use the content.

### Contributing
Fork it, change it, ship your own version: you do not need permission. To send a change back, open a pull request with a short
description and how you tested it (a bot scenario and its rules report is ideal). If you change shared code, check that the jet
still behaves the same: run the jet suite (`Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_jet.txt)`) before and
after and compare with `golden_diff.py`. Contributions are accepted under the same licences (MIT-0 for code, CC0 for content).
`CLAUDE.md` holds the standing rules the original AI sessions followed (keep the devlog current); adapt it or drop it.

### What is not in this repository
Unreal's generated folders (`Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`), the packaged app (`Build/*.app`; it is
on the Releases page), the big regenerated exports (`.fbx`, `.wav`, `.blend`, big images; see `.gitignore`), the author's golden
test set and his private tools. The Epidemic Sound recordings and the sounds built from them were removed (see "Sound"). The docs
still name some of the author's folders (`~/RobotJetWorld`, `~/MiamiBlueTransformer`, `~/RobotUltraBlender`): they describe the
original build machine. In this public copy the scripts find the repository from their own location, and private paths, account
ids and session ids were removed from the files.

---

## Folder layout

| Folder | What is in it |
|---|---|
| `Source/RobotJetWorld/` | The C++ game module: the transforming characters (`RJCharacter*`, `RJCarCharacter*`), movement (`RJMovement`), camera, combat and enemies, audio cues, HUD, game modes and the test bots (`RJGameModeBots*`) |
| `Content/RobotJet/` | Unreal assets: `Maps/` (`L_World` the open world, `L_Test` the test map), `Character/` (the jet robot), `Car/` (the Lamborghini), `City/`, `Environment/`, `FX/`, `Audio/`, `Data/` (game config, clips, cue assets), `Props/` |
| `Config/` | Engine, game and input settings; gameplay tuning in `DefaultGame.ini`, section `[/Script/RobotJetWorld.RJTuning]` |
| `Tools/ue/` | Engine wrappers: build the editor module, run Python commandlets, run the game (headless or hidden), the project lock |
| `Tools/test/` | Bot scenario runner, rules checkers, golden diff, render scripts and contact sheets |
| `Tools/package/` | Package, finish and test-launch the Mac app |
| `Tools/blender/`, `Tools/world/`, `Tools/audio/`, `Tools/fx/`, `Tools/lambo/` | The art, world, sound and effect pipelines (Blender, Python) |
| `Tools/capture/`, `Tools/reference/`, `Tools/workflows/` | Video capture of test takes, research probes, the multi-agent workflow scripts of the original build (a record) |
| `SourceArt/` | The pipelines' data: character and car exports (sidecars, reports, review media), sound sources and reports, world data, licence notes |
| `docs/` | `HANDOFF.md` (the project state), specs, interfaces, `status/` (each agent's report), `briefs/`, `reference/` (research), `devlog/` |
| `Build/` | The packaged app goes here (`Build/README.md`); the app itself is not in git |
