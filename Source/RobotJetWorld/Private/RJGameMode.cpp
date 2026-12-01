#include "RJGameMode.h"
#include "InputKeyEventArgs.h"
#include "RJCarCharacter.h"   // Lambo phase 2: car CSV columns
#include "RobotJetWorld.h"
#include "RJCharacter.h"
#include "RJPlayerController.h"
#include "RJHUD.h"
#include "RJMovement.h"
#include "RJGameConfig.h"
#include "RJTuning.h"
#include "RJTransformerDef.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Engine/DirectionalLight.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerStart.h"
#include "Kismet/GameplayStatics.h"
#include "AudioMixerBlueprintLibrary.h"
#include "Sound/AudioSettings.h"
#include "Sound/SoundSubmix.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "UnrealClient.h"
#include "Framework/Application/SlateApplication.h"
#include "GenericPlatform/GenericApplicationMessageHandler.h"
#include "GenericPlatform/IInputInterface.h"
#include "GameFramework/InputDeviceSubsystem.h"
#include "GenericPlatform/GenericPlatformInputDeviceMapper.h"
#include "Slate/SceneViewport.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Engine.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/SecureHash.h"
#include "Misc/ConfigCacheIni.h"

ARJGameMode::ARJGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;   // log the frame after movement, pose and camera; bot input lands next frame
	DefaultPawnClass = ARJCharacter::StaticClass();
	PlayerControllerClass = ARJPlayerController::StaticClass();
	HUDClass = ARJHUD::StaticClass();
}

ARJCharacter* ARJGameMode::Pawn() const { return Cast<ARJCharacter>(UGameplayStatics::GetPlayerPawn(this, 0)); }

void ARJGameMode::Note(const FString& S)
{
	UE_LOG(LogRJ, Display, TEXT("RJTEST t=%.3f %s"), T, *S);
}

AActor* ARJGameMode::ChoosePlayerStart_Implementation(AController* Player)
{
	FString Want;
	if (FParse::Value(FCommandLine::Get(), TEXT("rjspawn="), Want))
	{
		for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
			if (It->PlayerStartTag.ToString() == Want || It->GetName().Contains(Want)) return *It;
	}
	// m3 brief 1: without -rjspawn the game starts on the launch-tower roof (PlayerStart tag "Roof", SPEC 5 spawn), never a
	// random one of L_World's test starts
	for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
		if (It->PlayerStartTag.ToString().Equals(TEXT("Roof"), ESearchCase::IgnoreCase)) return *It;
	return Super::ChoosePlayerStart_Implementation(Player);
}

APawn* ARJGameMode::SpawnDefaultPawnAtTransform_Implementation(AController* NewPlayer, const FTransform& SpawnTransform)
{
	// lambo_phase1b (SPEC_LAMBO 3.10, 4.5 RJ_EXTRA="-rjchar=car"): the character def at spawn. No -rjchar / "jet" / "none" =
	// the engine's spawn exactly (null def: the jet, bit for bit)
	FString Name;
	// Lambo finish (world role; A5 / A19, SPEC_LAMBO 3.9): without -rjchar the saved choice, else the first launch with the car content
	// = the car robot (at DA_Car.StreetStart), else the jet. A -rjbot run without -rjchar / -rjfirstlaunch is the jet at once (rule J)
	if (!FParse::Value(FCommandLine::Get(), TEXT("rjchar="), Name) || Name.IsEmpty())
	{
		Name = DecideStartCharacter();
		UE_LOG(LogRJ, Display, TEXT("start character: %s (%s)"), *Name, *StartWhy);
	}
	if (Name.Equals(TEXT("jet"), ESearchCase::IgnoreCase) || Name.Equals(TEXT("none"), ESearchCase::IgnoreCase))
		return Super::SpawnDefaultPawnAtTransform_Implementation(NewPlayer, SpawnTransform);
	URJTransformerDef* D = nullptr;
	UClass* PawnClass = GetDefaultPawnClassForController(NewPlayer);
	if (Name.Equals(TEXT("jetdef"), ESearchCase::IgnoreCase))
	{
		// the def path's jet test: every field at its default (air centroid 400, capsule 160 / 400, no overrides, the jet's
		// placeholder rule) and the jet's own config: must reproduce the golden jet runs exactly
		D = FindObject<URJTransformerDef>(GetTransientPackage(), TEXT("DA_JetZero"));   // a second spawn reuses it
		if (!D) D = NewObject<URJTransformerDef>(GetTransientPackage(), TEXT("DA_JetZero"), RF_Transient);
		D->Config = URJGameConfig::Get();
	}
	else
	{
		const FString Path = Name.StartsWith(TEXT("/")) ? Name
			: Name.Equals(TEXT("car"), ESearchCase::IgnoreCase) ? FString(TEXT("/Game/RobotJet/Data/Car/DA_Car.DA_Car"))
			: Name.Equals(TEXT("carproxy"), ESearchCase::IgnoreCase) ? FString(TEXT("/Game/RobotJet/Data/Car/DA_CarProxy.DA_CarProxy")) : FString();
		if (!Path.IsEmpty()) D = LoadObject<URJTransformerDef>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!D)
		{
			UE_LOG(LogRJ, Error, TEXT("-rjchar=%s: %s; spawning the jet (no def)"), *Name,
				Path.IsEmpty() ? TEXT("unknown character name (jet, none, jetdef, car, carproxy or a /Game/... def path)") : *FString::Printf(TEXT("def %s did not load"), *Path));
			return Super::SpawnDefaultPawnAtTransform_Implementation(NewPlayer, SpawnTransform);
		}
	}
	// Lambo phase 2 (phase1b_review problem 1): the def's pawn class (null = the default pawn class, so jetdef stays exact)
	if (D->PawnClass) PawnClass = D->PawnClass.Get();
	if (!PawnClass || !PawnClass->IsChildOf(ARJCharacter::StaticClass()))
	{
		UE_LOG(LogRJ, Error, TEXT("-rjchar=%s: pawn class %s is not an ARJCharacter; spawning the jet (no def)"), *Name, *GetNameSafe(PawnClass));
		return Super::SpawnDefaultPawnAtTransform_Implementation(NewPlayer, SpawnTransform);
	}
	FActorSpawnParameters SpawnInfo;
	SpawnInfo.Instigator = GetInstigator();
	SpawnInfo.ObjectFlags |= RF_Transient;
	SpawnInfo.bDeferConstruction = true;   // the def is set before construction scripts and BeginPlay
	ARJCharacter* P = GetWorld()->SpawnActor<ARJCharacter>(PawnClass, SpawnTransform, SpawnInfo);
	if (!P)
	{
		UE_LOG(LogRJ, Error, TEXT("-rjchar=%s: could not spawn %s"), *Name, *GetNameSafe(PawnClass));
		return nullptr;
	}
	P->Def = D;
	P->FinishSpawning(SpawnTransform);
	UE_LOG(LogRJ, Display, TEXT("-rjchar=%s: def %s on %s (class %s)"), *Name, *D->GetPathName(), *P->GetName(), *GetNameSafe(PawnClass));
	return P;
}

AActor* ARJGameMode::SpawnBox(const FVector& Center, const FVector& Half, FName Profile)
{
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (!Cube) return nullptr;
	FActorSpawnParameters P; P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AStaticMeshActor* A = GetWorld()->SpawnActor<AStaticMeshActor>(Center, FRotator::ZeroRotator, P);
	A->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
	A->GetStaticMeshComponent()->SetStaticMesh(Cube);
	A->GetStaticMeshComponent()->SetCollisionProfileName(Profile);
	A->SetActorScale3D(Half / 50.f);
	return A;
}

void ARJGameMode::BuildPlaceholderLevel()
{
	// 4 km floor (top z = 0), a 240 m tower (92 x 66 m roof, 1.1 m parapet), a wall for the blocked dash, a low block
	SpawnBox(FVector(0.f, 0.f, -500.f), FVector(200000.f, 200000.f, 500.f), TEXT("RJ_World"));
	SpawnBox(FVector(0.f, 0.f, 12000.f), FVector(4600.f, 3300.f, 12000.f), TEXT("RJ_World"));
	SpawnBox(FVector(4600.f - 15.f, 0.f, 24055.f), FVector(15.f, 3300.f, 55.f), TEXT("RJ_Parapet"));
	SpawnBox(FVector(-4600.f + 15.f, 0.f, 24055.f), FVector(15.f, 3300.f, 55.f), TEXT("RJ_Parapet"));
	SpawnBox(FVector(0.f, 3300.f - 15.f, 24055.f), FVector(4600.f, 15.f, 55.f), TEXT("RJ_Parapet"));
	SpawnBox(FVector(0.f, -3300.f + 15.f, 24055.f), FVector(4600.f, 15.f, 55.f), TEXT("RJ_Parapet"));
	SpawnBox(StreetStart + FVector(0.f, 20000.f, 1500.f), FVector(200.f, 3000.f, 1500.f), TEXT("RJ_World"));   // wall (blocked dash)
	SpawnBox(StreetStart + FVector(60000.f, -20000.f, 2000.f), FVector(3000.f, 3000.f, 2000.f), TEXT("RJ_World"));
	{
		FActorSpawnParameters P; P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		GetWorld()->SpawnActor<APlayerStart>(TowerRoof + FVector(0.f, 0.f, 405.f), FRotator::ZeroRotator, P);
	}
	if (!TActorIterator<ADirectionalLight>(GetWorld()))
	{
		ADirectionalLight* L = GetWorld()->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(-59.3f, -64.4f, 0.f));
		if (L) L->GetLightComponent()->SetMobility(EComponentMobility::Movable);
	}
}

