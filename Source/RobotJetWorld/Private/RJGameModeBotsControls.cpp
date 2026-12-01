// P44-controls bot scenarios + CSV columns (OWNED BY cpp_controls; SPEC v3 1.6, 2.3, 4.7). Created as a stub by cpp_combat's
// Step 0. Every scenario starts on L_Test's street area (L_World: the Street test start) and marks its phases in the events
// column (tokens c_<name>) for Tools/test/rules_p44_controls.py (rules 16-18).
#include "RJGameMode.h"
#include "RobotJetWorld.h"
#include "RJCharacter.h"
#include "RJMovement.h"
#include "RJAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "RJTuning.h"
#include "Components/SkeletalMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"

static const TCHAR* GControlsScenarios[] = {
	TEXT("corner90_run"), TEXT("reversal_run"), TEXT("start_stop"), TEXT("stick_wiggle"), TEXT("side_hold"), TEXT("analog_bands"),
	TEXT("jet_standard_turn"), TEXT("jet_release_inverted"), TEXT("jet_release_bank"), TEXT("rt_hold"), TEXT("rt_full"),
	TEXT("jet_loop_pad"), TEXT("kbm_aim_flick"), TEXT("pad_mouse_noise") };

bool ARJGameMode::RunBotControls(ARJCharacter* C, float Dt, FRJInput& I)
{
	bool bMine = false;
	for (const TCHAR* S : GControlsScenarios) if (Scenario == S) { bMine = true; break; }
	if (!bMine) return false;
	auto Next = [this](int32 S) { Step = S; StepT = 0.f; };
	auto Mark = [C](const TCHAR* Tok) { C->LastEventNames += FString(Tok) + TEXT(" "); };
	const URJTuning& Tu = URJTuning::Get();
	const ERJMode M = C->GetMode();
	const bool bJetScn = Scenario.StartsWith(TEXT("jet_")) || Scenario.StartsWith(TEXT("rt_")) || Scenario == TEXT("kbm_aim_flick") || Scenario == TEXT("pad_mouse_noise");

	// a Slate pad run (-rjslatepad) must never send bot input (SetBotInput would mute the controller for the rest of the run)
	if (Scenario == TEXT("pad_mouse_noise")) I.bPad = true;
	// ---- start point: L_Test street area / the placeholder floor / L_World's Street test start ----
	if (Step == 0)
	{
		BotStart = StreetStart + FVector(0.f, -160000.f, 405.f); BotYaw = 0.f;
		bool bAir = false;
		if (!GetWorld()->GetMapName().Contains(TEXT("L_Test")) && !bPlaceholder && !FindTestStart(SpawnName.IsEmpty() ? TEXT("Street") : SpawnName, BotStart, BotYaw, bAir))
		{ BotStart = C->GetActorLocation(); BotYaw = C->GetActorRotation().Yaw; }
		if (bPlaceholder && GetWorld()->GetMapName().Contains(TEXT("Entry"))) { BotStart = FVector(-60000.f, -60000.f, 405.f); BotYaw = 0.f; }
		C->JetSchemeOverride = -1; C->CamFollowOverride = -1;
		if (bJetScn)
		{
			const float V0 = Scenario == TEXT("jet_loop_pad") ? 12000.f : 8000.f;
			C->TestPlaceJet(BotStart + FVector(0.f, 0.f, Scenario == TEXT("jet_loop_pad") ? 80000.f : 50000.f), BotYaw, V0);
		}
		else C->TestPlaceRobot(BotStart, BotYaw, 0.f);
		Note(FString::Printf(TEXT("controls scenario %s start %s yaw %.0f"), *Scenario, *BotStart.ToCompactString(), BotYaw));
		Next(1);
		return true;
	}

	// ================================================================ on foot (J1 / J2)
	if (Scenario == TEXT("corner90_run"))
	{
		// run in, then 90 deg corners (camera-relative: the camera does not follow sideways input): right, back to forward
		// (a left corner), left, forward, stop
		const FVector2D Seq[] = { FVector2D(0, 1), FVector2D(1, 0), FVector2D(0, 1), FVector2D(-1, 0), FVector2D(0, 1) };
		if (Step >= 1 && Step <= 5)
		{
			I.Move = Seq[Step - 1];
			if (StepT == Dt && Step > 1) Mark(TEXT("c_corner"));
			if (StepT > (Step == 1 ? 2.5f : 2.f)) Next(Step + 1);
		}
		else if (Step == 6) { if (StepT > 2.f) Next(99); }
	}
	else if (Scenario == TEXT("reversal_run"))
	{
		const FVector2D Seq[] = { FVector2D(0, 1), FVector2D(0, -1), FVector2D(0, 1), FVector2D(0, -1) };
		if (Step >= 1 && Step <= 4)
		{
			I.Move = Seq[Step - 1];
			if (StepT == Dt && Step > 1) Mark(TEXT("c_reversal"));
			if (StepT > 2.5f) Next(Step + 1);
		}
		else if (Step == 5) { if (StepT > 2.f) Next(99); }
	}
	else if (Scenario == TEXT("start_stop"))
	{
		// keyboard run (W) and stop, twice; then the pad at full stick
		if (Step == 1 || Step == 3 || Step == 5) { if (StepT == Dt && Step > 1) Mark(TEXT("c_stop")); if (StepT > 1.5f) Next(Step + 1); }
		else if (Step == 2 || Step == 4 || Step == 6)
		{
			I.Move = FVector2D(0.f, 1.f); I.bPad = Step == 6;
			if (StepT == Dt) Mark(TEXT("c_start"));
			if (StepT > 2.f) Next(Step + 1);
		}
		else if (Step == 7) { if (StepT == Dt) Mark(TEXT("c_stop")); if (StepT > 2.f) Next(99); }
	}
	else if (Scenario == TEXT("stick_wiggle"))
	{
		// run, then the stick swings +-30 deg at 2 Hz for 4 s; the head bone's lateral offset from the capsule axis is logged
		// (token c_headlat=<cm>)
		if (Step == 1) { I.Move = FVector2D(0.f, 1.f); I.bPad = true; if (StepT > 2.5f) Next(2); }
		else if (Step == 2)
		{
			const float A = FMath::DegreesToRadians(30.f * FMath::Sin(2.f * PI * 2.f * StepT));
			I.Move = FVector2D(FMath::Sin(A), FMath::Cos(A)); I.bPad = true;
			Mark(TEXT("c_wiggle"));
			if (StepT > 4.f) Next(3);
		}
		else if (Step == 3) { I.Move = FVector2D(0.f, 1.f); I.bPad = true; if (StepT > 1.f) Next(4); }
		else if (Step == 4) { if (StepT > 1.5f) Next(99); }
		if (USkeletalMeshComponent* Mesh = C->GetRobot43())
		{
			static const FName Head(TEXT("HEAD"));
			if (Mesh->GetBoneIndex(Head) != INDEX_NONE)
			{
				const FVector H = Mesh->GetBoneLocation(Head) - C->GetActorLocation();
				const FVector Right = FRotator(0.f, C->GetActorRotation().Yaw, 0.f).Quaternion().GetRightVector();
				C->LastEventNames += FString::Printf(TEXT("c_headlat=%.1f "), FVector::DotProduct(H, Right));
			}
		}
	}
	else if (Scenario == TEXT("side_hold"))
	{
		// stand, then hold the stick 90 deg right for 6 s: the camera must not spiral, the robot runs a straight line
		if (Step == 1) { if (StepT > 1.f) Next(2); }
		else if (Step == 2) { I.Move = FVector2D(1.f, 0.f); I.bPad = true; Mark(TEXT("c_side")); if (StepT > 6.f) Next(3); }
		else if (Step == 3) { if (StepT > 1.5f) Next(99); }
	}
	else if (Scenario == TEXT("analog_bands"))
	{
		// pad stick 0.3 / 0.7 / 1.0 (the dead-zone-rescaled value the pawn sees) for 3.5 s each: walk / jog / run bands
		const float Lv[] = { 0.3f, 0.7f, 1.f };
		if (Step >= 1 && Step <= 3)
		{
			I.Move = FVector2D(0.f, Lv[Step - 1]); I.bPad = true;
			Mark(Step == 1 ? TEXT("c_band_walk") : Step == 2 ? TEXT("c_band_jog") : TEXT("c_band_run"));
			if (StepT > 3.5f) Next(Step + 1);
		}
		else if (Step == 4) { if (StepT > 1.5f) Next(99); }
	}
	// ================================================================ jet (J4)
	else if (Scenario == TEXT("jet_standard_turn"))
	{
		// pad Standard: full stick right 6 s at ~80 m/s (throttle held at the speed), level 3 s, then at ~180 m/s (RT 0.85)
		C->JetSchemeOverride = 0;
		I.bPad = true;
		const bool bFast = Sub == 1;
		I.Boost = bFast ? 0.85f : FMath::Clamp((8000.f - Tu.JetCruise) / FMath::Max(Tu.JetMaxSpeed - Tu.JetCruise, 1.f) * Tu.ThrottleMaxStick, 0.06f, 0.85f);
		if (Step == 1) { if (StepT > (bFast ? 7.f : 2.f)) Next(2); }
		else if (Step == 2) { I.Move = FVector2D(1.f, 0.f); Mark(TEXT("c_turn")); if (StepT > 6.f) Next(3); }
		else if (Step == 3) { if (StepT > 3.f) { if (Sub == 0) { Sub = 1; Next(1); } else Next(99); } }
	}
	else if (Scenario == TEXT("jet_release_bank"))
	{
		// pad Standard: full stick right 2 s (bank ~65 deg), release: wings level, no overshoot; then the same to the left
		C->JetSchemeOverride = 0;
		I.bPad = true;
		if (Step == 1) { if (StepT > 1.5f) Next(2); }
		else if (Step == 2) { I.Move = FVector2D(Sub == 0 ? 1.f : -1.f, 0.f); if (StepT > 2.f) Next(3); }
		else if (Step == 3) { if (StepT == Dt) Mark(TEXT("c_release")); if (StepT > 3.f) { if (Sub == 0) { Sub = 1; Next(2); } else Next(99); } }
	}
	else if (Scenario == TEXT("jet_release_inverted"))
	{
		// pad Expert: roll right until inverted, then switch to Standard and release: the wings level the short way
		I.bPad = true;
		if (Step == 1) { C->JetSchemeOverride = 1; if (StepT > 1.f) Next(2); }
		else if (Step == 2)
		{
			C->JetSchemeOverride = 1;
			I.Move = FVector2D(1.f, 0.f);
			if (FMath::Abs(C->GetJetBank()) > 165.f || StepT > 4.f) { Note(FString::Printf(TEXT("inverted (bank %.0f), switching to Standard"), C->GetJetBank())); Next(3); }
		}
		else if (Step == 3) { C->JetSchemeOverride = 0; if (StepT == Dt) Mark(TEXT("c_release")); if (StepT > 4.f) Next(99); }
	}
	else if (Scenario == TEXT("rt_hold"))
	{
		C->JetSchemeOverride = 0;
		I.bPad = true;
		if (Step == 1) { I.Boost = 0.8f; Mark(TEXT("c_rt_hold")); if (StepT > 12.f) Next(2); }
		else if (Step == 2) { if (StepT > 2.f) Next(99); }
	}
	else if (Scenario == TEXT("rt_full"))
	{
		C->JetSchemeOverride = 0;
		I.bPad = true;
		if (Step == 1) { if (StepT > 1.f) Next(2); }
		else if (Step == 2) { I.Boost = 1.f; if (StepT == Dt) Mark(TEXT("c_rt_full")); if (StepT > 6.f) Next(3); }
		else if (Step == 3) { if (StepT > 4.f) Next(99); }
	}
	else if (Scenario == TEXT("jet_loop_pad"))
	{
		// pad Standard: stick back held through a full loop (RT 0.85); the camera's up vs the jet's up is logged (c_camup=<deg>)
		C->JetSchemeOverride = 0;
		I.bPad = true; I.Boost = 0.85f;
		if (Step == 1) { if (StepT > 1.5f) Next(2); }
		else if (Step == 2)
		{
			I.Move = FVector2D(0.f, 1.f); Mark(TEXT("c_loop"));
			const FVector F = C->GetJetAttitude().GetForwardVector();
			// the loop is done when the nose has gone past vertical and comes back level-ish, pointing the original way
			if (Sub == 0 && F.Z > 0.95f) Sub = 1;
			if (Sub == 1 && F.Z < -0.3f) Sub = 2;
			if ((Sub == 2 && F.Z > -0.05f && FVector::DotProduct(F, FRotator(0.f, BotYaw, 0.f).Vector()) > 0.8f) || StepT > 14.f) { Note(FString::Printf(TEXT("loop done after %.1f s (sub %d)"), StepT, Sub)); Next(3); }
		}
		else if (Step == 3) { if (StepT > 3.f) Next(99); }
		if (C->Cam)
		{
			const FVector CU = C->Cam->GetUpVector(), JU = C->GetJetAttitude().GetUpVector();
			C->LastEventNames += FString::Printf(TEXT("c_camup=%.1f "), FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(CU, JU), -1.f, 1.f))));
		}
	}
	else if (Scenario == TEXT("kbm_aim_flick"))
	{
		// mouse flight: the aim flicks 90 deg right in 0.2 s, then the mouse rests; then 60 deg left
		I.bPad = false;
		I.Boost = 0.f;
		if (Step == 1) { if (StepT > 1.5f) Next(2); }
		else if (Step == 2) { I.Look.X = 90.f * Dt / 0.2f; if (StepT == Dt) Mark(TEXT("c_flick")); if (StepT >= 0.2f - 1e-4f) Next(3); }
		else if (Step == 3) { if (StepT > 6.f) Next(4); }
		else if (Step == 4) { I.Look.X = -60.f * Dt / 0.2f; if (StepT == Dt) Mark(TEXT("c_flick")); if (StepT >= 0.2f - 1e-4f) Next(5); }
		else if (Step == 5) { if (StepT > 6.f) Next(99); }
	}
	else if (Scenario == TEXT("pad_mouse_noise"))
	{
		// pad flight (turns both ways) while ARJPlayerController adds a 0.5 deg/frame mouse jitter (-rjmousenoise=0.5 with
		// -rjslatepad: the pad arrives through Slate like a real one): the rig must stay in pad mode (CSV pad = 1)
		C->JetSchemeOverride = 0;
		I.bPad = true;
		Mark(TEXT("c_padnoise"));
		if (Step == 1) { I.Move = FVector2D(0.6f, 0.f); if (StepT > 3.f) Next(2); }
		else if (Step == 2) { I.Move = FVector2D(-0.6f, 0.2f); if (StepT > 3.f) Next(3); }
		else if (Step == 3) { if (StepT > 3.f) Next(99); }
	}
	// feet (corner / reversal / start-stop): world positions of both feet each frame (c_fl / c_fr tokens) for the skid check
	if (!bJetScn && Scenario != TEXT("stick_wiggle") && C->GetRobot43())
	{
		if (const URJAnimInstance* An = C->RJAnim())
		{
			const FRJPoseInput& P = An->Pose;
			C->LastEventNames += FString::Printf(TEXT("c_pose=%s;%s;%.2f;%s;%.2f;%.2f;%.2f "), P.A.Seq ? *P.A.Seq->GetName() : TEXT("-"),
				P.B.Seq ? *P.B.Seq->GetName() : TEXT("-"), P.Alpha, P.Upper.Seq ? *P.Upper.Seq->GetName() : TEXT("-"), P.UpperAlpha, P.UpperFull, P.B.Time);
		}
		for (int32 s = 0; s < 2; ++s)
		{
			const FName B = s == 0 ? FName(TEXT("FOOT_L")) : FName(TEXT("FOOT_R"));
			if (C->GetRobot43()->GetBoneIndex(B) == INDEX_NONE) continue;
			const FVector P = C->GetRobot43()->GetBoneLocation(B);
			C->LastEventNames += FString::Printf(TEXT("%s=%.1f;%.1f;%.1f "), s == 0 ? TEXT("c_fl") : TEXT("c_fr"), P.X, P.Y, P.Z);
		}
	}
	(void)M;
	return true;
}

FString ARJGameMode::ControlsLogCols(ARJCharacter* C) const
{
	// bank (deg, + = right wing down, the jet attitude's atan2 bank; 0 on foot), jet_scheme (0 Standard, 1 Expert), throttle
	// (the jet's commanded target: 0 cruise .. 1 JetMaxSpeed, 2 afterburner, -1 brake; on foot the boost input)
	const bool bJet = C->GetMode() == ERJMode::Jet || C->GetMode() == ERJMode::JetBrake;
	return FString::Printf(TEXT("%.2f,%d,%.2f"), bJet ? C->GetJetBank() : 0.f, C->GetJetScheme(), bJet ? C->GetThrottle() : C->GetInput().Boost);
}
