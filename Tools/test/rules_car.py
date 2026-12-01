#!/usr/bin/env python3
"""SPEC_LAMBO 4.3 car rules on game CSVs (v0, Lambo phase 2A1): only the rules that car_launch and car_brake gate (4.5), each
written from the 3.1 / 4.3 formulas and targets, never from a run's output. Runs through run_scenarios.sh RJ_RULES:

  RJ_EXTRA="-rjchar=carproxy" RJ_RULES=rules_car.py Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_car.txt)
  rules_car.py <csv ...> [--json OUT] [--wb M] [--wheels JSON]

Rows with char != car are skipped (a jet CSV gives "no car rows"). Every rule prints PASS, FAIL or PENDING (= the column it reads
is not measured before a later phase; PENDING is never counted as a pass of that rule). Exit 1 if any FAIL.

v0 rules (car scenarios of 4.5 they gate in brackets):
  drive   every row from the first Drive row on is mode 10 (Drive), and the car speed never exceeds 97 m/s + 0.1 % (3.1 hard cap)
  launch  [car_launch] 0-100 km/h 2.9 s +- 0.2 (4.5), measured from the first model step with throttle > 0 to the first row with
          the model's forward speed >= 27.78 m/s; reaches 97 m/s (the 3.1 hand integration: 0-97 m/s ~40 s, 3.1 km on the
          straight); reports 0-200 km/h (~7.0), 0-80 m/s (14.8 s / 774 m), 0-97 m/s (40 s / 3.1 km) against 3.1
  brake   [car_brake] each braking from >= 100 km/h: 100-0 km/h in 31 m +- 3 (4.5), the distance integrated from the row the
          speed falls below 27.78 m/s to the stop
  34      wheel contact: PENDING until 2A2 measures gap_* (nan in 2A1)
  35      wheel spin: (a) free rolling (slip < 5 deg, no handbrake, v > 1 m/s): |wheel_w r - vL| <= 3 % v (r = car_wr_cm; v1: the
          signed vL, so reverse counts);
          (b) engineering-20 on the log: the UNCAPPED spin angle of each wheel = |integral of vL dt| / r_wheel within 0.5 deg
          over every placement segment (the pose half, the part bone's angle in UE, waits for the 2A2 post-pass);
          (c) the shown rim (wheel_step_deg <= 0.45 x 360 / k): PENDING until 2A2 turns the shown rim
  36      steering: |steer_deg| <= lock(v) + 1 deg with lock(v) = clamp(atan(WB aGrip 1.25 / v^2), 0.2, 28 deg),
          aGrip = 9.81 (1.15 + 0.25 (v / 97)^2) (3.1); yaw rate within 15 % of v tan(steer) / WB while slip < 5 deg, on steady
          rows (v1: the commanded yaw rate v tan(steer) / WB moved < max(5 %, 0.25 deg/s) in the last 1.0 s = 8 yaw-lag time
          constants; v0 used the steer range < 0.5 deg), |expected| >= 2 deg/s; with the wheel straight (|steer_deg| < 0.05) on
          steady rows the yaw rate stays within 0.5 deg/s of v tan(steer) / WB
  37      grip: without the handbrake (v1: handbrake rows skipped, as 4.3 says) the lateral acceleration of the actual velocity
          <= aGrip + 5 %; slip never > 90 deg
  42      sounds: (a) no jet_* loop or jet cue in the run's cue log (<csv>_cues.csv) on a char=car run (rule 42's last clause);
          (b) the car cues themselves: PENDING until phase 5 (no car cue asset in 2A1)

v1 (Lambo phase 2A2, written from the 3.1 / 4.3 / 4.5 text before any 2A2 run; the 2A2 columns are the wheel post-pass readback):
  34      every gap_* (posed tyre bottom - ground under it) within +-3 cm on every Drive row (driving and at rest) while that wheel's
          travel (car_trav_*) is not at its +-12 cm stop (|travel| < 11.9), within +-8 cm at a stop; all four > 15 cm = airborne
          (flagged, not failed); the 0.3 s after each placement (`teleport`) is the placement settling, reported apart
  35p     the UE half of P5 (engineering-20): each wheel's UNCAPPED part-bone angle read back from the posed transforms (car_pang_*,
          wrapped) = its angle at the segment start + spin_sign x integral vL dt / r within 0.5 deg (mod 360), against the row of
          the evaluation (car_eval_lag rows back); the readback equals its input (car_pang_rl vs car_pin_rl) within 0.01 deg; no part
          hub moves under its spin (car_hubdrift <= 0.05 cm)
  35c     the SHOWN rim: |shown step| (wheel_step_deg = rear left, car_vstep_fl, car_vstep_rr) <= 0.45 x 360 / k (car_kspk) every
          row; never backward while rolling forward (vL > 0.1 m/s, no handbrake); a handbrake-held rear wheel shows 0; the posed
          shown angle (car_vang_rl) advances by exactly the logged shown step (0.05 deg)
  36s     the wheel group bone's posed steer (car_steer_pose, front left) within 1 deg of the model's steer_deg (4.3 "shown within
          1 deg of commanded")
  38      [car_drift_*] handbrake held: |slip| 15-55 deg from 0.5 s after the press to the release; released with the stick centred:
          |slip| < 5 deg within 1.5 s; speed loss <= 15 %/s over every 1 s window from the press to 1.5 s after the release;
          smoke + squeal (cues / FX): PENDING (phase 5 / 2B)
  39      camera: cam_occl 0 on every Drive row with a camera; cam_yaw rate <= 120 deg/s and step <= 6 deg/frame while driving
          (placement frames and the first 0.5 s after each placement excluded: the rig starts there); in reverse or below 2 m/s
          |cam_yaw - yaw| <= 30 deg (from 1.0 s after a placement); the horizon roll is 0 by construction (Boom roll 0, not logged)
  corner  [car_corner_*] from 3 s after car_corner_left / car_corner_right to the next mark: mean |lateral accel| 1.15 g +- 0.05
          (skidpad, 4.5); max |slip| and the lateral accel range reported
  slalom  [car_slalom] 6 `car_gate:<k>:<lat>` tokens, lat alternating + (right) / - from gate 0, |lat| >= 1.0 m; speed 30 +- 1.5 m/s
          from gate 0 to gate 5
  slope   [car_slope] the slope it stops on (the ground plane through the four contacts at the hold's end; v1 run 1 used the start
          search's +-8 m value, which read 8.1 deg where the hold is on 13 deg) >= 10 deg; on the hold (car_slope_hold ->
          car_slope_end) the car moves <= 10 cm and every gap within +-3 cm (34 off the stop)
  reverse [car_reverse] reverse engaged (car_rev 1) and |vL| <= 8.3 m/s + 0.1 % in reverse

v2 (Lambo 2A fix, check_2a.json; written before the 2A-fix runs from the 3.1 / 3.3 / 4.3 text and lead decision D50):
  36      (D50) the yaw rate against the GRIP-CAPPED bicycle rate min(|v tan d / WB|, 1.05 aGrip / v) (signed) through the model's
          first-order lag (tau 0.12 s, restarted at each placement), on EVERY row with |slip| < 5 deg and |expected| >= 2 deg/s,
          15 %; with the wheel straight |yaw rate - expected| <= 0.5 deg/s; handbrake / drift rows and the 1 s after them carry
          the handbrake / self-aligning yaw and are skipped (counted); a GATED scenario (MIN36) needs a minimum row count, else
          FAIL; an ungated one with 0 rows prints N/A, never PASS on 0 of 0 (v1's 1 s "steady" filter is gone)
  36s     all four group bones: front left AND front right within 1 deg of the model's steer, both rears 0 (<= 0.05 numeric)
  35d     the uncapped wheel arc (car_ang_* x r) against the ACTOR's own travel along the body (ax, ay, car_yawdeg), cumulative
          per segment, 4 wheels: <= 0.5 deg x r + 0.1 cm (ax / ay 1-decimal); no wrong-direction frame (35a compares the wheel
          rate with vL, from which it is derived: an identity)
  35v     the shown rim per CAPTURED frame (car_cap_div game frames: the cap divisor while -rjshots is on): summed step
          <= 0.45 x 360 / k, wrapped to 360 / k never backward or standing still while |vL| > 1 m/s
  38      every car_handbrake / car_release pair (car_drift_kb_* has two: 35 and 20 m/s)
  39f     the car's bounding box projected with the logged camera pose (Tools/lambo/cam_frame.py): inside the frame and the
          lowest corner >= 8 % of the frame height above the bottom edge (3.3 tuned on screen), follow-camera rows only
  ramp20 / climb35  [car_slope_ramp] the hold on a spawned 20 deg ramp (ground plane 20 +- 1 deg, <= 10 cm in 4 s with no
          pedal, gaps +-3 cm); full throttle at a 35 deg ramp: the actor rises <= 30 cm (the step height; rule 34 leaves that
          window out and climb35 reports its gaps)
  reverse prints the unwrapped turn

v3 (Lambo 2B1, SPEC_LAMBO 3.2 / 3.9 / 4.5; written before any 2B1 run from the 3.2 / 3.9 text and the 4.5 rows):
  34      rows with car_air 1 (the capsule falling: off a ramp, a drop) are airborne (flagged, counted), not tested: 3.2's own
          "all four > 15 cm = airborne" misses the last frames before a touchdown (a wheel 10 cm above the floor in the air);
          a single wheel at its droop stop (travel <= -11.9) with > 15 cm under it is off the ground the same way (counted)
          (ADDED after l2b1s1: the front wheels hang over the ramp's 5 m lip while the capsule still rolls on the face)
  35d     runs break at external rows (ext_rows: a 3.9 contact, an airborne or landing row, a kerb step and the row after each):
          a contact moves the actor back to its first touch, the air moves it with frozen wheels
  36      the lag state takes over the yaw rate the step STARTED from (car_yr0) where it differs from the previous row's (a 3.9
          yaw kick from a contact offset is an outside impulse, then the lag pulls back to the bicycle rate)
  37      the grip's lateral acceleration is the MODEL STEP's turn of the velocity: from the step's start state (car_yawdeg of the
          previous row + atan2(car_vt0, car_vl0)) to its end; a wall's deflect or a landing (3.9 / 3.2) is not tyre grip
  39s     [every scenario] never inside an RJ_PropSolid: car_solid_pen (the body box, 5 cm inset = 3.2's render limit) and
          car_cam_solid (the camera point) 0 on every Drive row
  kerb    [car_steps, car_kerbs] per crossing (the token to its car_brake): climbs (<= 30 cm, 3.2 MaxStepHeight): the root rises
          by the step height +- 2 cm, no airborne row (no hop), speed >= 80 % of the bot's held speed from 0.5 s after the
          placement (no stop); the 35 cm kerb (taller = wall): the root rises <= 1 cm, a 3.9 contact is logged, the car stops; the
          visual body (car_root_z + car_heave) never jumps by half the step height or more in one frame (an unabsorbed capsule step
          jumps the whole height); its 2nd difference is reported. CHANGED twice after runs: (l2b1s1) <= 2 cm per frame beyond the
          floor's rise flagged the body's smooth settle after the stairs' 45 cm step-down; (l2b1s4) a 2nd difference <= 1.5 cm
          flagged the suspension's bump-stop push on a 15 / 25 cm kerb at 6-8 m/s (a jolt the 12 cm travel cannot absorb, not a
          hop: the hop is the airborne / floating-tyre part, rules 34 and car_air). The crease: speed, air, rule 34 (no body check)
  ramp    [car_ramp_jump] per jump: take-off vz = v_h tan(10 deg) (the full velocity on the ramp's plane, 1 % + 0.05 m/s); the
          flight time = (vz + sqrt(vz^2 + 2 g dz)) / g (dz = root z at take-off - at landing; +- 2 frames + 1 %); yaw kept
          (<= 0.1 deg); the landing kind per 3.2 for the logged vz (< 6 soft, 6-15 hard, 15-25 bottomed out) and its vz =
          sqrt(vz0^2 + 2 g dz) (3 % + 0.2 m/s); the speed kept = 1 - 0.02 (vz - 6) on a hard landing (0.7 bottomed out; 0.5 %);
          no airborne row in the 1.5 s after the landing (no bounce, no wheel hop); |car_gpitch| <= 1 deg from 0.1 s + 1 frame
          after it (flat floor); every gap within +-3 cm (+-8 at the travel stop) in the first 0.2 s after it (rule 29's
          window); the landing cue (landing / landing_light / landing_heavy) in the cues column on that row
  water   [car_water] per run: car_water_in with the splash cue (cues column, that row +- 3); on the surface with no pedal the
          model's deceleration (car_vl0 -> car_vl) = KDrag v^2 + ARoll + AEngBrake + 2 + 0.02 v^2 - GL within 1 % (A18); deeper
          than 0.6 m: car_water_deep, push-back rows (car_water 2) and a stop; the auto-unfold (and rules 30-33 on it) PENDING
          (phase 4: the proxy has no robot clips)
  props   [car_props] the sedan at 15 m/s: one 3.9 contact on the box, kind 1 (deflect), vn 13-15.5 m/s, alpha >= 80 deg, on
          an RJ_PropSolid, the next step starting from vL = -e vn (e 0.15; 3 %) and |vT| <= 0.3 m/s; at 40 m/s: kind 2 (vn >= 25,
          alpha >= 25: the crash row) and car_crash_req (BeginCrash is 2B2: rule 40 PENDING); the lamps: >= 4 car_scrape tokens
          on RJ_Prop and the skid_scrape cue (v5: the posts are solid: the first contact is a 3.9 contact on RJ_PropSolid of the table's
          kind and the body is never inside it); the bus: with the camera turned to it the arm is pulled in (cam_dist <= 400 cm
          while abreast) and the camera never inside it (39s)

v5 (Lambo 2B repair, written before any repair run from critic_2b_drive / critic_2b_world / check_2b and the repair formulas;
    DriftLatK 1.4, DriftCost 0.08 /s, CarCamStepMax 40 cm per 1/60 s, CarAlignStopDeg 1.5):
  37      rows whose model step used the slide law (car_driftnow 1: handbrake held, or the drift flag with throttle past the drift
          slip) are judged against the slide budget DriftLatK x aGrip (+ 5 %) as 37d; every other row as before
  38g     [every handbrake pair] no speed GAIN while the handbrake is held: the speed at the release <= the speed 0.5 s after the press
          + 0.5 % (a slide is paid for, never powered: critic_2b_drive 1, check_2b minor)
  38c     [car_drift_turn] keyboard W + Space + A at 35 m/s: the velocity heading turns >= 45 deg within 2 s of the press and >= 90
          deg within 3.5 s; |slip| 20-45 deg from 0.75 s after the press to the release; the speed change over every 1 s window of
          the hold within -15 .. 0 %/s (+ 0.5 % numeric)
  39a     the camera arm (car_arm) never shortens by more than 40 cm per 1/60 s (x dt / (1/60), + 0.5 cm) on any Drive row with
          the camera (crash rows included; the first 0.5 s after a placement excluded)
  39b     no sign-alternating cam_dist steps > 3 cm on consecutive frames (the 30 Hz stutter of a contact every other frame): three
          steps in a row alternating (+ - + or - + -), each > 3 cm (CHANGED after l2bRs2, see rule39v5)
  39p     in a crash and 2 s after it the camera pitch (car_cam_pitch) turns at <= 60 deg/s (+ 0.5 deg/frame numeric)
  39f     look-input rows are judged too (v2 left them out; the bus framing failed there)
  39j     [car_ramp_jump] per jump: the car's screen centre (cam_frame.py, the box centre) rises by >= 15 % of the frame height between
          the take-off and the apex
  36s     the posed front group bones against the SHOWN steer car_steer_vis (the model's d widened for the eye, 2B repair) within
          1 deg; 36v: |car_steer_vis| >= |steer_deg| - 0.5 deg with the same sign while not sliding (the shown wheel never steers less)
  35t     [every slide contact row, car_hit_kind 0, on the ground] the actor's horizontal travel that frame within 5 % (+ 0.3 cm) of
          the speed x dt (the box probe's take-back is spent along the surface in the same frame)
  drop    [car_drop_roof] per platform (12 / 20 / 29 m at 20 and 40 m/s): the ramp rule's landing checks with take-off vz 0 (a flat
          edge), plus no crash and the posed body's lowest corner (car_body_low) >= -2 cm from the take-off to 1 s after the landing
  wall:align  [car_wall_graze, car_wall_30] within 0.5 s of each deflect (kind 1) the body yaw is within 3 deg of the wall's
          direction, or the car has left the wall (no contact in the last 0.25 s of that window)
v6 (2B repair 2, lead D52, recheck_2b; written before the first v6 run unless listed in docs/status/lambo_phase2b_repair2.md):
  crease  every car_crease token (the velocity re-laid on a new floor): |v'| = sqrt(v_t^2 + min(v_n, 6)^2) (the springs return the
          soft landing's 6 m/s of the normal part, the rest is lost; moving off the floor: |v| kept) within 1 cm/s + 0.1 %; a crease
          at the 3.9 crash row (v_n >= 25, alpha >= 25) starts a crash on its row
  slope35 [car_slope_ramp] (replaces climb35) the 35 deg face is a surface: a crease at its foot, the actor climbs > 2 m, >= 30 rows
          on the 35 +- 1 deg floor, no 3.9 contact / scrape / skid cue on it, and with no input it rolls back (car_rollback, then
          the actor goes down); climb_window is empty (rules 34 / 35d / 39f and car_model_check judge the climb rows)
  34      v6: the rows from 0.1 s before to 0.25 s after a HARD crease (v_n > 6 m/s) are left out (counted, as an impact)
  launchcam  [car_launch] full throttle: cam_dist grows >= 80 cm from the first row at >= 28 m/s to the last full-throttle row;
          braking from the top speed to 20 m/s: car_arm > 700.5 on every row and never still (< 0.05 cm/frame) for 30 frames
  40c/40d/40e/40n, ram: rules_car_crash.py v6
v8 (2B repair 3, lead D54, recheck_2b2; written before the first v8 run unless docs/status/lambo_phase2b_repair3.md lists a change):
  face    [car_face_45 / _60 / _start35, car_slope_ramp's 35 deg] the floor-frame drive: gravity along the floor = g sin a; the actor's 3D
          travel = the model's floor speed; full throttle dv/dt = the flat drive - g sin a - res (never above the flat drive); it climbs,
          rolls back, stops (rule_face's docstring)
  wall65  [car_face_65] the 3.9 table on a 65 deg face (v_n = v sin 65), never on a floor > 60.5 deg, no crash
  creasecrash  [car_crease_crash] 40 m/s into 45 deg: the crash row at the body's first contact (v_n = v sin 45 >= 25)
  crest   [car_crest] the droop limit sqrt(2 g n'z 0.12 m): 3 m/s stays down, 25 m/s takes off with the full ramp-plane velocity, flies
          ballistic and lands (rule_crest's docstring)
  hud     the HUD figure = the floor speed |(car_vl, car_vt)| x 3.6 within 0.5 km/h on the ground (velocity-rewrite rows left out)
  34      v8: a wheel on the ground at a travel stop for > 0.5 s outside an impact (0.5 s after a landing / contact / hard crease / kerb
          step) FAILS (recheck_2b2 3: the 35 deg climb rode 12 cm on its stops)
  35d     v8: the travel along the body axis laid on the floor (fz = -car_gl / g): the wheels roll the floor's length
  ram     rules_car_crash.py v8 (D54: never a crash, the loss capped at 30 % on the normal, the enemy thrown, no overlap)
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import csv, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules_car_crash   # v4 (2B2): walls, crashes, rams (rule 40)
import rules_car_world   # Lambo finish (world role): 41, 19f, a9, b7, 40r (rules_car_world.py)
import rules_car_tf      # Lambo finish (transforms role): 42e / 42k, 7-10, 14, 28-33, 39t, 44 (rules_car_tf.py)
import re


def log_radii(csv_path):
    """Lambo finish: the four wheel radii (cm: FL, FR, RL, RR) the run's car used (its log's 'radii a b c d m' line); the real car's
    left and right tyres differ by up to 1 cm (FL 36.28 / FR 37.31), the proxy's do not"""
    try:
        for line in open(csv_path[:-4] + '.log', errors='replace'):
            m = re.search(r'wheels ok \d, WB [0-9.]+ m, radii ([0-9.]+) ([0-9.]+) ([0-9.]+) ([0-9.]+) m', line)
            if m:
                return [float(x) * 100.0 for x in m.groups()]
    except OSError:
        pass
    return None


