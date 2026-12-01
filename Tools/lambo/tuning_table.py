#!/usr/bin/env python3
"""Lambo phase 0.5 (SPEC_LAMBO 3.10, 3.3, 6.2 row 0.5): write docs/status/lambo_tuning_table.md, one row per URJTuning field:
the jet's value (header default or the DefaultGame.ini override), every reader (file:line, CDO or per-pawn Tu()), the class
(per-character = the car may override / shared / jet-only / enemy-only / unused), the unit class and the car's planned value
(SPEC_LAMBO 1.3 scale rules: length x s, speed x f, time x f, accel / angle / dimensionless x1; rates (1/s, deg/s) x 1/f; at
H = 5.0 m: s = 0.625, f = 0.791), plus the hard-coded camera lengths of 3.3.
Usage: tuning_table.py [--out docs/status/lambo_tuning_table.md] [--h 5.0]   (exit 1 when a field has no class below)"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tuning_scan as TS

# ---- the classification (reviewed once, SPEC_LAMBO 6.2 row 0.5). Line: Field CLASS UNIT [note]
# CLASS: P per-character (the car may override), S shared, J jet-only, E enemy-only, U unused (no reader in Source)
# UNIT: L length x s, V speed x f, T time x f, A accel x1, R rate (1/s, deg/s) x 1/f, ANG angle x1, N dimensionless x1,
#       CLIP the car clip's own value (events / timings of its clips), FIT x1 now, re-fit on the car's rendered runs, SW switch
CLASSES = """
bUnfoldAtAnySpeed U SW ignored since P40 (kept for old ini lines)
bStandingHopFold S SW the car never hop-folds (CanHopFold false, 3.6)
bArcadeTurning S SW
bJumpEnabled S SW
bWindLines J SW wind lines above 100 m/s (jet speeds)
bPullUpAssist J SW
RunSpeed P V 1.3 run speed
WalkSpeed P V 1.3 walk speed
RunBandMin P V 1.3 fold band start; also read by the bots (routed through the pawn) and the enemies (CDO)
WalkBandMax P V
Accel P A
Braking P A
LateralAccelG P N
ReversalDeg P ANG
MaxLeanDeg P ANG
MaxVisibleLeanDeg P ANG
WalkPhaseOffset P CLIP the car's run / walk footfall phases
StopPlantSpeed P V
FootLockMax P L
CapsuleRadius P L 1.3 capsule; one source: MakeTuning writes Def->RobotCapsule.X here (3.10)
CapsuleHalfHeight P L 1.3 capsule; one source: MakeTuning writes Def->RobotCapsule.Y here (3.10)
StepHeight P L 1.3 step height (the car in Drive: 30 cm, 3.2, its own number)
WalkableDeg P ANG Drive switches to its own 30 deg (3.2)
JumpVz P V
CornerDeg P ANG
CornerExitDeg P ANG
CornerSpeed P V
PivotSpeed P V
PivotRateDeg U R comment reference only
LeanFadeLo P V
LeanFadeHi P V
WallRestitution P N
WallTangentKeep P N
WallTumbleRollKick P R
FacingMaxRateDeg P R rule 13 caps 30 deg per frame (5.0 m: 15.2 deg)
BackDriftDeg P ANG
TrunkSlideKeep P N
TrunkGraceTime P T
TrunkRecoverRateDeg P R
TrunkPocketHold P T
GroundWallStaggerSpeed P V
GroundWallBrushSpeed P V
GroundWallRestitution P N
GroundWallTangentKeep P N
WallStaggerTime P CLIP A_LandLight's absorb in the car clip
WallTurnAwayTime P T
WallKickPitch P R deg/s per m/s: x 1/f^2 strictly; x 1/f listed, check on the renders
DashAccel P A the walk fold's dash (car_fold_walk)
DashBlockedTime P T
TakeoffVzLevel J V the jet fold's take-off (the car's ground fold never takes off, 2.10)
TakeoffVzDive J V
DiveEdgeDist J L
DiveClearance J L
DiveSwitchPastEdge J L
AirDiveFallSpeed J V the car's air fold lands on its wheels (3.6, 2.10)
AirDiveClearance J L
UnfoldMaxSpeed U V unused since P40
UnfoldBrakeG U A unused since P40
UnfoldMinCentroidAGL P L 1.3 air-unfold hop target (A_UnfoldFall only)
FallAirAccel P A
TerminalSpeed P V vertical fall only; Froude x f (check against rule 17 / landings)
RightingTime P T
LightMaxVz P V
HeavyMinVz P V
HeavyMaxSpeedH U V
RollMinSpeedH P V 1.3 roll min
RollClearPath P L
RollMaxSlopeDeg P ANG
WadeMaxDepth P L 3.2 quotes the jet's 3 m; x s = the same wade depth relative to the body
WadeMaxSpeed P V
HeavyBrakeTime P T
StumbleTime P T
StumbleExitSpeed P V
LookWaitMax S T real-time spawn fade wait
RollChainSpeed P V 1.3 roll chain speed
RollFrictionBase P A
RollFrictionPerSpeed P R 1/s
RollChainLoopStart P CLIP the car's A_LandRoll events
RollChainLoopEnd P CLIP
RollChainBlend U T
RollDiveRateMax P N clip play rate
RollRateMin P N clip play rate
RollRateMax P N clip play rate
DustRisePerScale P L
DustMaxScale P N
DustCamPull P N
RobotArm P L 1.3 / 3.3 robot camera arm
RobotHeight P L 1.3 / 3.3 robot camera height
RobotFovH S ANG
JetArm J L
JetHeight J L
FollowAfterMove S T camera feel (3.3 scales lengths only)
FollowAfterLook S T
FollowRateDeg S R
FollowEaseIn S T
FollowGain S N
MoveRelatchDeg S ANG input
FastFollowDelay S T
FastFollowRateDeg S R
ExposureBiasStreet U N read by the post-process override through the ini only
ExposureBiasHigh U N
ExposureMinEV U N
ExposureMaxEV U N
MoveScheme S SW
TurnRateWalkDeg P R
TurnRateRunDeg P R
StandTurnRateDeg P R
PivotEnterDeg P ANG
PivotEnterSpeed P V
PivotKeepFrac U N
PivotShedTime U T
StopSoftSpeed P V
StopSoftBraking P A
CornerLossMax P N
StopPlantMaxTime P T
LeanMinTurnTime P T
LeanMinSpeed P V
LeanEaseRate P R
LeanPitchMaxDeg P ANG
OnFootInputFrame S SW
PadWalkStick S N input
PadRunStick S N input
PadWalkSpeeds P V pad speed bands (x f)
PadJogSpeeds P V
OnFootFollowRateDeg S R camera feel
OnFootFollowDelay S T
OnFootFollowConeDeg S ANG
HeavyAccel P A Heavy scheme only (MoveScheme 1)
HeavyBraking P A Heavy scheme only
HeavyPivotRateDeg P R Heavy scheme only
HeavyMaxVisibleLeanDeg P ANG Heavy scheme only
StandardBankDeg J ANG
StandardBankMaxDeg J ANG
LevelRateMaxDeg J R
BankGain J R
PadYawRateDeg J R
PitchCurveExp J N
JetTurnRateCurve J R
HighGTurnScale J N
HighGBleed J A
PitchLevelOffDeg J ANG
PitchLevelOffRate J R
ThrottleMaxStick J N controller + bots read the CDO: stays (jet-only)
AfterburnerTrigger J N
AfterburnerHold J T
ClimbBleedScale J N
FireRelatchTime S T controller (CDO); the car's re-latches (3.8) use the same window
KbmBankPerDeg J N
KbmBankMaxDeg J ANG
KbmBankDeadDeg J ANG
KbmRollPD J N
KbmPitchPD J N
KbmYawP J N
AimMaxOffNoseDeg J ANG
MouseModeSwitchDeg S ANG controller (CDO), input
JetCamTau J T
JetCamRollFrac J N
PullUpSweepRadius J L
PullUpHorizon J T
PullUpMaxG J N
PullUpNeutralVz J V
LocoIdleOutSpeed P V
LocoStopIdleSpeed P V
LocoIdleFullSpeed P V
LocoBlendRate P R
LocoIdleInRate P R
LocoMaxRateMul P N
FootLockIdleMax P L
FootLockLocoMax P L
SettleStepMin P L
SettleStepLift P L
SettleStepTime P T
RollFirstDiveRateMax P N clip play rate
RollChainOutJitter P CLIP clip seconds
AimCamArm P L 3.3 AimCam 1300/450/250 x s
AimCamSide P L 3.3
AimCamUp P L 3.3
AimCamFov S ANG
AimCamEaseIn S T
AimCamEaseOut S T
AimCamPitch S ANG
AimBodyTurnDeg P ANG
HipCamArm P L 3.3 HipCam 1350/260/80 x s
HipCamSide P L 3.3
HipCamUp P L 3.3
HipCamHold S T
MeleeCamAngle S ANG
MeleeCamPitch S ANG
MeleeCamArm P L 3.3 MeleeCamArm 1400/3200 x s
MeleeCamHoldLie S T
MeleeCamMaxHold S T
PivotPlantSpeed P V
PivotPlantTime P T
PivotPlantRateDeg P R
PivotTurnRateDeg P R
PivotPushDeg P ANG
RunTorsoRollScale P N
bCrashPhysics S SW
CrashBounceA P FIT bounce = A |v_n|^P (m/s): a fit, not a unit
CrashBounceP P FIT
CrashFrictionMu P N
CrashBounceUpMax P V
CrashDragTerminal P V
CrashDragH P R 1/s (0 = off)
CrashUnfoldTime P CLIP A_UnfoldFall's emergency part
CrashFallBlend P T
CrashBackRate P R
CrashBackMaxDeg P R
CrashHeadMaxDeg P R
CrashGroundAlignTime P T
CrashLimbW0 P R
CrashLimbWv P FIT rad/s per m/s
CrashLimbWMax P R
CrashLimbZeta P N
CrashLimbFlail P N
CrashLimbFlailMax P FIT
CrashLimbShock P FIT rad/s^2 per m/s
CrashLimbShockTau0 P T
CrashLimbShockTauV P FIT s per m/s
CrashGroundBackTiltDeg P ANG
CrashLimbOutTime P T
CrashLimbWeight P N
CrashSlideMu P N
CrashSlideDragK P FIT 1/cm
CrashSlideSpeedMax P V
PlayerMaxHP S N
RegenRate S N
RegenDelay S T
GetUpInvuln S T
RespawnInvuln S T
RespawnDelay S T
bPlayerCanDie S SW
BlasterDamage S N
BlasterRate S R
BlasterRange S L gameplay range, not body size
BlasterHeatPerShot S N
BlasterCoolRate S R
BlasterCoolDelay S T
BlasterOverheatTime S T
BlasterDeployTime S T
BlasterTracerSpeed S V
MagnetMouseDeg S ANG
MagnetPadDeg S ANG
AimSnapDeg U ANG
AimSnapTime U T
AimFriction U N
AimArm U L
AimFovH U ANG
AimSensScale U N
TorsoTwistMaxDeg P ANG
RecoilDeg P ANG
PunchDamage S N
PunchLength P CLIP fallback when the punch clips are missing
PunchHitT P CLIP
ComboRecover S T input window
ComboReset S T input window
MeleeSweepRadius P L
MeleeFallback P L fist fallback offset (RJCombatComponent.cpp, the old - 400 now CapsuleHalf())
MeleeMagnetRange P L
MeleeMagnetConeDeg P ANG
MeleeLungeSpeed P V
MeleeArriveDist P L
MeleeBrakeSpeed P V
MeleeBrakeTime P T
HitStopTime S T
JetGunRate J R
JetGunDamage J N
JetGunRange J L
JetGunSpinUp J T
JetGunOverheatAfter J T
JetGunOverheatTime J T
JetGunAimConeDeg J ANG
JetGunMagnetDeg J ANG
JetTracerEvery J N
JetTracerSpeed J V
bMissiles J SW the player jet's missiles (not built)
MissileLockDeg J ANG
MissileLockRange J L
MissileLockTime J T
MissileNav J N RJMissile reads the CDO: stays (jet-only)
MissileTurnDeg J R
MissileAccel J A
MissileMaxSpeed J V
MissileLife J T
MissileFuse J L
MissileDamage J N
MissileSplash J L
MissileReload J T
MissileReady J N
JetHitbox J L
RobotHitbox P L 3.10 body numbers (hitboxes)
CrashMinAngleDeg J ANG the jet's crash test; the car's Drive crash is its own 3.9 table
CrashMinNormalSpeed J V
bCrashOnTerrain J SW
bCrashRefoldInAir S SW
CrashDamage U N
CrashHitStop P T
CrashKickDeg P ANG
CrashOutNormalFrac P N
CrashOutNormalMax P V
CrashTangentKeep P N
CrashTangentMax P V
CrashHorizMax P V
CrashVzMax P V
CrashWallClear P L
CrashUnfoldRate P N clip play rate
CrashTwistTime P T
CrashTwistMin P N
CrashAirAccel U A
CrashLandRate P N clip play rate
CrashLandTime P CLIP A_LandBack's length
CrashSlideMax P L
CrashSlideTime P T
CrashLieTime P T
CrashGetUpTime P T
CrashGetUpInputT P T
CrashCamArm P L 3.3 CrashCamArm 2000 x s
CamLenScale P SC 3.3 (lambo_phase2a2): x s on every body-sized camera literal of RJCharacterCamera.cpp (section below)
CrashBackHeight P L
RollRateJitter P N
RollYawJitterDeg P ANG
RollBlendRange P CLIP clip seconds
BurstRange U L
VaporConeTime U T
JetCruise J V jet flight; the bots read the CDO: stays
JetMaxSpeed J V jet flight; the bots read the CDO: stays
AfterburnerMaxSpeed J V jet flight; the game-mode bot reads the CDO: stays
"""

CLASS_NAME = {'P': 'per-character', 'S': 'shared', 'J': 'jet-only', 'E': 'enemy-only', 'U': 'unused'}
UNIT_NAME = {'L': 'length x s', 'V': 'speed x f', 'T': 'time x f', 'A': 'accel x1', 'R': 'rate x 1/f', 'ANG': 'angle x1',
             'N': 'dimensionless x1', 'CLIP': 'car clip', 'FIT': 'fit (x1, re-fit)', 'SW': 'switch', 'SC': 'body scale (jet 1, car s)'}


def parse_classes():
    out = {}
    for line in CLASSES.strip().splitlines():
        p = line.split(None, 3)
        out[p[0]] = (p[1], p[2], p[3] if len(p) > 3 else '')
    return out


def num_list(v):
    """'(X=0.10,Y=0.16)' / 'FVector2D(1.f, 2.f)' / '400.f' / 'true' -> [floats] or None"""
    import re
    if v.lower() in ('true', 'false'): return None
    v = re.sub(r'\b[A-Za-z_][A-Za-z0-9_]*\(', '(', v)   # FVector2D( / FVector( -> (
    nums = re.findall(r'-?\d+(?:\.\d*)?(?:e-?\d+)?', v)
    return [float(n) for n in nums] if nums else None


def fmt(x):
    return f'{x:.4g}' if abs(x) < 1 else (f'{x:.1f}'.rstrip('0').rstrip('.') if abs(x) < 100 else f'{x:.0f}')


def main():
    out = 'docs/status/lambo_tuning_table.md'; H = 5.0
    a = sys.argv[1:]
    if '--out' in a: out = a[a.index('--out') + 1]
    if '--h' in a: H = float(a[a.index('--h') + 1])
    s = H / 8.0; f = math.sqrt(s)
    FAC = {'L': s, 'V': f, 'T': f, 'R': 1.0 / f, 'A': 1.0, 'ANG': 1.0, 'N': 1.0, 'SC': s}
    F = TS.fields(); ov = TS.ini_overrides(); R = TS.readers([x['name'] for x in F]); C = parse_classes()
    missing = [x['name'] for x in F if x['name'] not in C and not x['name'].startswith('Enemy') and x['cat'] != 'Jet']
    extra = [k for k in C if k not in {x['name'] for x in F}]
    if missing or extra:
        print('unclassified:', missing, 'unknown:', extra); sys.exit(1)
    rows = []; counts = {}
    for x in F:
        n = x['name']
        dflt = ('J', 'N', 'jet flight (SPEC 2.2)') if x['cat'] == 'Jet' else ('E', 'N', 'enemy AI (CDO; 3.10: the enemies keep the CDO)')
        cls, unit, note = C.get(n, dflt)
        jet = ov.get(n, x['default']); src = 'ini' if n in ov else 'hdr'
        nums = num_list(jet)
        if cls == 'P' and unit in FAC and nums is not None:
            k = FAC[unit]
            car = 'same' if k == 1.0 else ' / '.join(fmt(v * k) for v in nums)
        elif cls == 'P' and unit == 'CLIP': car = 'car clip'
        elif cls == 'P' and unit == 'FIT': car = 'same, re-fit'
        else: car = 'same'
        rd = R[n]
        cdo = [r for r in rd if r[2] == 'CDO']
        rtxt = ', '.join(f"{os.path.basename(p)}:{l}" + ('' if k == 'Tu' else f' [{k}]') for p, l, k in rd) or '-'
        counts[cls] = counts.get(cls, 0) + 1
        rows.append((x['cat'], n, x['type'], jet.replace('|', '/'), src, CLASS_NAME[cls], UNIT_NAME[unit], car, note.replace('|', '/'), rtxt, len(rd), len(cdo)))
    nreads = sum(r[10] for r in rows); ncdo = sum(r[11] for r in rows)
    with open(os.path.join(TS.ROOT, out), 'w') as o:
        o.write('# Lambo phase 0.5: the URJTuning field table (SPEC_LAMBO 3.10, 3.3, 6.2 row 0.5)\n\n')
        o.write(f'Generated by `Tools/lambo/tuning_table.py` (classes reviewed once, in that script) from `Source/RobotJetWorld/Public/RJTuning.h`, '
                f'`Config/DefaultGame.ini` and every `.h` / `.cpp` in `Source/RobotJetWorld`. Re-run: `python3 Tools/lambo/tuning_table.py`.\n\n')
        o.write(f'**{len(F)} fields** (379 at phase 0.5, the spec\'s count, + `CamLenScale` added by lambo_phase2a2). Classes: ' + ', '.join(f'{CLASS_NAME[k]} {v}' for k, v in sorted(counts.items())) + '. '
                f'{nreads} read sites, {ncdo} of them on the CDO (`URJTuning::Get()`), the rest through `Tu()` (the pawn\'s copy, '
                'or the CDO for a pawn without a def: the jet, the enemies).\n\n')
        o.write(f'Car values: SPEC_LAMBO 1.3 at H = {H:g} m (s = H / 8 = {s:.4f}, f = sqrt(s) = {f:.4f}): length x s, speed x f, time x f, '
                'accel / angle / dimensionless x1, rates (1/s, deg/s) x 1/f (= 1 / time). "car clip" = the value comes from the car\'s own '
                'clips (events, lengths); "re-fit" = a fitted constant kept x1 until the car\'s rendered runs say otherwise. H is measured at '
                'P1 (spec 1.3: 4.5-5.0 m); re-run with `--h <H>` then. Only per-character rows go into `DA_Car` (and only where the value differs).\n\n')
        o.write('Class rules: **per-character** = read by the shared robot code (character, movement, combat) for the player\'s own body, '
                'motion, camera or crash, so the car robot may need its own value; **shared** = the same for both characters (switches, '
                'input, camera feel, health, damage, the robot blaster); **jet-only** = read only on the jet\'s fold / flight / guns / '
                'missiles path, which the car never runs; **enemy-only** = enemy AI (the enemies keep the CDO, 3.10); **unused** = no reader '
                'in Source (comments only).\n\n')
        o.write('CDO reads outside the character (the controller, the bots, the missile, the enemies): only `RunBandMin` is per-character; '
                'the bots\' two reads (`RJGameMode.cpp`, `RJGameModeBotsCombat.cpp`) now go through the pawn (`C->Tu()`, the CDO for the jet). '
                'The controller\'s `ThrottleMaxStick` (jet-only), `FireRelatchTime`, `MouseModeSwitchDeg` (shared), the bots\' `JetCruise`, '
                '`JetMaxSpeed`, `AfterburnerMaxSpeed`, `ThrottleMaxStick` (jet-only), `EnemyCount` (enemy-only) and every `Missile*` read '
                '(jet-only: the player jet\'s missiles) stay on the CDO; the enemy controller\'s `RunBandMin` stays on the CDO (enemies).\n\n')
        o.write('| Category | Field | Type | Jet value | From | Class | Unit | Car (H = %g m) | Note / spec | Readers (file:line) |\n|---|---|---|---|---|---|---|---|---|---|\n' % H)
        for r in rows:
            o.write('| ' + ' | '.join(str(v) for v in r[:10]) + ' |\n')
        o.write(camera_section(s, H))
    print(f'{len(F)} fields, {nreads} reads ({ncdo} CDO); classes {counts}; wrote {out}')


# ---- SPEC_LAMBO 3.3 (phase1b_review minor 2, lambo_phase2a2): the body-sized camera literals of RJCharacterCamera.cpp. They are
# routed through ONE per-pawn field, URJTuning::CamLenScale (jet 1.0 = the literals exactly, IEEE x * 1.0f == x; DA_Car: s), so the
# def carries one value and every literal below follows it. Rows: (length, jet values, where, the literal values to scale)
CAM_LITERALS = [
    ('CamMin (shortest arm before the swing-up; CamMinE = min(CamMin x s, 0.8 x full arm))', (900,), 'RJCharacterCamera.cpp:55, :547'),
    ('HideDist (hide the robot inside this)', (300,), 'RJCharacterCamera.cpp:57, :600'),
    ('leaf cone LeafR0 / LeafR1 (MPC RJLeafCone)', (150, 480), 'RJCharacterCamera.cpp:74, :845'),
    ('LeafSoft / LeafStop', (160, 120), 'RJCharacterCamera.cpp:74, :845'),
    ('FollowGateLen', (1250,), 'RJCharacterCamera.cpp:78, :558'),
    ('the 20 m fall: drop threshold / arm (pitch -35 past it)', (2000, 2000), 'RJCharacterCamera.cpp:177, :359'),
    ('pivot height blend 120 -> 150 and the dust pull\'s +120', (120, 150, 120), 'RJCharacterCamera.cpp:488'),
    ('camera lag clamp robot / jet / crash', (300, 500, 150), 'RJCharacterCamera.cpp:536'),
    ('enclosure probes (boxed-in pivot)', (150,), 'RJCharacterCamera.cpp:577-578'),
    ('HideDist + 150 margins (urgent cut, snap-in, hide) / HideDist + 400 (fast rise)', (150, 400), 'RJCharacterCamera.cpp:601, :611, :617, :623'),
    ('hide-body segment C - 300 .. C + 330 (the jet robot\'s feet + 1 m .. head)', (300, 330), 'RJCharacterCamera.cpp:622'),
]


def camera_section(s, H):
    rows = '\n'.join(f'| {n} | {" / ".join(str(v) for v in jet)} | {w} | {" / ".join(fmt(v * s) for v in jet)} | 3.3 |' for n, jet, w in CAM_LITERALS)
    return f"""
