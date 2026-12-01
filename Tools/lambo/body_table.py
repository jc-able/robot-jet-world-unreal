#!/usr/bin/env python3
"""Lambo phase 0.5 (SPEC_LAMBO 3.10, 6.2 row 0.5): write docs/status/lambo_400_table.md, every body-size literal in Source
(400, 405, 452, 160, 440 and the other capsule / air-centroid numbers) with file:line and the helper it goes through now, or why
it stays. Each grep hit is matched to one rule below by a text fragment of its line (so line moves do not break the table);
exit 1 when a hit matches no rule or a rule matches no hit (the table is then out of date: add / fix a rule).
Usage: body_table.py [--out docs/status/lambo_400_table.md]"""
import os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
# the greps a reviewer re-runs (from the repo root); /usr/bin/grep: the shell's grep may be ugrep
GREPS = [
    ("body literals 400 / 405 / 452 / 160", r"/usr/bin/grep -nE '(^|[^0-9.])(400|405|452|160)(\.0*)?f?([^0-9.]|$)' Source/RobotJetWorld/Private/*.cpp Source/RobotJetWorld/Public/*.h"),
    ("standing / clip centroids 440 and the air-centroid + 52", r"/usr/bin/grep -nE '(^|[^0-9.])(440|52)(\.0*)?f([^0-9.]|$)' Source/RobotJetWorld/Private/*.cpp"),
    ("the lying-body centroid fallback 125", r"/usr/bin/grep -nE 'FVector\(0\.f, 0\.f, 125\.f\)' Source/RobotJetWorld/Private/*.cpp"),
]
EXCLUDE = ('Public/RJTuning.h',)   # URJTuning defaults: lambo_tuning_table.md