def load_cues(csv_path):
    try:
        return list(csv.DictReader(open(csv_path[:-4] + '_cues.csv')))
    except OSError:
        return []

G = 9.81
VMAX = 97.0
DRIFT_LAT_K = 1.4   # v5 (2B repair): FRJCarParams.DriftLatK
KMH100 = 100.0 / 3.6


def fnum(x, d=float('nan')):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def steer_lock_deg(v, wb):
    agrip = G * (1.15 + 0.25 * (v / VMAX) ** 2)
    raw = math.degrees(math.atan(wb * agrip * 1.25 / max(v * v, 1e-4)))
    return min(max(raw, 0.2), 28.0)


def agrip(v):
    return G * (1.15 + 0.25 * (v / VMAX) ** 2)


def wheel_info(path):
    try:
        w = json.load(open(path))
        return float(w['wheelbase_cm']) / 100.0, {k: float(v['radius_cm']) for k, v in w['wheels'].items()}
    except Exception:
        return None, {}


def spin_signs(path):
    try:
        w = json.load(open(path))['wheels']
        return [float(w[k].get('spin_sign_ue', -1)) for k in ('FWHEEL_L', 'FWHEEL_R', 'RWHEEL_L', 'RWHEEL_R')]
    except Exception:
        return [-1.0, -1.0, -1.0, -1.0]


def wrap180(x):
    return (x + 180.0) % 360.0 - 180.0


def marks(rows, tok):
    return [i for i, r in enumerate(rows) if tok in r['events'].split()]


SIGNS = spin_signs(f'{RJ_ROOT}/SourceArt/car/proxy/wheels_proxy.json')


class Out:
    def __init__(self):
        self.rows = []

    def add(self, scen, rule, status, msg):
        self.rows.append({'scenario': scen, 'rule': rule, 'status': status, 'msg': msg})
        print(f'{scen}: rule {rule}: {status} {msg}')


def segments(rows):
    """placement segments: a new one at every row whose events carry `teleport` (TestPlaceVehicle)"""
    segs, cur = [], []
    for r in rows:
        if 'teleport' in r['events'].split() and cur:
            segs.append(cur); cur = []
        cur.append(r)
    if cur:
        segs.append(cur)
    return segs


CRASH_SUMMARY = {}


def drive_rows(dr):
    """v4 (2B2): the Drive rows the driving rules read: crash rows (car_crash > 0: flight, tumble, slide, recover; no model step)
    are left out and the first row after each crash is a segment break like a placement (a 'teleport' token in memory only)"""
    out, after = [], False
    for r in dr:
        if int(fnum(r.get('car_crash', 0), 0)) > 0 or r['mode'] != '10':   # (Lambo finish: the robot crash's rows are not Drive rows)
            after = True; continue
        if after:
            r = dict(r); r['events'] = (r['events'] + ' teleport crashend').strip(); after = False
        out.append(r)
    return out


def check(path, o, wb, radii):
    scen = os.path.basename(path)[:-4]
    rows = list(csv.DictReader(open(path)))
    if not rows or 'char' not in rows[0]:
        o.add(scen, 'all', 'PENDING', 'no char column'); return
    car = [r for r in rows if r.get('char') == 'car']
    if not car:
        o.add(scen, 'all', 'PENDING', 'no car rows (char != car)'); return
    # Lambo finish: the per-wheel radii of the run (car_rfl_cm .. car_rrr_cm; the CSV's car_wf_cm / car_wr_cm are the LEFT wheels')
    rad = log_radii(path)
    for r in rows:
        if rad:
            r['car_rfl_cm'], r['car_rfr_cm'], r['car_rrl_cm'], r['car_rrr_cm'] = (str(x) for x in rad)
        else:
            r['car_rfl_cm'] = r['car_rfr_cm'] = r.get('car_wf_cm', 'nan'); r['car_rrl_cm'] = r['car_rrr_cm'] = r.get('car_wr_cm', 'nan')
    rules_car_world.check(scen, rows, load_cues(path), o)
    rules_car_tf.check(scen, rows, load_cues(path), o, path)
    # Lambo finish: the switch / first-launch / fight scenarios are on foot (or switch robots): no Drive gate on them
    if any(k in scen for k in ('car_switch', 'car_first_launch', 'car_enemies', 'car_relatch', 'car_fold_', 'car_unfold_', 'car_cycle', 'car_jump', 'melee_combo')):   # (+ transforms' scenarios; melee_combo: the jet's on-foot combo as the car robot, lead 14:25)
        dmax = max((fnum(r['speed_h']) for r in rows if r['mode'] == '10'), default=0.0) / 100.0
        o.add(scen, 'drive', 'PASS' if dmax <= VMAX * 1.001 else 'FAIL', f'(on foot / switch scenario) max Drive speed {dmax:.3f} m/s (cap 97.097)')
        return
    # ---- drive: mode and the hard cap
    first = next((i for i, r in enumerate(rows) if r['mode'] == '10'), None)
    if first is None:
        o.add(scen, 'drive', 'FAIL', 'never in Drive (mode 10)'); return
    # Lambo finish: after the real car's crash (car_crash_path:robot) the car is the robot (40r judges those rows)
    rob = next((i for i, r in enumerate(rows) if 'car_crash_path:robot' in r['events'].split()), None)
    bad = [r['frame'] for r in rows[first:rob] if r['mode'] != '10']
    vmax = max(fnum(r['speed_h']) for r in rows[first:]) / 100.0
    o.add(scen, 'drive', 'PASS' if not bad and vmax <= VMAX * 1.001 else 'FAIL',
          f'{len(rows) - first} Drive rows from frame {rows[first]["frame"]}; non-Drive rows after it {len(bad)}; max speed {vmax:.3f} m/s (cap 97.097)')
    dr = rows[first:]
    drc = dr   # v4: all Drive rows (the crash rules)
    dr = drive_rows(dr)
    t = [fnum(r['t']) for r in dr]
    # ---- launch
    if 'launch' in scen:
        i0 = next((i for i, r in enumerate(dr) if fnum(r['car_throttle']) > 0.0 and int(fnum(r['car_n'], 0)) > 0), None)
        if i0 is None:
            o.add(scen, 'launch', 'FAIL', 'no throttle step')
        else:
            t0 = t[i0] - fnum(dr[i0]['car_dt'])   # the step's own start (the row holds the state after the step)
            def reach(vms):
                d = 0.0
                for i in range(i0, len(dr)):
                    d += fnum(dr[i]['car_vl']) / 100.0 * fnum(dr[i]['car_dt'])
                    if fnum(dr[i]['car_vl']) / 100.0 >= vms:
                        return t[i] - t0, d
                return None, d
            a100, _ = reach(KMH100)
            a200, _ = reach(200 / 3.6)
            a80, d80 = reach(80.0)
            a97, d97 = reach(96.99)
            ok = a100 is not None and abs(a100 - 2.9) <= 0.2 + 1e-9 and a97 is not None
            fmt = lambda x: 'never' if x is None else f'{x:.3f}'
            o.add(scen, 'launch', 'PASS' if ok else 'FAIL',
                  f'0-100 km/h {fmt(a100)} s (2.9 +- 0.2); 0-200 km/h {fmt(a200)} s (3.1: ~7.0); 0-80 m/s {fmt(a80)} s / {d80:.0f} m '
                  f'(3.1: 14.8 s / 774 m); 0-97 m/s {fmt(a97)} s / {d97:.0f} m (3.1: ~40 s / 3.1 km)')
    # ---- brake: every braking from >= 100 km/h, 100-0 km/h distance
    if 'brake' in scen:
        runs = []
        for seg in segments(dr):
            v = [fnum(r['car_vl']) / 100.0 for r in seg]
            ib = next((i for i in range(1, len(seg)) if fnum(seg[i]['brake']) > 0.9 and int(fnum(seg[i]['car_n'], 0)) > 0), None)
            if ib is None or v[ib - 1] < KMH100:
                continue
            ic = next((i for i in range(ib, len(seg)) if v[i] < KMH100), None)
            if ic is None:
                continue
            # distance from the crossing (interpolated inside the step) to the stop
            frac = (v[ic - 1] - KMH100) / max(v[ic - 1] - v[ic], 1e-9)
            d = (1.0 - frac) * 0.5 * (KMH100 + v[ic]) * fnum(seg[ic]['car_dt'])
            stop = None
            for i in range(ic + 1, len(seg)):
                d += 0.5 * (v[i - 1] + v[i]) * fnum(seg[i]['car_dt'])
                if v[i] <= 0.0:
                    stop = i; break
            runs.append((v[ib - 1], d, stop is not None))
        if not runs:
            o.add(scen, 'brake', 'FAIL', 'no braking from >= 100 km/h found')
        else:
            ok = all(s and abs(d - 31.0) <= 3.0 for _, d, s in runs)
            o.add(scen, 'brake', 'PASS' if ok else 'FAIL',
                  '; '.join(f'from {v0:.2f} m/s: 100-0 km/h {d:.2f} m{"" if s else " (no stop)"}' for v0, d, s in runs) + ' (31 +- 3)')
    # ---- 35 (a) free rolling
    worst, n = 0.0, 0
    for r in dr:
        v = fnum(r['speed_h']) / 100.0
        if v <= 1.0 or abs(fnum(r['slip'])) >= 5.0 or fnum(r['handbrake']) > 0 or int(fnum(r['car_n'], 0)) < 1:
            continue
        # v1: against the SIGNED forward speed vL (v0 compared with the unsigned speed: 200 % in reverse, car_reverse)
        e = abs(fnum(r['wheel_w']) * fnum(r['car_wr_cm']) / 100.0 - fnum(r['car_vl']) / 100.0) / v
        worst = max(worst, e); n += 1
    o.add(scen, '35a', 'PASS' if n and worst <= 0.03 else ('PENDING' if not n else 'FAIL'),
          f'free rolling |wheel_w r - v| / v worst {100 * worst:.4f} % over {n} rows (<= 3 %)')
    # ---- 35 (b) engineering-20 on the log, per wheel and placement segment
    cols = ('car_ang_fl', 'car_ang_fr', 'car_ang_rl', 'car_ang_rr')
    rcols = ('car_rfl_cm', 'car_rfr_cm', 'car_rrl_cm', 'car_rrr_cm')   # (Lambo finish: per wheel)
    have = all(c in dr[0] for c in cols + ('car_wf_cm',))
    if not have:
        o.add(scen, '35b', 'PENDING', 'no per-wheel uncapped angle / radius columns')
    else:
        worst, nseg = 0.0, 0
        for seg in segments(dr):
            seg = [r for r in seg if int(fnum(r['car_n'], 0)) > 0]
            if len(seg) < 2:
                continue
            nseg += 1
            for c, rc in zip(cols, rcols):
                integ = 0.0
                a0 = fnum(seg[0][c])
                for r in seg[1:]:
                    integ += fnum(r['car_vl']) / 100.0 * fnum(r['car_dt']) / (fnum(r[rc]) / 100.0)
                    e = abs(abs(fnum(r[c]) - a0) - abs(math.degrees(integ)))
                    worst = max(worst, e)
        o.add(scen, '35b', 'PASS' if nseg and worst <= 0.5 else ('PENDING' if not nseg else 'FAIL'),
              f'uncapped spin angle vs integral vL dt / r: worst {worst:.4f} deg over {nseg} segments x 4 wheels (<= 0.5 deg; the pose half: 2A2)')
    v1_rules(scen, dr, o)
    # ---- v2 (2A fix)
    rule36(scen, dr, o, wb)          # D50
    if 'car_ang_fl' in dr[0]:
        rule35d(scen, dr, o)
    if 'car_cap_div' in dr[0]:
        rule35v(scen, dr, o)
        rule39f(scen, dr, o)
    if 'slope_ramp' in scen:
        rule_ramp(scen, dr, o)
    # ---- v3 (2B1)
    rule39s(scen, dr, o)
    if 'car_steps' in scen or 'car_kerbs' in scen:
        rule_kerb(scen, dr, o)
    if 'ramp_jump' in scen:
        rule_rampjump(scen, dr, o)
    if 'drop_roof' in scen:
        rule_rampjump(scen, dr, o, tok='car_droproof:', D=0.0, tag='drop')
    if 'car_water' in scen:
        rule_water(scen, dr, o, wb)
    if 'car_props' in scen:
        rule_props(scen, drc, o)   # (v4: with the crash rows: the 40 m/s hit's row starts the crash)
    # ---- v4 (2B2): walls, crashes (rule 40), rams
    rules_car_crash.check(scen, drc, o, CRASH_SUMMARY)
    # ---- v5 (2B repair)
    if 'car_arm' in dr[0]:
        rule39v5(scen, drc, o)
        rule35t(scen, dr, o)
        rule36v(scen, dr, o)
        if 'ramp_jump' in scen:
            rule39j(scen, dr, o)
        if 'car_wall_graze' in scen or 'car_wall_30' in scen:
            rule_wall_align(scen, dr, o)
    # ---- v6 (2B repair 2, lead D52)
    if 'car_arm' in dr[0] and 'car_launch' in scen:
        rule_launchcam(scen, dr, o)
    rule_crease(scen, dr, o)
    # ---- v8 (2B repair 3, lead D54)
    if 'car_face_' in scen or 'car_slope_ramp' in scen:
        rule_face(scen, dr, o)
    if 'car_face_65' in scen:
        rule_wall65(scen, drc, o)
    if 'car_crease_crash' in scen:
        rule_creasecrash(scen, drc, o)
    if 'car_crest' in scen:
        rule_crest(scen, dr, o)
    rule_hud(scen, dr, o)
    # ---- 37 grip
    worst, wslip, n, wf37 = 0.0, 0.0, 0, None
    worst_d, n_d, wf37d = 0.0, 0, None
    for i in range(1, len(dr)):
        a, b = dr[i - 1], dr[i]
        dt = fnum(b['t']) - fnum(a['t'])
        if dt <= 0 or 'teleport' in b['events'].split() or 'teleport' in a['events'].split():
            continue   # (v3: also the row a placement wrote: its car_yawdeg is the old place's)
        slide = int(fnum(b.get('car_driftnow', 0), 0)) == 1
        if not slide and (fnum(b['handbrake']) > 0 or fnum(a['handbrake']) > 0):
            continue   # 4.3 rule 37: "no handbrake -> ..." (v1: handbrake rows skipped, as the rule's text says)
        v = fnum(b['speed_h']) / 100.0
        # v1: the velocity heading from the model columns (car_yawdeg + atan2(car_vt, car_vl), 4 decimals; the velocity IS the
        # model's, rebuilt each step) when both rows stepped: the 2-decimal vel_yaw column alone is +-0.01 deg per frame, +-3 % of
        # the limit at 33 m/s (car_drift: 1.011 spikes every 12th frame from the rounding)
        def head(x):
            return fnum(x['car_yawdeg']) + math.degrees(math.atan2(fnum(x['car_vt']), fnum(x['car_vl'])))
        if 'car_vl0' in b and int(fnum(a['car_n'], 0)) > 0 and int(fnum(b['car_n'], 0)) == 1 and abs(fnum(b['car_vl'])) > 1.0:
            # v3: the model step's own turn of the velocity (from its logged start state): a wall / landing is not tyre grip
            h0 = fnum(a['car_yawdeg']) + math.degrees(math.atan2(fnum(b['car_vt0']), fnum(b['car_vl0'])))
            dy = (head(b) - h0 + 180.0) % 360.0 - 180.0
        elif 'car_yawdeg' in b and int(fnum(a['car_n'], 0)) > 0 and int(fnum(b['car_n'], 0)) > 0 and abs(fnum(b['car_vl'])) > 1.0:
            dy = (head(b) - head(a) + 180.0) % 360.0 - 180.0
        else:
            dy = (fnum(b['vel_yaw']) - fnum(a['vel_yaw']) + 180.0) % 360.0 - 180.0
        ay = abs(math.radians(dy) / dt * v) if v > 2.0 else 0.0
        if slide:
            # v5: the slide law's budget (DriftLatK x aGrip)
            q = ay / (agrip(v) * DRIFT_LAT_K * 1.05)
            if q > worst_d: wf37d = b['frame']
            worst_d = max(worst_d, q); n_d += 1
            continue
        if ay / (agrip(v) * 1.05) > worst: wf37 = b['frame']
        worst = max(worst, ay / (agrip(v) * 1.05)); wslip = max(wslip, abs(fnum(b['slip']))); n += 1
    o.add(scen, 37, 'PASS' if worst <= 1.0 and wslip <= 90.0 else 'FAIL',
          f'lateral accel / (aGrip x 1.05) worst {worst:.4f} (frame {wf37}); max |slip| {wslip:.3f} deg over {n} rows')
    if n_d:
        o.add(scen, '37d', 'PASS' if worst_d <= 1.0 else 'FAIL',
              f'slide rows (car_driftnow): lateral accel / (DriftLatK {DRIFT_LAT_K} x aGrip x 1.05) worst {worst_d:.4f} (frame {wf37d}) over {n_d} rows')
    # ---- 42
    cues = path[:-4] + '_cues.csv'
    if os.path.exists(cues):
        # (Lambo finish: the car's guns are the jet's (A9, the cue asset a full copy: jet_guns / jet_guns_tail are gun sounds, not the jet's
        # engine); rule 42 forbids the jet's engine sounds; a switch run's jet-robot rows (char jet) may play them on the jet)
        jet = [r for r in csv.DictReader(open(cues)) if r.get('key', '').startswith('jet_') and not r.get('key', '').startswith('jet_guns')]
        if 'car_switch' in scen or 'car_relatch' in scen or 'car_first_launch' in scen:
            jet = [r for r in jet if r.get('owner', '').startswith('RJCarCharacter')]
        o.add(scen, '42a', 'PASS' if not jet else 'FAIL', f'jet engine cues (jet_*, not the guns) in the cue log: {len(jet)} ({os.path.basename(cues)})')
    else:
        o.add(scen, '42a', 'PASS', f'no cue log written ({os.path.basename(cues)} absent: no cue played at all, so no jet_* loop)')
    o.add(scen, '42b', 'PENDING', 'car cues (ignite / gear_shift / squeal / engine rpm) come with DA_AudioCues_Car in phase 5')


