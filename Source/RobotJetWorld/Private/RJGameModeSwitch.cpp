// Lambo finish (world role, Mon Nov 30 2026; SPEC_LAMBO 0.3 A5 / A15 / A19, 3.9, 4.5 car_switch / car_first_launch): the jet robot and
// the car robot in ONE session. The startup order (-rjchar > the saved choice > the first launch with the car content = the car robot
// at DA_Car.StreetStart > the jet), the second pawn (spawned at startup, warmed behind the spawn fade, parked), the switch (Tab / pad
// D-pad Up; on foot on the ground, the 1 s cooldown after a transform or a switch, room for the other capsule; a 0.2 s full-screen dip
// with the swap on its darkest frame; Possess + the 0.4 s camera blend between the two arm lengths), the A19 hint, the saved choice,
// the CSV's world columns and the switch bots.
// Rule J: a -rjbot run without -rjchar and without -rjfirstlaunch is the jet at once (nothing read, nothing loaded) and never spawns a
// second pawn (only car_switch* and the first-launch hook do); the jet's paths never reach this code.
#include "RJGameMode.h"
#include "RobotJetWorld.h"
#include "RJCharacter.h"
#include "RJCarCharacter.h"
#include "RJPlayerController.h"
#include "RJTransformerDef.h"
#include "RJTuning.h"
#include "RJMovement.h"
#include "RJCombatComponent.h"
#include "RJAudioComponent.h"
#include "RJGameConfig.h"
#include "RJAudioCues.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "Engine/OverlapResult.h"
#include "Kismet/GameplayStatics.h"
#include "Camera/PlayerCameraManager.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "Misc/SecureHash.h"
#include "Misc/ConfigCacheIni.h"
#include "HAL/FileManager.h"

static const TCHAR* GUserSection = TEXT("[/Script/RobotJetWorld.RJUserSettings]");

