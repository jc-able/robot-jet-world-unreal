#include "RJPlayerController.h"
#include "RobotJetWorld.h"
#include "RJCharacter.h"
#include "RJTuning.h"
#include "RJTransformerDef.h"
#include "RJGameMode.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

ARJPlayerController::ARJPlayerController()
{
	bShouldPerformFullTickWhenPaused = true;
	bShowMouseCursor = false;
}

void ARJPlayerController::BeginPlay()
{
	Super::BeginPlay();
	// P41: a bot run (-rjbot=<scenario>) never reads the real mouse / keyboard (the first frame read a 5.35 deg mouse delta
	// from the cursor on the second display and the film bot ran off the roof at that angle), nor a real pad, except the
	// Slate pad paths (-rjslatepad, padtest), whose synthetic pad arrives through PlayerInput like a real one.
	// (FParse::Param does not match "-rjbot=film": the value form is read with FParse::Value.)
	const TCHAR* Cmd = FCommandLine::Get();
	FString Bot;
	bBotRun = FParse::Value(Cmd, TEXT("rjbot="), Bot) && !Bot.IsEmpty();
	bMuteKbMouse = bBotRun;
	bMutePad = bBotRun && !(FParse::Param(Cmd, TEXT("rjslatepad")) || Bot == TEXT("padtest") || Bot == TEXT("car_relatch")   // Lambo finish: car_relatch (Slate pad)
		|| ARJGameMode::IsCarTfPadScenario(Bot));   // (transforms: car_unfold_* / car_fold_run_R, the Slate pad)
	bNoWrite = FParse::Param(Cmd, TEXT("nowrite")) || bBotRun;
	if (bBotRun) UE_LOG(LogRJ, Display, TEXT("RJTEST bot run: real keyboard/mouse ignored, real pad %s"), bMutePad ? TEXT("ignored") : TEXT("read (Slate pad path)"));
	// P44-controls: -rjmousenoise=<deg> (bot runs only): a synthetic mouse jitter of that many degrees per frame (scenario
	// pad_mouse_noise: the rig must stay in pad mode below MouseModeSwitchDeg)
	if (bBotRun) FParse::Value(Cmd, TEXT("rjmousenoise="), MouseNoiseDeg);
	FInputModeGameOnly M;
	SetInputMode(M);
}

bool ARJPlayerController::Key(const FKey& K) const
{
	if (K.IsGamepadKey() ? bMutePad : bMuteKbMouse) return false;
	return IsInputKeyDown(K);
}

float ARJPlayerController::Axis(const FKey& K) const
{
	return bMutePad ? 0.f : GetInputAnalogKeyState(K);
}

bool ARJPlayerController::Pressed(const FKey& K)
{
	const bool bNow = Key(K);
	const bool bWas = Down.Contains(K);
	if (bNow) Down.Add(K); else Down.Remove(K);
	return bNow && !bWas;
}

static float Dead(float V, float Z) { return FMath::Abs(V) < Z ? 0.f : FMath::Sign(V) * (FMath::Abs(V) - Z) / (1.f - Z); }