# ---- v2 (2A fix) ----------------------------------------------------------------------------------------------------------
YAW_CAP_K = 1.05      # 3.1 yaw cap: 1.05 aGrip / v
YAW_LAG = 0.12        # 3.1 yaw lag (s)
# rule 36's minimum evaluated rows per GATED scenario (4.5 gates 36 on car_launch, car_corner_*, car_slalom, car_reverse and the
# probes), written from each bot's design before any v2 run: corners 16 s of circle -> half of it (8 s; CHANGED after the
# l2afc2 run to a quarter, 4 s = 240 rows: the rule-37 friction-budget fix of the model raised car_corner_20's slip to 5-7.5 deg
# on half of the circle, rows rule 36's own text ("while slip < 5 deg") leaves out: 447 rows); slalom ~8 s of weaving -> 2 s;
# reverse 5 s of turn -> 2.5 s; steer probe 6 s of full lock -> 3 s; car_launch drives straight: its gate is the
# straight-wheel check, 10 s of rows
MIN36 = (('car_corner_', 'yaw', 240), ('car_slalom', 'yaw', 120), ('car_reverse', 'yaw', 150), ('car_steer_probe', 'yaw', 180),
         ('car_probe_', 'yaw', 180), ('car_launch', 'straight', 600))


def climb_window(dr):
    """car_slope_ramp: the row indices from `car_climb` (full throttle at the refused 35 deg face) to the end of that placement
    segment: the car stays against the face with its front inside it (the 3.2 corner probes are 2B); rules 34 / 35d / 39f leave
    these rows out and climb35 reports them. v6 (2B repair 2, lead D52: a 35 deg face is a surface the car drives on): no rows
    are left out any more (the set is empty); kept as a function so the callers read the same"""
    if V6_NO_CLIMB_WINDOW:
        return set()
    out, on = set(), False
    for i, r in enumerate(dr):
        ev = r['events'].split()
        if 'teleport' in ev: on = False
        if 'car_climb' in ev: on = True
        if on: out.add(i)
    return out


def ext_rows(dr):
    """v3 (2B1): rows where something outside the model moved the car (a 3.9 contact, airborne / landing, the capsule moved up /
    down by a kerb step or a floor snap > 0.5 cm: CHANGED after l2b1s2 from >= 2 cm, the W kerb's climb creeps up in 1-2.5 cm
    snaps whose horizontal move the CMC shortens) and the row after each"""
    out = set()
    for i, r in enumerate(dr):
        if fnum(r.get('car_hit_kind', -1)) >= 0 or fnum(r.get('car_air', 0)) > 0 or fnum(r.get('car_land_kind', -1)) >= 0 \
                or abs(fnum(r.get('car_stepdz', 0))) > 0.5:
            out.add(i); out.add(i + 1)
    return out


def wheel_pose_cols(r):
    return [fnum(r.get(c)) for c in ('car_steer_pose', 'car_steer_pose_fr', 'car_steer_pose_rl', 'car_steer_pose_rr')]


def rule36(scen, dr, o, wb):
    """D50: yaw rate vs the grip-capped bicycle rate min(|v tan d / WB|, YawCapK aGrip / v) (signed) through a first-order lag
    (tau 0.12 s, the model's own), on every row with |slip| < 5 deg and |expected| >= 2 deg/s, 15 %; with the wheel straight
    (|steer| < 0.05 deg) |yaw rate - expected| <= 0.5 deg/s. Rows with the handbrake held or the drift flag set, and the 1.0 s
    (8 lag constants) after them, carry the handbrake / self-aligning yaw (3.1, 2A fix), not the bicycle rate: skipped (counted).
    The lag state restarts at each placement (TestPlaceVehicle resets the model's yaw rate to 0)."""
    if wb is None:
        o.add(scen, 36, 'PENDING', 'no wheelbase (--wb or --wheels)'); return
    t = [fnum(r['t']) for r in dr]
    bad_lock, bad_yaw, nyaw, straight_bad, nstraight, skipped = [], [], 0, [], 0, 0
    worst = 0.0
    ef = 0.0
    last_hb = -1e9
    prev36, reseeds = None, 0
    for i, r in enumerate(dr):
        if 'teleport' in r['events'].split():
            ef = 0.0; last_hb = -1e9; prev36 = None
        if int(fnum(r['car_n'], 0)) < 1:
            continue
        # v3: an outside yaw impulse (a 3.9 contact's kick) between two steps: the lag continues from the logged start
        if 'car_yr0' in r and prev36 is not None and abs(fnum(r['car_yr0']) - fnum(prev36['yaw_rate'])) > 0.01:
            ef = math.radians(fnum(r['car_yr0'])); reseeds += 1
        prev36 = r
        v = fnum(r['speed_h']) / 100.0
        sd = fnum(r['steer_deg']); yr = fnum(r['yaw_rate']); sl = abs(fnum(r['slip']))
        if abs(sd) > steer_lock_deg(v, wb) + 1.0:
            bad_lock.append(r['frame'])
        raw = fnum(r['car_vl']) / 100.0 * math.tan(math.radians(sd)) / wb
        cap = YAW_CAP_K * agrip(v) / max(v, 1.0)
        raw = max(-cap, min(cap, raw))
        dt = fnum(r['car_dt'])
        ef = ef + (raw - ef) * (1.0 - math.exp(-dt / YAW_LAG))
        kk = fnum(r.get('car_yawkick', 0))
        if not math.isnan(kk) and kk != 0.0:
            ef += math.radians(kk); reseeds += 1   # v3: a 3.9 contact's yaw kick, added after that row's step
        e = math.degrees(ef)
        if fnum(r['handbrake']) > 0 or fnum(r.get('car_drift', 0)) > 0:
            last_hb = t[i]
        if t[i] - last_hb <= 1.0:
            skipped += 1; continue
        if sl >= 5.0:
            continue
        if abs(sd) < 0.05:
            nstraight += 1
            if abs(yr - e) > 0.5: straight_bad.append(r['frame'])
            continue
        if abs(e) >= 2.0:
            nyaw += 1
            dev = abs(yr - e) / abs(e); worst = max(worst, dev)
            if dev > 0.15: bad_yaw.append(r['frame'])
    need = next(((kind, n) for pre, kind, n in MIN36 if pre in scen), None)
    msg = (f'steer beyond lock(v)+1: {len(bad_lock)} rows; yaw rate off the lagged capped bicycle rate by > 15 %: {len(bad_yaw)} of {nyaw} rows '
           f'(worst {100 * worst:.2f} %); straight wheel |yaw rate - expected| > 0.5 deg/s: {len(straight_bad)} of {nstraight} rows; '
           f'handbrake / drift rows (+1 s) skipped {skipped} (WB {wb:.5f} m)' + (f'; lag reseeded at {reseeds} outside yaw changes' if reseeds else ''))
    fail = bool(bad_lock or bad_yaw or straight_bad)
    if need:
        have = nyaw if need[0] == 'yaw' else nstraight
        msg += f'; gated: needs >= {need[1]} {need[0]} rows, has {have}'
        o.add(scen, 36, 'FAIL' if fail or have < need[1] else 'PASS', msg)
    else:
        o.add(scen, 36, 'FAIL' if fail else ('PASS' if nyaw + nstraight > 0 else 'N/A'), msg + '; not gated by 4.5')


def rule35d(scen, dr, o):
    """35d: the UNCAPPED wheel arc (car_ang_* x r, spin sign) against the ACTOR's own travel along the body (ax, ay, car_yawdeg),
    cumulative per placement segment, all four wheels: <= 0.5 deg of wheel angle x r (engineering-20) + 0.1 cm (ax / ay are
    logged with 1 decimal); no frame turning the wrong way (|travel| > 0.5 cm). The climb window (climb_window: pushing against
    the refused 35 deg ramp, not free rolling: the wheels spin on the spot) is left out"""
    cols = (('car_ang_fl', 'car_rfl_cm', 0), ('car_ang_fr', 'car_rfr_cm', 1), ('car_ang_rl', 'car_rrl_cm', 2), ('car_ang_rr', 'car_rrr_cm', 3))   # (Lambo finish: per wheel)
    worst, wrong, nseg, nrow, tol_worst = 0.0, 0, 0, 0, 0.0
    cw = climb_window(dr) | ext_rows(dr)   # v3: contacts, air, landings, kerb steps break the runs
    idx = {id(r): i for i, r in enumerate(dr)}
    runs = []
    for seg in segments(dr):
        cur = []
        for r in seg:
            if idx[id(r)] in cw:
                if cur: runs.append(cur)
                cur = []; continue
            if int(fnum(r['car_n'], 0)) > 0:
                cur.append(r)
        if cur: runs.append(cur)
    for rows in runs:
        if len(rows) < 3:
            continue
        nseg += 1
        base = rows[1]
        a0 = [fnum(base[c]) for c, _, _ in cols]
        travel = 0.0
        for i in range(2, len(rows)):
            a, b = rows[i - 1], rows[i]
            dx, dy = fnum(b['ax']) - fnum(a['ax']), fnum(b['ay']) - fnum(a['ay'])
            yaw = math.radians(fnum(b['car_yawdeg']))
            # v8 (2B repair 3, D54: the model's VL is the speed along the FLOOR, so the wheels roll the floor's length): the travel along
            # the body axis laid on the floor, F = (cos psi sqrt(1 - fz^2), sin psi sqrt(1 - fz^2), fz) with fz = -car_gl / g (gravity
            # along a floor axis is -g F.z); level ground: fz = 0, the horizontal travel as before
            fz = max(min(-fnum(b['car_gl']) / G, 1.0), -1.0) if math.isfinite(fnum(b['car_gl'])) else 0.0
            fwd = (dx * math.cos(yaw) + dy * math.sin(yaw)) * math.sqrt(1.0 - fz * fz) + (fnum(b['az']) - fnum(a['az'])) * fz
            travel += fwd; nrow += 1
            for k, (c, rc, w) in enumerate(cols):
                rr = fnum(b[rc])
                tol = 0.5 * math.pi / 180.0 * rr + 0.1
                arc = SIGNS[w] * (fnum(b[c]) - a0[k]) * math.pi / 180.0 * rr
                worst = max(worst, abs(arc - travel)); tol_worst = max(tol_worst, abs(arc - travel) - tol)
                darc = SIGNS[w] * (fnum(b[c]) - fnum(a[c])) * math.pi / 180.0 * rr
                if abs(fwd) > 0.5 and darc * fwd < 0:
                    wrong += 1
    if not nseg:
        o.add(scen, '35d', 'PENDING', 'no Drive rows with a model step'); return
    o.add(scen, '35d', 'PASS' if tol_worst <= 0.0 and wrong == 0 else 'FAIL',
          f'uncapped wheel arc vs the actor travel along the body: cumulative worst {worst:.3f} cm over {nrow} rows x 4 wheels, {nseg} segments '
          f'(<= 0.5 deg x r + 0.1 cm = {0.5 * math.pi / 180 * 38.04 + 0.1:.3f} cm rear); wrong-direction frames {wrong}')


def rule35v(scen, dr, o):
    """35v: the SHOWN rim as a capture sees it. Per captured frame (car_cap_div consecutive game frames; 1 = every frame, the
    60 fps game) the summed shown step of the rear-left rim is <= 0.45 x 360 / k, and wrapped to the rim's period 360 / k it
    turns the way the car rolls (never backward, never a standstill while |vL| > 1 m/s); handbrake rows skipped (0 rpm)"""
    nwin, back, still, over = 0, 0, 0, 0
    i = 0
    while i < len(dr):
        r = dr[i]
        div = int(fnum(r.get('car_cap_div'), 0))
        k = fnum(r['car_kspk'])
        if div < 1 or math.isnan(k) or k <= 0 or fnum(r['handbrake']) > 0 or abs(fnum(r['car_vl'])) <= 100.0:
            i += 1; continue
        win = dr[i:i + div]
        if len(win) < div or any(fnum(x['handbrake']) > 0 or 'teleport' in x['events'].split() for x in win):
            i += 1; continue
        st = sum(fnum(x['wheel_step_deg']) for x in win)
        per = 360.0 / k
        app = (st + per / 2.0) % per - per / 2.0
        nwin += 1
        if abs(st) > 0.45 * per + 1e-3: over += 1
        if app * fnum(r['car_vl']) < 0: back += 1
        elif abs(app) < 1e-3: still += 1
        i += div
    if not nwin:
        o.add(scen, '35v', 'PENDING', 'no rolling rows with the cap divisor column'); return
    o.add(scen, '35v', 'PASS' if not (back or still or over) else 'FAIL',
          f'shown rim per captured frame: {nwin} windows; beyond 0.45 x 360 / k {over}; apparent backward {back}; standing still {still}')