void ARJGameMode::BeginPlay()
{
	Super::BeginPlay();
	const TCHAR* Cmd = FCommandLine::Get();
	FString Map;
	if (FParse::Value(Cmd, TEXT("rjmap="), Map) && !Map.IsEmpty())
	{
		const FString Short = FPaths::GetBaseFilename(Map);
		if (!GetWorld()->GetMapName().EndsWith(Short)) { UGameplayStatics::OpenLevel(this, FName(*Map)); return; }
	}
	FParse::Value(Cmd, TEXT("rjbot="), Scenario);
	if (FParse::Value(Cmd, TEXT("rjlog="), LogPath) && FPaths::IsRelative(LogPath)) LogPath = FPaths::ProjectSavedDir() / TEXT("RJTest") / LogPath;
	if (FParse::Value(Cmd, TEXT("rjshots="), ShotDir) && FPaths::IsRelative(ShotDir)) ShotDir = FPaths::ProjectSavedDir() / TEXT("RJTest") / ShotDir;
	FParse::Value(Cmd, TEXT("rjshotevery="), ShotEvery);
	FParse::Value(Cmd, TEXT("rjquit="), QuitAt);
	FParse::Value(Cmd, TEXT("rjspawn="), SpawnName);
	bSlatePad = FParse::Param(Cmd, TEXT("rjslatepad")) || Scenario == TEXT("padtest") || Scenario == TEXT("car_relatch")   // Lambo finish: car_relatch drives the real pad path
		|| IsCarTfPadScenario(Scenario);   // (transforms: the pad feeds of car_unfold_* / car_fold_run_R, SPEC_LAMBO 4.5)
	bPlaceholder = GetWorld()->GetMapName().Contains(TEXT("Entry")) || FParse::Param(Cmd, TEXT("rjtestfloor"));
	if (bPlaceholder) BuildPlaceholderLevel();
	if (!LogPath.IsEmpty())
	{
		IFileManager::Get().MakeDirectory(*FPaths::GetPath(LogPath), true);
		FFileHelper::SaveStringToFile(TEXT("frame,t,dt,mode,clip,clip_t,stages,cx,cy,cz,c_speed_h,vz,pitch,roll,yaw,agl,speed_h,speed,in_mx,in_my,in_lx,in_ly,in_boost,in_brake,in_tf,pad,land,pitch_input,torso_yaw,torso_roll,ax,ay,az,mz,events,cues,cam_yaw,cam_pitch,vel_yaw,lean_vis,real_ms,latched,roll_n,roll_speed,ab,fov,cue_db,"
			"hp,fire,aim,melee_step,target_id,enemies_alive,crash_phase,roll_type,bank,jet_scheme,throttle,chest_up,heat,hits,shots,kills,")
			+ FString(ARJCharacter::VehicleLogHeader()) + TEXT(",") + FString(ARJCarCharacter::CarLogHeader())
			+ TEXT(",hint_on,dip,switch_n,other,other_vis,other_ticks,other_parked,car_card,jolt_hit_p,jolt_hit_r,warm,pov_x,pov_y,pov_z,cam_x,cam_y,cam_z") + TEXT("\n"), *LogPath);   // P44 columns appended; Lambo phase 1 car columns after kills; phase 2 car model columns; Lambo finish world columns last
	}
	if (URJGameConfig* Cfg = URJGameConfig::Get())
	{
		// DefaultEngine.ini MasterSubmix = SM_Master (which carries the limiter): only add the limiter when that is not in use
		const UAudioSettings* AS = GetDefault<UAudioSettings>();
		const bool bConfigured = AS && Cfg->MasterSubmix && AS->MasterSubmix.ToString() == FSoftObjectPath(Cfg->MasterSubmix.Get()).ToString();
		if (Cfg->MasterLimiter && !bConfigured) UAudioMixerBlueprintLibrary::AddMasterSubmixEffect(this, Cfg->MasterLimiter);
	}
	SpawnDirector();   // P44-combat: enemies (RJGameModeBotsCombat.cpp)
	if (bFirstLaunchTest)
	{
		// Lambo finish (car_first_launch): JC's real settings file is hashed now and at the end (it must not change)
		const FString RealIni = FConfigCacheIni::GetDestIniFilename(TEXT("GameUserSettings"), nullptr, *FPaths::GeneratedConfigDir());
		const FMD5Hash H = FMD5Hash::HashFile(*RealIni);
		RealSettingsMd5 = H.IsValid() ? LexToString(H) : FString(TEXT("none"));
		Note(FString::Printf(TEXT("first-launch hook: settings %s; the real %s md5 %s"), *SettingsFile, *RealIni, *RealSettingsMd5));
	}
	Note(FString::Printf(TEXT("begin map=%s bot=%s log=%s shots=%s every=%.2f quit=%.1f placeholder=%d config=%d"), *GetWorld()->GetMapName(),
		*Scenario, *LogPath, *ShotDir, ShotEvery, QuitAt, bPlaceholder, URJGameConfig::Get() != nullptr));
}

void ARJGameMode::Shot(const FString& Tag)
{
	if (ShotDir.IsEmpty()) return;
	const FString File = ShotDir / FString::Printf(TEXT("%s_%07.2f.png"), *Tag, T);
	FScreenshotRequest::RequestScreenshot(File, false, false);
	ShotFrame = FrameNo;
}

void ARJGameMode::LogFrame(ARJCharacter* C, float Dt)
{
	if (LogPath.IsEmpty() || !C) return;
	const FVector Cw = C->CentroidWorld();
	const float CSpeed = bHavePrev && Dt > 0.f ? FVector(Cw.X - PrevCentroid.X, Cw.Y - PrevCentroid.Y, 0.f).Size() / Dt : 0.f;
	PrevCentroid = Cw; bHavePrev = true;
	const FRotator A = C->WorldAttitude();
	const FRJInput& I = C->GetInput();
	const FRotator Tr = C->TorsoLocalRot();
	FString Ev = C->LastEventNames.TrimEnd(); Ev.ReplaceInline(TEXT(","), TEXT(";"));
	// m4: test placements / resets are marked (check_rules skips their frames for the motion rules)
	if (C->bTeleportLog) { Ev += Ev.IsEmpty() ? TEXT("teleport") : TEXT(" teleport"); C->bTeleportLog = false; }
	FString Cu = C->LastCueNames.TrimEnd(); Cu.ReplaceInline(TEXT(","), TEXT(";"));
	FString CuDb = C->LastCueDb.TrimEnd(); CuDb.ReplaceInline(TEXT(","), TEXT(";"));   // P41: "key@dB" per cue trigger
	const FVector Vh(C->GetVelocity().X, C->GetVelocity().Y, 0.f);
	const float VelYaw = Vh.Size() > 50.f ? Vh.Rotation().Yaw : C->GetActorRotation().Yaw;
	// hitch report (SPEC 8): the max real frame time within 0.5 s of the first fold_start / ignite / touchdown
	for (const TCHAR* E : { TEXT("fold_start"), TEXT("ignite"), TEXT("touchdown") })
	{
		if (!FirstEventT.Contains(E) && C->LastEventNames.Contains(E) && T > 1.f) FirstEventT.Add(E, T);   // after the spawn fade
		// m2 brief 9: the frame that took a screenshot (the capture lands in the next frame's wall-clock time) and the one
		// after it are not hitches
		if (const float* T0 = FirstEventT.Find(E))
			if (T - *T0 <= 0.5f)
			{
				float& Mx = FirstEventMaxMs.FindOrAdd(E); int32& Nm = FirstEventN.FindOrAdd(E);
				if (FrameNo - ShotFrame > 2) { Mx = FMath::Max(Mx, C->RealFrameMs); ++Nm; }
				// m3 brief 10: with shots every 2nd frame every frame is skipped -> n/a, not 0.0
				if (T - *T0 + Dt > 0.5f) Note(Nm > 0 ? FString::Printf(TEXT("hitch first %s: max real frame %.1f ms (limit 33, %d frames)"), E, Mx, Nm)
					: FString::Printf(TEXT("hitch first %s: max real frame n/a (every frame was next to a screenshot; limit 33)"), E));
			}
	}
	LogBuffer += FString::Printf(TEXT("%d,%.4f,%.4f,%d,%s,%.4f,%d,%.1f,%.1f,%.1f,%.1f,%.1f,%.2f,%.2f,%.2f,%.1f,%.1f,%.1f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%d,%d,%d,%d,%.2f,%.2f,%.1f,%.1f,%.1f,%.1f,%s,%s,%.2f,%.2f,%.2f,%.2f,%.1f,%d,%d,%.1f,%d,%.2f,%s\n"),
		FrameNo, T, Dt, int32(C->GetMode()), *C->ClipName(), C->ClipTime(), C->StageMask(), Cw.X, Cw.Y, Cw.Z, CSpeed,
		C->GetVelocity().Z, A.Pitch, A.Roll, A.Yaw, C->AGL(), C->GetVelocity().Size2D(), C->GetVelocity().Size(),
		I.Move.X, I.Move.Y, I.Look.X, I.Look.Y, I.Boost, I.Brake, I.bTransform ? 1 : 0, I.bPad ? 1 : 0, int32(C->GetLandKind()),
		C->bPlayerPitchInput ? 1 : 0, Tr.Yaw, Tr.Pitch, C->GetActorLocation().X, C->GetActorLocation().Y, C->GetActorLocation().Z,
		C->MeshPivot->GetRelativeLocation().Z, *Ev, *Cu, C->CameraYaw(), C->CameraPitch(), VelYaw, C->VisibleLean(), C->RealFrameMs,
		C->IsMoveLatched() ? 1 : 0, C->GetRollCount(), C->GetRollSpeed(), C->IsAfterburner() ? 1 : 0, C->Cam ? C->Cam->FieldOfView : 0.f, *CuDb);
	// P44 columns (Step 0): combat (cpp_combat) then controls (cpp_controls), see cpp_interfaces.md P44
	LogBuffer.RemoveFromEnd(TEXT("\n"));
	LogBuffer += TEXT(",") + CombatLogCols(C, false) + TEXT(",") + ControlsLogCols(C) + TEXT(",") + CombatLogCols(C, true);
	LogBuffer += TEXT(",") + C->VehicleLogCols();   // Lambo phase 1 (SPEC_LAMBO 4.2): char + the car columns (jet: neutral)
	// Lambo phase 2: the drive model's state and inputs (Tools/test/car_model_check.py); every other pawn: the neutral row
	const ARJCarCharacter* Car = Cast<ARJCarCharacter>(C);
	LogBuffer += TEXT(",") + (Car ? Car->CarLogCols() : ARJCarCharacter::CarLogNeutral());
	LogBuffer += TEXT(",") + WorldLogCols(C);   // Lambo finish: the switch / hint / card / hit jolt (neutral on a jet run)
	LogBuffer += TEXT("\n");
	if (LogBuffer.Len() > 64 * 1024)
	{
		FFileHelper::SaveStringToFile(LogBuffer, *LogPath, FFileHelper::EEncodingOptions::AutoDetect, &IFileManager::Get(), FILEWRITE_Append);
		LogBuffer.Reset();
	}
}

