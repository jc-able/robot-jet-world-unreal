// Lambo finish, role "transforms" (wave 2): the car's transformation scenarios of SPEC_LAMBO 4.5 (-rjchar=car, map T = L_Test).
// Each scenario places the car robot / the car with TestPlaceRobot / TestPlaceVehicle, never reads the real mouse, keyboard or pad
// (the pad scenarios drive the REAL pad path through Slate, as car_relatch: FeedSlatePad), and marks its phases in the events
// column (tf_<...> tokens) for Tools/test/rules_car_tf.py.
//   car_fold_run_L   keyboard: run 5 s, press F just after the LEFT push foot (A_FoldDrive_L), drive 3 s (W = throttle), unfold, run;
//                    a second case at the walk -> dash path is car_fold_stand's
//   car_fold_run_R   the pad (Slate): stick forward to run, Y just after the RIGHT push foot (A_FoldDrive_R); in Drive no trigger
//                    (cruise-hold A2: the speed held 3 s), then RT; Y again: the unfold with RT held (run-hold A16)
//   car_fold_stand   (a) a press from standstill (the dash, then the in-stride fold); (b) right against a wall: the dash is blocked
//                    (the deny cue, no Fold / Falling frame); (c) on a 35 deg face: the press is refused (deny)
//   car_unfold_15 / _40 / _97  the pad: the car placed at the speed, held with RT, Y at the speed: case 0 'stick centred + RT held',
//                    case 1 'stick X 0.6 held' through the unfold (run-hold A16), then the stick centred and pushed forward
//   car_unfold_air   the car off a spawned ramp at 40 m/s, Y at the flight's apex (A_UnfoldFall); a drive off a 12 m roof edge, Y
//                    0.3 s after leaving it
//   car_cycle        keyboard: run -> fold -> drive 10 s -> unfold -> run, x3
//   car_jump         the car robot: a standing jump, a running jump (the jump's take-off pose, the fall clips' timing)
//   car_slow_roll    the car at 0.4 m/s for 8 s (under the spin-blur threshold: the round tyres), with -rjdbgcam a side view
#include "RJGameMode.h"
#include "RobotJetWorld.h"
#include "RJCharacter.h"
#include "RJCarCharacter.h"
#include "RJMovement.h"
#include "RJClipData.h"
#include "RJTuning.h"
#include "Engine/World.h"

static const TCHAR* GCarTfScenarios[] = { TEXT("car_fold_run_L"), TEXT("car_fold_run_R"), TEXT("car_fold_stand"), TEXT("car_unfold_15"),
	TEXT("car_unfold_40"), TEXT("car_unfold_97"), TEXT("car_unfold_air"), TEXT("car_cycle"), TEXT("car_jump"), TEXT("car_slow_roll") };

bool ARJGameMode::IsCarTfPadScenario(const FString& S)
{
	return S == TEXT("car_fold_run_R") || S.StartsWith(TEXT("car_unfold_1")) || S == TEXT("car_unfold_40") || S == TEXT("car_unfold_97");
}

/** the run clip's push foot just landed: the robot runs (A_Run is the clock clip) and its clip time is within Win s after the footstep
 *  event of Side (a press now enters ChooseFold's early-in-stance branch on that side) */
static bool RunFootJustDown(const ARJCharacter* C, const TCHAR* Side, float Win = 0.05f)
{
	const URJClipData* Run = C->ClipFor(TEXT("Run"));
	if (!Run || C->ClipName() != Run->ClipName.ToString()) return false;
	const float T = C->ClipTime(), L = FMath::Max(Run->GetLength(), 1e-3f);
	for (const FRJClipEvent& E : Run->Events)
		if (E.Name == FName(TEXT("footstep")) && E.Side == FName(Side))
		{
			const float D = FMath::Fmod(T - E.T + 2.f * L, L);
			return D >= 0.f && D <= Win;
		}
	return false;
}

