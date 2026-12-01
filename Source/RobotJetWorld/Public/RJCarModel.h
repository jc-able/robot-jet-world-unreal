#pragma once
// Lambo phase 2 (SPEC_LAMBO 3.1, C6): the car's arcade drive model, a plain kinematic step inside URJMovement (never a Chaos
// vehicle). Header-only. Its line-for-line Python mirror is Tools/test/car_model.py (same names, same order of statements);
// Tools/test/car_model_check.py replays a run's logged inputs through the mirror and compares speed, yaw rate and slip with
// the game CSV. Units inside the model: SI (m, s, rad); URJMovement converts cm at its edges. Change one, change both.
#include "CoreMinimal.h"
#include "RJCarModel.generated.h"

/** the car's drive numbers (DA def: FRJCarDef.Model). Defaults = SPEC 3.1 start values; ATrac and ABrake tuned on the model
 *  (car_model.py targets: with the 3.1 resistances the start values gave 0-100 km/h 2.75 s and 100-0 km/h 27.6 m) */
USTRUCT(BlueprintType)
struct FRJCarParams
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float ATrac = 10.f;        // m/s^2 traction limit (3.1 start 10.5)
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float PM = 330.f;          // W/kg
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float KDrag = 3.3e-4f;     // 1/m
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float ARoll = 0.15f;       // m/s^2
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float AEngBrake = 1.f;     // m/s^2 x (1 - pedal)
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float ABrake = 11.f;       // m/s^2 (3.1 start 12.5)
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float AAero = 2.f;         // m/s^2 x (v / VMax)^2
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float ARev = 4.f;          // m/s^2
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float VRevMax = 8.3f;      // m/s
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RevSpeed = 0.5f;     // m/s
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RevPedal = 0.9f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RevHold = 0.25f;     // s
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float VMax = 97.f;         // m/s hard cap
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float WB = 2.72216f;       // m wheelbase (the def writes the measured one)
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float GripG = 1.15f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float AeroGripG = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float SteerLockMaxDeg = 28.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float SteerLockMinDeg = 0.2f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float SteerLockK = 1.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float SteerRateDeg = 140.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float YawCapK = 1.05f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float YawLag = 0.12f;      // s
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float HbYawDeg = 90.f;     // deg/s
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float HbYawFullSpeed = 12.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float HbRearGrip = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float DriftGrip = 0.6f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float DriftThrottle = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float DriftSlipDeg = 8.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float DriftEndSlipDeg = 5.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float SlipCapDeg = 55.f;
	/** 2A fix (rule 38): the handbrake yaw (and the steer yaw under the handbrake) that grows the slip fades to 0 at this slip */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float HbSlipTargetDeg = 32.f;
	/** 2A fix (rule 38): 1/s, the self-aligning yaw toward the velocity after the release (bDrift, no handbrake) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float AlignK = 2.5f;
	/** 2B repair (critic_2b_drive 1, rule 38c): while the car slides (handbrake held, or the drift flag with throttle past the drift
	 *  slip) the tyres' lateral budget DriftLatK x aGrip TURNS the velocity toward the body at constant speed (0 = the old grip
	 *  factors HbRearGrip / DriftGrip) ... */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float DriftLatK = 1.4f;
	/** ... and the slide costs speed: never above the step's start speed, and at most (1 - DriftCost x min(|slip| / HbSlipTarget, 1)
	 *  x Dt) of it (1/s: 8 %/s at full slip; the drive only holds the speed, its power spins the tyres) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float DriftCost = 0.08f;
	/** 2B1 (SPEC_LAMBO 3.2 / A18): m/s^2 drag on a water surface = WaterDragA + WaterDragK v^2 (the 3.2 start values) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float WaterDragA = 2.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float WaterDragK = 0.02f;   // 1/m
	/** 2B1 (A18 push-back, and the proxy's stand-in for the phase-4 auto-unfold): m/s^2 deeper than the unfold depth = the robot's
	 *  deep-water push (RJCharacterModes.cpp: 2 x 2000 cm/s^2) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float WaterPushA = 40.f;
	/** 2B repair (critic_2b_world 8): m, the deep-water push-back also stops the car within this distance (+ v^2 / (2 x WaterStopM)) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float WaterStopM = 0.3f;
	/** 2B1 (SPEC_LAMBO 3.9 slide row "-5 %/s while touching"; 3.2 scrapes on overlap props): 1/s of speed while scraping */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float ScrapeLoss = 0.05f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float HoldSlopeDeg = 20.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float HoldSpeed = 0.3f;    // m/s
	UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 GearCount = 7;       // A12
	/** m/s at RpmRed per gear (GearCount entries; ratios 3.1 .. 0.8) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TArray<float> GearTop = { 25.8f, 38.1f, 50.f, 61.5f, 72.7f, 85.1f, 100.f };
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float GearUp = 0.98f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float GearDown = 0.55f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float GearShiftCut = 0.06f;    // s (A12; 0 = off)
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float GearShiftCutMul = 0.3f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RpmIdle = 1000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float RpmRed = 8500.f;
};

/** the model's state and one step (Tools/test/car_model.py Model.Step, statement for statement) */
struct FRJCarModel
{
	static constexpr float DEG = UE_PI / 180.f;
	static constexpr float G = 9.81f;
	FRJCarParams P;
	/** m/s along forward / right ON THE FLOOR (2B repair 3, lead D54: URJMovement::CalcVelocityCar steps the model in the floor frame,
	 *  the body axes laid on the floor's plane; GL / GT = gravity along those axes, g sin a on the fall line; so up a slope of angle a
	 *  dVL/dt = the flat drive - g sin a - the resistances, never faster than on the flat; on level ground = the horizontal axes) */
	float VL = 0.f, VT = 0.f;
	float YawRate = 0.f;            // rad/s (+ = right, UE yaw)
	float Steer = 0.f;              // rad front wheel angle (+ = right)
	double YawDeg = 0.0;            // body yaw (deg)
	bool bReverse = false; float RevT = 0.f;
	bool bDrift = false;
	bool bDriftNow = false;         // 2B repair: this step's lateral law was the slide (DriftLatK), logged car_driftnow
	int32 Gear = 1; float ShiftT = 0.f; float Rpm = 1000.f;
	float Slip = 0.f;               // rad, atan2(VT, |VL|)
	float Lock = 0.f;               // rad, this step's steer lock
	float ALat = 0.f;               // m/s^2 grip applied this step
	double Spin[4] = { 0.0, 0.0, 0.0, 0.0 };   // rad, uncapped physical spin per wheel (FL, FR, RL, RR)

