// ARJCarCharacter: the car robot's Drive mode (Lambo phase 2A1, SPEC_LAMBO 3.1, 3.10). B2 owns this file.
#include "RJCarCharacter.h"
#include "RobotJetWorld.h"
#include "RJMovement.h"
#include "RJTransformerDef.h"
#include "RJGameConfig.h"
#include "RJClipData.h"
#include "RJTuning.h"
#include "Misc/ScopeExit.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "Camera/CameraComponent.h"
#include "RJAnimInstance.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Engine/OverlapResult.h"
#include "RJFxComponent.h"
#include "RJAudioComponent.h"
#include "RJGameConfig.h"
#include "NiagaraSystem.h"
#include "EngineUtils.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"

ARJCarCharacter::ARJCarCharacter(const FObjectInitializer& OI) : Super(OI)
{
}

static float CarSmooth01(float X);
/** 2B repair: the def defaults when no def is set */
static const FRJCarDef& DefaultCarDef() { static const FRJCarDef D; return D; }

/** 2B repair (critic_2b_world 2, check_2b 2; SPEC_LAMBO 3.2 "street and traffic lights solid for the car"): the city's streetlight and
 *  trafficlight protos carry ONE bounds-sized box (the arm over the road included), so 2B1 left them RJ_Prop (the car drove through
 *  the posts). In a car run (this pawn exists) every instance gets an invisible post-sized box (RJ_PropSolid: blocks the car only;
 *  the robot / jet / camera responses of that profile are RJ_Prop's) and the proto HISMs stop answering the car's channel (no scrape
 *  under the arms). The assets are not changed: the jet's runs never spawn the car pawn (rule J). Once per world. */
// 2B repair 2 (lead D52: sign posts solid for the car like the lamps): the city's signs are merged per 400 m cell (SM_City_Signs_<cell>,
// one bounds-sized box collision each); this table holds one box per sign (a connected component of the source FBX, mesh-local cm).
// Every sign of L_World hangs on a facade 3.45 m or more above the street (no sign reaches the ground: 221 signs, lowest bottom
// 345 cm), so it meets the car only in the air or in a tumble
struct FRJSignBox { const TCHAR* Mesh; float Cx, Cy, Cz, Hx, Hy, Hz; };
static const FRJSignBox GSignBoxes[] = {
#include "RJSignBoxes.inl"
};

static void SpawnCarPoles(UWorld* W)
{
	static TWeakObjectPtr<UWorld> Done;
	if (!W || Done.Get() == W) return;
	Done = W;
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (!Cube) { UE_LOG(LogRJ, Warning, TEXT("car poles: no /Engine/BasicShapes/Cube")); return; }
	struct FPole { const TCHAR* Mesh; float Cx, Hx, Hy, H; };
	// the post at the proto's origin (bounds x from -12 / -18 cm, the arm along +x), post-sized half extents, the proto's height
	static const FPole Poles[2] = { { TEXT("streetlight"), 0.f, 15.f, 15.f, 900.f }, { TEXT("trafficlight"), 0.f, 18.f, 18.f, 680.f } };
	AActor* Host = nullptr; UInstancedStaticMeshComponent* Ism = nullptr;
	auto EnsureIsm = [&]()
	{
		if (Ism) return;
		FActorSpawnParameters Sp; Sp.Name = FName(TEXT("RJ_CarPoles")); Sp.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Host = W->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Sp);
		Ism = NewObject<UInstancedStaticMeshComponent>(Host, TEXT("CarPoles"));
		Host->SetRootComponent(Ism);
		Ism->SetStaticMesh(Cube);
		Ism->SetCollisionProfileName(FName(TEXT("RJ_PropSolid")));
		Ism->SetHiddenInGame(true); Ism->SetVisibility(false); Ism->SetCastShadow(false);
		Ism->ComponentTags.Add(FName(TEXT("RJCarPole")));   // the chase camera's solid-prop sweeps skip the thin posts
		Ism->RegisterComponent();
	};
	int32 N = 0, NComp = 0, NSign = 0, NSignComp = 0;
	TArray<UStaticMeshComponent*> SignComps;
	for (TActorIterator<AActor> It(W); It; ++It)
	{
		TArray<UStaticMeshComponent*> All; It->GetComponents<UStaticMeshComponent>(All);
		for (UStaticMeshComponent* Sc : All)
		{
			if (!Sc || Sc == Ism || !Sc->GetStaticMesh() || Sc->GetCollisionProfileName() != FName(TEXT("RJ_Prop"))) continue;
			if (Sc->GetStaticMesh()->GetName().StartsWith(TEXT("SM_City_Signs_"))) SignComps.Add(Sc);
		}
		TArray<UInstancedStaticMeshComponent*> Comps; It->GetComponents<UInstancedStaticMeshComponent>(Comps);
		for (UInstancedStaticMeshComponent* C : Comps)
		{
			if (!C || C == Ism || !C->GetStaticMesh()) continue;
			const FString Mn = C->GetStaticMesh()->GetName();
			const FPole* Pp = nullptr;
			for (const FPole& Pl : Poles) if (Mn == Pl.Mesh) Pp = &Pl;
			if (!Pp || C->GetCollisionProfileName() != FName(TEXT("RJ_Prop"))) continue;
			EnsureIsm();
			C->SetCollisionResponseToChannel(RJ_ECC_CAR, ECR_Ignore);
			++NComp;
			for (int32 i = 0; i < C->GetInstanceCount(); ++i)
			{
				FTransform T;
				if (!C->GetInstanceTransform(i, T, true)) continue;
				const FTransform Local(FQuat::Identity, FVector(Pp->Cx, 0.f, 0.5f * Pp->H), FVector(2.f * Pp->Hx / 100.f, 2.f * Pp->Hy / 100.f, Pp->H / 100.f));
				Ism->AddInstance(Local * T, true);
				++N;
			}
		}
	}
	for (UStaticMeshComponent* Sc : SignComps)
	{
		const FString Mn = Sc->GetStaticMesh()->GetName();
		int32 K = 0;
		for (const FRJSignBox& B : GSignBoxes)
		{
			if (Mn != B.Mesh) continue;
			EnsureIsm();
			const FTransform Local(FQuat::Identity, FVector(B.Cx, B.Cy, B.Cz), FVector(2.f * B.Hx / 100.f, 2.f * B.Hy / 100.f, 2.f * B.Hz / 100.f));
			Ism->AddInstance(Local * Sc->GetComponentTransform(), true);
			++K;
		}
		if (K > 0) { Sc->SetCollisionResponseToChannel(RJ_ECC_CAR, ECR_Ignore); NSign += K; ++NSignComp; }
	}
	UE_LOG(LogRJ, Display, TEXT("car poles: %d post boxes (RJ_PropSolid, hidden) from %d streetlight / trafficlight HISMs (their RJCar response -> Ignore); %d sign boxes from %d SM_City_Signs tiles"), N, NComp, NSign, NSignComp);
}

void ARJCarCharacter::BeginPlay()
{
	Super::BeginPlay();
	SpawnCarPoles(GetWorld());
	URJMovement* M = RJMove();
	FString Err;
	if (!Def) { UE_LOG(LogRJ, Error, TEXT("ARJCarCharacter %s has no def: Drive uses the default car numbers"), *GetName()); }
	else if (!Def->CheckWheels(Err)) { UE_LOG(LogRJ, Error, TEXT("def %s: car wheels load error: %s"), *Def->GetName(), *Err); }
	else if (Def->Car.Wheels.Num() == 0) { UE_LOG(LogRJ, Error, TEXT("def %s: ARJCarCharacter with no wheels (FRJCarDef.Wheels empty)"), *Def->GetName()); }
	else bWheelsOk = true;
	if (Def)
		for (int32 i = 0; i < 4 && i < Def->Car.Wheels.Num(); ++i)
		{
			M->CarRadius[i] = FMath::Max(Def->Car.Wheels[i].RadiusCm, 1.f) / 100.f;
			M->CarSpinSign[i] = Def->Car.Wheels[i].SpinSignUE;
		}
	M->Car.P = Def ? Def->Car.Model : FRJCarParams();
	// 2A2: the stage bit of each wheel part (stage_hubs.<stage>) for the visible-stage filter of the wheel post-pass
	if (Def)
		for (int32 i = 0; i < 4 && i < Def->Car.Wheels.Num(); ++i)
		{
			PartStageBit[i].Reset();
			for (const FRJWheelPart& Pt : Def->Car.Wheels[i].StageHubs)
				PartStageBit[i].Add(URJClipData::StageBit(FCString::Atoi(*Pt.Stage.ToString())));
		}
	UE_LOG(LogRJ, Display, TEXT("car %s: def %s, wheels ok %d, WB %.4f m, radii %.7f %.7f %.7f %.7f m, spin sign %.0f %.0f %.0f %.0f, Drive capsule %.1f / %.1f"),
		*GetName(), *GetNameSafe(Def), bWheelsOk ? 1 : 0, M->Car.P.WB, M->CarRadius[0], M->CarRadius[1], M->CarRadius[2], M->CarRadius[3],
		M->CarSpinSign[0], M->CarSpinSign[1], M->CarSpinSign[2], M->CarSpinSign[3], Def ? Def->Car.Capsule.X : 87.f, Def ? Def->Car.Capsule.Y : 87.f);
	// 2A fix: the capture interval (the shown-rim cap follows it while -rjshots is on) and the spin-blur rims
	{
		FString ShotDir; float Every = 0.f;
		if (FParse::Value(FCommandLine::Get(), TEXT("rjshots="), ShotDir) && FParse::Value(FCommandLine::Get(), TEXT("rjshotevery="), Every) && Every > 0.f)
			CarShotEvery = Every;
	}
	if (bWheelsOk) SetupBlurRims();
	SetupStageMids();   // Lambo finish (transforms, items 4 / 9): StageFade / LampOn per stage mesh (none on a jet material)
	// phase 2A1: the proxy car has no robot clips (the config's Run slot is empty): it starts straight in Drive
	if (Cfg && !Cfg->Run)
	{
		TestPlaceVehicle(GetActorLocation(), GetActorRotation().Yaw, 0.f);
		UE_LOG(LogRJ, Display, TEXT("car %s: no robot clips in config %s: start in Drive at %s"), *GetName(), *GetNameSafe(Cfg), *GetActorLocation().ToCompactString());
	}
}

void ARJCarCharacter::Tick(float Dt)
{
	Super::Tick(Dt);
	if (Mode != ERJMode::Drive && bInDriveBody) LeaveDrive();
	RJMove()->bCarDrive = Mode == ERJMode::Drive;
	// Lambo finish (transforms): the stage hand-over fades / lamps of this frame's pose, the run-hold after an unfold (A16), the fold's
	// camera blend into the chase rig (item 5: from the fold's first frame to the switch, real time) and any transform camera blend
	TickStageLook();
	TickRunHold(Dt);
	if (Mode == ERJMode::Fold && LastTfMode != ERJMode::Fold && Clock.Clip)
	{
		const URJClipData* C = Clock.Clip;
		const float Sw = C->SwitchT >= 0.f ? C->SwitchT : C->GetLength();
		const float Tk = C->TakeoffTime >= 0.f ? C->TakeoffTime : Clock.T;
		const float Dur = FMath::Max(Tk - Clock.T, 0.f) / FMath::Max(Clock.Rate, 0.05f) + FMath::Max(Sw - FMath::Max(Tk, Clock.T), 0.f);
		StartTfCam(0.f, 1.f, Dur, false);
	}
	TickTfCam(Dt);
	LastTfMode = Mode;
	if (Mode == ERJMode::Drive)
	{
		bInCarTick = true;   // 2B repair: cues / events played below reach THIS row (LastCueNames is copied at the end)
		ON_SCOPE_EXIT { bInCarTick = false; };
		// 2B2: a crash the movement launched in its last step starts here (the hook: the proxy's tumble or the robot's crash)
		if (RJMove()->bCarCrashNew) BeginCarCrash();
		if (Mode != ERJMode::Drive)
		{
			// Lambo finish: the robot's crash took over (BeginCarRobotCrash): no car contact / chassis step this frame; the contact
			// that started it is logged as the proxy's TickContacts logs it (rule 40a: every crash starts at a kind-2 contact)
			URJMovement* Mv = RJMove();
			if (Mv->bCarContactNew)
			{
				Mv->bCarContactNew = false;
				const URJMovement::FCarContact& Cc = Mv->CarContact;
				LastEventNames += FString::Printf(TEXT("car_hit:%d:%.2f:%.1f:%s%s "), Mv->CarContactKind, Mv->CarContactVn, Mv->CarContactAlpha,
					Cc.bPawn ? TEXT("pawn") : (Cc.bTrunk ? TEXT("trunk") : *Cc.Profile.ToString()), Cc.bProbe ? TEXT(":box") : TEXT(":cap"));
			}
			LastCueNames = Audio->PlayedThisFrame;
			TickBlurRims();
			return;
		}
		TickDropContact();
		if (Mode != ERJMode::Drive)
		{
			// Lambo finish: a drop crash went to the robot (TickDropContact -> BeginCarCrash): no ram / contact / chassis step either
			LastCueNames = Audio->PlayedThisFrame;
			TickBlurRims();
			return;
		}
		TickRam();
		TickContacts(Dt);
		if (CarCrashPhase > 0) TickCarCrash(Dt);   // the tumble owns MeshPivot (no chassis / suspension)
		else { TickChassis(Dt); CrashAfterT += Dt; }
		LastCueNames = Audio->PlayedThisFrame;   // 2B1: the cues TickContacts played after the base's copy reach this row too
	}
	TickBlurRims();
}

// 2A fix (SPEC_LAMBO 3.1 / rule 35, check_2a medium 5): the spin-blur rim. One closed cylinder per wheel (the engine's basic
// cylinder: radius 1.01 r, length 1.2 r along the part axle, so it encloses the tyre's tread and both faces), attached to the
// wheel's first stage_hubs part bone at its hub (rotationally symmetric: the bone's spin does not show on it), no collision, no
// shadow, translucent M_WheelBlur with opacity = 0.95 x the blur weight (smoothstep 0.6 .. 1.0 of the cap): it fades in over
// the sharp rim as the shown step reaches the cap, so the strobing sharp rim is covered before it can alias
void ARJCarCharacter::SetupBlurRims()
{
	UStaticMesh* Cyl = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/RobotJet/Car/Proxy/Materials/M_WheelBlur.M_WheelBlur"));
	if (!Cyl || !Mat || !Def) { UE_LOG(LogRJ, Warning, TEXT("car %s: no spin-blur rim (cylinder %d, M_WheelBlur %d)"), *GetName(), Cyl != nullptr, Mat != nullptr); return; }
	for (int32 i = 0; i < 4 && i < Def->Car.Wheels.Num(); ++i)
	{
		const FRJWheel& Wd = Def->Car.Wheels[i];
		if (Wd.StageHubs.Num() == 0) continue;
		const FRJWheelPart& Pt = Wd.StageHubs[0];
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("BlurRim%d"), i));
		C->SetStaticMesh(Cyl);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetCastShadow(false);
		C->SetMobility(EComponentMobility::Movable);
		C->SetupAttachment(GetMesh(), Pt.PartBone);
		const float R = Wd.RadiusCm;
		C->SetRelativeLocation(Pt.PartHubCm);
		C->SetRelativeRotation(FRotationMatrix::MakeFromZ(Pt.PartAxle.GetSafeNormal()).Rotator());
		C->SetRelativeScale3D(FVector(2.02f * R / 100.f, 2.02f * R / 100.f, 1.2f * R / 100.f));
		C->RegisterComponent();
		UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(Mat, this);
		D->SetScalarParameterValue(TEXT("Blur"), 0.f);
		C->SetMaterial(0, D);
		C->SetVisibility(false);
		BlurRims.Add(C); BlurMids.Add(D);
	}
	UE_LOG(LogRJ, Display, TEXT("car %s: %d spin-blur rims (M_WheelBlur)"), *GetName(), BlurRims.Num());
}

void ARJCarCharacter::TickBlurRims()
{
	for (int32 i = 0; i < BlurRims.Num() && i < 4; ++i)
	{
		const float A = (Mode == ERJMode::Drive && bSpinInit) ? BlurW[i] : 0.f;
		BlurRims[i]->SetVisibility(A > 0.002f);
		BlurMids[i]->SetScalarParameterValue(TEXT("Blur"), 0.95f * A);
	}
}

void ARJCarCharacter::EnterDrive(float Speed)
{
	URJMovement* M = RJMove();
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	UCapsuleComponent* Cap = GetCapsuleComponent();
	const float OldHalf = Cap->GetUnscaledCapsuleHalfHeight();
	// 2B1 (SPEC_LAMBO 3.2): the Drive capsule is RJ_CarPawn (object type RJCar: RJ_RobotPawn's responses; props, water and
	// parapets opt in per profile)
	if (!M->TryResize(Car.Capsule.X, Car.Capsule.Y, TEXT("RJ_CarPawn")))
	{
		UE_LOG(LogRJ, Warning, TEXT("car %s: Drive capsule %.1f / %.1f overlaps at %s: set anyway"), *GetName(), Car.Capsule.X, Car.Capsule.Y, *GetActorLocation().ToCompactString());
		Cap->SetCapsuleSize(Car.Capsule.X, Car.Capsule.Y, true);
		Cap->SetCollisionProfileName(TEXT("RJ_CarPawn"));
	}
	// 2B1: the body box probe: the measured body's length and width; from 0.5 cm under the kerb step height (the capsule floats ~2 cm:
	// a 30 cm kerb clears it, a 35 cm one meets it 3 cm deep; at MaxStepHeight + 2 a 35 cm kerb slipped under it, l2b1s4) to 6 cm
	// under the roof
	{
		const float Bot = Car.MaxStepHeight - 0.5f, Top = FMath::Max(2.f * Car.BodyHalfCm.Z - 6.f, Bot + 20.f);
		M->CarBoxHalf = FVector(Car.BodyHalfCm.X, Car.BodyHalfCm.Y, 0.5f * (Top - Bot));
		M->CarBoxZ = 0.5f * (Top + Bot);
		M->CarBoxTilt = FQuat::Identity;
	}
	M->CarWater = 0; M->CarScrape = 0.f; M->CarStepDz = 0.f; M->bCarContactNew = false; M->bCarSliding = false; M->bCarTookOff = false;
	M->CarVelN = FVector::ZeroVector; M->bCarCreaseNew = false; M->bCarCreaseCrash = false;
	// 2B2: the def's crash / ram numbers (A17, A7, A4); no crash in progress
	M->CarCrashLaunchK = Car.CarCrashLaunchK; M->CarFatalLandVz = Car.CarFatalLandVz; M->bCarRam = Car.bCarRam;
	M->RamMinSpeed = Car.RamMinSpeed; M->RamLossLo = Car.RamLossLo; M->RamLossHi = Car.RamLossHi; M->RamLossHiSpeed = Car.RamLossHiSpeed;
	M->RamWallSpeed = Car.RamWallSpeed;
	M->bCarCrash = false; M->bCarCrashNew = false; M->bCarDropPending = false; M->bCarRamNew = false;
	CarCrashPhase = 0; CrashAng = CrashW = CrashLift = 0.f;
	Heave = HeaveV = 0.f; HeaveBase = HeaveDyn = HeaveDynV = 0.f; LandEaseT = -1.f; AirPitch = 0.f; bWasAir = false; ScrapeT = 0.f; bInWater = bWaterDeep = bUnfoldReqLogged = false;
	WaterDepthM = 0.f; ScrapeProfile = NAME_None; JoltP = JoltPV = JoltR = JoltRV = 0.f; CamShakeAmp = 0.f;
	if (OldHalf > Car.Capsule.Y && M->IsMovingOnGround()) M->SweepVertical(-(OldHalf - Car.Capsule.Y));   // the bottom stays on the ground
	GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -Car.Capsule.Y));   // the car's root (its ground) = the Drive capsule's bottom
	M->MaxStepHeight = Car.MaxStepHeight;
	M->SetWalkableFloorAngle(Car.WalkableDeg + 0.1f);   // 2B repair 3: a face AT 60 deg is a floor (its normal z reads 0.49999997 .. 0.5 in float; D52 "up to 60")
	// 2B repair 3 (r3s2: the car could not stand on the 60 deg face): the floor hit of the round base lies r sin a off the centre, past
	// the perch radius (r - PerchRadiusThreshold) from ~28 deg on, so the engine checks the floor with the smaller perch sphere, which
	// stands PerchRadiusThreshold / cos a above a face the full sphere touches (80 cm at 60 deg) and finds it only within MaxStepHeight +
	// PerchAdditionalHeight (+ the 2.4 cm floor band): at the steepest floor (WalkableDeg + 0.1) that needs
	// PerchRadiusThreshold / cos(a) - MaxStepHeight + 2.4 (52.6 cm with 40 / 60.1 deg / 30; the engine's 40 reached 45 deg, not 60)
	M->PerchAdditionalHeight = FMath::Max(40.f, M->PerchRadiusThreshold / FMath::Cos(FMath::DegreesToRadians(Car.WalkableDeg + 0.1f)) - M->MaxStepHeight + 2.4f + 2.f);
	// 2A fix: the Drive body is a sphere-capsule (radius = half height): its floor checks use the ROUND base. With the robot's flat
	// base (URJMovement's constructor) the capsule stands r tan(slope) too high on a slope (31.5 cm at 20 deg: car_slope_ramp's
	// tyres hung 15-20 cm above the ramp at the travel stop); with the round base, the chassis plane turned about the capsule
	// centre puts the root on the slope again (r / cos - r (cos^2 + sin^2) / cos = 0). Flat ground: the same contact.
	M->bUseFlatBaseForFloorChecks = false;
	M->Car = FRJCarModel();
	M->Car.P = Car.Model;
	M->Car.VL = Speed / 100.f;
	M->Car.Rpm = Car.Model.RpmIdle;
	for (int32 g = 0; g < Car.Model.GearTop.Num() && g < Car.Model.GearCount; ++g)
	{
		M->Car.Gear = g + 1;
		if (M->Car.VL < Car.Model.GearTop[g] * Car.Model.GearUp) break;
	}
	EngLastGear = M->Car.Gear;   // Lambo finish (item 6): the gear the car enters Drive in is no shift
	M->bCarDrive = true;
	M->CarTh = M->CarBr = M->CarSt = 0.f; M->bCarHb = false;
	M->LockedSpeed = -1.f; M->SteerScale = 1.f; M->bZeroBraking = false; M->FallGravityScale = 1.f; M->bFallDrag = false;
	M->FallSteer = FVector::ZeroVector; M->LandLead = 0.f; M->bSteerKeepsSpeed = false; M->AirBrakeDecel = 0.f; M->bDiveEntry = false;
	bFoldPending = false; bReverseQueued = false; bHoldFacing = false; bAirWallHold = false; bLandLoco = false; bWallStagger = false;
	bAfterburner = false;
	Mode = ERJMode::Drive; ModeTime = 0.f;
	PlayClip(ClipFor("JetPose"), 0.f, 1.f, true, 0.f);   // the car pose (the config's jet_pose slot = A_CarPose)
	PivotOffset = FVector::ZeroVector;
	MeshPivot->SetRelativeLocation(PivotOffset);
	MeshPivot->SetRelativeRotation(FQuat::Identity);
	Att = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion();
	Aim = Att.GetForwardVector();
	CamBlend = 1.f; CamBlendDur = 0.f; CamRot = FRotator(-10.f, GetActorRotation().Yaw, 0.f); bJetCamInit = false;
	bInDriveBody = true;
	// 2A2: wheels, suspension and chassis start settled; the chase camera starts behind the body
	// the model restarts its spin at 0 (M->Car reset above): the shown rim keeps its angle and advances from there (no jump)
	for (int32 i = 0; i < 4; ++i) SpinPrev[i] = M->Car.Spin[i];
	bSpinInit = true; BlurA = 0.f; bChassisInit = false; SteerVis = SteerSlideB = 0.f; bCarCamAccInit = false; bJumpCam = false; bCamHoldAfterCrash = false;
	for (int32 i = 0; i < 4; ++i)
	{
		Travel[i] = TravelV[i] = TravelWant[i] = TravelWantPrev[i] = 0.f; ShownStepDeg[i] = TrueStepDeg[i] = 0.f;
		bGroundHit[i] = false;   // the traces of the old place are stale: the chassis and travel wait for the next ones
	}
	bTravelInit = false;
	GPitch = GRoll = SuspP = SuspPV = SuspR = SuspRV = 0.f; PrevVL = M->Car.VL;
	bCarCamInit = false;
}

void ARJCarCharacter::LeaveDrive()
{
	URJMovement* M = RJMove();
	const URJTuning& T = Tu();
	M->bCarDrive = false;
	M->MaxStepHeight = T.StepHeight;
	M->SetWalkableFloorAngle(T.WalkableDeg);
	M->bUseFlatBaseForFloorChecks = true;   // the robot's (URJMovement constructor)
	M->PerchAdditionalHeight = 40.f;   // 2B repair 3: the engine default the robot uses (the car raised it for its 60 deg floors)
	GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -CapsuleHalf()));
	// 2B1: back to the robot's profile when the leaving mode kept the car's (the robot / jet TryResize sites set their own)
	if (GetCapsuleComponent()->GetCollisionProfileName() == FName(TEXT("RJ_CarPawn"))) GetCapsuleComponent()->SetCollisionProfileName(TEXT("RJ_RobotPawn"));
	M->CarWater = 0; M->CarScrape = 0.f; M->CarBoxTilt = FQuat::Identity;
	Heave = HeaveV = HeaveBase = HeaveDyn = HeaveDynV = 0.f;
	M->bCarCrash = false; M->bCarCrashNew = false; M->bCarDropPending = false; CarCrashPhase = 0; CrashRecoverS = 0.f;   // 2B2
	bInDriveBody = false;
}