void ARJGameMode::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	++FrameNo;
	ARJCharacter* C = Pawn();
	if (C && !bPlaced)
	{
		bPlaced = true;
		bool bTagged = false;
		for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It) if (!SpawnName.IsEmpty() && (It->PlayerStartTag.ToString() == SpawnName || It->GetName().Contains(SpawnName))) bTagged = true;
		FVector TsLoc; float TsYaw = 0.f; bool bTsAir = false;
		if (!SpawnName.IsEmpty() && !SpawnName.Equals(TEXT("water"), ESearchCase::IgnoreCase) && FindTestStart(SpawnName, TsLoc, TsYaw, bTsAir))
		{
			// m2 brief 7: -rjspawn=<tag> on L_World (PlayerStart tag or test_starts.json), feet on the ground
			C->SetSpawn(TsLoc, TsYaw);
			// Lambo (JC's P63 play test): a car def without robot clips is already in Drive (its BeginPlay); a ground start keeps
			// it a car on the road. The jet is never in a vehicle form at this first placement, so its path is unchanged.
			if (bTsAir) C->TestPlaceJet(TsLoc, TsYaw, 8000.f); else if (C->IsVehicleForm()) C->TestPlaceVehicle(TsLoc, TsYaw, 0.f); else C->TestPlaceRobot(TsLoc, TsYaw, 0.f);
			Note(FString::Printf(TEXT("test start %s at %s yaw %.0f air=%d (playerstart=%d)"), *SpawnName, *TsLoc.ToCompactString(), TsYaw, bTsAir, bTagged));
		}
		else if (SpawnName.Equals(TEXT("water"), ESearchCase::IgnoreCase) && !bTagged)
		{
			// test start at the L_Test water strip (x 400-440 m): 20 m before it, facing +X
			C->SetSpawn(FVector(38000.f, 0.f, C->GroundStartZ()), 0.f);   // lambo_phase1b: the player's ground start (jet 405)
			C->TestPlaceRobot(FVector(38000.f, 0.f, C->GroundStartZ()), 0.f, 0.f);
		}
		else if (bPlaceholder && SpawnName.IsEmpty())
		{
			C->SetSpawn(TowerRoof + FVector(0.f, 0.f, C->GroundStartZ()), 0.f);   // lambo_phase1b (jet 405)
			C->TestPlaceRobot(TowerRoof + FVector(0.f, 0.f, C->GroundStartZ()), 0.f, 0.f);
		}
		else C->SetSpawn(C->GetActorLocation(), C->GetActorRotation().Yaw);
		// Lambo finish (A19 / a saved car): the car robot starts on the street (DA_Car.StreetStart) unless -rjspawn names a start
		if (bStartAtStreet && SpawnName.IsEmpty() && C->Def)
		{
			FVector L = C->Def->StreetStart;
			const float Gz = GroundZ(L, 3000.f, 200000.f);
			L.Z = (Gz > -1e8f ? Gz : L.Z) + C->GroundStartZ();
			C->SetSpawn(L, C->Def->StreetStartYaw);
			C->TestPlaceRobot(L, C->Def->StreetStartYaw, 0.f);
			Note(FString::Printf(TEXT("start: the car robot at DA_Car.StreetStart %s yaw %.1f (%s)"), *L.ToCompactString(), C->Def->StreetStartYaw, *StartWhy));
		}
		if (ARJHUD* H = Cast<ARJHUD>(UGameplayStatics::GetPlayerController(this, 0) ? UGameplayStatics::GetPlayerController(this, 0)->GetHUD() : nullptr)) H->Fade = 1.f;
		// Lambo finish (A5, 3.9): the other character, spawned now and warmed behind the spawn fade (normal play, the first-launch hook,
		// car_switch only; never in a jet bot run)
		if (WantSecondPawn(C))
		{
			ARJCharacter* O = SpawnSecondPawn(!Cast<ARJCarCharacter>(C), C->GetActorTransform());
			if (O) { OtherChar = O; bOtherWarming = true; OtherWarmFrames = 0; }
		}
	}
	if (C && (bOtherWarming || OtherChar.IsValid() || bSwitchPending)) TickCharSwitch(C, Dt);   // Lambo finish (A5)
	if (bOtherWarming) { if (C) LogFrame(C, Dt); return; }   // the bot and the hint wait for the second pawn's warm-up
	if (C && !bBotGo && C->IsLookReady())
	{
		bBotGo = true;
		HintT0 = T;   // Lambo finish (A19): the control hint from the spawn (shown only when a second character exists)
		if (OtherChar.IsValid()) C->LastEventNames += TEXT("hint_start ");
		if (!Scenario.IsEmpty() && T > 0.1f)
		{
			if (QuitAt > 0.f) QuitAt += T;
			Note(FString::Printf(TEXT("bot starts after the look is ready (quit moved to %.1f)"), QuitAt));
		}
	}
	if (C && bBotGo && Scenario == TEXT("padtest")) RunPadTest(C, Dt);
	else if (C && bBotGo && !Scenario.IsEmpty()) RunBot(C, Dt);
	if (C) LogFrame(C, Dt);
	if (bSwitchPending && !ShotDir.IsEmpty())
	{
		// Lambo finish (rule 41's render check): every frame of the dip is captured (the swap frame must be >= 95 % dark)
		Shot(FString::Printf(TEXT("dip%02d_f%06d"), SwitchCount + (bSwitchSwapped ? 0 : 1), FrameNo));
	}
	else if (ShotEvery > 0.f && T >= NextShot) { NextShot += ShotEvery; Shot(Scenario.IsEmpty() ? TEXT("shot") : Scenario); }
	if (QuitAt > 0.f && T >= QuitAt)
	{
		QuitAt = -1.f;
		if (!LogPath.IsEmpty() && !LogBuffer.IsEmpty())
			FFileHelper::SaveStringToFile(LogBuffer, *LogPath, FFileHelper::EEncodingOptions::AutoDetect, &IFileManager::Get(), FILEWRITE_Append);
		LogBuffer.Reset();
		Note(TEXT("quit"));
		FPlatformMisc::RequestExit(false, TEXT("rjquit"));
	}
}

// ================================================================================================ bot
void ARJGameMode::SteerAim(ARJCharacter* C, FRJInput& I, float PitchDeg, float YawDeg, float Gain) const
{
	const FRotator A = C->AimDirection().Rotation();
	I.Look.Y = FMath::Clamp(FRotator::NormalizeAxis(PitchDeg - A.Pitch), -Gain, Gain) * 0.25f;
	I.Look.X = FMath::Clamp(FRotator::NormalizeAxis(YawDeg - A.Yaw), -Gain, Gain) * 0.25f;
}

float ARJGameMode::EdgeDistance(ARJCharacter* C) const
{
	const FVector Dir = FVector(C->GetActorForwardVector().X, C->GetActorForwardVector().Y, 0.f).GetSafeNormal();
	const float GroundZ = C->GetActorLocation().Z - C->AirZ();   // Lambo phase 1 (jet 400)
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJBotEdge), false, C);
	for (float D = 0.f; D < 20000.f; D += 100.f)
	{
		const FVector P = C->GetActorLocation() + Dir * D;
		FHitResult H;
		if (!GetWorld()->LineTraceSingleByChannel(H, FVector(P.X, P.Y, GroundZ + 200.f), FVector(P.X, P.Y, GroundZ - 3000.f), RJ_ECC_GROUND, Q)) return D;
	}
	return 1e9f;
}

float ARJGameMode::GroundZ(const FVector& P, float Up, float Down) const
{
	FHitResult H;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJBotGround), false, Pawn());
	if (GetWorld()->LineTraceSingleByChannel(H, P + FVector(0.f, 0.f, Up), P - FVector(0.f, 0.f, Down), RJ_ECC_GROUND, Q)) return H.ImpactPoint.Z;
	return -1e9f;
}

float ARJGameMode::ClearAhead(const FVector& FromGround, const FVector& Dir, float MaxCm) const
{
	// P41: clear, rollable ground ahead (cm): every 25 m the ground under the line (RJGround traces) must stay within 8 deg of
	// the last point, and the robot capsule (r 160, half-height 400) swept 0.3 m above it between the points must not hit
	// anything blocking the robot (RJ_RobotPawn profile: buildings, rocks, trunks)
	const FVector D = FVector(Dir.X, Dir.Y, 0.f).GetSafeNormal();
	const ARJCharacter* PC = Pawn();   // Lambo phase 1: the player's robot capsule (jet r 160, half-height 400)
	const FCollisionShape Cap = FCollisionShape::MakeCapsule(PC ? PC->CapsuleRadius() : 160.f, PC ? PC->CapsuleHalf() : 400.f);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJBotClear), false, Pawn());
	FVector Prev(FromGround.X, FromGround.Y, GroundZ(FromGround, 3000.f, 10000.f));
	if (Prev.Z < -1e8f) return 0.f;
	for (float S = 2500.f; S <= MaxCm; S += 2500.f)
	{
		const FVector Xy = FromGround + D * S;
		const float Gz = GroundZ(FVector(Xy.X, Xy.Y, Prev.Z), 3000.f, 10000.f);
		if (Gz < -1e8f || FMath::Abs(Gz - Prev.Z) > 2500.f * 0.1405f) return S - 2500.f;   // tan 8 deg
		const FVector Cur(Xy.X, Xy.Y, Gz);
		FHitResult H;
		if (GetWorld()->SweepSingleByProfile(H, Prev + FVector(0.f, 0.f, 430.f), Cur + FVector(0.f, 0.f, 430.f), FQuat::Identity, TEXT("RJ_RobotPawn"), Cap, Q))
			return S - 2500.f + H.Distance;
		Prev = Cur;
	}
	return MaxCm;
}

bool ARJGameMode::StreetOffset(ARJCharacter* C, float& OutOff, float& OutWidth) const
{
	const FVector V = C->GetVelocity();
	const FVector F = FVector(V.X, V.Y, 0.f).GetSafeNormal(UE_SMALL_NUMBER, FVector(C->GetActorForwardVector().X, C->GetActorForwardVector().Y, 0.f).GetSafeNormal());
	const FVector R = FVector::CrossProduct(FVector::UpVector, F);   // UE: up x forward = right
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJBotStreet), false, C);
	// from 6 m above the ground under the pawn (the facades, not the parked cars or the kerbs)
	const float Gz = GroundZ(C->GetActorLocation(), 500.f, 200000.f);
	const FVector P(C->GetActorLocation().X, C->GetActorLocation().Y, (Gz > -1e8f ? Gz : C->GetActorLocation().Z - C->AirZ()) + 600.f);
	FHitResult HL, HR;
	const float Max = 8000.f;
	const bool bL = GetWorld()->LineTraceSingleByChannel(HL, P, P - R * Max, RJ_ECC_JET, Q);
	const bool bR = GetWorld()->LineTraceSingleByChannel(HR, P, P + R * Max, RJ_ECC_JET, Q);
	if (!bL || !bR) return false;
	OutOff = 0.5f * (HR.Distance - HL.Distance);
	OutWidth = HR.Distance + HL.Distance;
	return true;
}

bool ARJGameMode::FindTestStart(const FString& Tag, FVector& OutLoc, float& OutYaw, bool& bOutAir) const
{
	bOutAir = Tag.Equals(TEXT("Canyon"), ESearchCase::IgnoreCase);
	bool bFound = false;
	// -rjat=x,y,z,yaw (UE metres, feet) overrides every tag (ad-hoc test starts)
	FString At;
	// P41: bShouldStopOnSeparator = false: the whole comma list (FParse::Value stops at a comma by default, which kept only x)
	if (FParse::Value(FCommandLine::Get(), TEXT("rjat="), At, false))
	{
		TArray<FString> P; At.ParseIntoArray(P, TEXT(","));
		if (P.Num() >= 3)
		{
			OutLoc = FVector(FCString::Atof(*P[0]), FCString::Atof(*P[1]), FCString::Atof(*P[2])) * 100.f;
			OutYaw = P.Num() >= 4 ? FCString::Atof(*P[3]) : 0.f;
			const float Gz = GroundZ(OutLoc, 3000.f, 6000.f);
			const float Sz = Pawn() ? Pawn()->GroundStartZ() : 405.f;   // Lambo phase 1 (jet 405)
			OutLoc.Z = (!bOutAir && Gz > -1e8f) ? Gz + Sz : OutLoc.Z + Sz;
			return true;
		}
	}
	for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
		if (It->PlayerStartTag.ToString().Equals(Tag, ESearchCase::IgnoreCase)) { OutLoc = It->GetActorLocation(); OutYaw = It->GetActorRotation().Yaw; bFound = true; break; }
	bool bFeet = false;
	const bool bPlayerStart = bFound;
	// m3 brief 8: test_starts.json is read also when a PlayerStart carries the tag: its `ground: false` / `air: true` makes an
	// AIR start (spawned as a jet); the PlayerStart keeps the location and yaw
	{
		// SourceArt/world/test_starts.json (m2_world): [{tag, loc_m | location_m, yaw_deg | yaw, air?}], {"starts": [...]}
		// or {tag: {...}}
		FString Text;
		if (FFileHelper::LoadFileToString(Text, *(FPaths::ProjectDir() / TEXT("SourceArt/world/test_starts.json"))))
		{
			TSharedPtr<FJsonValue> Root;
			const TSharedRef<TJsonReader<>> R = TJsonReaderFactory<>::Create(Text);
			if (FJsonSerializer::Deserialize(R, Root) && Root.IsValid())
			{
				TArray<TSharedPtr<FJsonObject>> Rows;
				auto AddObj = [&Rows](const TSharedPtr<FJsonObject>& O, const FString& Key)
				{
					if (!O.IsValid()) return;
					if (!Key.IsEmpty() && !O->HasField(TEXT("tag"))) O->SetStringField(TEXT("tag"), Key);
					Rows.Add(O);
				};
				if (Root->Type == EJson::Array) { for (const TSharedPtr<FJsonValue>& V : Root->AsArray()) AddObj(V->AsObject(), FString()); }
				else if (Root->Type == EJson::Object)
				{
					TSharedPtr<FJsonObject> O = Root->AsObject();
					const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
					if (O->TryGetArrayField(TEXT("starts"), Arr)) { for (const TSharedPtr<FJsonValue>& V : *Arr) AddObj(V->AsObject(), FString()); }
					else for (const auto& KV : O->Values) if (KV.Value.IsValid() && KV.Value->Type == EJson::Object) AddObj(KV.Value->AsObject(), FString(KV.Key));
				}
				for (const TSharedPtr<FJsonObject>& O : Rows)
				{
					FString RowTag;
					if (!O->TryGetStringField(TEXT("tag"), RowTag) || !RowTag.Equals(Tag, ESearchCase::IgnoreCase)) continue;
					const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
					for (const TCHAR* K : { TEXT("loc_m"), TEXT("location_m"), TEXT("location"), TEXT("loc") })
					{
						if (O->TryGetArrayField(K, L) && L && L->Num() >= 3) break;
						L = nullptr;
					}
					if (!L) continue;
					if (!bPlayerStart)
					{
						OutLoc = FVector((*L)[0]->AsNumber(), (*L)[1]->AsNumber(), (*L)[2]->AsNumber()) * 100.f;
						double Y = 0.0;
						if (!O->TryGetNumberField(TEXT("yaw_deg"), Y)) O->TryGetNumberField(TEXT("yaw"), Y);
						OutYaw = float(Y);
						bFeet = true;
					}
					bool bAir = bOutAir;
					O->TryGetBoolField(TEXT("air"), bAir);
					bool bGround = true;
					if (O->TryGetBoolField(TEXT("ground"), bGround)) bAir = !bGround;
					bOutAir = bAir;
					bFound = true;
					break;
				}
			}
		}
	}
	if (!bFound) return false;
	if (!bOutAir)
	{
		// ground starts: the capsule centre 405 cm above the ground under the start (JSON locations are feet)
		const float Gz = GroundZ(OutLoc, 3000.f, 6000.f);
		const float Sz = Pawn() ? Pawn()->GroundStartZ() : 405.f;   // Lambo phase 1 (jet 405)
		if (Gz > -1e8f) OutLoc.Z = Gz + Sz;
		else if (bFeet) OutLoc.Z += Sz;
	}
	return true;
}