URJTransformerDef* ARJGameMode::CarDef() const
{
	ARJGameMode* Self = const_cast<ARJGameMode*>(this);
	if (!Self->bCarDefTried)
	{
		Self->bCarDefTried = true;
		Self->CarDefCache = LoadObject<URJTransformerDef>(nullptr, TEXT("/Game/RobotJet/Data/Car/DA_Car.DA_Car"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
	return Self->CarDefCache;
}

URJAudioCues* ARJGameMode::SwitchCues() const
{
	// Lambo finish (sound): the switch's char_switch / deny cues: the car def's config's cue asset (DA_AudioCues_Car), both directions
	const URJTransformerDef* D = CarDef();
	return (D && D->Config) ? D->Config->AudioCues.Get() : nullptr;
}

// ---------------------------------------------------------------------------------------------- the start (A5 / A19)
FString ARJGameMode::DecideStartCharacter()
{
	// 3.9: "startup -rjchar= (tests) > saved > first launch with the car content = the car robot at DA_Car.StreetStart [A19] > jet; a -rjbot
	// run without -rjchar and without the test hook -rjfirstlaunch is the jet (no saved choice read; the golden runs never see it)"
	const TCHAR* Cmd = FCommandLine::Get();
	FString Bot;
	const bool bBot = FParse::Value(Cmd, TEXT("rjbot="), Bot) && !Bot.IsEmpty();
	bFirstLaunchTest = FParse::Param(Cmd, TEXT("rjfirstlaunch"));
	if (bBot && !bFirstLaunchTest) { StartWhy = TEXT("bot run"); return TEXT("jet"); }
	if (bFirstLaunchTest)
	{
		if (!FParse::Value(Cmd, TEXT("rjsettings="), SettingsFile) || SettingsFile.IsEmpty())
		{
			UE_LOG(LogRJ, Error, TEXT("-rjfirstlaunch needs -rjsettings=<scratch file> (a test never reads or writes the real settings): the jet"));
			bFirstLaunchTest = false; StartWhy = TEXT("first-launch hook without -rjsettings");
			return TEXT("jet");
		}
		if (FPaths::IsRelative(SettingsFile)) SettingsFile = FPaths::ProjectSavedDir() / TEXT("RJTest") / SettingsFile;
	}
	URJTransformerDef* D = CarDef();
	if (!D) { StartWhy = TEXT("no car content"); return TEXT("jet"); }
	FString Saved;
	if (D->bRememberCharacter) ReadSavedCharacter(Saved);
	if (Saved.Equals(TEXT("car"), ESearchCase::IgnoreCase)) { StartWhy = TEXT("saved car"); bStartAtStreet = true; return TEXT("car"); }
	if (Saved.Equals(TEXT("jet"), ESearchCase::IgnoreCase)) { StartWhy = TEXT("saved jet"); return TEXT("jet"); }
	if (D->bFirstLaunchCar) { StartWhy = TEXT("first launch with the car content"); bStartAtStreet = true; return TEXT("car"); }
	StartWhy = TEXT("default");
	return TEXT("jet");
}

static FString UserIniGet(const FString& Text, const FString& Key)
{
	TArray<FString> Lines; Text.ParseIntoArrayLines(Lines);
	bool bIn = false;
	for (const FString& L0 : Lines)
	{
		const FString L = L0.TrimStartAndEnd();
		if (L.StartsWith(TEXT("["))) { bIn = L.Equals(GUserSection, ESearchCase::IgnoreCase); continue; }
		if (bIn && L.StartsWith(Key + TEXT("="))) return L.Mid(Key.Len() + 1).TrimStartAndEnd();
	}
	return FString();
}

bool ARJGameMode::ReadSavedCharacter(FString& Out) const
{
	Out.Reset();
	if (bFirstLaunchTest)
	{
		// the test hook: URJUserSettings::Character from the scratch file only (its own ini section)
		FString Text;
		if (FFileHelper::LoadFileToString(Text, *SettingsFile)) Out = UserIniGet(Text, TEXT("Character"));
		return true;
	}
	Out = URJUserSettings::Get()->Character;
	return true;
}

void ARJGameMode::SaveCharacter(const FString& Ch)
{
	URJTransformerDef* D = CarDef();
	if (!D || !D->bRememberCharacter) return;
	if (bFirstLaunchTest)
	{
		FFileHelper::SaveStringToFile(FString(GUserSection) + TEXT("\nCharacter=") + Ch + TEXT("\n"), *SettingsFile);
		Note(FString::Printf(TEXT("char switch: the choice %s saved to the test settings %s"), *Ch, *SettingsFile));
		return;
	}
	if (!Scenario.IsEmpty()) return;   // a bot run never writes the owner's settings
	const ARJPlayerController* PC = Cast<ARJPlayerController>(UGameplayStatics::GetPlayerController(this, 0));
	if (PC && PC->bNoWrite) return;
	URJUserSettings* S = URJUserSettings::Get();
	S->Character = Ch;
	S->SaveConfig();
	UE_LOG(LogRJ, Display, TEXT("char switch: the choice %s saved (URJUserSettings::Character)"), *Ch);
}

// ---------------------------------------------------------------------------------------------- the second pawn
bool ARJGameMode::WantSecondPawn(ARJCharacter* C) const
{
	// normal play and the first-launch hook: whenever the car content allows the switch; a bot run only in the switch scenarios
	// (3.9: a second ARJCharacter shifts TActorIterator order and UObject ids: never in a jet scenario, rule J)
	if (!C) return false;
	const bool bNormal = Scenario.IsEmpty() || bFirstLaunchTest;
	if (!bNormal && !Scenario.StartsWith(TEXT("car_switch")) && Scenario != TEXT("car_relatch")) return false;
	URJTransformerDef* D = CarDef();
	if (!D || !D->bCharSwitch) return false;
	// the car robot switches with the jet robot; another car def (the C7 proxy) has no robot on foot to switch from
	if (Cast<ARJCarCharacter>(C) && C->Def != D) return false;
	return true;
}

ARJCharacter* ARJGameMode::SpawnSecondPawn(bool bCar, const FTransform& At)
{
	URJTransformerDef* D = bCar ? CarDef() : nullptr;
	UClass* Cls = bCar ? (D && D->PawnClass ? D->PawnClass.Get() : ARJCarCharacter::StaticClass()) : DefaultPawnClass.Get();
	if (!Cls || !Cls->IsChildOf(ARJCharacter::StaticClass())) return nullptr;
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	SP.bDeferConstruction = true;
	SP.ObjectFlags |= RF_Transient;
	ARJCharacter* P = GetWorld()->SpawnActor<ARJCharacter>(Cls, At, SP);
	if (!P) return nullptr;
	P->Def = D;
	P->SetActorEnableCollision(false);   // it never touches the player while it warms
	P->FinishSpawning(At);
	P->SetSpawn(At.GetLocation(), At.Rotator().Yaw);
	P->SetWarmup();
	Note(FString::Printf(TEXT("char switch: second pawn %s (%s, def %s) spawned at %s, warming up"), *P->GetName(), *Cls->GetName(), *GetNameSafe(D), *At.GetLocation().ToCompactString()));
	return P;
}

// ---------------------------------------------------------------------------------------------- the switch
float ARJGameMode::SwitchDipAlpha() const
{
	if (!bSwitchPending || DipLen <= 0.f) return 0.f;
	// down over 40 % of the dip, black over the middle 20 % (the swap frame is the first black one), up over the last 40 %
	const float A = DipT / DipLen;
	if (A < 0.4f) return FMath::Clamp(A / 0.4f, 0.f, 1.f);
	if (A < 0.6f) return 1.f;
	return FMath::Clamp(1.f - (A - 0.6f) / 0.4f, 0.f, 1.f);
}

bool ARJGameMode::HintOn() const
{
	if (!OtherChar.IsValid() || HintT0 < -50.f) return false;   // (no second character: DA_Car is never loaded here, rule J)
	const URJTransformerDef* D = CarDef();
	return D && D->HintSeconds > 0.f && T - HintT0 < D->HintSeconds;
}

bool ARJGameMode::OtherFits(ARJCharacter* From, ARJCharacter* To, FVector& OutAt) const
{
	// the other capsule at the same place: its bottom on the bottom of this one (3.9 "only if the other capsule fits")
	const float HalfF = From->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	OutAt = From->GetActorLocation() + FVector(0.f, 0.f, To->CapsuleHalf() - HalfF);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCharSwitch), false, From);
	Q.AddIgnoredActor(To);
	// (2 cm up: the standing capsule floats on its floor by the movement's contact band; the floor itself is no obstacle)
	return !GetWorld()->OverlapBlockingTestByProfile(OutAt + FVector(0.f, 0.f, 2.f), FQuat::Identity, TEXT("RJ_RobotPawn"),
		FCollisionShape::MakeCapsule(To->CapsuleRadius(), To->CapsuleHalf()), Q);
}

void ARJGameMode::DoSwap(ARJCharacter* From, ARJCharacter* To, const FVector& At)
{
	URJTransformerDef* D = CarDef();
	SwitchRealT0 = FPlatformTime::Seconds();
	const float Yaw = From->GetActorRotation().Yaw;
	const FVector V = From->GetVelocity();
	const FVector Vh = FVector(V.X, V.Y, 0.f).GetClampedToMaxSize(To->Tu().RunSpeed);   // 3.9: clamped to its run speed
	const float HpFrac = From->Combat ? From->Combat->HealthFrac() : 1.f;             // 3.9: HP copied
	const FRJInput Pend = From->PendingInput();
	const bool bBot = From->IsBotDriven();
	const FRotator CR = From->GetCamRot();
	const bool bToCar = Cast<ARJCarCharacter>(To) != nullptr;
	From->LastEventNames += FString::Printf(TEXT("char_swap:%s:%s:%s:%s "), Cast<ARJCarCharacter>(From) ? TEXT("car") : TEXT("jet"), bToCar ? TEXT("car") : TEXT("jet"),
		*From->GetName(), *To->GetName());
	From->SetParked(true);
	APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0);
	if (PC)
	{
		// Possess first (APawn::Restart stops the movement and resets the movement mode), without the engine's instant view-target cut
		PC->bAutoManageActiveCameraTarget = false;
		PC->Possess(To);
		PC->bAutoManageActiveCameraTarget = true;
	}
	To->PlaceForSwitch(At, Yaw, Vh, CR);
	To->InheritFrameClock(From);
	if (To->Combat && From->Combat) { To->Combat->HP = FMath::Clamp(HpFrac, 0.f, 1.f) * To->Combat->MaxHP; To->Combat->LastDamageT = -100.f; }
	if (bBot) To->SetBotInput(Pend);
	// the camera: the view of the last rendered frame (the old robot's camera) is held by a camera actor and the camera manager blends
	// it into the new pawn's arm over SwitchCamBlend (a hidden parked pawn is not a usable view target: the manager fell back to its
	// eyes, a view from inside the new robot, lw_cam1)
	if (PC && PC->PlayerCameraManager)
	{
		const FMinimalViewInfo Pov = PC->PlayerCameraManager->GetCameraCacheView();
		ACameraActor* CA = SwitchCamActor.Get();
		if (!CA)
		{
			FActorSpawnParameters Sp; Sp.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			CA = GetWorld()->SpawnActor<ACameraActor>(Pov.Location, Pov.Rotation, Sp);
			SwitchCamActor = CA;
		}
		if (CA)
		{
			CA->SetActorLocationAndRotation(Pov.Location, Pov.Rotation);
			CA->GetCameraComponent()->SetFieldOfView(Pov.FOV);
			if (From->Cam) CA->GetCameraComponent()->PostProcessSettings = From->Cam->PostProcessSettings;
			PC->SetViewTarget(CA);
		}
		PC->SetViewTargetWithBlend(To, D ? D->SwitchCamBlend : 0.4f, VTBlend_Cubic);
	}
	OtherChar = From;
	LastSwitchT = T; HintT0 = T; ++SwitchCount;
	To->NoteNextRow(FString::Printf(TEXT("char_in:%s:%s:%.1f:%.1f:%.1f"), bToCar ? TEXT("car") : TEXT("jet"), *To->GetName(), Vh.Size(), HpFrac * 100.f, V.Size2D()));
	SaveCharacter(bToCar ? TEXT("car") : TEXT("jet"));
	UE_LOG(LogRJ, Display, TEXT("RJTEST t=%.3f char switch %d: %s -> %s at %s yaw %.1f, v %.0f -> %.0f cm/s, hp %.0f %%"), T, SwitchCount, *From->GetName(), *To->GetName(),
		*At.ToCompactString(), Yaw, V.Size2D(), Vh.Size(), HpFrac * 100.f);
}