void ARJCarCharacter::TestPlaceVehicle(const FVector& Loc, float Yaw, float Speed)
{
	URJMovement* M = RJMove();
	SetActorLocationAndRotation(Loc, FRotator(0.f, Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	M->SetMovementMode(MOVE_Falling);
	EnterDrive(Speed);
	// on the ground under Loc (the capsule bottom 1 cm above it); no ground below: a falling car
	FVector Gp;
	const float Gd = M->GroundDistance(100000.f, &Gp);
	if (Gd < 100000.f)
	{
		SetActorLocation(GetActorLocation() - FVector(0.f, 0.f, Gd - 1.f), false, nullptr, ETeleportType::TeleportPhysics);
		M->SetMovementMode(MOVE_Walking);
	}
	M->Velocity = FRotator(0.f, Yaw, 0.f).Vector() * Speed;
	bTeleportLog = true;
	bRunHold = false; bCruise = false; bTfCam = false; bCarAirUnfold = false; bCarGroundUnfold = false; bFoldLandPending = false;   // Lambo finish
	LastEventNames += CrashLawToken();   // Lambo finish: the run's crash / ram law constants for rules_car_crash.py (40b, ram)
}

void ARJCarCharacter::SwitchToVehicle()
{
	// phase 2A1: Drive at the fold's locked speed (3.6 item 3's ground hand-over and the A_FoldDrive clips are phase 4)
	// lambo_ingame_v0: the r8B jump-fold ends in the AIR (centroid = AirCentroidZ above the root = the capsule centre); the Drive
	// capsule puts the root at its bottom (the car pose's centroid 58 cm above it): the capsule moves up by the difference so the
	// visible car does not drop at the switch, then it falls and lands rolling (Landed)
	const bool bAir = !RJMove()->IsMovingOnGround();
	// Lambo finish (transforms, item 7): the events this last fold frame crossed (the `lock` on the clip's last key) fire before the car
	// pose replaces the clip
	const bool bFromFold = Mode == ERJMode::Fold;
	if (bFromFold) FlushClipEnd();
	const FVector C0 = CentroidWorld();
	EnterDrive(GetVelocity().Size2D());
	// Lambo finish (items 2 / 10): the fold's own touchdown keeps the speed and plays car_fold_land (A14); on the pad the car holds its
	// speed until a trigger press or CruiseHoldTime s (A2)
	if (bFromFold)
	{
		bFoldLandPending = bAir; FoldLandV = EntrySpeedH; FoldSwitchT = WorldTime; bCamSlopeEaseNext = bAir;
		bCruise = Def && Def->bCruiseAfterFold; CruiseT = 0.f; CruiseV = GetVelocity().Size2D();
		LastEventNames += FString::Printf(TEXT("car_fold_switch:%.1f:%.1f:%d "), GetVelocity().Size2D(), EntrySpeedH, bAir ? 1 : 0);
	}
	if (FirstFoldT < 0.f) { FirstFoldT = WorldTime; LastEventNames += TEXT("car_first_fold "); }   // Lambo finish (A19 bAutoCarCard: the car card)
	if (bAir)
	{
		const float Dz = float(C0.Z - CentroidWorld().Z);
		if (Dz > 0.5f && Dz < 400.f) RJMove()->SweepVertical(Dz);
		UE_LOG(LogRJ, Display, TEXT("car %s: fold -> Drive in the air at vh %.0f vz %.0f (capsule up %.1f cm, centroid kept)"), *GetName(), GetVelocity().Size2D(), GetVelocity().Z, Dz);
	}
	AbsorbJump(C0);   // Lambo finish (transforms): whatever the sweep left (a blocked sweep, the centroid's xy) eases out (rule 29)
	if (bReverseQueued) { bReverseQueued = false; }
}

void ARJCarCharacter::TickVehicle(float Dt)
{
	if (Mode != ERJMode::Drive) { Super::TickVehicle(Dt); return; }
	URJMovement* M = RJMove();
	// C8 (SPEC_LAMBO 3.4): the controller's bCar map / the car bots fill Boost = throttle (RT / W), Brake = brake-then-reverse
	// (LT / S), Move.X = steer (left stick X / A D), Yaw > 0.5 = handbrake (RB / Space)
	M->CarTh = FMath::Clamp(In.Boost, 0.f, 1.f);
	M->CarBr = FMath::Clamp(In.Brake, 0.f, 1.f);
	M->CarSt = FMath::Clamp(In.Move.X, -1.f, 1.f);
	M->bCarHb = In.Yaw > 0.5f;
	// Lambo finish (transforms, item 10, A2 cruise-hold, 3.4): after a fold on the pad (the run is on the stick, the car throttles on RT)
	// the car holds its speed until the first trigger press (a trigger held from before the fold reads 0 until released: A15) or
	// CruiseHoldTime s; the keyboard carries over by itself (W is run and throttle)
	if (bCruise)
	{
		CruiseT += Dt;
		const bool bTrig = In.Boost > 0.05f || In.Brake > 0.05f;
		const float HoldT = Def ? Def->CruiseHoldTime : 3.f;
		if (!In.bPad || bTrig || CruiseT >= HoldT || CarCrashPhase > 0)
		{
			bCruise = false;
			LastEventNames += FString::Printf(TEXT("car_cruise_end:%s:%.3f "), !In.bPad ? TEXT("kb") : (bTrig ? TEXT("trigger") : (CruiseT >= HoldT ? TEXT("time") : TEXT("crash"))), CruiseT);
		}
		else
		{
			// the throttle that cancels drag, rolling resistance and the engine brake at this speed (3.1), + a gentle pull to the speed
			const FRJCarParams& P = M->Car.P;
			const float Vms = FMath::Max(M->Car.VL, 0.f);
			const float Need = P.KDrag * Vms * Vms + P.ARoll + P.AEngBrake;
			const float Avail = FMath::Min(P.ATrac, P.PM / FMath::Max(Vms, 1.f)) + P.AEngBrake;
			M->CarTh = FMath::Clamp(Need / FMath::Max(Avail, 0.1f) + 0.5f * (CruiseV / 100.f - Vms), 0.f, 1.f);
			M->CarBr = 0.f;
		}
	}
	// the shown attitude: the body yaw (the 3.1 suspension pitch / roll on MeshPivot is 2A2)
	Att = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion();
	Aim = Att.GetForwardVector();
	// Lambo finish (A15, 3.8): an unfold press is taken only after UnfoldMinDriveTime in Drive (jet 0.05 s)
	if (In.bTransform && ModeTime <= (Def ? Def->UnfoldMinDriveTime : 0.25f))
	{
		LastEventNames += TEXT("car_unfold_early ");
	}
	else if (In.bTransform)
	{
		// lambo_ingame_v0: the press unfolds on the ground (A_UnfoldRun -> the robot running); Lambo finish (item 3, contract 3): in the
		// air A_UnfoldFall into the falling robot; in a crash it is ignored
		if (M->IsMovingOnGround() && CarCrashPhase == 0 && Def && (Def->UnfoldRunL || Def->UnfoldRunR)) { RequestUnfold(); return; }
		if (!M->IsMovingOnGround() && CarCrashPhase == 0 && !M->bCarCrash)
		{
			PipT = WorldTime; Audio->PlayCue("ack_unfold"); PressPitch = WorldAttitude().Pitch;
			if (StartAirUnfold()) return;
		}
		if (WorldTime - UnfoldNoteT > 1.f)
		{
			UnfoldNoteT = WorldTime;
			UE_LOG(LogRJ, Display, TEXT("car %s: unfold press ignored (ground %d, crash %d, unfold clips %d)"), *GetName(), M->IsMovingOnGround() ? 1 : 0,
				CarCrashPhase, (Def && (Def->UnfoldRunL || Def->UnfoldRunR)) ? 1 : 0);
		}
	}
}

// ---- lambo_ingame_v0: the ground unfold (Drive -> A_UnfoldRun_L / _R -> the robot running) ----
bool ARJCarCharacter::StartGroundUnfold()
{
	URJMovement* M = RJMove();
	const URJTuning& T = Tu();
	if (!Def || Mode != ERJMode::Drive || !M->IsMovingOnGround()) return false;
	URJClipData* C = bCarUnfoldNextL ? (Def->UnfoldRunL ? Def->UnfoldRunL.Get() : Def->UnfoldRunR.Get()) : (Def->UnfoldRunR ? Def->UnfoldRunR.Get() : Def->UnfoldRunL.Get());
	if (!C) return false;
	const FVector Fwd = FRotator(0.f, GetActorRotation().Yaw, 0.f).Vector();
	const float V0 = FMath::Max(float(FVector::DotProduct(GetVelocity(), Fwd)), 0.f);
	// Lambo finish (transforms): the chassis attitude shown at the press (A8 suspension / ground plane on MeshPivot) and the visible
	// centroid: the unfold eases the attitude out (rule 32 / 4.5: no MeshPivot step on the press frame) and absorbs the body's place
	const FRotator PivotRot0 = MeshPivot->GetRelativeRotation();
	const FVector C0 = CentroidWorld();
	const FRotator CamRot0 = CarCamRot; const FVector CamAt0 = CarCamAt; const float Fov0 = CarCamFovNow;
	// the robot capsule, its bottom kept on the ground (TryResize lifts a growing capsule); no room: the car stays in Drive
	if (!M->TryResize(T.CapsuleRadius, T.CapsuleHalfHeight, TEXT("RJ_RobotPawn")))
	{
		UE_LOG(LogRJ, Display, TEXT("car %s: no room for the robot capsule (%.0f / %.0f) here: stays in Drive"), *GetName(), T.CapsuleRadius, T.CapsuleHalfHeight);
		return true;
	}
	LeaveDrive();
	bCarUnfoldNextL = !bCarUnfoldNextL;
	const float Carrier = FMath::Max(C->CarrierSpeed, 1.f);
	// Lambo finish (transforms, J2 / J3, rule 33): the speed is KEPT from the press to the first foot strike (the clip's rate follows it,
	// 0.6-1.6 x its carrier); above UnfoldRollFactor x the run speed the foot strike hands over to the friction roll chain (3.7); v0
	// eased it to the run speed (16.0 -> 13.1 m/s and 40 -> 16 m/s in 0.6 s)
	CarUnfoldV0 = V0;
	CarUnfoldVRun = FMath::Max(T.RunSpeed, T.RunBandMin);
	LocoSpeedS = V0;   // (the locomotion's smoothed speed starts from the unfold's, not from the last run before the fold)
	SnapLocoW(0.f, 1.f);   // (the run's weights for the roll chain's get-up; EndCarGroundUnfold sets the speed's own mix)
	bCarUnfoldRoll = V0 > (Def ? Def->UnfoldRollFactor : 1.1f) * T.RunSpeed;
	CarUnfoldStrikeT = C->EventTime(TEXT("foot_strike"), -1.f);
	CarUnfoldEndPhase = (C == Def->UnfoldRunL.Get()) ? float(Def->UnfoldRunEndPhase.X) : float(Def->UnfoldRunEndPhase.Y);
	bCarGroundUnfold = true; bReverseQueued = false; bFoldPending = false;
	SetActorRotation(FRotator(0.f, GetActorRotation().Yaw, 0.f));
	CarUnfoldPivot = FRotator(PivotRot0.Pitch, 0.f, PivotRot0.Roll);
	Att = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion() * CarUnfoldPivot.Quaternion(); UnfoldStartAtt = Att;
	M->SetMovementMode(MOVE_Walking);
	M->bRobotDrive = true; M->bZeroBraking = true; M->FallGravityScale = 1.f; M->bFallDrag = false; M->FallSteer = FVector::ZeroVector;
	M->LandLead = 0.f; M->AirBrakeDecel = 0.f; M->bDiveEntry = false;
	M->LockedSpeed = CarUnfoldV0; M->DesiredSpeed = CarUnfoldV0; M->DesiredDir = Fwd; M->SteerScale = 0.f;
	M->Velocity = Fwd * CarUnfoldV0;
	PivotOffset = FVector::ZeroVector;
	MeshPivot->SetRelativeLocation(PivotOffset);
	MeshPivot->SetRelativeRotation(CarUnfoldPivot);
	PlayClip(C, 0.f, FMath::Clamp(CarUnfoldV0 / Carrier, 0.6f, 1.6f), false, 0.f);
	AbsorbJump(C0);   // the suspension heave / capsule switch residual eases out (rule 8)
	// item 5: the camera from the chase rig (its last pose, relative to the clip's visible centroid) back to the robot rig in real time,
	// over the unfold to its first foot strike
	if (FMath::IsFinite(CamAt0.X)) { TfCamRel = CamAt0 - CentroidWorld(); TfCamRot = FRotator(CamRot0.Pitch + 6.f - CarCamLookUp, CamRot0.Yaw, 0.f); TfCamRelPitch = -6.f + CarCamLookUp; TfCamFov = Fov0; }
	{
		const float Rate = FMath::Clamp(CarUnfoldV0 / Carrier, 0.6f, 1.6f);
		const float Ts = C->EventTime(TEXT("foot_strike"), C->EventTime(TEXT("run_ok"), C->GetLength()));
		StartTfCam(1.f, 0.f, FMath::Max(Ts / Rate, 0.5f), true);
	}
	SetMode(ERJMode::Unfold);
	// item 7: the unfold's lock cue when the robot stage is fully in (the end of the clip's last swap), unless the clip has a `reach`
	UnfoldLockT = -1.f; bUnfoldLockDone = false;
	if (C->EventTime(TEXT("reach"), -1.f) < 0.f)
	{
		const float L = C->GetLength();
		for (const FRJStageInterval& S : C->StageOn) if (S.T1 < L - 1e-3f) UnfoldLockT = FMath::Max(UnfoldLockT, S.T1);
	}
	// item 10 (A16): the run-hold, armed for the robot's first run frames (none at or below walk speed)
	bRunHold = Def->bRunHoldAfterUnfold && V0 > T.WalkSpeed; RunHoldT = 0.f; RunHoldV = FMath::Min(V0, CarUnfoldVRun); RunHoldDir = Fwd; bRunHoldCentred = false;
	bCruise = false;
	LastEventNames += FString::Printf(TEXT("car_unfold_start:%s:%.1f:%d:%.3f "), *C->ClipName.ToString(), V0, bCarUnfoldRoll ? 1 : 0, UnfoldLockT);
	UE_LOG(LogRJ, Display, TEXT("car %s: ground unfold %s at v %.0f cm/s (roll chain %d, run %.0f, end phase %.3f, lock t %.3f)"), *GetName(), *C->ClipName.ToString(), CarUnfoldV0,
		bCarUnfoldRoll ? 1 : 0, CarUnfoldVRun, CarUnfoldEndPhase, UnfoldLockT);
	return true;
}

void ARJCarCharacter::TickUnfold(float Dt)
{
	if (bCarAirUnfold)
	{
		// Lambo finish (item 3): the air unfold: gravity on, the facing = the travel heading; the press attitude: roll eases out, a
		// nose-up pitch eases down, a nose-down pitch holds to the reach pose (rule 32: never a rise without input; the fall rights it)
		URJMovement* M = RJMove();
		M->FallGravityScale = 1.f; M->bFallDrag = false; M->FallSteer = FVector::ZeroVector;
		const float t = Clock.T;
		CarUnfoldPivot.Roll = FMath::FInterpConstantTo(CarUnfoldPivot.Roll, 0.f, Dt, 120.f);
		if (CarUnfoldPivot.Pitch > 0.f) CarUnfoldPivot.Pitch = FMath::FInterpConstantTo(CarUnfoldPivot.Pitch, 0.f, Dt, 60.f);
		const float Yaw = AirFacingYaw(Dt);
		SetActorRotation(FRotator(0.f, Yaw, 0.f));
		Att = FRotator(CarUnfoldPivot.Pitch, Yaw, CarUnfoldPivot.Roll).Quaternion();
		if (t >= UnfoldReachT) UpdateLandLead(); else M->LandLead = 0.f;
		if (In.bTransform && !bReverseQueued && ModeTime > 0.05f) { bReverseQueued = true; PipT = WorldTime; Audio->PlayCue("ack_fold"); }
		if (bReverseQueued && t >= UnfoldSoloT) { bReverseQueued = false; bCarAirUnfold = false; EnterFall(true); RequestFold(); return; }
		if (Clock.bFinished) { bCarAirUnfold = false; EnterFall(true); }
		return;
	}
	if (!bCarGroundUnfold) { Super::TickUnfold(Dt); return; }
	URJMovement* M = RJMove();
	URJClipData* C = Clock.Clip;
	if (!C) { EndCarGroundUnfold(); return; }
	// Lambo finish (transforms, J2 / J3, rule 33): the press speed is held (the clip plays at its rate) to the first foot strike
	const float V = CarUnfoldV0;
	const FVector Fwd = FRotator(0.f, GetActorRotation().Yaw, 0.f).Vector();
	M->bRobotDrive = true; M->bZeroBraking = true;
	M->LockedSpeed = V; M->DesiredSpeed = V; M->DesiredDir = Fwd; M->SteerScale = 0.f;
	Clock.Rate = FMath::Clamp(V / FMath::Max(C->CarrierSpeed, 1.f), 0.6f, 1.6f);
	// the chassis attitude of the press eases out at <= 2.4 deg/s (0.04 deg per 60 fps frame: rule 32's pitch never steps up)
	CarUnfoldPivot.Pitch = FMath::FInterpConstantTo(CarUnfoldPivot.Pitch, 0.f, Dt, 2.4f);
	CarUnfoldPivot.Roll = FMath::FInterpConstantTo(CarUnfoldPivot.Roll, 0.f, Dt, 2.4f);
	Att = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion() * CarUnfoldPivot.Quaternion();
	// item 7: the lock cue once the robot stage is fully in (the clip has no `reach`)
	if (UnfoldLockT >= 0.f && !bUnfoldLockDone && Clock.T >= UnfoldLockT)
	{
		bUnfoldLockDone = true;
		CarCue(TEXT("unfold_lock"), NAME_None, 1.f);
		LastEventNames += TEXT("unfold_lock ");
	}
	// 3.8: one press during the unfold queues one reverse (the in-stride fold once the robot runs)
	if (In.bTransform && !bReverseQueued && ModeTime > 0.05f) { bReverseQueued = true; PipT = WorldTime; Audio->PlayCue("ack_fold"); }
	// 3.7 (J3): above UnfoldRollFactor x the run speed the first foot strike enters the friction roll chain at the held speed
	if (bCarUnfoldRoll && CarUnfoldStrikeT >= 0.f && Clock.T >= CarUnfoldStrikeT)
	{
		const FRJClipClock Uc = Clock;
		bCarGroundUnfold = false;
		M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 1.f;
		bFallFromUnfold = true; bReverseQueued = false;
		M->LastLandOvershoot = 0.f; M->LastLeadDrop = 0.f;
		const FVector Vel(M->Velocity.X, M->Velocity.Y, 0.f);
		LastEventNames += FString::Printf(TEXT("car_unfold_roll:%.1f:%.4f "), Vel.Size(), Uc.T);
		BeginLanding(Vel);
		bClockFresh = false;   // started in the actor tick after this frame's clock advance: the next frame advances it normally
		return;
	}
	// the clip's last A_Run cycle starts at run_ok: hand over to the run there (same phase, the player steers again)
	if (Clock.T >= C->EventTime(TEXT("run_ok"), C->GetLength()) || Clock.bFinished)
	{
		const bool bRev = bReverseQueued;
		EndCarGroundUnfold();
		if (bRev) { bReverseQueued = false; bRunHold = false; RequestFold(); }
	}
}

void ARJCarCharacter::EndCarGroundUnfold()
{
	URJMovement* M = RJMove();
	bCarGroundUnfold = false;
	M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 1.f;
	LocoPhase = FMath::Fmod(FMath::Max(CarUnfoldEndPhase, 0.f), 1.f);
	// Lambo finish (transforms): the locomotion blend snapped to this speed's walk / run mix (a car that never ran kept the idle weights
	// and a 0 m/s smoothed speed: the first frames showed the idle, then a walk mix at 15 m/s; rule 23's weight step)
	{
		const URJTuning& T = Tu();
		const float Vh = GetVelocity().Size2D();
		LocoSpeedS = Vh;
		const float X = FMath::Clamp((Vh - T.WalkBandMax) / FMath::Max(T.RunBandMin - T.WalkBandMax, 1.f), 0.f, 1.f);
		SnapLocoW(0.f, X * X * (3.f - 2.f * X));
	}
	const FVector C0 = CentroidWorld();
	SetMode(ERJMode::Robot);
	URJClipData* Run = ClipFor("Run");
	PlayClip(Run, Run ? LocoPhase * Run->GetLength() : 0.f, 1.f, true, 0.1f);
	AbsorbJump(C0);
	UE_LOG(LogRJ, Display, TEXT("car %s: ground unfold done: robot running at %.0f cm/s, run phase %.3f"), *GetName(), GetVelocity().Size2D(), LocoPhase);
}

float ARJCarCharacter::AirFoldEntry(const URJClipData* C) const
{
	if (!C) return 0.f;
	return FMath::Max(C->EventTime(TEXT("fold_start"), FMath::Max(C->TakeoffTime, 0.f)), 0.f);
}

// ---- Lambo phase 2A2: wheels, suspension, chassis (SPEC_LAMBO 2.7, 3.1) ----
static float CarSmooth01(float X) { X = FMath::Clamp(X, 0.f, 1.f); return X * X * (3.f - 2.f * X); }
static int32 WheelK(const FRJWheel& W) { return W.KSpokes > 0 ? W.KSpokes : 40; }   // rim_symmetry, unknown -> 40 (2.7)

// 2B1: the tyre's rolling contact with the ground's PROFILE along the car (a kerb edge, a crease), not just the point under the hub:
// ground samples at x = s R ahead of the hub (s -0.9 .. 0.9, 9 of them); the hub must stand at max_s(ground(s) + sqrt(R^2 - (s R)^2)) to clear
// every one (a wheel rolling over a step rises on the arc as it meets the edge), and the tyre's clearance is
// min_s(hub z - sqrt(R^2 - (s R)^2) - ground(s)) (= hub - R - ground on flat ground, as before)
// 2B repair 3 (D54: faces up to 60 deg): Up = how far above the hub the ground traces start. The hubs are taken on the UNTURNED body
// (the chassis pose is applied after), so on a face of slope a the ground under a hub 1.36 m ahead of the pivot is 1.36 tan a above
// its level: at 45 deg the front hub sat 63 cm under the face and the 60 cm start began inside it (the front tyre at its stop).
// TyreUp: 60 cm + 1.5 m x tan(the floor's slope) (60 on level ground, as before; 210 at 45 deg, 320 at 60)
static float TyreUp(const FVector& FloorN) { return FloorN.Z > 0.3f ? FMath::Min(60.f + 150.f * FMath::Sqrt(FMath::Max(1.f - FloorN.Z * FloorN.Z, 0.f)) / FloorN.Z, 400.f) : 60.f; }
// TyreDown: how far under the unturned hub its ground may lie (200 cm on level ground, as before; the rear hub of the unturned body
// stands 1.36 tan a + ... above a face: 285 cm at 60 deg, so the 200 cm sanity limit dropped the rear contacts there and froze the heave)
static float TyreDown(const FVector& FloorN) { return FloorN.Z > 0.3f ? FMath::Min(200.f + 300.f * FMath::Sqrt(FMath::Max(1.f - FloorN.Z * FloorN.Z, 0.f)) / FloorN.Z, 800.f) : 200.f; }
static constexpr float TyreFloorMinZ = 0.4985f;   // cos 60.1 deg: faces up to 60 deg are floors (WalkableDeg + 0.1, D52)
static bool TyreProfile(const UWorld* W, const FCollisionQueryParams& Q, const FVector& Hub, const FVector& Fwd, float R, float& OutHubZ, float& OutGap, float Up = 60.f, FVector* OutN = nullptr)
{
	// (2B repair 3: OutN = the ground normal where the hub height is set: the travel's slope factor is the ground under THIS tyre)
	static const float S[9] = { -0.9f, -0.675f, -0.45f, -0.225f, 0.f, 0.225f, 0.45f, 0.675f, 0.9f };
	bool bAny = false; OutHubZ = -1e9f; OutGap = 1e9f;
	FVector NLast = FVector::UpVector;
	auto Ground = [&](float Sk, float& Z) -> bool
	{
		const FVector P = Hub + Fwd * (Sk * R);
		FHitResult H;
		if (!W->LineTraceSingleByChannel(H, P + FVector(0.f, 0.f, Up), P - FVector(0.f, 0.f, R + 400.f + FMath::Max(Up - 60.f, 0.f) * 2.f), RJ_ECC_GROUND, Q)) return false;
		if (H.ImpactNormal.Z < TyreFloorMinZ) return false;   // a steep face met from above (a ramp's overhanging end) is no floor for the tyre
		Z = float(H.ImpactPoint.Z); NLast = H.ImpactNormal;
		return true;
	};
	auto Take = [&](float Sk, float Z, const FVector& Nk)
	{
		const float Arc = FMath::Sqrt(FMath::Max(R * R * (1.f - Sk * Sk), 0.f));
		if (Z + Arc > OutHubZ && OutN) *OutN = Nk;
		OutHubZ = FMath::Max(OutHubZ, Z + Arc);
		OutGap = FMath::Min(OutGap, float(Hub.Z) - Arc - Z);
		bAny = true;
	};
	float Zs[9]; bool Hs[9]; FVector Ns[9];
	for (int32 k = 0; k < 9; ++k) { Hs[k] = Ground(S[k], Zs[k]); Ns[k] = NLast; if (Hs[k]) Take(S[k], Zs[k], Ns[k]); }
	// a step edge between two samples (a kerb: the ground jumps > 2 cm): bisect for the edge (4 traces) and take the high side AT
	// the edge, where the tyre really meets it (between samples the arc's lowest point over the corner was missed: a float /
	// sink of up to 9 cm read on a 25 cm kerb, l2b1s6)
	for (int32 k = 0; k < 8; ++k)
	{
		if (!Hs[k] || !Hs[k + 1] || FMath::Abs(Zs[k] - Zs[k + 1]) <= 2.f) continue;
		const bool bHighFirst = Zs[k] > Zs[k + 1];
		const float ZHi = FMath::Max(Zs[k], Zs[k + 1]);
		float Lo = S[k], Hi = S[k + 1];   // bisect for the last sample still on the high side
		for (int32 it = 0; it < 4; ++it)
		{
			const float Mid = 0.5f * (Lo + Hi);
			float Zm = 0.f;
			const bool bHigh = Ground(Mid, Zm) && Zm > ZHi - 1.f;
			if (bHigh == bHighFirst) Lo = Mid; else Hi = Mid;
		}
		Take(bHighFirst ? Lo : Hi, ZHi, bHighFirst ? Ns[k] : Ns[k + 1]);
	}
	return bAny;
}

void ARJCarCharacter::FillWheelPose(FRJPoseInput& P)
{
	P.NumWheels = 0;
	for (int32 i = 0; i < 4; ++i) P.Wheels[i] = FRJWheelPose();
	if (Mode != ERJMode::Drive || !bWheelsOk || !Def || Def->Car.Wheels.Num() < 4) { bSpinInit = false; return; }
	const URJMovement* M = RJMove();
	const FRJCarModel& K = M->Car;
	const float Dt = FMath::Max(FrameTime, 1e-4f);
	// the last evaluation's readback: the hubs before travel (ground traces) and the travel stops
	{
		FTransform MW; uint64 Fr = 0;
		URJAnimInstance* A = RJAnim();
		bLastOut = A && A->LastWheelOut(LastOut, MW, Fr);
		LastOutFrame = Fr;
	}
	const FTransform MeshNow = GetMesh()->GetComponentTransform();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarWheel), false, this);
	const float W0 = 2.f * PI * 4.f, Z0 = 0.7f, TravelMax = 12.f;   // 3.1 start values: 4 Hz / 0.7, +-12 cm
	float RawSum = 0.f; int32 RawN = 0;
	const bool bAirNow = !M->IsMovingOnGround();
	for (int32 i = 0; i < 4; ++i)
	{
		const FRJWheel& Wd = Def->Car.Wheels[i];
		bGroundHit[i] = false;
		if (bLastOut && LastOut[i].bValid)
		{
			const FVector Hub0 = MeshNow.TransformPosition(LastOut[i].Hub0CS);
			const FVector Up = MeshNow.TransformVectorNoScale(LastOut[i].UpCS);
			const FVector Axle = MeshNow.TransformVectorNoScale(LastOut[i].AxleCS);
			const float REff = Wd.RadiusCm * FMath::Sqrt(FMath::Max(1.f - Axle.Z * Axle.Z, 0.f));
			float HubZ = 0.f, Gap0 = 0.f;
			const FVector FwdH = FRotator(0.f, GetActorRotation().Yaw, 0.f).Vector();
			FVector Ntyre = FVector::UpVector;
			if (TyreProfile(GetWorld(), Q, Hub0, FwdH, REff, HubZ, Gap0, TyreUp(M->CarFloorN), &Ntyre) && HubZ - REff > Hub0.Z - REff - TyreDown(M->CarFloorN))
			{
				bGroundHit[i] = true;
				GroundZ[i] = HubZ - REff;   // the tyre's effective contact height (the chassis plane's point)
				// 2B repair 3 (r3s2: on the 45 deg face the tyres floated / sank +-4.4 cm while the travel read +-6.4): moving the hub t along
				// Up raises it t Up.z AND moves it across the floor, whose height changes by t Up_h . grad g (grad g = -n_h / n_z): the gap
				// closes by t (Up.z + Up_h . n_h / n_z), so t = the vertical need / that (on level ground / Up.z as before; Up along the
				// floor's normal: x n_z, where 2A2's / Up.z overshot by 1 / cos^2 a: x2 at 45 deg)
				// (the ground under THIS tyre: the floor's normal where its hub height is set; a level ground keeps 2A2's / Up.z exactly)
				const FVector Nfl = (Ntyre.Z > 0.3f && Ntyre.Z < 0.99939f) ? Ntyre.GetSafeNormal() : FVector::UpVector;
				const float Kt = float(Up.Z) + float(Up.X * Nfl.X + Up.Y * Nfl.Y) / float(Nfl.Z);
				const float Raw = (HubZ - Hub0.Z) / FMath::Max(Kt, 0.3f);
				RawSum += Raw; ++RawN;
				TravelWant[i] = FMath::Clamp(Raw, -TravelMax, TravelMax);
			}
			else TravelWant[i] = -TravelMax;   // nothing under the tyre: full droop
		}
		// spring-damper toward the ground (semi-implicit), stops at +-12 cm. The damper acts on the velocity RELATIVE to the target
		// (the target's own rate fed forward), so a steady slope or the chassis' own pitch / roll leave no lag (a plain damper
		// trailed a 13 deg climb by ~10 cm at 8 m/s); a kerb step is still smoothed by the 4 Hz spring
		const float WantV = bTravelInit ? (TravelWant[i] - TravelWantPrev[i]) / Dt : 0.f;
		TravelWantPrev[i] = TravelWant[i];
		if (!bTravelInit && bGroundHit[i]) { Travel[i] = TravelWant[i]; TravelV[i] = 0.f; }
		// 2B1: on the ground a tyre stays in contact (the travel = the ground's want; the body's heave, plane and dyn spring carry the
		// springiness): the 4 Hz spring left a tyre 4 cm off a 15 cm kerb's drop for a few frames (l2b1s2); in the air it droops on it
		else if (!bAirNow && bGroundHit[i]) { Travel[i] = TravelWant[i]; TravelV[i] = WantV; }
		else
		{
			const float Acc = W0 * W0 * (TravelWant[i] - Travel[i]) + 2.f * Z0 * W0 * (WantV - TravelV[i]);
			TravelV[i] += Acc * Dt;
			Travel[i] += TravelV[i] * Dt;
		}
		// 2B1: a tyre never sinks into the ground: the road pushes the wheel up at once (the spring's lag only ever acts in droop);
		// kerb edges, creases and the landing's compression no longer sink a tyre for a few frames
		if (bTravelInit && bGroundHit[i] && Travel[i] < TravelWant[i]) { Travel[i] = TravelWant[i]; TravelV[i] = FMath::Max(TravelV[i], WantV); }
		if (Travel[i] > TravelMax) { Travel[i] = TravelMax; TravelV[i] = FMath::Min(TravelV[i], 0.f); }
		if (Travel[i] < -TravelMax) { Travel[i] = -TravelMax; TravelV[i] = FMath::Max(TravelV[i], 0.f); }
	}
	bRawWantOk = RawN == 4 && !bAirNow;
	RawWantMean = RawN > 0 ? RawSum / float(RawN) : 0.f;
	if (bGroundHit[0] || bGroundHit[1] || bGroundHit[2] || bGroundHit[3]) bTravelInit = true;   // settled from the first traces
	// spin: the UNCAPPED physical angle is the model's (FRJCarModel::Spin, integrated from vL); the SHOWN angle advances by the
	// same step capped at 0.35 x 360 / k per frame (anti-strobe, 3.1), and a handbrake-locked rear wheel shows 0 rpm (rule 35)
	if (!bSpinInit)
	{
		for (int32 i = 0; i < 4; ++i) { SpinPrev[i] = K.Spin[i]; ShownRad[i] = FMath::Fmod(K.Spin[i], 2.0 * PI); ShownStepDeg[i] = TrueStepDeg[i] = 0.f; }
		bSpinInit = true;
	}
	BlurA = 0.f;
	// 2A fix (check_2a medium 5): while -rjshots captures every Nth frame the cap is divided by N, so the SHOWN rim's step per
	// CAPTURED frame stays within 0.35 x 360 / k and the review captures show the true direction (the 60 fps game is unchanged:
	// N = 1 without -rjshots or with a shot every frame)
	CapDiv = CarShotEvery > 0.f ? FMath::Max(1, FMath::RoundToInt(CarShotEvery / Dt)) : 1;
	for (int32 i = 0; i < 4; ++i)
	{
		const FRJWheel& Wd = Def->Car.Wheels[i];
		const double Cap = FMath::DegreesToRadians(0.35 * 360.0 / double(WheelK(Wd))) / double(CapDiv);
		double D = K.Spin[i] - SpinPrev[i];
		SpinPrev[i] = K.Spin[i];
		// 2B1: in the air the model does not step (no grip); the free wheels keep their last rolling rate on the SHOWN rim (the
		// uncapped model angle stays the model's)
		const bool bFree = !M->IsMovingOnGround();
		if (bFree) D = double(Wd.SpinSignUE * K.VL / FMath::Max(Wd.RadiusCm / 100.f, 0.01f) * Dt);
		double Sh = FMath::Clamp(D, -Cap, Cap);
		if (i >= 2 && M->CarLast.Hb) Sh = 0.0;   // the handbrake of the model step that made this spin (CSV `handbrake`)
		ShownRad[i] = FMath::Fmod(ShownRad[i] + Sh, 2.0 * PI);
		const float Sg = Wd.SpinSignUE < 0.f ? -1.f : 1.f;   // roll units: + = rolling forward
		TrueStepDeg[i] = float(FMath::RadiansToDegrees(D)) * Sg;
		ShownStepDeg[i] = float(FMath::RadiansToDegrees(Sh)) * Sg;
		// per-wheel blur (2A fix: the rims' opacity; a handbrake-locked rear shows 0 rpm, so no blur); BlurA = the logged max
		BlurW[i] = (i >= 2 && M->CarLast.Hb) ? 0.f : CarSmooth01((float(FMath::Abs(D) / Cap) - 0.6f) / 0.4f);
		BlurA = FMath::Max(BlurA, CarSmooth01((float(FMath::Abs(D) / Cap) - 0.6f) / 0.4f));
	}
	P.NumWheels = 4;
	for (int32 i = 0; i < 4; ++i)
	{
		const FRJWheel& Wd = Def->Car.Wheels[i];
		FRJWheelPose& W = P.Wheels[i];
		W.Bone = Wd.Bone;
		W.HubBoneCm = Wd.HubBoneCm;
		W.Axis = Wd.AxleBone;
		W.SteerAxis = Wd.SteerAxisBone;
		W.SteerRad = Wd.bSteer ? SteerVis : 0.f;   // 2B repair: the SHOWN steer (TickChassis)
		W.TravelCm = Travel[i];
		W.SpinRad = float(ShownRad[i]);
		W.UncRad = float(FMath::Fmod(K.Spin[i], 2.0 * PI));
		for (int32 k = 0; k < Wd.StageHubs.Num(); ++k)
		{
			const int32 Bit = PartStageBit[i].IsValidIndex(k) ? PartStageBit[i][k] : 0;
			if (!(VisibleMask & Bit)) continue;
			FRJWheelPartPose Pp;
			Pp.Bone = Wd.StageHubs[k].PartBone; Pp.HubCm = Wd.StageHubs[k].PartHubCm; Pp.Axle = Wd.StageHubs[k].PartAxle;
			W.Parts.Add(Pp);
		}
	}
}

