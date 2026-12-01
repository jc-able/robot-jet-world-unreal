# Brief: P46-P47 crash physics (+ P48 sound integration) — roles p47_crash, p48_audio_int

JC, Fri Nov 27 2026 (verbatim; full text in docs/devlog/PROMPTS.md):
- P46, 7:15 PM: "Go ahead and finish checks, and also only include the crash fall looking the same at any speed. We want to make
  sure that physics plays a role in how the crash into a building and falling animation works. If there's momentum and the
  player hits the building at an angle, the robot should bounce off the wall and fall towards the direction that makes sense
  mathematically. And arms and legs should point face, chest, arms and legs should point away from the direction at which the
  character is falling. So if you hit a building at an angle, you would bounce and then turn humanoid, arms and legs facing away
  from the direction the body is traveling. If the player hits the building straight on, then should bounce and fall straight
  down . The transformation animation should be very quick when it comes to transforming during a crash, with the body facing
  away from the direction at which it's traveling."
- P47, 7:16 PM: "If possible, ragdoll physics might be even better."
- P48, 7:18 PM: gunshots = high-caliber rounds; hits on enemy robots = a bullet hitting metal (sounds made offline already, see
  `docs/briefs/p48_sound.md` and the p48 report in `SourceArt/audio/`).

**Scope is ONLY the crash (+ the sound integration).** Not this round: the knockdown overlap after punches, the foot drag on
hard landings, enemy-jet attack timing. Punch knockdowns keep their current path unless a shared ragdoll path is proven safe.
Current code: `RJCharacterCrash.cpp` (`BeginCrash` ~l.169: today a fixed push-off <= 6 m/s, tangent x0.3 <= 8 m/s, horizontal
<= 8 m/s, facing the wall; `UnfoldFall` at `CrashUnfoldRate` 1.8; twist 0.35-0.6 s; `CrashFallBack` face-up clip; `CrashPose`),
`URJMovement::JetCollide` (crash trigger: >= 25 deg into the surface and >= 15 m/s normal speed), tuning `RJTuning.h` "P44 Combat".

## p47_crash — owns `RJCharacterCrash.cpp`, the crash parts of `RJCharacter*.cpp` / `RJMovement.cpp` / `RJCharacterCamera.cpp`,
new physics files, the physics asset (`Content/RobotJet/Character/`, made by an editor helper you add), crash tuning,
`Tools/test/rules_p47_crash.py`, crash bot scenarios
1. **Bounce by the impact physics.** At the hit, split the jet's velocity v by the surface normal n (3D) into v_n (into the
   surface) and v_t. Post-impact v' = -e * v_n + v_t - dv_t, with the Coulomb friction impulse dv_t = min(|v_t|, mu*(1+e)*|v_n|)
   along v_t. The robot crumples, so e is low and may fall with speed (targets: head-on 80 m/s -> ~4-6 m/s back, 200 m/s ->
   ~8-12 m/s back), mu ~0.3-0.5; the speed matters (faster -> farther, monotonic). After the bounce: gravity + the spread body's
   air drag (horizontal speed decays over ~1-1.5 s). Result: a **head-on hit bounces back a little and falls straight down**
   (touchdown within ~15 m of the wall foot from 100 m up, along-wall drift <= 3 m); an **angled hit deflects along the wall** the
   way the reflection says, farther at higher speed. Steep terrain uses the same formula.
2. **Very quick transform:** the emergency unfold done <= 0.30 s after the hit stop (the film's unfold much faster, stage swaps
   kept), the body already turning back-first during it.
3. **Back-first fall:** from the end of the unfold to the touchdown the body travels back first — the back faces the velocity;
   face, chest, arms and legs point away from it (trailing). As gravity bends the path the body follows it continuously (head-on:
   face up, limbs up while falling straight down). The free roll about the velocity axis: head away from the wall / up; no flips.
4. **Ragdoll (preferred, JC P47).** Make the fall and the ground impact physical with Chaos: a PhysicsAsset for `SK_Robot43`
   with bodies on the main group bones only (torso/body incl. wings, head, upper arm / forearm / hand L/R, thigh / shin / foot L/R;
   never one body per part bone), shapes fitted to each group's parts, joint limits; drag per body (limbs higher drag per mass
   than the torso, so they trail for a real reason) and a physical-animation drive / torso assist that holds item 3's shape while
   staying physical. Recommended architecture (decide on evidence): the torso follows item 1's trajectory and item 3's frame
   kinematically while the limbs simulate (deterministic, testable), switching to a full ragdoll for the ground impact, the slide /
   tumble and the settle; then blend from the ragdoll's final pose into `GetupBack` (face-up) or a roll-over first (face-down).
   Every visible stage mesh must follow (leader-pose followers), the capsule / actor and the camera follow the torso. **If a stable
   ragdoll is not working by 10:30 PM EST**, ship the same physics kinematically (item 1 trajectory, item 3 frame, the crash fall clip
   with procedural limb flail growing with speed) and say which shipped and why.