# (file, fragment, class, helper / reason). class: routed (goes through a seam helper now), seam (the helper itself: the jet's
# value for a null def), player-stays (a player-body number that stays, with the reason), enemy (enemy body: stays 400 / 405,
# 3.10), jet-scenario (a jet bot scenario's start or wall offset: car scenarios start through TestPlaceVehicle / StreetStart in
# RJGameModeBotsCar.cpp, 4.5), placeholder (the jet's placeholder clips: the car has none, 3.10), unrelated (speed, time,
# distance, comment), camera (a camera length: 3.3, listed in lambo_tuning_table.md)
RULES = [
    ('RJCharacter.cpp', 'leader at (0,0,-400)', 'unrelated', 'comment (the constructor reads T.CapsuleHalfHeight; ApplyDef re-applies -CapsuleHalf())'),
    ('RJCharacter.cpp', 'A_Run"), 1.0f, 1850.f', 'placeholder', 'placeholder A_Run centroid 440 (jet only: a def with bPlaceholderClips false never builds them)'),
    ('RJCharacter.cpp', 'A_Idle"), 3.0f', 'placeholder', 'placeholder A_Idle centroid 440'),
    ('RJCharacter.cpp', 'Fold(TEXT("A_FoldLevel_L")', 'placeholder', 'placeholder fold clip centroid 440'),
    ('RJCharacter.cpp', 'Fold(TEXT("A_FoldLevel_R")', 'placeholder', 'placeholder fold clip centroid 440'),
    ('RJCharacter.cpp', 'Fold(TEXT("A_FoldDive_R")', 'placeholder', 'placeholder fold clip centroid 440'),
    ('RJCharacter.cpp', 'Fold(TEXT("A_FoldDive_L")', 'placeholder', 'placeholder fold clip centroid 440'),
    ('RJCharacter.cpp', 'TEXT("takeoff"), Bnd, 400.f', 'placeholder', 'placeholder fold boundary: air centroid 400'),
    ('RJCharacter.cpp', 'A_JetPose"), 0.5f', 'placeholder', 'placeholder A_JetPose centroid 400'),
    ('RJCharacter.cpp', 'A_UnfoldFall"), 0.792f', 'placeholder', 'placeholder A_UnfoldFall centroid 400'),
    ('RJCharacter.cpp', 'A_FallPose"), 0.5f', 'placeholder', 'placeholder A_FallPose centroid 400'),
    ('RJCharacter.cpp', 'A_FallLoop"), 1.0f', 'placeholder', 'placeholder A_FallLoop centroid 400'),
    ('RJCharacter.cpp', 'A_LandRoll"), 2.375f', 'placeholder', 'placeholder A_LandRoll centroid 440'),
    ('RJCharacter.cpp', '^Bd(C, 0.f, TEXT("touchdown"), 400.f, 440.f);', 'placeholder', 'placeholder A_LandRoll boundary 400 -> 440'),
    ('RJCharacter.cpp', 'Ev(C, 0.8f, TEXT("getup"))', 'placeholder', 'placeholder landing boundary 400 -> 440'),
    ('RJCharacter.cpp', 'A_LandHeavy"), 1.2f', 'placeholder', 'placeholder A_LandHeavy centroid 440'),
    ('RJCharacter.cpp', 'A_LandLight"), 0.5f', 'placeholder', 'placeholder A_LandLight centroid 440'),
    ('RJCharacter.cpp', 'Ev(C, 0.25f, TEXT("footstep"), TEXT("R")); Put("LandLight"', 'placeholder', 'placeholder landing boundary 400 -> 440'),
    ('RJCharacter.cpp', 'float ARJCharacter::AirZ()', 'seam', 'AirZ(): Def->AirCentroidZ, else 400'),
    ('RJCharacter.cpp', 'float ARJCharacter::CapsuleHalf()', 'seam', 'CapsuleHalf(): Def->RobotCapsule.Y, else 400 (the def writes the same into Tu().CapsuleHalfHeight)'),
    ('RJCharacter.cpp', 'float ARJCharacter::CapsuleRadius()', 'seam', 'CapsuleRadius(): Def->RobotCapsule.X, else 160'),
    ('RJCharacter.cpp', 'Root + 250.f), FVector(W.X, W.Y, Root - 400.f)', 'player-stays', 'foot-IK ground trace 2.5 m above to 4 m below the mesh root (a probe reach, clamped to +-150 cm after): not the capsule; phase 3 may scale it with StepHeight'),
    ('RJCharacter.cpp', 'afterburner_pitch by speed 200 -> 400 m/s', 'unrelated', 'comment (speed)'),
    ('RJCharacter.cpp', 'WallMemoryUntil ? 400.f : 40.f', 'player-stays', 'wall-input sweep look-ahead (4 m / 0.4 m), not a body size; the swept shape is the live capsule'),
    ('RJCharacterCamera.cpp', 'LeafSoft = 160.f', 'camera', '3.3 leaf cone LeafSoft (lambo_tuning_table.md camera section)'),
    ('RJCharacterCamera.cpp', 'L.HideDist + 400.f ? 16.f', 'camera', '3.3 camera rise threshold (HideDist + 4 m): a camera length, x s with HideDist in the car camera phase'),
    ('RJCharacterCrash.cpp', 'M->LockedSpeed = 400.f', 'unrelated', 'speed 4 m/s (the knockback slide)'),
    ('RJCharacterCrash.cpp', 'CrashSlideV = 400.f', 'unrelated', 'speed 4 m/s'),
    ('RJCharacterCrash.cpp', 'CrashTouchdown(FVector(0.f, 0.f, -400.f))', 'unrelated', 'a touchdown velocity (vz -4 m/s)'),
    ('RJCharacterCrash.cpp', 'FVector(0.f, 0.f, 125.f)', 'player-stays', 'CrashFallBack clip without a centroid track: the lying body 125 cm up (jet); the car\'s clip carries its centroid, so the fallback is not reached (phase 3 content report)'),
    ('RJCharacterModes.cpp', '45 at 200, 25 at 400', 'unrelated', 'comment (speed)'),
    ('RJCharacterModes.cpp', 'centroid after - 400', 'unrelated', 'comment; the code uses AirZ()'),
    ('RJCharacterModes.cpp', 'AirZ() + 52.f', 'routed', 'FoldTakeoff fallback: AirZ() + 52 (jet 452)'),
    ('RJCombatComponent.cpp', 'T.MeleeFallback.Z - O->CapsuleHalf()', 'routed', 'melee fist fallback (no hand bone): O->CapsuleHalf() (jet 400); phase1_review problem 3, lambo_phase1b'),
    ('RJEnemyController.cpp', 'Me.Z - E->AGL() - 400.f', 'enemy', 'enemy body (a jet robot): stays 400 (3.10)'),
    ('RJEnemyController.cpp', 'press transform within ~400 m', 'unrelated', 'comment (distance)'),
    ('RJEnemyController.cpp', 'Me.Z - Agl - 400.f', 'enemy', 'enemy body: stays 400 (3.10)'),
    ('RJEnemyController.cpp', 'no 400 m/s loops', 'unrelated', 'speed 400 m/s (comment)'),
    ('RJEnemyController.cpp', 'Goal.Z = Gz + WantAgl + 400.f', 'enemy', 'enemy body: stays 400 (3.10)'),
    ('RJEnemyController.cpp', 'FCollisionShape::MakeSphere(400.f)', 'enemy', 'the enemy jet\'s clearance sphere: stays (3.10)'),
    ('RJEnemyDirector.cpp', 'air 2.5 km out at ~400 m AGL', 'unrelated', 'comment (altitude)'),
    ('RJEnemyDirector.cpp', 'P ? P->AirZ() : 400.f', 'routed', 'director ground fallback under the player: P->AirZ() (jet 400; 3.10 B7)'),
    ('RJEnemyDirector.cpp', 'Gz + 40000.f : Gz + 405.f', 'enemy', 'enemy ground spawn: the enemy body 405 stays (3.10)'),
    ('RJGameMode.cpp', 'SpawnActor<APlayerStart>(TowerRoof + FVector(0.f, 0.f, 405.f)', 'player-stays', 'the placeholder level\'s PlayerStart, made before any pawn exists; every bot run re-places the pawn (TestPlaceRobot / FindTestStart with GroundStartZ()); a car def falls 1.5 m onto the roof at most: the car spawn phase (3/4: StreetStart) owns it'),
    ('RJGameMode.cpp', 'water strip (x 400-440 m)', 'unrelated', 'comment (distance)'),
    ('RJGameMode.cpp', 'SetSpawn(FVector(38000.f, 0.f, C->GroundStartZ())', 'routed', '-rjspawn=water start (and the TestPlaceRobot line after it): C->GroundStartZ() (jet 405), lambo_phase1b'),
    ('RJGameMode.cpp', 'SetSpawn(TowerRoof + FVector(0.f, 0.f, C->GroundStartZ())', 'routed', 'placeholder-level roof start (and the TestPlaceRobot line after it): C->GroundStartZ() (jet 405), lambo_phase1b'),
    ('RJGameMode.cpp', 'C->GetActorLocation().Z - C->AirZ()', 'routed', 'EdgeDistance ground: C->AirZ() (lambo_phase1)'),
    ('RJGameMode.cpp', 'robot capsule (r 160, half-height 400) swept', 'unrelated', 'comment; the code below uses the pawn\'s capsule'),
    ('RJGameMode.cpp', 'the player\'s robot capsule (jet r 160, half-height 400)', 'unrelated', 'comment'),
    ('RJGameMode.cpp', 'PC ? PC->CapsuleRadius() : 160.f, PC ? PC->CapsuleHalf() : 400.f', 'routed', 'ClearAhead capsule: the pawn\'s CapsuleRadius() / CapsuleHalf(); the literals only without a pawn'),
    ('RJGameMode.cpp', 'Pawn() ? Pawn()->GroundStartZ() : 405.f;   // Lambo phase 1 (jet 405)', 'routed', 'FindTestStart / street probe ground start: GroundStartZ(); 405 only without a pawn'),
    ('RJGameMode.cpp', 'the capsule centre 405 cm above the ground', 'unrelated', 'comment'),
    ('RJGameMode.cpp', 'TestPlaceRobot(StreetStart + FVector(0.f, 0.f, 405.f)', 'jet-scenario', 'jet scenario start (car bots: TestPlaceVehicle, 4.5)'),
    ('RJGameMode.cpp', '20000.f - 200.f - 160.f - 500.f', 'jet-scenario', 'blocked_dash: the jet capsule 160 off a wall (jet scenario)'),
    ('RJGameMode.cpp', '-200.f - 160.f - 6000.f, 20000.f, Drop[Sub] + 405.f)', 'jet-scenario', 'landings: jet scenario starts'),
    ('RJGameMode.cpp', 'bWall ? StreetStart + FVector(0.f, 20000.f - 200.f - 4500.f, Drop[Sub] + 405.f)', 'jet-scenario', 'landings: jet scenario starts'),
    ('RJGameMode.cpp', 'Sub < 4 ? StreetStart + FVector(Sub * 40000.f', 'jet-scenario', 'landings: jet scenario starts'),
    ('RJGameMode.cpp', 'TestPlaceRobot(StreetStart + FVector(0.f, -120000.f, 405.f)', 'jet-scenario', 'jet scenario start'),
    ('RJGameMode.cpp', 'BotStart = StreetStart + FVector(0.f, -160000.f, 405.f)', 'jet-scenario', 'jet scenario start'),
    ('RJGameMode.cpp', 'FaceX = StreetStart.X - 200.f - 160.f', 'jet-scenario', 'wall_hit: the jet capsule 160 off the wall face (jet scenario)'),
    ('RJGameMode.cpp', 'FVector(FaceX - K.Gap, StreetStart.Y + K.Y, 405.f)', 'jet-scenario', 'jet scenario start'),
    ('RJGameMode.cpp', 'TestPlaceRobot(FVector(30000.f, 0.f, 405.f)', 'jet-scenario', 'jet scenario start'),
    ('RJGameMode.cpp', 'GroundZ(FVector(BotStart.X, BotStart.Y, 200000.f), 0.f, 300000.f) + C->GroundStartZ()', 'routed', 'forest_run / slopes fallback start: C->GroundStartZ() (jet 405), paired with FindTestStart above (phase1b_review nit, lambo_phase2a1)'),
    ('RJGameMode.cpp', '(or -rjspawn) and its yaw, 400 m back', 'unrelated', 'comment (distance)'),
    ('RJGameMode.cpp', 'BotStart.Z - C->GroundStartZ()) + Hc', 'routed', 'the ground under the jet start: BotStart.Z - C->GroundStartZ() (jet 405), FindTestStart added it (phase1b_review nit, lambo_phase2a1)'),
    ('RJGameMode.cpp', 'through Mach 1 to ~400 m/s', 'unrelated', 'comment (speed)'),
    ('RJGameMode.cpp', 'up to 400 m past', 'unrelated', 'comment (distance)'),
    ('RJGameMode.cpp', 'TestPlaceRobot(StreetStart + FVector(0.f, -200000.f, 405.f)', 'jet-scenario', 'console "place" test (jet)'),
    ('RJGameModeBotsCombat.cpp', '{ 8000.f, 90.f, 400.f, 0.f }', 'unrelated', 'crash_low case: height 4 m'),
    ('RJGameModeBotsCombat.cpp', 'Street = StreetStart + FVector(0.f, -20000.f, 405.f)', 'jet-scenario', 'combat scenario start (jet)'),
    ('RJGameModeBotsCombat.cpp', 'SpawnOne(1, TowerRoof + FVector(1000.f, 0.f, 405.f)', 'enemy', 'enemy spawn: enemy body 405'),
    ('RJGameModeBotsCombat.cpp', 'TestPlaceRobot(Wall + FVector(3000.f, 0.f, 405.f)', 'jet-scenario', 'combat scenario start (jet)'),
    ('RJGameModeBotsCombat.cpp', 'SpawnOne(2, Wall + FVector(-600.f, 0.f, 405.f)', 'enemy', 'enemy spawn: enemy body 405'),
    ('RJGameModeBotsCombat.cpp', 'TowerRoof + FVector(k == 2 ? 2000.f : 4500.f, 0.f, 405.f)', 'enemy', 'enemy spawns: enemy body 405'),
    ('RJGameModeBotsCombat.cpp', 'float RateDeg = 160.f, float PitchOff', 'unrelated', 'camera turn rate (deg/s)'),
    ('RJGameModeBotsCombat.cpp', 'float RateDeg = 160.f)', 'unrelated', 'camera turn rate (deg/s)'),
    ('RJGameModeBotsCombat.cpp', 'GE.Z = (Gz > -1e8f ? Gz : 0.f) + 405.f', 'enemy', 'enemy E3 ground spawn: enemy body 405'),
    ('RJGameModeBotsControls.cpp', 'BotStart = StreetStart + FVector(0.f, -160000.f, 405.f)', 'jet-scenario', 'controls scenario start (jet)'),
    ('RJGameModeBotsControls.cpp', 'BotStart = FVector(-60000.f, -60000.f, 405.f)', 'jet-scenario', 'controls scenario start on Entry (jet)'),
    ('RJHUD.cpp', 'under 400 m or recently hit', 'unrelated', 'comment (distance)'),
    ('RJCharacter.h', 'capsule centre in the air (jet 400 cm)', 'unrelated', 'comment'),
    ('RJCharacter.h', 'half height / radius (jet 400 / 160 cm)', 'unrelated', 'comment'),
    ('RJCharacter.h', 'this far above the ground (jet 405 cm)', 'unrelated', 'comment'),
    ('RJCharacter.h', '45 at 200, 25 at 400', 'unrelated', 'comment (speed)'),
    ('RJClipData.h', 'jet 400 cm; lambo_phase1b', 'unrelated', 'comment'),
    ('RJClipData.h', 'float NoCentroidZ = 400.f) const', 'seam', 'CentroidAt\'s fallback argument (default 400 for Blueprint); every C++ caller passes AirZ() (lambo_phase1b: no state on the shared clip asset)'),
    ('RJGameMode.h', '(38000, 0, 405) cm', 'unrelated', 'comment'),
    ('RJGameMode.h', 'z = feet + 405', 'unrelated', 'comment'),
    ('RJGameMode.h', 'centroid 400, capsule 160 / 400: the def path', 'unrelated', 'comment (-rjchar=jetdef)'),
    ('RJGameMode.cpp', 'every field at its default (air centroid 400, capsule 160 / 400', 'unrelated', 'comment (-rjchar=jetdef: the def keeps its defaults)'),
    ('RJTransformerDef.h', 'capsule centre in the air (jet 400 cm)', 'unrelated', 'comment'),
    ('RJTransformerDef.h', 'float AirCentroidZ = 400.f', 'seam', 'the def\'s default = the jet\'s air centroid'),
    ('RJTransformerDef.h', 'radius, half height (jet 160, 400 cm)', 'unrelated', 'comment'),
    ('RJTransformerDef.h', 'RobotCapsule = FVector2D(160.f, 400.f)', 'seam', 'the def\'s default = the jet\'s capsule'),
]