void ARJGameMode::TerrainFollow(ARJCharacter* C, FRJInput& I, float AglM)
{
	// low-level flight: hold AglM over the highest terrain 0.5-3 s ahead and steer toward the most open heading (canyon walls)
	const FVector P = C->GetActorLocation();
	const FVector V = C->GetVelocity();
	const float Spd = FMath::Max(V.Size(), 1000.f);
	const FVector Fh = FVector(V.X, V.Y, 0.f).GetSafeNormal(UE_SMALL_NUMBER, C->GetActorForwardVector());
	const float VelYaw = Fh.Rotation().Yaw;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJBotTF), false, C);
	float BestScore = -1e9f, BestOff = 0.f;
	for (float Off : { 0.f, -12.f, 12.f, -25.f, 25.f, -40.f, 40.f, -60.f, 60.f })
	{
		const FVector D = Fh.RotateAngleAxis(Off, FVector::UpVector);
		const float Len = FMath::Clamp(Spd * 6.f, 60000.f, 150000.f);
		FHitResult H;
		const FVector A = P + FVector(0.f, 0.f, -1500.f);   // a little below the jet: the walls it would meet at its height
		const float Free = GetWorld()->LineTraceSingleByChannel(H, A, A + D * Len, RJ_ECC_JET, Q) ? H.Distance : Len;
		const float Score = Free - FMath::Abs(Off) * 900.f;
		if (Score > BestScore) { BestScore = Score; BestOff = Off; }
	}
	float MaxG = -1e9f;
	for (float Ts : { 0.5f, 1.f, 1.5f, 2.f, 3.f })
	{
		const FVector Ahead = P + Fh.RotateAngleAxis(BestOff * 0.5f, FVector::UpVector) * Spd * Ts;
		MaxG = FMath::Max(MaxG, GroundZ(FVector(Ahead.X, Ahead.Y, P.Z), 300000.f, 400000.f));
	}
	if (MaxG < -1e8f) MaxG = P.Z - AglM * 100.f;
	const float WantZ = MaxG + AglM * 100.f;
	const float Pitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(WantZ - P.Z, Spd * 1.5f)), -18.f, 22.f);
	SteerAim(C, I, Pitch, VelYaw + BestOff * 0.6f, 8.f);
	I.Boost = Spd < 14000.f ? 1.f : 0.f;
	I.Brake = Spd > 19000.f ? 1.f : 0.f;
}