void ARJGameMode::TickCharSwitch(ARJCharacter* C, float Dt)
{
	if (!C) return;
	URJTransformerDef* D = CarDef();
	ARJCharacter* O = OtherChar.Get();
	// the warm-up of the second pawn (behind the spawn fade): parked once its look is ready (a few frames at least)
	if (bOtherWarming)
	{
		++OtherWarmFrames;
		if (!O) bOtherWarming = false;
		else if (OtherWarmFrames >= 3 && O->IsLookReady())
		{
			O->SetParked(true);
			bOtherWarming = false;
			Note(FString::Printf(TEXT("char switch: %s warmed (%d frames) and parked"), *O->GetName(), OtherWarmFrames));
		}
		return;
	}
	if (bSwitchPending)
	{
		DipT += Dt;
		if (!bSwitchSwapped && DipT >= 0.4f * DipLen)
		{
			bSwitchSwapped = true;
			ARJCharacter* From = SwitchFrom.Get();
			FString Why; FVector At;
			if (From && From == C && O && From->CanSwitchNow(Why) && OtherFits(From, O, At)) DoSwap(From, O, At);
			else
			{
				if (Why.IsEmpty()) Why = !O ? TEXT("none") : TEXT("room");
				C->LastEventNames += FString::Printf(TEXT("char_switch_abort:%s "), *Why);
			}
		}
		if (DipT >= DipLen) { bSwitchPending = false; DipT = 0.f; }
		return;
	}
	if (!C->GetInput().bSwitchCharEdge) return;
	// a press: allowed? (3.9 / A15)
	FString Why; FVector At;
	if (!O || !D || !D->bCharSwitch) Why = TEXT("none");
	else if (!C->CanSwitchNow(Why)) {}
	else if (T - LastSwitchT < D->SwitchCooldown || C->GetWorldTime() - C->LastTransformT < D->SwitchCooldown) Why = TEXT("cooldown");
	else if (!OtherFits(C, O, At)) Why = TEXT("room");
	if (!Why.IsEmpty())
	{
		C->LastEventNames += FString::Printf(TEXT("char_switch_deny:%s "), *Why);
		// the switch's cues come from the car's cue asset in both directions (sound: levels built into the waves, volume 1.0); an asset
		// without the key: the pawn's own ack cue (the earlier fallback)
		if (C->Audio && Why != TEXT("none"))
		{
			URJAudioCues* SC = SwitchCues();
			if (URJAudioComponent::HasKey(SC, FName("deny"))) C->Audio->PlayCueFrom(SC, FName("deny"), 1.f);
			else C->Audio->PlayCue(FName("ack_fold"), 0.5f);
		}
		return;
	}
	bSwitchPending = true; bSwitchSwapped = false; DipT = 0.f; DipLen = FMath::Max(D->SwitchDipTime, 0.05f);
	SwitchFrom = C;
	C->LastEventNames += TEXT("char_switch_req ");
	if (C->Audio)
	{
		URJAudioCues* SC = SwitchCues();
		if (URJAudioComponent::HasKey(SC, FName("char_switch"))) C->Audio->PlayCueFrom(SC, FName("char_switch"), 1.f);
		else C->Audio->PlayCue(FName("ack_unfold"), 0.8f);
	}
}