def hits():
    out = []
    for label, cmd in GREPS:
        r = subprocess.run(cmd, shell=True, cwd=ROOT, capture_output=True, text=True)
        for ln in r.stdout.splitlines():
            m = re.match(r'(Source/RobotJetWorld/[^:]+):(\d+):(.*)', ln)
            if m and not m.group(1).endswith(EXCLUDE):
                out.append((m.group(1), int(m.group(2)), m.group(3), label))
    seen = set(); uniq = []
    for h in out:
        if (h[0], h[1]) not in seen: seen.add((h[0], h[1])); uniq.append(h)
    return uniq


def main():
    out = 'docs/status/lambo_400_table.md'
    if '--out' in sys.argv: out = sys.argv[sys.argv.index('--out') + 1]
    H = hits(); used = set(); rows = []; bad = []
    for path, line, text, label in H:
        fn = os.path.basename(path)
        cand = [i for i, r in enumerate(RULES) if r[0] == fn and (text.strip() == r[1][1:] if r[1].startswith('^') else r[1] in text)]
        if len(cand) != 1:
            bad.append(f'{fn}:{line} matched {len(cand)} rules: {text.strip()[:120]}'); continue
        used.add(cand[0]); r = RULES[cand[0]]
        lits = sorted(set(re.findall(r'(?<![0-9.])(400|405|452|160|440|125|52)(?:\.0*)?f?(?![0-9.])', text)))
        rows.append((fn, line, '/'.join(lits), r[2], r[3], text.strip()))
    unused = [f'{r[0]}: {r[1]!r}' for i, r in enumerate(RULES) if i not in used]
    if bad or unused:
        print('unmatched hits:'); [print('  ' + b) for b in bad]
        print('rules without a hit:'); [print('  ' + u) for u in unused]
        sys.exit(1)
    cnt = {}
    for r in rows: cnt[r[3]] = cnt.get(r[3], 0) + 1
    with open(os.path.join(ROOT, out), 'w') as o:
        o.write('# Lambo phase 0.5: body-size literals in Source (SPEC_LAMBO 3.10 "a grep-backed table of every 400.f / 405.f")\n\n')
        o.write('Generated by `Tools/lambo/body_table.py` (re-run from the repo root; it fails when a grep hit has no rule or a rule no '
                'hit, so a new literal cannot slip in silently). The greps (copy-paste from the repo root; `/usr/bin/grep` because the '
                'shell\'s `grep` may be ugrep, which rejects the empty alternative):\n\n')
        for label, cmd in GREPS:
            o.write(f'- {label}:\n  `{cmd}`\n')
        o.write('\n`Public/RJTuning.h` hits are the URJTuning defaults (CapsuleRadius 160, CapsuleHalfHeight 400, ...): see '
                '`lambo_tuning_table.md`; the def writes its RobotCapsule into the tuning copy (one capsule source).\n\n')
        o.write(f'**{len(rows)} hits**: ' + ', '.join(f'{k} {v}' for k, v in sorted(cnt.items())) + '.\n\n')
        o.write('Classes: **routed** = goes through a seam now (`AirZ()`, `CapsuleHalf()`, `CapsuleRadius()`, `GroundStartZ()`; the '
                'jet\'s value for a null def, bit for bit); **seam** = the helper / default itself; **player-stays** = a player-body '
                'number kept, with the reason; **enemy** = the enemy body (a jet robot, keeps the CDO and 400 / 405, 3.10); '
                '**jet-scenario** = a jet bot scenario\'s start or wall offset (the car\'s bots place it through `TestPlaceVehicle` / '
                '`StreetStart`, 4.5); **placeholder** = the jet\'s placeholder clips (a car def has none, 3.10); **camera** = a camera '
                'length (3.3, in the tuning table\'s camera section); **unrelated** = a speed, time, distance or comment.\n\n')
        o.write('| File:line | Literal | Class | Helper now / why it stays | Code |\n|---|---|---|---|---|\n')
        for fn, line, lit, cls, why, text in rows:
            code = text.replace('|', '\\|').replace('`', "'")
            if len(code) > 140: code = code[:137] + '...'
            o.write(f'| {fn}:{line} | {lit} | {cls} | {why} | `{code}` |\n')
        # the seams' call sites (routed body numbers that no longer carry a literal)
        hc = r"/usr/bin/grep -nE '(AirZ|CapsuleHalf|CapsuleRadius|GroundStartZ)\(\)' Source/RobotJetWorld/Private/*.cpp"
        r = subprocess.run(hc, shell=True, cwd=ROOT, capture_output=True, text=True)
        per = {}
        for ln in r.stdout.splitlines():
            m = re.match(r'Source/RobotJetWorld/Private/([^:]+):(\d+):(.*)', ln)
            if not m: continue
            code = m.group(3).split('//')[0]
            if re.search(r'(AirZ|CapsuleHalf|CapsuleRadius|GroundStartZ)\(\)', code):   # comments are not call sites
                per.setdefault(m.group(1), []).append(m.group(2))
        o.write(f'\n## The seam helpers\' call sites (no literal left; the jet\'s value for a null def; comment-only lines dropped)\n`{hc}`\n\n')
        o.write('| File | Lines |\n|---|---|\n')
        for f in sorted(per): o.write(f'| {f} | {", ".join(per[f])} |\n')
    print(f'{len(rows)} hits; {cnt}; wrote {out}')


if __name__ == '__main__':
    main()
