#!/usr/bin/env python3
"""Line-for-line Python mirror of FRJCarModel (Source/RobotJetWorld/Public/RJCarModel.h), SPEC_LAMBO 3.1.

Every statement of FRJCarModel::Step has its twin here, in the same order, with the same names (CamelCase kept on purpose
so the two files can be read side by side). Units: SI (m, s, rad) inside the model; the game converts at its edges.
Used by Tools/test/car_model_check.py (replays a run's logged inputs) and by targets() below (the 3.1 hand-integrated numbers).

  car_model.py                 print the 3.1 targets of the default params (0-100 km/h, 0-200, 0-80 / 0-97 m/s, 100-0)
  car_model.py --json OUT      the same as JSON
"""
import json, math, sys

DEG = math.pi / 180.0
G = 9.81


class Params:
    """FRJCarParams defaults (the DA's FRJCarDef.Model). Start values of SPEC 3.1; the tuned ones are marked."""
    def __init__(self, **kw):
        self.ATrac = 10.0          # m/s^2 traction limit (3.1 start 10.5; tuned: 0-100 km/h 2.9 s with the 3.1 resistances)
        self.PM = 330.0            # W/kg power / mass
        self.KDrag = 3.3e-4        # 1/m
        self.ARoll = 0.15          # m/s^2
        self.AEngBrake = 1.0       # m/s^2 x (1 - pedal)
        self.ABrake = 11.0         # m/s^2 (3.1 start 12.5; tuned: 100-0 km/h in 31 m with the 3.1 resistances)
        self.AAero = 2.0           # m/s^2 x (v / VMax)^2
        self.ARev = 4.0            # m/s^2 reverse drive
        self.VRevMax = 8.3         # m/s
        self.RevSpeed = 0.5        # m/s: |vL| below this a held pedal switches direction
        self.RevPedal = 0.9        # pedal above this ...
        self.RevHold = 0.25        # ... held this long
        self.VMax = 97.0           # m/s hard cap
        self.WB = 2.72216          # m wheelbase (proxy: wheels_proxy.json wheelbase_cm / 100)
        self.GripG = 1.15          # g lateral grip
        self.AeroGripG = 0.25      # g extra at VMax ((v / VMax)^2)
        self.SteerLockMaxDeg = 28.0
        self.SteerLockMinDeg = 0.2
        self.SteerLockK = 1.25
        self.SteerRateDeg = 140.0  # deg/s wheel slew
        self.YawCapK = 1.05
        self.YawLag = 0.12         # s
        self.HbYawDeg = 90.0       # deg/s x St x min(1, v / HbYawFullSpeed)
        self.HbYawFullSpeed = 12.0
        self.HbRearGrip = 0.35
        self.DriftGrip = 0.6
        self.DriftThrottle = 0.5
        self.DriftSlipDeg = 8.0
        self.DriftEndSlipDeg = 5.0
        self.SlipCapDeg = 55.0
        self.HbSlipTargetDeg = 32.0  # handbrake yaw (and the steer yaw under the handbrake) fades to 0 at this slip (2A fix, rule 38)
        self.AlignK = 2.5          # 1/s: self-aligning yaw toward the velocity after the release (bDrift, no handbrake; 2A fix)
        self.DriftLatK = 1.4       # 2B repair (rule 38c): the slide's lateral budget x aGrip turns the velocity at constant speed
        self.DriftCost = 0.08      # 1/s: the slide's speed cost at full slip (never a gain while sliding)
        self.WaterDragA = 2.0      # m/s^2 on a water surface (2B1, 3.2 A18 start value) ...
        self.WaterDragK = 0.02     # ... + this x v^2 (1/m)
        self.WaterPushA = 40.0     # m/s^2 deeper than the unfold depth (A18 push-back; the robot's deep-water push)
        self.WaterStopM = 0.3      # m: 2B repair, the deep push-back also stops the car within this (+ v^2 / (2 x WaterStopM))
        self.ScrapeLoss = 0.05     # 1/s of speed while scraping a prop / sliding along a wall (3.9 slide row)
        self.HoldSlopeDeg = 20.0
        self.HoldSpeed = 0.3       # m/s: standing (auto hold) below this
        self.GearCount = 7
        self.GearTop = [25.8, 38.1, 50.0, 61.5, 72.7, 85.1, 100.0]   # m/s at RpmRed per gear (ratios 3.1 .. 0.8)
        self.GearUp = 0.98         # upshift at this fraction of the gear's top (pedal > 0)
        self.GearDown = 0.55       # downshift below this fraction of the lower gear's top
        self.GearShiftCut = 0.06   # s of drive cut per upshift (A12; 0 = off)
        self.GearShiftCutMul = 0.3
        self.RpmIdle = 1000.0
        self.RpmRed = 8500.0
        for k, v in kw.items():
            if not hasattr(self, k):
                raise KeyError(k)
            setattr(self, k, v)