void ARJCarCharacter::TickChassis(float Dt)
{
	const URJMovement* M = RJMove();
	const FRJCarModel& K = M->Car;
	if (Dt <= 0.f) return;
	bNoseClamp = false; ChassisPushLog = 0.f;
	// 2B repair (critic_2b_drive 6): the SHOWN front steer (visual only; the model keeps d, rule 36 checks d): the stick's side times
	// max(|d|, |St| x VisLock(v)), VisLock 20 deg at <= 15 m/s easing (smoothstep) to 7 deg at 97 m/s; sliding (|slip| > the drift
	// slip, forward) the fronts point along the velocity (the slip angle, +-25 deg), blended in over 0.15 s; slewed at <= 2 x the
	// model's steer rate (a keyboard tap does not snap the shown wheels)
	{
		const float V = FMath::Sqrt(K.VL * K.VL + K.VT * K.VT);
		const float VisLock = FMath::DegreesToRadians(FMath::Lerp(20.f, 7.f, CarSmooth01((V - 15.f) / 82.f)));
		const float St = M->CarSt;
		// (the stick only WIDENS the shown angle on the side the wheel already turns to: while d still slews over to the stick's new side
		// the shown angle is d itself, l2bRc1 car_corner_40)
		const bool bSame = FMath::Abs(St) > 1e-3f && (K.Steer * St > 0.f || FMath::Abs(K.Steer) < 1e-4f);
		const float WantSt = bSame ? FMath::Sign(St) * FMath::Max(FMath::Abs(K.Steer), FMath::Abs(St) * VisLock) : K.Steer;
		const bool bSlide = !K.bReverse && K.VL > 2.f && FMath::Abs(K.Slip) > FMath::DegreesToRadians(K.P.DriftSlipDeg);
		SteerSlideB = FMath::FInterpConstantTo(SteerSlideB, bSlide ? 1.f : 0.f, Dt, 1.f / 0.15f);
		const float SlipA = FMath::Clamp(K.Slip, -FMath::DegreesToRadians(25.f), FMath::DegreesToRadians(25.f));
		const float Want = FMath::Lerp(WantSt, SlipA, SteerSlideB);
		const float MaxD = 2.f * FMath::DegreesToRadians(K.P.SteerRateDeg) * Dt;
		SteerVis = SteerVis + FMath::Clamp(Want - SteerVis, -MaxD, MaxD);
	}
	const FVector Fw = FRotator(0.f, GetActorRotation().Yaw, 0.f).Vector();
	const FVector Rt(-Fw.Y, Fw.X, 0.f);
	const bool bAir = !M->IsMovingOnGround();
	BumpPushLog = 0.f;
	// 2B1: FRESH contacts at THIS frame's place: the hubs of the last evaluation (Hub0CS) in the current mesh transform, each tyre's
	// rolling contact with the ground's profile (TyreProfile); Need = how far the hub must rise to touch at zero travel. 2A2 used the
	// previous evaluation's traces and eased the plane at 12 /s: a crease or a kerb sank a tyre for a few frames (2A fix open item)
	float Need[4] = { 0.f, 0.f, 0.f, 0.f }, HubZReq[4] = { 0.f, 0.f, 0.f, 0.f };
	bool bC[4] = { false, false, false, false };
	FVector HubW[4], Cw[4];
	FVector NTy[4] = { FVector::UpVector, FVector::UpVector, FVector::UpVector, FVector::UpVector };   // 2B repair 3: the ground under each tyre
	int32 NC = 0;
	// 2B repair 3 (r3s8: 45 / 60 deg faces): the hubs WHERE THE WHEELS ARE: the base's tick reset the pivot (no turn), so the mesh's hubs
	// are the unturned body's, up to 1.1 m off along a 60 deg face (the rear one over the lead-in while the wheel stands on the face);
	// they are turned with last frame's attitude about the pivot at its current height (PivPrev) before the ground is traced, so the
	// contact plane, the heave and the bump stops read the ground under the real wheels (this frame's change of attitude is then small)
	const FTransform PivRst = MeshPivot->GetComponentTransform();
	const float CurZ0 = float(MeshPivot->GetRelativeLocation().Z - PivotOffset.Z);
	const FTransform PivPrev(GetActorQuat() * FRotator(GPitch + SuspP + JoltP, 0.f, GRoll + SuspR + JoltR).Quaternion(),
		GetActorTransform().TransformPosition(PivotOffset + FVector(0.f, 0.f, CurZ0)));
	if (bLastOut)
	{
		const FTransform MeshNow = GetMesh()->GetComponentTransform();
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarChassis), false, this);
		for (int32 i = 0; i < 4 && Def && i < Def->Car.Wheels.Num(); ++i)
		{
			if (!LastOut[i].bValid) continue;
			HubW[i] = PivPrev.TransformPosition(PivRst.InverseTransformPosition(MeshNow.TransformPosition(LastOut[i].Hub0CS)));
			const FVector Axle = MeshNow.TransformVectorNoScale(LastOut[i].AxleCS);
			const float REff = Def->Car.Wheels[i].RadiusCm * FMath::Sqrt(FMath::Max(1.f - Axle.Z * Axle.Z, 0.f));
			float HZ = 0.f, G = 0.f;
			if (TyreProfile(GetWorld(), Q, HubW[i], Fw, REff, HZ, G, TyreUp(M->CarFloorN), &NTy[i]) && HZ > HubW[i].Z - TyreDown(M->CarFloorN))
			{
				bC[i] = true; ++NC;
				HubZReq[i] = HZ; Need[i] = HZ - float(HubW[i].Z);
				Cw[i] = FVector(HubW[i].X, HubW[i].Y, HZ - REff);
			}
		}
	}
	const bool bPlane = NC == 4;
	float WantP = 0.f, WantR = 0.f;
	if (bPlane)
	{
		const FVector Fm = 0.5f * (Cw[0] + Cw[1]), Rm = 0.5f * (Cw[2] + Cw[3]), Lm = 0.5f * (Cw[0] + Cw[2]), Rgm = 0.5f * (Cw[1] + Cw[3]);
		const float Lx = FVector::DotProduct(Fm - Rm, Fw), Ty = FVector::DotProduct(Rgm - Lm, Rt);
		if (Lx > 10.f) WantP = FMath::RadiansToDegrees(FMath::Atan2(Fm.Z - Rm.Z, Lx));          // front higher = nose up (+)
		if (Ty > 10.f) WantR = FMath::RadiansToDegrees(FMath::Atan2(Lm.Z - Rgm.Z, Ty));         // left higher = right side down (+)
	}
	const float P0 = GPitch, R0 = GRoll;
	if (bAir)
	{
		// 3.2: in the air the chassis pitch eases toward the path angle (0.4 s lag) and the roll to level; no steering
		const FVector V = GetVelocity();
		const float Path = FMath::RadiansToDegrees(FMath::Atan2(float(V.Z), FMath::Max(float(V.Size2D()), 1.f)));
		if (!bWasAir) AirPitch = GPitch;
		AirPitch = FMath::FInterpTo(AirPitch, Path, Dt, 1.f / 0.4f);
		// 2B repair (critic_2b_world 4, check_2b minor): below the drop-crash speed the posed body never goes under the ground: as the
		// falling car nears it, the air pitch is limited to the largest tilt whose lowest body corner stays 0.5 cm above the ground
		// under the car (bisection; the nose touches and the body levels as it comes down, the capsule then lands as before).
		// At >= CarFatalLandVz the body's contact is the drop crash (TickDropContact) and the pitch is left alone
		if (-V.Z < RJMove()->CarFatalLandVz)
		{
			FVector Gp;
			if (RJMove()->GroundDistance(100000.f, &Gp) < 100000.f)
			{
				auto LowAt = [&](float Pch)
				{
					const FQuat Rq = FRotator(Pch + SuspP + JoltP, 0.f, GRoll + SuspR + JoltR).Quaternion();
					const FQuat Wq = GetActorQuat() * Rq;
					const FVector Hb = (Def ? Def->Car : FRJCarDef()).BodyHalfCm;
					const float Ext = FMath::Abs(Wq.GetAxisX().Z) * Hb.X + FMath::Abs(Wq.GetAxisY().Z) * Hb.Y + FMath::Abs(Wq.GetAxisZ().Z) * Hb.Z;
					const FVector Cb = GetActorTransform().TransformPosition(PivotOffset + FVector(0.f, 0.f, Heave) + Rq.RotateVector(BodyCentreRel() - PivotOffset));
					return float(Cb.Z) - Ext - float(Gp.Z);
				};
				if (LowAt(AirPitch) < 0.5f && LowAt(0.f) >= 0.5f)
				{
					float Lo = 0.f, Hi = AirPitch;
					for (int32 It = 0; It < 12; ++It) { const float Mid = 0.5f * (Lo + Hi); if (LowAt(Mid) >= 0.5f) Lo = Mid; else Hi = Mid; }
					AirPitch = Lo;
					bNoseClamp = true;
				}
			}
		}
		GPitch = AirPitch;
		GRoll = FMath::FInterpTo(GRoll, 0.f, Dt, 1.f / 0.4f);
	}
	else if (!bChassisInit) { GPitch = WantP; GRoll = WantR; bChassisInit = bPlane; }   // a placement snaps to the first full ground plane
	else if (LandEaseT >= 0.f && LandEaseT < 0.25f)
	{
		// 3.2: after a landing the pitch / roll reach the floor in 0.1 s (30 /s: 1.6 % left after 6 frames)
		GPitch = FMath::FInterpTo(GPitch, WantP, Dt, 30.f); GRoll = FMath::FInterpTo(GRoll, WantR, Dt, 30.f);
	}
	else if (bPlane)
	{
		// 3.1: the chassis follows the plane through the four contacts, eased (12 /s, 2A2) - the suspension's filter: the wheels take
		// the difference in their travel, and a tyre that would need more than its 12 cm pushes the body (below)
		// 2B repair 3 (r3s10: a sharp 22.5 / 30 deg crease at 10 m/s): a plane more than 4 deg away (a crease reached by the front axle) is
		// taken at the landing's 30 /s (3.2: the pitch reaches the floor in 0.1 s), the filter's 12 /s otherwise: at 12 /s the pitch
		// trailed the crease, the front's bump stop pushed the heave up 5 cm a frame and the rear tyre hung 15 cm over the ground
		const float Kp = (FMath::Abs(WantP - GPitch) > 4.f || FMath::Abs(WantR - GRoll) > 4.f) ? 30.f : 12.f;
		GPitch = FMath::FInterpTo(GPitch, WantP, Dt, Kp); GRoll = FMath::FInterpTo(GRoll, WantR, Dt, Kp);
	}
	if (LandEaseT >= 0.f) LandEaseT += Dt;
	if (!bAir) AirPitch = GPitch;
	bWasAir = bAir;
	// the body heave = its base (on the ground: eased at 12 /s toward the height where the four tyres need no travel on average; in the air back to
	// 0, the wheels droop) + the dynamic part (the landing's compression to the 10 cm bump stop, bottoming out rebounds at 0.15 vz,
	// 3.2; the kerb kick [A13]) on a 2 Hz / 0.7 spring
	{
		const float H0 = Heave;
		// (Need was measured in the pivot as it is NOW: the base's tick reset its location to PivotOffset, AbsorbStep may have set it)
		const float CurZ = float(MeshPivot->GetRelativeLocation().Z - PivotOffset.Z);
		// 2B repair 3 (recheck_2b2 3, D54: the 35 deg climb rode on the 12 cm stops): Need is measured on the UNTURNED body (the base's
		// tick reset the pivot), but the shown body is pitched / rolled about the pivot, the capsule centre ~50 cm above the hubs: on a
		// face of angle a that turn moves the hubs along the floor and up, so the tyres needed hp (1/cos a - 1) / cos a more travel (13.5
		// cm at 35 deg: the stop). The heave now aims at zero mean travel for the hubs AS POSED: each hub turned with this frame's
		// attitude (at the current heave), its required height moved along the ground under that tyre to where the turned hub stands
		float NeedPosed = 0.25f * (Need[0] + Need[1] + Need[2] + Need[3]);
		if (!bAir && bPlane)
		{
			const FTransform Act = GetActorTransform();
			const FTransform PivOld = PivPrev;   // (the hubs were taken turned with last frame's attitude)
			const FQuat RelQ = FRotator(GPitch + SuspP + JoltP, 0.f, GRoll + SuspR + JoltR).Quaternion();
			const FTransform PivNew(Act.GetRotation() * RelQ, Act.TransformPosition(PivotOffset + FVector(0.f, 0.f, CurZ)));
			float Sum = 0.f, Lo = -1e9f, Hi = 1e9f;
			const FVector Ub = (Act.GetRotation() * RelQ).GetAxisZ();
			for (int32 i = 0; i < 4; ++i)
			{
				const FVector Hn = PivNew.TransformPosition(PivOld.InverseTransformPosition(HubW[i]));
				const FVector D = Hn - HubW[i];
				// (the required height moved along the ground under this tyre: grad g = -n_h / n_z of its own contact normal)
				const FVector Nt = NTy[i].Z > 0.3f ? NTy[i].GetSafeNormal() : FVector::UpVector;
				const float Req = HubZReq[i] - float(D.X * Nt.X + D.Y * Nt.Y) / float(Nt.Z);
				const float Ni = Req - float(Hn.Z);
				Sum += Ni;
				// the heave h leaves this tyre (Ni - h) / Kt of travel, which must stay within +-12 cm: h in [Ni - 12 Kt, Ni + 12 Kt]
				const float Kt = FMath::Max(float(Ub.Z) + float(Ub.X * Nt.X + Ub.Y * Nt.Y) / float(Nt.Z), 0.3f);
				Lo = FMath::Max(Lo, Ni - 12.f * Kt); Hi = FMath::Min(Hi, Ni + 12.f * Kt);
			}
			// (r3s9: at a sharp crease the front's need ran past its stop while the pitch eased in, the mean lifted the body and the rear tyre
			// hung 10-31 cm over the ground at full droop: the heave aims at the mean held inside every tyre's travel window; when the
			// windows do not meet, the drooping side's limit wins (every tyre stays on the ground) and the bump stops pitch the body)
			NeedPosed = 0.25f * Sum;
			NeedPosed = Lo <= Hi ? FMath::Clamp(NeedPosed, Lo, Hi) : Hi;
		}
		if (!bAir && bPlane) HeaveBase = FMath::FInterpTo(HeaveBase, CurZ + NeedPosed, Dt, 12.f);
		else if (bAir) HeaveBase = FMath::FInterpTo(HeaveBase, 0.f, Dt, 4.f);
		HeaveBase = FMath::Clamp(HeaveBase, -40.f, 40.f);
		const float HeaveMax = 10.f, Wh = 2.f * PI * 2.f, Zh = 0.7f;
		const float D0 = HeaveDyn;
		HeaveDynV += (-Wh * Wh * HeaveDyn - 2.f * Zh * Wh * HeaveDynV) * Dt;
		HeaveDyn += HeaveDynV * Dt;
		if (HeaveDyn < -HeaveMax && D0 >= -HeaveMax && HeaveDynV < 0.f)
		{
			HeaveDyn = -HeaveMax;
			HeaveDynV = (LastLandKind >= 2 && LandEaseT >= 0.f && LandEaseT < 0.3f) ? 0.15f * LastLandVz * 100.f : 0.f;
		}
		HeaveDyn = FMath::Clamp(HeaveDyn, -30.f, 30.f);
		Heave = HeaveBase + HeaveDyn;
		HeaveV = (Heave - H0) / Dt;
	}
	// weight transfer [A8]: nose up under acceleration / down under braking 1.6 deg per g, body rolls to the outside of the turn
	// 2.2 deg per g, clamp 3 deg, spring-damper 1.6 Hz / 0.6 (visual only: collision does not tilt)
	const float ALong = (K.VL - PrevVL) / Dt;
	PrevVL = K.VL;
	const float ALat = K.VL * K.YawRate;   // + = toward the right
	const float TP = FMath::Clamp(1.6f * ALong / 9.81f, -3.f, 3.f), TR = FMath::Clamp(-2.2f * ALat / 9.81f, -3.f, 3.f);
	const float Wn = 2.f * PI * 1.6f, Ze = 0.6f;
	SuspPV += (Wn * Wn * (TP - SuspP) - 2.f * Ze * Wn * SuspPV) * Dt; SuspP = FMath::Clamp(SuspP + SuspPV * Dt, -3.f, 3.f);
	SuspRV += (Wn * Wn * (TR - SuspR) - 2.f * Ze * Wn * SuspRV) * Dt; SuspR = FMath::Clamp(SuspR + SuspRV * Dt, -3.f, 3.f);
	// 2B1: the wall-hit jolt on MeshPivot (5 Hz / 0.4, from TickContacts' impulse)
	{
		const float Wj = 2.f * PI * 5.f, Zj = 0.4f;
		JoltPV += (-Wj * Wj * JoltP - 2.f * Zj * Wj * JoltPV) * Dt; JoltP += JoltPV * Dt;
		JoltRV += (-Wj * Wj * JoltR - 2.f * Zj * Wj * JoltRV) * Dt; JoltR += JoltRV * Dt;
	}
	// 2B1: the bump stops push the body: with the new attitude and heave, a tyre that would need more than its 12 cm of travel lifts
	// its corner at once (a nose-down touchdown is rotated onto its wheels as the front tyres meet the floor; a kerb or a crease the
	// weight transfer or the jolt would push a tyre into)
	if (NC > 0)
	{
		const FTransform Act = GetActorTransform();
		const FTransform PivOld = PivPrev;   // 2B repair 3: the hubs are last frame's turned ones
		float E[4] = { 0.f, 0.f, 0.f, 0.f };
		for (int32 Pass = 0; Pass < 2; ++Pass)
		{
			const FQuat RelQ = FRotator(GPitch + SuspP + JoltP, 0.f, GRoll + SuspR + JoltR).Quaternion();
			const FTransform PivNew(Act.GetRotation() * RelQ, Act.TransformPosition(PivotOffset + FVector(0.f, 0.f, Heave)));
			float Ef = 0.f, Er = 0.f, El = 0.f, Erg = 0.f;
			for (int32 i = 0; i < 4; ++i)
			{
				if (!bC[i]) { E[i] = 0.f; continue; }
				const FVector Hn = PivNew.TransformPosition(PivOld.InverseTransformPosition(HubW[i]));
				// (2B repair 3: the 12 cm of travel along the body's up close Kt x 12 cm of vertical need over a sloped floor, as FillWheelPose)
				const FVector Ub = (Act.GetRotation() * RelQ).GetAxisZ();
				const FVector Nfl = NTy[i].Z > 0.3f ? NTy[i].GetSafeNormal() : FVector::UpVector;
				const float Kt = Nfl.Z >= 0.99939f ? 1.f : FMath::Max(float(Ub.Z) + float(Ub.X * Nfl.X + Ub.Y * Nfl.Y) / float(Nfl.Z), 0.3f);   // (level floor: as 2B1)
				// (2B repair 3, r3d1: the required height moved along this tyre's ground to where the turned hub stands, as the heave's: at 60 deg
				// the turn moves the front hub 25 cm down the face, so the unmoved requirement read 43 cm of need and pushed the nose to 64 deg)
				const float ReqE = Nfl.Z >= 0.99939f ? HubZReq[i] : HubZReq[i] - float((Hn.X - HubW[i].X) * Nfl.X + (Hn.Y - HubW[i].Y) * Nfl.Y) / float(Nfl.Z);
				E[i] = FMath::Max(ReqE - float(Hn.Z) - 12.f * Kt + 0.5f * Kt, 0.f);   // 0.5 cm inside the stop
			}
			Ef = FMath::Max(E[0], E[1]); Er = FMath::Max(E[2], E[3]); El = FMath::Max(E[0], E[2]); Erg = FMath::Max(E[1], E[3]);
			if (Ef + Er + El + Erg <= 0.f) break;
			const float HalfWB = FMath::Max(50.f * M->Car.P.WB, 50.f), HalfTr = Def ? FMath::Max(Def->Car.Capsule.X, 30.f) : 87.f;
			const float DH = 0.5f * (Ef + Er);
			HeaveBase += DH; Heave += DH;
			GPitch += FMath::RadiansToDegrees(FMath::Atan2(0.5f * (Ef - Er), HalfWB));
			GRoll += FMath::RadiansToDegrees(FMath::Atan2(0.5f * (El - Erg), HalfTr));
			if (bAir) AirPitch = GPitch;
			BumpPushLog = FMath::Max(BumpPushLog, FMath::Max(FMath::Max(E[0], E[1]), FMath::Max(E[2], E[3])));
		}
	}
	(void)P0; (void)R0;
	// 2B repair (critic_2b_world 4): the chassis floor: the posed chassis bottom (the body box's bottom + the def's ground clearance;
	// the box holds the tyres) never goes under the ground under the car: a nose-first bottomed-out landing (pitch still nose-down
	// while the heave takes the 10 cm bump stop) is pushed up by the deficit (the body's own bump stop; 2B1 looked at the tyres only)
	{
		const FQuat Rq = FRotator(GPitch + SuspP + JoltP, 0.f, GRoll + SuspR + JoltR).Quaternion();
		const FQuat Wq = GetActorQuat() * Rq;
		const FRJCarDef& CarD = Def ? Def->Car : DefaultCarDef();
		const FVector Hb = CarD.BodyHalfCm;
		const float Ext = FMath::Abs(Wq.GetAxisX().Z) * Hb.X + FMath::Abs(Wq.GetAxisY().Z) * Hb.Y + FMath::Abs(Wq.GetAxisZ().Z) * Hb.Z;
		const FVector Cb = GetActorTransform().TransformPosition(PivotOffset + FVector(0.f, 0.f, Heave) + Rq.RotateVector(BodyCentreRel() - PivotOffset));
		FVector Gp;
		// (only in the 0.25 s after a landing: on a kerb the one ground point under the capsule is the kerb top while the rear is still on
		// the road, l2bRs6 pushed the body 9.6 cm in one frame there)
		if (!bAir && LandEaseT >= 0.f && LandEaseT < 0.25f && RJMove()->GroundDistance(1000.f, &Gp) < 1000.f)
		{
			const float ChassisLow = float(Cb.Z) - Ext + CarD.ChassisClearCm - float(Gp.Z);
			if (ChassisLow < 0.f) { Heave -= ChassisLow; HeaveDyn -= ChassisLow; HeaveDynV = FMath::Max(HeaveDynV, 0.f); ChassisPushLog = -ChassisLow; }
		}
	}
	// Lambo finish (A9): a hit's jolt (one half-sine of HitJoltTime) on top of the pose
	{
		const float Ht = Def ? FMath::Max(Def->HitJoltTime, 0.01f) : 0.15f, Tj = WorldTime - HitJoltT0;
		HitJoltNow = (Tj >= 0.f && Tj < Ht) ? HitJoltAmp * FMath::Sin(PI * Tj / Ht) : FVector2D::ZeroVector;
	}
	const FQuat Rel = FRotator(GPitch + SuspP + JoltP + HitJoltNow.X, 0.f, GRoll + SuspR + JoltR + HitJoltNow.Y).Quaternion();
	MeshPivot->SetRelativeRotation(Rel);
	MeshPivot->SetRelativeLocation(PivotOffset + FVector(0.f, 0.f, Heave));
	// (2B1: the box probe stays level - its hits on walkable faces are skipped; a tilted box rode over a 35 cm kerb on the front
	// wheels' own climb)
	// 2B repair 3 (the crest test, r3s2): on a SLOPED floor (> 2 deg: a ramp or a face, never a kerb, whose top is level) the box lies
	// on the floor's plane, as the body does: the level box's front-bottom went 87 cm under a 20 deg ramp's line 2.4 m ahead and met
	// the plateau's end face under the crest as a wall (a scrape loop at the crest). Tilt in the yaw frame (the probe applies yaw x tilt)
	{
		const URJMovement* Mv = RJMove();
		const FVector Nf = Mv->CarFloorN.GetSafeNormal();
		FQuat Tq = FQuat::Identity;
		if (Mv->IsMovingOnGround() && !Mv->bCarCrash && Nf.Z > 0.1f && Nf.Z < 0.99939f)
		{
			const FQuat Yq = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion();
			Tq = FQuat::FindBetweenNormals(FVector::UpVector, Yq.UnrotateVector(Nf));
		}
		RJMove()->CarBoxTilt = Tq;
	}
	Att = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion() * Rel;   // 3.1: yaw x suspension pitch / roll
}