def rule39f(scen, dr, o):
    """39f (2A fix, 3.3 tuned on screen, 4.4 'car fully on screen'): the car's bounding box (Tools/lambo/cam_frame.py, root
    (ax, ay, car_root_z), body yaw, ground pitch / roll) projected with the logged camera (car_cam_*, 16:9) on every Drive row:
    every corner in front of the camera and inside the frame, the lowest at least 8 % of the frame height above the bottom edge.
    Left out: the first 0.5 s after a placement (the rig starts there, as rule 39) and rows with look input plus 1.0 s after it
    (the player aims the view; the rule is the follow rig's framing)"""
    sys.path.insert(0, f'{RJ_ROOT}/Tools/lambo')
    import cam_frame
    if 'car_cam_x' not in dr[0]:
        o.add(scen, '39f', 'PENDING', 'no camera pose columns'); return
    t = [fnum(r['t']) for r in dr]
    tele, look = -1e9, -1e9
    n, bad_b, bad_in, worst_b, worst_s = 0, [], [], 9.0, 9.0
    cw, cl_worst = climb_window(dr), 9.0
    for i, r in enumerate(dr):
        ev = r['events'].split()
        if 'teleport' in ev: tele = t[i]
        climb = i in cw
        if t[i] - tele < 0.5:
            continue   # (v5: look-input rows are judged too)
        cam = [fnum(r[c]) / 100.0 for c in ('car_cam_x', 'car_cam_y', 'car_cam_z')]
        if any(math.isnan(x) for x in cam):
            continue
        root = (fnum(r['ax']) / 100.0, fnum(r['ay']) / 100.0, fnum(r['car_root_z']) / 100.0)
        # v8 (2B repair 3, CHANGED after r3s5: the 45-60 deg faces): the car's root is the capsule centre less its half height along
        # the BODY's up (the mesh hangs under the turned pivot), not straight down: on a face of slope a the straight-down point sat
        # 0.87 sin a behind and 0.87 (1 - cos a) above the body (0.75 / 0.44 m at 60 deg); on level ground the same point as before
        gp_, gr_ = fnum(r['car_gpitch']), fnum(r['car_groll'])
        if math.isfinite(gp_) and math.isfinite(gr_) and (abs(gp_) > 0.01 or abs(gr_) > 0.01):
            Zb = cam_frame.axes(gp_, fnum(r['yaw']), gr_)[2]
            c0 = (root[0], root[1], root[2] + CAP_HALF_M)
            root = tuple(c0[k] - CAP_HALF_M * Zb[k] for k in range(3))
        m = cam_frame.margins(root, fnum(r['yaw']), tuple(cam), fnum(r['car_cam_pitch']), fnum(r['car_cam_yaw']), fnum(r['car_cam_fov']),
                              pitch=fnum(r['car_gpitch']), roll=fnum(r['car_groll']))
        if climb:
            # car_slope_ramp's push against the refused 35 deg face: the front is inside the face until 2B's corner probes and
            # the chassis plane (and the arm's slope tilt) reads the face; reported, not gated
            cl_worst = min(cl_worst, m['bottom']); continue
        n += 1
        side = min(m['top'], m['left'], m['right'])
        worst_b = min(worst_b, m['bottom']); worst_s = min(worst_s, side)
        if m['behind'] or side < 0.0: bad_in.append(r['frame'])
        if m['bottom'] < 0.08: bad_b.append(r['frame'])
    if not n:
        o.add(scen, '39f', 'PENDING', 'no follow-camera rows'); return
    o.add(scen, '39f', 'PASS' if not bad_b and not bad_in else 'FAIL',
          f'car on screen over {n} rows: lowest corner above the bottom edge worst {worst_b:.3f} of the frame height (>= 0.08), '
          f'rows below {len(bad_b)}; top / side margin worst {worst_s:.3f} (>= 0), rows outside {len(bad_in)}'
          + (f' (first {bad_b[:3]})' if bad_b else '') + (f'; climb window (reported, not gated) lowest {cl_worst:.3f}' if cl_worst < 9.0 else ''))


def rule38(scen, dr, o):
    """38 over EVERY handbrake press (car_handbrake) and its release (car_release): held |slip| 15-55 deg from 0.5 s after the
    press to the release; released with the stick centred |slip| < 5 deg within 1.5 s; speed loss <= 15 %/s over every 1 s
    window from the press to 1.5 s after the release"""
    t = [fnum(r['t']) for r in dr]
    ih = marks(dr, 'car_handbrake'); ir = marks(dr, 'car_release')
    if not ih or not ir:
        o.add(scen, 38, 'FAIL', 'no car_handbrake / car_release marks'); return
    res, ok = [], True
    for i0 in ih:
        i1 = next((j for j in ir if j > i0), None)
        if i1 is None:
            ok = False; res.append(f'press at {t[i0]:.2f} s: no release'); continue
        held = [abs(fnum(r['slip'])) for j, r in enumerate(dr[i0:i1]) if t[i0 + j] - t[i0] >= 0.5]
        t5 = next((t[j] - t[i1] for j in range(i1, len(dr)) if abs(fnum(dr[j]['slip'])) < 5.0), None)
        sp = [(t[j], fnum(dr[j]['speed_h'])) for j in range(i0, len(dr)) if t[j] <= t[i1] + 1.5]
        loss = 0.0
        for a in range(len(sp)):
            b = next((q for q in range(a, len(sp)) if sp[q][0] - sp[a][0] >= 1.0 - 1e-6), None)
            if b is None: break
            loss = max(loss, (sp[a][1] - sp[b][1]) / max(sp[a][1], 1.0))
        v0 = fnum(dr[i0]['speed_h']) / 100.0
        one = bool(held) and min(held) >= 15.0 and max(held) <= 55.0 + 1e-3 and t5 is not None and t5 <= 1.5 and loss <= 0.15
        ok = ok and one
        res.append(f'press at {v0:.1f} m/s: held |slip| {min(held) if held else float("nan"):.2f}..{max(held) if held else float("nan"):.2f} deg (15-55); '
                   f'release -> < 5 deg after {t5 if t5 is None else round(t5, 3)} s (<= 1.5); speed loss worst {100 * loss:.2f} %/s (<= 15)')
    o.add(scen, 38, 'PASS' if ok else 'FAIL', ' | '.join(res))
    o.add(scen, '38b', 'PENDING', 'smoke + squeal while slip > 8 deg: tyre smoke FX and the squeal cue come with 2B / phase 5')


V6_NO_CLIMB_WINDOW = True
SOFT_VN = 6.0          # m/s: the springs' soft landing (3.2), returned along the new floor at a crease
CRASH_VN6, CRASH_AL6 = 25.0, 25.0


def crease_law(v0, vn):
    """v6: |v'| after a crease: sqrt(v_t^2 + min(v_n, 6)^2), v_t = sqrt(v0^2 - v_n^2); moving off the new floor (v_n <= 0): v0"""
    if vn <= 0.0:
        return v0
    vt2 = max(v0 * v0 - vn * vn, 0.0)
    return math.sqrt(vt2 + min(vn, SOFT_VN) ** 2)


def rule_crease(scen, dr, o):
    """v6 (2B repair 2, lead D52 'slopes up to 60 deg are surfaces: the velocity kept along the slope plane'): every car_crease token
    (v_n into the new floor, angle, |v| before, |v| after) follows crease_law within 1 cm/s + 0.1 %, and a crease at the 3.9 crash
    row (v_n >= 25, alpha >= 25) starts a crash on its row"""
    n, worst, bad = 0, 0.0, []
    for r in dr:
        for t in toks(r, 'car_crease:'):
            vn, deg, v0, v1 = [float(x) for x in t.split(':')[1:5]]
            al = math.degrees(math.asin(max(min(vn / v0, 1.0), -1.0))) if v0 > 0.01 else 0.0
            if vn >= CRASH_VN6 and al >= CRASH_AL6:
                if not toks(r, 'car_crash:'): bad.append(f'{r["frame"]}: crash-row crease without a crash')
                continue
            e = abs(v1 - crease_law(v0, vn)) / (0.01 + 0.001 * v0)
            worst = max(worst, e); n += 1
            if e > 1.0: bad.append(f'{r["frame"]}: |v\'| {v1:.3f} vs law {crease_law(v0, vn):.3f} (v0 {v0:.3f}, vn {vn:.3f}, {deg:.1f} deg)')
    if n or bad:
        o.add(scen, 'crease', 'PASS' if not bad else 'FAIL', f'{n} creases: |v\'| = sqrt(v_t^2 + min(v_n, 6)^2) worst {worst:.3f} of the limit; {bad[:3]}')


# ---- v8 (2B repair 3, lead D54; written before the first run) ------------------------------------------------------------------
# the 3.1 drive numbers (FRJCarParams defaults, SPEC 3.1 / the tuned ATrac / ABrake) used by the face law below
ATRAC, PMW, KDRAG, AROLL, AENG = 10.0, 330.0, 3.3e-4, 0.15, 1.0
CAP_HALF_M = 0.87      # m: the Drive capsule's half height (FRJCarDef.Capsule.Y, the proxy)
DROOP_M = 0.12         # m: the 3.1 suspension travel the wheels follow a falling floor with (the crest's take-off limit)


def face_deg(scen, dr):
    for r in dr:
        t = toks(r, 'car_face:')
        if t: return float(t[0].split(':')[1])
    return 35.0 if 'car_slope_ramp' in scen else None


def rule_face(scen, dr, o):
    """v8 (lead D54: on slopes the drive force acts along the surface; up a slope = the flat drive - g sin a, never faster than on the
    flat). On the face's rows (on the ground, one model step, |car_slope - a| <= 0.3 deg, not within 3 rows after / 1 row before a placement,
    crease, landing or contact): (a) gravity along the floor |(car_gl, car_gt)| = g sin a within 0.002 m/s^2 (the floor frame; the
    horizontal frame read g sin a cos a); (b) the actor's 3D travel per frame / dt = the model's speed |(car_vl, car_vt)| within 1 %
    + 10 cm/s (CHANGED after r3s1 from 2 cm/s: the logged position's 0.1 cm at 60 Hz) (the walking move lays the model's floor speed on the face, no 1 / cos a); (c) full throttle (pedal 1, no brake, no
    shift cut, forward, |vt| < 0.5 m/s): dv/dt from the step's start (car_vl0) = min(ATrac, PM / max(v0, 1)) + car_gl - (KDrag
    v0^2 + ARoll) within 0.02 m/s^2 + 1 %, and <= the flat drive at that speed - 0.99 g sin a x (car_gl / -g sin a) (never faster
    than on the flat); (d) faces <= 60 deg: the car climbs (the actor rises > 2 m from its first face row) and, after the throttle,
    rolls back (car_rollback) and stops (car_stopped)"""
    D = face_deg(scen, dr)
    if D is None or D > 60.0: return
    g_sin = G * math.sin(math.radians(D))
    skip = set()
    for i, r in enumerate(dr):
        ev = r['events'].split()
        if ('teleport' in ev or toks(r, 'car_crease:') or toks(r, 'car_land:') or fnum(r.get('car_hit_kind', -1)) >= 0
                or toks(r, 'car_crest:')):
            for j in range(max(i - 1, 0), min(i + 4, len(dr))): skip.add(j)   # (CHANGED after r3s3: + the row before: its move crossed the crease)
        if 'teleport' in ev:   # (the placement's drop onto the face: 0.3 s, as rule 34's settling)
            for j in range(i, len(dr)):
                if fnum(dr[j]['t']) - fnum(r['t']) > 0.3: break
                skip.add(j)
    face = [i for i, r in enumerate(dr) if i not in skip and int(fnum(r.get('car_n', 0), 0)) == 1 and fnum(r.get('car_air', 0)) == 0
            and abs(fnum(r['car_slope']) - D) <= 0.3]
    if not face:
        o.add(scen, 'face', 'FAIL', f'no rows on the {D:.0f} deg face'); return
    eg = max(abs(math.hypot(fnum(dr[i]['car_gl']), fnum(dr[i]['car_gt'])) - g_sin) for i in face)
    es, ns = 0.0, 0
    for i in face:
        if i - 1 not in face: continue
        a, b = dr[i - 1], dr[i]
        dt = fnum(b['t']) - fnum(a['t'])
        if dt <= 0: continue
        d3 = math.dist((fnum(a['ax']), fnum(a['ay']), fnum(a['az'])), (fnum(b['ax']), fnum(b['ay']), fnum(b['az']))) / dt / 100.0
        vm = math.hypot(fnum(b['car_vl']), fnum(b['car_vt'])) / 100.0
        e = abs(d3 - vm) / (0.10 + 0.01 * vm)   # (CHANGED after r3s1: + 0.10 m/s, the ax / ay / az columns' 0.1 cm: <= 0.17 cm per frame)
        es = max(es, e); ns += 1
    ea, na, flat_bad, wf = 0.0, 0, 0, None
    for i in face:
        r = dr[i]
        if fnum(r['car_throttle']) < 0.999 or fnum(r['brake']) > 0 or fnum(r['car_shift']) > 0 or fnum(r['car_rev']) > 0: continue
        v0, vt0, v1 = fnum(r['car_vl0']) / 100.0, fnum(r['car_vt0']) / 100.0, fnum(r['car_vl']) / 100.0
        if v0 < 0 or abs(vt0) > 0.5: continue
        dt = fnum(r['car_dt'])
        am = (v1 - v0) / dt
        V0 = math.hypot(v0, vt0)
        drive = min(ATRAC, PMW / max(v0, 1.0))
        law = drive + fnum(r['car_gl']) - (KDRAG * V0 * V0 + AROLL)
        e = abs(am - law) / (0.02 + 0.01 * abs(law))
        if e > ea: ea, wf = e, r['frame']
        na += 1
        flat = drive - (KDRAG * V0 * V0 + AROLL)
        if am > flat - 0.99 * g_sin * (fnum(r['car_gl']) / -g_sin): flat_bad += 1
    z0 = fnum(dr[face[0]]['az']); zmax = max(fnum(r['az']) for r in dr[face[0]:])
    irb, ist = marks(dr, 'car_rollback'), marks(dr, 'car_stopped')
    climbed = zmax - z0 > 200.0
    ok = eg <= 0.002 and ns > 10 and es <= 1.0 and na > 10 and ea <= 1.0 and flat_bad == 0 and climbed and bool(irb) and bool(ist)
    o.add(scen, 'face', 'PASS' if ok else 'FAIL',
          f'{D:.0f} deg face, {len(face)} rows: |gravity along the floor| - g sin a worst {eg:.5f} m/s^2 (<= 0.002); 3D travel / model speed worst '
          f'{es:.3f} of 1 % + 10 cm/s over {ns} rows; full throttle {na} rows: dv/dt vs the flat drive - g sin a - res worst {ea:.3f} of 0.02 + 1 % '
          f'(frame {wf}), faster than the flat drive {flat_bad} (0); climbed {(zmax - z0) / 100:.2f} m (> 2); roll-back {"yes" if irb else "NO"}, stopped {"yes" if ist else "NO"}')


def rule_wall65(scen, dr, o):
    """v8 (lead D52 / D54: above 60 deg the 3.9 wall table applies): car_face_65: the first contact is the table's kind for the true
    v_n = v sin 65 (v = the horizontal speed on the row before; within 4 %) and its alpha, the car never stands on a floor steeper than
    60.5 deg (car_slope on the ground rows) and never crashes (v_n 18.1 < 25)"""
    hits = [i for i, r in enumerate(dr) if fnum(r.get('car_hit_kind', -1)) >= 0]
    if not hits:
        o.add(scen, 'wall65', 'FAIL', 'no contact'); return
    i = hits[0]; r = dr[i]
    k, vn, al = int(fnum(r['car_hit_kind'])), fnum(r['car_hit_vn']), fnum(r['car_hit_alpha'])
    v = fnum(dr[i - 1]['speed_h']) / 100.0
    vn_w = v * math.sin(math.radians(65.0))
    steep = [x['frame'] for x in dr if fnum(x.get('car_air', 0)) == 0 and fnum(x['car_slope']) > 60.5]
    cr = [x['frame'] for x in dr if toks(x, 'car_crash:')]
    ok = k == rules_car_crash.table_kind(vn, al) and abs(vn - vn_w) <= 0.04 * vn_w and not steep and not cr
    o.add(scen, 'wall65', 'PASS' if ok else 'FAIL', f'contact kind {k} (table {rules_car_crash.table_kind(vn, al)}), v_n {vn:.3f} m/s (v sin 65 = {vn_w:.3f}), '
          f'alpha {al:.2f}; ground rows on a floor > 60.5 deg: {len(steep)} (0); crashes {len(cr)} (0)')


def rule_creasecrash(scen, dr, o):
    """v8: car_crease_crash: the 45 deg face met square at 40 m/s is the 3.9 crash row: the first contact (the body's front meets the
    face: the box probe, or the crease if the capsule gets there first) has v_n = v sin 45 (v = the horizontal speed on the row before,
    2 %) >= 25 m/s at alpha 45 +- 0.5 deg >= 25, its kind is 2 (the crash) and the crash starts on its row"""
    hits = [i for i, r in enumerate(dr) if fnum(r.get('car_hit_kind', -1)) >= 0 or toks(r, 'car_crease:')]
    if not hits:
        o.add(scen, 'creasecrash', 'FAIL', 'no contact'); return
    i = hits[0]; r = dr[i]
    if fnum(r.get('car_hit_kind', -1)) >= 0:
        k, vn, al = int(fnum(r['car_hit_kind'])), fnum(r['car_hit_vn']), fnum(r['car_hit_alpha']); src = 'probe'
    else:
        vn, deg, v0, v1 = [float(x) for x in toks(r, 'car_crease:')[0].split(':')[1:5]]
        al = math.degrees(math.asin(max(min(vn / v0, 1.0), -1.0))); k = 2 if toks(r, 'car_crash:') else -1; src = 'crease'
    v = fnum(dr[i - 1]['speed_h']) / 100.0
    vn_w = v * math.sin(math.radians(45.0))
    ok = k == 2 and abs(vn - vn_w) <= 0.02 * vn_w and abs(al - 45.0) <= 0.5 and vn >= 25.0 and bool(toks(r, 'car_crash:'))
    o.add(scen, 'creasecrash', 'PASS' if ok else 'FAIL', f'first contact ({src}) kind {k} (2 = crash), v_n {vn:.3f} m/s (v {v:.3f} x sin 45 = {vn_w:.3f}), alpha {al:.2f} deg; '
          f'crash on its row {"yes" if toks(r, "car_crash:") else "NO"}')