void ARJGameMode::RunBot(ARJCharacter* C, float Dt)
{
	FRJInput I;
	I.bPad = false;
	StepT += Dt;
	auto Next = [this](int32 S) { Step = S; StepT = 0.f; };
	const ERJMode M = C->GetMode();
	const URJTuning& Tu = URJTuning::Get();
	const float Agl = C->AGL();
	const float V = C->GetSpeed();
	const FRotator Aim = C->AimDirection().Rotation();

	// P41: descend to ~TargetAgl; true once low and level, at the jet's own speed (no brake: the old approach held LT down to
	// 30 m/s; the unfold keeps the speed and the roll carries the friction)
	auto ApproachAtSpeed = [&](float TargetAgl) -> bool
	{
		const float Want = FMath::Clamp((TargetAgl - Agl) / 1500.f * 12.f, -18.f, 8.f);
		SteerAim(C, I, Want, Aim.Yaw);
		const float Vz = C->GetVelocity().Z;
		return StepT > 0.5f && Agl < TargetAgl * 1.4f && Vz <= 50.f && Vz > -250.f && FMath::Abs(C->WorldAttitude().Pitch) < 4.f;
	};

	if (RunBotControls(C, Dt, I) || RunBotCombat(C, Dt, I) || RunBotCar(C, Dt, I) || RunBotSwitch(C, Dt, I) || RunBotCarTf(C, Dt, I)) { /* P44 scenarios (RJGameModeBotsControls.cpp / RJGameModeBotsCombat.cpp); Lambo car scenarios (RJGameModeBotsCar.cpp, RJGameModeBotsCarTf.cpp) */ }
	else if (Scenario == TEXT("film"))
	{
		// m3 brief 9: on L_World the bot keeps to the middle of the avenue from the pull-out on (the landing, the run and the
		// level fold's climb stay clear of the roadside trees and the facades): a heading = the avenue's + a small lateral
		// correction from the facade traces (test-only steering)
		const bool bWorldFilm = !bPlaceholder && !GetWorld()->GetMapName().Contains(TEXT("L_Test"));
		float YawCmd = Aim.Yaw;
		if (bWorldFilm && Step >= 3)
		{
			float Off = 0.f, Width = 0.f;
			// a cross street opens one side onto a farther facade: such a width (> 25 % off the avenue's) is not used
			if (StreetOffset(C, Off, Width) && (StreetWidth <= 0.f || FMath::Abs(Width - StreetWidth) < 0.25f * StreetWidth))
			{
				StreetOff = Off; bStreetOff = true;
				StreetWidth = StreetWidth <= 0.f ? Width : FMath::Lerp(StreetWidth, Width, 0.2f);
			}
			const float Spd = FMath::Max(C->GetVelocity().Size2D(), 500.f);
			const float DesLat = bStreetOff ? FMath::Clamp(StreetOff * 0.6f, -600.f, 600.f) : 0.f;
			YawCmd = StreetYaw + FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(DesLat / Spd, -0.2f, 0.2f)));
			StreetLogT += Dt;
			if (StreetLogT >= 0.5f) { StreetLogT = 0.f; Note(FString::Printf(TEXT("film street: off %.0f cm width %.0f cm (traced %d) yaw cmd %.1f street %.1f"), Off, Width, bStreetOff ? 1 : 0, YawCmd, StreetYaw)); }
		}
		if (Step == 2 && bWorldFilm) { const FVector Vh(C->GetVelocity().X, C->GetVelocity().Y, 0.f); StreetYaw = Vh.Size() > 100.f ? Vh.Rotation().Yaw : C->GetActorRotation().Yaw; }
		auto RobotMove = [&](float Fwd) -> FVector2D
		{
			if (!bWorldFilm || Fwd <= 0.f) return FVector2D(0.f, Fwd);
			const float Rel = FMath::DegreesToRadians(FMath::Clamp(FRotator::NormalizeAxis(YawCmd - C->CameraYaw()), -25.f, 25.f));
			return FVector2D(FMath::Sin(Rel), FMath::Cos(Rel)) * Fwd;
		};
		switch (Step)
		{
		case 0: if (StepT > 0.5f) Next(1); break;
		case 1:
		{
			I.Move.Y = 1.f;
			const float D = EdgeDistance(C);
			// the dive fold when the edge rule allows it; otherwise run off the edge and dive-fold in the air (> 5 m/s down)
			if (M == ERJMode::Robot && C->GetVelocity().Size2D() > C->Tu().RunBandMin && C->WouldDive()) { I.bTransform = true; Note(FString::Printf(TEXT("press fold, edge %.0f cm"), D)); Next(2); }
			if (M == ERJMode::Fall && C->GetVelocity().Z < -520.f) { I.bTransform = true; Note(TEXT("press air fold off the edge")); Next(2); }
			if (StepT > 12.f) Next(9);
			break;
		}
		case 2:
			if (M == ERJMode::Jet && StepT > 1.2f && Agl < 14000.f) Next(3);
			if (M == ERJMode::Jet && StepT > 6.f) Next(3);
			break;
		case 3: SteerAim(C, I, 2.f, YawCmd); if (StepT > 3.f && FMath::Abs(Aim.Pitch) < 4.f) Next(4); break;
		case 4: SteerAim(C, I, FMath::Clamp((4000.f - Agl) / 2000.f * 10.f, -10.f, 10.f), YawCmd); if (StepT > 4.f) Next(5); break;
		case 5:
		{
			// P41 (JC P40: "the plane should not slow down to transform"): descend to ~9 m over the avenue at cruise speed (no
			// brake: the old Approach() held LT 79 -> 30 m/s for 4.3 s) and unfold at speed once low and level; the roll chain
			// takes the speed down to the run
			const bool bLow = ApproachAtSpeed(900.f);
			if (bWorldFilm) { const float Want = FMath::Clamp((900.f - Agl) / 1500.f * 12.f, -18.f, 8.f); SteerAim(C, I, Want, YawCmd); }
			if (bLow || StepT > 30.f) { I.bTransform = true; Note(FString::Printf(TEXT("press unfold agl %.0f v %.0f (no brake)"), Agl, V)); Next(6); }
			break;
		}
		case 6:
			if (M == ERJMode::Robot && StepT > 0.2f) I.Move = RobotMove(1.f);
			if (M == ERJMode::Land || M == ERJMode::Robot) I.Move = RobotMove((StepT > 1.f) ? 1.f : 0.f);
			if (M == ERJMode::Robot && C->ModeTime > 3.f) { I.bTransform = true; Note(TEXT("press level fold")); Next(7); }
			break;
		case 7: I.Move = FVector2D::ZeroVector; if (M == ERJMode::Jet) SteerAim(C, I, 20.f, YawCmd); if (StepT > 8.f) Next(9); break;
		default: break;
		}
	}
	else if (Scenario == TEXT("street_folds") || Scenario == TEXT("relatch"))
	{
		const bool bRelatch = Scenario == TEXT("relatch");
		if (Step == 0) { C->TestPlaceRobot(StreetStart + FVector(0.f, 0.f, 405.f), 0.f, 0.f); Next(1); }
		else if (Step == 1)
		{
			I.Move.Y = 1.f;
			const float RunFor = 3.f + 0.27f * Sub;
			if (StepT > RunFor) { I.bTransform = true; Note(FString::Printf(TEXT("press fold #%d"), Sub)); Next(2); }
		}
		else if (Step == 2)
		{
			// relatch: keep holding forward through the fold on the pad path (it would pitch the nose) until 1.5 s into the jet
			if (bRelatch) { I.bPad = true; I.Move.Y = (M != ERJMode::Jet || C->ModeTime < 1.5f) ? 1.f : 0.f; }
			// lambo_ingame_v0: the car's vehicle form is Drive (never the jet's mode)
			if ((M == ERJMode::Jet || M == ERJMode::Drive) && C->ModeTime > (bRelatch ? 3.f : 2.5f)) { I.bTransform = true; Note(TEXT("press unfold")); Next(3); }
		}
		else if (Step == 3)
		{
			if (M == ERJMode::Robot && C->ModeTime > 0.1f) I.Move.Y = 1.f;
			if (M == ERJMode::Robot && C->ModeTime > 1.5f) { ++Sub; Next(Sub >= 3 ? 9 : 1); }
			if (StepT > 15.f) { ++Sub; Next(Sub >= 3 ? 9 : 1); }
		}
	}
	else if (Scenario == TEXT("standstill") || Scenario == TEXT("blocked_dash"))
	{
		const bool bBlocked = Scenario == TEXT("blocked_dash");
		if (Step == 0) { C->TestPlaceRobot(StreetStart + FVector(bBlocked ? 0.f : 3000.f, bBlocked ? 20000.f - 200.f - 160.f - 500.f : 0.f, 405.f), bBlocked ? 90.f : 0.f, 0.f); Next(1); }
		else if (Step == 1) { if (StepT > 1.5f) { I.bTransform = true; Note(TEXT("press fold from standstill")); Next(2); } }
		else if (Step == 2) { if (M == ERJMode::Jet && C->ModeTime > 2.5f) { I.bTransform = true; Next(3); } if (StepT > 10.f) Next(9); }
	}
	else if (Scenario == TEXT("ledge_fold"))
	{
		if (Step == 0) { if (StepT > 0.3f) Next(1); }
		else if (Step == 1) { I.Move.Y = 1.f; if (M == ERJMode::Fall && C->ModeTime > 0.6f) { I.bTransform = true; Note(TEXT("press air fold")); Next(2); } if (StepT > 12.f) Next(9); }
		else if (Step == 2) { if (M == ERJMode::Jet) SteerAim(C, I, 15.f, Aim.Yaw); }
	}
	else if (Scenario == TEXT("jet_tour"))
	{
		I.bPad = true;
		if (Step == 0) { C->TestPlaceJet(StreetStart + FVector(0.f, 0.f, 30000.f), 0.f, 8000.f, 0.f); Next(1); }
		else if (Step == 1) { if (StepT > 3.f) Next(2); }
		else if (Step == 2) { I.Boost = 1.f; if (StepT > 5.f) Next(3); }
		else if (Step == 3) { I.Move.X = 1.f; I.Move.Y = 0.4f; if (StepT > 3.f) Next(4); }
		else if (Step == 4) { I.Move.X = -1.f; I.Move.Y = 0.4f; if (StepT > 3.f) Next(5); }
		else if (Step == 5) { if (StepT > 2.f) Next(6); }
		else if (Step == 6) { I.Move.Y = 1.f; if (StepT > 7.5f) Next(7); }   // loop
		else if (Step == 7) { I.Brake = 1.f; if (StepT > 4.f) Next(8); }
		else if (Step == 8) { I.Yaw = 1.f; if (StepT > 2.f) Next(9); }
	}
	else if (Scenario == TEXT("unfold_low") || Scenario == TEXT("unfold_high"))
	{
		const bool bHigh = Scenario == TEXT("unfold_high");
		const TArray<float> H = bHigh ? TArray<float>{ 1000.f, 5000.f, 15000.f, 50000.f } : TArray<float>{ 300.f, 500.f, 800.f, -1.f };
		if (Step == 0)
		{
			if (Sub >= H.Num()) { Next(9); }
			else
			{
				const float Hc = H[Sub] > 0.f ? H[Sub] : 2000.f;
				const FVector P = StreetStart + FVector(Sub * 40000.f, -40000.f, Hc);
				if (H[Sub] > 0.f) C->TestPlaceJet(P, 0.f, 2050.f, 0.f);
				else C->TestPlaceJet(P, 0.f, 2280.f, -26.f);   // -10 m/s vertical at 20.5 horizontal
				Note(FString::Printf(TEXT("unfold case %d centroid %.0f cm"), Sub, Hc));
				Next(1);
			}
		}
		else if (Step == 1) { if (StepT > 0.1f) { I.bTransform = true; Next(2); } }
		else if (Step == 2)
		{
			if ((M == ERJMode::Robot && C->ModeTime > 1.f) || StepT > 25.f) { Note(FString::Printf(TEXT("unfold case %d done land=%d"), Sub, int32(C->GetLandKind()))); ++Sub; Next(0); }
		}
	}
	else if (Scenario == TEXT("landings"))
	{
		// touchdown 15 / 25 / 40 m/s down at 20.5 m/s forward (roll), one with < 50 m clear (wall ahead), then (m2) ~20 m/s
		// down at 5 and 10 m/s forward (heavy: braked to 0 in 0.25 s) and ~8 m/s down at 15 m/s forward (roll); m3: ~16 m/s down
		// at 20.5 forward with the blocked-dash wall's west face ~28 m past the touchdown (no room: the forward stumble)
		const TArray<float> Drop{ 1300.f, 4200.f, 16000.f, 1150.f, 2100.f, 2100.f, 330.f, 1300.f };
		const TArray<float> Fwd{ 2050.f, 2050.f, 2050.f, 2050.f, 500.f, 1000.f, 1500.f, 2050.f };
		if (Step == 0)
		{
			if (Sub >= Drop.Num()) Next(9);
			else
			{
				const bool bWall = Sub == 3;
				const FVector P = Sub == 7 ? StreetStart + FVector(-200.f - 160.f - 6000.f, 20000.f, Drop[Sub] + 405.f)
					: bWall ? StreetStart + FVector(0.f, 20000.f - 200.f - 4500.f, Drop[Sub] + 405.f)
					: Sub < 4 ? StreetStart + FVector(Sub * 40000.f, -80000.f, Drop[Sub] + 405.f) : StreetStart + FVector((Sub - 4) * 15000.f, -110000.f, Drop[Sub] + 405.f);
				C->TestPlaceRobot(P, bWall ? 90.f : 0.f, Fwd[Sub]);
				Note(FString::Printf(TEXT("landing case %d drop %.0f"), Sub, Drop[Sub]));
				Next(1);
			}
		}
		else if (Step == 1) { if ((M == ERJMode::Robot && C->ModeTime > 1.f) || StepT > 12.f) { Note(FString::Printf(TEXT("landing case %d kind=%d"), Sub, int32(C->GetLandKind()))); ++Sub; Next(0); } }
	}
	else if (Scenario == TEXT("turns"))
	{
		if (Step == 0) { C->TestPlaceRobot(StreetStart + FVector(0.f, -120000.f, 405.f), 0.f, 0.f); Next(1); }
		else if (Step == 1) { I.Move.Y = 1.f; if (StepT > 3.f) Next(2); }
		else if (Step == 2) { I.Move = FVector2D(1.f, 0.f); if (StepT > 4.f) Next(3); }     // hard right (camera-relative)
		else if (Step == 3) { I.Move = FVector2D(0.f, -1.f); if (StepT > 4.f) Next(4); }    // reversal
		else if (Step == 4) { I.Move = FVector2D(0.7f, 0.7f); if (StepT > 6.f) Next(5); }   // circle
		else if (Step == 5) { I.Move.Y = 1.f; I.bWalk = true; if (StepT > 3.f) Next(6); }   // walk
		else if (Step == 6) { if (StepT > 3.f) Next(9); }                                     // planted stop
	}
	else if (Scenario == TEXT("probe_kb") || Scenario == TEXT("probe_pad"))
	{
		// held-input probes: each direction 4 s, circle, reverse (robot), then the same in the jet
		I.bPad = Scenario == TEXT("probe_pad");
		const FVector2D Dirs[] = { FVector2D(0, 1), FVector2D(-1, 0), FVector2D(0, -1), FVector2D(1, 0) };
		if (Step == 0)
		{
			// L_Test street area; on L_World (m2) the Street test start (or the spawn) on the real ground
			BotStart = StreetStart + FVector(0.f, -160000.f, 405.f); BotYaw = 0.f;
			bool bAir = false;
			if (!GetWorld()->GetMapName().Contains(TEXT("L_Test")) && !bPlaceholder && !FindTestStart(SpawnName.IsEmpty() ? TEXT("Street") : SpawnName, BotStart, BotYaw, bAir))
			{ BotStart = C->GetActorLocation(); BotYaw = C->GetActorRotation().Yaw; }
			C->TestPlaceRobot(BotStart, BotYaw, 0.f);
			Note(FString::Printf(TEXT("probe start %s yaw %.0f"), *BotStart.ToCompactString(), BotYaw));
			Next(1);
		}
		else if (Step >= 1 && Step <= 4) { I.Move = Dirs[Step - 1]; if (StepT > 4.f) Next(Step + 1); }
		else if (Step == 5) { const float A = StepT * 1.2f; I.Move = FVector2D(FMath::Sin(A), FMath::Cos(A)); if (StepT > 6.f) Next(6); }
		else if (Step == 6) { I.Move = FVector2D(0.f, StepT < 2.f ? 1.f : -1.f); if (StepT > 5.f) Next(60); }
		// from rest: stop, hold A 3.5 s, stop, hold S 3.5 s (the camera must end behind the robot within ~1.5 s)
		else if (Step == 60 || Step == 62) { if (StepT > 2.f) Next(Step + 1); }
		else if (Step == 61) { I.Move = FVector2D(-1.f, 0.f); if (StepT > 3.5f) Next(62); }
		else if (Step == 63) { I.Move = FVector2D(0.f, -1.f); if (StepT > 3.5f) Next(7); }
		else if (Step == 7) { C->TestPlaceJet(BotStart + FVector(0.f, 0.f, 20000.f), BotYaw, 8000.f); Next(8); }
		else if (Step >= 8 && Step <= 11)
		{
			const FVector2D D = Dirs[Step - 8];
			if (I.bPad) I.Move = D; else { I.Look = D * 0.5f; I.Look.Y = D.Y * 0.3f; }
			if (StepT > 4.f) Next(Step + 1);
		}
		else if (Step == 12) { const float A = StepT * 1.2f; if (I.bPad) I.Move = FVector2D(FMath::Sin(A), FMath::Cos(A)) * 0.6f; else I.Look = FVector2D(FMath::Sin(A), FMath::Cos(A)) * 0.4f; if (StepT > 6.f) Next(13); }
		else if (Step == 13) { if (I.bPad) I.Move = FVector2D(0.f, StepT < 2.f ? 0.6f : -0.6f); else I.Look = FVector2D(0.f, StepT < 2.f ? 0.4f : -0.4f); if (StepT > 4.f) Next(9 + 100); }
	}
	else if (Scenario == TEXT("wall_hit"))
	{
		// m3 brief 2 (L_Test's blocked-dash wall: x = StreetStart.x +-2 m, y = StreetStart.y + 170..230 m, 30 m tall; its west
		// face is hit from -X): at 20.5 m/s head-on (then forward held 1.5 s: it must stand, not run in place; then left: it
		// turns away along the wall), at 50 deg off the normal (stagger, then it slides along with forward held) and at 78 deg
		// (a graze: it keeps running along the wall)
		const float FaceX = StreetStart.X - 200.f - 160.f;
		struct FCase { float Gap, Y, Yaw; };
		static const FCase Cases[] = { { 4000.f, 20000.f, 0.f }, { 2500.f, 17500.f, 50.f }, { 800.f, 17200.f, 78.f } };
		if (Step == 0)
		{
			if (Sub >= int32(UE_ARRAY_COUNT(Cases))) { Next(9); }
			else
			{
				const FCase& K = Cases[Sub];
				C->TestPlaceRobot(FVector(FaceX - K.Gap, StreetStart.Y + K.Y, 405.f), K.Yaw, 2050.f);
				Note(FString::Printf(TEXT("wall_hit case %d yaw %.0f gap %.0f"), Sub, K.Yaw, K.Gap));
				bWallSeen = false; Next(1);
			}
		}
		else if (Step == 1)
		{
			I.Move.Y = 1.f;
			if (C->GetLandKind() == ERJLand::Stagger || C->LastEventNames.Contains(TEXT("wall_hit"))) bWallSeen = true;
			if (bWallSeen && StepT > 0.2f && Sub == 0 && C->GetMode() == ERJMode::Robot) { Note(TEXT("wall_hit case 0: forward held after the stagger")); Next(2); }
			if (StepT > 5.f) { Note(FString::Printf(TEXT("wall_hit case %d done (hit %d)"), Sub, bWallSeen)); ++Sub; Next(0); }
		}
		else if (Step == 2) { I.Move.Y = 1.f; if (StepT > 1.5f) { Note(TEXT("wall_hit case 0: turn left")); Next(3); } }
		else if (Step == 3) { I.Move = FVector2D(-1.f, 0.f); if (StepT > 3.f) { Note(TEXT("wall_hit case 0 done")); ++Sub; Next(0); } }
	}
	else if (Scenario == TEXT("water"))
	{
		// L_Test water strip x 400..440 m (2.5 m deep): wade through it, then a splash landing into it
		if (Step == 0) { C->TestPlaceRobot(FVector(30000.f, 0.f, 405.f), 0.f, 0.f); Next(1); }
		else if (Step == 1) { I.Move.Y = 1.f; if (StepT > 6.f) Next(2); }
		else if (Step == 2) { C->TestPlaceRobot(FVector(41000.f, 10000.f, 1500.f), 0.f, 1200.f); Next(3); }
		else if (Step == 3) { I.Move.Y = StepT > 1.5f ? 1.f : 0.f; if (StepT > 6.f) Next(9); }
	}
	else if (Scenario == TEXT("slopes") || Scenario == TEXT("forest_run"))
	{
		// L_World hills (m2): from the Forest test start (or -rjspawn): slopes = a slow weave; forest_run = turns, a reversal,
		// a walk and a stop on the hills
		if (Step == 0)
		{
			bool bAir = false;
			if (!FindTestStart(SpawnName.IsEmpty() ? TEXT("Forest") : SpawnName, BotStart, BotYaw, bAir))
			{
				// no start yet: the hills zone (terrain.json: X > 2300 m, Y < -3700 m)
				BotStart = FVector(350000.f, -500000.f, 0.f); BotYaw = 0.f;
				BotStart.Z = GroundZ(FVector(BotStart.X, BotStart.Y, 200000.f), 0.f, 300000.f) + C->GroundStartZ();   // phase1b_review nit (jet 405)
			}
			C->TestPlaceRobot(BotStart, BotYaw, 0.f);
			Note(FString::Printf(TEXT("%s start %s yaw %.0f"), *Scenario, *BotStart.ToCompactString(), BotYaw));
			Next(1);
		}
		else if (Scenario == TEXT("slopes")) { if (StepT > 1.f) { I.Move.Y = 1.f; I.Move.X = FMath::Sin(StepT * 0.3f) * 0.5f; } }
		else
		{
			struct FSeg { float Dur; FVector2D Move; bool bWalk; };
			static const FSeg Segs[] = { {1.0f, FVector2D(0, 0), false}, {6.f, FVector2D(0, 1), false}, {3.f, FVector2D(0.7f, 0.7f), false},
				{4.f, FVector2D(0, 1), false}, {3.f, FVector2D(-1, 0), false}, {5.f, FVector2D(0, 1), false}, {4.f, FVector2D(0, -1), false},
				{4.f, FVector2D(0, 1), false}, {3.f, FVector2D(0, 1), true}, {3.f, FVector2D(0, 0), false} };
			const int32 K = Step - 1;
			if (K < int32(UE_ARRAY_COUNT(Segs)))
			{
				I.Move = Segs[K].Move; I.bWalk = Segs[K].bWalk;
				if (StepT > Segs[K].Dur) { Note(FString::Printf(TEXT("forest_run segment %d done"), K)); Next(Step + 1); }
			}
		}
	}
	else if (Scenario == TEXT("unfold_speed"))
	{
		// P40: unfold at speed low over the street: the jet level at 80 / 150 / 300 m/s (RJ_UNFOLD_SPEEDS overrides, m/s,
		// comma list via -rjspeeds=) with its centroid 15 m up; press at once; the robot holds forward after the touchdown
		// (speed held through unfold, fall and touchdown; the roll chain carries the friction; the run at run speed).
		// L_Test: one clear lane per case (y = -1.5 km - 0.6 km x case, from x = -4 km heading +X). Elsewhere: the Street test
		// start (or -rjspawn) and its yaw, 400 m back.
		TArray<float> Sp{ 8000.f, 15000.f, 30000.f };
		{
			FString L;
			if (FParse::Value(FCommandLine::Get(), TEXT("rjspeeds="), L, false))   // P41: the whole comma list
			{
				TArray<FString> Parts; L.ParseIntoArray(Parts, TEXT(","));
				Sp.Reset(); for (const FString& Pt : Parts) Sp.Add(FCString::Atof(*Pt) * 100.f);
			}
		}
		const float Hc = 1500.f;
		if (Step == 0)
		{
			if (Sub >= Sp.Num()) Next(9);
			else
			{
				FVector P(-400000.f, -150000.f - Sub * 60000.f, Hc); float Yaw = 0.f;
				bool bAir = false;
				if (!GetWorld()->GetMapName().Contains(TEXT("L_Test")) && !bPlaceholder && FindTestStart(SpawnName.IsEmpty() ? TEXT("Street") : SpawnName, BotStart, BotYaw, bAir))
				{
					Yaw = BotYaw;
					P = BotStart - FRotator(0.f, Yaw, 0.f).Vector() * 40000.f;
					const float Gz = GroundZ(FVector(P.X, P.Y, 300000.f), 0.f, 400000.f);
					P.Z = (Gz > -1e8f ? Gz : BotStart.Z - C->GroundStartZ()) + Hc;   // phase1b_review nit: FindTestStart added GroundStartZ (jet 405)
				}
				C->TestPlaceJet(P, Yaw, Sp[Sub], 0.f);
				Note(FString::Printf(TEXT("unfold_speed case %d: %.0f m/s, centroid %.0f m up at %s yaw %.0f"), Sub, Sp[Sub] / 100.f, Hc / 100.f, *P.ToCompactString(), Yaw));
				Next(1);
			}
		}
		else if (Step == 1) { if (StepT > 0.4f) { I.bTransform = true; Note(FString::Printf(TEXT("press unfold at %.0f cm/s"), V)); Next(2); } }
		else if (Step == 2)
		{
			if (M == ERJMode::Land || M == ERJMode::Robot) I.Move.Y = 1.f;
			if ((M == ERJMode::Robot && C->ModeTime > 2.f) || StepT > 25.f)
			{
				Note(FString::Printf(TEXT("unfold_speed case %d done: land=%d rolls=%d speed %.0f cm/s"), Sub, int32(C->GetLandKind()), C->GetRollCount(), C->GetVelocity().Size2D()));
				++Sub; Next(0);
			}
		}
	}
	else if (Scenario == TEXT("afterburner"))
	{
		// P40: cruise 2 s, then boost held (the afterburner) level 50 m up through Mach 1 to ~400 m/s, hold 1.5 s, release
		// (slows back toward 200 m/s), brake. L_Test lane y = -3 km from x = -5 km heading +X; elsewhere the Vista (or
		// -rjspawn) air start.
		if (Step == 0)
		{
			FVector P(-500000.f, -300000.f, 5000.f); float Yaw = 0.f;   // inside the 7.8 km soft edge (no turn-back)
			bool bAir = true;
			if (!GetWorld()->GetMapName().Contains(TEXT("L_Test")) && !bPlaceholder && FindTestStart(SpawnName.IsEmpty() ? TEXT("Vista") : SpawnName, BotStart, BotYaw, bAir))
			{ P = BotStart; Yaw = BotYaw; }
			C->TestPlaceJet(P, Yaw, 8000.f, 0.f);
			BotYaw = Yaw; BotStart = P;
			Note(FString::Printf(TEXT("afterburner start %s yaw %.0f"), *P.ToCompactString(), Yaw));
			Next(1);
		}
		else if (M == ERJMode::Jet)
		{
			SteerAim(C, I, FMath::Clamp((BotStart.Z - C->GetActorLocation().Z) / 1500.f * 3.f, -4.f, 4.f), BotYaw);
			// pictures: from 0.5 s into the afterburner to its release the view is turned (free look, C) to the jet's left side,
			// a little behind and above (camera looking 70 deg right of the flight), so the plume and the vapor cone are seen
			// from the side; the aim (level, straight) is held meanwhile
			if ((Step == 2 && StepT > 0.5f) || Step == 3)
			{
				I.bFreeLook = true;
				I.Look = FVector2D(FMath::Clamp(FRotator::NormalizeAxis(BotYaw + 70.f - C->CameraYaw()), -2.f, 2.f), FMath::Clamp(-12.f - C->CameraPitch(), -1.f, 1.f));
			}
			if (Step == 1) { if (StepT > 2.f) { Note(TEXT("afterburner on")); Next(2); } }
			else if (Step == 2) { I.Boost = 1.f; if ((V > Tu.AfterburnerMaxSpeed - 300.f && StepT > 1.f) || StepT > 20.f) Next(3); }
			else if (Step == 3) { I.Boost = 1.f; if (StepT > 1.5f) { Note(FString::Printf(TEXT("afterburner off at %.0f cm/s"), V)); Next(4); } }
			else if (Step == 4) { if (StepT > 4.f) Next(5); }
			else if (Step == 5) { I.Brake = 1.f; if (StepT > 3.f) Next(9); }
		}
	}
	else if (Scenario == TEXT("afterburner_unfold"))
	{
		// P41: ONE continuous run: from an air start 120 m over the long open east plain, cruise 1.5 s -> afterburner (boost
		// held) -> Mach 1 (sonic boom, vapor cone) -> 0.3 s on -> ease off (neutral throttle: overspeed decel back toward
		// 200 m/s, no brake) while lining up low (15 m centroid over the last 800 m) -> unfold at ~150-200 m/s at the press
		// point with >= 1.2 km of clear, flat ground ahead -> roll chain -> run. The press point (feet on the ground) and the
		// heading: -rjat=x,y,z,yaw (UE m, deg) or the default line on the SE plain (5900, 1200) heading 30 deg (found offline
		// from the heightmap, the forest trunks, the rocks and the city box: 1.3 km ahead flat within 3.3 m and >= 30 m from
		// any trunk or rock; the 4.3 km run-in never rises more than ~1 m above the press point's ground, and the River_Lake bed
		// crosses it ~300 m before the point, 40 m lower). L_Test: the afterburner lane
		// (y = -3 km), press at x = -2 km heading +X.
		if (Step == 0)
		{
			FVector Pp(590000.f, 120000.f, 0.f); float Yaw = 30.f;
			if (GetWorld()->GetMapName().Contains(TEXT("L_Test")) || bPlaceholder) { Pp = FVector(-200000.f, -300000.f, 0.f); Yaw = 0.f; }
			FString At;
			if (FParse::Value(FCommandLine::Get(), TEXT("rjat="), At, false))
			{
				TArray<FString> P; At.ParseIntoArray(P, TEXT(","));
				if (P.Num() >= 2) Pp = FVector(FCString::Atof(*P[0]), FCString::Atof(*P[1]), 0.f) * 100.f;
				if (P.Num() >= 4) Yaw = FCString::Atof(*P[3]);
			}
			const float Gp = GroundZ(FVector(Pp.X, Pp.Y, 300000.f), 0.f, 400000.f);
			Pp.Z = Gp > -1e8f ? Gp : 0.f;
			const FVector Dir = FRotator(0.f, Yaw, 0.f).Vector();
			FVector St = Pp - Dir * AbuRunIn;
			const float Gs = GroundZ(FVector(St.X, St.Y, 300000.f), 0.f, 400000.f);
			St.Z = FMath::Max(Pp.Z, Gs > -1e8f ? Gs : Pp.Z) + 12000.f;
			AbuPress = Pp; AbuYaw = Yaw; AbuBoomT = -1.f; AbuPressed = false;
			C->TestPlaceJet(St, Yaw, 8000.f, 0.f);
			const float Clear = ClearAhead(Pp, Dir, 150000.f);
			Note(FString::Printf(TEXT("afterburner_unfold start %s yaw %.1f; press point %s; clear ahead of it %.0f m (want >= 1200)"),
				*St.ToCompactString(), Yaw, *Pp.ToCompactString(), Clear / 100.f));
			Next(1);
		}
		else if (Step >= 1 && Step <= 3 && M == ERJMode::Jet)
		{
			const FVector Dir = FRotator(0.f, AbuYaw, 0.f).Vector();
			const FVector Right = FVector::CrossProduct(FVector::UpVector, Dir);
			const FVector P = C->GetActorLocation();
			const float Along = FVector::DotProduct(P - AbuPress, Dir);   // cm, < 0 before the press point
			const float Lat = FVector::DotProduct(P - AbuPress, Right);
			const float Spd = FMath::Max(C->GetVelocity().Size2D(), 1000.f);
			// hold the line: a small heading correction toward it
			const float YawCmd = AbuYaw - FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(0.5f * Lat / Spd, -0.1f, 0.1f)));
			// height: 120 m during the afterburner, down to a 15 m centroid over 2.0 -> 0.8 km before the press point
			const float Rem = -Along;
			const float WantAgl = FMath::GetMappedRangeValueClamped(FVector2f(80000.f, 200000.f), FVector2f(1500.f, 12000.f), Rem);
			const float Gz = GroundZ(P, 500.f, 400000.f);
			// over the highest ground of the next 2 s on the line (never down into a valley: the River_Lake bed crosses the
			// run-in ~300 m before the default press point, 40 m below it), and never below the press point's ground
			float GAhead = AbuPress.Z;
			for (float Ts : { 0.f, 0.5f, 1.f, 1.5f, 2.f })
			{
				const FVector A = P + Dir * Spd * Ts;
				GAhead = FMath::Max(GAhead, GroundZ(FVector(A.X, A.Y, P.Z), 300000.f, 400000.f));
			}
			const float WantZ = GAhead + WantAgl;
			const float Pitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(WantZ - P.Z, Spd * 1.2f)), -10.f, 8.f);
			SteerAim(C, I, Pitch, YawCmd);
			if (C->LastEventNames.Contains(TEXT("sonic_boom")) && AbuBoomT < 0.f) { AbuBoomT = T; Note(FString::Printf(TEXT("afterburner_unfold: Mach 1 at %.0f m before the press point"), Rem / 100.f)); }
			// pictures: the view turned to the jet's left side from 0.5 s into the afterburner to 1.2 s after the boom
			if ((Step == 2 && StepT > 0.5f) || (Step == 3 && AbuBoomT > 0.f && T - AbuBoomT < 1.2f))
			{
				I.bFreeLook = true;
				I.Look = FVector2D(FMath::Clamp(FRotator::NormalizeAxis(AbuYaw + 70.f - C->CameraYaw()), -2.f, 2.f), FMath::Clamp(-12.f - C->CameraPitch(), -1.f, 1.f));
			}
			if (Step == 1) { if (StepT > 1.5f) { Note(TEXT("afterburner_unfold: afterburner on")); Next(2); } }
			else if (Step == 2)
			{
				I.Boost = 1.f;
				if ((AbuBoomT > 0.f && T - AbuBoomT > 0.3f) || StepT > 20.f) { Note(FString::Printf(TEXT("afterburner_unfold: ease off at %.0f cm/s, %.0f m before the press point"), V, Rem / 100.f)); Next(3); }
			}
			else if (Step == 3)
			{
				// press at (or, still faster than 200 m/s, up to 400 m past) the press point, low and level
				const bool bLowLevel = Agl < 2500.f && C->GetVelocity().Z > -300.f && FMath::Abs(Lat) < 2000.f;
				if (Along >= 0.f && ((V <= 20500.f && bLowLevel) || Along > 40000.f))
				{
					I.bTransform = true; AbuPressed = true;
					const float Clear = ClearAhead(FVector(P.X, P.Y, Gz > -1e8f ? Gz : AbuPress.Z), Dir, 150000.f);
					Note(FString::Printf(TEXT("afterburner_unfold: press unfold at %.0f cm/s, agl %.0f cm, %.0f m past the press point, lateral %.0f cm, clear ahead %.0f m"),
						V, Agl, Along / 100.f, Lat, Clear / 100.f));
					Next(4);
				}
				if (StepT > 30.f) { Note(TEXT("afterburner_unfold: no press within 30 s")); Next(9); }
			}
		}
		else if (Step == 4)
		{
			if (M == ERJMode::Land || M == ERJMode::Robot) I.Move.Y = 1.f;
			if ((M == ERJMode::Robot && C->ModeTime > 4.f) || StepT > 25.f)
			{
				const FVector Dir = FRotator(0.f, AbuYaw, 0.f).Vector();
				Note(FString::Printf(TEXT("afterburner_unfold done: land=%d rolls=%d speed %.0f cm/s, %.0f m past the press point"), int32(C->GetLandKind()),
					C->GetRollCount(), C->GetVelocity().Size2D(), FVector::DotProduct(C->GetActorLocation() - AbuPress, Dir) / 100.f));
				Next(9);
			}
		}
	}
	else if (Scenario == TEXT("mountain_pass"))
	{
		// L_World (m2): the jet from the Canyon (or Mountain) start, low over the forest at 120-200 m/s and through the canyon
		if (Step == 0)
		{
			bool bAir = true;
			const bool bStart = FindTestStart(SpawnName.IsEmpty() ? TEXT("Canyon") : SpawnName, BotStart, BotYaw, bAir) || FindTestStart(TEXT("Mountain"), BotStart, BotYaw, bAir);
			if (!bStart)
			{
				// terrain.json: the canyon mouth at X -2700 m, centre Y = -1300 + 320 sin(X/700) + 120 sin(X/260 + 1) m, running west
				const float X = -2500.f;
				const float Y = -1300.f + 320.f * FMath::Sin(X / 700.f) + 120.f * FMath::Sin(X / 260.f + 1.f);
				BotStart = FVector(X * 100.f, Y * 100.f, 0.f); BotYaw = 180.f;
			}
			// approach from 1.5 km out (over the forest), >= 80 m above the ground there, at 150 m/s
			BotStart -= FRotator(0.f, BotYaw, 0.f).Vector() * 150000.f;
			const float Gz = GroundZ(FVector(BotStart.X, BotStart.Y, 300000.f), 0.f, 400000.f);
			BotStart.Z = FMath::Max(bStart ? BotStart.Z : 0.f, (Gz > -1e8f ? Gz : 0.f) + 8000.f);
			C->TestPlaceJet(BotStart, BotYaw, 15000.f, 0.f);
			Note(FString::Printf(TEXT("mountain_pass start %s yaw %.0f (test start %d)"), *BotStart.ToCompactString(), BotYaw, bStart));
			Next(1);
		}
		else if (M == ERJMode::Jet) TerrainFollow(C, I, 70.f);
	}
	else if (Scenario == TEXT("exposure"))
	{
		// exposure check (m2 brief 5): stand at the Street start, auto exposure for 3 s, then fixed EV steps of 1 s each
		if (Step == 0)
		{
			bool bAir = false;
			if (!FindTestStart(SpawnName.IsEmpty() ? TEXT("Street") : SpawnName, BotStart, BotYaw, bAir)) { BotStart = C->GetActorLocation(); BotYaw = C->GetActorRotation().Yaw; }
			C->TestPlaceRobot(BotStart, BotYaw, 0.f);
			ExpSweep = { 0.f, 1.f, 2.f, 3.f, 4.f, 5.f, 6.f, 7.f, 8.f, 9.f, 10.f, 11.f };
			Next(1);
		}
		else if (Step == 1) { if (StepT > 3.f) { Next(2); Sub = 0; } }
		else if (Step == 2)
		{
			if (Sub < ExpSweep.Num())
			{
				C->TestFixedEV = ExpSweep[Sub];
				if (StepT > 1.f) { Note(FString::Printf(TEXT("exposure step EV %.1f done"), ExpSweep[Sub])); ++Sub; StepT = 0.f; }
			}
			else C->TestFixedEV = NAN;
		}
	}

	if (bSlatePad && I.bPad) FeedSlatePad(C, I, Dt);
	else C->SetBotInput(I);
}

