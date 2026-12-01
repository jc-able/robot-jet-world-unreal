// Lambo phase 2 car bot scenarios (SPEC_LAMBO 4.5; B3 owns this file). Each scenario starts the car with TestPlaceVehicle, never
// reads the real mouse, keyboard or pad, and marks its phases in the events column (tokens car_<name>) for Tools/test/rules_car.py.
// Inputs (the C8 car map, SPEC_LAMBO 3.4): Boost = throttle, Brake = brake-then-reverse, Move.X = steer, Yaw > 0.5 = handbrake.
// Phase 2A1: car_launch, car_brake on L_Test's flat ground (map T): a 3.5 km straight at y = -2 km (no blocks, water or walls
// there; L_Test is 16 km square). On any other map the scenario starts at the Street test start (L_World's 324 m: logged).
#include "RJGameMode.h"
#include "RobotJetWorld.h"
#include "RJCharacter.h"
#include "RJCarCharacter.h"
#include "RJMovement.h"
#include "Engine/World.h"
#include "RJEnemy.h"
#include "RJTuning.h"
#include "RJEnemyController.h"
#include "RJEnemyDirector.h"
#include "RJCombatComponent.h"

// car_steer_probe: NOT a 4.5 scenario and not in suite_car.txt; a low-speed steer / handbrake probe so car_model_check.py also
// replays yaw, slip and the handbrake (car_launch / car_brake drive straight)
static const TCHAR* GCarScenarios[] = { TEXT("car_launch"), TEXT("car_brake"), TEXT("car_steer_probe"),
	// phase 2A2 (SPEC_LAMBO 4.5): constant-radius skidpad left then right at 20 / 40 / 80 m/s, a 6-gate slalom at 30 m/s, handbrake
	// drifts, reverse with a turn, the steepest drivable slope on L_World's Mountain start, and a slow steer sweep (the wheel
	// group bones' posed steer against the model's)
	TEXT("car_corner_20"), TEXT("car_corner_40"), TEXT("car_corner_80"), TEXT("car_slalom"), TEXT("car_drift_L"), TEXT("car_drift_R"),
	TEXT("car_reverse"), TEXT("car_slope"), TEXT("car_steer_sweep"),
	// 2A fix (check_2a): open-loop keyboard drifts (full lock + handbrake, release with the stick centred; rule 38 with PLAYER
	// inputs), the 20 deg hold and a refused climb on spawned ramps (map T), and the 4.4 wheel-crop run (side view at 5 / 20 / 60 /
	// 97 m/s, captured every frame)
	TEXT("car_drift_kb_L"), TEXT("car_drift_kb_R"), TEXT("car_slope_ramp"), TEXT("car_wheel_speeds"),
	// 2B repair (critic_2b_drive 1, rule 38c): the keyboard drift held long enough to turn a street corner
	TEXT("car_drift_turn"),
	// 2B1 (SPEC_LAMBO 3.2 / 3.9 / 4.5): a real city kerb crossing + the Forest drive [W], spawned kerbs / stairs / a 35 cm kerb / a
	// sharp crease [T], the props [W] (a parked sedan hit at 15 and 40 m/s, a scrape along a row of lamps, past a bus with the camera
	// on its side), the sea at the Coast start [W], the ramp jumps at 40 and 60 m/s [T]
	TEXT("car_kerbs"), TEXT("car_steps"), TEXT("car_props"), TEXT("car_water"), TEXT("car_ramp_jump"),
	// 2B2 (SPEC_LAMBO 3.9 / 4.5): spawned walls on L_Test hit at 10 / 30 deg at 40 m/s (the 3.9 deflect), head-on at 30 / 60 / 97
	// m/s and 60 deg at 60 m/s (the crash), a 40 m drop (A7), and rams on a standing dummy enemy robot (A4)
	TEXT("car_wall_graze"), TEXT("car_wall_30"), TEXT("car_crash_30"), TEXT("car_crash_60"), TEXT("car_crash_97"), TEXT("car_crash_angle_60"),
	TEXT("car_crash_drop"), TEXT("car_ram_15"), TEXT("car_ram_40"), TEXT("car_ram_60"),
	// 2B repair (critic_2b_world 4, check_2b minor): the 15-25 m/s landing band: off 12 / 20 / 29 m platforms at 20 and 40 m/s
	TEXT("car_drop_roof"),
	// 2B repair 3 (lead D54, recheck_2b2 1 / 4): the floor-frame drive on 45 / 60 deg faces, a start at rest on a 35 deg face, a 65 deg
	// face (the 3.9 wall table), the crease crash row (40 m/s into 45 deg: v_n 28.3 >= 25), a crest at 4 and 25 m/s
	TEXT("car_face_45"), TEXT("car_face_60"), TEXT("car_face_start35"), TEXT("car_face_65"), TEXT("car_crease_crash"), TEXT("car_crest"),
	// Lambo finish (world role, SPEC_LAMBO 4.5 / A9 / B7): the car's guns and missile on a dummy and a wall; the car robot and the car in
	// a fight with 4 enemies (20 s on foot, 20 s driving)
	TEXT("car_guns"), TEXT("car_enemies") };

// 2A2 bot state (one scenario per process)
static FVector GCarC = FVector::ZeroVector;     // circle centre (corner) / path origin (slalom)
static FVector GCarF = FVector(1.f, 0.f, 0.f);  // slalom path forward
static float GCarR = 0.f, GCarSide = 1.f, GCarErr = 0.f, GCarV = 0.f;
static int32 GCarGate = 0;
static bool GCarErrInit = false;

/** 2B1: hold the car on a straight line (point P0, unit direction F, both on the ground plane) with the stick: a PD law on the
 *  signed distance to the line (+ = right of it) and its rate, clamped to +-Max */
static void CarHoldLine(FRJInput& I, const ARJCharacter* C, const FVector& P0, const FVector& F, float Max = 0.35f)
{
	const FVector Rt(-F.Y, F.X, 0.f);
	const float E = FVector::DotProduct(C->GetActorLocation() - P0, Rt) / 100.f;   // m
	const float ED = FVector::DotProduct(C->GetVelocity(), Rt) / 100.f;             // m/s
	I.Move.X = FMath::Clamp(-0.35f * E - 0.25f * ED, -Max, Max);
}

/** speed hold (m/s) for the bots: throttle / brake from the speed error (never the reverse switch: brake <= 0.8) */
static void CarHoldSpeed(FRJInput& I, float SpdMs, float WantMs)
{
	I.Boost = FMath::Clamp(0.4f + 1.0f * (WantMs - SpdMs), 0.f, 1.f);
	I.Brake = FMath::Clamp(0.5f * (SpdMs - WantMs - 0.5f), 0.f, 0.8f);
	if (I.Brake > 0.f) I.Boost = 0.f;
}