class Model:
    """FRJCarModel state + Step()."""
    def __init__(self, p):
        self.P = p
        # m/s along forward / right ON THE FLOOR (2B repair 3, lead D54: the game steps the model in the floor frame, the body axes
        # laid on the floor's plane; GL / GT = gravity along those axes, -g sin a on the fall line facing up it; so up a slope
        # dVL/dt = the flat drive - g sin a - the resistances, never faster than on the flat; on level ground = the horizontal axes)
        self.VL = 0.0; self.VT = 0.0
        self.YawRate = 0.0                    # rad/s (+ = right, UE yaw)
        self.Steer = 0.0                      # rad front wheel angle (+ = right)
        self.YawDeg = 0.0                     # body yaw
        self.bReverse = False; self.RevT = 0.0
        self.bDrift = False
        self.bDriftNow = False                # 2B repair: this step's lateral law was the slide (logged car_driftnow)
        self.Gear = 1; self.ShiftT = 0.0; self.Rpm = p.RpmIdle
        self.Slip = 0.0                       # rad, atan2(VT, |VL|)
        self.Lock = 0.0                       # rad, this step's steer lock
        self.ALat = 0.0                       # m/s^2 grip applied this step (lateral accel of the velocity)
        self.Spin = [0.0, 0.0, 0.0, 0.0]      # rad, uncapped physical spin per wheel (FL, FR, RL, RR)

    def SteerLock(self, V):
        P = self.P
        AGrip = G * (P.GripG + P.AeroGripG * (V / P.VMax) ** 2)
        Raw = math.atan(P.WB * AGrip * P.SteerLockK / max(V * V, 1e-4))
        return min(max(Raw, P.SteerLockMinDeg * DEG), P.SteerLockMaxDeg * DEG)

    def Step(self, Th, Br, St, Hb, Dt, GL=0.0, GT=0.0, SlopeDeg=0.0, Radius=(0.37, 0.37, 0.38, 0.38), SpinSign=(-1, -1, -1, -1),
             Water=0, Scrape=0.0):
        P = self.P
        if Dt <= 0.0:
            return
        Th = min(max(Th, 0.0), 1.0); Br = min(max(Br, 0.0), 1.0); St = min(max(St, -1.0), 1.0)
        V = math.hypot(self.VL, self.VT)
        # 1. direction switch (forward <-> reverse): the opposite pedal held near a standstill
        if not self.bReverse:
            self.RevT = self.RevT + Dt if (self.VL < P.RevSpeed and Br > P.RevPedal) else 0.0
            if self.RevT >= P.RevHold:
                self.bReverse = True; self.RevT = 0.0
        else:
            self.RevT = self.RevT + Dt if (self.VL > -P.RevSpeed and Th > P.RevPedal) else 0.0
            if self.RevT >= P.RevHold:
                self.bReverse = False; self.RevT = 0.0
        Drive = Br if self.bReverse else Th
        Brake = Th if self.bReverse else Br
        # 2. slope gravity along the floor (GL / GT: on the floor's own axes, 2B repair 3) (auto hold when standing with no input on <= HoldSlopeDeg)
        # (2A fix: + 0.01 deg, so a floor built AT HoldSlopeDeg holds: its normal's float acos reads 20 +- 1e-5 deg)
        bHold = V < P.HoldSpeed and Th < 0.05 and Br < 0.05 and SlopeDeg <= P.HoldSlopeDeg + 0.01
        if bHold:
            GL = 0.0; GT = 0.0
        # 3. longitudinal: drive, then resistance + brake toward 0 (never through 0)
        self.ShiftT = max(self.ShiftT - Dt, 0.0)
        Cut = P.GearShiftCutMul if self.ShiftT > 0.0 else 1.0
        ADriveNow = 0.0   # 2A fix: the forward drive this step (its lateral share is taken out of the grip budget, step 7)
        if not self.bReverse:
            ADrive = Drive * min(P.ATrac, P.PM / max(self.VL, 1.0)) * Cut
            self.VL = self.VL + ADrive * Dt
            ADriveNow = ADrive
        elif self.VL > -P.VRevMax:
            self.VL = max(self.VL - Drive * P.ARev * Dt, -P.VRevMax)
        self.VL = self.VL + GL * Dt
        self.VT = self.VT + GT * Dt
        ARes = P.KDrag * V * V + P.ARoll + (1.0 - Drive) * P.AEngBrake
        ABrk = Brake * (P.ABrake + P.AAero * (V / P.VMax) ** 2)
        # 2B1: the environment: water drag (A18), the push-back past the unfold depth, the scrape loss (3.9 slide row)
        AEnv = 0.0
        if Water >= 1:
            AEnv = AEnv + P.WaterDragA + P.WaterDragK * V * V
        if Water >= 2 and self.VL > 0.0:
            # pushed back going on into the deep water (reversing out: drag only); 2B repair: + a stop within WaterStopM
            AEnv = AEnv + P.WaterPushA + self.VL * self.VL / (2.0 * max(P.WaterStopM, 0.01))
        AEnv = AEnv + Scrape * P.ScrapeLoss * V
        Dec = (ARes + ABrk + AEnv) * Dt
        if bHold:
            self.VL = 0.0; self.VT = 0.0
        elif self.VL > 0.0:
            self.VL = max(self.VL - Dec, 0.0)
        elif self.VL < 0.0:
            self.VL = min(self.VL + Dec, 0.0)
        # 4. steering: the lock at this speed, the wheel slews toward St x lock
        self.Lock = self.SteerLock(V)
        Want = St * self.Lock
        MaxD = P.SteerRateDeg * DEG * Dt
        self.Steer = self.Steer + min(max(Want - self.Steer, -MaxD), MaxD)
        # 5. yaw: bicycle rate, capped by the grip, handbrake yaw, first-order lag
        AGrip = G * (P.GripG + P.AeroGripG * (V / P.VMax) ** 2)
        WCap = P.YawCapK * AGrip / max(V, 1.0)
        WTarget = min(max(self.VL * math.tan(self.Steer) / P.WB, -WCap), WCap)
        # 2A fix (rule 38): the slip before this step's yaw (body vs velocity; FSign0 = forward / reverse)
        FSign0 = 1.0 if self.VL >= 0.0 else -1.0
        Slip0 = math.atan2(self.VT, max(abs(self.VL), 1e-3))
        if Hb:
            WTarget = WTarget + St * P.HbYawDeg * DEG * min(1.0, V / P.HbYawFullSpeed)
            # slip-limited: the yaw that GROWS the slip (W x Slip x FSign < 0) fades to 0 at HbSlipTargetDeg
            if WTarget * Slip0 * FSign0 < 0.0:
                WTarget = WTarget * max(0.0, 1.0 - abs(Slip0) / (P.HbSlipTargetDeg * DEG))
        elif self.bDrift:
            # released: the body yaws back toward the velocity, proportional to the slip
            WTarget = WTarget + FSign0 * P.AlignK * Slip0
        self.YawRate = self.YawRate + (WTarget - self.YawRate) * (1.0 - math.exp(-Dt / P.YawLag))
        # 6. the body turns under the velocity (world velocity kept): rotate (VL, VT) by -dPsi
        DPsi = self.YawRate * Dt
        C = math.cos(DPsi); S = math.sin(DPsi)
        VL0 = self.VL
        self.VL = VL0 * C + self.VT * S
        self.VT = -VL0 * S + self.VT * C
        self.YawDeg = self.YawDeg + DPsi / DEG
        # 7. lateral grip: VT -> 0 by at most AGrip x Dt x grip factor; slip cap
        SlipNow = math.atan2(abs(self.VT), max(abs(self.VL), 1e-3))
        if Hb and SlipNow > P.DriftSlipDeg * DEG:
            self.bDrift = True
        if SlipNow < P.DriftEndSlipDeg * DEG:
            self.bDrift = False
        self.bDriftNow = Hb or (self.bDrift and Th > P.DriftThrottle and SlipNow > P.DriftSlipDeg * DEG)
        VT0 = self.VT
        if self.bDriftNow and P.DriftLatK > 0.0:
            # 2B repair (critic_2b_drive 1, rule 38c): the slide turns the velocity toward the body at constant speed (DriftLatK x
            # AGrip less the drive's lateral share); the speed then pays the slide (never a gain)
            Spd = math.hypot(self.VL, self.VT)
            Ang = math.atan2(self.VT, max(abs(self.VL), 1e-3))
            Turn = max(AGrip * P.DriftLatK - ADriveNow * math.sin(SlipNow), 0.0) * Dt / max(Spd, 1.0)
            NewA = Ang - min(max(Ang, -Turn), Turn)
            SpdCap = V * (1.0 - P.DriftCost * min(SlipNow / (P.HbSlipTargetDeg * DEG), 1.0) * Dt)
            Spd1 = min(Spd, SpdCap)
            FS1 = 1.0 if self.VL >= 0.0 else -1.0
            self.VL = FS1 * Spd1 * math.cos(NewA)
            self.VT = Spd1 * math.sin(NewA)
        else:
            GripF = P.HbRearGrip if Hb else (P.DriftGrip if (self.bDrift and Th > P.DriftThrottle and SlipNow > P.DriftSlipDeg * DEG) else 1.0)
            # 2A fix (rule 37): the drive along a slipping body turns the velocity too (ADrive sin(slip)), so it shares the lateral budget
            MaxT = max(AGrip * GripF - ADriveNow * math.sin(SlipNow), 0.0) * Dt
            self.VT = self.VT - min(max(self.VT, -MaxT), MaxT)
        self.ALat = (self.VT - VT0) / Dt
        # slip cap: the BODY never turns more than SlipCapDeg away from its velocity (forward or, in reverse, its rear)
        FSign = 1.0 if self.VL > 0.0 else (-1.0 if self.VL < 0.0 else 0.0)
        Ang = math.atan2(self.VT, max(abs(self.VL), 1e-3))
        CapA = P.SlipCapDeg * DEG
        if FSign != 0.0 and abs(Ang) > CapA:
            Spd = math.hypot(self.VL, self.VT)
            NewA = CapA if Ang > 0.0 else -CapA
            self.VL = FSign * Spd * math.cos(NewA)
            self.VT = Spd * math.sin(NewA)
            self.YawDeg = self.YawDeg + FSign * (Ang - NewA) / DEG
        self.Slip = math.atan2(self.VT, max(abs(self.VL), 1e-3))
        # 8. hard speed cap
        V2 = math.hypot(self.VL, self.VT)
        if V2 > P.VMax:
            self.VL = self.VL * P.VMax / V2; self.VT = self.VT * P.VMax / V2
        # 9. gears and rpm (forward: 1..GearCount; reverse: -1)
        NG = min(max(P.GearCount, 1), len(P.GearTop))
        if self.bReverse:
            self.Gear = -1
            self.Rpm = P.RpmIdle + (P.RpmRed - P.RpmIdle) * min(abs(self.VL) / P.VRevMax, 1.0)
        elif NG > 0:
            if self.Gear < 1:
                self.Gear = 1
            if self.Gear < NG and Drive > 0.0 and self.VL >= P.GearUp * P.GearTop[self.Gear - 1]:
                self.Gear = self.Gear + 1; self.ShiftT = P.GearShiftCut
            elif self.Gear > 1 and self.VL < P.GearDown * P.GearTop[self.Gear - 2]:
                self.Gear = self.Gear - 1
            self.Rpm = P.RpmIdle + (P.RpmRed - P.RpmIdle) * min(max(self.VL, 0.0) / P.GearTop[self.Gear - 1], 1.0)
        # 10. wheel spin (uncapped, physical): spin_sign_ue x vL / r x Dt per wheel
        for i in range(4):
            self.Spin[i] = self.Spin[i] + SpinSign[i] * self.VL / Radius[i] * Dt