5. **Ground:** the back touches first (never the feet), dust / cracks as now, a slide whose length grows with the horizontal speed
   at touchdown (friction), settle, get-up. Holding the stick must not cut the get-up into a skidding spin (critic: `A_GetUpBack`
   handed to `A_Run` in one frame with a 120 deg body spin and a 130 cm foot skid) — the run takes over only from the get-up's
   `run_ok` with a blend.
6. Camera: the crash camera keeps the body in frame from the hit to the get-up, smooth (no swing > ~90 deg/s on its own).
7. Sounds: `crash_impact` at the hit (gain by impact speed), `crash_land` once at the ground touchdown (lighter thuds for any
   secondary bounce), `crash_fall` loop while airborne.
8. Tests: bot crash matrix — 0 deg (head-on), 30 deg and 60 deg from head-on (60 = 30 deg to the wall, still a crash) x 80, 150,
   250 m/s x ~100 m up, plus one low (~25 m) and one steep-terrain case; per-frame CSV of torso position, velocity, back vector,
   chest_up, hand / foot positions relative to the torso, contacts, phase. **Rule 27** (crash physics): (a) post-impact velocity
   matches item 1 within 10 deg / 20 %; (b) touchdown distance grows with speed per angle; (c) head-on touchdown within 15 m of
   the wall foot, drift <= 3 m; (d) angled cases land displaced along the wall the right way; (e) transform <= 0.30 s; (f) >= 80 %
   of airborne frames after the unfold with |v| > 5 m/s have angle(back, v) <= 35 deg and hands + feet behind the torso
   (dot with v < 0); (g) the back / torso touches first, face-up before the get-up (or a roll-over); (h) stability: no body speed
   spike > CoM speed + 30 m/s, no NaN, no ground penetration > 20 cm at rest, settled <= 3 s after touchdown, crash <= 12 s.
   Full headless suite + check_rules 0 FAIL; rendered sheets of every matrix case from a fixed side camera (`-rjdbgcam`) and the
   game camera; commit.

## p48_audio_int — owns `Tools/ue/content/import_audio.py` runs, the hit-cue code in `RJCombatComponent.cpp` (~l.218-226),
`Tools/capture/build_soundtrack_v7.py` cue mapping (+ a v11 copy if you prefer), `SourceArt/audio/` touch-ups
1. Import the p48 sounds into Unreal (`Tools/ue/run_py.sh .../import_audio.py <tag>`), confirm the assets and `DA_*` cue maps.
2. Hit cue: when a blaster / jet-gun hit lands on a character (robot or jet, enemy or player), play `bullet_hit_metal` at the
   hit point (variants rotate; 20/s safe); world hits keep the surface impact (`blaster_impact` / `gun_impact`).
3. The offline capture soundtrack must carry every gun sound the game plays, including ENEMY fire and metal hits (the v9 critic
   found the takes had no enemy-fire sound): map the new keys, read enemy fire from the CSV (`-rjlogenemy` if needed).
4. From the P48 review (commit 7ab8962, `SourceArt/audio/review_p48/`): add random pitch per play in `RJAudioComponent` as
   `cues.json` rules ask (shots +-3 %, metal hits +-6 %; today it only rotates variants); jet-gun metal hits at volume 0.6 and at
   most one per 0.05 s per shooter; replace the two synthetic ricochet whines (metal variants 6 and 8 — pure falling tones, the
   same signature as the old sci-fi zap) with generated real ricochets (ElevenLabs "bullet ricochet off steel", P48 cap 2,500
   credits, 293 spent) or drop them; check the `jet_guns_tail` wind-down does not read as a sci-fi power-down; fix the metal
   variant that goes over full scale at its cue gain. Import and the C++ hook land together (never one without the other).
5. Verify in a render run: cue triggers in the CSV (`cue_db`), a 10 s combat soundtrack demo
   (`SourceArt/audio/demo_p48_ingame.m4a`) built from a real run's cues; commit.

Shared files (`RJCharacter.h`, `RJTuning.h`, `Config/DefaultGame.ini`, `check_rules.py`, `cpp_interfaces.md`): only inside your
marked blocks (`// P47-crash` / `// P48-audio`; one cpp_interfaces section each). Keep the module compiling; if a build breaks in
the other role's file, wait ~3 min and retry; never edit, revert or stash the other's work; commit only your own paths.
Engine runs only through `Tools/ue` helpers (project lock; long jobs in the background, short polls, no call blocking > 2 min);
stop only your own PIDs, never pkill / killall; images <= 1600 px, <= 15 image Reads.