bool ARJGameMode::RunBotCar(ARJCharacter* C, float Dt, FRJInput& I)
{
	bool bMine = false;
	for (const TCHAR* S : GCarScenarios) if (Scenario == S) { bMine = true; break; }
	if (!bMine) return false;
	auto Next = [this](int32 S) { Step = S; StepT = 0.f; };
	auto Mark = [C](const TCHAR* Tok) { C->LastEventNames += FString(Tok) + TEXT(" "); };
	I.bPad = false;
	const float V = C->GetVelocity().Size2D();
	const bool bLTest = GetWorld()->GetMapName().Contains(TEXT("L_Test"));
	if (!Cast<ARJCarCharacter>(C))
	{
		// a car scenario on a jet pawn fails loudly (SPEC_LAMBO 4.1: RJTEST unsupported)
		if (Step == 0) { Note(FString::Printf(TEXT("RJTEST unsupported: %s needs a car pawn (-rjchar=carproxy / car), got %s"), *Scenario, *C->GetClass()->GetName())); Next(99); }
		return true;
	}
	// a straight start: L_Test y = -2 km facing +X (x0 metres), else the Street test start
	auto PlaceAt = [&](float X0m, float Ym, float SpeedCm)
	{
		FVector Loc(X0m * 100.f, Ym * 100.f, 0.f); float Yaw = 0.f; bool bAir = false;
		if (!bLTest && !FindTestStart(SpawnName.IsEmpty() ? TEXT("Street") : SpawnName, Loc, Yaw, bAir))
		{ Loc = C->GetActorLocation(); Yaw = C->GetActorRotation().Yaw; }
		const float Gz = GroundZ(FVector(Loc.X, Loc.Y, bLTest ? 0.f : Loc.Z), 3000.f, 200000.f);
		Loc.Z = (Gz > -1e8f ? Gz : Loc.Z) + 300.f;
		C->TestPlaceVehicle(Loc, Yaw, SpeedCm);
		BotStart = Loc; BotYaw = Yaw;
		const float Clear = ClearAhead(Loc, FRotator(0.f, Yaw, 0.f).Vector(), 500000.f);
		Note(FString::Printf(TEXT("car scenario %s placed at %s yaw %.0f speed %.0f cm/s; clear ahead %.0f m"), *Scenario, *Loc.ToCompactString(), Yaw, SpeedCm, Clear / 100.f));
	};

	if (Scenario == TEXT("car_launch"))
	{
		// 0 -> 97 m/s at full throttle (SPEC 3.1: 0-97 m/s ~40 s / 3.1 km), coast, brake to a stop
		switch (Step)
		{
		case 0: PlaceAt(-6000.f, -2000.f, 0.f); Mark(TEXT("car_start")); Next(1); break;
		case 1: if (StepT >= 1.f) { Mark(TEXT("car_go")); Next(2); } break;
		case 2:
			I.Boost = 1.f;
			if (StepT >= 48.f) { Mark(TEXT("car_coast")); Note(FString::Printf(TEXT("car_launch: %.2f m/s after 48 s at full throttle"), V / 100.f)); Next(3); }
			break;
		case 3: if (StepT >= 2.f) { Mark(TEXT("car_brake")); Next(4); } break;
		case 4:
			I.Brake = V > 5.f ? 1.f : 0.f;
			if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(5); }
			break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_brake"))
	{
		// placed at 97, 40 and 28 m/s (just above 100 km/h, so the 100 km/h crossing is inside the braking), full brake each time
		// to a stop (SPEC 4.5: 97 -> 0, 40 -> 0, 100-0 km/h in 31 m +-3)
		static const float Speeds[3] = { 9700.f, 4000.f, 2800.f };
		static const TCHAR* Tok[3] = { TEXT("car_brake97"), TEXT("car_brake40"), TEXT("car_brake28") };
		const int32 K = Step / 3;
		if (K >= 3) return true;
		switch (Step % 3)
		{
		case 0: PlaceAt(-6000.f + 800.f * K, -2300.f, Speeds[K]); Mark(Tok[K]); Next(Step + 1); break;
		case 1:
			I.Brake = V > 5.f ? 1.f : 0.f;
			if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(Step + 1); }
			break;
		case 2: if (StepT >= 1.f) Next(Step + 1); break;
		}
	}
	else if (Scenario == TEXT("car_steer_probe"))
	{
		// up to 15 m/s, full right lock 3 s, full left 3 s, straight 1 s, handbrake + right + throttle 0.7 for 2 s, release with
		// the wheel straight 2 s, brake to a stop
		switch (Step)
		{
		case 0: PlaceAt(-6000.f, -2600.f, 0.f); Mark(TEXT("car_start")); Next(1); break;
		case 1: I.Boost = 0.6f; if (V >= 1500.f) { Mark(TEXT("car_steer_r")); Next(2); } break;
		case 2: I.Boost = 0.25f; I.Move.X = 1.f; if (StepT >= 3.f) { Mark(TEXT("car_steer_l")); Next(3); } break;
		case 3: I.Boost = 0.25f; I.Move.X = -1.f; if (StepT >= 3.f) { Mark(TEXT("car_steer_0")); Next(4); } break;
		case 4: I.Boost = 0.6f; if (StepT >= 1.f) { Mark(TEXT("car_handbrake")); Next(5); } break;
		case 5: I.Boost = 0.7f; I.Move.X = 1.f; I.Yaw = 1.f; if (StepT >= 2.f) { Mark(TEXT("car_release")); Next(6); } break;
		case 6: I.Boost = 0.3f; if (StepT >= 2.f) { Mark(TEXT("car_brake")); Next(7); } break;
		case 7: I.Brake = V > 5.f ? 1.f : 0.f; if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(8); } break;
		default: break;
		}
	}
	else if (Scenario.StartsWith(TEXT("car_corner_")))
	{
		// SPEC_LAMBO 4.5 car_corner_20/_40/_80: speed v held, a constant-radius circle R = v^2 / (1.15 g) to the LEFT for 8 s, then
		// to the RIGHT for 8 s (skidpad 1.15 g +- 0.05). Steer = the geometric angle atan(WB / R) over the lock + a radius-error
		// PD term (Tools/lambo sim: corner_sim.py in the 2A2 notes); map T at x -5 km, y -4 km (the nearest block is 2.4 km away)
		const float VWant = FCString::Atof(*Scenario.RightChop(11));
		const float Spd = V / 100.f;
		const FRJCarModel& K = C->RJMove()->Car;
		auto Follow = [&](float Dt2)
		{
			const FVector P = C->GetActorLocation();
			const float E = (FVector::Dist2D(P, GCarC) - GCarR * 100.f) / 100.f;   // m, + = outside
			const float DE = GCarErrInit && Dt2 > 0.f ? (E - GCarErr) / Dt2 : 0.f;
			GCarErr = E; GCarErrInit = true;
			const float Lock = K.SteerLock(Spd);
			const float D = FMath::Atan(K.P.WB / FMath::Max(GCarR, 1.f));
			I.Move.X = FMath::Clamp(GCarSide * (D / Lock + (0.02f * E + 0.05f * DE) / FMath::RadiansToDegrees(Lock)), -1.f, 1.f);
			CarHoldSpeed(I, Spd, VWant);
		};
		const FVector Fw = FRotator(0.f, C->GetActorRotation().Yaw, 0.f).Vector();
		const FVector Rt(-Fw.Y, Fw.X, 0.f);
		switch (Step)
		{
		case 0: PlaceAt(-5000.f, -4000.f, VWant * 100.f); Mark(TEXT("car_corner_start")); GCarR = VWant * VWant / (1.15f * 9.81f); Next(1); break;
		case 1:
			CarHoldSpeed(I, Spd, VWant);
			if (StepT >= 1.f)
			{
				GCarSide = -1.f; GCarC = C->GetActorLocation() - Rt * GCarR * 100.f; GCarErrInit = false;
				Note(FString::Printf(TEXT("car_corner: v %.1f m/s, R %.2f m, left circle centre %s"), VWant, GCarR, *GCarC.ToCompactString()));
				Mark(TEXT("car_corner_left")); Next(2);
			}
			break;
		case 2:
			Follow(Dt);
			if (StepT >= 8.f)
			{
				GCarSide = 1.f; GCarC = C->GetActorLocation() + Rt * GCarR * 100.f; GCarErrInit = false;
				Mark(TEXT("car_corner_right")); Next(3);
			}
			break;
		case 3: Follow(Dt); if (StepT >= 8.f) { Mark(TEXT("car_corner_end")); Next(4); } break;
		case 4: I.Brake = V > 5.f ? 1.f : 0.f; if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(5); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_slalom"))
	{
		// SPEC_LAMBO 4.5 car_slalom: 6 gates at 30 m/s. Cones every 40 m on a straight line (the first 60 m after the start), the car
		// passes them alternately 1.5 m to the RIGHT / LEFT (path y = 1.5 cos(pi (s - 60) / 40) from s 40 to 280 m, else 0), pure
		// pursuit with a look-ahead max(10 m, 0.4 v). Each gate crossing logs `car_gate:<k>:<lateral m, + = right of the cone>`;
		// the cones are visual only (NoCollision)
		const float Spd = V / 100.f;
		const FRJCarModel& K = C->RJMove()->Car;
		const float Lg = 40.f, A = 1.5f, S0 = 60.f; const int32 NG = 6;
		const FVector Rt0(-GCarF.Y, GCarF.X, 0.f);
		auto PathY = [&](float Sm) { return (Sm < S0 - Lg / 2.f || Sm > S0 + Lg * (NG - 0.5f)) ? 0.f : A * FMath::Cos(PI * (Sm - S0) / Lg); };
		auto Along = [&](const FVector& P) { return FVector::DotProduct(P - GCarC, GCarF) / 100.f; };
		switch (Step)
		{
		case 0:
			PlaceAt(-6000.f, -3000.f, 3000.f); Mark(TEXT("car_slalom_start"));
			GCarC = C->GetActorLocation(); GCarC.Z = BotStart.Z; GCarF = FRotator(0.f, C->GetActorRotation().Yaw, 0.f).Vector(); GCarGate = 0;
			for (int32 k = 0; k < NG; ++k)
			{
				const FVector Cone = GCarC + GCarF * (S0 + Lg * k) * 100.f;
				const float Gz = GroundZ(Cone, 3000.f, 20000.f);
				SpawnBox(FVector(Cone.X, Cone.Y, (Gz > -1e8f ? Gz : 0.f) + 40.f), FVector(15.f, 15.f, 40.f), TEXT("NoCollision"));
			}
			Next(1); break;
		case 1:
		{
			const FVector P = C->GetActorLocation();
			const float Sc = Along(P);
			const float Ld = FMath::Max(10.f, 0.4f * Spd);
			const float St = Sc + Ld;
			const FVector Tgt = GCarC + GCarF * St * 100.f + Rt0 * PathY(St) * 100.f;
			const FVector CF = FRotator(0.f, C->GetActorRotation().Yaw, 0.f).Vector();
			const FVector CR(-CF.Y, CF.X, 0.f);
			const FVector D = (Tgt - P) / 100.f;
			const float Lx = FVector::DotProduct(D, CF), Ly = FVector::DotProduct(D, CR);
			const float Al = FMath::Atan2(Ly, Lx);
			const float Kap = 2.f * FMath::Sin(Al) / FMath::Max(FMath::Sqrt(Lx * Lx + Ly * Ly), 0.1f);
			I.Move.X = FMath::Clamp(FMath::Atan(Kap * K.P.WB) / K.SteerLock(Spd), -1.f, 1.f);
			CarHoldSpeed(I, Spd, 30.f);
			if (GCarGate < NG && Sc >= S0 + Lg * GCarGate)
			{
				const float Lat = FVector::DotProduct((P - GCarC) / 100.f, Rt0);
				C->LastEventNames += FString::Printf(TEXT("car_gate:%d:%.3f "), GCarGate, Lat);
				++GCarGate;
			}
			if (Sc >= S0 + Lg * (NG + 1)) { Mark(TEXT("car_slalom_end")); Next(2); }
			break;
		}
		case 2: I.Brake = V > 5.f ? 1.f : 0.f; if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(3); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_drift_L") || Scenario == TEXT("car_drift_R"))
	{
		// SPEC_LAMBO 4.5 car_drift_L/_R: 35 m/s, handbrake + steer 2 s, release. The bot steers into the turn for 0.25 s, then holds
		// the slip near 22 deg with the stick (counter-steer when past it), throttle 0.6; release: stick centred, throttle 0.5 for
		// 3 s (rule 38: slip < 5 deg within 1.5 s); then brake to a stop
		const float Side = Scenario.EndsWith(TEXT("_R")) ? 1.f : -1.f;
		const FRJCarModel& K = C->RJMove()->Car;
		const float SlipIn = -FMath::RadiansToDegrees(K.Slip) * Side;   // + = sliding the way of the turn
		switch (Step)
		{
		case 0: PlaceAt(-6000.f, -4500.f, 3500.f); Mark(TEXT("car_drift_start")); Next(1); break;
		case 1: CarHoldSpeed(I, V / 100.f, 35.f); if (StepT >= 1.f) { Mark(TEXT("car_handbrake")); Next(2); } break;
		case 2:
			I.Yaw = 1.f; I.Boost = 0.6f;
			// (2B repair, after l2bRc1: the slide law turns the velocity faster, so the old gain (22 - slip) / 22 settled at 13-15 deg; the
			// bot's own target stays 22 deg, its gain is 1/8 per deg)
			I.Move.X = Side * (StepT < 0.25f ? 1.f : FMath::Clamp((22.f - SlipIn) / 8.f, -1.f, 1.f));
			if (StepT >= 2.f) { Mark(TEXT("car_release")); Next(3); }
			break;
		case 3: I.Boost = 0.5f; if (StepT >= 3.f) { Mark(TEXT("car_brake")); Next(4); } break;
		case 4: I.Brake = V > 5.f ? 1.f : 0.f; if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(5); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_drift_kb_L") || Scenario == TEXT("car_drift_kb_R"))
	{
		// 2A fix (rule 38 with player inputs, check_2a major 2): the keyboard is binary, so a player's drift is FULL lock. Twice:
		// (1) at 35 m/s: W + Space + A/D held 2 s, release Space and A/D (stick centred) with W kept 3 s; (2) placed at 20 m/s: the
		// same 2 s, then release everything (W too: lift-off) 3 s; then brake to a stop. Open loop: no input reads the car's state
		// after the press (the pre-roll holds the entry speed with the bot's analog throttle)
		const float Side = Scenario.EndsWith(TEXT("_R")) ? 1.f : -1.f;
		static const float Entry[2] = { 3500.f, 2000.f };
		const int32 K = Step / 4;
		if (K >= 2)
		{
			if (Step == 8) { I.Brake = V > 5.f ? 1.f : 0.f; if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(9); } }
			return true;
		}
		switch (Step % 4)
		{
		case 0: PlaceAt(-6000.f + 1500.f * K, -4700.f, Entry[K]); Mark(TEXT("car_drift_start")); Next(Step + 1); break;
		case 1: CarHoldSpeed(I, V / 100.f, Entry[K] / 100.f); if (StepT >= 1.f) { Mark(TEXT("car_handbrake")); Next(Step + 1); } break;
		case 2: I.Boost = 1.f; I.Yaw = 1.f; I.Move.X = Side; if (StepT >= 2.f) { Mark(TEXT("car_release")); Next(Step + 1); } break;
		case 3: I.Boost = K == 0 ? 1.f : 0.f; if (StepT >= 3.f) { Mark(TEXT("car_drift_end")); Next(Step + 1); } break;
		}
	}
	else if (Scenario == TEXT("car_drift_turn"))
	{
		// 2B repair (rule 38c): at 35 m/s W + Space + A held 3.5 s (keyboard: full lock left, full throttle, handbrake), then Space
		// and A released with W kept 3 s, then brake to a stop. Open loop after the press
		switch (Step)
		{
		case 0: PlaceAt(-6000.f, -4500.f, 3500.f); Mark(TEXT("car_drift_start")); Next(1); break;
		case 1: CarHoldSpeed(I, V / 100.f, 35.f); if (StepT >= 1.f) { Mark(TEXT("car_handbrake")); Next(2); } break;
		case 2: I.Boost = 1.f; I.Yaw = 1.f; I.Move.X = -1.f; if (StepT >= 3.5f) { Mark(TEXT("car_release")); Next(3); } break;
		case 3: I.Boost = 1.f; if (StepT >= 3.f) { Mark(TEXT("car_drift_end")); Next(4); } break;
		case 4: I.Brake = V > 5.f ? 1.f : 0.f; if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(5); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_slope_ramp"))
	{
		// 2A fix (4.5 car_slope, check_2a minor): spawned ramps on L_Test's floor (rotated RJ_World boxes, 12 m wide, the top face
		// crossing z 0 at the foot): (1) 20 deg: drive up at <= 8 m/s, stop 15 m up the face, hold 4 s with NO input (3.1 auto hold
		// on <= 20 deg); (2) 35 deg: 2B repair 2 (lead D52: a surface up to 60 deg): full throttle into it from 10 m/s, then it
		// climbs, stops and rolls back (rules_car slope35)
		static const float Deg[2] = { 20.f, 35.f };
		const int32 K = FMath::Min(Step / 10, 1);
		const float Yr = (K == 0 ? -6500.f : -6800.f) * 100.f, XFoot = -5800.f * 100.f;
		// (each face: top surface z = (x - Foot) tan(D); the 20 deg face gets a 6 m 10 deg lead-in, so the car meets two 10 deg
		// creases instead of one 20 deg step: l2afc3's sharp 0 -> 20 deg crease sank the front tyres 8.9 cm for 3 frames at the
		// suspension stop at 8.3 m/s while the chassis plane eased in (12 /s); a sharp crease is 2B's car_kerbs case)
		auto SpawnFace = [&](float D, float Yc, float Foot)
		{
			const float Th = FMath::DegreesToRadians(D), Lh = 3000.f, Wh = 600.f, Hh = 1000.f, Sf = -Lh + 500.f;
			const float Cz = -Hh * FMath::Cos(Th) - Sf * FMath::Sin(Th);
			const float Cx = Foot + Hh * FMath::Sin(Th) - Sf * FMath::Cos(Th);
			AActor* A = SpawnBox(FVector(Cx, Yc, Cz), FVector(Lh, Wh, Hh), TEXT("RJ_World"));
			if (A) A->SetActorRotation(FRotator(D, 0.f, 0.f));
		};
		auto SpawnRamp = [&](float D, float Yc)
		{
			const float Th = FMath::DegreesToRadians(D), Lh = 3000.f, Wh = 600.f, Hh = 1000.f, Sf = -Lh + 500.f;
			if (D < 30.f)
			{
				const float Lead = 600.f, T10 = FMath::Tan(FMath::DegreesToRadians(10.f));
				SpawnFace(10.f, Yc, XFoot - Lead);
				SpawnFace(D, Yc, XFoot - Lead * T10 / FMath::Tan(Th));   // meets the lead-in at x = XFoot
				Note(FString::Printf(TEXT("car_slope_ramp: %.0f deg face from x %.0f m (z %.2f m) after a 6 m 10 deg lead-in, y %.0f m"), D, XFoot / 100.f, Lead * T10 / 100.f, Yc / 100.f));
				return;
			}
			const float Cz = -Hh * FMath::Cos(Th) - Sf * FMath::Sin(Th);
			const float Cx = XFoot + Hh * FMath::Sin(Th) - Sf * FMath::Cos(Th);
			AActor* A = SpawnBox(FVector(Cx, Yc, Cz), FVector(Lh, Wh, Hh), TEXT("RJ_World"));
			if (A) A->SetActorRotation(FRotator(D, 0.f, 0.f));
			Note(FString::Printf(TEXT("car_slope_ramp: %.0f deg ramp, foot x %.0f m, y %.0f m, top %.1f m above the floor"), D, XFoot / 100.f, Yc / 100.f, (Lh - Sf) * FMath::Sin(Th) / 100.f));
		};
		const FVector P = C->GetActorLocation();
		switch (Step)
		{
		case 0:
			SpawnRamp(20.f, -6500.f * 100.f); SpawnRamp(35.f, -6800.f * 100.f);
			PlaceAt(XFoot / 100.f - 70.f, Yr / 100.f, 0.f);
			C->LastEventNames += TEXT("car_ramp:20 "); Mark(TEXT("car_slope_start")); Next(1); break;
		case 1: if (StepT >= 1.f) { Mark(TEXT("car_slope_up")); Next(2); } break;
		case 2: CarHoldSpeed(I, V / 100.f, 8.f); I.Brake = 0.f; if (P.X >= XFoot + 1500.f * FMath::Cos(FMath::DegreesToRadians(Deg[0]))) { Mark(TEXT("car_slope_stop")); Next(3); } break;
		case 3:
			I.Brake = V > 30.f ? 0.8f : 0.f;
			if (V <= 30.f && StepT > 0.3f) { Mark(TEXT("car_slope_hold")); Next(4); }
			break;
		case 4: if (StepT >= 4.f) { Mark(TEXT("car_slope_end")); Next(10); } break;
		case 10:
			PlaceAt(XFoot / 100.f - 40.f, Yr / 100.f, 1000.f);
			C->LastEventNames += TEXT("car_ramp:35 "); Mark(TEXT("car_climb_start")); Next(11); break;
		case 11: CarHoldSpeed(I, V / 100.f, 10.f); if (P.X >= XFoot - 1500.f) { Mark(TEXT("car_climb")); Next(12); } break;
		// 2B repair 2 (lead D52: slopes up to 60 deg are surfaces): full throttle into the 35 deg face for 1.5 s (it climbs: the crease
		// re-lays the velocity on the face, gravity slows it), then no input until it rolls back (moving down the face, > 2 m/s), 1 s
		// more of the roll, then a 0.8 brake (below the reverse pedal) to a stop
		case 12: I.Boost = 1.f; if (StepT >= 1.5f) { Mark(TEXT("car_climb_end")); Next(13); } break;
		case 13:
			if (FVector::DotProduct(C->GetVelocity(), C->GetActorForwardVector()) < -200.f) { Mark(TEXT("car_rollback")); Next(14); }
			else if (StepT > 8.f) { Mark(TEXT("car_no_rollback")); Next(14); }
			break;
		case 14: if (StepT >= 1.f) { Mark(TEXT("car_roll_brake")); Next(15); } break;
		case 15: I.Brake = 0.8f; if (V <= 30.f || StepT > 5.f) { Mark(TEXT("car_stopped")); Next(16); } break;
		case 16: I.Brake = 0.8f; break;   // (held: no auto hold on 35 deg)
		default: break;
		}
	}
	else if (Scenario.StartsWith(TEXT("car_face_")))
	{
		// 2B repair 3 (lead D54): spawned faces on L_Test's floor (a rotated RJ_World box, 12 m wide, its top face crossing z 0 at the
		// foot XFoot and running 55 m up the slope, as car_slope_ramp's). Tokens: car_face:<deg> on placing, car_face_on (throttle on the
		// face), car_face_coast, car_rollback, car_roll_brake, car_stopped.
		//  car_face_45 / _60: placed 58 m before the foot at 10 m/s (6 m lead-ins in 15 deg steps), speed held to the foot, full throttle 1 s (60: 1.5 s) on the face (rules_car
		//    face: dv/dt along the face = the flat drive - g sin a - resistances, never above the flat drive), then no input until it rolls
		//    back (> 2 m/s down the face), 1 s more, a 0.8 brake (below the reverse pedal) held to the end
		//  car_face_start35: placed AT REST on the 35 deg face 10 m up from the foot (dropped 0.33 m onto it), the 0.8 brake held 2 s,
		//    then full throttle 2.5 s from rest, then as above
		//  car_face_65: a 65 deg face (steeper than WalkableDeg 60: the 3.9 wall table) met square at 20 m/s (v_n = 20 sin 65 = 18.1:
		//    the deflect row), then the brake
		const float D = Scenario == TEXT("car_face_60") ? 60.f : (Scenario == TEXT("car_face_start35") ? 35.f : (Scenario == TEXT("car_face_65") ? 65.f : 45.f));
		// (CHANGED after r3s7: with the lead-in the creases cost nothing below v_n 6 m/s, so 45 / 60 run up at 10 m/s with 1 s of throttle
		// (the car stays on the 55 m face: 15 m/s and 1.5 s climbed 36 m and left the top) and brake at 0.85 as soon as they roll back
		// (a 1 s roll first reached 15 m/s down the 60 deg face, which a 0.8 brake can only slow by 1.45 m/s^2))
		const bool bSteep = D >= 45.f && D <= 60.f;
		const float V0 = Scenario == TEXT("car_face_65") ? 20.f : (bSteep ? 10.f : 15.f);
		const float Yc = -6600.f * 100.f, XFoot = -5800.f * 100.f;
		const FVector P = C->GetActorLocation();
		const float Th = FMath::DegreesToRadians(D);
		const float Dn = FVector::DotProduct(C->GetVelocity(), FVector(FMath::Cos(Th), 0.f, FMath::Sin(Th)));   // along the face (+ = up)
		switch (Step)
		{
		case 0:
		{
			const float Lh = 3000.f, Wh = 600.f, Hh = 1000.f, Sf = -Lh + 500.f;
			// (CHANGED after r3s6: the 45 / 60 deg faces get a 6 m lead-in at half the angle, as car_slope_ramp's 20 deg face has its 10
			// deg one: a sharp 0 -> 60 deg crease swung the chase arm into the face's foot, rules 39a / 39f; the face itself is unchanged)
			auto Face = [&](float Dd, float Foot)
			{
				const float Tt = FMath::DegreesToRadians(Dd);
				const float Cz = -Hh * FMath::Cos(Tt) - Sf * FMath::Sin(Tt);
				const float Cx = Foot + Hh * FMath::Sin(Tt) - Sf * FMath::Cos(Tt);
				AActor* A = SpawnBox(FVector(Cx, Yc, Cz), FVector(Lh, Wh, Hh), TEXT("RJ_World"));
				if (A) A->SetActorRotation(FRotator(Dd, 0.f, 0.f));
			};
			// (CHANGED after r3s11: lead-ins in 15 deg steps, 6 m each (45: 15, 30; 60: 15, 30, 45), ending at XFoot: one 22.5 / 30 deg
			// crease at 10 m/s still left a rear tyre 8-15 cm over the ground for 2-10 frames while the chassis plane turned; a sharp crease
			// is car_steps' case)
			const bool bLead = D >= 45.f && D <= 60.f;
			const int32 NLead = bLead ? FMath::RoundToInt(D / 15.f) - 1 : 0;
			float Xj = XFoot - 600.f * NLead, Zj = 0.f;
			for (int32 j = 1; j <= NLead; ++j)
			{
				const float Aj = 15.f * j, Tj = FMath::Tan(FMath::DegreesToRadians(Aj));
				Face(Aj, Xj - Zj / Tj);
				Xj += 600.f; Zj += 600.f * Tj;
			}
			Face(D, XFoot - Zj / FMath::Tan(Th));   // (the face meets the last lead-in at x = XFoot, z = Zj)
			Note(FString::Printf(TEXT("%s: %.0f deg face from x %.0f m (z %.2f m) after %d lead-in(s) of 6 m in 15 deg steps, y %.0f m"), *Scenario, D, XFoot / 100.f, Zj / 100.f, NLead, Yc / 100.f));
			C->LastEventNames += FString::Printf(TEXT("car_face:%.0f "), D);
			GCarErrInit = false;
			if (Scenario == TEXT("car_face_start35"))
			{
				const float X = XFoot + 1000.f * FMath::Cos(Th);
				const float Gz = GroundZ(FVector(X, Yc, 0.f), 5000.f, 200000.f);
				// (the capsule's sphere rests on the face with its centre r / cos a above the face under it: dropped 0.33 m onto it)
				const FVector Loc(X, Yc, (Gz > -1e8f ? Gz : 1000.f * FMath::Sin(Th)) + 87.f / FMath::Cos(Th) + 33.f);
				C->TestPlaceVehicle(Loc, 0.f, 0.f);
				BotStart = Loc; BotYaw = 0.f;
				Note(FString::Printf(TEXT("car_face_start35: placed at rest on the face at %s"), *Loc.ToCompactString()));
				Mark(TEXT("car_face_placed")); Next(1);
			}
			else { PlaceAt(XFoot / 100.f - 58.f, Yc / 100.f, V0 * 100.f); Mark(TEXT("car_face_start")); Next(5); }
			break;
		}
		// the start at rest: the brake holds it on the face, then full throttle from rest
		case 1: I.Brake = 0.8f; if (StepT >= 2.f) { Mark(TEXT("car_face_on")); Next(2); } break;
		case 2: I.Boost = 1.f; if (StepT >= 2.5f) { Mark(TEXT("car_face_coast")); Next(3); } break;
		// the run-up: speed held to the foot (a wall / crash face: to the touch), then full throttle on the face
		case 5:
			CarHoldSpeed(I, V / 100.f, V0); CarHoldLine(I, C, FVector(XFoot, Yc, 0.f), FVector(1.f, 0.f, 0.f), 0.2f);
			if (D > 60.f)
			{
				// (held to the foot, then no input: the wall / the crash takes it)
				if (P.X >= XFoot - 400.f) { Mark(TEXT("car_face_release")); Next(8); }
			}
			else if (P.X >= XFoot) { Mark(TEXT("car_face_on")); Next(6); }
			else if (StepT > 8.f) { Note(TEXT("never reached the face")); Next(4); }
			break;
		case 6: I.Boost = 1.f; if (StepT >= (D >= 60.f ? 1.5f : (bSteep ? 1.f : 1.5f))) { Mark(TEXT("car_face_coast")); Next(3); } break;   // (60: 1.5 s, r3s9: it stopped low on the face with the arm on the lead-in)
		case 3:
			if (Dn < -200.f) { Mark(TEXT("car_rollback")); Next(7); }
			else if (StepT > 10.f) { Mark(TEXT("car_no_rollback")); Next(7); }
			break;
		case 7: if (StepT >= (bSteep ? 0.f : 1.f)) { Mark(TEXT("car_roll_brake")); Next(4); } break;
		case 4: I.Brake = bSteep ? 0.85f : 0.8f; if (StepT > 0.2f && V <= 30.f && FMath::Abs(Dn) < 30.f) { Mark(TEXT("car_stopped")); Next(9); } break;
		case 9: I.Brake = bSteep ? 0.85f : 0.8f; break;
		// a wall / crash face: no input until it is over, then the brake (after a crash: 3 s after car_crash_end)
		case 8:
		{
			ARJCarCharacter* Car = Cast<ARJCarCharacter>(C);
			const bool bCr = C->RJMove()->bCarCrash || (Car && Car->CrashPhaseNow() > 0);
			if (bCr) { GCarErrInit = true; StepT = 0.f; break; }
			if (StepT >= (GCarErrInit ? 3.f : 1.5f)) { Mark(TEXT("car_brake")); Next(4); }
			break;
		}
		default: break;
		}
	}
	else if (Scenario == TEXT("car_crest") || Scenario == TEXT("car_crease_crash"))
	{
		// car_crease_crash (2B repair 3, lead D54: the crease crash row): the same 2.5 m wedge at 45 deg met square at 40 m/s (v_n = 40 sin
		// 45 = 28.3 >= 25 at 45 >= 25 deg): the crash, launched off the face's normal; the body flies onto the plateau (flat ground for
		// the crash's flight / tumble / recover). Then 3 s after the crash ends, the brake
		// 2B repair 3 (recheck_2b2 4: a crest at speed): a 20 deg ramp 2.5 m high onto a level plateau 120 m long (RJ_World boxes on
		// L_Test, the ramp's top edge = the plateau's). (1) 3 m/s over the crest: v_off = 3.19 sin 20 = 1.09 m/s <= the droop limit
		// sqrt(2 g 0.12) = 1.53: the wheels stay down, the crease turns the velocity onto the top with |v| kept; (2) 25 m/s: v_off ~8.3:
		// it takes off with its full velocity on the ramp's plane (ballistic, lands on the plateau). Tokens car_crest_pass:<k>, car_stopped
		const bool bCrash = Scenario == TEXT("car_crease_crash");
		const float RampDeg = bCrash ? 45.f : 20.f;
		const float Yc = -6600.f * 100.f, XFoot = -5800.f * 100.f, H = 250.f, Th = FMath::DegreesToRadians(RampDeg);
		const float XCrest = XFoot + H / FMath::Tan(Th);
		const FVector P = C->GetActorLocation();
		const int32 K = Step / 10;
		const float V0 = bCrash ? 40.f : (K == 0 ? 3.f : 25.f);   // (the bot holds the HORIZONTAL speed: 3 m/s = 3.19 along the 20 deg ramp, v_off 1.09)
		switch (Step % 10)
		{
		case 0:
		{
			if (K == 0)
			{
				// the ramp box: its top face crosses z 0 at XFoot (5 m of it below the floor) and ends at the crest (H / sin 20 along it)
				const float Hh = 1000.f, Lh = 0.5f * (H / FMath::Sin(Th) + 500.f), Sf = -Lh + 500.f;
				const float Cz = -Hh * FMath::Cos(Th) - Sf * FMath::Sin(Th);
				const float Cx = XFoot + Hh * FMath::Sin(Th) - Sf * FMath::Cos(Th);
				AActor* A = SpawnBox(FVector(Cx, Yc, Cz), FVector(Lh, 600.f, Hh), TEXT("RJ_World"));
				if (A) A->SetActorRotation(FRotator(RampDeg, 0.f, 0.f));
				SpawnBox(FVector(XCrest + 6000.f, Yc, H - 500.f), FVector(6000.f, 600.f, 500.f), TEXT("RJ_World"));
				Note(FString::Printf(TEXT("%s: %.0f deg ramp from x %.1f m to the crest x %.1f m (z %.1f m), plateau to x %.1f m"), *Scenario, RampDeg, XFoot / 100.f, XCrest / 100.f, H / 100.f, (XCrest + 12000.f) / 100.f));
				if (bCrash) C->LastEventNames += TEXT("car_face:45 ");
				GCarErrInit = false;
			}
			PlaceAt(XFoot / 100.f - (K == 0 && !bCrash ? 20.f : 70.f), Yc / 100.f, V0 * 100.f);
			if (!bCrash) C->LastEventNames += FString::Printf(TEXT("car_crest_pass:%d:%.0f "), K, V0);
			Next(bCrash ? 5 : Step + 1); break;
		}
		// the crease crash: the speed held to 4 m before the foot, then no input; 3 s after the crash ends, the brake
		case 5:
			CarHoldSpeed(I, V / 100.f, V0); CarHoldLine(I, C, FVector(XFoot, Yc, 0.f), FVector(1.f, 0.f, 0.f), 0.2f);
			if (P.X >= XFoot - 400.f) { Mark(TEXT("car_face_release")); Next(6); }
			break;
		case 6:
		{
			ARJCarCharacter* Car = Cast<ARJCarCharacter>(C);
			if (C->RJMove()->bCarCrash || (Car && Car->CrashPhaseNow() > 0)) { GCarErrInit = true; StepT = 0.f; break; }
			if (StepT >= (GCarErrInit ? 3.f : 1.5f)) { Mark(TEXT("car_brake")); Next(3); }
			break;
		}
		case 1:
			// speed held (also on the ramp) to the crest; in the air no input
			if (C->RJMove()->IsMovingOnGround()) { CarHoldSpeed(I, V / 100.f, V0); CarHoldLine(I, C, FVector(XFoot, Yc, 0.f), FVector(1.f, 0.f, 0.f), 0.2f); }
			if (P.X >= XCrest + 1000.f && C->RJMove()->IsMovingOnGround()) { Mark(TEXT("car_crest_over")); Next(Step + 1); }
			else if (StepT > 12.f) { Note(TEXT("never got over the crest")); Next(Step + 1); }
			break;
		case 2: if (StepT >= 1.f) { Mark(TEXT("car_brake")); Next(Step + 1); } break;
		case 3: I.Brake = V > 5.f ? 0.8f : 0.f; if ((V <= 5.f && StepT > 0.2f) || StepT > 6.f) { Mark(TEXT("car_stopped")); Next(Step + 1); } break;
		case 4: if (StepT >= 1.f && K == 0 && !bCrash) Next(10); break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_wheel_speeds"))
	{
		// 2A fix (4.4 'rim strobing', check_2a medium 5): placed at 5 / 20 / 60 / 97 m/s, speed held 3.5 s each; the chase camera is
		// turned 90 deg to the car's LEFT side by look input (1.5 deg per frame = 90 deg/s, then a +-0.02 deg dither that keeps
		// the rig from following back) so a 256 px crop sees the left wheels side on. Render with -rjshotevery=0.016667 (every
		// frame: the shown-rim cap divisor is 1, as in the 60 fps game)
		static const float Spd[4] = { 500.f, 2000.f, 6000.f, 9700.f };
		const int32 K = Step / 2;
		if (K >= 4)
		{
			if (Step == 8) { I.Brake = V > 5.f ? 1.f : 0.f; if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(9); } }
			return true;
		}
		if (Step % 2 == 0)
		{
			PlaceAt(-6000.f, -7200.f, Spd[K]);
			C->LastEventNames += FString::Printf(TEXT("car_wheel_speed:%.0f "), Spd[K] / 100.f);
			GCarSide = 0.f; Next(Step + 1);
		}
		else
		{
			CarHoldSpeed(I, V / 100.f, Spd[K] / 100.f);
			if (GCarSide < 90.f) { const float Dl = FMath::Min(1.5f, 90.f - GCarSide); I.Look.X = Dl; GCarSide += Dl; }
			else I.Look.X = (FMath::RoundToInt(StepT * 60.f) % 2) ? 0.02f : -0.02f;
			if (StepT >= 3.5f) { Mark(TEXT("car_wheel_speed_end")); Next(Step + 1); }
		}
	}
	else if (Scenario == TEXT("car_reverse"))
	{
		// SPEC_LAMBO 4.5 car_reverse: from a stop, brake held -> reverse (3.1: pedal > 0.9 held 0.25 s below 0.5 m/s), 3 s straight,
		// 5 s with the wheel at 0.6 right, then the throttle (the brake in reverse) to a stop, hold 2 s. The second half of 4.5
		// (reverse out of a wall after a deflect) needs the walls of 2B
		switch (Step)
		{
		case 0: PlaceAt(-6000.f, -5000.f, 0.f); Mark(TEXT("car_rev_start")); Next(1); break;
		case 1: if (StepT >= 1.f) { Mark(TEXT("car_rev_go")); Next(2); } break;
		case 2: I.Brake = 1.f; if (StepT >= 3.f) { Mark(TEXT("car_rev_turn")); Next(3); } break;
		case 3: I.Brake = 1.f; I.Move.X = 0.6f; if (StepT >= 5.f) { Mark(TEXT("car_rev_stop")); Next(4); } break;
		case 4: I.Boost = V > 5.f ? 1.f : 0.f; if (V <= 5.f && StepT > 0.2f) { Mark(TEXT("car_stopped")); Next(5); } break;
		case 5: if (StepT >= 2.f) { Mark(TEXT("car_rev_end")); Next(6); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_steer_sweep"))
	{
		// the wheel group bones' steer against the model: at 5 m/s (lock 28 deg) the stick sweeps a sine +-1 over 6 s, twice
		switch (Step)
		{
		case 0: PlaceAt(-6000.f, -5500.f, 500.f); Mark(TEXT("car_sweep_start")); Next(1); break;
		case 1: CarHoldSpeed(I, V / 100.f, 5.f); if (StepT >= 1.f) { Mark(TEXT("car_sweep")); Next(2); } break;
		case 2:
			CarHoldSpeed(I, V / 100.f, 5.f);
			I.Move.X = FMath::Sin(2.f * PI * StepT / 6.f);
			if (StepT >= 12.f) { Mark(TEXT("car_sweep_end")); Next(3); }
			break;
		case 3: I.Brake = V > 5.f ? 1.f : 0.f; if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(4); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_slope"))
	{
		// SPEC_LAMBO 4.5 car_slope [W]: L_World's Mountain start (test_starts.json, 13.5 deg): the steepest uphill heading whose
		// slope over +-8 m is <= 28 deg (walkable 30, 3.2) among 36 headings, drive up it at <= 8 m/s for 4 s, stop, hold 4 s (auto
		// hold <= 20 deg with no input, 3.1; steeper: brake 0.8, below the reverse switch). On map T it logs `car_slope_flat`
		switch (Step)
		{
		case 0:
		{
			FVector Loc; float Yaw = 0.f; bool bAir = false;
			if (bLTest || !FindTestStart(TEXT("Mountain"), Loc, Yaw, bAir))
			{
				Note(TEXT("car_slope: no Mountain start (map T): flat ground")); Mark(TEXT("car_slope_flat"));
				PlaceAt(-6000.f, -6000.f, 0.f); GCarR = 0.f; Next(1); break;
			}
			float Best = -1.f, BestYaw = Yaw;
			for (int32 k = 0; k < 36; ++k)
			{
				const float Yk = 10.f * k;
				const FVector Dk = FRotator(0.f, Yk, 0.f).Vector();
				const float Za = GroundZ(Loc - Dk * 800.f, 5000.f, 200000.f), Zb = GroundZ(Loc + Dk * 800.f, 5000.f, 200000.f);
				if (Za < -1e8f || Zb < -1e8f) continue;
				const float Sl = FMath::RadiansToDegrees(FMath::Atan2(Zb - Za, 1600.f));
				if (Sl <= 28.f && Sl > Best) { Best = Sl; BestYaw = Yk; }
			}
			const float Gz = GroundZ(Loc, 5000.f, 200000.f);
			Loc.Z = (Gz > -1e8f ? Gz : Loc.Z) + 300.f;
			C->TestPlaceVehicle(Loc, BestYaw, 0.f);
			BotStart = Loc; BotYaw = BestYaw; GCarR = Best;
			Note(FString::Printf(TEXT("car_slope: Mountain start %s, steepest uphill heading %.0f deg, slope %.2f deg over +-8 m"), *Loc.ToCompactString(), BestYaw, Best));
			C->LastEventNames += FString::Printf(TEXT("car_slope_deg:%.2f "), Best);
			Mark(TEXT("car_slope_start")); Next(1); break;
		}
		case 1: if (StepT >= 1.f) { Mark(TEXT("car_slope_up")); Next(2); } break;
		case 2: CarHoldSpeed(I, V / 100.f, 8.f); I.Brake = 0.f; if (StepT >= 4.f) { Mark(TEXT("car_slope_stop")); Next(3); } break;
		case 3:
			I.Brake = V > 30.f ? 0.8f : (GCarR > 20.f ? 0.8f : 0.f);
			if (V <= 30.f && StepT > 0.3f) { Mark(TEXT("car_slope_hold")); Next(4); }
			break;
		case 4: I.Brake = GCarR > 20.f ? 0.8f : 0.f; if (StepT >= 4.f) { Mark(TEXT("car_slope_end")); Next(5); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_ramp_jump"))
	{
		// SPEC_LAMBO 4.5 car_ramp_jump (map T): a spawned 10 deg ramp (30 m face, the lip 5.21 m up, 12 m wide, RJ_World) on L_Test at
		// y -7.4 km; placed 150 m before its foot at 40, then 60 m/s, speed held up the face (CarHoldSpeed), no input in the air (3.2:
		// no steering), 1.5 s rolling after the landing, then a brake to a stop. The take-off, flight and landing are the car's
		// (URJMovement::OnMovementModeChanged, ARJCarCharacter::Landed)
		static const float Spd[2] = { 40.f, 60.f };
		const float D = 10.f, Lr = 3000.f, XFoot = -5800.f * 100.f, Yc = -7400.f * 100.f;
		const int32 K = Step / 10;
		if (K >= 2) return true;
		const bool bAirNow = !C->RJMove()->IsMovingOnGround();
		switch (Step % 10)
		{
		case 0:
			if (K == 0)
			{
				const float Th = FMath::DegreesToRadians(D), Lh = 0.5f * Lr, Wh = 600.f, Hh = 300.f;
				const float Gz = GroundZ(FVector(XFoot, Yc, 0.f), 3000.f, 200000.f);
				const FVector Cn(XFoot + Lh * FMath::Cos(Th) + Hh * FMath::Sin(Th), Yc, (Gz > -1e8f ? Gz : 0.f) + Lh * FMath::Sin(Th) - Hh * FMath::Cos(Th));
				AActor* A = SpawnBox(Cn, FVector(Lh, Wh, Hh), TEXT("RJ_World"));
				if (A) A->SetActorRotation(FRotator(D, 0.f, 0.f));
				C->LastEventNames += FString::Printf(TEXT("car_ramp_deg:%.1f car_ramp_lip:%.3f:%.3f "), D, (XFoot + Lr * FMath::Cos(Th)) / 100.f, ((Gz > -1e8f ? Gz : 0.f) + Lr * FMath::Sin(Th)) / 100.f);
				Note(FString::Printf(TEXT("car_ramp_jump: %.0f deg ramp, foot x %.0f m, lip x %.2f m z %.3f m, y %.0f m"), D, XFoot / 100.f, (XFoot + Lr * FMath::Cos(Th)) / 100.f, ((Gz > -1e8f ? Gz : 0.f) + Lr * FMath::Sin(Th)) / 100.f, Yc / 100.f));
			}
			PlaceAt(XFoot / 100.f - 150.f, Yc / 100.f, Spd[K] * 100.f);
			C->LastEventNames += FString::Printf(TEXT("car_ramp_go:%.0f "), Spd[K]);
			Next(Step + 1); break;
		case 1:
			CarHoldSpeed(I, V / 100.f, Spd[K]);
			if (bAirNow && StepT > 0.5f) { Mark(TEXT("car_ramp_air")); Next(Step + 1); }
			else if (StepT > 12.f) { Note(TEXT("car_ramp_jump: never left the ground")); Next(Step + 3); }
			break;
		case 2: if (!bAirNow) { Mark(TEXT("car_ramp_landed")); Next(Step + 1); } else if (StepT > 8.f) Next(Step + 1); break;
		case 3: if (StepT >= 1.5f) { Mark(TEXT("car_brake")); Next(Step + 1); } break;
		case 4: I.Brake = V > 5.f ? 0.8f : 0.f; if (V <= 5.f) { Mark(TEXT("car_stopped")); Next(K * 10 + 10); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_steps"))
	{
		// 2B1 (SPEC_LAMBO 3.2 "kerbs step up (MaxStepHeight 30); stairs: risers <= 30 cm climb; taller = wall"), map T, spawned on L_Test
		// (RJ_World boxes 30 m wide across the lane, x from 30 m after the placement): (0) a 15 cm kerb 20 m long at 8 m/s square on:
		// up, along, down its far edge; (1) a 25 cm kerb the same at 6 m/s; (2) stairs: three 15 cm risers up 3 m apart, 6 m on top,
		// three down, at 5 m/s; (3) a 35 cm kerb
		// at 5 m/s: refused (a wall, 3.9 deflect); (4) a sharp 0 -> 20 deg crease at 8 m/s, stop on the face (2A fix open item)
		static const float Lane[5] = { -7600.f, -7650.f, -7700.f, -7750.f, -7800.f };
		static const float Spd[5] = { 8.f, 6.f, 5.f, 5.f, 8.f };
		static const TCHAR* Tok[5] = { TEXT("car_step_15"), TEXT("car_step_25"), TEXT("car_stairs"), TEXT("car_step_35"), TEXT("car_crease_20") };
		const float X0 = -6000.f * 100.f;
		const int32 K = Step / 10;
		if (K >= 5) return true;
		const float Yc = Lane[K] * 100.f;
		const FVector P = C->GetActorLocation();
		switch (Step % 10)
		{
		case 0:
		{
			if (K == 0)
			{
				for (int32 j = 0; j < 5; ++j)
				{
					const float Y = Lane[j] * 100.f, Gz0 = GroundZ(FVector(X0, Y, 0.f), 3000.f, 200000.f), Gz = Gz0 > -1e8f ? Gz0 : 0.f;
					const float XK = X0 + 3000.f;
					if (j == 0 || j == 1 || j == 3)
					{
						const float H = j == 0 ? 15.f : (j == 1 ? 25.f : 35.f);
						SpawnBox(FVector(XK + 1000.f, Y, Gz + 0.5f * H), FVector(1000.f, 1500.f, 0.5f * H), TEXT("RJ_World"));
					}
					else if (j == 2)
					{
						// nested boxes: up three 15 cm risers 3 m apart (treads longer than the 2.72 m wheelbase: one axle per riser), 6 m on top,
						// down three; box r spans x XK + 3 r .. XK + 24 - 3 r (m)
						for (int32 r = 0; r < 3; ++r)
						{
							const float H = 15.f * (r + 1), X1 = XK + 300.f * r, X2 = XK + 2400.f - 300.f * r;
							SpawnBox(FVector(0.5f * (X1 + X2), Y, Gz + 0.5f * H), FVector(0.5f * (X2 - X1), 1500.f, 0.5f * H), TEXT("RJ_World"));
						}
					}
					else
					{
						// the 20 deg face from z 0 at XK (a sharp crease), as car_slope_ramp's SpawnFace
						const float Th = FMath::DegreesToRadians(20.f), Lh = 3000.f, Wh = 1500.f, Hh = 1000.f, Sf = -Lh + 500.f;
						const float Cz = Gz - Hh * FMath::Cos(Th) - Sf * FMath::Sin(Th);
						const float Cx = XK + Hh * FMath::Sin(Th) - Sf * FMath::Cos(Th);
						AActor* A = SpawnBox(FVector(Cx, Y, Cz), FVector(Lh, Wh, Hh), TEXT("RJ_World"));
						if (A) A->SetActorRotation(FRotator(20.f, 0.f, 0.f));
					}
				}
				Note(TEXT("car_steps: kerbs 15 / 25 / 35 cm, stairs 3 x 15 cm up and down (3 m treads), a 20 deg crease; all from x -5970 m"));
			}
			PlaceAt(X0 / 100.f, Yc / 100.f, Spd[K] * 100.f);
			C->LastEventNames += FString(Tok[K]) + TEXT(" ");
			Next(Step + 1); break;
		}
		case 1:
			CarHoldSpeed(I, V / 100.f, Spd[K]);
			CarHoldLine(I, C, FVector(X0, Yc, 0.f), FVector(1.f, 0.f, 0.f));
			// on past the kerb set (30 + 20 m + 10 m after it; stairs: 26 m + 10 m; the 35 cm kerb: until refused; the crease: 12 m up)
			if ((K <= 1 && P.X > X0 + 6000.f) || (K == 2 && P.X > X0 + 6600.f) || (K == 4 && P.X > X0 + 4200.f) || (K == 3 && StepT > 7.f))
			{ Mark(TEXT("car_brake")); Next(Step + 1); }
			else if (StepT > 15.f) { Note(FString::Printf(TEXT("car_steps %s: timed out at x %.1f m"), Tok[K], P.X / 100.f)); Mark(TEXT("car_brake")); Next(Step + 1); }
			break;
		case 2: I.Brake = V > 5.f ? 0.8f : 0.f; if (V <= 5.f && StepT > 0.2f) { Mark(TEXT("car_stopped")); Next(Step + 1); } break;
		case 3: I.Brake = 0.8f; if (StepT >= 1.f) Next(K * 10 + 10); break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_kerbs"))
	{
		// SPEC_LAMBO 4.5 car_kerbs [W]: (A) a real city kerb (0.15 m sidewalk slab) at x -90 m, y -858 m (Tools/lambo/pick_2b1_spots.py
		// 'kerb': mid-way between two lamps on one kerb, road and sidewalk strips clear of props): on the road 6 m off the kerb, 45 deg
		// toward the sidewalk at 4 m/s, brake with the car centre 0.2 m past the kerb (stops ~0.7 m past it), hold 1 s, reverse back down onto the road;
		// (B) the Forest start (test_starts.json: 8.4 deg, an 80 m lane free of trunks): 10 m/s for 7 s, stop. On map T: logged, flat
		static const FVector2D Kerb(-90.f, -858.f);      // m, the kerb line, along yaw 180 (-X); the road at +Y
		const FVector P = C->GetActorLocation();
		switch (Step)
		{
		case 0:
		{
			if (bLTest) { Note(TEXT("car_kerbs: needs map W (L_World city kerbs)")); Mark(TEXT("car_kerbs_flat")); Next(99); break; }
			const FVector Loc(Kerb.X * 100.f + 600.f, Kerb.Y * 100.f + 600.f, 0.f);
			const float Gz = GroundZ(FVector(Loc.X, Loc.Y, 0.f), 3000.f, 200000.f);
			const float Gs = GroundZ(FVector(Kerb.X * 100.f - 100.f, Kerb.Y * 100.f - 150.f, 0.f), 3000.f, 200000.f);
			C->TestPlaceVehicle(FVector(Loc.X, Loc.Y, (Gz > -1e8f ? Gz : 0.f) + 300.f), -135.f, 400.f);
			BotStart = Loc; BotYaw = -135.f;
			C->LastEventNames += FString::Printf(TEXT("car_kerb_h:%.3f "), (Gs - Gz) / 100.f);
			Note(FString::Printf(TEXT("car_kerbs: road z %.3f m, sidewalk z %.3f m (kerb %.1f cm); 45 deg at 4 m/s"), Gz / 100.f, Gs / 100.f, Gs - Gz));
			Mark(TEXT("car_kerb_up")); Next(1); break;
		}
		case 1:
			CarHoldSpeed(I, V / 100.f, 4.f);
			CarHoldLine(I, C, BotStart, FRotator(0.f, -135.f, 0.f).Vector());
			// brake once the centre is 0.2 m past the kerb line (the capsule stepped up ~0.49 m before it); it stops ~0.7 m past it,
			// the leading corner ~3.3 m onto the 4 m sidewalk
			if (P.Y < Kerb.Y * 100.f - 20.f) { Mark(TEXT("car_brake")); Next(2); }
			else if (StepT > 6.f) { Note(TEXT("car_kerbs: never got up the kerb")); Mark(TEXT("car_brake")); Next(2); }
			break;
		case 2: I.Brake = V > 5.f ? 0.8f : 0.f; if (V <= 5.f && StepT > 0.2f) { Mark(TEXT("car_kerb_hold")); Next(3); } break;
		case 3: if (StepT >= 1.f) { Mark(TEXT("car_kerb_down")); Next(4); } break;
		case 4:
			I.Brake = 1.f;   // reverse (3.1: pedal > 0.9 held 0.25 s below 0.5 m/s), straight back
			if (P.Y > Kerb.Y * 100.f + 350.f || StepT > 7.f) { Mark(TEXT("car_rev_stop")); Next(5); }
			break;
		case 5: I.Boost = V > 5.f ? 1.f : 0.f; if (V <= 5.f && StepT > 0.2f) { Mark(TEXT("car_stopped")); Next(6); } break;
		case 6: if (StepT >= 1.f) Next(10); break;
		case 10:
		{
			FVector Loc; float Yaw = 0.f; bool bAir = false;
			if (!FindTestStart(TEXT("Forest"), Loc, Yaw, bAir)) { Note(TEXT("car_kerbs: no Forest start")); Next(99); break; }
			const float Gz = GroundZ(Loc, 5000.f, 200000.f);
			C->TestPlaceVehicle(FVector(Loc.X, Loc.Y, (Gz > -1e8f ? Gz : Loc.Z) + 300.f), Yaw, 0.f);
			BotStart = FVector(Loc.X, Loc.Y, 0.f); BotYaw = Yaw;
			Note(FString::Printf(TEXT("car_kerbs: Forest start %s yaw %.1f"), *Loc.ToCompactString(), Yaw));
			Mark(TEXT("car_forest")); Next(11); break;
		}
		case 11: CarHoldSpeed(I, V / 100.f, 10.f); CarHoldLine(I, C, BotStart, FRotator(0.f, BotYaw, 0.f).Vector()); if (StepT >= 8.f) { Mark(TEXT("car_brake")); Next(12); } break;
		case 12: I.Brake = V > 5.f ? 0.8f : 0.f; if (V <= 5.f && StepT > 0.2f) { Mark(TEXT("car_stopped")); Next(13); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_props"))
	{
		// SPEC_LAMBO 4.5 car_props [W] (spots: Tools/lambo/pick_2b1_spots.py, the first clear candidates from the Street start):
		// (A) the parked car_sedan at (-143.0, -856.66) m (RJ_PropSolid), its kerb lane clear 40 m behind it: placed 30 m behind it in
		// that lane heading into its tail (yaw -179.29) at 15 m/s (3.9 deflect) and 40 m behind it at 40 m/s (the crash row; until
		// 2B2's BeginCrash the deflect's numbers stop the car), no input to the contact, then brake; (B) a scrape along the row of 5
		// streetlights at y -858.6 m from x -70 m westward (RJ_Prop: the car scrapes THROUGH them, 3.2; see the status file for why
		// lamps stay RJ_Prop): on the sidewalk, the body's side line 0.3 m into the lamp posts' collision, 15 m/s, 14 s; (C) the parked
		// car_bus at (241.0, -841.2) m: past it in the lane 3.6 m beside it (yaw 0.24) at 15 m/s with the chase camera turned 90 deg
		// to the bus's side (the arm would reach into the bus: the car rig's RJ_PropSolid sweep pulls it in)
		static const FVector Sedan(-143.0f * 100.f, -856.6625f * 100.f, 0.f);
		static const float SedanYaw = -179.2918f;
		static const FVector LampLine(-70.f * 100.f, -858.6f * 100.f, 0.f);
		static const FVector BusLane(241.015f * 100.f, -844.7965f * 100.f, 0.f);
		static const float BusYaw = 0.2395f;
		const FVector P = C->GetActorLocation();
		auto PlaceOn = [&](const FVector& At, float Yaw, float SpeedCm)
		{
			const float Gz = GroundZ(FVector(At.X, At.Y, 0.f), 3000.f, 200000.f);
			C->TestPlaceVehicle(FVector(At.X, At.Y, (Gz > -1e8f ? Gz : 0.f) + 300.f), Yaw, SpeedCm);
			BotStart = FVector(At.X, At.Y, 0.f); BotYaw = Yaw;
		};
		if (bLTest && Step == 0) { Note(TEXT("car_props: needs map W (L_World props)")); Mark(TEXT("car_props_flat")); Next(99); return true; }
		const FVector SF = FRotator(0.f, SedanYaw, 0.f).Vector();
		switch (Step)
		{
		case 0: PlaceOn(Sedan - SF * 3000.f, SedanYaw, 1500.f); GCarSide = 0.f; Mark(TEXT("car_sedan_15")); Next(1); break;
		case 1:
			// the speed held to the contact (the hit at 15 m/s, 4.5), then no pedal
			CarHoldLine(I, C, Sedan, SF);
			if (FVector::DotProduct(Sedan - P, SF) > 600.f) CarHoldSpeed(I, V / 100.f, 15.f);   // released 1.2 m before the touch
			if (StepT > 0.2f && (V < 1000.f || StepT > 4.f)) { Mark(TEXT("car_brake")); Next(2); }
			break;
		case 2: I.Brake = V > 5.f ? 0.8f : 0.f; if ((V <= 5.f && StepT > 0.2f) || StepT > 4.f) { Mark(TEXT("car_stopped")); Next(3); } break;
		case 3: if (StepT >= 1.f) Next(4); break;
		case 4: PlaceOn(Sedan - SF * 4000.f, SedanYaw, 4000.f); GCarSide = 0.f; Mark(TEXT("car_sedan_40")); Next(5); break;
		case 5:
			CarHoldLine(I, C, Sedan, SF);
			if (FVector::DotProduct(Sedan - P, SF) > 600.f) CarHoldSpeed(I, V / 100.f, 40.f);
			if (StepT > 0.2f && (V < 2500.f || StepT > 3.f)) { Mark(TEXT("car_brake")); Next(6); }
			break;
		case 6:
			if (C->RJMove()->bCarCrash) { StepT = 0.f; break; }   // 2B2: the 40 m/s hit is the crash: wait for its end (car_crash_end)
			I.Brake = V > 5.f ? 0.8f : 0.f; if ((V <= 5.f && StepT > 0.2f) || StepT > 4.f) { Mark(TEXT("car_stopped")); Next(7); } break;
		case 7: if (StepT >= 1.f) Next(10); break;
		case 10:
		{
			// the lamp row runs along -X; the sidewalk is at -Y; the posts' box spans y -858.72 .. -855.5 (the arm side): the car centre
			// 0.25 + 1.177 - 0.30 m to the sidewalk side of the lamp line
			// 2B repair (critic_2b_world 2): the posts are solid for the car now (post-sized boxes, SpawnCarPoles): the car on the
			// post line 0.6 m to the road side of it, 30 m before the first post at 15 m/s: the post meets the front 0.6 m off the
			// centre (the 3.9 deflect, a yaw kick), then no pedal and a brake (the bot no longer drives through the row)
			const FVector At = LampLine + FVector(3000.f, 60.f, 0.f);
			PlaceOn(At, 180.f, 1500.f);
			Mark(TEXT("car_lamps")); Next(11); break;
		}
		case 11:
			if (StepT < 0.2f || V > 1000.f) { CarHoldSpeed(I, V / 100.f, 15.f); CarHoldLine(I, C, BotStart, FVector(-1.f, 0.f, 0.f), 0.2f); }
			if ((StepT > 0.5f && V < 1000.f) || StepT >= 14.f) { Mark(TEXT("car_brake")); Next(12); }
			break;
		case 12: I.Brake = V > 5.f ? 0.8f : 0.f; if ((V <= 5.f && StepT > 0.2f) || StepT > 4.f) { Mark(TEXT("car_stopped")); Next(13); } break;
		case 13: if (StepT >= 1.f) Next(20); break;
		case 20:
			PlaceOn(BusLane - FRotator(0.f, BusYaw, 0.f).Vector() * 6000.f, BusYaw, 1500.f);
			GCarSide = 0.f;
			Mark(TEXT("car_bus")); Next(21); break;
		case 21:
			CarHoldSpeed(I, V / 100.f, 15.f);
			CarHoldLine(I, C, BotStart, FRotator(0.f, BusYaw, 0.f).Vector(), 0.2f);
			// the camera to the bus's side (the bus is on the car's right): arm yaw = body yaw - 90 (the camera on the right looking left)
			// (1 deg per frame = 60 deg/s: with the body's own turn under rule 39's 120 deg/s)
			if (GCarSide < 90.f) { const float Dl = FMath::Min(1.f, 90.f - GCarSide); I.Look.X = -Dl; GCarSide += Dl; }
			else I.Look.X = (FMath::RoundToInt(StepT * 60.f) % 2) ? 0.02f : -0.02f;
			if (StepT >= 6.f) { Mark(TEXT("car_bus_end")); Next(23); }
			break;
		case 23:
			// the camera back behind the car before the stop (rule 39: below 2 m/s within 30 deg of behind the body)
			CarHoldSpeed(I, V / 100.f, 15.f);
			CarHoldLine(I, C, BotStart, FRotator(0.f, BusYaw, 0.f).Vector(), 0.2f);
			if (GCarSide > 0.f) { const float Dl = FMath::Min(1.f, GCarSide); I.Look.X = Dl; GCarSide -= Dl; }
			else if (StepT >= 2.f) { Mark(TEXT("car_brake")); Next(22); }
			break;
		case 22: I.Brake = V > 5.f ? 0.8f : 0.f; if (V <= 5.f && StepT > 0.2f) { Mark(TEXT("car_stopped")); Next(24); } break;   // (2B2: was Next(23), 2B1 open item)
		default: break;
		}
	}
	else if (Scenario == TEXT("car_water"))
	{
		// SPEC_LAMBO 4.5 car_water [W]: the Coast start (test_starts.json, the east beach 2.4 m above the water): the heading of 36 whose
		// ray reaches water >= 1 m deep soonest (water = the RJJet-channel surface above the RJGround bed), the car placed 40 m before
		// the water's edge on that heading at 15, then 40 m/s, speed held to the edge, no input in the water (drag 2 + 0.02 v^2 m/s^2,
		// A18), deeper than 0.6 m: the auto-unfold request (phase 4) / push-back; stopped: hold 1 s, reverse out 4 s, stop
		static const float Spd[2] = { 15.f, 40.f };
		const int32 K = Step / 10;
		if (K >= 2) return true;
		auto Depth = [&](const FVector& At) -> float
		{
			FCollisionQueryParams Q(SCENE_QUERY_STAT(RJBotWater), false, Pawn());
			FHitResult Wh, Gh;
			const bool bW = GetWorld()->LineTraceSingleByChannel(Wh, At + FVector(0.f, 0.f, 5000.f), At - FVector(0.f, 0.f, 20000.f), RJ_ECC_JET, Q);
			const bool bG = GetWorld()->LineTraceSingleByChannel(Gh, At + FVector(0.f, 0.f, 5000.f), At - FVector(0.f, 0.f, 20000.f), RJ_ECC_GROUND, Q);
			return (bW && bG && Wh.ImpactPoint.Z > Gh.ImpactPoint.Z + 5.f) ? float(Wh.ImpactPoint.Z - Gh.ImpactPoint.Z) / 100.f : 0.f;
		};
		switch (Step % 10)
		{
		case 0:
		{
			if (bLTest) { Note(TEXT("car_water: needs map W (the Coast start)")); Mark(TEXT("car_water_flat")); Next(99); break; }
			if (K == 0)
			{
				FVector Loc; float Yaw = 0.f; bool bAir = false;
				if (!FindTestStart(TEXT("Coast"), Loc, Yaw, bAir)) { Note(TEXT("car_water: no Coast start")); Next(99); break; }
				float Best = 1e9f, BestYaw = Yaw, BestEdge = 0.f;
				for (int32 k = 0; k < 36; ++k)
				{
					const FVector Dk = FRotator(0.f, 10.f * k, 0.f).Vector();
					float Edge = -1.f;
					for (float Sm = 2.f; Sm <= 200.f; Sm += 2.f)
					{
						const float Dp = Depth(FVector(Loc.X, Loc.Y, Loc.Z) + Dk * Sm * 100.f);
						if (Edge < 0.f && Dp > 0.05f) Edge = Sm;
						if (Dp >= 1.f) { if (Sm < Best) { Best = Sm; BestYaw = 10.f * k; BestEdge = Edge; } break; }
					}
				}
				GCarC = FVector(Loc.X, Loc.Y, 0.f); GCarF = FRotator(0.f, BestYaw, 0.f).Vector(); GCarR = BestEdge;
				Note(FString::Printf(TEXT("car_water: Coast %s: heading %.0f deg, water's edge %.0f m, 1 m deep at %.0f m"), *Loc.ToCompactString(), BestYaw, BestEdge, Best));
				C->LastEventNames += FString::Printf(TEXT("car_water_edge:%.0f "), BestEdge);
			}
			const FVector At = GCarC + GCarF * (GCarR - 40.f) * 100.f;
			const float Gz = GroundZ(FVector(At.X, At.Y, 0.f), 30000.f, 200000.f);
			C->TestPlaceVehicle(FVector(At.X, At.Y, (Gz > -1e8f ? Gz : 0.f) + 300.f), GCarF.Rotation().Yaw, Spd[K] * 100.f);
			BotStart = At; BotYaw = GCarF.Rotation().Yaw;
			C->LastEventNames += FString::Printf(TEXT("car_water_go:%.0f "), Spd[K]);
			Next(Step + 1); break;
		}
		case 1:
			CarHoldSpeed(I, V / 100.f, Spd[K]);
			CarHoldLine(I, C, BotStart, GCarF, 0.2f);
			if (Depth(C->GetActorLocation()) > 0.05f) { Mark(TEXT("car_in_water")); Next(Step + 1); }
			else if (StepT > 8.f) { Note(TEXT("car_water: never reached the water")); Next(Step + 2); }
			break;
		case 2: if ((V <= 5.f && StepT > 0.3f) || StepT > 8.f) { Mark(TEXT("car_water_stopped")); Next(Step + 1); } break;
		case 3: if (StepT >= 1.f) { Mark(TEXT("car_water_rev")); Next(Step + 1); } break;
		case 4: I.Brake = 1.f; if (StepT >= 4.f) { Mark(TEXT("car_rev_stop")); Next(Step + 1); } break;
		case 5: I.Boost = V > 5.f ? 1.f : 0.f; if ((V <= 5.f && StepT > 0.2f) || StepT > 3.f) { Mark(TEXT("car_stopped")); Next(K * 10 + 10); } break;
		default: break;
		}
	}
	else if (Scenario.StartsWith(TEXT("car_wall_")) || (Scenario.StartsWith(TEXT("car_crash_")) && Scenario != TEXT("car_crash_drop")))
	{
		// SPEC_LAMBO 4.5 car_wall_graze / car_wall_30 / car_crash_30 / _60 / _97 / car_crash_angle_60 (map T): a spawned RJ_World wall
		// (120 m long, 2 m thick, 6 m tall) on L_Test (x +2 km, y -6.0 .. -7.0 km: clear ground east of the other bots) whose face meets the car's path at alpha (90 = head-on); the car placed 80 m
		// before the hit line at the scenario speed heading +X, speed and line held until its leading box corner is within 1.5
		// frames of the face, then no input (the hit, the deflect or the crash runs on its own); after a crash: still 4 s after
		// car_crash_end (the camera's follow), after a deflect: 2 s, then a brake to a stop
		float Alpha = 90.f, Spd = 30.f, Ykm = -6.4f;
		if (Scenario == TEXT("car_wall_graze")) { Alpha = 10.f; Spd = 40.f; Ykm = -6.0f; }
		else if (Scenario == TEXT("car_wall_30")) { Alpha = 30.f; Spd = 40.f; Ykm = -6.2f; }
		else if (Scenario == TEXT("car_crash_30")) { Alpha = 90.f; Spd = 30.f; Ykm = -6.4f; }
		else if (Scenario == TEXT("car_crash_60")) { Alpha = 90.f; Spd = 60.f; Ykm = -6.6f; }
		else if (Scenario == TEXT("car_crash_97")) { Alpha = 90.f; Spd = 97.f; Ykm = -6.8f; }
		else if (Scenario == TEXT("car_crash_angle_60")) { Alpha = 60.f; Spd = 60.f; Ykm = -7.0f; }
		const float A = FMath::DegreesToRadians(Alpha);
		const FVector Pf(2000.f * 100.f, Ykm * 100000.f, 0.f);          // the face point on the car's path
		const FVector Nw(-FMath::Sin(A), FMath::Cos(A), 0.f);           // the face normal (toward the car)
		const FVector Fw(1.f, 0.f, 0.f);
		const FVector P = C->GetActorLocation();
		ARJCarCharacter* Car = Cast<ARJCarCharacter>(C);
		const bool bCr = C->RJMove()->bCarCrash || C->GetMode() == ERJMode::Crash;   // Lambo finish: the real car's crash is the robot's
		switch (Step)
		{
		case 0:
		{
			const float Gz = GroundZ(FVector(Pf.X, Pf.Y, 0.f), 3000.f, 200000.f);
			const float G = Gz > -1e8f ? Gz : 0.f;
			const float Th = 100.f, Lh = 6000.f, Hh = 300.f;
			AActor* W = SpawnBox(FVector(Pf.X, Pf.Y, G + Hh) - Nw * Th, FVector(Lh, Th, Hh), TEXT("RJ_World"));
			if (W) W->SetActorRotation(FRotator(0.f, Alpha, 0.f));
			C->LastEventNames += FString::Printf(TEXT("car_wall:%.1f:%.1f:%.1f:%.1f:%.4f:%.4f "), Alpha, Spd, Pf.X / 100.f, Pf.Y / 100.f, Nw.X, Nw.Y);
			Note(FString::Printf(TEXT("%s: wall alpha %.0f deg, face at (%.1f, %.1f) m, normal (%.3f, %.3f), speed %.0f m/s"), *Scenario, Alpha, Pf.X / 100.f, Pf.Y / 100.f, Nw.X, Nw.Y, Spd));
			PlaceAt(Pf.X / 100.f - 80.f, Ykm * 1000.f, Spd * 100.f);
			GCarErrInit = false; GCarSide = 0.f;
			Mark(TEXT("car_wall_go")); Next(1); break;
		}
		case 1:
		{
			const float Dist = FVector::DotProduct(P - Pf, Nw) - (240.f * FMath::Abs(FVector::DotProduct(C->GetActorForwardVector(), Nw)) + 117.7f * FMath::Abs(FVector::DotProduct(C->GetActorRightVector(), Nw)));
			CarHoldSpeed(I, V / 100.f, Spd);
			CarHoldLine(I, C, FVector(Pf.X, Pf.Y, 0.f), Fw, 0.2f);
			if (Dist < 1.5f * V * Dt + 30.f || bCr) { C->LastEventNames += FString::Printf(TEXT("car_wall_release:%.3f:%.2f "), V / 100.f, Dist); I.Boost = 0.f; I.Brake = 0.f; I.Move.X = 0.f; Next(2); }
			else if (StepT > 6.f) { Note(TEXT("never reached the wall")); Next(3); }
			break;
		}
		case 2:
			if (bCr || (Car && Car->CrashPhaseNow() > 0)) { GCarErrInit = true; break; }   // the crash runs on its own
			if (GCarErrInit && GCarSide == 0.f) { GCarSide = 1.f; StepT = 0.f; }          // the crash end restarts the wait's clock
			if (GCarErrInit) { if (StepT >= 4.f) { Mark(TEXT("car_after")); Next(3); } }
			else if (StepT >= 2.f) { Mark(TEXT("car_brake")); Next(3); }
			break;
		case 3: I.Brake = V > 5.f ? 0.8f : 0.f; if ((V <= 5.f && StepT > 0.2f) || StepT > 6.f) { Mark(TEXT("car_stopped")); Next(4); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_guns") || Scenario == TEXT("car_enemies"))
	{
		RunBotCarFight(C, Dt, I);
	}
	else if (Scenario == TEXT("car_crash_drop"))
	{
		// A7 (3.2 / 3.9): a spawned 40 m platform (100 x 30 m, RJ_World) on L_Test; the car placed on it 40 m before its edge at 20 m/s
		// heading +X, speed held to the edge, no input in the air: it lands 40 m lower at vz ~28 m/s > CarFatalLandVz (25) = the drop
		// crash; still 4 s after car_crash_end, then a brake to a stop
		const FVector Pc(3000.f * 100.f, -7400.f * 100.f, 0.f);
		const bool bCr = C->RJMove()->bCarCrash || C->GetMode() == ERJMode::Crash;   // Lambo finish: the robot's crash
		ARJCarCharacter* Car = Cast<ARJCarCharacter>(C);
		switch (Step)
		{
		case 0:
		{
			const float Gz = GroundZ(FVector(Pc.X, Pc.Y, 0.f), 3000.f, 200000.f);
			const float G = Gz > -1e8f ? Gz : 0.f;
			SpawnBox(FVector(Pc.X, Pc.Y, G + 2000.f), FVector(5000.f, 1500.f, 2000.f), TEXT("RJ_World"));
			C->TestPlaceVehicle(FVector(Pc.X + 1000.f, Pc.Y, G + 4000.f + 300.f), 0.f, 2000.f);
			GCarErrInit = false; GCarSide = 0.f;
			BotStart = FVector(Pc.X + 1000.f, Pc.Y, 0.f); BotYaw = 0.f;
			C->LastEventNames += FString::Printf(TEXT("car_drop_top:%.3f:%.3f "), (G + 4000.f) / 100.f, (Pc.X + 5000.f) / 100.f);
			Note(FString::Printf(TEXT("car_crash_drop: platform top %.1f m, edge x %.1f m"), (G + 4000.f) / 100.f, (Pc.X + 5000.f) / 100.f));
			Mark(TEXT("car_drop_go")); Next(1); break;
		}
		case 1:
			CarHoldSpeed(I, V / 100.f, 20.f);
			CarHoldLine(I, C, BotStart, FVector(1.f, 0.f, 0.f), 0.2f);
			if (!C->RJMove()->IsMovingOnGround()) { Mark(TEXT("car_drop_air")); Next(2); }
			else if (StepT > 6.f) { Note(TEXT("car_crash_drop: never left the platform")); Next(3); }
			break;
		case 2:
			if (bCr || (Car && Car->CrashPhaseNow() > 0)) { GCarErrInit = true; break; }
			if (GCarErrInit && GCarSide == 0.f) { GCarSide = 1.f; StepT = 0.f; }
			if (GCarErrInit && StepT >= 4.f) { Mark(TEXT("car_after")); Next(3); }
			else if (!GCarErrInit && StepT > 8.f) { Note(TEXT("car_crash_drop: no crash")); Next(3); }
			break;
		case 3: I.Brake = V > 5.f ? 0.8f : 0.f; if ((V <= 5.f && StepT > 0.2f) || StepT > 6.f) { Mark(TEXT("car_stopped")); Next(4); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_drop_roof"))
	{
		// 2B repair (the 15-25 m/s landing band, 3.2 bottomed-out row): six spawned platforms on L_Test (100 x 30 m, RJ_World) 12 / 20 /
		// 29 m high, the car placed on each 40 m before its edge at 20 or 40 m/s heading +X, speed and line held to the edge, no input
		// in the air: it lands at vz ~15 / 20 / 24 m/s (< CarFatalLandVz 25: a landing, not a crash), 1.5 s on, then a brake to a stop
		static const float Hm[6] = { 12.f, 20.f, 29.f, 12.f, 20.f, 29.f }, Sp[6] = { 20.f, 20.f, 20.f, 40.f, 40.f, 40.f };
		const int32 K = Step / 10;
		if (K >= 6) return true;
		const FVector Pc(4500.f * 100.f, (-5000.f - 400.f * float(K)) * 100.f, 0.f);
		switch (Step % 10)
		{
		case 0:
		{
			const float Gz = GroundZ(FVector(Pc.X, Pc.Y, 0.f), 3000.f, 200000.f);
			const float G = Gz > -1e8f ? Gz : 0.f;
			const float H = Hm[K] * 100.f;
			SpawnBox(FVector(Pc.X, Pc.Y, G + 0.5f * H), FVector(5000.f, 1500.f, 0.5f * H), TEXT("RJ_World"));
			C->TestPlaceVehicle(FVector(Pc.X + 1000.f, Pc.Y, G + H + 300.f), 0.f, Sp[K] * 100.f);
			BotStart = FVector(Pc.X + 1000.f, Pc.Y, 0.f); BotYaw = 0.f;
			C->LastEventNames += FString::Printf(TEXT("car_droproof:%.0fm_%.0fms:%.3f:%.3f "), Hm[K], Sp[K], (G + H) / 100.f, (Pc.X + 5000.f) / 100.f);
			Next(Step + 1); break;
		}
		case 1:
			CarHoldSpeed(I, V / 100.f, Sp[K]);
			CarHoldLine(I, C, BotStart, FVector(1.f, 0.f, 0.f), 0.2f);
			if (!C->RJMove()->IsMovingOnGround()) { Mark(TEXT("car_drop_air")); Next(Step + 1); }
			else if (StepT > 6.f) { Note(TEXT("car_drop_roof: never left the platform")); Next(Step + 3); }
			break;
		case 2:
			if (C->RJMove()->IsMovingOnGround() && StepT > 0.2f) { Mark(TEXT("car_drop_landed")); Next(Step + 1); }
			else if (StepT > 8.f) { Note(TEXT("car_drop_roof: never landed")); Next(Step + 1); }
			break;
		case 3: if (StepT >= 1.5f || C->RJMove()->bCarCrash) Next(Step + 1); break;
		case 4:
			if (C->RJMove()->bCarCrash) break;
			I.Brake = V > 5.f ? 0.8f : 0.f;
			if ((V <= 5.f && StepT > 0.2f) || StepT > 8.f) { Mark(TEXT("car_stopped")); Next(10 * (K + 1)); }
			break;
		default: break;
		}
	}
	else if (Scenario.StartsWith(TEXT("car_ram_")))
	{
		// SPEC_LAMBO 4.5 car_ram_15 / _40 / _60 (map T, A4): a standing dummy enemy robot (ARJEnemy, bDummy, as the combat bots) spawned
		// on L_Test facing the car; the car placed 70 m before it at the scenario speed, its line held so the enemy's centre is D to
		// the side (0 = square; glancing = the enemy capsule overlapping the body's side by 8 cm), speed held to 1.5 frames before
		// the touch, then no input; 2 s, brake to a stop (after a crash: 4 s after car_crash_end). _60 runs glancing, then square
		struct FPart { float Spd; float Side; };
		static const FPart P15[1] = { { 15.f, 0.f } }, P40[1] = { { 40.f, 1.f } }, P60[2] = { { 60.f, 1.f }, { 60.f, 0.f } };
		const FPart* Parts = Scenario == TEXT("car_ram_15") ? P15 : (Scenario == TEXT("car_ram_40") ? P40 : P60);
		const int32 NParts = Scenario == TEXT("car_ram_60") ? 2 : 1;
		const int32 K = Step / 10;
		if (K >= NParts) return true;
		const FPart Pt = Parts[K];
		const float Yl = (-7200.f - 200.f * K) * 100.f;   // the car's line
		const FVector Pe0(2000.f * 100.f, Yl, 0.f);
		const bool bCr = C->RJMove()->bCarCrash || C->GetMode() == ERJMode::Crash;   // Lambo finish: the robot's crash
		ARJCarCharacter* Car = Cast<ARJCarCharacter>(C);
		ARJCharacter* E = Dummy.Get();
		switch (Step % 10)
		{
		case 0:
		{
			const float Gz = GroundZ(FVector(Pe0.X, Pe0.Y, 0.f), 3000.f, 200000.f);
			const float G = Gz > -1e8f ? Gz : 0.f;
			const URJTuning& Tu = URJTuning::Get();
			const float R = Tu.CapsuleRadius;
			const float Side = Pt.Side > 0.f ? 117.7f + R - 8.f : 0.f;
			const FVector Pe(Pe0.X, Pe0.Y + Side, G + Tu.CapsuleHalfHeight + 5.f);
			FActorSpawnParameters SP; SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			ARJEnemy* D = GetWorld()->SpawnActor<ARJEnemy>(ARJEnemy::StaticClass(), Pe, FRotator(0.f, 180.f, 0.f), SP);
			if (D) { D->bDummy = true; D->Revive(Pe, 180.f, false, 0.f); }
			Dummy = D;
			C->LastEventNames += FString::Printf(TEXT("car_ram_go:%.0f:%.1f:%.1f "), Pt.Spd, Side, R);
			Note(FString::Printf(TEXT("%s part %d: dummy %s at (%.1f, %.1f) m, side %.1f cm, capsule r %.0f, speed %.0f m/s"), *Scenario, K, D ? *D->GetName() : TEXT("none"), Pe.X / 100.f, Pe.Y / 100.f, Side, R, Pt.Spd));
			PlaceAt(Pe0.X / 100.f - 70.f, Yl / 100.f, Pt.Spd * 100.f);
			GCarErrInit = false; GCarSide = 0.f;
			Next(Step + 1); break;
		}
		case 1:
		{
			const float R = URJTuning::Get().CapsuleRadius;
			const float Dist = (E ? float(E->GetActorLocation().X) : Pe0.X) - float(C->GetActorLocation().X) - 240.f - R;
			CarHoldSpeed(I, V / 100.f, Pt.Spd);
			CarHoldLine(I, C, Pe0, FVector(1.f, 0.f, 0.f), 0.2f);
			if (Dist < 1.5f * V * Dt + 30.f || bCr) { C->LastEventNames += FString::Printf(TEXT("car_ram_release:%.3f:%.2f "), V / 100.f, Dist); I.Boost = 0.f; I.Brake = 0.f; I.Move.X = 0.f; Next(Step + 1); }
			else if (StepT > 8.f) { Note(TEXT("never reached the enemy")); Next(Step + 2); }
			break;
		}
		case 2:
			if (bCr || (Car && Car->CrashPhaseNow() > 0)) { GCarErrInit = true; break; }
			if (GCarErrInit && GCarSide == 0.f) { GCarSide = 1.f; StepT = 0.f; }
			if (GCarErrInit ? StepT >= 4.f : StepT >= 2.f) { Mark(TEXT("car_brake")); Next(Step + 1); }
			break;
		case 3: I.Brake = V > 5.f ? 0.8f : 0.f; if ((V <= 5.f && StepT > 0.2f) || StepT > 6.f) { Mark(TEXT("car_stopped")); Next(Step + 1); } break;
		case 4: if (StepT >= 1.f) Next(K * 10 + 10); break;
		default: break;
		}
	}
	return true;
}

// ================================================================================================ Lambo finish (world role)
// car_guns (A9): a standing dummy enemy robot 120 m ahead, an RJ_World wall 260 m ahead; the car in Drive at rest facing them: 2 s of
// guns at rest, then 15 m/s toward them with 1 s bursts until the dummy is down and 1.5 s more (the rounds fly on to the wall: no metal
// hit after the kill), a missile at the wall, a stop, then three hits taken from the right (the MeshPivot jolt <= 1.5 deg, 0.15 s).
// car_enemies (SPEC_LAMBO 4.5, B7): 4 enemies (2 robots 45 / 65 m ahead on foot, 2 jets 1.2 km out engaging): 20 s as the car robot on
// foot (aim + blaster bursts at the nearest robot, walk in and punch it within 10 m), then the run and the fold, 20 s driving a wide
// circle at up to ~90 m/s with gun bursts; the enemies shoot the car (lead_miss tokens), never punch it.
void ARJGameMode::RunBotCarFight(ARJCharacter* C, float Dt, FRJInput& I)
{
	auto Next = [this](int32 S) { Step = S; StepT = 0.f; };
	auto Mark = [C](const FString& Tok) { C->LastEventNames += Tok + TEXT(" "); };
	const ERJMode M = C->GetMode();
	const float V = C->GetVelocity().Size2D();
	CarCaseT += Dt;
	if (Scenario == TEXT("car_guns"))
	{
		const FVector B(-5000.f * 100.f, -3600.f * 100.f, 0.f);
		ARJCharacter* E = Dummy.Get();
		switch (Step)
		{
		case 0:
		{
			const float Gz = GroundZ(B, 3000.f, 200000.f);
			const float G = Gz > -1e8f ? Gz : 0.f;
			const URJTuning& Tu = URJTuning::Get();
			const FVector Pe(B.X + 12000.f, B.Y, G + Tu.CapsuleHalfHeight + 5.f);
			FActorSpawnParameters SP; SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			ARJEnemy* D = GetWorld()->SpawnActor<ARJEnemy>(ARJEnemy::StaticClass(), Pe, FRotator(0.f, 180.f, 0.f), SP);
			if (D) { D->bDummy = true; D->Revive(Pe, 180.f, false, 0.f); }
			Dummy = D;
			SpawnBox(FVector(B.X + 26000.f, B.Y, G + 600.f), FVector(100.f, 3000.f, 600.f), TEXT("RJ_World"));
			C->TestPlaceVehicle(FVector(B.X, B.Y, G + 300.f), 0.f, 0.f);
			BotStart = FVector(B.X, B.Y, G); BotYaw = 0.f;
			Mark(FString::Printf(TEXT("car_guns_go:%s:%.1f:%.1f:%.1f car_guns_missiles:%d"), D ? *D->GetName() : TEXT("none"), Pe.X, Pe.Y, Pe.Z, C->Tu().bMissiles ? 1 : 0));
			Next(1);
			break;
		}
		case 1:   // guns at rest
			I.Fire = StepT > 0.3f ? 1.f : 0.f;
			if (StepT >= 2.3f) { Mark(TEXT("car_guns_drive")); Next(2); }
			break;
		case 2:   // toward the dummy at 15 m/s, 1 s bursts
			CarHoldSpeed(I, V / 100.f, 15.f);
			CarHoldLine(I, C, BotStart, FVector(1.f, 0.f, 0.f), 0.2f);
			I.Fire = FMath::Fmod(StepT, 1.5f) < 1.f ? 1.f : 0.f;
			if (E && E->IsDead()) { Mark(TEXT("car_guns_kill")); Next(3); }
			else if (StepT > 12.f) { Mark(TEXT("car_guns_nokill")); Next(3); }
			break;
		case 3:   // 1.5 s more fire after the kill: the rounds fly through where it stood, on to the wall
			CarHoldSpeed(I, V / 100.f, 12.f);
			CarHoldLine(I, C, BotStart, FVector(1.f, 0.f, 0.f), 0.2f);
			I.Fire = 1.f;
			if (StepT >= 1.5f) { Mark(TEXT("car_guns_missile")); I.bMissileEdge = true; Next(4); }
			break;
		case 4: I.Brake = V > 5.f ? 0.8f : 0.f; if (V <= 5.f && StepT > 1.f) { Mark(TEXT("car_guns_stopped")); Next(5); } else if (StepT > 6.f) Next(5); break;
		case 5:   // three hits from the right side, 0.4 s apart
			if (StepT >= 0.4f * float(Sub + 1) && Sub < 3)
			{
				++Sub;
				C->Combat->ApplyDamage(5.f, nullptr, C->GetActorRightVector());
				Mark(FString::Printf(TEXT("car_guns_hit:%d"), Sub));
			}
			if (StepT >= 2.f) { Mark(TEXT("car_guns_done")); Next(6); }
			break;
		default: break;
		}
		return;
	}
	// ---- car_enemies
	const FVector B(-4000.f * 100.f, 2000.f * 100.f, 0.f);
	auto Dir = [this]() -> ARJEnemyDirector*
	{
		if (!Director)
		{
			FActorSpawnParameters P; P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			Director = GetWorld()->SpawnActor<ARJEnemyDirector>(ARJEnemyDirector::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, P);
			Director->Setup(0, true);
			Director->Activate();
		}
		return Director;
	};
	auto Gz0 = [this, &B]() { const float Gz = GroundZ(B, 3000.f, 200000.f); return Gz > -1e8f ? Gz : 0.f; };
	// the view onto a target robot (close by: the yaw from the robot itself, the punch picks its target along it; far: the camera's)
	auto LookAt = [C, Dt](const ARJCharacter* Tg, float Dist)
	{
		const FVector From = (C->P46CamLoc.IsNearlyZero() || Dist < 1500.f) ? C->GetActorLocation() : C->P46CamLoc;
		const FRotator Want = (Tg->GetActorLocation() + FVector(0.f, 0.f, 150.f) - From).Rotation();
		const FRotator Cur = C->GetBotCamRot();
		const float Mx = 140.f * Dt;
		C->SetBotCamRot(Cur.Yaw + FMath::Clamp(FRotator::NormalizeAxis(Want.Yaw - Cur.Yaw), -Mx, Mx), Cur.Pitch + FMath::Clamp(FRotator::NormalizeAxis(Want.Pitch - Cur.Pitch), -Mx, Mx));
	};
	ARJCharacter* Dm = Dummy.Get();
	// the fighter (robot 1) and the nearest live enemy robot on foot (the Drive phase's gun target)
	ARJEnemy* Fighter = nullptr; ARJEnemy* Near = nullptr; float ND = 1e12f;
	if (Director)
		for (const TObjectPtr<ARJEnemy>& E : Director->Enemies)
			if (E && !E->IsDead() && !E->bParked && !E->IsVehicleForm() && E->GetMode() != ERJMode::Fold)
			{
				if (!Fighter) Fighter = E;
				const float D = FVector::Dist2D(E->GetActorLocation(), C->GetActorLocation());
				if (D < ND) { ND = D; Near = E; }
			}
	if (Dm && !Dm->IsDead())
	{
		const float D = FVector::Dist2D(Dm->GetActorLocation(), C->GetActorLocation());
		if (D < ND) { ND = D; Near = Cast<ARJEnemy>(Dm); }
	}
	switch (Step)
	{
	case 0:
	{
		// the car robot at B facing +X; a standing dummy 8 m robot 12 m ahead (it takes the car robot's combos, never hits back)
		const float G = Gz0();
		C->TestPlaceRobot(FVector(B.X, B.Y, G + C->GroundStartZ()), 0.f, 0.f);
		const URJTuning& Tu = URJTuning::Get();
		const FVector Pe(B.X + 1200.f, B.Y, G + Tu.CapsuleHalfHeight + 5.f);
		FActorSpawnParameters SP; SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		ARJEnemy* D = GetWorld()->SpawnActor<ARJEnemy>(ARJEnemy::StaticClass(), Pe, FRotator(0.f, 180.f, 0.f), SP);
		if (D) { D->bDummy = true; D->Revive(Pe, 180.f, false, 0.f); }
		Dummy = D;
		Dir()->bNoAutoRespawn = true;
		Sub = 0; SwBotT = -100.f; DummyUpT = 0.f;
		Mark(TEXT("car_enemies_go"));
		Next(1);
		break;
	}
	case 1:
		// 12 s: the car robot's combos on the dummy (run in, walk the last 9 m, three taps; the next combo >= 4 s later with the
		// dummy standing: its knockdown and the two-shot after the 3rd hit are seen)
		if (Dm && !Dm->IsDead())
		{
			const float D = FVector::Dist2D(Dm->GetActorLocation(), C->GetActorLocation());
			LookAt(Dm, D);
			float Ct = CarCaseT - SwBotT;
			DummyUpT = Dm->IsDowned() ? 0.f : DummyUpT + Dt;
			// (the combo starts within 4.2 m of the dummy's centre: the jab's lunge reaches the arrival point, ~3 m, by its hit frame;
			// the dummy on its feet >= 2 s: past its 1.5 s get-up invulnerability, so the 3rd hit knocks it down again)
			if (Ct >= 4.f && D <= 420.f && DummyUpT >= 2.f && StepT < 10.5f && C->GetMode() == ERJMode::Robot) { SwBotT = CarCaseT; Ct = 0.f; ++Sub; Mark(FString::Printf(TEXT("car_enemies_combo:%d"), Sub)); }
			// (walking in; no walk for 3.2 s after a combo's start: the 3rd hit's two-shot holds 1.5 s, the knockdown is seen; rule 26)
			if (Ct >= 3.2f && D > 420.f) { I.Move.Y = 0.7f; I.bWalk = D < 900.f; }
			if (Ct < 1.2f && ((Ct < Dt * 0.5f) || (Ct >= 0.35f && Ct < 0.35f + Dt) || (Ct >= 0.7f && Ct < 0.7f + Dt))) I.bMeleeEdge = true;
		}
		if (StepT >= 12.f && CarCaseT - SwBotT >= 3.4f)   // (the last combo's knockdown seen: >= 2 s after its 3rd hit)
		{
			// the dummy leaves; the fighter: an 8 m enemy robot 14 m ahead of the car robot, facing it, fighting (walks in, punch
			// combos, the blaster further out); the car robot faces it, so its knockdowns come from the front (a knockdown turns the
			// body to the hit at once: the jet's knockdown path)
			if (Dm) { Dm->Destroy(); Dummy = nullptr; Dm = nullptr; }
			const float G = Gz0();
			const FVector Fw = FRotator(0.f, C->GetActorRotation().Yaw, 0.f).Vector();
			const FVector L(C->GetActorLocation().X + Fw.X * 1400.f, C->GetActorLocation().Y + Fw.Y * 1400.f, G + 405.f);
			if (ARJEnemy* E = Dir()->SpawnOne(2, L, C->GetActorRotation().Yaw + 180.f, false, 0.f))
				if (ARJEnemyController* EC = Cast<ARJEnemyController>(E->GetController())) { EC->Home = C->GetActorLocation(); EC->SetState(ERJEnemyState::RobotFight); }
			Mark(TEXT("car_enemies_fighter"));
			Next(2);
		}
		break;
	case 2:
		// 7 s: the fighter's combos on the car robot, which stands facing it (it is not punched while it lies on the ground)
		if (Fighter) LookAt(Fighter, FVector::Dist2D(Fighter->GetActorLocation(), C->GetActorLocation()));
		if (StepT >= 7.f) { Mark(TEXT("car_enemies_blaster")); Next(3); }
		break;
	case 3:
		// 5 s: the car robot's blaster at the fighter (aim + bursts)
		if (ARJCharacter* Tg = Fighter)
		{
			LookAt(Tg, FVector::Dist2D(Tg->GetActorLocation(), C->GetActorLocation()));
			// (aim + fire only on its feet: a knocked-down robot's aim view is not up)
			if (C->GetMode() == ERJMode::Robot)
			{
				I.bAim = true;
				I.Fire = FMath::Fmod(StepT, 1.6f) < 1.f ? 1.f : 0.f;
			}
		}
		if (StepT >= 5.f || C->GetMode() == ERJMode::Dead) { Mark(TEXT("car_enemies_fold")); Next(4); }
		break;
	case 4:
		// run away from the fight (-X) and fold at the band; two enemy jets come in (JetEngage) for the Drive phase
		if (StepT < Dt * 1.5f)
		{
			SwBotT = CarCaseT;
			const float G = Gz0();
			for (int32 k = 0; k < 2; ++k)
			{
				const FVector L(B.X + (k == 0 ? 60000.f : -45000.f), B.Y + (k == 0 ? 15000.f : -30000.f), G + 30000.f);
				if (ARJEnemy* E = Dir()->SpawnOne(0, L, k == 0 ? 180.f : 30.f, true, 9000.f))
					if (ARJEnemyController* EC = Cast<ARJEnemyController>(E->GetController())) { EC->Home = FVector(B.X, B.Y, G); EC->SetState(ERJEnemyState::JetEngage); }
			}
		}
		{
			// a walk that turns round to 180 (the view at 90 deg/s, the body follows its walk: no standing pivot), then a straight run of
			// >= 2.5 s and the fold (Sub counts the run's frames)
			const float Cy = C->GetBotCamRot().Yaw;
			const float Dy = FRotator::NormalizeAxis(180.f - Cy);
			C->SetBotCamRot(Cy + FMath::Clamp(Dy, -90.f * Dt, 90.f * Dt), C->GetBotCamRot().Pitch);
			const float Fy = FMath::Abs(FRotator::NormalizeAxis(180.f - C->GetActorRotation().Yaw));
			if (C->GetMode() == ERJMode::Robot)
			{
				I.Move.Y = 1.f;
				if (FMath::Abs(Dy) > 3.f || Fy > 15.f) { I.Move.Y = 0.6f; I.bWalk = true; SwBotT = CarCaseT; }
			}
			if (C->GetMode() == ERJMode::Robot && CarCaseT - SwBotT >= 2.5f && V > 1000.f && !C->IsTransformPending()) { I.bTransform = true; Mark(TEXT("car_enemies_press")); Next(5); }
			else if (StepT > 12.f && C->GetMode() == ERJMode::Robot) { I.bTransform = true; Next(5); }
		}
		break;
	case 5:
		I.Move.Y = 1.f;
		if (M == ERJMode::Drive) { Mark(TEXT("car_enemies_drive")); Next(6); }
		else if (StepT > 5.f) { Mark(TEXT("car_enemies_nodrive")); Next(9); }
		break;
	case 6:
		// 8 s: turn back onto the nearest enemy robot and drive at it with the guns (the car's shots + metal hits), then away
		if (Near)
		{
			const float Err = FRotator::NormalizeAxis((Near->GetActorLocation() - C->GetActorLocation()).Rotation().Yaw - C->GetActorRotation().Yaw);
			I.Move.X = FMath::Clamp(Err / 25.f, -1.f, 1.f);
			CarHoldSpeed(I, V / 100.f, FMath::Abs(Err) > 60.f ? 8.f : 18.f);
			I.Fire = (FMath::Abs(Err) < 12.f && ND < 9000.f) ? 1.f : 0.f;
			if (ND < 2500.f && FMath::Abs(Err) < 30.f) { Mark(TEXT("car_enemies_pass")); Next(7); }
		}
		if (StepT >= 9.f || M != ERJMode::Drive) { Mark(TEXT("car_enemies_pass")); Next(7); }
		break;
	case 7:
		// 16 s: full throttle to ~90 m/s on a wide circle, gun bursts 1 s in 2 (the jets shoot the car: the lead at speed)
		I.Boost = V < 9000.f ? 1.f : 0.3f;
		I.Move.X = StepT < 1.5f ? 0.35f : 0.06f;
		I.Fire = FMath::Fmod(StepT, 2.f) < 1.f ? 1.f : 0.f;
		if (StepT >= 16.f || M != ERJMode::Drive) { Mark(TEXT("car_enemies_end")); Next(8); }
		break;
	case 8: I.Brake = V > 5.f ? 0.8f : 0.f; if (V <= 5.f || StepT > 8.f) { Mark(TEXT("car_stopped")); Next(9); } break;
	default: break;
	}
	// once a second: the fight's state (enemies' modes, HP, distances) in the log
	if ((Director || Dm) && CarCaseT - StreetLogT > 1.f)
	{
		StreetLogT = CarCaseT;
		FString S;
		if (Dm) S += FString::Printf(TEXT(" [dummy m%d hp%.0f d%.0fm]"), int32(Dm->GetMode()), Dm->Combat->HP, FVector::Dist(Dm->GetActorLocation(), C->GetActorLocation()) / 100.f);
		if (Director) for (const TObjectPtr<ARJEnemy>& E : Director->Enemies)
			if (E) S += FString::Printf(TEXT(" [%d m%d hp%.0f d%.0fm]"), E->EnemyIndex, int32(E->GetMode()), E->Combat->HP, FVector::Dist(E->GetActorLocation(), C->GetActorLocation()) / 100.f);
		Note(FString::Printf(TEXT("car_enemies: player m%d hp%.0f v%.0f m/s%s"), int32(M), C->Combat->HP, V / 100.f, *S));
	}
}