def run_until(m, Th, Br, cond, dt=1.0 / 60.0, tmax=120.0):
    t = 0.0; d = 0.0
    while t < tmax and not cond(m):
        m.Step(Th, Br, 0.0, False, dt)
        t += dt; d += m.VL * dt
    return t, d


def climb(deg, v0=0.0, th=1.0, t=2.0, p=None, dt=1.0 / 60.0):
    """2B repair 3 (lead D54): the model straight up a face of `deg` (facing up it: GL = -g sin a, GT = 0) from v0 m/s along it at
    pedal th for t s; returns [(t, VL)] (VL = the speed ALONG the face). The flat run is deg = 0"""
    p = p or Params()
    m = Model(p); m.VL = v0
    gl = -G * math.sin(math.radians(deg))
    out = [(0.0, m.VL)]; tt = 0.0
    while tt < t - 1e-9:
        m.Step(th, 0.0, 0.0, False, dt, gl, 0.0, deg); tt += dt; out.append((tt, m.VL))
    return out


def targets(p=None, dt=1.0 / 60.0):
    p = p or Params()
    out = {}
    m = Model(p); t = d = 0.0; marks = {'0-100kmh': 100 / 3.6, '0-200kmh': 200 / 3.6, '0-80ms': 80.0, '0-95ms': 95.0, '0-97ms': 96.99}
    while t < 120.0 and marks:
        m.Step(1.0, 0.0, 0.0, False, dt); t += dt; d += m.VL * dt
        for k, v in list(marks.items()):
            if m.VL >= v:
                out[k] = {'t_s': round(t, 3), 'd_m': round(d, 1)}; del marks[k]
    out['vmax_120s'] = round(m.VL, 3)
    for v0, name in ((100 / 3.6, '100-0kmh'), (40.0, '40-0ms'), (97.0, '97-0ms')):
        m = Model(p); m.VL = v0
        for g in range(p.GearCount):
            if v0 < p.GearTop[g] * p.GearUp:
                m.Gear = g + 1; break
        t, d = 0.0, 0.0
        while m.VL > 0.0 and t < 60.0:
            m.Step(0.0, 1.0, 0.0, False, dt); t += dt; d += m.VL * dt
        out[name] = {'t_s': round(t, 3), 'd_m': round(d, 2)}
    return out


if __name__ == '__main__':
    r = targets()
    print(json.dumps(r, indent=1))
    if '--json' in sys.argv:
        json.dump(r, open(sys.argv[sys.argv.index('--json') + 1], 'w'), indent=1)