void ARJPlayerController::PlayerTick(float Dt)
{
	Super::PlayerTick(Dt);
	URJUserSettings* S = URJUserSettings::Get();
	ARJCharacter* P = Cast<ARJCharacter>(GetPawn());
	const float RealDt = FMath::Max(Dt, 1e-4f);

	// ---- pause (Esc / Start): Resume (Esc, Enter, A) or Quit (Q / B twice) ----
	const bool bEsc = Pressed(EKeys::Escape) | Pressed(EKeys::Gamepad_Special_Right);
	if (bPausedMenu)
	{
		const bool bResume = bEsc | Pressed(EKeys::Enter) | Pressed(EKeys::Gamepad_FaceButton_Bottom);
		const bool bQuit = Pressed(EKeys::Q) | Pressed(EKeys::Gamepad_FaceButton_Right);
		if (bQuit && ++QuitCount >= 2) UKismetSystemLibrary::QuitGame(this, this, EQuitPreference::Quit, false);
		if (bResume) { bPausedMenu = false; QuitCount = 0; SetPause(false); }
		return;
	}
	if (bEsc) { bPausedMenu = true; QuitCount = 0; SetPause(true); return; }

	FRJInput I;
	Now += RealDt;
	// ---- keyboard / mouse ----
	// P44-controls: in the jet the arrow keys are a Standard-style keyboard stick (pitch / turn) for trackpad players; on foot
	// they move like WASD
	const bool bJet = P && (P->GetMode() == ERJMode::Jet || P->GetMode() == ERJMode::JetBrake);
	// Lambo phase 2 (SPEC_LAMBO 3.4, C8): the car's own map in Drive (never true for the jet, whose map below is unchanged)
	const bool bCar = P && P->GetMode() == ERJMode::Drive;
	const FVector2D KWasd((Key(EKeys::D) ? 1.f : 0.f) - (Key(EKeys::A) ? 1.f : 0.f), (Key(EKeys::W) ? 1.f : 0.f) - (Key(EKeys::S) ? 1.f : 0.f));
	const FVector2D KArrow((Key(EKeys::Right) ? 1.f : 0.f) - (Key(EKeys::Left) ? 1.f : 0.f), (Key(EKeys::Up) ? 1.f : 0.f) - (Key(EKeys::Down) ? 1.f : 0.f));
	const FVector2D KMove = bJet ? KWasd : FVector2D(FMath::Clamp(KWasd.X + KArrow.X, -1.f, 1.f), FMath::Clamp(KWasd.Y + KArrow.Y, -1.f, 1.f));
	float Mx = 0.f, My = 0.f;
	if (!bMuteKbMouse) GetInputMouseDelta(Mx, My);
	FVector2D Mouse(Mx * S->MouseSensitivity, My * S->MouseSensitivity * (S->bInvertMousePitch ? -1.f : 1.f));
	if (bMuteKbMouse && MouseNoiseDeg > 0.f) { NoiseSign = -NoiseSign; Mouse = FVector2D(NoiseSign * MouseNoiseDeg, 0.f); }
	// ---- pad (radial dead zone, linear direction) ----
	const float Dz = FMath::Clamp(S->PadStickDeadZone, 0.f, 0.6f);
	FVector2D L(Axis(EKeys::Gamepad_LeftX), Axis(EKeys::Gamepad_LeftY));
	FVector2D R(Axis(EKeys::Gamepad_RightX), Axis(EKeys::Gamepad_RightY));
	if (L.Size() < Dz) L = FVector2D::ZeroVector; else L = L.GetSafeNormal() * FMath::Min(Dead(L.Size(), Dz), 1.f);
	if (R.Size() < Dz) R = FVector2D::ZeroVector; else R = R.GetSafeNormal() * FMath::Min(Dead(R.Size(), Dz), 1.f);
	const float RT = Axis(EKeys::Gamepad_RightTriggerAxis), LT = Axis(EKeys::Gamepad_LeftTriggerAxis);
	const bool bPadActive = !L.IsNearlyZero() || !R.IsNearlyZero() || RT > 0.1f || LT > 0.1f || Key(EKeys::Gamepad_FaceButton_Top)
		|| Key(EKeys::Gamepad_FaceButton_Bottom) || Key(EKeys::Gamepad_FaceButton_Left) || Key(EKeys::Gamepad_FaceButton_Right)
		|| Key(EKeys::Gamepad_LeftShoulder) || Key(EKeys::Gamepad_RightShoulder) || Key(EKeys::Gamepad_DPad_Down) || Key(EKeys::Gamepad_DPad_Up);
	// P44-controls: the rig leaves pad mode only on a key / mouse button or a real mouse move (> MouseModeSwitchDeg per frame),
	// never on a single trackpad / mouse count
	const URJTuning& Tu = URJTuning::Get();
	const bool bMouseMove = Mouse.Size() > Tu.MouseModeSwitchDeg;
	const bool bKbActive = !KWasd.IsNearlyZero() || !KArrow.IsNearlyZero() || bMouseMove || Key(EKeys::F) || Key(EKeys::SpaceBar) || Key(EKeys::LeftShift)
		|| Key(EKeys::LeftMouseButton) || Key(EKeys::RightMouseButton) || Key(EKeys::MiddleMouseButton) || Key(EKeys::V) || Key(EKeys::Tab);
	if (bPadActive) bPadMode = true; else if (bKbActive) bPadMode = false;
	I.bPad = bPadMode;
	// edges read every frame (a button held across a form switch is not a new press)
	const bool eRmb = Pressed(EKeys::RightMouseButton), eMelee = Pressed(EKeys::V) | Pressed(EKeys::MiddleMouseButton);
	const bool ePadX = Pressed(EKeys::Gamepad_FaceButton_Left), ePadB = Pressed(EKeys::Gamepad_FaceButton_Right);

	// Lambo finish (A15 bTriggerRelatch, SPEC_LAMBO 3.8; the car robot only: the jet has no def): the latches for entering Drive with RT
	// held from firing / LT held from aiming, and for leaving Drive for the feet with RT / LT held, are set BEFORE the maps below read
	// RT / LT (set after them, the first Drive frame still took the held RT as throttle and ended the fold's cruise-hold: car_relatch)
	const URJTransformerDef* RelatchDef = P ? P->Def.Get() : nullptr;
	const bool bRelatch = RelatchDef && RelatchDef->bTriggerRelatch && bPadMode;
	if (bRelatch && bCar && !bWasCar)
	{
		const float Fr = P->Tu().FireRelatchTime;
		if (RT > 0.1f && Now - LastRTFireT <= Fr) bCarRTLatched = true;
		if (LT > 0.1f && Now - LastLTAimT <= Fr) bCarLTLatched = true;
	}
	if (bRelatch && !bCar && bWasCar && !bJet)
	{
		if (RT > 0.1f) bFootRTLatched = true;
		if (LT > 0.1f) bFootLTLatched = true;
	}
	if (!bPadMode)
	{
		// P55 (JC, Sat Nov 28: "flip that for the right stick ... Also for the keyboard if that's also inverted"): the CAMERA's
		// up/down is flipped (mouse forward = look down, like the pad's right stick); the jet's mouse aim (steering, not
		// camera) keeps its sign unless C (free look) is held
		I.bFreeLook = Key(EKeys::C);
		I.Look = (bJet && !I.bFreeLook) ? Mouse : FVector2D(Mouse.X, -Mouse.Y);   // the car always uses the flipped look (3.3)
		I.bWalk = Key(EKeys::LeftControl) || Key(EKeys::RightControl) || Key(EKeys::LeftAlt) || Key(EKeys::RightAlt);
		I.Yaw = (Key(EKeys::E) ? 1.f : 0.f) - (Key(EKeys::Q) ? 1.f : 0.f);
		if (bJet)
		{
			// MouseFlight keys: W throttle up to the normal max, Shift held = afterburner, S brake, A/D roll, Q/E yaw, arrows =
			// a Standard keyboard stick (up = nose up; I inverts it with the mouse); LMB guns, RMB tap missile
			I.Boost = (KMove.Y > 0.f || Key(EKeys::LeftShift)) ? Tu.ThrottleMaxStick : 0.f;
			I.bAfterburnerHeld = Key(EKeys::LeftShift);
			I.Brake = KMove.Y < 0.f ? 1.f : 0.f;
			I.Roll = KMove.X;
			I.Move = FVector2D(KArrow.X, KArrow.Y * (S->bInvertMousePitch ? -1.f : 1.f));
			I.Fire = Key(EKeys::LeftMouseButton) ? 1.f : 0.f;
			I.bMissileEdge = eRmb;
		}
		else if (bCar)
		{
			// C8 keyboard: W / Up throttle, S / Down brake-then-reverse, A D / arrows steer, Space handbrake (in FRJInput.Yaw),
			// LMB guns, RMB missile (the jet's vehicle map, A9)
			I.Move = FVector2D(KMove.X, 0.f);
			I.Boost = KMove.Y > 0.f ? 1.f : 0.f;
			I.Brake = KMove.Y < 0.f ? 1.f : 0.f;
			I.Yaw = Key(EKeys::SpaceBar) ? 1.f : 0.f;
			I.Fire = Key(EKeys::LeftMouseButton) ? 1.f : 0.f;
			I.bMissileEdge = eRmb;
		}
		else
		{
			I.Move = KMove;
			I.Boost = Key(EKeys::LeftShift) ? 1.f : 0.f;
			I.Fire = Key(EKeys::LeftMouseButton) ? 1.f : 0.f;
			I.bAim = Key(EKeys::RightMouseButton);
			I.bMeleeEdge = eMelee;
		}
	}
	else
	{
		const float PadInv = S->bInvertPadPitch ? -1.f : 1.f;
		// P55: camera up/down flipped for the right stick (stick up = look down); the jet's left-stick pitch is unchanged
		I.Look = FVector2D(R.X * S->PadLookYawRate * RealDt, -R.Y * S->PadLookPitchRate * RealDt);
		I.Move = bJet ? FVector2D(L.X, -L.Y * PadInv) : L;   // jet: stick back (down) = nose up
		I.Yaw = (Key(EKeys::Gamepad_RightShoulder) ? 1.f : 0.f) - (Key(EKeys::Gamepad_LeftShoulder) ? 1.f : 0.f);
		I.bFreeLook = false;
		if (bJet)
		{
			// RT = analog throttle (0 cruise .. 0.85 JetMaxSpeed; > 0.9 held 0.25 s = afterburner), A held = afterburner at once,
			// LT = brake (+ stick back = high-G turn), X held = guns, B = missile
			I.Boost = bRTLatched ? 0.f : RT; I.Brake = LT;
			I.bAfterburnerHeld = Key(EKeys::Gamepad_FaceButton_Bottom);
			I.Fire = Key(EKeys::Gamepad_FaceButton_Left) ? 1.f : 0.f;
			I.bMissileEdge = ePadB;
		}
		else if (bCar)
		{
			// C8 pad: RT throttle, LT brake-then-reverse, left stick X steer, RB handbrake (FRJInput.Yaw; LB unused; A stays free),
			// X held guns, B missile
			I.Move = FVector2D(L.X, 0.f);
			// Lambo finish (A15, SPEC_LAMBO 3.8): an RT that fired / an LT that aimed on foot just before the fold is not throttle /
			// brake until it is released once
			I.Boost = bCarRTLatched ? 0.f : FMath::Clamp(RT, 0.f, 1.f); I.Brake = bCarLTLatched ? 0.f : FMath::Clamp(LT, 0.f, 1.f);
			I.Yaw = Key(EKeys::Gamepad_RightShoulder) ? 1.f : 0.f;
			I.bFreeLook = Key(EKeys::Gamepad_RightThumbstick);   // 3.3 [A11]: R3 held = look back (keyboard: C, above)
			I.Fire = Key(EKeys::Gamepad_FaceButton_Left) ? 1.f : 0.f;
			I.bMissileEdge = ePadB;
		}
		else
		{
			// on foot: RT fire (hold = auto), LT aim, X punch (B reserved)
			I.Fire = RT > 0.1f ? RT : 0.f;
			I.bAim = LT > 0.3f;
			I.bMeleeEdge = ePadX;
			// Lambo finish (A15, 3.8): RT / LT held through an unfold (the car's throttle / brake) neither fire nor aim until released once
			if (bFootRTLatched) I.Fire = 0.f;
			if (bFootLTLatched) I.bAim = false;
		}
	}
	// P44-controls (SPEC v3 5.1): an RT used for FIRING in the last FireRelatchTime s before a fold is not jet throttle until
	// it is released once (the SPEC 2.3 carry-over stays for Shift)
	if (!bJet && !bCar && RT > 0.1f && bPadMode) LastRTFireT = Now;   // Lambo: RT in Drive is throttle, not fire
	if (bJet && !bWasJet && Now - LastRTFireT <= Tu.FireRelatchTime && RT > 0.1f) bRTLatched = true;
	if (bRTLatched && (RT < 0.1f || !bJet)) bRTLatched = false;
	bWasJet = bJet;
	// Lambo finish (A15 bTriggerRelatch, SPEC_LAMBO 3.8; the car robot only: the jet has no def, its lines above are unchanged):
	// entering Drive with RT held from firing / LT held from aiming -> not throttle / brake until released; leaving Drive for the feet
	// with RT / LT held -> no fire / aim until released
	{
		if (!bCar && !bJet && LT > 0.3f && bPadMode) LastLTAimT = Now;
		if (bCarRTLatched && (RT < 0.1f || !bCar)) bCarRTLatched = false;
		if (bCarLTLatched && (LT < 0.1f || !bCar)) bCarLTLatched = false;
		if (bFootRTLatched && (RT < 0.1f || bCar || bJet)) bFootRTLatched = false;
		if (bFootLTLatched && (LT < 0.1f || bCar || bJet)) bFootLTLatched = false;
		bWasCar = bCar;
	}
	I.bEnemiesToggleEdge = Pressed(EKeys::N) | Pressed(EKeys::Gamepad_DPad_Down);
	// Lambo finish (A5, SPEC_LAMBO 3.4): switch character (Tab / pad D-pad Up); ARJGameMode decides whether it may (on foot only)
	I.bSwitchCharEdge = Pressed(EKeys::Tab) | Pressed(EKeys::Gamepad_DPad_Up);
	I.bTransform = Pressed(EKeys::F) | Pressed(EKeys::Gamepad_FaceButton_Top);
	I.bJump = Pressed(EKeys::SpaceBar) | Pressed(EKeys::Gamepad_FaceButton_Bottom);
	I.bReset = Pressed(EKeys::R);
	// pad View: tap = reset, hold 0.6 s = control card toggle
	if (Key(EKeys::Gamepad_Special_Left)) { if (ViewHeldT < 0.f) ViewHeldT = 0.f; ViewHeldT += RealDt; if (ViewHeldT >= 0.6f && ViewHeldT - RealDt < 0.6f && P) P->ToggleControls(); }
	else { if (ViewHeldT >= 0.f && ViewHeldT < 0.6f) I.bReset = true; ViewHeldT = -1.f; }
	if (Pressed(EKeys::H) && P) P->ToggleControls();
	if (Pressed(EKeys::I))
	{
		S->bInvertMousePitch = !S->bInvertMousePitch; S->bInvertPadPitch = !S->bInvertPadPitch;
		if (!bNoWrite) S->SaveConfig();
	}
	Last = I;
	if (P) P->SetPlayerInput(I);
}