// ---- Lambo 2B1: contacts, kerbs, props, water, the take-off and the landing (SPEC_LAMBO 3.2, 3.9) ----
void ARJCarCharacter::TickContacts(float Dt)
{
	URJMovement* M = RJMove();
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	const FVector Loc = GetActorLocation();
	const bool bAir = !M->IsMovingOnGround();
	const bool bCr = CarCrashPhase > 0;   // 2B2: in the crash only the contacts and the water depth (the tumble owns the body)
	// kerb steps and floor snaps: the capsule moved up / down by CarStepDz; the body heave keeps the body where it was (no visual
	// hop) and takes the kerb's kick [A13 KerbKick] (cm/s per cm of step)
	StepDzLog = StepDzAcc;
	if (!bAir && !bCr && FMath::Abs(StepDzAcc) >= 2.f)
	{
		HeaveV += Car.KerbKick * StepDzAcc;
		LastEventNames += FString::Printf(TEXT("car_step:%.1f "), StepDzAcc);
	}
	StepDzAcc = 0.f;
	M->CarStepDz = 0.f;
	// 2B repair 2 (D52): a crease re-laid the velocity on a new floor (v_n into it, the angle, |v| before / after)
	if (M->bCarCreaseNew)
	{
		M->bCarCreaseNew = false;
		LastEventNames += FString::Printf(TEXT("car_crease:%.3f:%.2f:%.3f:%.3f "), M->CarCreaseVn, M->CarCreaseDeg, M->CarCreaseV0, M->CarCreaseV1);
	}
	// 2B repair 3: a crest (the floor fell away from the velocity: v_off, the droop limit, the angle, the lift undone, took off)
	if (M->bCarCrestNew)
	{
		M->bCarCrestNew = false;
		LastEventNames += FString::Printf(TEXT("car_crest:%.3f:%.3f:%.2f:%.2f:%d "), M->CarCrestVoff, M->CarCrestLim, M->CarCrestDeg, M->CarCrestLift, M->bCarCrestTook ? 1 : 0);
	}
	// the take-off (walking -> falling kept the full velocity on the last floor's plane)
	if (M->bCarTookOff)
	{
		M->bCarTookOff = false;
		LastEventNames += FString::Printf(TEXT("car_takeoff:%.2f "), M->CarTakeoffVz / 100.f);
	}
	// a contact through the 3.9 table this frame: sparks, cue, jolt, camera shake, the event
	if (M->bCarContactNew)
	{
		M->bCarContactNew = false;
		const URJMovement::FCarContact& C = M->CarContact;
		++ContactSeq;
		ContactKindLog = M->CarContactKind; ContactVnLog = M->CarContactVn; ContactAlphaLog = M->CarContactAlpha;
		ContactLossLog = M->CarContactLoss; YawKickLog = FMath::RadiansToDegrees(M->CarYawKick);
		RestMovedLog = M->CarRestMoved; RestWantLog = M->CarRestWant; IntoLog = M->CarIntoDeg;
		ContactWhatLog = C.bPawn ? TEXT("pawn") : (C.bTrunk ? TEXT("trunk") : C.Profile.ToString());
		const float Vn = M->CarContactVn;
		Fx->Sparks(C.Point, C.N, FMath::Clamp(Vn / 8.f, 0.3f, 2.f), M->CarContactKind == 0);
		if (M->CarContactKind == 0)
		{
			if (WorldTime >= NextScrapeFxT) { Audio->PlayCue("skid_scrape", 0.6f); NextScrapeFxT = WorldTime + 0.4f; }
		}
		else if (M->CarContactKind != 2 && WorldTime - WallCueT >= 0.3f)   // (2B2: the crash plays crash_impact)
		{
			CarCue(TEXT("car_wall_hit"), TEXT("wall_hit"), FMath::Clamp(Vn / 15.f, 0.4f, 1.f)); WallCueT = WorldTime;   // Lambo finish (item 6): the car's own
		}
		if (M->CarContactKind >= 1)
		{
			const FVector Fw = GetActorForwardVector(), Rt = GetActorRightVector();
			JoltPV += -FVector::DotProduct(C.N, Fw) * FMath::Min(Vn * 8.f, 120.f);
			JoltRV += FVector::DotProduct(C.N, Rt) * FMath::Min(Vn * 8.f, 120.f);
			CamShakeT0 = WorldTime; CamShakeAmp = FMath::Clamp(Vn / 20.f, 0.15f, 1.f);
		}
		LastEventNames += FString::Printf(TEXT("car_hit:%d:%.2f:%.1f:%s%s "), M->CarContactKind, Vn, M->CarContactAlpha, *ContactWhatLog, C.bProbe ? TEXT(":box") : TEXT(":cap"));
	}
	// overlap props (RJ_Prop / RJ_PropBig: overlap for the car) scrape: sparks + cue, and the scrape loss of the next model step; a
	// wall slide this frame scrapes the same way (3.9 slide row: -5 %/s while touching)
	{
		static const TArray<FName> ScrapeProfiles = { FName(TEXT("RJ_Prop")), FName(TEXT("RJ_PropBig")) };
		FName Pn = NAME_None;
		const bool bProp = !bAir && !bCr && M->CarBoxOverlaps(Loc, 0.f, ScrapeProfiles, &Pn);
		const bool bScrape = bProp || (M->bCarSliding && !bCr);
		M->bCarSliding = false;
		if (bScrape && ScrapeT <= 0.f) LastEventNames += FString::Printf(TEXT("car_scrape:%s "), bProp ? *Pn.ToString() : TEXT("wall"));
		if (!bScrape && ScrapeT > 0.f) LastEventNames += TEXT("car_scrape_end ");
		ScrapeT = bScrape ? ScrapeT + Dt : 0.f;
		ScrapeProfile = bScrape ? (bProp ? Pn : FName(TEXT("wall"))) : NAME_None;
		M->CarScrape = bScrape ? 1.f : 0.f;
		if (bProp && GetVelocity().Size2D() > 100.f && WorldTime >= NextScrapeFxT)
		{
			Fx->Sparks(Loc + GetActorForwardVector() * Car.BodyHalfCm.X * 0.5f, -GetActorForwardVector(), 0.5f, true);
			Audio->PlayCue("skid_scrape", 0.5f);
			NextScrapeFxT = WorldTime + 0.4f;
		}
	}
	// water (A18): the depth at the car (the water surface on the RJJet channel above the bed on RJGround); on a surface: splash +
	// cue at the entry, a wake while moving, the model's drag (Water 1); deeper than WaterUnfoldDepthM: the auto-unfold request
	// (phase 4; logged) and, in push-back mode or with no robot clips to unfold into (the proxy), the push-back (Water 2)
	{
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarWater), false, this);
		FHitResult Wh, Gh;
		const bool bW = GetWorld()->LineTraceSingleByChannel(Wh, Loc + FVector(0.f, 0.f, 500.f), Loc - FVector(0.f, 0.f, 3000.f), RJ_ECC_JET, Q);
		const bool bG = GetWorld()->LineTraceSingleByChannel(Gh, Loc + FVector(0.f, 0.f, 500.f), Loc - FVector(0.f, 0.f, 3000.f), RJ_ECC_GROUND, Q);
		WaterDepthM = (bW && bG && Wh.ImpactPoint.Z > Gh.ImpactPoint.Z + 5.f) ? float(Wh.ImpactPoint.Z - Gh.ImpactPoint.Z) / 100.f : 0.f;
		const bool bIn = WaterDepthM > 0.05f;
		const bool bDeep = bIn && WaterDepthM > Car.WaterUnfoldDepthM;
		if (bIn && !bInWater)
		{
			const FVector At(Loc.X, Loc.Y, Wh.ImpactPoint.Z);
			Fx->Land(At, ERJSurface::Water, FMath::Clamp(GetVelocity().Size2D() / 1500.f, 0.5f, 2.f), false, GetActorRotation().Yaw);
			if (WorldTime - SplashCueT > 0.5f) { Audio->PlayCue("splash", 1.f); SplashCueT = WorldTime; }
			LastEventNames += FString::Printf(TEXT("car_water_in:%.2f "), GetVelocity().Size2D() / 100.f);
		}
		if (!bIn && bInWater) LastEventNames += TEXT("car_water_out ");
		if (bDeep && !bWaterDeep)
		{
			const bool bCanUnfold = Cfg && Cfg->Run && !Car.bCarWaterPushBack;
			LastEventNames += FString::Printf(TEXT("car_water_deep:%.2f "), WaterDepthM);
			if (!bUnfoldReqLogged) { LastEventNames += bCanUnfold ? TEXT("car_unfold_req ") : TEXT("car_water_pushback "); bUnfoldReqLogged = true; }
		}
		if (bIn && Cfg && Cfg->Wake && GetVelocity().Size2D() > 100.f && FMath::Fmod(WorldTime, 0.2f) < Dt)
			Fx->Spawn(Cfg->Wake, FVector(Loc.X, Loc.Y, Wh.ImpactPoint.Z), GetVelocity().Rotation(), { { TEXT("Scale"), FMath::Clamp(GetVelocity().Size2D() / 1500.f, 0.3f, 1.5f) } });
		bInWater = bIn; bWaterDeep = bDeep;
		// phase 4 builds the auto-unfold (A_UnfoldRun); until then the deep water pushes back in both modes
		M->CarWater = bIn ? (bDeep ? 2 : 1) : 0;
	}
	// rule 39 / car_props: the body (inset 5 cm, 3.2's render limit) inside an RJ_PropSolid this frame
	{
		static const TArray<FName> Solid = { FName(TEXT("RJ_PropSolid")), FName(TEXT("RJ_PropBigSolid")) };
		SolidPen = M->CarBoxOverlaps(Loc, 5.f, Solid) ? 1 : 0;
	}
}

void ARJCarCharacter::AbsorbStep(float Dz)
{
	if (Mode != ERJMode::Drive || CarCrashPhase > 0 || FMath::Abs(Dz) < 0.01f) return;   // (2B2: the tumble's lift keeps the body on the ground)
	Heave = FMath::Clamp(Heave - Dz, -40.f, 40.f);
	HeaveBase = FMath::Clamp(HeaveBase - Dz, -40.f, 40.f);
	StepDzAcc += Dz;
	MeshPivot->SetRelativeLocation(PivotOffset + FVector(0.f, 0.f, Heave));
}

void ARJCarCharacter::Landed(const FHitResult& Hit)
{
	Super::Landed(Hit);
	if (Mode != ERJMode::Drive) return;
	URJMovement* M = RJMove();
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	M->CarVelN = FVector::ZeroVector;   // (2B repair 2: the landing laid the velocity on this floor)
	if (M->bCarCrash)
	{
		// 2B2: the crash's touchdown (no landing table: the jet's crash slide follows)
		CarCrashTouchdown(FMath::Max(-float(M->LastImpactVelocity.Z), 0.f) / 100.f, FVector(M->LastImpactVelocity.X, M->LastImpactVelocity.Y, 0.f).Size() / 100.f);
		return;
	}
	// 3.2: on the wheels, upright, yaw kept, pitch / roll to the floor in 0.1 s (TickChassis); vz < 6 m/s soft; 6-15 hard (sparks,
	// heavy cue, shake, speed x(1 - 0.02 (vz - 6)) [A13]); 15-25 bottoms out (rebound 0.15 vz, speed x0.7 [A13]); > 25 the drop
	// crash (A7: 2B2; here bottomed out and logged)
	const float Vz = FMath::Max(-float(M->LastImpactVelocity.Z), 0.f) / 100.f;
	const int32 Kind = Vz < 6.f ? 0 : (Vz < 15.f ? 1 : (Vz * 100.f <= M->CarFatalLandVz ? 2 : 3));
	float Keep = 1.f;
	if (Car.bLandingSpeedLoss) Keep = Kind == 0 ? 1.f : (Kind == 1 ? 1.f - 0.02f * (Vz - 6.f) : 0.7f);
	// Lambo finish (transforms, item 2, A14 / D53): the fold's own touchdown (the first Drive touchdown <= 2.5 s after the fold's switch,
	// the car falling from the jump) keeps the entry speed: "rolls on at the run's speed (no slowing)"; a drop crash stays a crash
	const bool bFoldLand = bFoldLandPending && Kind < 3 && WorldTime - FoldSwitchT <= 2.5f;
	bFoldLandPending = false;
	if (bFoldLand && (!Def || Def->bFoldLandKeepsSpeed)) Keep = 1.f;
	// 2B repair 3 (D54, the floor-frame drive): onto a sloped floor the landing keeps the velocity's part ALONG the floor (the part into
	// it is the landing's, as vz on level ground): V_t = V - (V.n) n; its horizontal part is what the walking move lays back on the
	// floor (on level ground this is the horizontal velocity, unchanged)
	{
		const FVector Nf = Hit.ImpactNormal.GetSafeNormal();
		if (Kind < 3 && Nf.Z > 0.1f && Nf.Z < 1.f - 1e-6f && M->IsWalkable(Hit))
		{
			const FVector Vi(M->Velocity.X, M->Velocity.Y, M->LastImpactVelocity.Z);
			const FVector Vt = Vi - FVector::DotProduct(Vi, Nf) * Nf;
			M->Velocity.X = Vt.X; M->Velocity.Y = Vt.Y;
		}
	}
	M->Velocity.X *= Keep; M->Velocity.Y *= Keep;
	HeaveDynV = -Vz * 100.f;   // the body goes on down into the springs (to the bump stop on a hard landing)
	LandEaseT = 0.f;
	LastLandVz = Vz; LastLandKind = Kind; LastLandLoss = 1.f - Keep; ++LandSeq;
	const FVector At = Hit.ImpactPoint;
	Fx->Land(At, SurfaceAt(GetActorLocation()), FMath::Clamp(Vz / 8.f, 0.3f, 2.f), Kind >= 2, GetActorRotation().Yaw);
	if (Kind >= 1 && !bFoldLand) Fx->Sparks(At, FVector::UpVector, FMath::Clamp(Vz / 10.f, 0.4f, 2.f), true);
	if (bFoldLand)
	{
		// JC P61 "lands with sparks flying": the scrape sparks along the underbody / tyre line (front axle, middle, rear axle), thrown
		// back along the travel, their rate from the vz (whatever the landing kind: the fold's fall is ~7-8 m/s)
		const FVector Fw = GetActorForwardVector();
		const FVector Back = (-Fw + FVector(0.f, 0.f, 0.35f)).GetSafeNormal();
		const float Rate = FMath::Clamp(Vz / 6.f, 0.6f, 2.f);
		const float Gz = float(At.Z) + 5.f;
		for (const float Ax : { 0.55f, 0.f, -0.55f })
		{
			const FVector P = GetActorLocation() + Fw * (Car.BodyHalfCm.X * Ax);
			Fx->Sparks(FVector(P.X, P.Y, Gz), Back, Rate, true);
		}
	}
	const int32 Cue0 = Audio->PlayedThisFrame.Len(), Db0 = Audio->CueDbThisFrame.Len();
	// Lambo finish (item 6): the car's landing cues (car_land_light / car_land / car_land_heavy, same kind and volume) in place of the
	// robot's landing_*; the fold's touchdown plays car_fold_land at volume 1 instead (item 2; an asset without the keys: the old ones)
	if (bFoldLand) CarCue(TEXT("car_fold_land"), Kind == 0 ? FName("landing_light") : (Kind == 1 ? FName("landing") : FName("landing_heavy")), 1.f);
	else
	{
		const float LandVol = FMath::Clamp(0.4f + Vz / 15.f, 0.4f, 1.f);
		if (Kind == 0) CarCue(TEXT("car_land_light"), TEXT("landing_light"), LandVol);
		else if (Kind == 1) CarCue(TEXT("car_land"), TEXT("landing"), LandVol);
		else CarCue(TEXT("car_land_heavy"), TEXT("landing_heavy"), LandVol);
	}
	// (the landing runs in the movement's tick: its cue reaches the next row, as the crash touchdown's, RJCharacterCrash.cpp)
	if (!bInActorTick && !bInCarTick) { PendingCueNames += Audio->PlayedThisFrame.Mid(Cue0); PendingCueDb += Audio->CueDbThisFrame.Mid(Db0); }
	// the hard-landing shake (the fold's touchdown keeps it at least at a hard landing's strength)
	if (Kind >= 1 || bFoldLand) { CamShakeT0 = WorldTime; CamShakeAmp = FMath::Clamp(Vz / 15.f, bFoldLand ? 0.45f : 0.3f, 1.f); }
	PendingEventNames += FString::Printf(TEXT("car_land:%d:%.2f:%.4f "), Kind, Vz, Keep);
	if (bFoldLand) PendingEventNames += FString::Printf(TEXT("car_fold_land:%.2f:%.2f:%.2f "), FoldLandV / 100.f, FVector(M->Velocity.X, M->Velocity.Y, 0.f).Size() / 100.f, Vz);
	if (Kind == 3)
	{
		// 2B2 (A7): the drop crash: the same crash, the wall normal = the floor normal (launched at the next walking step)
		const FVector Nf = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
		M->CarCrashLaunch(Nf, Hit.ImpactPoint, M->LastImpactVelocity, true);
		M->bCarDropPending = true;
	}
}