// ================================================================================================ synthetic pad (Slate)
namespace
{
	int32 SlateFallbacks = 0;
	bool GSlateViewportAlways = false;   // Lambo finish (transforms): the car's Slate pad scenarios hand every button to the viewport too
	void SlateBtn(FGamepadKeyNames::Type K, bool bDown)
	{
		if (!FSlateApplication::IsInitialized()) return;
		IPlatformInputDeviceMapper& M = IPlatformInputDeviceMapper::Get();
		const bool bHandled = (bDown ? FSlateApplication::Get().OnControllerButtonPressed(K, M.GetPrimaryPlatformUser(), M.GetDefaultInputDevice(), false)
			: FSlateApplication::Get().OnControllerButtonReleased(K, M.GetPrimaryPlatformUser(), M.GetDefaultInputDevice(), false));
		// not routed (no focused widget, e.g. -nullrhi): hand the same key event to the game viewport, the widget Slate would
		// have routed it to (FSceneViewport -> viewport client -> PlayerInput)
		// (Lambo finish, transforms: under -nullrhi Slate reports the car scenarios' Y as handled but it never reaches PlayerInput: those
		// scenarios always hand it over; a key already down is not pressed twice by the viewport's input)
		if ((!bHandled || GSlateViewportAlways) && GEngine && GEngine->GameViewport && GEngine->GameViewport->GetGameViewport())
		{
			const FKeyEvent E(FKey(K), FModifierKeysState(), M.GetDefaultInputDevice(), false, 0, 0, 0);
			FSceneViewport* Vp = GEngine->GameViewport->GetGameViewport();
			// (Lambo finish, transforms: under -nullrhi the viewport has no size and drops key events (FSceneViewport::OnKeyDown): the car's
			// pad scenarios hand the key to the player's PlayerInput the way the viewport client would)
			APlayerController* PC = GEngine->GameViewport->GetWorld() ? GEngine->GameViewport->GetWorld()->GetFirstPlayerController() : nullptr;
			// (and in a hidden rendered run too: the same single path for the headless and the rendered runs of those scenarios)
			if (GSlateViewportAlways && PC)
				PC->InputKey(FInputKeyEventArgs(Vp, M.GetDefaultInputDevice(), FKey(K), bDown ? IE_Pressed : IE_Released, 1.f, false, FPlatformTime::Cycles64()));
			else if (bDown) Vp->OnKeyDown(FGeometry(), E); else Vp->OnKeyUp(FGeometry(), E);
			if (bDown && SlateFallbacks++ == 0) UE_LOG(LogRJ, Display, TEXT("RJTEST slate pad: a button was not routed by Slate (no focused widget in an unattended window); sent to the game viewport (FSceneViewport::OnKeyDown, where Slate routes it)"));
		}
	}
	int32 SlateAxisFallbacks = 0;
	void SlateAxis(FGamepadKeyNames::Type K, float V)
	{
		if (!FSlateApplication::IsInitialized()) return;
		IPlatformInputDeviceMapper& M = IPlatformInputDeviceMapper::Get();
		// Lambo finish (transforms): the car's pad scenarios (GSlateViewportAlways) hand every axis sample to the player's PlayerInput the
		// way the viewport client would, exactly once: Slate reports an unbound axis as "not handled" although its value has reached
		// PlayerInput, so a second (fallback) delivery summed two samples (RT read 2.00 in car_relatch). Every other Slate pad scenario
		// keeps the Slate route alone, as before this round
		FSceneViewport* Vp = GEngine && GEngine->GameViewport ? GEngine->GameViewport->GetGameViewport() : nullptr;
		APlayerController* PC = GEngine && GEngine->GameViewport && GEngine->GameViewport->GetWorld() ? GEngine->GameViewport->GetWorld()->GetFirstPlayerController() : nullptr;
		if (GSlateViewportAlways && Vp && PC)
		{
			PC->InputKey(FInputKeyEventArgs(Vp, M.GetDefaultInputDevice(), FKey(K), V, float(FApp::GetDeltaTime()), 1, FPlatformTime::Cycles64()));
			if (SlateAxisFallbacks++ == 0) UE_LOG(LogRJ, Display, TEXT("RJTEST slate pad: the car pad scenario's axes go to PlayerInput once per frame (APlayerController::InputKey)"));
			return;
		}
		FSlateApplication::Get().OnControllerAnalog(K, M.GetPrimaryPlatformUser(), M.GetDefaultInputDevice(), V);
	}
}

