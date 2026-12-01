#include "RJHUD.h"
#include "RJCharacter.h"
#include "RJCarCharacter.h"
#include "RJPlayerController.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "CanvasItem.h"
#include "Misc/CommandLine.h"
#include "RJCombatComponent.h"   // P44-combat
#include "RJTuning.h"
#include "RJGameMode.h"
#include "RJTransformerDef.h"
#include "EngineUtils.h"
#include "Camera/CameraComponent.h"

void ARJHUD::Text(const FString& S, float X, float Y, const FLinearColor& C, float Scale)
{
	if (!Canvas) return;
	FCanvasTextItem T(FVector2D(X, Y), FText::FromString(S), GEngine->GetMediumFont(), C);
	T.Scale = FVector2D(Scale, Scale);
	T.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.7f));
	Canvas->DrawItem(T);
}

void ARJHUD::Circle(const FVector2D& C, float R, const FLinearColor& Col, int32 Seg)
{
	for (int32 i = 0; i < Seg; ++i)
	{
		const float A0 = 2.f * PI * i / Seg, A1 = 2.f * PI * (i + 1) / Seg;
		DrawLine(C.X + R * FMath::Cos(A0), C.Y + R * FMath::Sin(A0), C.X + R * FMath::Cos(A1), C.Y + R * FMath::Sin(A1), Col, 1.5f);
	}
}