// ---- Lambo 2B2: the crash (SPEC_LAMBO 3.9, A17 / A7) and the ram (A4) ----
/** a crash cue: the key when the cue asset has it, else the jet's older fallback key (as ARJCharacter::PlayCueKey), else the key
 *  itself (logged in the cue log; the car's own cue asset is phase 5) */
static void CarCrashCue(URJAudioComponent* A, FName Key, FName Fallback, float Vol)
{
	if (!A) return;
	if (A->Layers(Key) || !A->Layers(Fallback)) A->PlayCue(Key, Vol);
	else A->PlayCue(Fallback, Vol);
}

FVector ARJCarCharacter::CrashDustAt(const FVector& Gp) const
{
	// 2B repair 2 (D52: crash dust never hides the car for more than ~0.5 s): the crash's dust rises on the FAR side of the body from
	// the camera (the body half length beyond the contact, along the camera's view across the ground), so the plume is behind the
	// car in the frame, not between the car and the lens
	if (!FMath::IsFinite(CarCamAt.X)) return Gp;
	FVector D(Gp.X - CarCamAt.X, Gp.Y - CarCamAt.Y, 0.f);
	if (!D.Normalize()) return Gp;
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	return Gp + D * Car.BodyHalfCm.X;
}

void ARJCarCharacter::CrashDust(const FVector& At, ERJSurface Surf, float Scale)
{
	// the crash's own dust (2B repair 2, D52: dust never hides the car for more than ~0.5 s): the land dust's plume, even at 0.2 of its
	// scale on a 0.6 component, rose into a cloud that hid the car on its roof slide for 1.4-1.6 s (r2r3 / r2r4 crash_drop; 0.63 s
	// without it, r2x1): the crash puffs are the footstep dust (NS_FootDust, its Scale input; water: the splash; snow: its puff)
	if (!Cfg) return;
	if (Surf == ERJSurface::Water) { Fx->Land(At, Surf, Scale, false, GetActorRotation().Yaw); return; }
	Fx->Step(At, Surf, Scale, GetActorRotation().Yaw);
}

bool ARJCarCharacter::RobotCrashReady() const
{
	// phase 4 / 6: the robot's quick-unfold crash needs the def's robot clips (the proxy has none: Cfg->Run empty)
	return Cfg && Cfg->Run && ClipFor("UnfoldFall") && ClipFor("CrashFallBack") && ClipFor("LandBack") && ClipFor("GetupBack");
}

FVector ARJCarCharacter::BodyCentreRel() const
{
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	return FVector(0.f, 0.f, Car.BodyHalfCm.Z - Car.Capsule.Y);   // the body box's centre: BodyHalf.Z above the root (= the capsule bottom)
}

FQuat ARJCarCharacter::CrashRelQ() const
{
	const FVector Al = GetActorQuat().Inverse().RotateVector(CrashAxisW).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
	// 2B repair: the recover's roll about the body's own long axis is applied after the tumble
	return FQuat(Al, FMath::DegreesToRadians(CrashAng)) * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(CrashRoll));
}

// ---- 2B repair (critic_2b_world 3 / 5): the proxy body as a rigid box on the ground ----
static constexpr float CrashFaceE = 0.2f;      // a face landing keeps 20 % of the turn rate (the rocking block's restitution)
static constexpr float CrashCornerE = 0.2f;    // a corner's first touch: its vertical speed out = 0.2 x in
static constexpr float CrashClearBand = 0.025f;  // (2B repair 2 cont) a thrown body's dig-in corner clears the ground by the contact band (2.5 cm, bTouchNow) at the CoM's apex
static constexpr float CrashRestW = 6.f;       // deg/s: a face landing slower than this comes to rest on it
static constexpr float CrashPushA = 8.f;       // rad/s^2: the recover's push up to the balance point (gravity does the rest)
static constexpr float CrashPushWMax = 90.f;   // deg/s: the push stops adding beyond this turn rate

FVector ARJCarCharacter::CrashAxisNow() const
{
	if (CrashMode == 0) return CrashAxisW;
	const FVector Al = GetActorQuat().Inverse().RotateVector(CrashAxisW).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
	return (GetActorQuat() * FQuat(Al, FMath::DegreesToRadians(CrashAng))).RotateVector(FVector::ForwardVector).GetSafeNormal();
}

void ARJCarCharacter::CrashCorners(const FQuat& Rel, FVector Out[8]) const
{
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	const FQuat Wq = GetActorQuat() * Rel;
	const FVector H = Car.BodyHalfCm;
	for (int32 k = 0; k < 8; ++k) Out[k] = Wq.RotateVector(FVector((k & 1) ? H.X : -H.X, (k & 2) ? H.Y : -H.Y, (k & 4) ? H.Z : -H.Z));
}

static int32 CrashLowest(const FVector C[8])
{
	int32 L = 0;
	for (int32 k = 1; k < 8; ++k) if (C[k].Z < C[L].Z - 0.01f) L = k;
	return L;
}

float ARJCarCharacter::CrashGravAlpha(const FQuat& Rel, const FVector& Aw, int32& OutLow, FVector& OutRc, float& OutK2) const
{
	// the angular acceleration about the world axis Aw through the lowest corner p (per unit mass): tau = (c - p) x (0, 0, -g),
	// I = k_A^2 + |(c - p) perpendicular to A|^2 with the box's k_A^2 about its centre (half extents h: (a_x^2 (h_y^2 + h_z^2) + ...) / 3)
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	FVector C[8]; CrashCorners(Rel, C);
	OutLow = CrashLowest(C);
	OutRc = C[OutLow] / 100.f;
	const FVector R = -OutRc;
	const float Tau = float(FVector::DotProduct(FVector::CrossProduct(R, FVector(0.f, 0.f, -FRJCarModel::G)), Aw));
	const FVector A = (GetActorQuat() * Rel).Inverse().RotateVector(Aw);
	const FVector H = Car.BodyHalfCm / 100.f;
	OutK2 = float(A.X * A.X * (H.Y * H.Y + H.Z * H.Z) + A.Y * A.Y * (H.X * H.X + H.Z * H.Z) + A.Z * A.Z * (H.X * H.X + H.Y * H.Y)) / 3.f;
	const float Rp2 = float(R.SizeSquared() - FMath::Square(FVector::DotProduct(R, Aw)));
	return Tau / FMath::Max(OutK2 + Rp2, 0.01f);
}

int32 ARJCarCharacter::CrashFaceNow() const
{
	const FQuat Wq = GetActorQuat() * CrashRelQ();
	const FVector X = Wq.GetAxisX(), Y = Wq.GetAxisY(), Z = Wq.GetAxisZ();
	const float Ax = FMath::Abs(X.Z), Ay = FMath::Abs(Y.Z), Az = FMath::Abs(Z.Z);
	if (Az >= Ax && Az >= Ay) return Z.Z > 0.f ? 0 : 1;
	if (Ax >= Ay) return X.Z < 0.f ? 2 : 3;
	return Y.Z < 0.f ? 5 : 4;   // the right side (+Y) down = 5
}

bool ARJCarCharacter::CrashGroundStep(float Dt, float PushRad)
{
	if (bCrashResting && PushRad == 0.f) return false;
	bCrashResting = false;
	const FVector Aw = CrashAxisNow();
	int32 Low; FVector Rc; float K2;
	const float Alpha = CrashGravAlpha(CrashRelQ(), Aw, Low, Rc, K2);
	float& Ang = CrashMode == 0 ? CrashAng : CrashRoll;
	const float A0 = Ang;
	CrashW += FMath::RadiansToDegrees(Alpha + PushRad) * Dt;
	Ang += CrashW * Dt;
	FVector C1[8]; CrashCorners(CrashRelQ(), C1);
	const int32 Low1 = CrashLowest(C1);
	if (Low1 == Low || C1[Low].Z - C1[Low1].Z <= 0.3f)
	{
		// (a slow body within ~5.7 deg of a face for 0.25 s rests on it: the impacts below this rate are too small to log)
		const FQuat Wq = GetActorQuat() * CrashRelQ();
		const float Flat = FMath::Max(FMath::Max(FMath::Abs(Wq.GetAxisX().Z), FMath::Abs(Wq.GetAxisY().Z)), FMath::Abs(Wq.GetAxisZ().Z));
		CrashSlowT = (FMath::Abs(CrashW) < CrashRestW && Flat > 0.995f) ? CrashSlowT + Dt : 0.f;
		if (CrashSlowT >= 0.25f) { CrashW = 0.f; bCrashResting = true; CrashSlowT = 0.f; return true; }
		return false;
	}
	// a face landed (the lowest corner switched): the turn at the level pose (bisection), then 20 % of the turn rate goes on about
	// the new corner (the rocking block: same sense, lifting the old corner), nudged 0.01 deg past level so the new corner leads
	float Lo = A0, Hi = Ang;
	for (int32 It = 0; It < 14; ++It)
	{
		Ang = 0.5f * (Lo + Hi);
		FVector Cm[8]; CrashCorners(CrashRelQ(), Cm);
		if (Cm[Low].Z - Cm[Low1].Z > 0.f) Hi = Ang; else Lo = Ang;
	}
	const float WIn = CrashW;
	Ang = Hi + FMath::Sign(CrashW) * 0.01f;
	CrashW = CrashFaceE * CrashW;
	++CrashFaces;
	const FVector Loc = GetActorLocation();
	const FVector Gp = Loc - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	const float Hit = FMath::Abs(FMath::DegreesToRadians(WIn)) * FMath::Sqrt(float(Rc.SizeSquared()));   // m/s at the far corner
	if (Hit > 0.5f)
	{
		// (2B repair 2, D52 dust: a face landing's puff is half the touchdown's at most, behind the body from the camera)
		if (Hit > 1.5f) CrashDust(CrashDustAt(Gp), SurfaceAt(Loc), FMath::Clamp(Hit / 6.f, 0.4f, 1.f));
		const int32 Cue0 = Audio->PlayedThisFrame.Len(), Db0 = Audio->CueDbThisFrame.Len();
		CarCrashCue(Audio, "landing", "landing", FMath::Clamp(0.3f + Hit / 12.f, 0.3f, 0.6f));
		if (!bInActorTick && !bInCarTick) { PendingCueNames += Audio->PlayedThisFrame.Mid(Cue0); PendingCueDb += Audio->CueDbThisFrame.Mid(Db0); }
		CamShakeT0 = WorldTime; CamShakeAmp = FMath::Clamp(Hit / 8.f, 0.2f, 0.8f);
	}
	LastEventNames += FString::Printf(TEXT("car_crash_face:%d:%.1f:%.1f:%.2f "), CrashFaceNow(), WIn, CrashW, CarCrashT);
	if (FMath::Abs(CrashW) < CrashRestW) { CrashW = 0.f; bCrashResting = true; return true; }
	return false;
}

float ARJCarCharacter::CrashLiftFor(const FQuat& Rel, float& OutLowAboveGround) const
{
	// 2B repair 2 (critic_2b_world 6, D52): the lift from ONE ground trace per corner (city crashes: a kerb, a parked car's roof, a
	// slope under one end): each of the 8 body corners finds the ground under it (a line down on the car's channel from the body
	// centre's height + 20 cm at that corner's x / y); the body is lifted by the deepest corner below its own ground, and the logged
	// height is the lowest corner's clearance over its own ground after the lift. A corner with no ground under it (over a drop)
	// is left out; none at all = the capsule's ground (the old single trace)
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	const FVector Cw = GetActorLocation() + FVector(0.f, 0.f, BodyCentreRel().Z);
	FVector C[8]; CrashCorners(Rel, C);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarCrashLift), false, this);
	FCollisionResponseParams RP;
	const float Top = float(Cw.Z) + 20.f;   // (from the body centre's height: a corner tucked into a wall must not find the wall's top, r2s1)
	float Lift = 0.f, Clear = 1e9f;
	float Gz[8]; bool bG[8]; int32 NG = 0;
	for (int32 k = 0; k < 8; ++k)
	{
		const FVector P = Cw + C[k];
		FHitResult H;
		bG[k] = GetWorld()->LineTraceSingleByChannel(H, FVector(P.X, P.Y, Top), FVector(P.X, P.Y, P.Z - 3000.f), RJ_ECC_CAR, Q, RP) && H.ImpactNormal.Z > 0.2f;
		Gz[k] = bG[k] ? float(H.ImpactPoint.Z) : 0.f;
		if (!bG[k]) continue;
		++NG;
		Lift = FMath::Max(Lift, Gz[k] - float(P.Z));
	}
	if (NG == 0)
	{
		FVector Gp;
		const float Gd = RJMove()->GroundDistance(100000.f, &Gp);
		if (Gd >= 100000.f) { OutLowAboveGround = NAN; return 0.f; }
		const FQuat Wq = GetActorQuat() * Rel;
		const FVector H = Car.BodyHalfCm;
		const float Ext = FMath::Abs(Wq.GetAxisX().Z) * H.X + FMath::Abs(Wq.GetAxisY().Z) * H.Y + FMath::Abs(Wq.GetAxisZ().Z) * H.Z;
		const float Low = float(Cw.Z) - Ext;
		const float L1 = FMath::Max(float(Gp.Z) - Low, 0.f);
		OutLowAboveGround = Low + L1 - float(Gp.Z);
		return L1;
	}
	for (int32 k = 0; k < 8; ++k) if (bG[k]) Clear = FMath::Min(Clear, float(Cw.Z + C[k].Z) + Lift - Gz[k]);
	OutLowAboveGround = Clear;
	return Lift;
}

/** 2B repair 2 (critic_2b_world 6, D52): the tumbling body pushed out of city geometry: the rotated body box (inset 2 cm) at the pose
 *  against the blocking world (RJ_World, RJ_Trunk, RJ_PropSolid, RJ_PropBigSolid); each overlap's minimum translation (PhysX / Chaos
 *  MTD of that body or instance); a mostly vertical one is the ground (the lift's job), the rest move the actor out horizontally (a
 *  swept move) and take the velocity's part into that face. Returns cm moved */
float ARJCarCharacter::CrashPushOut(const FQuat& Wq, const FVector& Centre)
{
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	static const TArray<FName> Block = { FName(TEXT("RJ_World")), FName(TEXT("RJ_Trunk")), FName(TEXT("RJ_PropSolid")), FName(TEXT("RJ_PropBigSolid")) };
	const FCollisionShape Box = FCollisionShape::MakeBox((Car.BodyHalfCm - FVector(2.f)).ComponentMax(FVector(1.f)));
	TArray<FOverlapResult> Ov;
	FCollisionObjectQueryParams Obj; Obj.AddObjectTypesToQuery(ECC_WorldDynamic); Obj.AddObjectTypesToQuery(ECC_WorldStatic);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarCrashPush), false, this);
	if (!GetWorld()->OverlapMultiByObjectType(Ov, Centre, Wq, Obj, Box, Q) && Ov.Num() == 0) return 0.f;
	FVector Push = FVector::ZeroVector;
	for (const FOverlapResult& O : Ov)
	{
		UPrimitiveComponent* P = O.GetComponent();
		if (!P || !Block.Contains(P->GetCollisionProfileName())) continue;
		const FBodyInstance* B = P->GetBodyInstance(NAME_None, true, O.ItemIndex);
		FMTDResult Mtd;
		if (!B || !B->OverlapTest(Centre, Wq, Box, &Mtd) || Mtd.Distance <= 0.f) continue;
		if (FMath::Abs(Mtd.Direction.Z) > 0.7f) continue;   // the ground under it: the lift
		const FVector D(Mtd.Direction.X, Mtd.Direction.Y, 0.f);
		const FVector Dn = D.GetSafeNormal();
		if (Dn.IsNearlyZero()) continue;
		const FVector Step = Dn * (Mtd.Distance / FMath::Max(float(D.Size()), 0.3f));
		// (the largest push along each direction: two overlapping parts of one wall do not add)
		if (FVector::DotProduct(Push, Dn) < FVector::DotProduct(Step, Dn)) Push += Dn * (FVector::DotProduct(Step, Dn) - FVector::DotProduct(Push, Dn));
	}
	const float Len = float(Push.Size());
	if (Len < 0.1f) return 0.f;
	const FVector Mv = Push + Push.GetSafeNormal() * 1.f;
	const FVector L0 = GetActorLocation();
	FHitResult Hm;
	SetActorLocation(L0 + Mv, true, &Hm, ETeleportType::None);
	URJMovement* M = RJMove();
	const FVector Nn = Push.GetSafeNormal();
	const float Into = float(FVector::DotProduct(M->Velocity, Nn));
	if (Into < 0.f) M->Velocity -= Nn * Into;
	return float(FVector::Dist(GetActorLocation(), L0));
}

void ARJCarCharacter::BeginCarCrash()
{
	URJMovement* M = RJMove();
	M->bCarCrashNew = false;
	const URJMovement::FCarCrashIn In = M->CarCrashIn;
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	// THE HOOK: a def with the robot's crash clips plays the robot's quick-unfold crash from this same launch (3.9: CrashUnfoldTime
	// 0.26 s during the rise, the back-first turn, the back landing, the slide, the get-up; rule 40 with jet rules 21 / 27). Lambo
	// finish (world role): built. The proxy (no robot clips) keeps the car tumble below
	if (RobotCrashReady())
	{
		BeginCarRobotCrash();
		return;
	}
	LastEventNames += TEXT("car_crash_path:proxy ");
	LastEventNames += CrashLawToken();
	CarCrashPhase = 1; CarCrashT = 0.f; CarCrashPhaseT = 0.f; CrashRecoverS = 0.f;
	// the tumble: the body turns over its dig-in edge (wall: toward the wall; drop: along the travel), w0 = vn h / (k^2 + r^2)
	FVector D = In.bDrop ? FVector(In.VelIn.X, In.VelIn.Y, 0.f).GetSafeNormal() : -FVector(In.N.X, In.N.Y, 0.f).GetSafeNormal();
	if (D.IsNearlyZero()) D = GetActorForwardVector();
	CrashAxisW = FVector::CrossProduct(FVector::UpVector, D).GetSafeNormal();   // a positive turn moves the top toward D
	const float L = 2.f * Car.BodyHalfCm.X / 100.f, Hb = 2.f * Car.BodyHalfCm.Z / 100.f, h = Car.BodyHalfCm.Z / 100.f;
	const float K2 = (L * L + Hb * Hb) / 12.f, R2 = 0.25f * L * L + h * h;
	const float VnT = In.bDrop ? FVector(In.VelIn.X, In.VelIn.Y, 0.f).Size() / 100.f : In.Vn;
	CrashW0 = CrashW = FMath::RadiansToDegrees(VnT * h / (K2 + R2));
	// the tumble starts from the body's pose: its turn about the tumble axis (the twist of MeshPivot's rotation about that axis: the
	// air pitch of a nose-down drop, the suspension pitch / jolt of a wall hit), so the crash frame does not pop (l2b2g1c: from 0 the
	// 49 deg nose-down drop snapped level, jet rule 13 on the car CSV)
	{
		const FVector Al = GetActorQuat().Inverse().RotateVector(CrashAxisW).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
		// (the chassis pose shown last frame: MeshPivot itself is identity here, the base's Tick resets it in Drive before TickChassis)
		const FQuat Q0 = FRotator(GPitch + SuspP + JoltP, 0.f, GRoll + SuspR + JoltR).Quaternion();
		const float Dp = Q0.X * Al.X + Q0.Y * Al.Y + Q0.Z * Al.Z;
		CrashAng = FRotator::NormalizeAxis(FMath::RadiansToDegrees(2.f * FMath::Atan2(Dp, float(Q0.W))));
	}
	// 2B repair 2 cont (recheck_2b 3, brief item 3): a wall crash THROWS the body (A17: the nose digs in and the body is thrown up):
	// the tumble is at most the fastest turn whose dig-in corner stays clear of the ground through the CoM's rise (0 < t <= T =
	// vz0 / g), by the contact band at the apex: vz0 t - g t^2 / 2 - (z_low(th0) - z_low(th0 + w t)) >= Band t / T, z_low = the
	// lowest of the body's corners (+-a along D, +-h) turned th about the tumble axis, a = the body's half extent along D. The edge
	// rate w0 = vn h / (k^2 + r^2) with vz0 = 0.15 vn turns the nose corner down at w0 a = 1.23 vz0 (r2g1c crash_30: the nose never
	// left the ground, a 59 deg vault on it). A drop crash starts on the ground (its contact is the dig-in): no cap
	const float CrashWEdge = CrashW0; float CrashWClear = -1.f;
	if (!In.bDrop && In.VelOut.Z > 50.f)
	{
		const FVector Fh = FRotator(0.f, GetActorRotation().Yaw, 0.f).Vector(), Rh = FVector::CrossProduct(FVector::UpVector, Fh);
		const float A = (FMath::Abs(Car.BodyHalfCm.X * float(FVector::DotProduct(Fh, D))) + FMath::Abs(Car.BodyHalfCm.Y * float(FVector::DotProduct(Rh, D)))) / 100.f;
		const float G = FMath::Max(-M->GetGravityZ() / 100.f, 0.1f), Vz0 = In.VelOut.Z / 100.f, T = Vz0 / G;
		const float Th0 = FMath::DegreesToRadians(CrashAng);
		auto ZLow = [A, h](float Th) { const float S = FMath::Sin(Th), C = FMath::Cos(Th); return FMath::Min(FMath::Min(-A * S - h * C, A * S - h * C), FMath::Min(-A * S + h * C, A * S + h * C)); };
		const float Z0 = ZLow(Th0);
		auto Clear = [&](float Wr) {
			for (int32 k = 1; k <= 128; ++k)
			{
				const float Tk = T * float(k) / 128.f;
				if (Vz0 * Tk - 0.5f * G * Tk * Tk - (Z0 - ZLow(Th0 + Wr * Tk)) < CrashClearBand * Tk / T) return false;
			}
			return true;
		};
		const float W0r = FMath::DegreesToRadians(CrashW0);
		if (!Clear(W0r))
		{
			float Lo = 0.f, Hi = W0r;
			for (int32 i = 0; i < 40; ++i) { const float Mid = 0.5f * (Lo + Hi); (Clear(Mid) ? Lo : Hi) = Mid; }
			CrashWClear = FMath::RadiansToDegrees(Lo);
			CrashW0 = CrashW = CrashWClear;
		}
		LastEventNames += FString::Printf(TEXT("car_crash_w:%.3f:%.3f:%.4f:%.3f:%.4f:%.4f "), CrashWEdge, CrashW0, A, CrashAng, Vz0, G);
	}
	CrashLift = 0.f;
	CrashRoll = 0.f; CrashMode = 0; CrashLowIdx = -1; CrashPushDir = 0; CrashFaces = 0; bCrashBodyAir = false; bCrashResting = false; bCrashPushOff = false; CrashPushOutCm = 0.f;   // (the body starts on the ground: a touchdown needs it to leave first)
	Heave = HeaveV = HeaveBase = HeaveDyn = HeaveDynV = 0.f; JoltP = JoltPV = JoltR = JoltRV = 0.f; SuspP = SuspPV = SuspR = SuspRV = 0.f;
	GPitch = GRoll = 0.f; AirPitch = 0.f;
	CrashAt0 = GetActorLocation();
	M->Car.VL = 0.f; M->Car.VT = 0.f; M->Car.YawRate = 0.f;   // no model state through the crash (no step until it ends)
	M->CarWater = 0; M->CarScrape = 0.f;
	// impact FX + cue (as the jet's BeginCrash: sparks, the crash impact system, debris, crash_impact by speed), shake
	{
		UNiagaraSystem* Sys = Cfg && Cfg->CrashImpact ? Cfg->CrashImpact.Get() : LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/RobotJet/FX/NS_CrashImpact.NS_CrashImpact"), nullptr, LOAD_NoWarn | LOAD_Quiet);
		// (2B repair 2, D52 dust: the impact burst at half the jet's size and intensity, the component scaled 0.6: it rose into a cloud
		// that hid the car for ~2 s, r2r1)
		if (Sys) Fx->Spawn(Sys, In.Point, In.N.Rotation(), { { TEXT("Scale"), 0.3f }, { TEXT("Intensity"), FMath::Clamp(In.VelIn.Size() / 12000.f, 0.25f, 1.f) } }, 0.6f);
		Fx->Sparks(In.Point, In.N, 2.f, false);
		if (Cfg && Cfg->Debris) Fx->Spawn(Cfg->Debris, In.Point, In.N.Rotation(), { { TEXT("Scale"), 0.5f } });
	}
	CarCrashCue(Audio, "crash_impact", "wall_hit", FMath::Clamp(0.55f + 0.45f * (In.VelIn.Size() - 2500.f) / 7200.f, 0.55f, 1.f));
	CamShakeT0 = WorldTime; CamShakeAmp = 1.f;
	const FVector Vo = In.VelOut;
	LastEventNames += FString::Printf(TEXT("car_crash:%.3f:%.2f:%.4f:%.4f:%.3f:%d car_crash_v:%.2f:%.2f:%.2f:%.2f:%.2f:%.2f car_crash_n:%.4f:%.4f:%.4f car_crash_e:%.5f:%.4f:%.4f car_crash_at:%.1f:%.1f:%.1f "),
		In.Vn, In.Alpha, Vo.Z / 100.f, FVector(Vo.X, Vo.Y, 0.f).Size() / 100.f, CrashW0, In.bDrop ? 1 : 0, In.VelIn.X, In.VelIn.Y, In.VelIn.Z, Vo.X, Vo.Y, Vo.Z,
		In.N.X, In.N.Y, In.N.Z, In.E, In.DVt, In.VzJet, CrashAt0.X, CrashAt0.Y, CrashAt0.Z);
	UE_LOG(LogRJ, Display, TEXT("car %s CRASH (proxy tumble): vn %.2f m/s alpha %.1f, launch vz %.2f m/s, out h %.2f m/s, tumble %.1f deg/s about %s, drop %d"), *GetName(),
		In.Vn, In.Alpha, Vo.Z / 100.f, FVector(Vo.X, Vo.Y, 0.f).Size() / 100.f, CrashW0, *CrashAxisW.ToCompactString(), In.bDrop ? 1 : 0);
}