	static float Clamp(float X, float A, float B) { return X < A ? A : (X > B ? B : X); }

	float SteerLock(float V) const
	{
		const float AGrip = G * (P.GripG + P.AeroGripG * FMath::Square(V / P.VMax));
		const float Raw = FMath::Atan(P.WB * AGrip * P.SteerLockK / FMath::Max(V * V, 1e-4f));
		return FMath::Min(FMath::Max(Raw, P.SteerLockMinDeg * DEG), P.SteerLockMaxDeg * DEG);
	}

	/** Water: 0 dry, 1 on a water surface (drag), 2 deeper than the unfold depth (drag + push-back); Scrape 0..1: touching a prop or
	 *  sliding along a wall (2B1; both logged per frame as car_water / car_scrape for the mirror) */
	void Step(float Th, float Br, float St, bool Hb, float Dt, float GL, float GT, float SlopeDeg, const float Radius[4], const float SpinSign[4],
		int32 Water = 0, float Scrape = 0.f)
	{
		if (Dt <= 0.f) return;
		Th = Clamp(Th, 0.f, 1.f); Br = Clamp(Br, 0.f, 1.f); St = Clamp(St, -1.f, 1.f);
		const float V = FMath::Sqrt(VL * VL + VT * VT);
		// 1. direction switch (forward <-> reverse): the opposite pedal held near a standstill
		if (!bReverse)
		{
			RevT = (VL < P.RevSpeed && Br > P.RevPedal) ? RevT + Dt : 0.f;
			if (RevT >= P.RevHold) { bReverse = true; RevT = 0.f; }
		}
		else
		{
			RevT = (VL > -P.RevSpeed && Th > P.RevPedal) ? RevT + Dt : 0.f;
			if (RevT >= P.RevHold) { bReverse = false; RevT = 0.f; }
		}
		const float Drive = bReverse ? Br : Th;
		const float Brake = bReverse ? Th : Br;
		// 2. slope gravity along the floor (GL / GT: on the floor's own axes, 2B repair 3) (auto hold when standing with no input on <= HoldSlopeDeg)
		// (2A fix: + 0.01 deg, so a floor built AT HoldSlopeDeg holds: its normal's float acos reads 20 +- 1e-5 deg)
		const bool bHold = V < P.HoldSpeed && Th < 0.05f && Br < 0.05f && SlopeDeg <= P.HoldSlopeDeg + 0.01f;
		if (bHold) { GL = 0.f; GT = 0.f; }
		// 3. longitudinal: drive, then resistance + brake toward 0 (never through 0)
		ShiftT = FMath::Max(ShiftT - Dt, 0.f);
		const float Cut = ShiftT > 0.f ? P.GearShiftCutMul : 1.f;
		float ADriveNow = 0.f;   // 2A fix: the forward drive this step (its lateral share is taken out of the grip budget, step 7)
		if (!bReverse)
		{
			const float ADrive = Drive * FMath::Min(P.ATrac, P.PM / FMath::Max(VL, 1.f)) * Cut;
			VL = VL + ADrive * Dt;
			ADriveNow = ADrive;
		}
		else if (VL > -P.VRevMax)
		{
			VL = FMath::Max(VL - Drive * P.ARev * Dt, -P.VRevMax);
		}
		VL = VL + GL * Dt;
		VT = VT + GT * Dt;
		const float ARes = P.KDrag * V * V + P.ARoll + (1.f - Drive) * P.AEngBrake;
		const float ABrk = Brake * (P.ABrake + P.AAero * FMath::Square(V / P.VMax));
		// 2B1: the environment: water drag (A18), the push-back past the unfold depth, the scrape loss (3.9 slide row)
		float AEnv = 0.f;
		if (Water >= 1) AEnv = AEnv + P.WaterDragA + P.WaterDragK * V * V;
		// pushed back going on into the deep water (reversing out: drag only); 2B repair (critic_2b_world 8): + a stop within WaterStopM
		// (v^2 / (2 x WaterStopM)), so the car never runs on to a submerged roof
		if (Water >= 2 && VL > 0.f) AEnv = AEnv + P.WaterPushA + VL * VL / (2.f * FMath::Max(P.WaterStopM, 0.01f));
		AEnv = AEnv + Scrape * P.ScrapeLoss * V;
		const float Dec = (ARes + ABrk + AEnv) * Dt;
		if (bHold) { VL = 0.f; VT = 0.f; }
		else if (VL > 0.f) VL = FMath::Max(VL - Dec, 0.f);
		else if (VL < 0.f) VL = FMath::Min(VL + Dec, 0.f);
		// 4. steering: the lock at this speed, the wheel slews toward St x lock
		Lock = SteerLock(V);
		const float Want = St * Lock;
		const float MaxD = P.SteerRateDeg * DEG * Dt;
		Steer = Steer + Clamp(Want - Steer, -MaxD, MaxD);
		// 5. yaw: bicycle rate, capped by the grip, handbrake yaw, first-order lag
		const float AGrip = G * (P.GripG + P.AeroGripG * FMath::Square(V / P.VMax));
		const float WCap = P.YawCapK * AGrip / FMath::Max(V, 1.f);
		float WTarget = Clamp(VL * FMath::Tan(Steer) / P.WB, -WCap, WCap);
		// 2A fix (rule 38): the slip before this step's yaw (body vs velocity; FSign0 = forward / reverse)
		const float FSign0 = VL >= 0.f ? 1.f : -1.f;
		const float Slip0 = FMath::Atan2(VT, FMath::Max(FMath::Abs(VL), 1e-3f));
		if (Hb)
		{
			WTarget = WTarget + St * P.HbYawDeg * DEG * FMath::Min(1.f, V / P.HbYawFullSpeed);
			// slip-limited: the yaw that GROWS the slip (W x Slip x FSign < 0) fades to 0 at HbSlipTargetDeg
			if (WTarget * Slip0 * FSign0 < 0.f)
				WTarget = WTarget * FMath::Max(0.f, 1.f - FMath::Abs(Slip0) / (P.HbSlipTargetDeg * DEG));
		}
		else if (bDrift)
		{
			// released: the body yaws back toward the velocity, proportional to the slip
			WTarget = WTarget + FSign0 * P.AlignK * Slip0;
		}
		YawRate = YawRate + (WTarget - YawRate) * (1.f - FMath::Exp(-Dt / P.YawLag));
		// 6. the body turns under the velocity (world velocity kept): rotate (VL, VT) by -dPsi
		const float DPsi = YawRate * Dt;
		const float C = FMath::Cos(DPsi), S = FMath::Sin(DPsi);
		const float VL0 = VL;
		VL = VL0 * C + VT * S;
		VT = -VL0 * S + VT * C;
		YawDeg = YawDeg + double(DPsi / DEG);
		// 7. lateral grip: VT -> 0 by at most AGrip x Dt x grip factor; slip cap
		const float SlipNow = FMath::Atan2(FMath::Abs(VT), FMath::Max(FMath::Abs(VL), 1e-3f));
		if (Hb && SlipNow > P.DriftSlipDeg * DEG) bDrift = true;
		if (SlipNow < P.DriftEndSlipDeg * DEG) bDrift = false;
		bDriftNow = Hb || (bDrift && Th > P.DriftThrottle && SlipNow > P.DriftSlipDeg * DEG);
		const float VT0 = VT;
		if (bDriftNow && P.DriftLatK > 0.f)
		{
			// 2B repair (critic_2b_drive 1, rule 38c): the slide: the lateral budget DriftLatK x AGrip (less the drive's lateral share,
			// as below) turns the velocity toward the body at constant speed; the speed then pays the slide (never a gain)
			const float Spd = FMath::Sqrt(VL * VL + VT * VT);
			const float Ang = FMath::Atan2(VT, FMath::Max(FMath::Abs(VL), 1e-3f));
			const float Turn = FMath::Max(AGrip * P.DriftLatK - ADriveNow * FMath::Sin(SlipNow), 0.f) * Dt / FMath::Max(Spd, 1.f);
			const float NewA = Ang - Clamp(Ang, -Turn, Turn);
			const float SpdCap = V * (1.f - P.DriftCost * FMath::Min(SlipNow / (P.HbSlipTargetDeg * DEG), 1.f) * Dt);
			const float Spd1 = FMath::Min(Spd, SpdCap);
			const float FS1 = VL >= 0.f ? 1.f : -1.f;
			VL = FS1 * Spd1 * FMath::Cos(NewA);
			VT = Spd1 * FMath::Sin(NewA);
		}
		else
		{
			const float GripF = Hb ? P.HbRearGrip : ((bDrift && Th > P.DriftThrottle && SlipNow > P.DriftSlipDeg * DEG) ? P.DriftGrip : 1.f);
			// 2A fix (rule 37): the drive along a slipping body turns the velocity too (ADrive sin(slip), the same way as the grip),
			// so it shares the tyres' lateral budget: grip + drive never turn the velocity faster than AGrip x GripF (car_drift_kb's
			// full-throttle release read 1.0155 of rule 37's limit without it)
			const float MaxT = FMath::Max(AGrip * GripF - ADriveNow * FMath::Sin(SlipNow), 0.f) * Dt;
			VT = VT - Clamp(VT, -MaxT, MaxT);
		}
		ALat = (VT - VT0) / Dt;
		// slip cap: the BODY never turns more than SlipCapDeg away from its velocity (forward or, in reverse, its rear); the
		// body is turned back toward the velocity and the velocity is kept (clamping VT instead cost speed and stepped the
		// direction: rule 37 x4 on the first steer probe)
		const float FSign = VL > 0.f ? 1.f : (VL < 0.f ? -1.f : 0.f);
		const float Ang = FMath::Atan2(VT, FMath::Max(FMath::Abs(VL), 1e-3f));
		const float CapA = P.SlipCapDeg * DEG;
		if (FSign != 0.f && FMath::Abs(Ang) > CapA)
		{
			const float Spd = FMath::Sqrt(VL * VL + VT * VT);
			const float NewA = Ang > 0.f ? CapA : -CapA;
			VL = FSign * Spd * FMath::Cos(NewA);
			VT = Spd * FMath::Sin(NewA);
			YawDeg = YawDeg + double(FSign * (Ang - NewA) / DEG);
		}
		Slip = FMath::Atan2(VT, FMath::Max(FMath::Abs(VL), 1e-3f));
		// 8. hard speed cap
		const float V2 = FMath::Sqrt(VL * VL + VT * VT);
		if (V2 > P.VMax) { VL = VL * P.VMax / V2; VT = VT * P.VMax / V2; }
		// 9. gears and rpm (forward: 1..GearCount; reverse: -1)
		const int32 NG = FMath::Clamp(P.GearCount, 1, P.GearTop.Num());
		if (bReverse)
		{
			Gear = -1;
			Rpm = P.RpmIdle + (P.RpmRed - P.RpmIdle) * FMath::Min(FMath::Abs(VL) / P.VRevMax, 1.f);
		}
		else if (NG > 0)
		{
			if (Gear < 1) Gear = 1;
			if (Gear < NG && Drive > 0.f && VL >= P.GearUp * P.GearTop[Gear - 1]) { Gear = Gear + 1; ShiftT = P.GearShiftCut; }
			else if (Gear > 1 && VL < P.GearDown * P.GearTop[Gear - 2]) Gear = Gear - 1;
			Rpm = P.RpmIdle + (P.RpmRed - P.RpmIdle) * FMath::Min(FMath::Max(VL, 0.f) / P.GearTop[Gear - 1], 1.f);
		}
		// 10. wheel spin (uncapped, physical): spin_sign_ue x vL / r x Dt per wheel
		for (int32 i = 0; i < 4; ++i) Spin[i] = Spin[i] + double(SpinSign[i] * VL / Radius[i] * Dt);
	}
};