## Camera lengths outside the URJTuning fields (SPEC_LAMBO 3.3; phase1b_review minor 2)
These were literals in `Source/RobotJetWorld/Private/RJCharacterCamera.cpp` (the `RJLook::FLook` test-tunable block and the rig).
Since lambo_phase2a2 each one is multiplied by the per-pawn field **`CamLenScale`** (the row in the table above: jet 1.0, the
literals exactly, rule J; the car robot's def sets `CamLenScale` = s = {s:.4f} at H = {H:g} m). The `-rjlook=` test overrides
(cammin, hide, leafr0, ...) are scaled the same way. The column below is the value the car robot gets (x s).
Grep: `grep -n "Ls\\b" Source/RobotJetWorld/Private/RJCharacterCamera.cpp`.

| Length | Jet (cm) | Where | Car (H = {H:g} m, x s) | Spec |
|---|---|---|---|---|
{rows}
| URJTuning camera fields (in the table above, own rows) | RobotArm 1400, RobotHeight 480, AimCam 1300/450/250, HipCam 1350/260/80, MeleeCamArm 1400/3200, CrashCamArm 2000 | RJTuning.h | {fmt(1400*s)}, {fmt(480*s)}, {fmt(1300*s)}/{fmt(450*s)}/{fmt(250*s)}, {fmt(1350*s)}/{fmt(260*s)}/{fmt(80*s)}, {fmt(1400*s)}/{fmt(3200*s)}, {fmt(2000*s)} | 1.3, 3.3 |

The car's Drive camera is its own chase rig (`ARJCarCharacter::TickVehicleCamera`, 3.3: 650 cm arm, pivot +100 cm, -8 deg, lag 10
clamped at 250 cm, FOV 70 -> 84 by smoothstep(v / 97 m/s)): car-sized numbers of the spec, not scaled from the jet's.
"""


if __name__ == '__main__':
    main()