void ARJCarCharacter::BeginCarRobotCrash()
{
	// Lambo finish (world role; SPEC_LAMBO 3.9 / A7 / A17, JC P46 / P47 / J17): the real car robot crashes like the jet: the same launch
	// the movement computed (the jet's impact law + A17's dig-in vz = CarCrashLaunchK |v_n|, capped at the jet's 15 m/s only) goes into the
	// jet's BeginCrash (P47 physics: hit stop, the emergency unfold CrashUnfoldTime 0.26 s during the rise, the back-first turn, the
	// back landing, the slide, the lie and the get-up) with the car robot's own clips (UnfoldFall, CrashFallBack, LandBack, GetupBack).
	// Never the proxy's box tumble. The visible car does not move on the crash frame (the centroid is re-anchored after the body numbers
	// change from the Drive capsule to the robot's)
	URJMovement* M = RJMove();
	const URJMovement::FCarCrashIn In = M->CarCrashIn;
	const FVector VOut = In.VelOut;
	const FVector C0 = CentroidWorld();
	CarCrashPhase = 0;
	// the tokens the car crash rules read (40a / 40b: the launch from v_in and n; the same as the proxy's), then the robot's own crash
	LastEventNames += FString::Printf(TEXT("car_crash_path:robot car_crash:%.3f:%.2f:%.4f:%.4f:%.3f:%d car_crash_v:%.2f:%.2f:%.2f:%.2f:%.2f:%.2f car_crash_n:%.4f:%.4f:%.4f car_crash_e:%.5f:%.4f:%.4f car_crash_at:%.1f:%.1f:%.1f "),
		In.Vn, In.Alpha, VOut.Z / 100.f, FVector(VOut.X, VOut.Y, 0.f).Size() / 100.f, 0.f, In.bDrop ? 1 : 0, In.VelIn.X, In.VelIn.Y, In.VelIn.Z, VOut.X, VOut.Y, VOut.Z,
		In.N.X, In.N.Y, In.N.Z, In.E, In.DVt, In.VzJet, GetActorLocation().X, GetActorLocation().Y, GetActorLocation().Z);
	LastEventNames += CrashLawToken();
	// the robot's body numbers: the robot capsule (its bottom kept on the ground when there is room; BeginCrash moves it off a wall
	// first otherwise), the robot's movement numbers and mesh offset, the chassis pose off MeshPivot
	{
		const URJTuning& T = Tu();
		M->TryResize(T.CapsuleRadius, T.CapsuleHalfHeight, TEXT("RJ_RobotPawn"));
	}
	// the crash starts from the body's attitude as shown (the chassis pitch / roll of the last frame: a nose-down drop's ~49 deg, a wall
	// hit's jolt), as the proxy's tumble does: no attitude snap on the crash frame (rule 13)
	const FQuat Shown = GetActorQuat() * FRotator(GPitch + SuspP + JoltP, 0.f, GRoll + SuspR + JoltR).Quaternion();
	LeaveDrive();
	M->bCarDrive = false;
	MeshPivot->SetRelativeRotation(FQuat::Identity);
	PivotOffset = FVector::ZeroVector; MeshPivot->SetRelativeLocation(PivotOffset);
	Att = Shown;
	BeginCrash(In.N, In.Point, In.VelIn, &VOut);
	AbsorbJump(C0);
	// this frame's pivot shows the crash attitude (the base's Tick ran this frame in Drive: identity); a plain set, no crash state (the
	// P47 air step owns the pivot from the next frame: calling it here re-based its turn and cost the back-first frames)
	MeshPivot->SetRelativeRotation(FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion().Inverse() * Att);
	CrashAfterT = 0.f;
	// the chase camera hands over to the robot's crash camera without a cut: the camera manager blends from the chase view of this frame
	// (a camera actor left there) into the pawn's own camera over 0.8 s
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
		if (PC->PlayerCameraManager && Cam)
		{
			const FMinimalViewInfo Pov = PC->PlayerCameraManager->GetCameraCacheView();
			ACameraActor* CA = CrashCamActor.Get();
			if (!CA)
			{
				FActorSpawnParameters Sp; Sp.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
				CA = GetWorld()->SpawnActor<ACameraActor>(Pov.Location, Pov.Rotation, Sp);
				CrashCamActor = CA;
			}
			if (CA)
			{
				CA->SetActorLocationAndRotation(Pov.Location, Pov.Rotation);
				CA->GetCameraComponent()->SetFieldOfView(Pov.FOV);
				CA->GetCameraComponent()->PostProcessSettings = Cam->PostProcessSettings;
				CA->GetCameraComponent()->PostProcessBlendWeight = 1.f;
				PC->SetViewTarget(CA);
				PC->SetViewTargetWithBlend(this, 0.8f, VTBlend_Cubic);
				LastEventNames += TEXT("car_crash_camblend ");
			}
		}
	UE_LOG(LogRJ, Display, TEXT("car %s CRASH (robot): vn %.2f m/s alpha %.1f, launch vz %.2f m/s, out h %.2f m/s, drop %d -> the robot's quick-unfold crash (clips %s %s %s %s)"), *GetName(),
		In.Vn, In.Alpha, VOut.Z / 100.f, FVector(VOut.X, VOut.Y, 0.f).Size() / 100.f, In.bDrop ? 1 : 0, *GetNameSafe(ClipFor("UnfoldFall")), *GetNameSafe(ClipFor("CrashFallBack")),
		*GetNameSafe(ClipFor("LandBack")), *GetNameSafe(ClipFor("GetupBack")));
}

FString ARJCarCharacter::CrashLawToken() const
{
	// Lambo finish (rule 40 on any def): the crash law's constants this pawn's tuning uses (the car robot's are scaled x f, SPEC_LAMBO 4.1),
	// so rules_car_crash.py checks each launch / flight / slide against the numbers the game really used
	const URJTuning& T = Tu();
	return FString::Printf(TEXT("car_crash_k:%.5f:%.5f:%.5f:%.3f:%.3f:%.5f:%.7f:%.4f:%.4f "), T.CrashBounceA, T.CrashBounceP, T.CrashFrictionMu,
		T.CrashBounceUpMax / 100.f, T.CrashDragTerminal / 100.f, T.CrashSlideMu, T.CrashSlideDragK, RJMove()->CarCrashLaunchK, T.CamLenScale);
}

void ARJCarCharacter::OnHitTaken(const FVector& FromDir)
{
	// A9 (3.9: "hits jolt MeshPivot +-1.5 deg for 0.15 s, never the TORSO kick"): in Drive a hit kicks the chassis away from the shot
	// (pitch from a hit ahead / behind, roll from a side hit; |jolt| <= HitJoltDeg), one half-sine over HitJoltTime
	if (Mode != ERJMode::Drive || CarCrashPhase > 0) return;
	const FVector L = GetActorTransform().InverseTransformVectorNoScale(FVector(FromDir.X, FromDir.Y, 0.f).GetSafeNormal());
	const float Deg = Def ? Def->HitJoltDeg : 1.5f;
	FVector2D J(FMath::Clamp(float(L.X), -1.f, 1.f) * Deg, -FMath::Clamp(float(L.Y), -1.f, 1.f) * Deg);   // (pitch: nose up from a hit ahead; roll away from a side hit)
	if (J.Size() > Deg) J = J.GetSafeNormal() * Deg;
	if (J.IsNearlyZero()) J = FVector2D(Deg, 0.f);
	HitJoltAmp = J; HitJoltT0 = WorldTime;
	LastEventNames += FString::Printf(TEXT("car_jolt:%.2f:%.2f "), J.X, J.Y);
}

void ARJCarCharacter::CarCrashTouchdown(float Vz, float Vh)
{
	if (CarCrashPhase != 1 && CarCrashPhase != 2) return;
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	const bool bFirst = CarCrashPhase == 1;
	CarCrashPhase = 2; CarCrashPhaseT = 0.f;
	// (2B repair: no settle target any more; the rigid body on the ground finds its rest face, TickCarCrash / CrashGroundStep)
	(void)Car;
	CrashRest = 0.f;
	const FVector Loc = GetActorLocation();
	const FVector Gp = Loc - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	// (2B repair 2, D52 dust: the touchdown's puff is the body's first touch only (the capsule's landing after it adds none), the
	// footstep dust at 0.8-2 (CrashDust), rising behind the body from the camera)
	if (bFirst) CrashDust(CrashDustAt(Gp), SurfaceAt(Loc), FMath::Clamp(FMath::Sqrt(FMath::Max(Vz * 100.f, 1.f) / 800.f), 0.8f, 2.f));
	Fx->Sparks(CrashDustAt(Gp), FVector::UpVector, FMath::Clamp(Vz / 12.f, 0.25f, 1.f), false);   // (2B repair 2, D52 dust: half the rate, the spark burst without the scrape's smoke)
	const int32 Cue0 = Audio->PlayedThisFrame.Len(), Db0 = Audio->CueDbThisFrame.Len();
	if (bFirst) CarCrashCue(Audio, "crash_land", "landing_heavy", FMath::Clamp(0.5f + Vz / 30.f, 0.5f, 1.f));
	else CarCrashCue(Audio, "landing", "landing", FMath::Clamp(0.35f + Vz / 50.f, 0.35f, 0.6f));
	if (!bInActorTick && !bInCarTick) { PendingCueNames += Audio->PlayedThisFrame.Mid(Cue0); PendingCueDb += Audio->CueDbThisFrame.Mid(Db0); }
	CamShakeT0 = WorldTime; CamShakeAmp = FMath::Clamp(Vz / 12.f, 0.3f, 1.f);
	((bInActorTick || bInCarTick) ? LastEventNames : PendingEventNames) += FString::Printf(TEXT("car_crash_td:%.3f:%.3f:%.2f:%.0f:%.1f:%.1f:%.3f "), Vz, Vh, CrashAng, CrashRest, Loc.X, Loc.Y, CarCrashT);
}

void ARJCarCharacter::TickCarCrash(float Dt)
{
	URJMovement* M = RJMove();
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	CarCrashT += Dt; CarCrashPhaseT += Dt;
	const float Vh = GetVelocity().Size2D();
	// 2B repair (critic_2b_world 3 / 5): the body is a rigid box. In the air it turns freely; its FIRST corner contact with the ground
	// is the touchdown (crash_land, dust: not the capsule's, which can come 0.2-0.3 s later) with the corner impulse (restitution
	// CrashCornerE at the corner, the effective mass of a box turning about its axis: J = -(1 + e) v_cz / (1 + g_z^2 / k_A^2), the
	// actor's vz and the turn rate both take it); on the ground gravity turns it about its lowest corner (it topples over a corner
	// it has the energy to pass, else it rocks back), a face landing keeps 20 % of the turn (CrashGroundStep); it lies on the face
	// it comes to rest on. The recover (phase 4) pushes it over the nearest edge toward its wheels (a roll about the long axis off the
	// roof or a side, a tip about the tumble axis off the nose / tail) up to the balance point; gravity brings it down
	bool bRested = false;
	switch (CarCrashPhase)
	{
	case 1:
		if (CrashMode == 0) CrashAng += CrashW * Dt; else CrashRoll += CrashW * Dt;   // no torque in the air
		if (CarCrashT > 15.f) { LastEventNames += TEXT("car_crash_timeout "); EndCarCrash(); return; }
		break;
	case 2:
	{
		if (!bCrashBodyAir) bRested = CrashGroundStep(Dt, 0.f);
		else if (CrashMode == 0) CrashAng += CrashW * Dt; else CrashRoll += CrashW * Dt;
		if (Vh > 100.f && WorldTime >= NextCrashFxT)
		{
			// (2B repair 2, D52 dust: the scrape puffs of a long roof slide built a cloud that hid the car for 1.5 s, r2r2 crash_drop: at
			// 0.4 of the old rate, behind the body from the camera)
			Fx->Sparks(CrashDustAt(GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight())), -GetVelocity().GetSafeNormal2D(), FMath::Clamp(Vh / 2000.f, 0.12f, 0.6f), true);
			Audio->PlayCue("skid_scrape", 0.6f);
			NextCrashFxT = WorldTime + 0.4f;
		}
		if (bCrashResting && Vh < 50.f && M->IsMovingOnGround())
		{
			CarCrashPhase = 3; CarCrashPhaseT = 0.f;
			static const TCHAR* FaceN[6] = { TEXT("wheels"), TEXT("roof"), TEXT("nose"), TEXT("tail"), TEXT("left"), TEXT("right") };
			const int32 F = CrashFaceNow();
			LastEventNames += FString::Printf(TEXT("car_crash_rest:%.0f:%.3f car_crash_restface:%s:%d "), CrashAng, CarCrashT, FaceN[F], CrashFaces);
		}
		if (CarCrashT > 15.f) { LastEventNames += TEXT("car_crash_timeout "); EndCarCrash(); return; }
		break;
	}
	case 3:
		if (CarCrashPhaseT >= Car.CrashLieTime)
		{
			if (CrashFaceNow() == 0) { EndCarCrash(); return; }   // on its wheels: drive on
			CarCrashPhase = 4; CarCrashPhaseT = 0.f; CrashPushDir = 0;
			LastEventNames += TEXT("car_crash_recover ");
		}
		break;
	case 4:
	{
		const int32 F = CrashFaceNow();
		if (bCrashResting && F == 0) { EndCarCrash(); return; }
		if (CarCrashPhaseT > 6.f) { LastEventNames += TEXT("car_crash_recover_timeout "); EndCarCrash(); return; }
		// 2B repair 2 (recheck_2b 1, D52): the push ends for good once the wheels are down (the first pose with the wheels' face lowest:
		// the body is past the side -> wheels balance point there); the turn rate it lands with (20 % kept by the face impact) cannot
		// pass the next edge (~0.3 J/kg against ~5.4), so gravity rocks it back and it comes to rest on its wheels
		if (F == 0 && !bCrashPushOff) { bCrashPushOff = true; LastEventNames += FString::Printf(TEXT("car_crash_push_off:%.1f:%.3f "), CrashW, CarCrashT); }
		if (bCrashPushOff && bCrashResting && F != 0) { bCrashPushOff = false; LastEventNames += TEXT("car_crash_push_on "); }   // (never seen: it rested off its wheels)
		if (bCrashPushOff)
		{
			CrashGroundStep(Dt, 0.f);
			break;
		}
		if (bCrashResting)
		{
			// the next push: off the roof or a side = a roll about the body's long axis; off the nose / tail = a tip about the tumble
			// axis; toward the wheels (the way the body's up vector rises), nudged 0.05 deg so the pivot edge is that side's
			const FQuat Wq = GetActorQuat() * CrashRelQ();
			const FVector Uw = Wq.GetAxisZ(), Xw = Wq.GetAxisX();
			const int32 Mode = (F == 2 || F == 3) ? 0 : 1;
			if (Mode != CrashMode) { CrashMode = Mode; CrashW = 0.f; }
			const float Dz = float(FVector::CrossProduct(CrashAxisNow(), Uw).Z);
			CrashPushDir = FMath::Abs(Dz) > 0.05f ? (Dz > 0.f ? 1 : -1) : (CrashPushDir != 0 ? CrashPushDir : 1);
			(CrashMode == 0 ? CrashAng : CrashRoll) += 0.05f * CrashPushDir;
			LastEventNames += FString::Printf(TEXT("car_crash_push:%d:%d "), CrashMode, CrashPushDir);
			(void)Xw;
		}
		int32 Low; FVector Rc; float K2;
		const float Ag = CrashGravAlpha(CrashRelQ(), CrashAxisNow(), Low, Rc, K2);
		const bool bBefore = Ag * float(CrashPushDir) < 0.f;   // gravity still holds it back: before the balance point
		const float Push = (bBefore && CrashW * float(CrashPushDir) < CrashPushWMax) ? CrashPushA * float(CrashPushDir) : 0.f;
		CrashGroundStep(Dt, bCrashResting ? CrashPushA * float(CrashPushDir) : Push);
		break;
	}
	default: break;
	}
	(void)bRested;
	// the pose: the tumble about the body centre, lifted so the lowest corner never goes under the ground
	const FQuat Rel = CrashRelQ();
	float Low = 0.f;
	CrashLift = CrashLiftFor(Rel, Low);
	CrashLowLog = Low;
	// 2B repair: a NEW body contact (its lowest corner was in the air last frame): the corner impulse; in the flight it is the touchdown
	if (CarCrashPhase <= 2 && FMath::IsFinite(Low))
	{
		const bool bTouchNow = CrashLift > 0.01f || Low <= 2.5f;   // (the walking capsule floats ~1.9 cm over the floor: l2bRs4 hovered at 0.7-2 cm)
		// 2B repair 2 (recheck_2b 3): in the flight the corner impulse acts from the launch frame on (the body starts on the ground: a
		// tumble that drives its lowest corner down into it is pushed back up by the same contact law, so the body vaults off that
		// corner in an arc instead of standing on it while the capsule flies); the touchdown is still the first contact after the body
		// was in the air
		if (bTouchNow && (bCrashBodyAir || CarCrashPhase == 1))
		{
			FVector C[8]; CrashCorners(Rel, C);
			const FVector Rc = C[CrashLowest(C)] / 100.f;
			const FVector Aw = CrashAxisNow();
			const float Wr = FMath::DegreesToRadians(CrashW);
			const FVector Vcm = M->Velocity / 100.f;
			const float Vcz = float(Vcm.Z + FVector::CrossProduct(Aw * Wr, Rc).Z);
			int32 L2; FVector Rc2; float K2 = 1.f;
			CrashGravAlpha(Rel, Aw, L2, Rc2, K2);
			const float Gz = float(FVector::CrossProduct(Aw, Rc).Z);
			float J = 0.f, Dw = 0.f;
			if (Vcz < -0.3f)
			{
				J = -(1.f + CrashCornerE) * Vcz / (1.f + Gz * Gz / FMath::Max(K2, 0.01f));
				Dw = FMath::RadiansToDegrees(J * Gz / FMath::Max(K2, 0.01f));
				CrashW += Dw;
				if (M->MovementMode == MOVE_Falling) M->Velocity.Z += J * 100.f;
			}
			const bool bTd = CarCrashPhase == 1 && bCrashBodyAir;
			if (bTd || J > 0.f) LastEventNames += FString::Printf(TEXT("car_crash_corner:%.3f:%.3f:%.2f:%.3f:%d "), Vcz, J, Dw, CarCrashT, M->MovementMode == MOVE_Falling ? 1 : 0);
			if (bTd) CarCrashTouchdown(FMath::Max(-float(Vcm.Z), 0.f), float(FVector(Vcm.X, Vcm.Y, 0.f).Size()));
		}
		bCrashBodyAir = !bTouchNow;
	}
	// 2B repair 2 (recheck_2b 3): in the flight the corner contact holds the WHOLE body up: the lift that keeps the lowest corner on the
	// ground moves the actor (the centre of mass) itself, not only the shown body (the corner impulse answers the velocity, this the
	// position the frame step left under the ground), so the shown body is the body the flight law moves (no lift the capsule lacks)
	if (CarCrashPhase == 1 && CrashLift > 0.01f && M->MovementMode == MOVE_Falling)
	{
		const FVector L0 = GetActorLocation();
		SetActorLocation(L0 + FVector(0.f, 0.f, CrashLift), true, nullptr, ETeleportType::None);
		const float Moved = float(GetActorLocation().Z - L0.Z);
		if (Moved > 0.01f) LastEventNames += FString::Printf(TEXT("car_crash_liftmove:%.3f "), Moved);
		CrashLift = CrashLiftFor(Rel, Low);
		CrashLowLog = Low;
	}
	// 2B repair 2 (critic_2b_world 6): out of the city's geometry (walls, facades, parked cars, trunks) before the pose is shown
	CrashPushOutCm = CrashPushOut(GetActorQuat() * Rel, GetActorLocation() + FVector(0.f, 0.f, BodyCentreRel().Z + CrashLift));
	if (CrashPushOutCm > 0.f)
	{
		LastEventNames += FString::Printf(TEXT("car_crash_pushout:%.1f "), CrashPushOutCm);
		CrashLift = CrashLiftFor(Rel, Low);
		CrashLowLog = Low;
	}
	const FVector Cl = BodyCentreRel();
	MeshPivot->SetRelativeRotation(Rel);
	MeshPivot->SetRelativeLocation(PivotOffset + Cl - Rel.RotateVector(Cl) + FVector(0.f, 0.f, CrashLift));
	Att = GetActorQuat() * Rel;
	Aim = FRotator(0.f, GetActorRotation().Yaw, 0.f).Vector();
	// no tunnelling (rule 40t / 39s): the ROTATED body box (inset 5 cm) inside a solid: RJ_PropSolid (SolidPen, rule 39s) / any
	// blocking world geometry (CrashPenLog: RJ_World, RJ_Trunk, RJ_PropSolid, RJ_PropBigSolid)
	{
		static const TArray<FName> Solid = { FName(TEXT("RJ_PropSolid")), FName(TEXT("RJ_PropBigSolid")) };
		static const TArray<FName> Block = { FName(TEXT("RJ_World")), FName(TEXT("RJ_Trunk")), FName(TEXT("RJ_PropSolid")), FName(TEXT("RJ_PropBigSolid")) };
		const FVector C = GetActorLocation() + FVector(0.f, 0.f, BodyCentreRel().Z + CrashLift);
		const FVector Ext = (Car.BodyHalfCm - FVector(5.f)).ComponentMax(FVector(1.f));
		TArray<FOverlapResult> Ov;
		FCollisionObjectQueryParams Obj; Obj.AddObjectTypesToQuery(ECC_WorldDynamic); Obj.AddObjectTypesToQuery(ECC_WorldStatic);
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarCrashPen), false, this);
		GetWorld()->OverlapMultiByObjectType(Ov, C, Att, Obj, FCollisionShape::MakeBox(Ext), Q);
		SolidPen = 0; CrashPenLog = 0;
		for (const FOverlapResult& O : Ov)
		{
			const UPrimitiveComponent* P = O.GetComponent();
			if (!P) continue;
			const FName Pn = P->GetCollisionProfileName();
			if (Solid.Contains(Pn)) SolidPen = 1;
			if (Block.Contains(Pn)) CrashPenLog = 1;
		}
	}
}

void ARJCarCharacter::EndCarCrash()
{
	URJMovement* M = RJMove();
	// 2B repair: the body's heading after the recover (a roll off the roof turns it by 180 deg) becomes the actor's yaw
	{
		const FVector Xw = (GetActorQuat() * CrashRelQ()).GetAxisX();
		const FVector Xh(Xw.X, Xw.Y, 0.f);
		if (Xh.Size() > 0.3f)
		{
			const float Yw = FMath::RadiansToDegrees(FMath::Atan2(float(Xh.Y), float(Xh.X)));
			if (FMath::Abs(FRotator::NormalizeAxis(Yw - GetActorRotation().Yaw)) > 1.f) LastEventNames += FString::Printf(TEXT("car_crash_heading:%.1f "), FRotator::NormalizeAxis(Yw - GetActorRotation().Yaw));
			SetActorRotation(FRotator(0.f, Yw, 0.f));
		}
	}
	LastEventNames += FString::Printf(TEXT("car_crash_end:%.3f "), CarCrashT);
	M->bCarCrash = false;
	CarCrashPhase = 0; CrashAfterT = 0.f; CrashRecoverS = 0.f; bCamHoldAfterCrash = true;
	CrashAng = CrashW = CrashLift = 0.f; CrashRoll = 0.f; CrashMode = 0; bCrashResting = false;
	MeshPivot->SetRelativeRotation(FQuat::Identity);
	MeshPivot->SetRelativeLocation(PivotOffset);
	Att = FRotator(0.f, GetActorRotation().Yaw, 0.f).Quaternion();
	M->Car.VL = 0.f; M->Car.VT = 0.f; M->Car.YawRate = 0.f;   // the next step reads VL / VT from the velocity (at rest)
	M->CarVelN = FVector::ZeroVector;
	// the chassis and the suspension start settled again (as EnterDrive)
	Heave = HeaveV = HeaveBase = HeaveDyn = HeaveDynV = 0.f; LandEaseT = -1.f; bWasAir = false;
	bChassisInit = false; bTravelInit = false;
	for (int32 i = 0; i < 4; ++i) { Travel[i] = TravelV[i] = TravelWant[i] = TravelWantPrev[i] = 0.f; bGroundHit[i] = false; }
}

void ARJCarCharacter::TickDropContact()
{
	// A7 on the body (l2b2g1c): falling faster than CarFatalLandVz with the air pitch nose-down, the body's lowest corner meets the
	// ground before the capsule does (a 40 m drop at 20 m/s: 49 deg nose-down, the nose ~1.3 m under the ground at the capsule's
	// touchdown); the drop crash starts at that contact (the same launch: the floor normal, the velocity then)
	URJMovement* M = RJMove();
	if (CarCrashPhase > 0 || M->bCarCrash || M->IsMovingOnGround() || M->Velocity.Z > -M->CarFatalLandVz) return;
	const FRJCarDef Car = Def ? Def->Car : FRJCarDef();
	// (the chassis pose shown last frame: the base's Tick has already reset MeshPivot to identity this frame)
	const FQuat Rq = FRotator(GPitch + SuspP + JoltP, 0.f, GRoll + SuspR + JoltR).Quaternion();
	const FQuat Wq = GetActorQuat() * Rq;
	const FVector H = Car.BodyHalfCm;
	const float Ext = FMath::Abs(Wq.GetAxisX().Z) * H.X + FMath::Abs(Wq.GetAxisY().Z) * H.Y + FMath::Abs(Wq.GetAxisZ().Z) * H.Z;
	const FVector Cw = GetActorTransform().TransformPosition(PivotOffset + FVector(0.f, 0.f, Heave) + Rq.RotateVector(BodyCentreRel() - PivotOffset));   // the body centre as posed
	FVector Gp, Gn;
	const float Gd = M->GroundDistance(100000.f, &Gp, &Gn);
	if (Gd >= 100000.f) return;
	const float Low = float(Cw.Z) - Ext;
	// this frame's fall still to come (the movement runs after this tick): the contact if the corner reaches the ground in it
	if (Low + M->Velocity.Z * GetWorld()->GetDeltaSeconds() > float(Gp.Z)) return;
	LastEventNames += FString::Printf(TEXT("car_drop_contact:%.2f:%.1f "), -M->Velocity.Z / 100.f, Low - float(Gp.Z));
	M->CarCrashLaunch(Gn.IsNearlyZero() ? FVector::UpVector : Gn, FVector(Cw.X, Cw.Y, Gp.Z), M->Velocity, true);
	BeginCarCrash();
}