FString ARJGameMode::WorldLogCols(ARJCharacter* C) const
{
	// hint_on, dip, switch_n, other, other_vis, other_ticks, other_parked, car_card, jolt_hit_p, jolt_hit_r, warm
	const ARJCharacter* O = OtherChar.Get();
	const URJTransformerDef* D = OtherChar.IsValid() || bOtherWarming ? CarDef() : nullptr;
	const ARJCarCharacter* Car = Cast<ARJCarCharacter>(C);
	const bool bCard = Car && D && D->bAutoCarCard && C->FirstFoldT >= 0.f && C->GetWorldTime() - C->FirstFoldT < D->CarCardSeconds;
	// the view the player sees (the camera manager's POV after its blends) and the pawn's own camera: the switch's camera blend (41l)
	FVector Pov(NAN, NAN, NAN), Own(NAN, NAN, NAN);
	if (const APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0))
		if (PC->PlayerCameraManager) Pov = PC->PlayerCameraManager->GetCameraCacheView().Location;
	if (C->Cam) Own = C->Cam->GetComponentLocation();
	return FString::Printf(TEXT("%d,%.3f,%d,%s,%d,%d,%d,%d,%.3f,%.3f,%d,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f"), HintOn() ? 1 : 0, SwitchDipAlpha(), SwitchCount,
		O ? (Cast<ARJCarCharacter>(O) ? TEXT("car") : TEXT("jet")) : TEXT("none"), (O && !O->IsHidden()) ? 1 : 0, O ? O->TickCount : 0,
		(O && O->IsParked()) ? 1 : 0, bCard ? 1 : 0, Car ? Car->HitJoltNow.X : 0.f, Car ? Car->HitJoltNow.Y : 0.f, bOtherWarming ? 1 : 0,
		Pov.X, Pov.Y, Pov.Z, Own.X, Own.Y, Own.Z);
}