void ARJHUD::DrawHUD()
{
	Super::DrawHUD();
	if (!Canvas) return;
	const float W = Canvas->SizeX, H = Canvas->SizeY, S = FMath::Max(H / 1080.f, 0.6f);
	ARJCharacter* P = Cast<ARJCharacter>(GetOwningPawn());
	ARJPlayerController* PC = Cast<ARJPlayerController>(PlayerOwner);
	// m3 brief 4: the spawn fade holds until the character's textures are resident and its materials compiled
	if (P && !P->IsLookReady()) Fade = 1.f;
	// Lambo finish (A5): and while the second character warms up behind it
	const ARJGameMode* GM = GetWorld() ? Cast<ARJGameMode>(GetWorld()->GetAuthGameMode()) : nullptr;
	if (GM && GM->IsSwitchWarming()) Fade = 1.f;
	// P44-combat: the death fade (the camera holds and pulls back 2 s, fade, respawn after 3 s)
	if (P && P->IsDead() && P->ModeTime > 2.f) Fade = FMath::Max(Fade, FMath::Clamp((P->ModeTime - 2.f) / 0.6f, 0.f, 1.f));
	if (Fade > 0.f)
	{
		DrawRect(FLinearColor(0.f, 0.f, 0.f, Fade), 0.f, 0.f, W, H);
		Fade = FMath::Max(0.f, Fade - GetWorld()->GetDeltaSeconds() * 2.5f);
	}
	if (!P) return;
	const FLinearColor White(1.f, 1.f, 1.f, 0.9f), Lime(0.6f, 1.f, 0.3f, 0.95f), Amber(1.f, 0.7f, 0.2f, 0.95f);
	const ERJMode M = P->GetMode();
	const bool bJet = M == ERJMode::Jet || M == ERJMode::JetBrake;

	if (bJet)
	{
		// aim circle + nose cross
		FVector2D Sc;
		const FVector Loc = P->GetActorLocation();
		if (PlayerOwner->ProjectWorldLocationToScreen(Loc + P->AimDirection() * 100000.f, Sc)) Circle(Sc, 22.f * S, White);
		if (PlayerOwner->ProjectWorldLocationToScreen(Loc + P->WorldAttitude().Vector() * 100000.f, Sc))
		{
			DrawLine(Sc.X - 12 * S, Sc.Y, Sc.X + 12 * S, Sc.Y, Lime, 2.f);
			DrawLine(Sc.X, Sc.Y - 12 * S, Sc.X, Sc.Y + 12 * S, Lime, 2.f);
		}
	}
	ARJCarCharacter* Car = Cast<ARJCarCharacter>(P);   // Lambo phase 2A2 (SPEC_LAMBO 3.5, C9): null for the jet robot
	if (Car && M == ERJMode::Drive)
	{
		// Drive: big km/h, gear + RPM arc (no AGL: the car is on the ground). 2A fix (check_2a minor): sizes as fractions of the
		// screen height in bold white (the engine font's Bold typeface at a pixel size): km/h figure cap height 7 %, gear 4 %,
		// the arc 1.2 % thick (2A2: ~3 %, ~1.7 % grey, 0.4 %)
		auto Bold = [this](const FString& Str, float X, float Y, const FLinearColor& Col, float CapPx, bool bCentre)
		{
			// Slate font size (points at 96 dpi) for a given cap height: cap ~0.72 em, em = size x 96 / 72
			FSlateFontInfo F(GEngine->GetMediumFont(), FMath::Max(1, FMath::RoundToInt(CapPx / 0.72f * 0.75f)), TEXT("Bold"));
			FCanvasTextItem T(FVector2D(X, Y), FText::FromString(Str), F, Col);
			T.bCentreX = bCentre; T.bCentreY = bCentre;
			T.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.8f));
			Canvas->DrawItem(T);
		};
		const FLinearColor BoldWhite(1.f, 1.f, 1.f, 1.f);
		const FVector2D C(W * 0.10f, H * 0.82f);
		const float R = 0.075f * H, Thick = 0.012f * H;
		const float Red = FMath::Max(Car->HudRpmRed(), 1000.f);
		const float Fr = FMath::Clamp(Car->HudRpm() / Red, 0.f, 1.f);
		const int32 Seg = 48;
		const float A0 = PI * 0.75f, Span = PI * 1.5f;   // a 270 deg arc, open at the bottom
		for (int32 i = 0; i < Seg; ++i)
		{
			const float T0 = float(i) / Seg, T1 = float(i + 1) / Seg;
			const float Aa = A0 + Span * T0, Ab = A0 + Span * T1 + 0.01f;
			const FLinearColor Col = T1 <= Fr ? (T1 > 0.88f ? FLinearColor(1.f, 0.2f, 0.15f, 0.95f) : Lime) : FLinearColor(1.f, 1.f, 1.f, 0.3f);
			DrawLine(C.X + R * FMath::Cos(Aa), C.Y + R * FMath::Sin(Aa), C.X + R * FMath::Cos(Ab), C.Y + R * FMath::Sin(Ab), Col, Thick);
		}
		// 2B repair (critic_2b_drive 10): the gear reads N in a crash; the figure is the HORIZONTAL (ground) speed, never the fall
		const int32 Gear = Car->HudGear();
		const bool bCrashHud = Car->CrashPhaseNow() > 0;
		Bold(bCrashHud ? FString(TEXT("N")) : (Gear < 0 ? FString(TEXT("R")) : FString::FromInt(FMath::Max(Gear, 1))), C.X, C.Y, BoldWhite, 0.04f * H, true);
		const float Kx = C.X + R + 0.03f * H, KCap = 0.07f * H;
		Bold(FString::Printf(TEXT("%.0f"), Car->HudSpeedCm() * 0.036f), Kx, C.Y - KCap * 1.05f, BoldWhite, KCap, false);   // 2B repair 3: along the floor
		Bold(TEXT("km/h"), Kx + 0.004f * H, C.Y + KCap * 0.45f, BoldWhite, 0.022f * H, false);
	}
	else if (M != ERJMode::Robot && M != ERJMode::Dash && M != ERJMode::Land)
	{
		Text(FString::Printf(TEXT("%4.0f km/h"), P->GetSpeed() * 0.036f), W * 0.06f, H * 0.80f, White, 1.4f * S);
		Text(FString::Printf(TEXT("%5.0f m"), P->AGL() / 100.f), W * 0.06f, H * 0.80f + 34.f * S, White, 1.4f * S);
	}
	// character badge (3.5): on the car robot; Lambo finish (A5): JET on the jet robot when the switch exists (two characters)
	if (!Car && GM && GM->SwitchAvailable())
	{
		FSlateFontInfo F(GEngine->GetMediumFont(), FMath::Max(1, FMath::RoundToInt(0.03f * H / 0.72f * 0.75f)), TEXT("Bold"));
		FCanvasTextItem T(FVector2D(W * 0.06f, H * 0.06f), FText::FromString(TEXT("JET")), F, Lime);
		T.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.8f));
		Canvas->DrawItem(T);
	}
	if (Car)
	{
		// 2A fix: a bold 3 % badge (2A2's 1.3 x medium font read ~10 px at 720p)
		FSlateFontInfo F(GEngine->GetMediumFont(), FMath::Max(1, FMath::RoundToInt(0.03f * H / 0.72f * 0.75f)), TEXT("Bold"));
		FCanvasTextItem T(FVector2D(W * 0.06f, H * 0.06f), FText::FromString(TEXT("CAR")), F, Lime);
		T.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.8f));
		Canvas->DrawItem(T);
	}
	// transform pip
	const float Pip = P->GetWorld()->GetTimeSeconds() - 0.f;
	if (P->IsTransformPending() || (P->ModeTime < 0.6f && (M == ERJMode::Fold || M == ERJMode::JetBrake || M == ERJMode::Unfold || M == ERJMode::Dash)))
	{
		const FVector2D C(W * 0.5f, H * 0.88f);
		for (int32 r = 6; r <= 10; r += 2) Circle(C, r * S, Amber, 16);
	}
	(void)Pip;
	if (P->IsBoundaryCue()) Text(TEXT("TURN BACK"), W * 0.5f - 80.f * S, H * 0.2f, Amber, 2.f * S);
	DrawCombat(P, W, H, S);   // P44-combat

	// control card (m4: -rjnocard hides only the card for captures; the speed / height readout, aim circle, pip stay)
	static const bool bNoCard = FParse::Param(FCommandLine::Get(), TEXT("rjnocard"));
	// Lambo finish (A19 bAutoCarCard): the car's control card shows by itself for CarCardSeconds after the first fold of a session (H /
	// hold View still toggle the cards); at spawn the car robot shows its on-foot card (the jet robot's map)
	const URJTransformerDef* CD = Car ? Car->Def.Get() : nullptr;
	const bool bAutoCar = Car && CD && CD->bAutoCarCard && Car->FirstFoldT >= 0.f && Car->GetWorldTime() - Car->FirstFoldT < CD->CarCardSeconds;
	if (!bNoCard && Car && P->TransformCount == 0 && P->ShowControls())
	{
		const float X = W * 0.70f, Y0 = H * 0.08f, L = 26.f * S;
		const bool bSw = GM && GM->SwitchAvailable();
		const TCHAR* Lines[] = {
			TEXT("CONTROLS            keyboard / pad"),
			TEXT("Run / steer         WASD / left stick"),
			TEXT("Walk                hold Ctrl / stick half"),
			TEXT("Camera              mouse / right stick"),
			TEXT("Transform to car    F / Y"),
			TEXT("Jump                Space / A"),
			TEXT("Fire blaster        LMB / RT"),
			TEXT("Aim                 hold RMB / LT"),
			TEXT("Punch (x3 combo)    V / X"),
			TEXT("Switch robot        Tab / d-pad up"),
			TEXT("Enemies on / off    N / d-pad down"),
			TEXT("Hide this card  H / hold View     Pause Esc"),
		};
		const int32 N = UE_ARRAY_COUNT(Lines);
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.45f), X - 16.f * S, Y0 - 12.f * S, W * 0.28f, L * (N - (bSw ? 0 : 1) + 0.5f));
		for (int32 i = 0, k = 0; i < N; ++i) { if (i == 9 && !bSw) continue; Text(Lines[i], X, Y0 + k * L, i == 0 ? Lime : White, 0.95f * S); ++k; }
	}
	else if (!bNoCard && Car && (bAutoCar || (P->ShowControls() && P->GetMode() == ERJMode::Drive && P->TransformCount == 0)))
	{
		// the car robot's own control card (3.4 / 3.5; on foot it keeps the jet robot's map)
		const float X = W * 0.70f, Y0 = H * 0.08f, L = 26.f * S;
		const TCHAR* Lines[] = {
			TEXT("CAR CONTROLS        keyboard / pad"),
			TEXT("Throttle            W / RT"),
			TEXT("Brake, reverse      S / LT"),
			TEXT("Steer               A D / left stick"),
			TEXT("Handbrake (drift)   Space / RB"),
			TEXT("Camera              mouse / right stick"),
			TEXT("Look back           hold C / R3"),
			TEXT("Transform           F / Y"),
			TEXT("Guns / missile      LMB / X   RMB / B"),
			TEXT("Hide this card  H / hold View     Pause Esc"),
		};
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.45f), X - 16.f * S, Y0 - 12.f * S, W * 0.28f, L * (UE_ARRAY_COUNT(Lines) + 0.5f));
		for (int32 i = 0; i < UE_ARRAY_COUNT(Lines); ++i) Text(Lines[i], X, Y0 + i * L, i == 0 ? Lime : White, 0.95f * S);
	}
	else if (!bNoCard && !Car && P->ShowControls() && P->TransformCount == 0)
	{
		const float X = W * 0.70f, Y0 = H * 0.08f, L = 26.f * S;
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.45f), X - 16.f * S, Y0 - 12.f * S, W * 0.28f, L * ((GM && GM->SwitchAvailable()) ? 18.5f : 17.5f));
		if (GM && GM->SwitchAvailable()) Text(TEXT("Switch robot        Tab / d-pad up"), X, Y0 + 17.f * L, White, 0.95f * S);   // Lambo finish (A5)
		const TCHAR* Lines[] = {
			TEXT("CONTROLS            keyboard / pad"),
			TEXT("Run / steer         WASD / left stick"),
			TEXT("Walk                hold Ctrl / stick half"),
			TEXT("Camera              mouse / right stick"),
			TEXT("Transform           F / Y"),
			TEXT("Jump                Space / A"),
			TEXT("Fire blaster        LMB / RT"),
			TEXT("Aim                 hold RMB / LT"),
			TEXT("Punch (x3 combo)    V / X"),
			TEXT("Jet: aim            mouse  (pad: stick)"),
			TEXT("Jet: throttle/brake W,Shift / RT   S / LT"),
			TEXT("Jet: guns           LMB / X"),
			TEXT("Jet: roll / yaw     A D / stick   Q E / LB RB"),
			TEXT("Free look           hold C"),
			TEXT("Enemies on / off    N / d-pad down"),
			TEXT("Back to tower  R / View    Invert pitch  I"),
			TEXT("Hide this card  H / hold View     Pause Esc"),
		};
		for (int32 i = 0; i < UE_ARRAY_COUNT(Lines); ++i) Text(Lines[i], X, Y0 + i * L, i == 0 ? Lime : White, 0.95f * S);
	}
	// Lambo finish (A19): the 5 s control hint at spawn and after each switch (bottom centre)
	if (GM && GM->HintOn())
	{
		FSlateFontInfo F(GEngine->GetMediumFont(), FMath::Max(1, FMath::RoundToInt(0.026f * H / 0.72f * 0.75f)), TEXT("Bold"));
		FCanvasTextItem T(FVector2D(W * 0.5f, H * 0.80f), FText::FromString(TEXT("D-pad Up / Tab: switch robot  -  Y / F: transform")), F, FLinearColor(1.f, 1.f, 1.f, 0.95f));
		T.bCentreX = true; T.bCentreY = true;
		T.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.85f));
		Canvas->DrawItem(T);
	}
	if (PC && PC->IsPausedMenu())
	{
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.55f), 0.f, 0.f, W, H);
		Text(TEXT("PAUSED"), W * 0.5f - 70.f * S, H * 0.38f, White, 2.4f * S);
		Text(TEXT("Resume: Esc / Enter / A"), W * 0.5f - 130.f * S, H * 0.46f, White, 1.2f * S);
		Text(PC->QuitPresses() == 0 ? TEXT("Quit: press Q / B twice") : TEXT("Press Q / B again to quit"), W * 0.5f - 130.f * S, H * 0.50f, Amber, 1.2f * S);
	}
	// Lambo finish (A5, 3.9 playfeel-17): the switch's full-screen dip over everything (the swap is on its darkest frame)
	if (GM)
	{
		const float Dip = GM->SwitchDipAlpha();
		if (Dip > 0.f) DrawRect(FLinearColor(0.f, 0.f, 0.f, FMath::Clamp(Dip, 0.f, 1.f)), 0.f, 0.f, W, H);
	}
}