void ARJCarCharacter::TickRam()
{
	URJMovement* M = RJMove();
	if (M->bCarRamNew)
	{
		M->bCarRamNew = false;
		// 2B repair 3 (D54): the movement threw the enemy at the contact (ARJCharacter::CarRamKnock: the knockdown with the launch); logged
		// here: the ram, then the throw (the normal's v_n m/s, the launch's horizontal speed along -n and its vz, m/s)
		const int32 Kd = M->CarRamKd;
		LastEventNames += FString::Printf(TEXT("car_ram:%.3f:%.4f:%d:%.3f:%d "), M->CarRamSpeed, M->CarRamLoss, M->CarRamKind, M->CarRamWallLoss, Kd);
		LastEventNames += FString::Printf(TEXT("car_ram_throw:%.4f:%.4f:%.4f:%.4f:%.4f "), M->CarRamVn, -float(FVector::DotProduct(M->CarRamLaunch, M->CarRamN)) / 100.f,
			float(M->CarRamLaunch.Z) / 100.f, float(M->CarRamN.X), float(M->CarRamN.Y));
	}
	RamGapLog = NAN;
	if (M->CarRamActor.IsValid() && GetWorld()->GetTimeSeconds() >= M->CarRamIgnoreUntil) M->CarRamActor.Reset();
	else if (const ARJCharacter* E = Cast<ARJCharacter>(M->CarRamActor.Get()))
	{
		// the two bodies' clearance (cm; < 0 = overlap): the car's body box (the probe's: yaw, half extents, height above the capsule
		// bottom) against the enemy's capsule: the larger of the horizontal gap (box rectangle to the capsule's axis, less its radius)
		// and the vertical one (the capsule's bottom above the box's top, or the box's bottom above the capsule's top)
		const UCapsuleComponent* Ec = E->GetCapsuleComponent();
		const float Er = Ec->GetScaledCapsuleRadius(), Eh = Ec->GetScaledCapsuleHalfHeight();
		const FVector Pe = E->GetActorLocation(), Pc = GetActorLocation();
		const float Yw = FMath::DegreesToRadians(float(GetActorRotation().Yaw));
		const FVector2D D(float(Pe.X - Pc.X), float(Pe.Y - Pc.Y));
		const float Lx = D.X * FMath::Cos(Yw) + D.Y * FMath::Sin(Yw), Ly = -D.X * FMath::Sin(Yw) + D.Y * FMath::Cos(Yw);
		const float Qx = FMath::Max(FMath::Abs(Lx) - M->CarBoxHalf.X, 0.f), Qy = FMath::Max(FMath::Abs(Ly) - M->CarBoxHalf.Y, 0.f);
		const float Out = FMath::Sqrt(Qx * Qx + Qy * Qy), In = FMath::Min(M->CarBoxHalf.X - FMath::Abs(Lx), M->CarBoxHalf.Y - FMath::Abs(Ly));
		const float GapH = (Out > 0.f ? Out : -FMath::Max(In, 0.f)) - Er;
		const float Half = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		const float BoxC = float(Pc.Z) - Half + M->CarBoxZ;
		const float GapV = FMath::Max(float(Pe.Z) - Eh - (BoxC + M->CarBoxHalf.Z), (BoxC - M->CarBoxHalf.Z) - (float(Pe.Z) + Eh));
		RamGapLog = FMath::Max(GapH, GapV);
	}
}

float ARJCarCharacter::CamSolidArm(const FVector& Pivot, const FVector& WantCam, float Arm, float Radius) const
{
	// the camera channel ignores props (RJ_Prop / RJ_PropSolid: Ignore RJCamera, kept for rule J): the car rig sweeps its own sphere
	// against the solid props' components (object query, filtered by profile) and pulls the arm in
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarCamSolid), false, this);
	FCollisionObjectQueryParams Obj; Obj.AddObjectTypesToQuery(ECC_WorldDynamic);
	TArray<FHitResult> Hits;
	GetWorld()->SweepMultiByObjectType(Hits, Pivot, WantCam, FQuat::Identity, Obj, FCollisionShape::MakeSphere(Radius), Q);
	float Best = Arm;
	for (const FHitResult& H : Hits)
	{
		const UPrimitiveComponent* P = H.GetComponent();
		if (!P) continue;
		const FName Pn = P->GetCollisionProfileName();
		if (Pn != FName(TEXT("RJ_PropSolid")) && Pn != FName(TEXT("RJ_PropBigSolid"))) continue;
		if (P->ComponentHasTag(FName(TEXT("RJCarPole")))) continue;   // 2B repair: the posts (SpawnCarPoles) are not a camera obstacle
		Best = FMath::Min(Best, H.bStartPenetrating ? 60.f : FMath::Max(Arm * H.Time - 20.f, 60.f));
	}
	return Best;
}

// ---- Lambo phase 2A2: the chase camera in Drive (SPEC_LAMBO 3.3) ----
float ARJCarCharacter::CarCamPivotZ() const
{
	// the car's visual centre above the actor: the car pose clip's centroid height c_car above the root (= the Drive capsule's
	// bottom, EnterDrive) minus the capsule half height; no centroid track: the capsule centre (the 2A2 pivot)
	const float Half = Def ? Def->Car.Capsule.Y : GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight();
	const URJClipData* CP = ClipFor(TEXT("JetPose"));
	const float CCar = (CP && CP->Centroid.Num() > 0) ? CP->CentroidAt(0.f, Half).Z : Half;
	return CCar - Half;
}

bool ARJCarCharacter::TickVehicleCamera(float Dt)
{
	if (Mode != ERJMode::Drive)
	{
		bCarCamInit = false; CamDist = CamOccl = NAN; CarCamAt = FVector(NAN, NAN, NAN);
		// Lambo finish (item 5): while a transform camera blend runs the base camera is the ROBOT rig (TickTfCam blends it with the chase
		// rig after it); the base's own fold / unfold blend goes toward the jet's rig
		if (bTfCam) { CamBlend = 0.f; CamBlendFrom = CamBlendTo = 0.f; CamBlendDur = 0.f; }
		return false;
	}
	bTfCam = false;   // (Drive: the chase rig itself)
	const URJMovement* M = RJMove();
	const FRJCarModel& K = M->Car;
	const FVector Loc = GetActorLocation();
	const FVector V = GetVelocity();
	const float Spd = V.Size2D();
	const float BodyYaw = GetActorRotation().Yaw;
	const float VelYaw = Spd > 1.f ? FMath::RadiansToDegrees(FMath::Atan2(V.Y, V.X)) : BodyYaw;
	// 3.3 table, tuned on screen in the 2A fix (Tools/lambo/cam_frame.py design; check_2a major 1): the pivot is 100 cm above the
	// car's VISUAL centre c_car (the car pose clip's centroid above the root = the Drive capsule's bottom), not above the capsule
	// centre (+33 cm on the proxy); arm 700 cm at -8 deg about the pivot (3.3's 650 left the rear bumper below the frame at rest:
	// margin -0.057 of the frame height with the pivot on c_car), and the camera itself looks CarCamAim (-6 deg) below the arm:
	// at rest the car's lowest point sits 0.149 of the frame height above the bottom edge (0.119 with the camera 15 deg off the
	// body, the reverse turn's lag); location lag 10; FOV 70 -> 84 (smoothstep v / 97)
	// 2B repair (critic_2b_drive 4): LagMax 250 -> 60 cm (the old lag reached its clamp by ~29 m/s and froze the camera above ~105
	// km/h); the arm itself answers speed and acceleration below (ArmNow)
	const float Arm0 = 700.f, PivotUp = 100.f, Pitch0 = -8.f, CarCamAim = -6.f, LagSpeed = 10.f, LagMax = 60.f, FollowMax = 120.f;
	// 2B repair 2 (lead D52: 35-60 deg slopes are driven on): the pivot's 100 cm is above the car along the GROUND's normal (the chassis
	// plane, eased at 3 /s; world up in the air and in a crash), so on a slope the car is framed as on the flat (with world up the
	// pivot sat 57 cm up the 35 deg face from the car: rolling back toward the camera left the car 0.079 of the frame above the
	// bottom edge, r2s1)
	{
		const bool bGroundN = M->IsMovingOnGround() && CarCrashPhase == 0;
		const FVector UpWant = bGroundN ? FRotationMatrix(FRotator(GPitch, BodyYaw, GRoll)).GetUnitAxis(EAxis::Z) : FVector::UpVector;
		if (!bCarCamInit || CarCamUpN.IsNearlyZero()) CarCamUpN = UpWant;
		else CarCamUpN = FMath::Lerp(CarCamUpN, UpWant, 1.f - FMath::Exp(-12.f * Dt)).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);   // (2B repair 3: 12 /s with the arm's slope tilt, was 3)
	}
	const FVector PivotTrue = Loc + FVector(0.f, 0.f, CarCamPivotZ()) + CarCamUpN * PivotUp;
	// 2B2: the crash camera's pivot height trails the flying car (eased 1.5 /s; back at 4 /s for 2 s after the crash) so the arc
	// shows against the ground; the camera then tilts up to keep the body framed (LookUp below)
	const bool bCrashCam = CarCrashPhase > 0 || CrashAfterT < 2.f;
	if (bCrashCam) CrashCamZ = FMath::FInterpTo(CrashCamZ, float(PivotTrue.Z), Dt, CarCrashPhase > 0 ? 1.5f : 4.f);
	else CrashCamZ = PivotTrue.Z;
	// 2B repair (critic_2b_drive 5): a jump (airborne, not a crash) has air: the pivot follows only 30 % of the climb above the
	// take-off height, the lag capped at JumpLagMax (300 cm); it meets the car again on the way down (continuous: the lag is 0 at
	// the take-off height and below, so a drop off a ledge is followed 1:1); after the landing it eases back at 4 /s. The camera
	// tilts toward the car (<= 12 deg, LookUp below)
	const bool bAirNow = !M->IsMovingOnGround() && CarCrashPhase == 0;
	{
		const float JumpLagK = 0.7f, JumpLagMax = 300.f;
		if (bAirNow)
		{
			if (!bJumpCam) { bJumpCam = true; JumpBaseZ = PivotTrue.Z; JumpCamZ = PivotTrue.Z; }
			const float Up = float(PivotTrue.Z) - JumpBaseZ;
			JumpCamZ = float(PivotTrue.Z) - FMath::Min(JumpLagK * FMath::Max(Up, 0.f), JumpLagMax);
		}
		else if (bJumpCam)
		{
			JumpCamZ = FMath::FInterpTo(JumpCamZ, float(PivotTrue.Z), Dt, 4.f);
			if (FMath::Abs(JumpCamZ - float(PivotTrue.Z)) < 1.f) bJumpCam = false;
		}
		if (bCrashCam) bJumpCam = false;
	}
	const FVector Pivot(PivotTrue.X, PivotTrue.Y, bCrashCam ? CrashCamZ : (bJumpCam ? JumpCamZ : PivotTrue.Z));
	// 2B repair (critic_2b_drive 4): the arm: a speed base 720 -> 820 cm (smoothstep v / 97 m/s; the car keeps ~20 % of the frame
	// width at top speed) + a spring-damper (1.75 Hz, zeta 0.7) on the model's a_long: +60 cm per g of drive (the car pulls away),
	// +80 cm per g of braking toward the camera (it dives in); never below Arm0 (700 cm); no input in a crash (the model is held)
	{
		const float ALong = (bCarCamAccInit && CarCrashPhase == 0 && Dt > 0.f) ? (K.VL - CarCamVLPrev) / Dt : 0.f;
		const float Gs = FMath::Clamp(ALong / FRJCarModel::G, -2.f, 1.5f);
		const float XWant = Gs * (Gs >= 0.f ? 60.f : 80.f);
		const float Wn = 2.f * PI * 1.75f, Zeta = 0.7f;
		if (!bCarCamAccInit) { CarCamAccX = CarCamAccV = 0.f; bCarCamAccInit = true; }
		CarCamAccV += (Wn * Wn * (XWant - CarCamAccX) - 2.f * Zeta * Wn * CarCamAccV) * Dt;
		CarCamAccX += CarCamAccV * Dt;
		CarCamVLPrev = K.VL;
	}
	// 2B repair (critic_2b_drive 7): in a crash the arm backs off to 1200 cm (eased in at 2 /s, out at 0.5 /s after it)
	CrashArmB = FMath::FInterpConstantTo(CrashArmB, CarCrashPhase > 0 ? 1.f : 0.f, Dt, CarCrashPhase > 0 ? 2.f : 0.5f);
	// 2B repair 2 (recheck_2b 4, D52: >= 80 cm of pull-back over 28-97 m/s, never parked on the floor under braking): the speed base
	// 720 -> 900 cm (smoothstep v / 97: 0.80 of its 180 cm lies between 28 and 97 m/s = 144 cm, against <= 60 cm the fading a_long
	// term gives back); the pull-away term adds on it, and the braking dive is taken relative to the base's room above the 2A-fix
	// rest arm (700 cm): dive = -R (1 - e^(x / R)), R = base - 700 (~x for a small dive, never all of R), so the arm keeps moving
	// with the speed under braking and never sits on 700 (the 2A fix: 680 left the car 0.073 from the bottom edge on the 20 deg ramp)
	const float ArmBase = 720.f + 180.f * CarSmooth01(Spd / 9700.f);
	const float ArmRoom = FMath::Max(ArmBase - Arm0, 1.f);
	const float ArmDrive = ArmBase + (CarCamAccX >= 0.f ? CarCamAccX : -ArmRoom * (1.f - FMath::Exp(CarCamAccX / ArmRoom)));
	const float Arm = FMath::Lerp(ArmDrive, 1200.f, CarSmooth01(CrashArmB));
	// the heading the rig follows after 1.0 s without look input: the velocity heading driving forward above 2 m/s, else the
	// BODY heading (reverse, slow); drifting: 0.6 body + 0.4 velocity heading
	float Want = BodyYaw;
	if (!K.bReverse && K.VL > 0.f && Spd > 200.f)
	{
		const bool bDriftNow = K.bDrift || FMath::Abs(FMath::RadiansToDegrees(K.Slip)) > K.P.DriftSlipDeg;
		Want = bDriftNow ? BodyYaw + 0.4f * FRotator::NormalizeAxis(VelYaw - BodyYaw) : VelYaw;
	}
	// 2B2 (rule 39 "<= 45 deg/s after a crash", the jet's crash camera keeps the impact's framing yaw): in the crash the rig holds
	// its yaw; for 6 s after it, it follows at <= 45 deg/s (the recover may have turned the body)
	if (CarCrashPhase > 0) Want = CarCamYaw;
	// 2B repair: after a crash the rig holds its yaw until the car drives off (> 3 m/s; a recover off the roof turned the heading)
	else if (bCamHoldAfterCrash) { if (Spd > 300.f) bCamHoldAfterCrash = false; else Want = CarCamYaw; }
	const float FollowNow = (CarCrashPhase > 0 || CrashAfterT < 6.f) ? 45.f : FollowMax;
	const bool bLook = !In.Look.IsNearlyZero(0.01f);
	CarCamIdleT = bLook ? 0.f : CarCamIdleT + Dt;
	if (!bCarCamInit)
	{
		CarCamYaw = Want; CarCamPitch = Pitch0; CarCamLookBack = 0.f; CarCamLag = Pivot; CarCamLen = Arm; CarCamIdleT = 10.f;
		CarCamDodge = 0.f; CarCamLookUp = 0.f; bCarCamPitchOut = false;
		bCarCamSlopeInit = false;
		bCarCamInit = true;
	}
	if (bLook)
	{
		CarCamYaw = FRotator::NormalizeAxis(CarCamYaw + In.Look.X);
		CarCamPitch = FMath::Clamp(CarCamPitch + In.Look.Y, -60.f, 10.f);   // the controller already flips up / down (J11, 3.3)
	}
	else if (CarCamIdleT >= 1.f)
	{
		const float D = FRotator::NormalizeAxis(Want - CarCamYaw);
		CarCamYaw = FRotator::NormalizeAxis(CarCamYaw + FMath::Clamp(D * FMath::Min(4.f * Dt, 1.f), -FollowNow * Dt, FollowNow * Dt));
		CarCamPitch = FMath::FInterpConstantTo(CarCamPitch, Pitch0, Dt, 30.f);
	}
	// look back [A11]: C (keyboard) / R3 (pad) held = 180 deg in 0.15 s
	CarCamLookBack = FMath::FInterpConstantTo(CarCamLookBack, In.bFreeLook ? 180.f : 0.f, Dt, 180.f / 0.15f);
	// 2A fix: the arm tilts with the ground along the camera's heading (the plane through the four contacts, eased at 3 /s), so on
	// a slope the car is framed as on the flat (car_slope's 13 deg climb left the rear bumper 0.03 of the frame above the edge)
	{
		const FVector Zg = FRotationMatrix(FRotator(GPitch, BodyYaw, GRoll)).GetUnitAxis(EAxis::Z);
		const FVector Hd = FRotator(0.f, CarCamYaw + CarCamLookBack, 0.f).Vector();
		// (2B repair, critic_2b_drive 7: in the air the ground plane is the body's air pitch (49 deg nose-down on the 40 m drop) and
		// the arm followed it to -58 deg; airborne or in a crash the slope tilt goes to 0, at <= 45 deg/s in and 2 s after a crash)
		const bool bNoGround = !M->IsMovingOnGround() || CarCrashPhase > 0;
		const float SlopeWant = bNoGround ? 0.f : FMath::RadiansToDegrees(FMath::Atan2(-FVector::DotProduct(Zg, Hd), FMath::Max(Zg.Z, 0.1f)));
		// 2B repair 3 (D54: 45-60 deg faces; r3s3 / r3s4 rule 39f): eased at the chassis plane's 12 /s (was 3: entering a 45 deg face at
		// 12 m/s the car pitched up at 12 /s while the arm trailed it, the tail 0.008 of the frame above its bottom edge; 8 /s still
		// 0.021); a placement in the air takes the first ground slope at once (start35 was framed for the level air pose)
		if (!bCarCamSlopeInit && !bCamSlopeEaseNext) CarCamSlope = SlopeWant;   // (Lambo finish: after a fold's switch in the air the first ground slope eases: the snap stepped the arm 2 deg = the camera 27 cm up at the touchdown)
		else if (bCrashCam) CarCamSlope = FMath::FInterpConstantTo(CarCamSlope, SlopeWant, Dt, 45.f);
		else CarCamSlope = FMath::FInterpTo(CarCamSlope, SlopeWant, Dt, 12.f);
		bCarCamSlopeInit = bCarCamSlopeInit || !bNoGround;
		if (!bNoGround) bCamSlopeEaseNext = false;
	}
	const FRotator ArmRot0(CarCamPitch + CarCamSlope, FRotator::NormalizeAxis(CarCamYaw + CarCamLookBack), 0.f);   // horizon roll always 0 (rule 39)
	// 2B repair (critic_2b_drive 2): the dodge: the arm pitches down (the camera rises over a parked van / bus) by up to 58 deg
	// while a solid prop blocks the arm now or along the car's path; the smallest of 15 / 30 / 45 / 58 deg that frees the arm (else
	// the freest), eased at 120 deg/s up, 30 down. The arm's soft limit (below) is taken at the dodge it is going to, so it does
	// not pull in while the camera rises over the obstacle; the solid props met by the arm from where the pivot will be 0.15 /
	// 0.3 / 0.45 s on (the car's velocity: a bus is seen ~0.45 s before it reaches the arm; those sweeps skip a start inside)
	UWorld* W = GetWorld();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarCam), false, this);
	const FVector Vh(V.X, V.Y, 0.f);
	auto AheadArm = [&](const FRotator& R) -> float
	{
		float Best = Arm;
		FCollisionQueryParams Qa(SCENE_QUERY_STAT(RJCarCamAhead), false, this);
		FCollisionObjectQueryParams Obj; Obj.AddObjectTypesToQuery(ECC_WorldDynamic);
		for (int32 k = 0; k < 4; ++k)
		{
			const FVector P0 = Pivot + Vh * (0.15f * float(k));
			TArray<FHitResult> Hits;
			W->SweepMultiByObjectType(Hits, P0, P0 - R.Vector() * Arm, FQuat::Identity, Obj, FCollisionShape::MakeSphere(30.f), Qa);
			for (const FHitResult& Hh : Hits)
			{
				const UPrimitiveComponent* Pc = Hh.GetComponent();
				if (!Pc || Hh.bStartPenetrating) continue;
				const FName Pn = Pc->GetCollisionProfileName();
				if (Pn != FName(TEXT("RJ_PropSolid")) && Pn != FName(TEXT("RJ_PropBigSolid"))) continue;
				if (Pc->ComponentHasTag(FName(TEXT("RJCarPole")))) continue;
				Best = FMath::Min(Best, FMath::Max(Arm * Hh.Time - 20.f, 60.f));
			}
		}
		return Best;
	};
	auto DodgeRot = [&](float Dg) { return FRotator(FMath::Max(ArmRot0.Pitch - Dg, -80.f), ArmRot0.Yaw, 0.f); };
	float DodgeWant = 0.f;
	if (AheadArm(ArmRot0) < Arm - 1.f || CamSolidArm(Pivot, CarCamLag - ArmRot0.Vector() * Arm, Arm) < Arm - 1.f)
	{
		static const float Cand[4] = { 15.f, 30.f, 45.f, 58.f };
		float BestLen = -1.f;
		for (float Dg : Cand)
		{
			const FRotator Rc = DodgeRot(Dg);
			const float Lc = FMath::Min(AheadArm(Rc), CamSolidArm(Pivot, CarCamLag - Rc.Vector() * Arm, Arm));
			if (Lc > BestLen + 1.f) { BestLen = Lc; DodgeWant = Dg; }
			if (Lc >= Arm - 1.f) break;
		}
	}
	CarCamDodge = FMath::FInterpConstantTo(CarCamDodge, DodgeWant, Dt, DodgeWant > CarCamDodge ? 120.f : 30.f);
	const FRotator ArmRot = DodgeRot(CarCamDodge);
	// own location lag, clamped (the car drops back up to LagMax at speed: the speed-dependent distance)
	CarCamLag = FMath::VInterpTo(CarCamLag, Pivot, Dt, LagSpeed);
	CarCamLag = Pivot + (CarCamLag - Pivot).GetClampedToMaxSize(LagMax);
	// 2A fix: the lag only ever drops the camera BACK: when the car drives toward the camera (reverse) the lagged pivot runs ahead
	// of the car and would pull the camera in (cam_dist 605 cm in check_2a's reverse); its component along the arm's horizontal
	// direction is removed when positive (continuous: it passes through 0 as the car stops)
	{
		const FVector DirH = FVector(ArmRot.Vector().X, ArmRot.Vector().Y, 0.f).GetSafeNormal();
		const float Ahead = FVector::DotProduct(CarCamLag - Pivot, DirH);
		if (Ahead > 0.f) CarCamLag -= DirH * Ahead;
		// 2B repair 2 (lead D52: steep slopes are driven on): the lag is horizontal only: the height follows the pivot (whose own
		// height already eases in the air and in a crash), so a car rolling back down a 35 deg face toward the camera is not framed
		// from the lagged pivot ~30 cm above it (r2c1: 0.046 of the frame height above the bottom edge)
		CarCamLag.Z = Pivot.Z;
	}
	// collision: a sphere swept from the true pivot to the wanted camera (the HARD limit: the camera never inside); 2B repair
	// (critic_2b_drive 2): the arm shortens at most CarCamStepMax per 1/60 s toward the SOFT limit, only the hard limit cuts deeper
	// at once; it eases back out at 3 /s
	// (the hard limit is swept over the longer of the wanted arm and the current one: a shorter wanted arm is reached at the step
	// limit too, l2bRs3's crash frame cut 68 cm at once)
	const float SweepLen = FMath::Max(Arm, CarCamLen);
	const FVector WantCam = CarCamLag - ArmRot.Vector() * SweepLen;
	FHitResult H;
	float Allowed = SweepLen;
	if (W->SweepSingleByChannel(H, Pivot, WantCam, FQuat::Identity, RJ_ECC_CAMERA, FCollisionShape::MakeSphere(30.f), Q) && !H.bStartPenetrating)
		Allowed = FMath::Max(SweepLen * H.Time - 20.f, 60.f);
	Allowed = FMath::Min(Allowed, CamSolidArm(Pivot, WantCam, SweepLen));   // 2B1 (3.2): no frame inside a bus
	const float Soft = FMath::Min(FMath::Min(Allowed, Arm), AheadArm(DodgeRot(FMath::Max(CarCamDodge, DodgeWant))));
	{
		const float CarCamStepMax = 40.f;
		if (CarCamLen < 0.f) CarCamLen = Soft;
		else if (Soft < CarCamLen) CarCamLen = FMath::Max(Soft, CarCamLen - CarCamStepMax * 60.f * Dt);
		else CarCamLen = FMath::FInterpTo(CarCamLen, Soft, Dt, 3.f);
		CarCamLen = FMath::Min(CarCamLen, Allowed);
	}
	const FVector CamAt = CarCamLag - ArmRot.Vector() * CarCamLen;
	// FOV [A11]
	const float FovNow = FMath::Lerp(70.f, 84.f, CarSmooth01(Spd / 9700.f));
	Boom->bDoCollisionTest = false;
	Boom->bEnableCameraLag = false;
	Boom->bEnableCameraRotationLag = false;
	Boom->SetWorldRotation(ArmRot);
	Boom->TargetArmLength = CarCamLen;
	// 2B1: the hit / landing shake (deterministic: two sines under a 0.12 s decay, never the RNG), up to 6 cm at amplitude 1
	{
		FVector Shake = FVector::ZeroVector;
		const float St = WorldTime - CamShakeT0;
		if (St >= 0.f && St < 0.4f)
		{
			const float A = CamShakeAmp * 6.f * FMath::Exp(-St / 0.12f);
			Shake = FVector(0.f, A * FMath::Sin(2.f * PI * 13.f * St), A * FMath::Sin(2.f * PI * 17.f * St + 1.f));
		}
		Boom->SocketOffset = Shake;
	}
	Boom->TargetOffset = CarCamLag - Boom->GetComponentLocation();
	Cam->SetFieldOfView(FovNow);
	// 2B2: the crash camera tilts up by the angle between the car's true height and the trailing pivot's, seen from the camera
	float LookUpWant = 0.f;
	if (bCrashCam || bJumpCam)
	{
		const FVector B(CarCamLag.X, CarCamLag.Y, PivotTrue.Z - PivotUp + (CarCrashPhase > 0 ? CrashLift : 0.f)), B0(CarCamLag.X, CarCamLag.Y, CarCamLag.Z - PivotUp);
		auto PitchTo = [&](const FVector& X) { const FVector Dv = X - CamAt; return FMath::RadiansToDegrees(FMath::Atan2(float(Dv.Z), FMath::Max(float(Dv.Size2D()), 1.f))); };
		if (bCrashCam)
		{
			const float Wt = CarCrashPhase > 0 ? 1.f : FMath::Clamp(1.f - CrashAfterT / 2.f, 0.f, 1.f);
			LookUpWant = FMath::Clamp(PitchTo(B) - PitchTo(B0), -30.f, 45.f) * Wt;
			// 2B repair (critic_2b_drive 7): the crash camera never looks down steeper than -35 deg
			if (CarCrashPhase > 0) LookUpWant = FMath::Max(LookUpWant, -35.f - (ArmRot.Pitch + CarCamAim));
		}
		else
		{
			// the jump: the car rises in the frame by up to 10 deg of view; only the excess is tilted after (<= 12 deg), so it stays framed
			const float Dp = PitchTo(B) - PitchTo(B0);
			LookUpWant = FMath::Clamp(FMath::Sign(Dp) * FMath::Max(FMath::Abs(Dp) - 10.f, 0.f), -12.f, 12.f);
		}
	}
	// 2B repair (critic_2b_drive 7): the look-up turns at <= 60 deg/s (the drop crash's body contact whipped it ~170 deg/s)
	CarCamLookUp = FMath::FInterpConstantTo(CarCamLookUp, LookUpWant, Dt, 60.f);
	// (in and 2 s after a crash the camera's TOTAL pitch (arm + aim + look-up) turns at <= 55 deg/s: the look-up absorbs the rest)
	if (bCrashCam && bCarCamPitchOut)
	{
		const float Tot = ArmRot.Pitch + CarCamAim + CarCamLookUp;
		const float Lim = FMath::Clamp(Tot, CarCamPitchOut - 55.f * Dt, CarCamPitchOut + 55.f * Dt);
		CarCamLookUp += Lim - Tot;
	}
	CarCamPitchOut = ArmRot.Pitch + CarCamAim + CarCamLookUp; bCarCamPitchOut = true;
	const float LookUp = CarCamLookUp;
	Cam->SetRelativeRotation(FRotator(CarCamAim + LookUp, 0.f, 0.f));   // the look-at offset: CarCamAim below the arm (horizon roll 0)
	CamFov = CamFovBase = CarCamFovNow = FovNow;
	CarCamRot = FRotator(ArmRot.Pitch + CarCamAim + LookUp, ArmRot.Yaw, 0.f);   // the camera's own rotation (logged, rule 39f)
	CarCamAt = CamAt;
	CamRot = FRotator(FMath::Clamp(ArmRot.Pitch, -70.f, 15.f), ArmRot.Yaw, 0.f);   // the robot rig continues from here
	P46CamLoc = CamAt; P46CamQ = CarCamRot.Quaternion(); P46CamFov = FovNow;
	SetLookCamAt(CamAt, CarCamLag);
	if (bMeshNearCamHidden)
	{
		bMeshNearCamHidden = false;
		TArray<USkeletalMeshComponent*> Meshes; GetComponents<USkeletalMeshComponent>(Meshes);
		for (USkeletalMeshComponent* SK : Meshes) SK->SetOwnerNoSee(false);
	}
	// rule 39 inputs: camera distance to the car centre, and occlusion (a camera-channel line from the camera to the car centre)
	CamDist = FVector::Dist(CamAt, Loc);
	FHitResult Ho;
	CamOccl = W->LineTraceSingleByChannel(Ho, CamAt, Loc, RJ_ECC_CAMERA, Q) ? 1.f : 0.f;
	// 2B1 (rule 39, car_props): the camera point inside an RJ_PropSolid / RJ_PropBigSolid
	{
		TArray<FOverlapResult> Ov;
		FCollisionObjectQueryParams Obj; Obj.AddObjectTypesToQuery(ECC_WorldDynamic);
		W->OverlapMultiByObjectType(Ov, CamAt, FQuat::Identity, Obj, FCollisionShape::MakeSphere(10.f), Q);
		CamSolid = 0;
		for (const FOverlapResult& O : Ov)
			if (O.GetComponent() && !O.GetComponent()->ComponentHasTag(FName(TEXT("RJCarPole"))) && (O.GetComponent()->GetCollisionProfileName() == FName(TEXT("RJ_PropSolid")) || O.GetComponent()->GetCollisionProfileName() == FName(TEXT("RJ_PropBigSolid")))) CamSolid = 1;
	}
	DbgCamDrive();   // Lambo finish (item 11): -rjdbgcam's fixed orbit view in Drive too (evidence renders)
	// the control card auto-hide (as the robot rig's end of TickCamera)
	if (!bCardAutoHidden)
	{
		if (LookReadyAt >= 0.f) CardT += Dt;
		if (!bShowControls) bCardAutoHidden = true;
		else if (CardT > 12.f) { bShowControls = false; bCardAutoHidden = true; }
	}
	return true;
}