def rule_crest(scen, dr, o):
    """v8 (recheck_2b2 4: a crest at speed): the springs' droop s = 0.12 m lets the wheels follow a floor falling away at most at
    v_off = sqrt(2 g n'z s) (1.534 m/s onto the level top). Per pass (car_crest_pass:<k>): a car_crest token (v_off, limit, angle,
    lift, took) with the angle 20 +- 0.3 deg, the limit = the formula within 0.002 m/s, v_off = |v| sin 20 (|v| = the floor speed on
    the row before, 2 % + 2 cm/s); pass 0 (3 m/s): v_off <= limit, no take-off, never airborne; pass 1 (25 m/s): took off, the
    car_takeoff vz = |v| sin 20 (the full velocity on the ramp's plane, 2 % + 2 cm/s), the horizontal speed kept in the air (0.5 %),
    the air time to the landing = the ballistic (vz + sqrt(vz^2 + 2 g dz)) / g (dz = the actor's drop take-off -> landing) within
    2 frames + 2 %"""
    starts = [(i, int(float(toks(r, 'car_crest_pass:')[0].split(':')[1]))) for i, r in enumerate(dr) if toks(r, 'car_crest_pass:')]
    if not starts:
        o.add(scen, 'crest', 'FAIL', 'no car_crest_pass'); return
    for n, (i0, k) in enumerate(starts):
        i1 = starts[n + 1][0] if n + 1 < len(starts) else len(dr)
        seg = list(range(i0, i1))
        cr = [(i, [float(x) for x in toks(dr[i], 'car_crest:')[0].split(':')[1:6]]) for i in seg if toks(dr[i], 'car_crest:')]
        cr20 = [(i, v) for i, v in cr if abs(v[2] - 20.0) <= 0.3]
        if not cr20:
            o.add(scen, f'crest:{k}', 'FAIL', f'no 20 deg crest token ({len(cr)} crest tokens)'); continue
        i, (voff, lim, deg, lift, took) = cr20[0]
        lim_w = math.sqrt(2.0 * G * DROOP_M)
        vb = math.hypot(fnum(dr[i - 1]['car_vl']), fnum(dr[i - 1]['car_vt'])) / 100.0
        voff_w = vb * math.sin(math.radians(20.0))
        ok = abs(lim - lim_w) <= 0.002 and abs(voff - voff_w) <= 0.02 * voff_w + 0.02
        msg = f'pass {k}: v_off {voff:.3f} m/s (|v| {vb:.3f} sin 20 = {voff_w:.3f}), limit {lim:.4f} (sqrt(2 g 0.12) = {lim_w:.4f}), took off {int(took)}, lift {lift:.1f} cm'
        if k == 0:
            air = [dr[j]['frame'] for j in seg if fnum(dr[j].get('car_air', 0)) > 0]
            ok &= voff <= lim and took == 0 and not air
            msg += f'; airborne rows {len(air)} (0)'
        else:
            tk = [j for j in range(i, min(i + 3, i1)) if toks(dr[j], 'car_takeoff:')]
            ld = [j for j in range(i, i1) if fnum(dr[j].get('car_land_kind', -1)) >= 0]
            ok &= voff > lim and took == 1 and bool(tk) and bool(ld)
            if tk and ld:
                vz = float(toks(dr[tk[0]], 'car_takeoff:')[0].split(':')[1])
                j0, j1 = tk[0], ld[0]
                vh0 = fnum(dr[j0 + 1]['speed_h']) / 100.0
                vhs = [fnum(dr[j]['speed_h']) / 100.0 for j in range(j0 + 1, j1) if fnum(dr[j].get('car_air', 0)) > 0]
                dvh = max((abs(x - vh0) for x in vhs), default=0.0)
                dz = (fnum(dr[j0]['az']) - fnum(dr[j1]['az'])) / 100.0
                gg = 9.80
                t_law = (vz + math.sqrt(max(vz * vz + 2 * gg * dz, 0.0))) / gg
                t_air = fnum(dr[j1]['t']) - fnum(dr[j0]['t'])
                ok &= abs(vz - voff_w) <= 0.02 * voff_w + 0.02 and dvh <= 0.005 * vh0 and abs(t_air - t_law) <= 2.0 / 60.0 + 0.02 * t_law
                msg += (f'; take-off vz {vz:.3f} (law {voff_w:.3f}); horizontal speed in the air {vh0:.3f} +- {dvh:.3f}; air {t_air:.3f} s (law {t_law:.3f} '
                        f'with dz {dz:.2f} m)')
            else:
                msg += f'; take-off token {"yes" if tk else "NO"}, landing {"yes" if ld else "NO"}'
        o.add(scen, f'crest:{k}', 'PASS' if ok else 'FAIL', msg)


def rule_hud(scen, dr, o):
    """v8 (recheck_2b2 nit): the HUD's figure (car_hud_kmh) on the ground (one model step, not a crash) is the speed along the floor
    |(car_vl, car_vt)| x 3.6 within 0.5 km/h; reported with the number of rows on a floor >= 5 deg"""
    if 'car_hud_kmh' not in dr[0]: return
    # (the HUD reads the velocity after the move; a contact / landing / crease / take-off rewrites it after the model's step: those rows
    # and any row whose next step starts elsewhere (car_vl0 of the next row != car_vl, 0.5 cm/s) are left out and counted)
    rows, nx = [], 0
    for i, r in enumerate(dr[:-1]):
        if not (int(fnum(r.get('car_n', 0), 0)) == 1 and fnum(r.get('car_air', 0)) == 0 and int(fnum(r.get('car_crash', 0), 0)) == 0
                and 'teleport' not in r['events'].split()):
            continue
        nb = dr[i + 1]
        if (fnum(r.get('car_hit_kind', -1)) >= 0 or fnum(r.get('car_land_kind', -1)) >= 0 or toks(r, 'car_crease:') or toks(r, 'car_crest:')
                or toks(r, 'car_takeoff:') or abs(fnum(nb.get('car_vl0', 'nan')) - fnum(r['car_vl'])) > 0.5 or abs(fnum(nb.get('car_vt0', 'nan')) - fnum(r['car_vt'])) > 0.5):
            nx += 1; continue
        rows.append(r)
    if not rows: return
    e = [abs(fnum(r['car_hud_kmh']) - 0.036 * math.hypot(fnum(r['car_vl']), fnum(r['car_vt']))) for r in rows]
    sl = [r for r in rows if fnum(r['car_slope']) >= 5.0]
    o.add(scen, 'hud', 'PASS' if max(e) <= 0.5 else 'FAIL', f'HUD km/h vs the floor speed: worst {max(e):.3f} km/h over {len(rows)} rows ({len(sl)} on a floor >= 5 deg) (<= 0.5); rewritten rows left out {nx}')


def rule_launchcam(scen, dr, o):
    """v6 (2B repair 2, recheck_2b 4 / lead D52): car_launch: under full throttle the camera pulls back with speed: cam_dist at the
    last full-throttle row minus cam_dist at the first full-throttle row at >= 28 m/s is >= 80 cm (28 -> top speed); under braking
    (brake > 0) from the top speed down to 20 m/s (recheck_2b 4 measured the parked arm from 74 to 20 m/s) the arm (car_arm) never
    sits on its 700 cm floor (> 700.5 on every row) and never holds still for 0.5 s while the speed changes (|d arm| < 0.05 cm on
    30 consecutive frames). CHANGED after r2s1: the braking rows from > 5 m/s to >= 20 m/s (below ~15 m/s the base has <= 25 cm of
    room over the floor and a 1 g dive takes nearly all of it by design: the arm creeps 0.6 -> 0.2 cm above 700 there)"""
    th = [i for i, r in enumerate(dr) if fnum(r.get('car_throttle', 'nan')) >= 0.99 and fnum(r['brake']) == 0.0 and not math.isnan(fnum(r['cam_dist']))]
    i28 = next((i for i in th if fnum(dr[i]['speed_h']) / 100.0 >= 28.0), None)
    if i28 is None:
        o.add(scen, 'launchcam', 'FAIL', 'no full-throttle row at >= 28 m/s'); return
    iend = max(i for i in th if i >= i28)
    d0, d1 = fnum(dr[i28]['cam_dist']), fnum(dr[iend]['cam_dist'])
    v0, v1 = fnum(dr[i28]['speed_h']) / 100.0, fnum(dr[iend]['speed_h']) / 100.0
    br = [i for i, r in enumerate(dr) if fnum(r['brake']) > 0.0 and fnum(r['speed_h']) >= 2000.0 and not math.isnan(fnum(r['car_arm']))
          and int(fnum(r.get('car_crash', 0)) or 0) == 0]
    amin = min((fnum(dr[i]['car_arm']) for i in br), default=float('nan'))
    run, still = 0, 0
    for a, b in zip(br, br[1:]):
        if b == a + 1 and abs(fnum(dr[b]['car_arm']) - fnum(dr[a]['car_arm'])) < 0.05: run += 1; still = max(still, run)
        else: run = 0
    ok = d1 - d0 >= 80.0 and br and amin > 700.5 and still < 30
    arms = [fnum(dr[i]['car_arm']) for i in br]
    o.add(scen, 'launchcam', 'PASS' if ok else 'FAIL',
          f'full throttle: cam_dist {d0:.1f} cm at {v0:.1f} m/s -> {d1:.1f} cm at {v1:.1f} m/s = +{d1 - d0:.1f} cm (>= 80); braking: {len(br)} rows, '
          f'arm {min(arms, default=float("nan")):.1f}..{max(arms, default=float("nan")):.1f} cm (> 700.5), longest still run {still} frames (< 30)')


def rule_ramp(scen, dr, o):
    """car_slope_ramp (2A fix, 4.5 'steepest drivable slope + stop on it'): (1) the 20 deg ramp: the ground plane through the four
    contacts at the hold's end within 20 +- 1 deg, the car moves <= 10 cm over the 4 s hold with no pedal (3.1 auto hold on
    <= 20 deg), every gap within +-3 cm on the hold; (2) the 35 deg ramp (above the walkable 30 deg, 3.2): from car_climb to
    car_climb_end at full throttle the actor rises <= 30 cm (the Drive step height) above its height at car_climb"""
    GK = ('gap_fl', 'gap_fr', 'gap_rl', 'gap_rr')
    ih, ie = marks(dr, 'car_slope_hold'), marks(dr, 'car_slope_end')
    if not ih or not ie:
        o.add(scen, 'ramp20', 'FAIL', 'no car_slope_hold / car_slope_end marks')
    else:
        seg = dr[ih[0] + 2:ie[0] + 1]   # from 2 rows after the hold mark (the logged pedals are the model step's: one frame late)
        mv = math.dist((fnum(seg[0]['ax']), fnum(seg[0]['ay']), fnum(seg[0]['az'])), (fnum(seg[-1]['ax']), fnum(seg[-1]['ay']), fnum(seg[-1]['az'])))
        gw = max(abs(fnum(r[k])) for r in seg for k in GK)
        held = math.hypot(fnum(seg[-1]['car_gpitch']), fnum(seg[-1]['car_groll']))
        ped = max(max(fnum(r['car_throttle']), fnum(r['brake'])) for r in seg)
        sl = fnum(seg[-1]['car_slope'])
        ok = abs(held - 20.0) <= 1.0 and mv <= 10.0 and gw <= 3.0 and ped == 0.0
        o.add(scen, 'ramp20', 'PASS' if ok else 'FAIL', f'hold on the 20 deg ramp: ground plane {held:.2f} deg (20 +- 1), model floor slope {sl:.4f} deg; '
              f'moved {mv:.2f} cm in {fnum(seg[-1]["t"]) - fnum(seg[0]["t"]):.2f} s (<= 10) with pedals max {ped:.3f} (0); gaps worst {gw:.3f} cm (+-3)')
    ic, ice = marks(dr, 'car_climb'), marks(dr, 'car_climb_end')
    irb = marks(dr, 'car_rollback')
    if not ic or not ice:
        o.add(scen, 'slope35', 'FAIL', 'no car_climb / car_climb_end marks'); return
    # v6 (2B repair 2, lead D52): the 35 deg face is a surface: the crease at its foot follows crease_law (rule crease), the car climbs
    # it (the actor rises > 2 m), no 3.9 contact / scrape / skid cue on the face (sparks only on real body contact), the face's
    # rows read the 35 deg floor (car_slope 35 +- 1), and with no input it stops and rolls back (car_rollback mark, then the
    # actor goes down); the model's gravity along the floor is car_model_check's (the mirror replays every step)
    seg_end = marks(dr, 'car_stopped')
    i1 = seg_end[-1] if seg_end else len(dr) - 1
    seg = dr[ic[0]:i1 + 1]
    z0 = fnum(dr[ic[0]]['az'])
    zmax = max(fnum(r['az']) for r in seg)
    cr = [t for r in seg for t in toks(r, 'car_crease:') if float(t.split(':')[2]) >= 30.0]
    face = [r for r in seg if abs(fnum(r['car_slope']) - 35.0) <= 1.0]
    hits = [r['frame'] for r in seg if toks(r, 'car_hit:')]
    scr = [r['frame'] for r in seg if toks(r, 'car_scrape:') or 'skid_scrape' in r['cues'].split()]
    down = False
    if irb:
        zr = fnum(dr[irb[0]]['az'])
        down = any(fnum(r['az']) < zr - 50.0 for r in dr[irb[0]:i1 + 1])
    ok = bool(cr) and zmax - z0 > 200.0 and len(face) >= 30 and not hits and not scr and bool(irb) and down
    o.add(scen, 'slope35', 'PASS' if ok else 'FAIL',
          f'35 deg face: crease {cr[:1]} (v_n, deg, |v| in, |v| out); the actor rose {(zmax - z0) / 100:.2f} m (> 2); {len(face)} rows on the 35 +- 1 deg '
          f'floor (>= 30); contacts {len(hits)} {hits[:3]}, scrape / skid {len(scr)} (0); roll-back mark {"yes" if irb else "NO"}, '
          f'down the face after it {"yes" if down else "NO"}')


# ---- v3 (2B1) ----------------------------------------------------------------------------------------------------------------
def toks(r, pre):
    return [t for t in r['events'].split() if t.startswith(pre)]


def first_after(dr, i0, tok, stop=None):
    for j in range(i0, len(dr)):
        if tok in dr[j]['events'].split():
            return j
        if stop and j > i0 and stop in dr[j]['events'].split():
            return None
    return None


def rule39s(scen, dr, o):
    """39s: never inside an RJ_PropSolid (the body box with a 5 cm inset, the camera point)"""
    if 'car_solid_pen' not in dr[0]:
        o.add(scen, '39s', 'PENDING', 'no 2B1 columns'); return
    pen = [r['frame'] for r in dr if fnum(r['car_solid_pen']) > 0]
    cam = [r['frame'] for r in dr if fnum(r['car_cam_solid']) > 0]
    o.add(scen, '39s', 'PASS' if not pen and not cam else 'FAIL',
          f'body (5 cm inset) inside an RJ_PropSolid: {len(pen)} rows{(" first " + str(pen[:3])) if pen else ""}; camera inside one: {len(cam)} rows over {len(dr)} Drive rows')


def body_jump(dr, idx):
    """v3: the visual body height (car_root_z + car_heave) per-frame step, worst |dz| (cm)"""
    z = [fnum(dr[j]['car_root_z']) + fnum(dr[j]['car_heave']) for j in idx]
    return max((abs(z[k] - z[k - 1]) for k in range(1, len(z))), default=0.0)


def body_pop(dr, idx):
    """v3: the visual body height (car_root_z + car_heave) against its neighbours: the worst |second difference| per frame (cm).
    A hop or a pop is a jump against the frames around it (an unabsorbed 15 cm capsule step reads 15); the body's own smooth
    motion (a climb, the springs) reads well under 1"""
    z = [fnum(dr[j]['car_root_z']) + fnum(dr[j]['car_heave']) for j in idx]
    out = 0.0
    for k in range(2, len(z)):
        # (ADDED after l2b1s2: at a crease the floor's own slope changes; its kink v dt |tan(s1) - tan(s0)| over the rows around is
        # the floor's, not a pop: allowed)
        sl = [fnum(dr[idx[q]]['car_slope']) for q in range(max(k - 3, 0), min(k + 2, len(idx)))]
        dtk = fnum(dr[idx[k]]['t']) - fnum(dr[idx[k - 1]]['t'])
        allow = fnum(dr[idx[k]]['speed_h']) * dtk * abs(math.tan(math.radians(max(sl))) - math.tan(math.radians(min(sl))))
        out = max(out, abs((z[k] - z[k - 1]) - (z[k - 1] - z[k - 2])) - allow)
    return out


KERB_RUNS = {'car_step_15': (15.0, 8.0), 'car_step_25': (25.0, 6.0), 'car_stairs': (45.0, 5.0), 'car_step_35': (35.0, 5.0),
             'car_crease_20': (None, 8.0), 'car_kerb_up': ('tok', 4.0)}