bool ARJGameMode::RunBotCarTf(ARJCharacter* C, float Dt, FRJInput& I)
{
	bool bMine = false;
	for (const TCHAR* S : GCarTfScenarios) if (Scenario == S) { bMine = true; break; }
	if (!bMine) return false;
	auto Next = [this](int32 S) { Step = S; StepT = 0.f; };
	auto Mark = [C](const FString& Tok) { C->LastEventNames += Tok + TEXT(" "); };
	ARJCarCharacter* Car = Cast<ARJCarCharacter>(C);
	// (car_jump also runs on the jet, -rjchar=jet: the jump's take-off is the shared path (item 11), measured on both robots)
	if (!Car && Scenario != TEXT("car_jump"))
	{
		if (Step == 0) { Note(FString::Printf(TEXT("RJTEST unsupported: %s needs the car robot (-rjchar=car), got %s"), *Scenario, *C->GetClass()->GetName())); Next(99); }
		return true;
	}
	const bool bPadScen = IsCarTfPadScenario(Scenario);
	I.bPad = bPadScen;
	const ERJMode M = C->GetMode();
	const float V = C->GetVelocity().Size2D();
	const URJTuning& Tu = C->Tu();
	// a robot / car start on L_Test's floor (x, y metres; yaw +X)
	auto PlaceRobot = [&](float Xm, float Ym, float Yaw, float SpeedCm)
	{
		const FVector B(Xm * 100.f, Ym * 100.f, 0.f);
		const float Gz = GroundZ(B, 3000.f, 200000.f);
		C->TestPlaceRobot(FVector(B.X, B.Y, (Gz > -1e8f ? Gz : 0.f) + C->GroundStartZ()), Yaw, SpeedCm);
		C->SetBotCamYaw(Yaw);
		TfP0 = B;
	};
	auto PlaceCar = [&](float Xm, float Ym, float Yaw, float SpeedCm)
	{
		FVector Loc(Xm * 100.f, Ym * 100.f, 0.f);
		const float Gz = GroundZ(Loc, 3000.f, 200000.f);
		Loc.Z = (Gz > -1e8f ? Gz : 0.f) + 300.f;
		C->TestPlaceVehicle(Loc, Yaw, SpeedCm);
		C->SetBotCamYaw(Yaw);
		TfP0 = Loc;
	};
	// the pad's RT that holds the car at W m/s (the model's resistances, 3.1), as the bots' CarHoldSpeed but analog only (no brake)
	auto HoldRT = [&](float WantMs) -> float
	{
		const float Vms = V / 100.f;
		return FMath::Clamp(0.15f + 0.6f * (WantMs - Vms), 0.05f, 1.f);
	};

	if (Scenario == TEXT("car_fold_run_L") || Scenario == TEXT("car_fold_run_R") || Scenario == TEXT("car_cycle"))
	{
		const bool bR = Scenario == TEXT("car_fold_run_R"), bCycle = Scenario == TEXT("car_cycle");
		const int32 NCases = bCycle ? 3 : 2;
		const int32 K = Step / 10;
		if (K >= NCases) { if (bPadScen) { I.bPad = true; } return true; }
		const TCHAR* Side = bR ? TEXT("R") : TEXT("L");
		switch (Step % 10)
		{
		case 0:
			if (K == 0) PlaceRobot(-6000.f, -3000.f - 40.f * (bR ? 1.f : 0.f) - 80.f * (bCycle ? 1.f : 0.f), 0.f, 0.f);
			Mark(FString::Printf(TEXT("tf_case:%d"), K));
			Next(Step + 1);
			break;
		case 1:   // run (keyboard W / the stick forward)
			I.Move.Y = 1.f;
			if (StepT >= (K == 0 ? 5.f : 3.f) && M == ERJMode::Robot && V > Tu.RunBandMin && RunFootJustDown(C, Side))
			{
				I.bTransform = true; Mark(FString::Printf(TEXT("tf_press_fold:%s:%.1f"), Side, V)); Next(Step + 1);
			}
			else if (StepT > 12.f) { Note(TEXT("tf: no fold press")); Next(Step + 3); }
			break;
		case 2:   // the fold -> Drive; keyboard: W held (in Drive W is the throttle: the controller's car map puts it in Boost, not in
			// Move.Y); the pad: no trigger (cruise-hold) for 3.5 s, then RT
			I.Move.Y = (M == ERJMode::Drive) ? 0.f : 1.f;
			if (!bPadScen && M == ERJMode::Drive) I.Boost = 1.f;
			if (bPadScen && M == ERJMode::Drive && C->ModeTime > 3.5f) I.Boost = HoldRT(V / 100.f);
			if (M == ERJMode::Drive && C->ModeTime > (bCycle ? 10.f : (bPadScen ? 5.f : 3.f))) { I.bTransform = true; Mark(FString::Printf(TEXT("tf_press_unfold:%.1f"), V)); Next(Step + 1); }
			else if (StepT > 16.f) { Note(TEXT("tf: no Drive")); Next(Step + 2); }
			break;
		case 3:   // the unfold; keyboard: W held into the run; the pad: RT held through it (run-hold), then the stick
			if (bPadScen) { I.Boost = StepT < 3.5f ? 1.f : 0.f; I.Move.Y = StepT >= 3.8f ? 1.f : 0.f; }
			else { I.Move.Y = M == ERJMode::Drive ? 0.f : 1.f; I.Boost = M == ERJMode::Drive ? 1.f : 0.f; }   // keyboard: W = throttle, then run
			if (M == ERJMode::Robot && C->ModeTime > (bPadScen ? 4.f : 2.f)) { Mark(TEXT("tf_running")); Next(Step + 1); }
			else if (StepT > 12.f) { Note(TEXT("tf: no run after the unfold")); Next(Step + 1); }
			break;
		case 4: I.Move.Y = bCycle ? 1.f : 0.f; if (StepT > (bCycle ? 0.5f : 1.5f)) Next(K * 10 + 10); break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_fold_stand"))
	{
		// (a) standstill press (the dash, then the in-stride fold), (b) facing a wall: blocked dash = deny, (c) a 35 deg face: deny
		switch (Step)
		{
		case 0: PlaceRobot(-6000.f, -3200.f, 0.f, 0.f); Mark(TEXT("tf_case:0")); Next(1); break;
		case 1: if (StepT >= 1.5f) { I.bTransform = true; Mark(TEXT("tf_press_stand")); Next(2); } break;
		case 2:
			if (M == ERJMode::Drive && C->ModeTime > 2.5f) { Mark(TEXT("tf_stand_drive")); Next(3); }
			else if (StepT > 8.f) { Note(TEXT("car_fold_stand: no Drive after the standing press")); Next(3); }
			break;
		case 3:
		{
			// a wall (RJ_World, 30 m wide, 12 m high) at y -3240 m; the robot stands facing it
			const float Xw = -5000.f * 100.f, Yw = -3240.f * 100.f;
			const float Gz = GroundZ(FVector(Xw, Yw, 0.f), 3000.f, 200000.f);
			SpawnBox(FVector(Xw, Yw, (Gz > -1e8f ? Gz : 0.f) + 600.f), FVector(100.f, 1500.f, 600.f), TEXT("RJ_World"));
			// right against it (the capsule 20 cm from the wall's face): the dash cannot gain speed (blocked)
			PlaceRobot((Xw - 100.f - Tu.CapsuleRadius - 20.f) / 100.f, Yw / 100.f, 0.f, 0.f);
			Mark(TEXT("tf_case:1")); Next(4); break;
		}
		case 4: if (StepT >= 1.5f) { I.bTransform = true; Mark(TEXT("tf_press_wall")); Next(5); } break;
		case 5: if (StepT >= 4.f) { Mark(TEXT("tf_wall_end")); Next(6); } break;
		case 6:
		{
			// a 35 deg face (RJ_World, rotated box: the top face crosses z 0 at XFoot), the robot placed 8 m up it, facing up the slope
			const float D = 35.f, XFoot = -4000.f * 100.f, Yc = -3280.f * 100.f;
			const float Th = FMath::DegreesToRadians(D), Lh = 3000.f, Wh = 600.f, Hh = 1000.f, Sf = -Lh + 500.f;
			const float Cz = -Hh * FMath::Cos(Th) - Sf * FMath::Sin(Th);
			const float Cx = XFoot + Hh * FMath::Sin(Th) - Sf * FMath::Cos(Th);
			AActor* A = SpawnBox(FVector(Cx, Yc, Cz), FVector(Lh, Wh, Hh), TEXT("RJ_World"));
			if (A) A->SetActorRotation(FRotator(D, 0.f, 0.f));
			const float Xr = XFoot + 800.f * FMath::Cos(Th);
			C->TestPlaceRobot(FVector(Xr, Yc, 800.f * FMath::Sin(Th) + C->GroundStartZ() + 30.f), 0.f, 0.f);
			C->SetBotCamYaw(0.f);
			Mark(TEXT("tf_case:2")); Next(7); break;
		}
		case 7: if (StepT >= 0.25f) { I.bTransform = true; Mark(TEXT("tf_press_slope")); Next(8); } break;   // (sliding: the robot cannot stand on 35 deg)
		case 8:
			// back on flat ground after 0.4 s (a long slide down the face would be a > 0.9 s fall: rule 22, not this case's matter)
			if (StepT >= 0.4f) { PlaceRobot(-4500.f, -3320.f, 0.f, 0.f); Mark(TEXT("tf_done")); Next(9); }
			break;
		default: break;
		}
	}
	else if (Scenario.StartsWith(TEXT("car_unfold_")) && Scenario != TEXT("car_unfold_air"))
	{
		// the pad (Slate): case 0 'stick centred + RT held', case 1 'stick X 0.6 held' (SPEC_LAMBO 4.5 car_unfold_*)
		const float Spd = Scenario == TEXT("car_unfold_15") ? 15.f : (Scenario == TEXT("car_unfold_40") ? 40.f : 97.f);
		const int32 K = Step / 10;
		I.bPad = true;
		if (K >= 2) return true;
		const float StickX = K == 1 ? 0.6f : 0.f;
		switch (Step % 10)
		{
		case 0:
			PlaceCar(-6500.f, -3400.f - 60.f * float(K) - (Spd > 50.f ? 0.f : 300.f), 0.f, Spd * 100.f);
			TfThr = Spd >= 96.f ? 1.f : HoldRT(Spd);
			Mark(FString::Printf(TEXT("tf_case:%d:%.0f:%.1f"), K, Spd, StickX));
			Next(Step + 1);
			break;
		case 1:   // drive at the speed (RT held at the hold value), the stick X held from 0.4 s before the press
			I.Boost = Spd >= 96.f ? 1.f : HoldRT(Spd);
			TfThr = I.Boost;
			I.Move.X = StepT >= 1.6f ? StickX : 0.f;
			if (StepT >= 2.f && M == ERJMode::Drive) { I.bTransform = true; Mark(FString::Printf(TEXT("tf_press_unfold:%.1f"), V)); Next(Step + 1); }
			break;
		case 2:   // the unfold with the same pad state held (RT and the stick X): the run-hold keeps the robot on the car's heading
			I.Boost = TfThr; I.Move.X = StickX;
			if (M == ERJMode::Robot && C->ModeTime > 0.6f) { Mark(TEXT("tf_robot")); Next(Step + 1); }
			else if (StepT > 15.f) { Note(TEXT("tf: no robot after the unfold")); Next(Step + 1); }
			break;
		case 3:   // held 1 s more, then the stick centred 0.3 s, then pushed forward 2 s (the run-hold ends on the push)
			if (StepT < 1.f) { I.Boost = TfThr; I.Move.X = StickX; }
			else if (StepT < 1.3f) { I.Boost = 0.f; I.Move = FVector2D::ZeroVector; }
			else I.Move = FVector2D(0.f, 1.f);
			if (StepT >= 3.3f) { Mark(TEXT("tf_case_end")); Next(K * 10 + 10); }
			break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_unfold_air"))
	{
		// (0) a spawned 10 deg ramp (as car_ramp_jump) at 40 m/s: Y at the flight's apex; (1) off a 12 m platform's edge at 20 m/s: Y
		// 0.3 s after leaving it
		const int32 K = Step / 10;
		if (K >= 2) return true;
		const bool bAirNow = !C->RJMove()->IsMovingOnGround();
		switch (Step % 10)
		{
		case 0:
			if (K == 0)
			{
				const float D = 10.f, Lr = 3000.f, XFoot = -5800.f * 100.f, Yc = -3600.f * 100.f;
				const float Th = FMath::DegreesToRadians(D), Lh = 0.5f * Lr, Wh = 600.f, Hh = 300.f;
				const float Gz = GroundZ(FVector(XFoot, Yc, 0.f), 3000.f, 200000.f);
				const FVector Cn(XFoot + Lh * FMath::Cos(Th) + Hh * FMath::Sin(Th), Yc, (Gz > -1e8f ? Gz : 0.f) + Lh * FMath::Sin(Th) - Hh * FMath::Cos(Th));
				AActor* A = SpawnBox(Cn, FVector(Lh, Wh, Hh), TEXT("RJ_World"));
				if (A) A->SetActorRotation(FRotator(D, 0.f, 0.f));
				PlaceCar(XFoot / 100.f - 150.f, Yc / 100.f, 0.f, 4000.f);
			}
			else
			{
				const FVector Pc(-3000.f * 100.f, -3700.f * 100.f, 0.f);
				const float Gz = GroundZ(Pc, 3000.f, 200000.f);
				const float G = Gz > -1e8f ? Gz : 0.f, H = 1200.f;
				SpawnBox(FVector(Pc.X, Pc.Y, G + 0.5f * H), FVector(5000.f, 1500.f, 0.5f * H), TEXT("RJ_World"));
				C->TestPlaceVehicle(FVector(Pc.X + 1000.f, Pc.Y, G + H + 300.f), 0.f, 2000.f);
				C->SetBotCamYaw(0.f);
				TfP0 = FVector(Pc.X + 1000.f, Pc.Y, 0.f);
			}
			TfV = 0.f;
			Mark(FString::Printf(TEXT("tf_case:%d"), K));
			Next(Step + 1);
			break;
		case 1:
		{
			const float Want = K == 0 ? 40.f : 20.f;
			I.Boost = FMath::Clamp(0.4f + 1.0f * (Want - V / 100.f), 0.f, 1.f);
			I.Brake = FMath::Clamp(0.5f * (V / 100.f - Want - 0.5f), 0.f, 0.8f);
			if (I.Brake > 0.f) I.Boost = 0.f;
			if (bAirNow && StepT > 0.5f) { Mark(TEXT("tf_air")); TfT = 0.f; Next(Step + 1); }
			else if (StepT > 12.f) { Note(TEXT("car_unfold_air: never left the ground")); Next(Step + 3); }
			break;
		}
		case 2:   // the press: at the apex (vz turns <= 0) on the ramp; 0.3 s after the edge off the platform
		{
			TfT += Dt;
			const float Vz = C->GetVelocity().Z;
			const bool bGo = K == 0 ? (Vz <= 0.f) : (TfT >= 0.3f);
			if (bGo && M == ERJMode::Drive) { I.bTransform = true; Mark(FString::Printf(TEXT("tf_press_air:%.1f:%.1f"), V, Vz)); Next(Step + 1); }
			else if (!bAirNow) { Note(TEXT("car_unfold_air: landed before the press")); Next(Step + 1); }
			break;
		}
		case 3: if (M == ERJMode::Robot && C->ModeTime > 1.f) { Mark(TEXT("tf_robot")); Next(Step + 1); } else if (StepT > 10.f) Next(Step + 1); break;
		case 4: if (StepT >= 1.f) Next(K * 10 + 10); break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_jump"))
	{
		// item 11: the car robot's jump: (0) standing, (1) running (the take-off pose step, the fall clips' timing for a 1.2 s air time)
		switch (Step)
		{
		case 0: PlaceRobot(-6000.f, -3800.f, 0.f, 0.f); Mark(TEXT("tf_case:0")); Next(1); break;
		case 1: if (StepT >= 1.f) { I.bJump = true; Mark(TEXT("tf_jump_stand")); Next(2); } break;
		case 2: if (StepT >= 3.f) { Mark(TEXT("tf_case:1")); Next(3); } break;
		case 3: I.Move.Y = 1.f; if (StepT >= 3.f && M == ERJMode::Robot) { I.bJump = true; Mark(FString::Printf(TEXT("tf_jump_run:%.1f"), V)); Next(4); } break;
		case 4: I.Move.Y = 1.f; if (StepT >= 3.f) { Mark(TEXT("tf_done")); Next(5); } break;
		default: break;
		}
	}
	else if (Scenario == TEXT("car_slow_roll"))
	{
		// item 11 (carmesh request): the car at 0.4 m/s for 8 s (the spin-blur rims stay off below ~0.7 m/s: the bare round tyres turn)
		switch (Step)
		{
		case 0: PlaceCar(-6000.f, -3900.f, 0.f, 40.f); Mark(TEXT("tf_case:0")); Next(1); break;
		case 1:
			I.Boost = V < 40.f ? 0.14f : 0.f;
			I.Brake = V > 45.f ? 0.1f : 0.f;
			if (StepT >= 8.f) { Mark(TEXT("tf_done")); Next(2); }
			break;
		default: break;
		}
	}
	return true;
}