int32 ARJCarCharacter::HudGear() const { return RJMove()->Car.Gear; }
float ARJCarCharacter::HudRpm() const { return RJMove()->Car.Rpm; }
float ARJCarCharacter::HudRpmRed() const { return RJMove()->Car.P.RpmRed; }
float ARJCarCharacter::HudSpeedCm() const
{
	// 2B repair 3 (recheck_2b2 nit): on the ground the speed ALONG the floor (the horizontal velocity laid on the floor's plane, the
	// floor-frame model's own speed; a 35 deg face reads 71 -> 62 km/h, not the horizontal 70 -> 52), else the horizontal (never the fall)
	const URJMovement* M = RJMove();
	const FVector V = M->Velocity;
	// (the plane the velocity was laid on this step, CarVelN; the floor under the car before the first step)
	const FVector N = M->CarVelN.Z > 0.1f ? M->CarVelN : M->CarFloorN;
	if (M->IsMovingOnGround() && !M->bCarCrash && N.Z > 0.1f)
		return float(FVector(V.X, V.Y, -(V.X * N.X + V.Y * N.Y) / N.Z).Size());
	return float(V.Size2D());
}

// ---- CSV (SPEC_LAMBO 4.2 + the model columns) ----
// the gaps from the LATEST wheel readback: tyre bottom (the posed hub after travel, minus r along the wheel plane's down) minus
// the ground traced under it, in that evaluation's mesh transform (cm; nan = no readback / no ground)
void ARJCarCharacter::GapsNow(float Out[4], uint64& Frame) const
{
	for (int32 i = 0; i < 4; ++i) Out[i] = NAN;
	Frame = 0;
	URJAnimInstance* A = RJAnim();
	FRJWheelOut O[4]; FTransform MW;
	if (!A || !Def || Def->Car.Wheels.Num() < 4 || !A->LastWheelOut(O, MW, Frame)) return;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJCarGap), false, this);
	for (int32 i = 0; i < 4; ++i)
	{
		if (!O[i].bValid) continue;
		const FVector Hub = MW.TransformPosition(O[i].HubCS);
		const FVector Axle = MW.TransformVectorNoScale(O[i].AxleCS);
		const float REff = Def->Car.Wheels[i].RadiusCm * FMath::Sqrt(FMath::Max(1.f - Axle.Z * Axle.Z, 0.f));
		float HubZ = 0.f, Gap = 0.f;
		if (TyreProfile(GetWorld(), Q, Hub, FRotator(0.f, GetActorRotation().Yaw, 0.f).Vector(), REff, HubZ, Gap, TyreUp(RJMove()->CarFloorN))) Out[i] = Gap;   // 2B1: the profile
	}
}

FString ARJCarCharacter::VehicleLogCols() const
{
	if (Mode != ERJMode::Drive) return TEXT("car,0,0,0,0,0,0,0,0,0,0,0,0,nan,nan,nan,nan,0,0,nan,nan");
	const URJMovement* M = RJMove();
	const FRJCarModel& K = M->Car;
	const URJMovement::FCarStepLog& L = M->CarLast;
	// wheel_w: the true rad/s of the rear (driven) left wheel from vL; wheel_step_deg: the SHOWN step of the rear left rim this frame
	// (deg, + = rolling forward; capped, 0 under the handbrake); wheel_blur: the spin-blur weight (2A2); gap_*: the posed tyre
	// bottom minus the ground under it (readback); susp_*: the weight-transfer pitch / roll on MeshPivot (deg, UE signs; the
	// ground plane is car_gpitch / car_groll); cam_dist / cam_occl: the chase camera (3.3)
	float G[4]; uint64 Fr = 0;
	GapsNow(G, Fr);
	auto Nf = [](float X) { return FMath::IsFinite(X) ? FString::Printf(TEXT("%.3f"), X) : FString(TEXT("nan")); };
	// (pedals and stick at 6 decimals since 2A2: at the 28 deg lock a 4-decimal stick is 0.0028 deg of wheel, above
	// car_model_check's 0.001 deg one-step tolerance on car_steer_sweep)
	return FString::Printf(TEXT("car,%.6f,%.6f,%d,%.6f,%.4f,%.4f,%.4f,%d,%.0f,%.4f,%.4f,%.4f,%s,%s,%s,%s,%.4f,%.4f,%s,%s"),
		L.Th, L.Br, L.Hb ? 1 : 0, L.St, FMath::RadiansToDegrees(K.Steer), FMath::RadiansToDegrees(K.Slip),
		FMath::RadiansToDegrees(K.YawRate), K.Gear, K.Rpm, K.VL / FMath::Max(M->CarRadius[2], 0.01f), ShownStepDeg[2], BlurA,
		*Nf(G[0]), *Nf(G[1]), *Nf(G[2]), *Nf(G[3]), SuspP, SuspR, *Nf(CamDist), *Nf(CamOccl));
}

const TCHAR* ARJCarCharacter::CarLogHeader()
{
	return TEXT("car_vl,car_vt,car_yawdeg,car_lock_deg,car_dt,car_n,car_step,car_gl,car_gt,car_slope,car_rev,car_shift,car_drift,")
		TEXT("car_ang_fl,car_ang_fr,car_ang_rl,car_ang_rr,car_wr_cm,car_wf_cm,")
		TEXT("car_pang_fl,car_pang_fr,car_pang_rl,car_pang_rr,car_vang_fl,car_vang_fr,car_vang_rl,car_vang_rr,car_pin_rl,car_steer_pose,")
		TEXT("car_hubdrift,car_eval_lag,car_trav_fl,car_trav_fr,car_trav_rl,car_trav_rr,car_gpitch,car_groll,car_kspk,car_vstep_fl,car_vstep_rr,car_tstep_rl,")
		// 2A fix: the camera pose (rule 39f on-screen check), the root height, the other three group bones' posed steer (36s), the
		// rear-left hub in the world (the 4.4 wheel crop) and the shown-rim cap divisor (frames per capture while -rjshots is on)
		TEXT("car_cam_x,car_cam_y,car_cam_z,car_cam_pitch,car_cam_yaw,car_cam_fov,car_root_z,car_steer_pose_fr,car_steer_pose_rl,")
		TEXT("car_steer_pose_rr,car_hub_rl_x,car_hub_rl_y,car_hub_rl_z,car_cap_div,")
		// 2B1: the step's start state (the mirror replays from it), the environment inputs, water depth, airborne, the body heave and
		// the kerb step it absorbed, this row's wall contact (3.9 kind -1 none / 0 slide / 1 deflect / 2 crash) and landing (3.2 kind
		// -1 none / 0 soft / 1 hard / 2 bottomed out / 3 drop crash), the body / camera inside an RJ_PropSolid, the box probe's pitch
		TEXT("car_vl0,car_vt0,car_yr0,car_water,car_scrape,car_wdepth,car_air,car_heave,car_stepdz,car_hit_kind,car_hit_vn,car_hit_alpha,")
		TEXT("car_hit_loss,car_yawkick,car_land_kind,car_land_vz,car_land_keep,car_solid_pen,car_cam_solid,car_box_pitch,car_bump,")
		// 2B2: the crash (0 none, 1 flight, 2 ground, 3 lie, 4 recover), its clock, the tumble angle / rate about the tumble axis, the
		// lift, the rotated body's lowest point above the ground (cm), the rotated body (inset 5 cm) inside blocking geometry, the
		// body's up-vector z and its centre's height (cm, world)
		TEXT("car_crash,car_cr_t,car_cr_ang,car_cr_w,car_cr_lift,car_cr_low,car_cr_pen,car_body_upz,car_body_cz,")
		// 2B repair: the slide law this step (DriftLatK), the contact's same-frame slide (cm moved / wanted) and the nose's angle into
		// the surface before it (deg), the camera arm (cm), its dodge (deg), the acceleration arm (cm), the SHOWN front steer (deg),
		// the camera's look-up (deg)
		TEXT("car_driftnow,car_hit_rest,car_hit_restw,car_hit_into,car_arm,car_dodge,car_arm_acc,car_steer_vis,car_cam_lookup,car_body_low,car_nose_clamp,car_chassis_push,")
		// 2B repair 3: the HUD's speed (km/h, along the floor on the ground), the rammed enemy's clearance (cm)
		TEXT("car_hud_kmh,car_ram_gap,")
		// Lambo finish (transforms): the V12 model (sound rpm, load, gain dB, the louder band, limiter, master fade, low-pass Hz), the tyre
		// roll / squeal / wind / off-load volumes; the stage meshes' StageFade (43, 34, 32) and LampOn; cruise-hold / run-hold on
		TEXT("car_eng_rpm,car_eng_load,car_eng_db,car_eng_band,car_eng_lim,car_eng_fade,car_eng_lpf,car_roll_vol,car_squeal_vol,car_wind_vol,car_off_vol,")
		TEXT("car_fade43,car_fade34,car_fade32,car_lamp,car_cruise,car_runhold,car_tfcam_w");
}

FString ARJCarCharacter::CarLogNeutral()
{
	return TEXT("0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,nan,nan,nan,nan,nan,nan,nan,nan,nan,nan,nan,nan,0,0,0,0,0,0,0,0,0,0,")
		TEXT("nan,nan,nan,nan,nan,nan,nan,nan,nan,nan,nan,nan,nan,0,")
		TEXT("0,0,0,0,0,0,0,0,0,-1,0,0,0,0,-1,0,1,0,0,0,0,")
		TEXT("0,0,0,0,0,nan,0,1,nan,")
		TEXT("0,0,0,0,nan,0,0,0,0,nan,0,0,0,nan,")
		TEXT("0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,0,0,-1");
}

FString ARJCarCharacter::CarLogCols() const
{
	const URJMovement* M = RJMove();
	const FRJCarModel& K = M->Car;
	const URJMovement::FCarStepLog& L = M->CarLast;
	const bool bD = Mode == ERJMode::Drive;
	FString S = FString::Printf(TEXT("%.4f,%.4f,%.4f,%.4f,%.9f,%d,%lld,%.6f,%.6f,%.4f,%d,%.4f,%d,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f"),
		bD ? K.VL * 100.f : 0.f, bD ? K.VT * 100.f : 0.f, K.YawDeg, FMath::RadiansToDegrees(K.Lock), (bD && M->CarFrame == GFrameCounter) ? M->CarDtFrame : 0.f,
		(bD && M->CarFrame == GFrameCounter) ? M->CarStepsFrame : 0, M->CarStep, L.GL, L.GT, L.SlopeDeg, K.bReverse ? 1 : 0, K.ShiftT, K.bDrift ? 1 : 0,
		FMath::RadiansToDegrees(K.Spin[0]), FMath::RadiansToDegrees(K.Spin[1]), FMath::RadiansToDegrees(K.Spin[2]),
		FMath::RadiansToDegrees(K.Spin[3]), M->CarRadius[2] * 100.f, M->CarRadius[0] * 100.f);
	// 2A2 readback (the LATEST wheel post-pass): pang = the part bone's UNCAPPED angle read back from its transforms (wrapped,
	// model sign), vang = the SHOWN angle the bone has, pin_rl = the uncapped input that evaluation got (rear left), steer_pose =
	// the front left group bone's posed turn (deg, + = right), hubdrift = the worst part-hub move under the spin (cm),
	// eval_lag = game frames between that evaluation's fill and this row (0 = this frame's pose)
	URJAnimInstance* A = RJAnim();
	FRJWheelOut O[4]; FTransform MW; uint64 Fr = 0;
	const bool bO = bD && A && A->LastWheelOut(O, MW, Fr) && O[0].bValid;
	float Hd = 0.f;
	if (bO) for (int32 i = 0; i < 4; ++i) Hd = FMath::Max(Hd, O[i].HubDriftCm);
	if (bO)
		S += FString::Printf(TEXT(",%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.5f,%lld"),
			O[0].UncDeg, O[1].UncDeg, O[2].UncDeg, O[3].UncDeg, O[0].ShownDeg, O[1].ShownDeg, O[2].ShownDeg, O[3].ShownDeg,
			O[2].UncInDeg, O[0].SteerDeg, Hd, (long long)(GFrameCounter - Fr));
	else S += TEXT(",nan,nan,nan,nan,nan,nan,nan,nan,nan,nan,nan,nan");
	const int32 Kspk = (Def && Def->Car.Wheels.Num() > 0) ? (Def->Car.Wheels[0].KSpokes > 0 ? Def->Car.Wheels[0].KSpokes : 40) : 40;
	S += FString::Printf(TEXT(",%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%d,%.4f,%.4f,%.4f"), bD ? Travel[0] : 0.f, bD ? Travel[1] : 0.f,
		bD ? Travel[2] : 0.f, bD ? Travel[3] : 0.f, bD ? GPitch : 0.f, bD ? GRoll : 0.f, Kspk, bD ? ShownStepDeg[0] : 0.f,
		bD ? ShownStepDeg[3] : 0.f, bD ? TrueStepDeg[2] : 0.f);
	// 2A fix columns (nan outside Drive / without a readback)
	auto Nf = [](float X) { return FMath::IsFinite(X) ? FString::Printf(TEXT("%.3f"), X) : FString(TEXT("nan")); };
	const bool bCam = bD && FMath::IsFinite(CarCamAt.X);
	S += FString::Printf(TEXT(",%s,%s,%s,%s,%s,%s,%s"), *Nf(bCam ? CarCamAt.X : NAN), *Nf(bCam ? CarCamAt.Y : NAN), *Nf(bCam ? CarCamAt.Z : NAN),
		*Nf(bCam ? CarCamRot.Pitch : NAN), *Nf(bCam ? CarCamRot.Yaw : NAN), *Nf(bCam ? CarCamFovNow : NAN),
		*Nf(bD ? GetActorLocation().Z - (Def ? Def->Car.Capsule.Y : GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()) : NAN));
	if (bO)
	{
		const FVector HubW = MW.TransformPosition(O[2].HubCS);
		S += FString::Printf(TEXT(",%.4f,%.4f,%.4f,%.3f,%.3f,%.3f"), O[1].SteerDeg, O[2].SteerDeg, O[3].SteerDeg, HubW.X, HubW.Y, HubW.Z);
	}
	else S += TEXT(",nan,nan,nan,nan,nan,nan");
	S += FString::Printf(TEXT(",%d"), bD ? CapDiv : 0);
	// 2B1 columns
	const bool bHit = bD && ContactSeq != LoggedContactSeq, bLand = bD && LandSeq != LoggedLandSeq;
	LoggedContactSeq = ContactSeq; LoggedLandSeq = LandSeq;
	S += FString::Printf(TEXT(",%.4f,%.4f,%.4f,%d,%.2f,%.3f,%d,%.3f,%.3f,%d,%.3f,%.2f,%.3f,%.4f,%d,%.3f,%.4f,%d,%d,%.3f,%.3f"),
		bD ? M->CarVL0 * 100.f : 0.f, bD ? M->CarVT0 * 100.f : 0.f, bD ? FMath::RadiansToDegrees(M->CarYR0) : 0.f, bD ? L.Water : 0, bD ? L.Scrape : 0.f,
		bD ? WaterDepthM : 0.f, (bD && !M->IsMovingOnGround()) ? 1 : 0, bD ? Heave : 0.f, bD ? StepDzLog : 0.f,
		bHit ? ContactKindLog : -1, bHit ? ContactVnLog : 0.f, bHit ? ContactAlphaLog : 0.f, bHit ? ContactLossLog : 0.f, bHit ? YawKickLog : 0.f,
		bLand ? LastLandKind : -1, bLand ? LastLandVz : 0.f, bLand ? 1.f - LastLandLoss : 1.f, bD ? SolidPen : 0, bD ? CamSolid : 0, bD ? GPitch : 0.f, bD ? BumpPushLog : 0.f);
	// 2B2 columns
	{
		const bool bC = bD && CarCrashPhase > 0;
		const FQuat Wq = MeshPivot->GetComponentQuat();
		const float Cz = bD ? float(GetActorLocation().Z) + BodyCentreRel().Z + (bC ? CrashLift : Heave) : NAN;
		S += FString::Printf(TEXT(",%d,%.4f,%.3f,%.3f,%.3f,%s,%d,%.5f,%s"), bC ? CarCrashPhase : 0, bC ? CarCrashT : 0.f, bC ? CrashAng : 0.f, bC ? CrashW : 0.f,
			bC ? CrashLift : 0.f, *Nf(bC ? CrashLowLog : NAN), bC ? CrashPenLog : 0, bD ? float(Wq.GetAxisZ().Z) : 1.f, *Nf(Cz));
	}
	// 2B repair columns
	S += FString::Printf(TEXT(",%d,%.3f,%.3f,%.3f,%s,%.3f,%.3f,%.4f,%.3f"), (bD && K.bDriftNow) ? 1 : 0, bHit ? RestMovedLog : 0.f, bHit ? RestWantLog : 0.f,
		bHit ? IntoLog : 0.f, *Nf(bCam ? CarCamLen : NAN), bD ? CarCamDodge : 0.f, bD ? CarCamAccX : 0.f, bD ? FMath::RadiansToDegrees(SteerVis) : 0.f, bD ? CarCamLookUp : 0.f);
	// the posed body's lowest corner above the ground under the car (cm; outside a crash, the chassis pose shown), the air-pitch clamp
	float BodyLow = NAN;
	if (bD && CarCrashPhase == 0)
	{
		FVector Gp;
		if (M->GroundDistance(100000.f, &Gp) < 100000.f)
		{
			const FQuat Wq = MeshPivot->GetComponentQuat();
			const FVector Hb = (Def ? Def->Car : FRJCarDef()).BodyHalfCm;
			const float Ext = FMath::Abs(Wq.GetAxisX().Z) * Hb.X + FMath::Abs(Wq.GetAxisY().Z) * Hb.Y + FMath::Abs(Wq.GetAxisZ().Z) * Hb.Z;
			const FVector Cb = MeshPivot->GetComponentTransform().TransformPosition(BodyCentreRel() - PivotOffset);
			BodyLow = float(Cb.Z) - Ext + (Def ? Def->Car : DefaultCarDef()).ChassisClearCm - float(Gp.Z);   // the CHASSIS bottom (the box holds the tyres)
		}
	}
	S += FString::Printf(TEXT(",%s,%d,%.3f"), *Nf(BodyLow), (bD && CarCrashPhase == 0 && bNoseClamp) ? 1 : 0, bD ? ChassisPushLog : 0.f);
	// 2B repair 3: the HUD's speed figure (km/h: along the floor on the ground) and the rammed enemy's clearance (cm, 3 s after a ram)
	S += FString::Printf(TEXT(",%.3f,%s"), bD ? HudSpeedCm() * 0.036f : 0.f, *Nf(bD ? RamGapLog : NAN));
	// Lambo finish (transforms): the engine model, the tyre / wind loops, the stage fades, the lamps, the holds (every mode)
	S += FString::Printf(TEXT(",%.1f,%.4f,%.3f,%d,%.4f,%.4f,%.0f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.2f,%d,%d"), EngRpm, EngLoad, EngGainDb, EngBand, EngLim,
		EngFade, EngLpf, TyreRollVol, TyreSquealVol, WindVol, OffloadVol, StageFadeNow[0], StageFadeNow[3], StageFadeNow[4], LampOnNow,
		bCruise ? 1 : 0, (bRunHold && Mode == ERJMode::Robot) ? 1 : 0);
	S += FString::Printf(TEXT(",%.4f"), bTfCam ? TfCamW : -1.f);   // the transform camera's chase-rig weight (-1 = no blend running)
	return S;
}