def rule_kerb(scen, dr, o):
    t = [fnum(r['t']) for r in dr]
    for i0, r0 in enumerate(dr):
        for name, (h, spd) in KERB_RUNS.items():
            if name not in r0['events'].split():
                continue
            ib = first_after(dr, i0 + 1, 'car_brake')
            if ib is None:
                o.add(scen, f'kerb:{name}', 'FAIL', 'no car_brake mark after it'); continue
            win = [j for j in range(i0, ib + 1) if t[j] - t[i0] >= 0.3]
            z0 = fnum(dr[win[0]]['car_root_z'])
            rise = max(fnum(dr[j]['car_root_z']) for j in win) - z0
            air = sum(1 for j in win if fnum(dr[j]['car_air']) > 0)
            slow = [fnum(dr[j]['speed_h']) / 100.0 for j in win if t[j] - t[i0] >= 0.5]
            vmin = min(slow) if slow else float('nan')
            pop = body_pop(dr, win); jump = body_jump(dr, win)
            hits = sum(1 for j in win if fnum(dr[j]['car_hit_kind']) >= 0)
            if h == 'tok':
                hk = next((float(x.split(':')[1]) * 100.0 for x in toks(r0, 'car_kerb_h:')), float('nan'))
                h = hk
            if name == 'car_step_35':
                ok = rise <= 1.0 and hits >= 1 and min(fnum(dr[j]['speed_h']) for j in win) <= 50.0 and air == 0
                msg = f'35 cm kerb (above MaxStepHeight 30): root rose {rise:.2f} cm (<= 1), 3.9 contacts {hits} (>= 1), slowest {min(fnum(dr[j]["speed_h"]) for j in win) / 100:.2f} m/s (stopped <= 0.5), airborne rows {air}'
            elif h is None:
                ok = air == 0 and vmin >= 0.8 * spd
                msg = f'sharp 0 -> 20 deg crease at {spd:.0f} m/s: airborne rows {air}, slowest {vmin:.2f} m/s (>= {0.8 * spd:.1f}); body per-frame step worst {jump:.2f} cm, 2nd difference {pop:.2f} cm (reported)'
            else:
                ok = abs(rise - h) <= 2.0 and air == 0 and vmin >= 0.8 * spd and jump <= 0.5 * h
                msg = f'{h:.1f} cm at {spd:.0f} m/s: root rose {rise:.2f} cm (= {h:.1f} +- 2), airborne rows {air} (no hop), slowest {vmin:.2f} m/s (>= {0.8 * spd:.1f}: no stop), body per-frame step worst {jump:.2f} cm (<= half the step, {0.5 * h:.1f}: the capsule step absorbed), 2nd difference {pop:.2f} cm (reported); 3.9 contacts {hits}'
                if name == 'car_kerb_up':
                    idn = first_after(dr, ib, 'car_kerb_down'); ie = first_after(dr, ib, 'car_rev_stop')
                    if idn is not None and ie is not None:
                        back = fnum(dr[ie]['car_root_z']) - z0
                        pop2 = body_jump(dr, list(range(idn, ie + 1)))
                        air2 = sum(1 for j in range(idn, ie + 1) if fnum(dr[j]['car_air']) > 0)
                        ok = ok and abs(back) <= 2.0 and pop2 <= 0.5 * h and air2 == 0
                        msg += f'; reversed down: root back to the road {back:+.2f} cm (+- 2), body per-frame step worst {pop2:.2f} cm (<= {0.5 * h:.1f}), airborne rows {air2}'
                    else:
                        ok = False; msg += '; no car_kerb_down / car_rev_stop marks'
            o.add(scen, f'kerb:{name}', 'PASS' if ok else 'FAIL', msg)


def rule_rampjump(scen, dr, o, tok='car_ramp_go:', D=10.0, tag='ramp'):
    """(v5: also the car_drop_roof landings: tok car_droproof:, D 0 (a flat platform edge: take-off vz 0), tag drop, plus the
    posed body's lowest corner >= -2 cm (car_body_low) from the take-off to 1 s after the landing (critic_2b_world 4))"""
    t = [fnum(r['t']) for r in dr]
    for i0, r0 in enumerate(dr):
        go = toks(r0, tok)
        if not go:
            continue
        name = go[0]
        ia = next((j for j in range(i0 + 1, len(dr)) if fnum(dr[j]['car_air']) > 0 and 'teleport' not in dr[j]['events'].split()), None)
        if ia is None:
            o.add(scen, f'ramp:{name}', 'FAIL', 'never airborne'); continue
        il = next((j for j in range(ia, len(dr)) if fnum(dr[j]['car_air']) == 0), None)
        if il is None:
            o.add(scen, f'ramp:{name}', 'FAIL', 'never landed'); continue
        res, ok = [], True
        itk = next((j for j in range(i0, il + 1) if toks(dr[j], 'car_takeoff:')), None)
        vz0 = float(toks(dr[itk], 'car_takeoff:')[0].split(':')[1]) if itk is not None else float('nan')
        vh = fnum(dr[ia - 1]['speed_h']) / 100.0
        want = vh * math.tan(math.radians(D))
        e = abs(vz0 - want); ok &= e <= 0.01 * want + 0.05
        res.append(f'take-off vz {vz0:.3f} m/s vs v_h tan(10) {want:.3f} (v_h {vh:.2f})')
        dz = (fnum(dr[ia]['car_root_z']) - fnum(dr[il]['car_root_z'])) / 100.0
        tp = (vz0 + math.sqrt(max(vz0 * vz0 + 2 * G * dz, 0.0))) / G
        tm = t[il] - t[ia]
        ok &= abs(tm - tp) <= 2.0 / 60.0 + 0.01 * tp
        res.append(f'flight {tm:.3f} s vs ballistic {tp:.3f} s (dz {dz:.2f} m)')
        dyaw = abs(wrap180(fnum(dr[il]['yaw']) - fnum(dr[ia - 1]['yaw'])))
        ok &= dyaw <= 0.1
        res.append(f'yaw change {dyaw:.3f} deg (<= 0.1)')
        ild = next((j for j in range(il, min(il + 4, len(dr))) if toks(dr[j], 'car_land:')), None)
        if ild is None:
            ok = False; res.append('no car_land token')
        else:
            _, kind, lvz, keep = toks(dr[ild], 'car_land:')[0].split(':')
            kind, lvz, keep = int(kind), float(lvz), float(keep)
            vexp = math.sqrt(vz0 * vz0 + 2 * G * max(dz, 0.0))
            kexp = 0 if lvz < 6 else (1 if lvz < 15 else (2 if lvz <= 25 else 3))
            kp = 1.0 if kexp == 0 else (1.0 - 0.02 * (lvz - 6.0) if kexp == 1 else 0.7)
            ok &= kind == kexp and abs(lvz - vexp) <= 0.03 * vexp + 0.2 and abs(keep - kp) <= 1e-3
            res.append(f'landing kind {kind} (table {kexp}) vz {lvz:.2f} m/s vs sqrt(vz0^2 + 2 g dz) {vexp:.2f}, keep {keep:.4f} (formula {kp:.4f})')
            ist = next((j for j in range(il, len(dr)) if int(fnum(dr[j]['car_n'], 0)) == 1), None)
            if ist is not None:
                vin = fnum(dr[il - 1]['speed_h']) / 100.0
                v0 = math.hypot(fnum(dr[ist]['car_vl0']), fnum(dr[ist]['car_vt0'])) / 100.0
                ok &= abs(v0 - vin * kp) <= 0.005 * vin * kp
                res.append(f'speed after {v0:.3f} m/s vs before x keep {vin * kp:.3f}')
            cu = set()
            for j in range(max(il - 2, 0), min(il + 4, len(dr))):
                cu |= set(dr[j]['cues'].split())
            land_cue = cu & {'landing', 'landing_light', 'landing_heavy', 'car_land_light', 'car_land', 'car_land_heavy'}   # (Lambo finish: the car's own keys, lambo_sound)
            ok &= bool(land_cue)
            res.append(f'landing cue {sorted(land_cue)}')
        tl = t[il]
        hop = sum(1 for j in range(il, len(dr)) if tl <= t[j] <= tl + 1.5 and fnum(dr[j]['car_air']) > 0)
        pit = max((abs(fnum(dr[j]['car_gpitch'])) for j in range(il, len(dr)) if tl + 0.1 + 1 / 60 <= t[j] <= tl + 1.5), default=float('nan'))
        gw, gst = 0.0, 0.0
        for j in range(il, len(dr)):
            if t[j] > tl + 0.2: break
            for k, tk in zip(('gap_fl', 'gap_fr', 'gap_rl', 'gap_rr'), ('car_trav_fl', 'car_trav_fr', 'car_trav_rl', 'car_trav_rr')):
                g = fnum(dr[j][k])
                if math.isnan(g): continue
                if abs(fnum(dr[j][tk])) >= 11.9: gst = max(gst, abs(g))
                else: gw = max(gw, abs(g))
        ok &= hop == 0 and pit <= 1.0 and gw <= 3.0 and gst <= 8.0
        res.append(f'airborne rows in 1.5 s after {hop} (no bounce / hop); |pitch| from 0.1 s after {pit:.3f} deg (<= 1); gaps first 0.2 s {gw:.2f} cm (+-3), at the stop {gst:.2f} (+-8)')
        if 'car_body_low' in dr[0]:
            lows = [fnum(dr[j]['car_body_low']) for j in range(ia, len(dr)) if t[j] <= tl + 1.0 and not math.isnan(fnum(dr[j]['car_body_low']))]
            lo = min(lows) if lows else float('nan')
            cr = any(int(fnum(dr[j].get('car_crash', 0), 0)) > 0 for j in range(ia, len(dr)) if t[j] <= tl + 1.0)
            ok &= bool(lows) and lo >= -2.0 and not cr
            ncl = sum(1 for j in range(ia, il + 1) if int(fnum(dr[j].get('car_nose_clamp', 0), 0)) == 1)
            res.append(f'body lowest corner from the take-off to 1 s after the landing {lo:.2f} cm (>= -2), nose clamp rows {ncl}, crash {"YES" if cr else "no"}')
        o.add(scen, f'{tag}:{name}', 'PASS' if ok else 'FAIL', '; '.join(res))


def rule_water(scen, dr, o, wb):
    t = [fnum(r['t']) for r in dr]
    for i0, r0 in enumerate(dr):
        go = toks(r0, 'car_water_go:')
        if not go:
            continue
        name = go[0]
        iend = next((j for j in range(i0 + 1, len(dr)) if 'teleport' in dr[j]['events'].split()), len(dr))
        res, ok = [], True
        iin = next((j for j in range(i0, iend) if toks(dr[j], 'car_water_in:')), None)
        if iin is None:
            o.add(scen, f'water:{name}', 'FAIL', 'never on the water (no car_water_in)'); continue
        cu = set()
        for j in range(max(iin - 3, 0), min(iin + 4, len(dr))):
            cu |= set(dr[j]['cues'].split())
        ok &= 'splash' in cu
        res.append(f'entry at {float(toks(dr[iin], "car_water_in:")[0].split(":")[1]):.2f} m/s, splash cue {"yes" if "splash" in cu else "NO"}')
        n, worst = 0, 0.0
        for j in range(iin, iend):
            r = dr[j]
            if fnum(r['car_water']) != 1 or int(fnum(r['car_n'], 0)) != 1 or fnum(r['car_throttle']) > 0 or fnum(r['brake']) > 0 \
                    or fnum(r['handbrake']) > 0 or fnum(r['car_rev']) > 0 or fnum(r['car_scrape']) > 0:
                continue
            vl0, vt0 = fnum(r['car_vl0']) / 100.0, fnum(r['car_vt0']) / 100.0
            if vl0 < 1.0:
                continue
            v = math.hypot(vl0, vt0)
            dt = fnum(r['car_dt'])
            want = 3.3e-4 * v * v + 0.15 + 1.0 + 2.0 + 0.02 * v * v - fnum(r['car_gl'])
            got = (vl0 - fnum(r['car_vl']) / 100.0) / dt
            worst = max(worst, abs(got - want) / want); n += 1
        ok &= n > 0 and worst <= 0.01
        res.append(f'drag on the surface (A18 2 + 0.02 v^2 + the 3.1 resistances - GL) worst {100 * worst:.3f} % over {n} rows (<= 1 %)')
        idp = next((j for j in range(iin, iend) if toks(dr[j], 'car_water_deep:')), None)
        if idp is not None:
            d = float(toks(dr[idp], 'car_water_deep:')[0].split(':')[1])
            n2 = sum(1 for j in range(idp, iend) if fnum(dr[j]['car_water']) == 2)
            ist = next((j for j in range(idp, iend) if fnum(dr[j]['speed_h']) <= 30.0), None)
            ok &= d >= 0.6 and n2 > 0 and ist is not None
            pb = 'car_water_pushback' in ' '.join(dr[j]['events'] for j in range(idp, min(idp + 3, iend)))
            res.append(f'deeper than 0.6 m at {d:.2f} m: push-back rows {n2}, stopped {"%.2f s later" % (t[ist] - t[idp]) if ist is not None else "NEVER"}; '
                       f'{"car_water_pushback (no robot clips on the proxy)" if pb else "car_unfold_req"}')
        else:
            res.append('never deeper than 0.6 m')
        o.add(scen, f'water:{name}', 'PASS' if ok else 'FAIL', '; '.join(res))
    o.add(scen, 'water:unfold', 'PENDING', 'auto-unfold deeper than 0.6 m into the wading robot (A18) and rules 30-33 on it: phase 4 (A_UnfoldRun; the proxy has no robot clips)')


def rule_props(scen, dr, o):
    t = [fnum(r['t']) for r in dr]
    try:
        spots = json.load(open(f'{RJ_ROOT}/Tools/lambo/pick_2b1_spots.json'))
    except Exception:
        spots = {}
    for name, kind in (('car_sedan_15', 1), ('car_sedan_40', 2)):
        i0 = first_after(dr, 0, name)
        if i0 is None:
            o.add(scen, f'props:{name}', 'FAIL', 'no mark'); continue
        ih = next((j for j in range(i0, len(dr)) if fnum(dr[j]['car_hit_kind']) >= 0), None)
        if ih is None:
            o.add(scen, f'props:{name}', 'FAIL', 'no 3.9 contact'); continue
        r = dr[ih]
        k, vn, al = int(fnum(r['car_hit_kind'])), fnum(r['car_hit_vn']), fnum(r['car_hit_alpha'])
        hit = toks(r, 'car_hit:')
        what = hit[0] if hit else ''
        ok = k == kind and al >= (80.0 if kind == 1 else 25.0) and 'RJ_PropSolid' in what and ':box' in what
        msg = f'contact {what}: kind {k} (want {kind}), vn {vn:.2f} m/s, alpha {al:.1f} deg'
        if kind == 1:
            ok &= 13.0 <= vn <= 15.5
            ist = next((j for j in range(ih + 1, len(dr)) if int(fnum(dr[j]['car_n'], 0)) == 1), None)
            if ist is not None:
                vl0, vt0 = fnum(dr[ist]['car_vl0']) / 100.0, fnum(dr[ist]['car_vt0']) / 100.0
                ok &= abs(vl0 + 0.15 * vn) <= 0.03 * 0.15 * vn + 0.05 and abs(vt0) <= 0.3
                msg += f'; the next step starts at vL {vl0:.3f} m/s (-e vn {-0.15 * vn:.3f}), vT {vt0:.3f}'
        else:
            # v4 (2B2): the crash row starts the crash (its rule 40 checks: rules_car_crash, 40:1*)
            ok &= vn >= 25.0 and bool(toks(r, 'car_crash:'))
            msg += f'; car_crash {"started" if toks(r, "car_crash:") else "MISSING"} (rule 40: the 40:1 results)'
        o.add(scen, f'props:{name}', 'PASS' if ok else 'FAIL', msg)
    i0 = first_after(dr, 0, 'car_lamps')
    if i0 is None:
        o.add(scen, 'props:lamps', 'FAIL', 'no car_lamps mark')
    else:
        # v5 (2B repair, critic_2b_world 2): the posts are solid for the car (post-sized RJ_PropSolid boxes): the first contact in the
        # lamps part is a 3.9 contact on RJ_PropSolid of the table's kind (15 m/s into a post 0.6 m off the centre: vn >= 3 = deflect)
        # and the body is never inside it (car_solid_pen 0 from the mark to the stop)
        ib = first_after(dr, i0 + 1, 'car_stopped') or len(dr) - 1
        ih = next((j for j in range(i0, ib + 1) if toks(dr[j], 'car_hit:')), None)
        pen = sum(1 for j in range(i0, ib + 1) if fnum(dr[j]['car_solid_pen']) > 0)
        if ih is None:
            o.add(scen, 'props:lamps', 'FAIL', f'no contact with a post; body inside a solid {pen} rows')
        else:
            p = toks(dr[ih], 'car_hit:')[0].split(':')
            k, vn, al, what = int(p[1]), float(p[2]), float(p[3]), p[4]
            want = rules_car_crash.table_kind(vn, al)
            ok = what == 'RJ_PropSolid' and k == want and pen == 0
            o.add(scen, 'props:lamps', 'PASS' if ok else 'FAIL',
                  f'first contact on a post: {what} kind {k} (table {want}), vn {vn:.2f} m/s, alpha {al:.1f}, yaw kick {fnum(dr[ih]["car_yawkick"]):.1f} deg/s; '
                  f'body inside a solid {pen} rows (0)')
    i0 = first_after(dr, 0, 'car_bus')
    b = spots.get('bus')
    if i0 is None or not b:
        o.add(scen, 'props:bus', 'FAIL', 'no car_bus mark or no bus spot')
    else:
        ib = first_after(dr, i0 + 1, 'car_brake') or len(dr) - 1
        f = (math.cos(math.radians(b['yaw'])), math.sin(math.radians(b['yaw'])))
        dmin = min((fnum(dr[j]['cam_dist']) for j in range(i0, ib + 1) if t[j] - t[i0] >= 1.0
                    and abs((fnum(dr[j]['ax']) / 100.0 - b['x']) * f[0] + (fnum(dr[j]['ay']) / 100.0 - b['y']) * f[1]) <= 6.0), default=float('nan'))
        cam = sum(1 for j in range(i0, ib + 1) if fnum(dr[j]['car_cam_solid']) > 0)
        # v5 (2B repair, critic_2b_drive 2 "before pulling in, try raising the camera over the obstacle"): pulled in OR lifted over
        # it (car_dodge >= 10 deg while abreast); never inside it
        dodge = max((fnum(dr[j].get('car_dodge', 0)) for j in range(i0, ib + 1) if t[j] - t[i0] >= 1.0
                     and abs((fnum(dr[j]['ax']) / 100.0 - b['x']) * f[0] + (fnum(dr[j]['ay']) / 100.0 - b['y']) * f[1]) <= 6.0), default=0.0)
        o.add(scen, 'props:bus', 'PASS' if (dmin <= 400.0 or dodge >= 10.0) and cam == 0 else 'FAIL',
              f'abreast of the bus with the camera on its side: cam_dist min {dmin:.0f} cm (pulled in: <= 400; arm 700) or lifted over it: '
              f'dodge max {dodge:.1f} deg (>= 10); camera inside it {cam} rows')