void ARJGameMode::FeedSlatePad(ARJCharacter* C, const FRJInput& I, float Dt)
{
	GSlateViewportAlways = IsCarTfPadScenario(Scenario) || Scenario == TEXT("car_relatch");   // (headless car pad runs: the key into PlayerInput)
	// the inverse of ARJPlayerController's pad mapping: robot Move = (LX, LY); jet Move = (LX, -LY) (stick back = nose up);
	// Look = R * rate * dt; triggers = boost / brake; Y = transform; View tap = reset (buttons held 2 frames like a finger)
	using G = FGamepadKeyNames;
	const bool bJet = C->GetMode() == ERJMode::Jet || C->GetMode() == ERJMode::JetBrake;
	URJUserSettings* S = URJUserSettings::Get();
	const float Inv = S->bInvertPadPitch ? -1.f : 1.f;
	SlateAxis(G::LeftAnalogX, I.Move.X);
	SlateAxis(G::LeftAnalogY, bJet ? -I.Move.Y * Inv : I.Move.Y);
	const float Rd = FMath::Max(Dt, 1e-4f);
	SlateAxis(G::RightAnalogX, FMath::Clamp(I.Look.X / (S->PadLookYawRate * Rd), -1.f, 1.f));
	SlateAxis(G::RightAnalogY, FMath::Clamp(-I.Look.Y / (S->PadLookPitchRate * Rd), -1.f, 1.f));   // P55: the controller flips the right stick's Y
	SlateAxis(G::RightTriggerAnalog, I.Boost);
	SlateAxis(G::LeftTriggerAnalog, I.Brake);
	if (I.bTransform && !bSlateY) { SlateBtn(G::FaceButtonTop, true); bSlateY = true; SlateYFrames = 0; }
	else if (bSlateY && ++SlateYFrames >= 2) { SlateBtn(G::FaceButtonTop, false); bSlateY = false; }
	if (I.bReset && !bSlateView) { SlateBtn(G::SpecialLeft, true); bSlateView = true; SlateViewFrames = 0; }
	else if (bSlateView && ++SlateViewFrames >= 2) { SlateBtn(G::SpecialLeft, false); bSlateView = false; }
	static bool bRB = false, bLB = false;
	if ((I.Yaw > 0.5f) != bRB) { bRB = I.Yaw > 0.5f; SlateBtn(G::RightShoulder, bRB); }
	if ((I.Yaw < -0.5f) != bLB) { bLB = I.Yaw < -0.5f; SlateBtn(G::LeftShoulder, bLB); }
	// Lambo finish (A5): the switch press = D-pad Up held 2 frames (no jet scenario sets bSwitchCharEdge: nothing sent there)
	static bool bUp = false; static int32 UpFrames = 0;
	if (I.bSwitchCharEdge && !bUp) { SlateBtn(G::DPadUp, true); bUp = true; UpFrames = 0; }
	else if (bUp && ++UpFrames >= 2) { SlateBtn(G::DPadUp, false); bUp = false; }
}

