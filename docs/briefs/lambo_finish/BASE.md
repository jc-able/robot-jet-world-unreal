# Lambo finish round: shared rules for every agent

Lead: the Mon Nov 30 2026 session. JC's P68 (9:59 AM): "Go ahead and complete the project." The plan, the roles and who owns
which files: `docs/briefs/lambo_finish/PLAN.md` (read it; never write files another role owns).

## The project
JC's Unreal Engine 5.9 game `~/RobotJetWorld` (git branch `lambo`: never switch branches, never merge, never push unless your
role says so). The second transformer, the Miami Blue Lamborghini robot <-> car, is in the game as v0
(`docs/status/lambo_ingame_v0.md`: `-rjchar=car`, round 8's jump fold, Drive, the hop unfold, the robot on foot with only 5 real
moves). This round finishes it to the spec's phases 3-7: `~/MiamiBlueTransformer/12_game/spec/SPEC_LAMBO.md` (v2.4; the sections
your role names) plus the lead decisions in `~/MiamiBlueTransformer/12_game/spec/spec_v23_notes.md` (D53-D58: the fold is JC's
jump, P61). Start points: `docs/HANDOFF.md` section 8, `~/MiamiBlueTransformer/STATE.md`, the status files your role names.

## JC's words that rule the car (verbatim: `docs/devlog/PROMPTS.md` P56-P65)
- P58: the transformation happens in stride: robot -> car while sprinting, the car rolls on; car -> robot while rolling, the robot
  lands running.
- P61: a quick running stride, a jump when the last foot leaves the ground, a quick tug of the legs and arms like the jet, legs
  tucked (not running), the fold done in the air, the Lamborghini falls about 10 ft and lands with sparks flying, rolling on;
  "it should happen really fast"; "natural".
- From the jet build (P40-P48): a normal third-person game feel, no body sway, nothing pops, physics that makes sense, easy
  controls; gunshots are high-calibre rounds, hits on robots sound like a bullet hitting metal.

## The jet must not change (rule J)
The 58-scenario jet suite + the golden diff (`docs/status/lambo_phase0.md`, `Tools/test/suite_jet.txt`,
`Tools/test/golden_diff.py`, golden set `Saved/RJTest/golden_jet/`) stays bit-identical after every C++ or shared-content
change (about 9 minutes headless). Never edit the jet's scripts or content in place (copy to `*_car*`);
`git status --porcelain Content/RobotJet/Character Content/RobotJet/Data/Clips` must not change.

## Machine rules (JC works on this Mac while you run)
- Unreal only through `Tools/ue/` (`build_editor.sh`, `run_py.sh`, `run_game.sh`; exclusive lock `ue_lock.py --wait N`, exit 75 =
  busy: wait and retry; several agents share the engine, so hold it only as long as a step needs). Never `-log`, never the
  editor UI, never `RJ_SHOW`: nothing may appear on JC's screens (render runs are invisible through `ue_hidden.sh`).
- **Silent, too (JC P69, Mon 4:15 PM: he screen-records while agents test):** every game or app run is silent. `run_game.sh render`
  and `ue_hidden.sh` add `-nosound` (headless runs always had it); never set `RJ_SOUND`; launching any other way, pass `-nosound`
  yourself. Never play audio on this Mac (no afplay / ffplay / a player). Sound is checked on the cue logs, the CSV and offline
  mixes; a sound demo for JC is a file the lead sends him.
- Blender 5.2: `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup`, always under the RAM gate:
  `Tools/memgate_opt.sh run --need <GB> -- <cmd>`. Never touch JC's own Blender (no `-b`).
- Stop only PIDs you started (your own `.pid` files); never `pkill` / `killall` / kill by name.
- The Bash tool runs zsh: an unquoted `$VAR` with spaces is not split; a glob that matches nothing aborts the whole command. Long
  jobs in the background (nohup, a log and a `.pid` in your folder), polls under 2 minutes each.
- Disk (lead, 1:30 PM: another project on this Mac is writing tens of GB, so free space sits near 20 GB): start an Unreal import, a
  render run or a Blender render only with >= 15 GB free (SPEC_LAMBO 5.6 asks 12); one render run at a time, its frames deleted
  as soon as its video / sheet is made; packaging needs 30 GB (the lead asks JC). Never delete anything outside your own outputs.
  Old rule (35 GB) replaced. Delete the frame folders, scratch blends and test renders you made once you have
  read them; never delete files you did not create; never touch the old frames in `Saved/Capture` (they wait for JC).
- No paid APIs (Tripo, Higgsfield, ElevenLabs) unless your role says so. Never print keys.
- Images you Read: at most 1600 px, at most about 20 per agent (use contact sheets).
- Commit only your own files with explicit paths: `git commit -m "<what>" -- <paths>` (several agents commit at once; never
  `git add -A`, never commit someone else's files), the message ending with the line
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Big binaries follow the repo's `.gitignore` practice.
- Keep your status file (`docs/status/<the name in PLAN.md>`) current as you go: what is done (commits, numbers), what is left,
  how to re-run. If you stop halfway, the next agent starts from it. Never write REPORT*.md or FINDINGS.md. `docs/devlog/`,
  `docs/HANDOFF.md` and `MiamiBlueTransformer/STATE.md` belong to the lead: do not edit them.
- Make a trivial tool call first; work in small steps. Test your own work: bots, numbers, and rendered runs you look at (headless
  rules do not show motion problems). Default to doubt: a check you did not run is not a pass.
- Your final message (at most 250 words): verdict (pass / partial / fail), what changed (commits), the key numbers, what is
  left, anything the lead must decide.