// ================================================================================================ P44-combat HUD (SPEC v3 7.5)
void ARJHUD::DrawCombat(ARJCharacter* P, float W, float H, float S)
{
	URJCombatComponent* K = P->Combat;
	if (!K) return;
	const float Now = P->GetWorldTime();
	const FLinearColor White(1.f, 1.f, 1.f, 0.9f), Red(1.f, 0.15f, 0.1f, 0.95f), Cyan(0.3f, 0.9f, 1.f, 0.95f), Amber(1.f, 0.7f, 0.2f, 0.95f);
	const ERJMode M = P->GetMode();
	const bool bJet = M == ERJMode::Jet;
	// red vignette below 25 % health (edges)
	const float Hf = K->HealthFrac();
	if (Hf < 0.25f && !P->IsDead())
	{
		const float A = (0.25f - Hf) / 0.25f * (0.35f + 0.1f * FMath::Sin(Now * 6.f));
		const float B = 60.f * S;
		for (int32 i = 0; i < 6; ++i)
		{
			const float a = A * (1.f - i / 6.f) * 0.6f, o = i * B / 6.f;
			DrawRect(FLinearColor(0.6f, 0.f, 0.f, a), 0.f, o, W, B / 6.f);
			DrawRect(FLinearColor(0.6f, 0.f, 0.f, a), 0.f, H - o - B / 6.f, W, B / 6.f);
			DrawRect(FLinearColor(0.6f, 0.f, 0.f, a), o, 0.f, B / 6.f, H);
			DrawRect(FLinearColor(0.6f, 0.f, 0.f, a), W - o - B / 6.f, 0.f, B / 6.f, H);
		}
	}
	// segmented health bar (bottom-left)
	{
		const int32 Seg = 10;
		const float X0 = W * 0.06f, Y0 = H * 0.92f, SW = 26.f * S, SH = 10.f * S, Gap = 3.f * S;
		const bool bBlink = K->IsInvulnerable() && !P->IsDowned() && FMath::Fmod(Now, 0.3f) < 0.15f;
		for (int32 i = 0; i < Seg; ++i)
		{
			const float Fill = FMath::Clamp(Hf * Seg - i, 0.f, 1.f);
			DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.5f), X0 + i * (SW + Gap), Y0, SW, SH);
			if (Fill > 0.f) DrawRect(bBlink ? White : (Hf < 0.25f ? Red : FLinearColor(0.55f, 1.f, 0.35f, 0.9f)), X0 + i * (SW + Gap), Y0, SW * Fill, SH);
		}
	}
	// robot crosshair + heat arc / jet gun cross
	const FVector2D C(W * 0.5f, H * 0.5f);
	if (M == ERJMode::Robot && (K->bAiming || K->BlasterDeployA > 0.5f))
	{
		const float R = (K->bAiming ? 10.f : 14.f) * S;
		const FLinearColor Cc = K->bOverheated ? Red : White;
		DrawLine(C.X - R - 6 * S, C.Y, C.X - R, C.Y, Cc, 2.f); DrawLine(C.X + R, C.Y, C.X + R + 6 * S, C.Y, Cc, 2.f);
		DrawLine(C.X, C.Y - R - 6 * S, C.X, C.Y - R, Cc, 2.f); DrawLine(C.X, C.Y + R, C.X, C.Y + R + 6 * S, Cc, 2.f);
		// heat arc (right side, 0..100)
		const int32 N = 20; const float AR = 30.f * S;
		for (int32 i = 0; i < N; ++i)
		{
			const float F0 = i / float(N), F1 = (i + 1) / float(N);
			if (F0 * 100.f > K->Heat) break;
			const float A0 = FMath::DegreesToRadians(60.f - 120.f * F0), A1 = FMath::DegreesToRadians(60.f - 120.f * F1);
			DrawLine(C.X + AR * FMath::Cos(A0), C.Y + AR * FMath::Sin(A0), C.X + AR * FMath::Cos(A1), C.Y + AR * FMath::Sin(A1), K->bOverheated ? Red : FLinearColor::LerpUsingHSV(Cyan, Amber, F0), 3.f);
		}
		if (K->bOverheated) Text(TEXT("OVERHEAT"), C.X + 40.f * S, C.Y - 10.f * S, Red, 0.9f * S);
	}
	if (bJet && PlayerOwner)
	{
		// the gun cross: where the rounds go (the aim if within the cone of the nose, else the nose)
		FVector2D Sc;
		if (PlayerOwner->ProjectWorldLocationToScreen(P->GetActorLocation() + P->WorldAttitude().Vector() * 60000.f, Sc))
		{
			const FLinearColor Gc = K->bGunsOverheated ? Red : FLinearColor(1.f, 1.f, 1.f, 0.6f);
			DrawLine(Sc.X - 6 * S, Sc.Y - 6 * S, Sc.X + 6 * S, Sc.Y + 6 * S, Gc, 1.5f);
			DrawLine(Sc.X - 6 * S, Sc.Y + 6 * S, Sc.X + 6 * S, Sc.Y - 6 * S, Gc, 1.5f);
			if (K->bGunsOverheated) Text(TEXT("GUNS HOT"), Sc.X + 14.f * S, Sc.Y + 8.f * S, Red, 0.8f * S);
		}
	}
	// hit marker: white X 0.15 s (+ red and ENEMY DOWN on a kill)
	if (Now - K->LastHitMarkerT < (K->bLastHitKill ? 1.2f : 0.15f))
	{
		const FLinearColor Hc = K->bLastHitKill ? Red : White;
		const float A = 8.f * S, B = 16.f * S;
		DrawLine(C.X - B, C.Y - B, C.X - A, C.Y - A, Hc, 2.f); DrawLine(C.X + B, C.Y - B, C.X + A, C.Y - A, Hc, 2.f);
		DrawLine(C.X - B, C.Y + B, C.X - A, C.Y + A, Hc, 2.f); DrawLine(C.X + B, C.Y + B, C.X + A, C.Y + A, Hc, 2.f);
		if (K->bLastHitKill) Text(TEXT("ENEMY DOWN"), C.X - 70.f * S, C.Y + 40.f * S, Red, 1.2f * S);
	}
	// damage direction arc (1 s)
	if (Now - K->LastHurtT < 1.f && !K->LastHurtDir.IsNearlyZero() && P->Cam)
	{
		const float CamYaw = P->Cam->GetComponentRotation().Yaw;
		const float Rel = FMath::DegreesToRadians(FRotator::NormalizeAxis(K->LastHurtDir.Rotation().Yaw - CamYaw) - 90.f);
		const float R = 120.f * S, A = 1.f - (Now - K->LastHurtT);
		for (int32 i = -4; i < 4; ++i)
		{
			const float A0 = Rel + i * 0.06f, A1 = Rel + (i + 1) * 0.06f;
			DrawLine(C.X + R * FMath::Cos(A0), C.Y + R * FMath::Sin(A0), C.X + R * FMath::Cos(A1), C.Y + R * FMath::Sin(A1), FLinearColor(1.f, 0.1f, 0.05f, A), 4.f);
		}
	}
	// enemy markers: red corner brackets + distance (health bar under 400 m or recently hit); off-screen edge arrows
	if (PlayerOwner)
	{
		for (TActorIterator<ARJCharacter> It(GetWorld()); It; ++It)
		{
			ARJCharacter* E = *It;
			if (E == P || E->Team == P->Team || E->IsDead() || E->IsHidden()) continue;
			const FVector L = E->GetActorLocation();
			const float D = FVector::Dist(L, P->GetActorLocation());
			FVector2D Sc;
			const FVector ToE = (L - (P->Cam ? P->Cam->GetComponentLocation() : P->GetActorLocation()));
			const bool bFront = P->Cam && FVector::DotProduct(ToE, P->Cam->GetForwardVector()) > 0.f;
			if (bFront && PlayerOwner->ProjectWorldLocationToScreen(L, Sc) && Sc.X > 0 && Sc.Y > 0 && Sc.X < W && Sc.Y < H)
			{
				const float B = FMath::Clamp(400000.f / FMath::Max(D, 1000.f), 10.f, 40.f) * S, T = 6.f * S;
				for (int32 sx = -1; sx <= 1; sx += 2) for (int32 sy = -1; sy <= 1; sy += 2)
				{
					DrawLine(Sc.X + sx * B, Sc.Y + sy * B, Sc.X + sx * (B - T), Sc.Y + sy * B, Red, 2.f);
					DrawLine(Sc.X + sx * B, Sc.Y + sy * B, Sc.X + sx * B, Sc.Y + sy * (B - T), Red, 2.f);
				}
				Text(FString::Printf(TEXT("%.0f m"), D / 100.f), Sc.X - 18.f * S, Sc.Y + B + 2.f * S, Red, 0.75f * S);
				const bool bRecent = E->Combat && Now - E->Combat->LastHurtT < 3.f;
				if (E->Combat && (D < 40000.f || bRecent))
				{
					const float BW = 2.f * B;
					DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.5f), Sc.X - B, Sc.Y - B - 8.f * S, BW, 4.f * S);
					DrawRect(Red, Sc.X - B, Sc.Y - B - 8.f * S, BW * E->Combat->HealthFrac(), 4.f * S);
				}
			}
			else if (P->Cam)
			{
				// off-screen: an arrow on the screen edge toward it
				const FVector Lc = P->Cam->GetComponentTransform().InverseTransformVectorNoScale(ToE);
				FVector2D Dd(Lc.Y, -Lc.Z);
				if (Dd.IsNearlyZero()) Dd = FVector2D(1.f, 0.f);
				Dd.Normalize();
				const FVector2D Ep(C.X + Dd.X * (W * 0.45f), C.Y + Dd.Y * (H * 0.42f));
				const FVector2D Pr(-Dd.Y, Dd.X);
				const FVector2D Tip = Ep + Dd * 14.f * S, L1 = Ep + Pr * 8.f * S, L2 = Ep - Pr * 8.f * S;
				DrawLine(Tip.X, Tip.Y, L1.X, L1.Y, Red, 2.f); DrawLine(Tip.X, Tip.Y, L2.X, L2.Y, Red, 2.f); DrawLine(L1.X, L1.Y, L2.X, L2.Y, Red, 2.f);
			}
		}
	}
	// crash recovery prompt
	if (P->GetCrashPhase() == 5) Text(TEXT("move to get up"), W * 0.5f - 70.f * S, H * 0.62f, Amber, 1.f * S);
}