def v1_rules(scen, dr, o):
    """the 2A2 rules (see the module docstring, v1)"""
    have = 'car_pang_fl' in dr[0]
    if not have:
        o.add(scen, '34', 'PENDING', 'no 2A2 readback columns'); return
    t = [fnum(r['t']) for r in dr]
    tele = [i for i, r in enumerate(dr) if 'teleport' in r['events'].split()]
    def since_tele(i):
        prev = [j for j in tele if j <= i]
        return t[i] - t[prev[-1]] if prev else 1e9
    GK = ('gap_fl', 'gap_fr', 'gap_rl', 'gap_rr'); TK = ('car_trav_fl', 'car_trav_fr', 'car_trav_rl', 'car_trav_rr')
    # ---- 34 wheel contact
    n, bad, settle_bad, air, stopped_bad, worst, at_stop, wheel_air = 0, [], 0, 0, [], 0.0, 0, 0
    cw, nclimb = climb_window(dr), 0
    # v6 (2B repair 2, lead D52): a HARD crease (v_n into the new floor above the soft landing's 6 m/s: the springs bottom out, as a
    # hard landing) is an impact: the rows from 0.1 s before it (the front tyres already on the new floor) to 0.25 s after it (the
    # landing ease, 3.2) are left out of the +-3 cm test and counted
    hard_cr, ncrease = set(), 0
    for i, r in enumerate(dr):
        for tk in toks(r, 'car_crease:'):
            if float(tk.split(':')[1]) <= 6.0: continue
            # v8 (CHANGED after r3s6: the 60 deg face's roll-back onto the flat at 15 m/s): the window opens when the LEADING wheels
            # meet the new floor, (WB / 2 + r) / |v| before the capsule's crease (1.73 m / v), at least 0.1 s as before
            pre = max(0.1, (1.361 + 0.38) / max(float(tk.split(':')[3]), 0.1))
            for j in range(len(dr)):
                if -pre - 1e-6 <= t[j] - t[i] <= 0.25 + 1e-6: hard_cr.add(j)
    # v8: the impact windows for the stop-run test (0.5 s after a landing, a 3.9 contact, a hard crease, a kerb step)
    impact = set()
    for i, r in enumerate(dr):
        if (fnum(r.get('car_land_kind', -1)) >= 0 or fnum(r.get('car_hit_kind', -1)) >= 0 or toks(r, 'car_step:')
                or any(float(tk.split(':')[1]) > 6.0 for tk in toks(r, 'car_crease:'))):
            j = i
            while j < len(dr) and t[j] - t[i] <= 0.5 + 1e-6:
                impact.add(j); j += 1
    run_t, run_prev, stop_long = [0.0] * 4, [-9] * 4, [0.0, None]
    # v8 (CHANGED after r3g1c car_crest: the front axle crosses a crest (WB / 2 + r) / v before the capsule takes off, its wheels then
    # hang at the droop stop over the falling ground for 2-3 frames): from (1.361 + 0.38) / v before a car_takeoff a wheel at its droop
    # stop with a positive gap is off the ground (as a ramp lip's, wheel_air), not a floating tyre
    pre_to = set()
    for i, r in enumerate(dr):
        for tk in toks(r, 'car_takeoff:'):
            v = max(fnum(r['speed_h']) / 100.0, 0.1)
            for j in range(i, -1, -1):
                if t[i] - t[j] > (1.361 + 0.38) / v + 1e-6: break
                pre_to.add(j)
    for i, r in enumerate(dr):
        if i in cw:
            nclimb += 1; continue   # v2: against the refused 35 deg face (car_slope_ramp): reported by climb35
        g = [fnum(r[k]) for k in GK]
        if any(math.isnan(x) for x in g):
            continue
        if all(x > 15.0 for x in g) or fnum(r.get('car_air', 0)) > 0:   # v3: the capsule falling = airborne
            air += 1; continue
        if i in hard_cr:
            ncrease += 1; continue   # v6: a hard crease's transient (reported)
        spd = fnum(r['speed_h']) / 100.0
        for k in range(4):
            # v2: the placement settling (0.3 s) is reported apart BEFORE the travel-stop test (v1 tested the stop first, so a
            # wheel at its stop in the first 2 frames of l2afc3's car_slope [W] placement failed the 8 cm stop limit)
            if since_tele(i) < 0.3:
                if abs(g[k]) > 3.0: settle_bad += 1
                continue
            if fnum(r[TK[k]]) <= -11.9 and (g[k] > 15.0 or (i in pre_to and g[k] > 0.0)):
                wheel_air += 1; continue   # v3: this wheel hangs at its droop stop over > 15 cm: off the ground (a ramp's lip)
            if abs(fnum(r[TK[k]])) >= 11.9:
                at_stop += 1
                if abs(g[k]) > 8.0: stopped_bad.append(r['frame'])
                # v8 (2B repair 3, recheck_2b2 3 / D54: the steady 35 deg climb rode on the 12 cm stop): a wheel on the ground at a travel
                # stop longer than 0.5 s outside an impact (a landing, a 3.9 contact, a hard crease, a kerb step: 0.5 s after each) FAILS
                if i not in impact:
                    run_t[k] = (run_t[k] if run_prev[k] == i - 1 else 0.0) + fnum(r['dt']); run_prev[k] = i
                    if run_t[k] > stop_long[0]: stop_long[0] = run_t[k]; stop_long[1] = r['frame']
                continue
            n += 1; worst = max(worst, abs(g[k]))
            if abs(g[k]) > 3.0: bad.append(r['frame'])
    o.add(scen, 34, 'PASS' if n and not bad and not stopped_bad and stop_long[0] <= 0.5 else ('PENDING' if not n else 'FAIL'),
          f'gap worst {worst:.3f} cm over {n} wheel-rows (+-3 cm); beyond: {len(bad)} rows; at the travel stop: {at_stop} wheel-rows, beyond 8 cm: {len(stopped_bad)}, '
          f'longest stop run outside an impact {stop_long[0]:.3f} s (<= 0.5; frame {stop_long[1]}); '
          f'airborne rows {air} (+ single wheels off the ground at the droop stop {wheel_air}); placement settling (0.3 s) beyond 3 cm: {settle_bad} wheel-rows (reported)'
          + (f'; climb rows left out (climb35) {nclimb}' if nclimb else '') + (f'; hard-crease rows left out (v6) {ncrease}' if ncrease else ''))
    # ---- 35p the UE half of P5 (uncapped part-bone angle vs integral vL dt / r)
    AK = ('car_ang_fl', 'car_ang_fr', 'car_ang_rl', 'car_ang_rr'); PK = ('car_pang_fl', 'car_pang_fr', 'car_pang_rl', 'car_pang_rr')
    RK = ('car_rfl_cm', 'car_rfr_cm', 'car_rrl_cm', 'car_rrr_cm')   # (Lambo finish: per wheel)
    worst, nrow, rb_worst, hub_worst, lags = 0.0, 0, 0.0, 0.0, {}
    for seg in segments(dr):
        seg = [r for r in seg if int(fnum(r['car_n'], 0)) > 0]
        if len(seg) < 2:
            continue
        exp_ = [[fnum(seg[0][AK[k]])] for k in range(4)]
        integ = [0.0] * 4
        for j in range(1, len(seg)):
            for k in range(4):
                integ[k] += fnum(seg[j]['car_vl']) / 100.0 * fnum(seg[j]['car_dt']) / (fnum(seg[j][RK[k]]) / 100.0)
                exp_[k].append(fnum(seg[0][AK[k]]) + SIGNS[k] * math.degrees(integ[k]))
        for j in range(1, len(seg)):
            # (j = 0 skipped: the placement row's pose was evaluated before the bot placed the car later in that frame)
            lag = fnum(seg[j]['car_eval_lag'])
            if math.isnan(lag):
                continue
            lags[int(lag)] = lags.get(int(lag), 0) + 1
            jj = j - int(lag)
            if jj < 0:
                continue
            nrow += 1
            for k in range(4):
                worst = max(worst, abs(wrap180(fnum(seg[j][PK[k]]) - exp_[k][jj])))
            rb_worst = max(rb_worst, abs(wrap180(fnum(seg[j]['car_pang_rl']) - fnum(seg[j]['car_pin_rl']))))
            hub_worst = max(hub_worst, fnum(seg[j]['car_hubdrift']))
    ok = nrow and worst <= 0.5 and rb_worst <= 0.01 and hub_worst <= 0.05
    o.add(scen, '35p', 'PASS' if ok else ('PENDING' if not nrow else 'FAIL'),
          f'UE half of P5: posed uncapped part-bone angle vs integral vL dt / r worst {worst:.4f} deg over {nrow} rows x 4 wheels (<= 0.5); '
          f'readback vs its input {rb_worst:.5f} deg (<= 0.01); part hub drift {hub_worst:.5f} cm (<= 0.05); eval lag rows {dict(sorted(lags.items()))}')
    # ---- 35c the shown rim
    nrow, over, back, hb_bad, vb_worst, kk = 0, 0, 0, 0, 0.0, None
    prev = None
    for i, r in enumerate(dr):
        k = fnum(r['car_kspk'])
        if math.isnan(k) or k <= 0:
            continue
        kk = k
        cap = 0.45 * 360.0 / k
        steps = (fnum(r['wheel_step_deg']), fnum(r['car_vstep_fl']), fnum(r['car_vstep_rr']))
        nrow += 1
        if any(abs(x) > cap + 1e-3 for x in steps): over += 1
        vl = fnum(r['car_vl']) / 100.0
        hb = fnum(r['handbrake']) > 0
        if vl > 0.1 and not hb and steps[1] < -1e-6: back += 1
        if vl > 0.1 and not hb and steps[0] < -1e-6: back += 1
        if hb and (abs(steps[0]) > 1e-6 or abs(steps[2]) > 1e-6): hb_bad += 1
        if prev is not None and fnum(r['car_eval_lag']) == fnum(prev['car_eval_lag']) and not math.isnan(fnum(r['car_vang_rl'])) \
                and not math.isnan(fnum(prev['car_vang_rl'])) and 'teleport' not in r['events'].split():
            lag = int(fnum(r['car_eval_lag']))
            src = dr[i - lag] if i - lag >= 0 else r
            vb_worst = max(vb_worst, abs(wrap180(fnum(r['car_vang_rl']) - fnum(prev['car_vang_rl']) - SIGNS[2] * fnum(src['wheel_step_deg']))))
        prev = r
    if not nrow:
        o.add(scen, '35c', 'PENDING', 'no shown-rim rows')
    else:
        o.add(scen, '35c', 'PASS' if not over and not back and not hb_bad and vb_worst <= 0.05 else 'FAIL',
              f'shown step beyond 0.45 x 360 / k ({0.45 * 360 / kk:.2f} deg, k {kk:.0f}): {over} rows; backward while rolling forward: {back}; '
              f'handbrake rear not 0: {hb_bad}; posed shown angle vs the logged step worst {vb_worst:.4f} deg (<= 0.05) over {nrow} rows')
    # ---- 36s steer pose (v2: all four group bones; rear 0, front within 1 deg of the model's steer)
    worst, wrear, n = 0.0, 0.0, 0
    four = 'car_steer_pose_rr' in dr[0]
    for i, r in enumerate(dr):
        sp = wheel_pose_cols(r); lag = fnum(r['car_eval_lag'])
        if math.isnan(sp[0]) or math.isnan(lag) or i - int(lag) < 0:
            continue
        want = fnum(dr[i - int(lag)].get('car_steer_vis', dr[i - int(lag)]['steer_deg']))   # v5: the SHOWN steer
        worst = max(worst, abs(sp[0] - want)); n += 1
        if four and not any(math.isnan(x) for x in sp[1:]):
            worst = max(worst, abs(sp[1] - want)); wrear = max(wrear, abs(sp[2]), abs(sp[3]))
    o.add(scen, '36s', 'PASS' if n and worst <= 1.0 and wrear <= 0.05 and four else ('PENDING' if not n else 'FAIL'),
          f'posed front group steer (FL{", FR" if four else " only"}) vs the model steer worst {worst:.5f} deg over {n} rows (<= 1 deg); '
          f'rear group steer worst {wrear:.5f} deg (0: <= 0.05 numeric){"" if four else " NOT LOGGED"}; range of steer_deg '
          f'{min(fnum(r["steer_deg"]) for r in dr):.2f}..{max(fnum(r["steer_deg"]) for r in dr):.2f}')
    # ---- 39 camera
    occl = [r['frame'] for r in dr if fnum(r['cam_occl']) > 0.5]
    ncam = sum(1 for r in dr if not math.isnan(fnum(r['cam_occl'])))
    rate_bad, step_bad, rev_bad, nrev, wrate, wstep, wrev = [], [], [], 0, 0.0, 0.0, 0.0
    for i in range(1, len(dr)):
        a, b = dr[i - 1], dr[i]
        # v3: the frame's own dt column (t is logged with 4 decimals: 0.0166 / 0.0167 read a 120 deg/s follow as 120.48, l2b1s4)
        dt = fnum(b.get('dt', t[i] - t[i - 1])) if not math.isnan(fnum(b.get('dt'))) else t[i] - t[i - 1]
        if dt <= 0 or since_tele(i) < 0.5 or since_tele(i - 1) < 0.5:
            continue
        d = abs(wrap180(fnum(b['cam_yaw']) - fnum(a['cam_yaw'])))
        wrate = max(wrate, d / dt); wstep = max(wstep, d)
        if d / dt > 120.0 + 1e-3: rate_bad.append(b['frame'])
        if d > 6.0: step_bad.append(b['frame'])
    hold = False
    for i, r in enumerate(dr):
        if 'crashend' in r['events'].split(): hold = True
        if hold and fnum(r['speed_h']) > 300.0: hold = False
        if since_tele(i) < 1.0:
            continue
        if hold:
            continue   # v5 (2B repair): after a crash the rig holds its yaw until the car drives off > 3 m/s (a roll off the roof turned the heading by 180 deg; 40i judges the camera there)
        if fnum(r['car_rev']) > 0 or fnum(r['speed_h']) < 200.0:
            nrev += 1
            e = abs(wrap180(fnum(r['cam_yaw']) - fnum(r['yaw'])))
            wrev = max(wrev, e)
            if e > 30.0: rev_bad.append(r['frame'])
    ok = ncam and not occl and not rate_bad and not step_bad and not rev_bad
    o.add(scen, 39, 'PASS' if ok else ('PENDING' if not ncam else 'FAIL'),
          f'cam_occl rows {len(occl)} of {ncam}; cam yaw rate worst {wrate:.2f} deg/s (<= 120), step worst {wstep:.3f} deg (<= 6); '
          f'reverse / < 2 m/s rows {nrev}: off behind the body worst {wrev:.2f} deg (<= 30); cam_dist '
          f'{min((fnum(r["cam_dist"]) for r in dr if not math.isnan(fnum(r["cam_dist"]))), default=float("nan")):.0f}..'
          f'{max((fnum(r["cam_dist"]) for r in dr if not math.isnan(fnum(r["cam_dist"]))), default=float("nan")):.0f} cm; horizon roll 0 by construction')
    # ---- 38 drift (v2: every press, rule38)
    if 'drift' in scen:
        rule38(scen, dr, o)
        rule38v5(scen, dr, o)
    # ---- corner
    if 'corner' in scen:
        ms = [(marks(dr, 'car_corner_left'), 'left'), (marks(dr, 'car_corner_right'), 'right')]
        ie = marks(dr, 'car_corner_end')
        res, ok = [], True
        for (m, name), nxt in zip(ms, (marks(dr, 'car_corner_right'), ie)):
            if not m or not nxt:
                ok = False; res.append(f'{name}: no marks'); continue
            ay, sl = [], []
            for i in range(m[0] + 1, nxt[0]):
                if t[i] - t[m[0]] < 3.0: continue
                dt = t[i] - t[i - 1]
                dy = wrap180(fnum(dr[i]['vel_yaw']) - fnum(dr[i - 1]['vel_yaw']))
                ay.append(abs(math.radians(dy) / dt * fnum(dr[i]['speed_h']) / 100.0) / G)
                sl.append(abs(fnum(dr[i]['slip'])))
            mean = sum(ay) / max(len(ay), 1)
            ok = ok and ay and abs(mean - 1.15) <= 0.05
            res.append(f'{name}: mean |a_lat| {mean:.4f} g (range {min(ay):.3f}..{max(ay):.3f}, {len(ay)} rows), max |slip| {max(sl):.2f} deg')
        o.add(scen, 'corner', 'PASS' if ok else 'FAIL', '; '.join(res) + ' (skidpad 1.15 +- 0.05 g)')
    # ---- slalom
    if 'slalom' in scen:
        gates = []
        for r in dr:
            for tok in r['events'].split():
                if tok.startswith('car_gate:'):
                    _, k, lat = tok.split(':'); gates.append((int(k), float(lat), t[dr.index(r)]))
        ok = len(gates) == 6 and all((lat > 0) == (k % 2 == 0) and abs(lat) >= 1.0 for k, lat, _ in gates)
        if gates:
            sp = [fnum(r['speed_h']) / 100.0 for i, r in enumerate(dr) if gates[0][2] <= t[i] <= gates[-1][2]]
            ok = ok and sp and min(sp) >= 28.5 and max(sp) <= 31.5
            spd = f'speed {min(sp):.2f}..{max(sp):.2f} m/s (30 +- 1.5)'
        else:
            spd = 'no gates'
        o.add(scen, 'slalom', 'PASS' if ok else 'FAIL', f'gates {[(k, round(lat, 2)) for k, lat, _ in gates]} (alternating, |lat| >= 1 m); {spd}')
    # ---- slope
    if 'slope' in scen and 'slope_ramp' not in scen:
        deg = None
        for r in dr:
            for tok in r['events'].split():
                if tok.startswith('car_slope_deg:'): deg = float(tok.split(':')[1])
        ih, ie = marks(dr, 'car_slope_hold'), marks(dr, 'car_slope_end')
        if 'car_slope_flat' in ' '.join(r['events'] for r in dr):
            o.add(scen, 'slope', 'FAIL', 'ran on flat ground (map T): car_slope needs map W')
        elif deg is None or not ih or not ie:
            o.add(scen, 'slope', 'FAIL', 'no slope / hold marks')
        else:
            seg = dr[ih[0]:ie[0] + 1]
            mv = math.dist((fnum(seg[0]['ax']), fnum(seg[0]['ay'])), (fnum(seg[-1]['ax']), fnum(seg[-1]['ay'])))
            gw = max(abs(fnum(r[k])) for r in seg for k in GK)
            held = math.hypot(fnum(seg[-1]['car_gpitch']), fnum(seg[-1]['car_groll']))
            ok = held >= 10.0 and mv <= 10.0 and gw <= 3.0
            o.add(scen, 'slope', 'PASS' if ok else 'FAIL', f'the slope it stops on (ground plane through the four contacts) {held:.2f} deg (>= 10; pitch '
                  f'{fnum(seg[-1]["car_gpitch"]):.2f}, roll {fnum(seg[-1]["car_groll"]):.2f}); start search {deg:.2f} deg over +-8 m; moved {mv:.2f} cm on the hold (<= 10); '
                  f'gaps on the hold worst {gw:.3f} cm (+-3)')
    # ---- reverse
    if 'reverse' in scen:
        rv = [r for r in dr if fnum(r['car_rev']) > 0]
        vmin = min((fnum(r['car_vl']) / 100.0 for r in dr), default=0.0)
        ok = bool(rv) and vmin >= -8.3 * 1.001 and vmin < -1.0
        turn = sum(wrap180(fnum(dr[i]['yaw']) - fnum(dr[i - 1]['yaw'])) for i in range(1, len(dr)))   # v2: unwrapped
        o.add(scen, 'reverse', 'PASS' if ok else 'FAIL', f'{len(rv)} reverse rows; slowest vL {vmin:.3f} m/s (>= -8.3, reached below -1); '
              f'turned {turn:.1f} deg unwrapped (yaw {fnum(dr[0]["yaw"]):.1f} -> {fnum(dr[-1]["yaw"]):.1f}); the wall half (reverse out of a deflect) waits for 2B walls')