void ARJGameMode::RunPadTest(ARJCharacter* C, float Dt)
{
	// a real controller's path end to end (Slate -> viewport -> PlayerInput -> ARJPlayerController -> pawn): each step holds
	// its input for Wait s, then checks the effect. Logged as PADTEST <step> OK|FAIL and PADTEST PASS|FAIL n/N.
	struct FStep { const TCHAR* Name; float Wait; };
	static const FStep Steps[] = { {TEXT("place"), 0.5f}, {TEXT("run_forward"), 3.0f}, {TEXT("turn_left"), 2.0f},
		{TEXT("transform_to_jet"), 4.5f}, {TEXT("boost"), 2.0f}, {TEXT("pitch_up"), 1.0f}, {TEXT("pitch_down"), 1.0f}, {TEXT("look_right"), 0.8f},
		{TEXT("look_recentre"), 4.0f}, {TEXT("transform_to_robot"), 20.f}, {TEXT("reset_view_button"), 1.0f} };
	const int32 N = UE_ARRAY_COUNT(Steps);
	if (PadStep >= N) { FRJInput Idle; Idle.bPad = true; FeedSlatePad(C, Idle, Dt); return; }
	PadT += Dt;
	const FString Nm = Steps[PadStep].Name;
	FRJInput I; I.bPad = true;
	if (!bPadDid)
	{
		bPadDid = true; PadT = 0.f;
		if (Nm == TEXT("place")) C->TestPlaceRobot(StreetStart + FVector(0.f, -200000.f, 405.f), 0.f, 0.f);
		PadP0 = C->GetActorLocation(); PadYaw0 = C->GetActorRotation().Yaw; PadV0 = C->GetSpeed(); PadPitch0 = C->WorldAttitude().Pitch;
		if (Nm == TEXT("transform_to_jet") || Nm == TEXT("transform_to_robot")) I.bTransform = true;
		if (Nm == TEXT("reset_view_button")) I.bReset = true;
	}
	const bool bHold = PadT < Steps[PadStep].Wait;
	if (bHold)
	{
		if (Nm == TEXT("run_forward")) I.Move = FVector2D(0.f, 1.f);
		else if (Nm == TEXT("turn_left")) I.Move = FVector2D(-1.f, 0.f);
		else if (Nm == TEXT("transform_to_jet")) I.Move = FVector2D(0.f, (C->GetMode() == ERJMode::Robot || C->GetMode() == ERJMode::Dash) ? 1.f : 0.f);
		else if (Nm == TEXT("boost")) I.Boost = 1.f;
		else if (Nm == TEXT("pitch_up")) I.Move = FVector2D(0.f, 1.f);   // jet: stick back = nose up (FeedSlatePad inverts)
		else if (Nm == TEXT("pitch_down")) I.Move = FVector2D(0.f, -1.f);
		else if (Nm == TEXT("look_right")) I.Look = FVector2D(URJUserSettings::Get()->PadLookYawRate * Dt, 0.f);
	}
	FeedSlatePad(C, I, Dt);
	if (bHold) return;
	bool bOk = false; FString Why;
	const ERJMode M = C->GetMode();
	if (Nm == TEXT("place")) bOk = true;
	else if (Nm == TEXT("run_forward")) { bOk = C->GetVelocity().Size2D() > 1500.f; Why = FString::Printf(TEXT("speed %.0f"), C->GetVelocity().Size2D()); }
	else if (Nm == TEXT("turn_left")) { const float D = FRotator::NormalizeAxis(C->GetActorRotation().Yaw - PadYaw0); bOk = D < -30.f; Why = FString::Printf(TEXT("heading change %.0f deg"), D); }
	else if (Nm == TEXT("transform_to_jet")) { bOk = M == ERJMode::Jet; Why = FString::Printf(TEXT("mode %d"), int32(M)); }
	else if (Nm == TEXT("boost")) { bOk = C->GetSpeed() > PadV0 + 500.f; Why = FString::Printf(TEXT("speed %.0f -> %.0f"), PadV0, C->GetSpeed()); }
	else if (Nm == TEXT("pitch_down")) { bOk = C->WorldAttitude().Pitch < PadPitch0 - 5.f; Why = FString::Printf(TEXT("pitch %.1f -> %.1f"), PadPitch0, C->WorldAttitude().Pitch); }
	else if (Nm == TEXT("pitch_up")) { bOk = C->WorldAttitude().Pitch > PadPitch0 + 5.f; Why = FString::Printf(TEXT("pitch %.1f -> %.1f"), PadPitch0, C->WorldAttitude().Pitch); }
	else if (Nm == TEXT("look_right") || Nm == TEXT("look_recentre"))
	{
		const FVector V = C->GetVelocity();
		const float D = FRotator::NormalizeAxis(C->CameraYaw() - V.Rotation().Yaw);
		bOk = Nm == TEXT("look_right") ? D > 20.f : FMath::Abs(D) < 8.f;
		Why = FString::Printf(TEXT("camera - velocity yaw %.1f deg"), D);
	}
	else if (Nm == TEXT("transform_to_robot")) { bOk = M == ERJMode::Robot || M == ERJMode::Land; Why = FString::Printf(TEXT("mode %d"), int32(M)); }
	else if (Nm == TEXT("reset_view_button")) { bOk = FVector::Dist(C->GetActorLocation(), PadP0) > 10000.f; Why = FString::Printf(TEXT("moved %.0f cm"), FVector::Dist(C->GetActorLocation(), PadP0)); }
	if (bOk) ++PadPass; else ++PadFail;
	Note(FString::Printf(TEXT("PADTEST %s %s (%s)"), *Nm, bOk ? TEXT("OK") : TEXT("FAIL"), *Why));
	++PadStep; bPadDid = false;
	if (PadStep >= N) Note(FString::Printf(TEXT("PADTEST %s %d/%d"), PadFail ? TEXT("FAIL") : TEXT("PASS"), PadPass, N));
}