// ---------------------------------------------------------------------------------------------- the bots (SPEC_LAMBO 4.5)
bool ARJGameMode::RunBotSwitch(ARJCharacter* C, float Dt, FRJInput& I)
{
	if (!(Scenario.StartsWith(TEXT("car_switch")) || Scenario == TEXT("car_first_launch") || Scenario == TEXT("car_relatch"))) return false;
	if (Scenario == TEXT("car_relatch")) { RunBotRelatch(C, Dt, I); return true; }
	auto Next = [this](int32 S) { Step = S; StepT = 0.f; };
	auto Mark = [C](const FString& Tok) { C->LastEventNames += Tok + TEXT(" "); };
	I.bPad = false;
	const ERJMode M = C->GetMode();
	const bool bCar = Cast<ARJCarCharacter>(C) != nullptr;
	if (Scenario == TEXT("car_first_launch"))
	{
		// 4.5 car_first_launch (RJ_EXTRA="-rjfirstlaunch -rjsettings=<empty scratch file>", no -rjchar): the car robot starts at
		// DA_Car.StreetStart; the 5 s hint shows then goes; one switch at 8 s writes the choice into the scratch file only; JC's real
		// settings file is hashed at the start and the end
		URJTransformerDef* D = CarDef();
		switch (Step)
		{
		case 0:
		{
			FVector Want = D ? D->StreetStart : FVector::ZeroVector;
			const float Gz = GroundZ(Want, 3000.f, 200000.f);
			Want.Z = (Gz > -1e8f ? Gz : Want.Z) + C->CapsuleHalf() + 2.f;   // (TestPlaceRobot stands the capsule 2 cm over the ground)
			Mark(FString::Printf(TEXT("fl_start:%s:%.2f:%.2f:%.2f:%.3f:%.2f:%.2f:%.2f:%.3f:%s:%d"), bCar ? TEXT("car") : TEXT("jet"), C->GetActorLocation().X, C->GetActorLocation().Y,
				C->GetActorLocation().Z, C->GetActorRotation().Yaw, Want.X, Want.Y, Want.Z, D ? D->StreetStartYaw : 0.f, *StartWhy, bFirstLaunchTest ? 1 : 0));
			Mark(FString::Printf(TEXT("fl_real_md5_start:%s"), *RealSettingsMd5));
			Note(FString::Printf(TEXT("car_first_launch: start %s at %s yaw %.1f (want %s yaw %.1f), why '%s', settings %s"), bCar ? TEXT("car") : TEXT("jet"),
				*C->GetActorLocation().ToCompactString(), C->GetActorRotation().Yaw, *Want.ToCompactString(), D ? D->StreetStartYaw : 0.f, *StartWhy, *SettingsFile));
			Next(1);
			break;
		}
		case 1: if (StepT >= 8.f) { I.bSwitchCharEdge = true; Mark(TEXT("sw_case:fl_switch:swap")); Next(2); } break;
		case 2: if (StepT >= 2.f) { FString S; ReadSavedCharacter(S); Mark(FString::Printf(TEXT("fl_saved:%s"), *S)); Next(3); } break;
		case 3:
		{
			const FString RealIni = FConfigCacheIni::GetDestIniFilename(TEXT("GameUserSettings"), nullptr, *FPaths::GeneratedConfigDir());
			const FMD5Hash H = FMD5Hash::HashFile(*RealIni);
			Mark(FString::Printf(TEXT("fl_real_md5_end:%s:%s"), H.IsValid() ? *LexToString(H) : TEXT("none"), *FPaths::GetCleanFilename(RealIni)));
			Next(4);
			break;
		}
		default: break;
		}
		return true;
	}
	// car_switch (RJ_EXTRA="-rjchar=car", map T; the second pawn exists from the start): 10 swaps jet <-> car on foot and the held-input
	// probe of 3.9 / A15: a press while standing and while running switches; within the cooldown after a switch or a transform, in the
	// air, during a fold / in Drive / during the unfold, knocked down: denied. Each press marks sw_case:<name>:<expect>
	const FVector Base(-6000.f * 100.f, -3200.f * 100.f, 0.f);
	auto Press = [&](const TCHAR* Name, const TCHAR* Expect) { I.bSwitchCharEdge = true; Mark(FString::Printf(TEXT("sw_case:%s:%s"), Name, Expect)); };
	switch (Step)
	{
	case 0:
	{
		if (!OtherChar.IsValid() || bOtherWarming) break;
		const float Gz = GroundZ(Base, 3000.f, 200000.f);
		C->TestPlaceRobot(FVector(Base.X, Base.Y, (Gz > -1e8f ? Gz : 0.f) + C->GroundStartZ()), 0.f, 0.f);
		Mark(TEXT("sw_start"));
		Next(1);
		break;
	}
	case 1: if (StepT >= 1.5f) { Press(TEXT("stand"), TEXT("swap")); Next(2); } break;
	case 2: if (StepT >= 0.5f) { Press(TEXT("cooldown"), TEXT("deny:cooldown")); Next(3); } break;
	case 3:
		// run 2.5 s (from 1.5 s after the swap), press while running
		if (StepT >= 1.2f) I.Move.Y = 1.f;
		if (StepT >= 3.7f) { I.Move.Y = 1.f; Press(TEXT("run"), TEXT("swap")); Next(4); }
		break;
	case 4: I.Move.Y = 1.f; if (StepT >= 1.5f) Next(5); break;
	case 5:
		// in the air: walk off a 3 m ledge (a 0.8 s fall; the jump is not used here: its take-off pops the limbs on both robots,
		// lambo_world status, a finding for the lead)
		if (StepT >= 1.5f && M == ERJMode::Robot)
		{
			const FVector P0(Base.X - 6000.f, Base.Y + 6000.f, 0.f);
			const float Gz = GroundZ(P0, 3000.f, 200000.f);
			const float G = Gz > -1e8f ? Gz : 0.f;
			SpawnBox(FVector(P0.X, P0.Y, G + 150.f), FVector(400.f, 400.f, 150.f), TEXT("RJ_World"));
			C->TestPlaceRobot(FVector(P0.X + 250.f, P0.Y, G + 300.f + C->GroundStartZ()), 0.f, 0.f);
			C->SetBotCamYaw(0.f);
			Mark(TEXT("sw_ledge"));
			Next(6);
		}
		break;
	case 6:
		if (StepT >= 0.5f) { I.Move.Y = 0.6f; I.bWalk = true; }
		if (StepT >= 0.5f && (M == ERJMode::Fall || !C->RJMove()->IsMovingOnGround())) { Press(TEXT("air"), TEXT("deny:air")); Next(7); }
		else if (StepT > 5.f) { Mark(TEXT("sw_noledge")); Next(7); }
		break;
	case 7:
		// mid-transform: on the car robot (a fold of the jet robot takes off): run to the band, fold, press during the fold, in Drive,
		// during the unfold; on the jet robot first switch back to the car
		if (StepT < 2.5f) break;
		if (!bCar) { Press(TEXT("stand2"), TEXT("swap")); Next(70); break; }
		Next(8);
		break;
	case 70: if (StepT >= 2.f) Next(8); break;
	case 8:
		I.Move.Y = 1.f;
		if (StepT >= 2.f && M == ERJMode::Robot) { I.bTransform = true; Mark(TEXT("sw_fold")); Next(9); }
		break;
	case 9:
		I.Move.Y = 1.f;
		if (M == ERJMode::Dash || M == ERJMode::Fold) { Press(TEXT("fold"), TEXT("deny:transform")); Next(10); }
		else if (StepT > 2.f) { Mark(TEXT("sw_nofold")); Next(10); }
		break;
	case 10:
		// (Lambo finish, transforms: the car held near 15 m/s, under 1.1 x the run speed: the unfold ends in the run, not in the roll chain,
		// so the first on-foot frame below is right after the unfold, within the cooldown)
		I.Boost = FMath::Clamp(0.15f + 0.6f * (15.f - C->GetVelocity().Size2D() / 100.f), 0.f, 1.f);
		if (M == ERJMode::Drive && C->ModeTime > 0.6f) { Press(TEXT("drive"), TEXT("deny:vehicle")); Next(11); }
		else if (StepT > 4.f) { Mark(TEXT("sw_nodrive")); Next(11); }
		break;
	case 11:
		I.Boost = FMath::Clamp(0.15f + 0.6f * (15.f - C->GetVelocity().Size2D() / 100.f), 0.f, 1.f);
		if (StepT >= 0.5f && M == ERJMode::Drive) { I.bTransform = true; Mark(TEXT("sw_unfold")); Next(12); }
		else if (StepT > 3.f) Next(12);
		break;
	case 12:
		if (M == ERJMode::Unfold) { Press(TEXT("unfold"), TEXT("deny:transform")); Next(13); }
		else if (StepT > 2.f) { Mark(TEXT("sw_nounfold")); Next(13); }
		break;
	case 13:
		// the first on-foot frame after the unfold: within the cooldown
		if (M == ERJMode::Robot && C->RJMove()->IsMovingOnGround()) { Press(TEXT("after_unfold"), TEXT("deny:cooldown")); Next(14); }
		else if (StepT > 4.f) Next(14);
		break;
	case 14:
		// knocked down: denied (an enemy's third punch, a missile: BeginKnockdown)
		if (StepT >= 2.5f && M == ERJMode::Robot) { C->BeginKnockdown(C->GetActorForwardVector()); Mark(TEXT("sw_knock")); Next(15); }
		break;
	case 15: if (StepT >= 0.3f) { Press(TEXT("downed"), TEXT("deny:downed")); Next(16); } break;
	case 16: if (StepT >= 1.f && M == ERJMode::Robot && C->ModeTime > 1.2f) Next(60); else if (StepT > 8.f) Next(60); break;
	case 60:
	{
		// no room for the other robot: the car robot under a slab 6-8 m up (the 8 m jet robot does not fit, the 4.9 m car robot does)
		if (!bCar) { Next(17); break; }
		const FVector P0(Base.X + 6000.f, Base.Y + 6000.f, 0.f);
		const float Gz = GroundZ(P0, 3000.f, 200000.f);
		const float G = Gz > -1e8f ? Gz : 0.f;
		SpawnBox(FVector(P0.X, P0.Y, G + 700.f), FVector(600.f, 600.f, 100.f), TEXT("RJ_World"));
		C->TestPlaceRobot(FVector(P0.X, P0.Y, G + C->GroundStartZ()), 0.f, 0.f);
		Mark(TEXT("sw_slab"));
		Next(61);
		break;
	}
	case 61: if (StepT >= 1.2f) { Press(TEXT("room"), TEXT("deny:room")); Next(62); } break;
	case 62:
		if (StepT >= 0.5f)
		{
			const FVector P0(Base.X + 6000.f, Base.Y - 6000.f, 0.f);
			const float Gz = GroundZ(P0, 3000.f, 200000.f);
			C->TestPlaceRobot(FVector(P0.X, P0.Y, (Gz > -1e8f ? Gz : 0.f) + C->GroundStartZ()), 0.f, 0.f);
			Mark(TEXT("sw_out"));
			Next(17);
		}
		break;
	default:
		// standing switches every 1.6 s until 10 swaps, then stand 6 s (the last hint runs out)
		if (Step >= 17 && Step < 40)
		{
			if (SwitchCount >= 10) { if (StepT >= 6.f) { Mark(TEXT("sw_done")); Next(40); } break; }
			if (StepT >= 1.6f && M == ERJMode::Robot) { Press(TEXT("repeat"), TEXT("swap")); Next(Step + 1); }
		}
		break;
	}
	return true;
}