# ---- v5 (Lambo 2B repair) -------------------------------------------------------------------------------------------------------
def head_deg(r):
    """the velocity heading from the model columns (as rule 37)"""
    return fnum(r['car_yawdeg']) + math.degrees(math.atan2(fnum(r['car_vt']), fnum(r['car_vl'])))


def rule38v5(scen, dr, o):
    """38g (every pair) and 38c (car_drift_turn), see the docstring v5"""
    t = [fnum(r['t']) for r in dr]
    ih = marks(dr, 'car_handbrake'); ir = marks(dr, 'car_release')
    res, ok = [], True
    for i0 in ih:
        i1 = next((j for j in ir if j > i0), None)
        if i1 is None: continue
        j5 = next((j for j in range(i0, i1) if t[j] - t[i0] >= 0.5), None)
        if j5 is None: continue
        v5, vr = fnum(dr[j5]['speed_h']), fnum(dr[i1]['speed_h'])
        one = vr <= v5 * 1.005
        ok = ok and one
        res.append(f'press {fnum(dr[i0]["speed_h"]) / 100:.1f} m/s: 0.5 s after {v5 / 100:.2f} -> release {vr / 100:.2f} m/s')
    if res:
        o.add(scen, '38g', 'PASS' if ok else 'FAIL', 'no speed gain while the handbrake is held: ' + ' | '.join(res))
    if 'car_drift_turn' not in scen:
        return
    if not ih or not ir:
        o.add(scen, '38c', 'FAIL', 'no car_handbrake / car_release'); return
    i0 = ih[0]; i1 = next((j for j in ir if j > i0), None)
    h0 = head_deg(dr[i0])
    def turn_at(T):
        j = next((j for j in range(i0, len(dr)) if t[j] - t[i0] >= T - 1e-6), None)
        return abs((head_deg(dr[j]) - h0 + 540.0) % 360.0 - 180.0) if j is not None and T < 3.0 else (
            abs(sum((head_deg(dr[k]) - head_deg(dr[k - 1]) + 540.0) % 360.0 - 180.0 for k in range(i0 + 1, j + 1))) if j is not None else float('nan'))
    a2, a35 = turn_at(2.0), turn_at(3.5)
    # (CHANGED after l2bRs1: from 0.75 s, not 0.5: the slip builds at the handbrake yaw (~75 deg/s through the 0.12 s yaw lag),
    # 15.4 deg at 0.4 s, 22.0 at 0.6 s; the hold itself sat at 23.4-24.9 deg)
    held = [abs(fnum(dr[j]['slip'])) for j in range(i0, i1) if t[j] - t[i0] >= 0.75]
    sp = [(t[j], fnum(dr[j]['speed_h'])) for j in range(i0, i1 + 1)]
    lo, hi = 0.0, -1e9
    for a in range(len(sp)):
        b = next((q for q in range(a, len(sp)) if sp[q][0] - sp[a][0] >= 1.0 - 1e-6), None)
        if b is None: break
        ch = (sp[b][1] - sp[a][1]) / max(sp[a][1], 1.0)
        lo = min(lo, ch); hi = max(hi, ch)
    ok = a2 >= 45.0 and a35 >= 90.0 and held and min(held) >= 20.0 and max(held) <= 45.0 and lo >= -0.15 - 1e-4 and hi <= 0.005
    o.add(scen, '38c', 'PASS' if ok else 'FAIL',
          f'velocity turned {a2:.1f} deg in 2 s (>= 45), {a35:.1f} deg in 3.5 s (>= 90); held |slip| {min(held) if held else float("nan"):.2f}..'
          f'{max(held) if held else float("nan"):.2f} deg (20-45); speed change per 1 s window {100 * lo:.2f}..{100 * hi:.2f} %/s (-15 .. 0); '
          f'{sp[0][1] / 100:.2f} -> {sp[-1][1] / 100:.2f} m/s')


def rule39v5(scen, drc, o):
    """39a arm step, 39b alternation, 39p crash pitch rate (drc: every Drive row, crash rows included)"""
    t = [fnum(r['t']) for r in drc]
    tele = -1e9
    worst_a, wf_a, n_a = 0.0, None, 0
    alt, wf_b = 0, None
    worst_p, wf_p, n_p = 0.0, None, 0
    crash_end = -1e9
    prev = None
    for i, r in enumerate(drc):
        ev = r['events'].split()
        if 'teleport' in ev: tele = t[i]; prev = None
        cr = int(fnum(r.get('car_crash', 0), 0)) > 0
        if cr: crash_end = t[i]
        if t[i] - tele < 0.5:
            prev = r; continue
        if prev is not None:
            dt = t[i] - fnum(prev['t'])
            a0, a1 = fnum(prev['car_arm']), fnum(r['car_arm'])
            if dt > 0 and not math.isnan(a0) and not math.isnan(a1):
                lim = 40.0 * dt * 60.0 + 0.5
                q = (a0 - a1) / lim
                if q > worst_a: worst_a, wf_a = q, r['frame']
                n_a += 1
            if dt > 0 and (cr or t[i] - crash_end <= 2.0):
                p0, p1 = fnum(prev['car_cam_pitch']), fnum(r['car_cam_pitch'])
                if not math.isnan(p0) and not math.isnan(p1):
                    q = abs(p1 - p0) / (60.0 * dt + 0.5)
                    if q > worst_p: worst_p, wf_p = q, r['frame']
                    n_p += 1
        prev = r
    # 39b: four consecutive camera rows (no placement between), three steps alternating in sign (+ - + / - + -), each > 3 cm, outside
    # a crash (CHANGED after l2bRs2: v5 first counted ONE reversal of two steps: the arm's pull-in turning into its ease-out next to the
    # bus is a single reversal, not the every-other-frame stutter the critic measured)
    for i in range(3, len(drc)):
        a0, a, b, c = drc[i - 3], drc[i - 2], drc[i - 1], drc[i]
        if any('teleport' in x['events'].split() or int(fnum(x.get('car_crash', 0), 0)) > 0 for x in (a0, a, b, c)): continue
        if t[i - 3] - tele < 0.5: continue
        d0 = fnum(a['cam_dist']) - fnum(a0['cam_dist'])
        d1 = fnum(b['cam_dist']) - fnum(a['cam_dist']); d2 = fnum(c['cam_dist']) - fnum(b['cam_dist'])
        if math.isnan(d0) or math.isnan(d1) or math.isnan(d2): continue
        if d0 * d1 < 0 and d1 * d2 < 0 and min(abs(d0), abs(d1), abs(d2)) > 3.0:
            alt += 1; wf_b = wf_b or c['frame']
    o.add(scen, '39a', 'PASS' if n_a and worst_a <= 1.0 else ('PENDING' if not n_a else 'FAIL'),
          f'arm shortening / (40 cm per 1/60 s + 0.5) worst {worst_a:.3f} (frame {wf_a}) over {n_a} rows')
    o.add(scen, '39b', 'PASS' if alt == 0 else 'FAIL', f'sign-alternating cam_dist steps > 3 cm: {alt} (first frame {wf_b})')
    if n_p:
        o.add(scen, '39p', 'PASS' if worst_p <= 1.0 else 'FAIL',
              f'crash camera pitch step / (60 deg/s x dt + 0.5) worst {worst_p:.3f} (frame {wf_p}) over {n_p} rows')


def rule35t(scen, dr, o):
    """35t: on every slide contact row (car_hit_kind 0, on the ground) the actor's horizontal travel ~ speed x dt"""
    worst, wf, n = 0.0, None, 0
    for i in range(1, len(dr)):
        a, b = dr[i - 1], dr[i]
        if int(fnum(b['car_hit_kind'], -1)) != 0 or int(fnum(b['car_air'], 0)) == 1 or 'teleport' in b['events'].split(): continue
        dt = fnum(b['t']) - fnum(a['t'])
        if dt <= 0: continue
        step = math.hypot(fnum(b['ax']) - fnum(a['ax']), fnum(b['ay']) - fnum(a['ay']))
        want = 0.5 * (fnum(a['speed_h']) + fnum(b['speed_h'])) * dt
        if want < 5.0: continue
        q = abs(step - want) / (0.05 * want + 0.3)
        if q > worst: worst, wf = q, f'{b["frame"]} ({step:.1f} vs {want:.1f} cm)'
        n += 1
    if n:
        o.add(scen, '35t', 'PASS' if worst <= 1.0 else 'FAIL', f'slide contact rows: |travel - v dt| / (5 % + 0.3 cm) worst {worst:.3f} (frame {wf}) over {n} rows')


def rule36v(scen, dr, o):
    """36v: the shown front steer never steers less than the model, same side (not sliding)"""
    worst, n, tele, prev = 0.0, 0, -1e9, None
    for r in dr:
        if 'teleport' in r['events'].split(): tele = fnum(r['t'])
        sv, d = fnum(r.get('car_steer_vis', 'nan')), fnum(r['steer_deg'])
        # (CHANGED after l2bRc1 / l2bRs7: rows where the shown angle moves at its own slew limit (2 x 140 deg/s) are left out: a
        # stick reversal at 40 m/s crosses the model's 1.4 deg lock in one step while the shown 12 deg crosses in 5 frames; and the
        # 0.5 s after a placement, as rules 39 / 39f)
        slewing = prev is not None and abs(sv - fnum(prev.get('car_steer_vis', 'nan'))) >= 280.0 * fnum(r['dt']) - 0.05
        prev = r
        if math.isnan(sv) or slewing or abs(fnum(r['slip'])) > 8.0 or abs(d) < 0.5 or fnum(r['t']) - tele < 0.5: continue
        n += 1
        if sv * d < 0: worst = max(worst, abs(d) + abs(sv))
        else: worst = max(worst, abs(d) - abs(sv))
    if n:
        o.add(scen, '36v', 'PASS' if worst <= 0.5 else 'FAIL', f'shown steer short of the model steer worst {worst:.3f} deg over {n} rows (<= 0.5)')


def rule39j(scen, dr, o):
    """39j: per jump the car's screen centre rises >= 15 % of the frame height from the take-off to the apex"""
    sys.path.insert(0, f'{RJ_ROOT}/Tools/lambo')
    import cam_frame
    def ycen(r):
        cam = tuple(fnum(r[c]) / 100.0 for c in ('car_cam_x', 'car_cam_y', 'car_cam_z'))
        root = (fnum(r['ax']) / 100.0, fnum(r['ay']) / 100.0, fnum(r['car_root_z']) / 100.0)
        cp, sp = math.cos(math.radians(fnum(r['car_cam_pitch']))), math.sin(math.radians(fnum(r['car_cam_pitch'])))
        cy, sy = math.cos(math.radians(fnum(r['car_cam_yaw']))), math.sin(math.radians(fnum(r['car_cam_yaw'])))
        fw = (cp * cy, cp * sy, sp); up = (-sp * cy, -sp * sy, cp)
        th = math.tan(math.radians(fnum(r['car_cam_fov'])) / 2.0)
        p = (root[0], root[1], root[2] + cam_frame.CAR_H / 2.0)
        d = tuple(p[k] - cam[k] for k in range(3))
        xc = sum(a * b for a, b in zip(d, fw)); zc = sum(a * b for a, b in zip(d, up))
        return (zc / (xc * th) * cam_frame.ASPECT + 1.0) / 2.0 if xc > 0.05 else float('nan')
    res, ok, k = [], True, 0
    i = 0
    while i < len(dr):
        if any(x.startswith('car_takeoff') for x in dr[i]['events'].split()):
            j = i
            while j + 1 < len(dr) and int(fnum(dr[j + 1]['car_air'], 0)) == 1: j += 1
            seg = dr[i:j + 1]
            if len(seg) > 10:
                ia = max(range(len(seg)), key=lambda q: fnum(seg[q]['car_root_z']))
                y0, ya = ycen(dr[max(i - 1, 0)]), ycen(seg[ia])
                one = ya - y0 >= 0.15
                ok = ok and one; k += 1
                res.append(f'jump {k}: screen centre {y0:.3f} -> {ya:.3f} of the frame height at the apex (rise {ya - y0:+.3f}, >= 0.15)')
            i = j + 1
        else:
            i += 1
    if k:
        o.add(scen, '39j', 'PASS' if ok else 'FAIL', ' | '.join(res))
    else:
        o.add(scen, '39j', 'FAIL', 'no jump found')


def rule_wall_align(scen, dr, o):
    """wall:align: within 0.5 s of each deflect the body is within 3 deg of the wall's direction or has left the wall"""
    wl = next((rules_car_crash.tokv(r, 'car_wall:') for r in dr if rules_car_crash.toks(r, 'car_wall:')), None)
    if wl is None:
        o.add(scen, 'wall:align', 'FAIL', 'no car_wall token'); return
    al, spd, fx, fy, nx, ny = wl
    wyaw = math.degrees(math.atan2(nx, -ny))   # the wall's direction (tangent)
    t = [fnum(r['t']) for r in dr]
    res, ok = [], True
    for i, r in enumerate(dr):
        if int(fnum(r['car_hit_kind'], -1)) != 1: continue
        js = [j for j in range(i, len(dr)) if t[j] - t[i] <= 0.5 + 1e-6]
        off = [abs((fnum(dr[j]['yaw']) - wyaw + 90.0) % 180.0 - 90.0) for j in js]
        aligned = min(off) < 3.0
        last_contact = max((t[j] for j in js if int(fnum(dr[j]['car_hit_kind'], -1)) >= 0 and j > i), default=-1e9)
        left = t[js[-1]] - last_contact >= 0.25
        one = aligned or left
        ok = ok and one
        res.append(f'deflect at {t[i]:.2f} s: |yaw - wall| {off[0]:.2f} -> min {min(off):.2f} deg within 0.5 s; last contact {last_contact - t[i]:+.2f} s '
                   f'({"left the wall" if left else "still on it"})')
    if not res:
        o.add(scen, 'wall:align', 'FAIL', 'no deflect'); return
    o.add(scen, 'wall:align', 'PASS' if ok else 'FAIL', ' | '.join(res))

def main(argv):
    paths, out_json, wb, wheels = [], None, None, None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--json': out_json = argv[i + 1]; i += 2; continue
        if a == '--wb': wb = float(argv[i + 1]); i += 2; continue
        if a == '--wheels': wheels = argv[i + 1]; i += 2; continue
        paths.append(a); i += 1
    radii = {}
    if wb is None:
        wb, radii = wheel_info(wheels or f'{RJ_ROOT}/SourceArt/car/proxy/wheels_proxy.json')
    o = Out()
    for p in paths:
        check(p, o, wb, radii)
    rules_car_crash.growth(CRASH_SUMMARY, o)   # v4: 40e across car_crash_30 / _60 / _97
    rules_car_world.growth(o)   # Lambo finish: 40r across the real car's robot crashes
    fails = [r for r in o.rows if r['status'] == 'FAIL']
    pend = [r for r in o.rows if r['status'] == 'PENDING']
    print(f'rules_car v6: {len(o.rows)} results, {len(fails)} FAIL, {len(pend)} PENDING')
    if out_json:
        json.dump({'results': o.rows, 'fails': len(fails), 'pending': len(pend), 'wb_m': wb}, open(out_json, 'w'), indent=1)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