// car_relatch (SPEC_LAMBO 3.8 / A15 bTriggerRelatch, 4.5 "RT/LT held across fold and unfold"; -rjchar=car): the REAL pad path (Slate ->
// viewport -> ARJPlayerController, like padtest): the car robot runs with RT held (on foot RT = fire), folds with RT still held (in Drive
// it must not throttle until RT is released once), RT released and pressed again (throttle), the unfold with RT held (on foot it must
// not fire until released once), released and pressed (fire), then a switch through the pad's D-pad Up
void ARJGameMode::RunBotRelatch(ARJCharacter* C, float Dt, FRJInput& I)
{
	auto Next = [this](int32 S) { Step = S; StepT = 0.f; };
	auto Mark = [C](const FString& Tok) { C->LastEventNames += Tok + TEXT(" "); };
	I.bPad = true;
	const ERJMode M = C->GetMode();
	switch (Step)
	{
	case 0:
	{
		const FVector B(-6500.f * 100.f, -4000.f * 100.f, 0.f);
		const float Gz = GroundZ(B, 3000.f, 200000.f);
		C->TestPlaceRobot(FVector(B.X, B.Y, (Gz > -1e8f ? Gz : 0.f) + C->GroundStartZ()), 0.f, 0.f);
		C->SetBotCamYaw(0.f);
		Mark(TEXT("rl_start"));
		Next(1);
		break;
	}
	case 1: if (StepT >= 0.6f) { Mark(TEXT("rl_fire")); Next(2); } break;
	case 2: I.Move.Y = 1.f; I.Boost = 1.f; if (StepT >= 2.6f) { I.bTransform = true; Mark(TEXT("rl_fold")); Next(3); } break;
	case 3:
		I.Move.Y = 1.f; I.Boost = 1.f;
		if (M == ERJMode::Drive) { Mark(TEXT("rl_rt_held")); Next(4); }
		else if (StepT > 5.f) { Mark(TEXT("rl_nodrive")); Next(9); }
		break;
	case 4: I.Boost = 1.f; if (StepT >= 1.5f) { Mark(TEXT("rl_rt_release")); Next(5); } break;
	case 5: if (StepT >= 0.4f) { Mark(TEXT("rl_rt_again")); Next(6); } break;
	case 6: I.Boost = 1.f; if (StepT >= 2.f) { I.bTransform = true; Mark(TEXT("rl_unfold")); Next(7); } break;
	case 7:
		I.Boost = 1.f;
		if (M == ERJMode::Robot && StepT > 0.2f) { Mark(TEXT("rl_foot_held")); Next(8); }
		else if (StepT > 5.f) { Mark(TEXT("rl_nofoot")); Next(9); }
		break;
	case 8: I.Boost = 1.f; if (StepT >= 1.5f) { Mark(TEXT("rl_release2")); Next(10); } break;
	case 10: if (StepT >= 0.3f) { Mark(TEXT("rl_fire_again")); Next(11); } break;
	case 11: I.Boost = 1.f; if (StepT >= 1.f) { Mark(TEXT("rl_fire_end")); Next(12); } break;
	case 12: if (StepT >= 1.6f && M == ERJMode::Robot) { I.bSwitchCharEdge = true; Mark(TEXT("rl_pad_switch")); Next(13); } break;
	case 13: if (StepT >= 2.f) { Mark(TEXT("rl_done")); Next(14); } break;
	default: break;
	}
}
