#include "RJCharacter.h"
#include "Misc/ScopeExit.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RobotJetWorld.h"
#include "RJMovement.h"
#include "RJAnimInstance.h"
#include "RJClipData.h"
#include "RJGameConfig.h"
#include "RJAudioCues.h"
#include "RJAudioComponent.h"
#include "RJFxComponent.h"
#include "RJTuning.h"
#include "RJCombatComponent.h"   // P44-combat
#include "RJTransformerDef.h"   // Lambo phase 1
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "GameFramework/PlayerStart.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Animation/AnimSequence.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "CollisionQueryParams.h"
#include "Engine/Texture.h"
#include "Materials/MaterialInterface.h"
#include "MaterialShared.h"
#include "Misc/App.h"
#include "ShaderCompiler.h"

// ================================================================================================ clip clock
void FRJClipClock::Start(URJClipData* C, float At, float InRate, bool bInLoop)
{
	Clip = C; T = At; PrevT = At - 1e-4f; Rate = InRate; bLoop = bInLoop; bWrapped = false; bFinished = false;
}

float FRJClipClock::Length() const { return Clip ? Clip->GetLength() : 0.f; }

void FRJClipClock::Advance(float Dt)
{
	if (!Clip) return;
	const float L = Length();
	T += Dt * Rate;
	if (bLoop && L > 1e-3f)
	{
		while (T >= L) { T -= L; bWrapped = true; }
		while (T < 0.f) T += L;
	}
	else if (T >= L) { T = L; bFinished = true; }
}

// ================================================================================================ construction
ARJCharacter::ARJCharacter(const FObjectInitializer& OI)
	: Super(OI.SetDefaultSubobjectClass<URJMovement>(ACharacter::CharacterMovementComponentName))
{
	const URJTuning& T = Tu();
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	UCapsuleComponent* Cap = GetCapsuleComponent();
	Cap->InitCapsuleSize(T.CapsuleRadius, T.CapsuleHalfHeight);
	Cap->SetCollisionProfileName(TEXT("RJ_RobotPawn"));
	Cap->SetGenerateOverlapEvents(true);
	bUseControllerRotationPitch = false; bUseControllerRotationYaw = false; bUseControllerRotationRoll = false;

	// SPEC 3: Capsule -> MeshPivot (capsule centre; carries the jet attitude) -> SK_Robot43 leader at (0,0,-400) yaw -90
	// -> the four follower stages attached to the leader with identity transforms (SetLeaderPoseComponent in BeginPlay).
	MeshPivot = CreateDefaultSubobject<USceneComponent>(TEXT("MeshPivot"));
	MeshPivot->SetupAttachment(Cap);
	USkeletalMeshComponent* SK = GetMesh();
	SK->SetupAttachment(MeshPivot);
	SK->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -T.CapsuleHalfHeight), FRotator(0.f, -90.f, 0.f));
	SK->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	SK->SetAnimInstanceClass(URJAnimInstance::StaticClass());
	auto SetupStage = [](USkeletalMeshComponent* C)
	{
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetLightingChannels(true, true, false);
		C->BoundsScale = 1.5f;
		C->bCastDynamicShadow = true;
		C->bEnableUpdateRateOptimizations = false;
	};
	SetupStage(SK);
	auto MakeFollower = [&](const TCHAR* Name) -> USkeletalMeshComponent*
	{
		USkeletalMeshComponent* C = CreateDefaultSubobject<USkeletalMeshComponent>(Name);
		C->SetupAttachment(SK);
		SetupStage(C);
		return C;
	};
	Stage41 = MakeFollower(TEXT("Stage41"));
	Stage42 = MakeFollower(TEXT("Stage42"));
	Stage34 = MakeFollower(TEXT("Stage34"));
	Jet32 = MakeFollower(TEXT("Jet32"));

	Boom = CreateDefaultSubobject<USpringArmComponent>(TEXT("Boom"));
	Boom->SetupAttachment(Cap);
	Boom->SetUsingAbsoluteRotation(true);
	Boom->bUsePawnControlRotation = false;
	Boom->bInheritPitch = Boom->bInheritYaw = Boom->bInheritRoll = false;
	Boom->bEnableCameraLag = true;
	Boom->CameraLagSpeed = 8.f;
	Boom->CameraLagMaxDistance = 600.f;
	Boom->bDoCollisionTest = true;
	Boom->ProbeChannel = RJ_ECC_CAMERA;
	Boom->ProbeSize = 60.f;
	Boom->TargetArmLength = T.RobotArm;
	Cam = CreateDefaultSubobject<UCameraComponent>(TEXT("Cam"));
	Cam->SetupAttachment(Boom, USpringArmComponent::SocketName);
	Cam->bUsePawnControlRotation = false;
	Cam->SetFieldOfView(T.RobotFovH);
	FillLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FillLight"));
	FillLight->SetupAttachment(Cam);
	FillLight->SetLightingChannels(false, true, false);   // the film's robot fill: channel 1 only
	FillLight->SetIntensity(20000.f);
	FillLight->SetAttenuationRadius(4000.f);
	FillLight->SetCastShadows(false);
	FillLight->SetRelativeLocation(FVector(0.f, -300.f, 200.f));

	Audio = CreateDefaultSubobject<URJAudioComponent>(TEXT("Audio"));
	Audio->SetupAttachment(Cap);
	Fx = CreateDefaultSubobject<URJFxComponent>(TEXT("Fx"));
	Combat = CreateDefaultSubobject<URJCombatComponent>(TEXT("Combat"));   // P44-combat
}

URJMovement* ARJCharacter::RJMove() const { return Cast<URJMovement>(GetCharacterMovement()); }
URJAnimInstance* ARJCharacter::RJAnim() const { return Cast<URJAnimInstance>(GetMesh()->GetAnimInstance()); }

// ================================================================================================ config + clips
URJClipData* ARJCharacter::ClipFor(FName Role) const
{
	const TObjectPtr<URJClipData>* C = Clips.Find(Role);
	return C ? C->Get() : nullptr;
}

static URJClipData* MakeClip(UObject* Outer, const TCHAR* Name, float Dur, float VCm, bool bLoop)
{
	URJClipData* C = NewObject<URJClipData>(Outer, FName(Name), RF_Transient);
	C->ClipName = FName(Name); C->Duration = Dur; C->CarrierSpeed = VCm; C->bLoop = bLoop;
	return C;
}
static void Ev(URJClipData* C, float T, const TCHAR* N, const TCHAR* Side = nullptr)
{
	FRJClipEvent E; E.T = T; E.Name = FName(N); E.Side = Side ? FName(Side) : NAME_None; C->Events.Add(E);
}
static void St(URJClipData* C, int32 Stage, float T0, float T1) { FRJStageInterval S; S.Stage = Stage; S.T0 = T0; S.T1 = T1; C->StageOn.Add(S); }
static void Ph(URJClipData* C, float T0, float T1, bool bAir) { FRJPhase P; P.T0 = T0; P.T1 = T1; P.bAir = bAir; C->Phases.Add(P); }
static void Bd(URJClipData* C, float T, const TCHAR* K, float A, float B) { FRJBoundary X; X.T = T; X.Kind = FName(K); X.CentroidBefore = A; X.CentroidAfter = B; C->Boundaries.Add(X); }
static void Cz(URJClipData* C, float Z) { FRJCentroidKey K; K.T = 0.f; K.Loc = FVector(0.f, 0.f, Z); C->Centroid.Add(K); }

void ARJCharacter::MakePlaceholderClips()
{
	// Timings from SPEC 1.3 / INTERFACES C (film frames at 24 fps); used only for roles the config does not fill.
	UObject* O = GetTransientPackage();
	auto Put = [this](FName Role, URJClipData* C) { if (!Clips.Contains(Role) || !Clips[Role]) Clips.Add(Role, C); };
	{ URJClipData* C = MakeClip(O, TEXT("A_Run"), 1.0f, 1850.f, true); Ph(C, 0, 1, false); St(C, 43, 0, 1); Cz(C, 440.f);
	  Ev(C, 0.042f, TEXT("footstep"), TEXT("L")); Ev(C, 0.542f, TEXT("footstep"), TEXT("R")); Put("Run", C); }
	{ URJClipData* C = MakeClip(O, TEXT("A_Walk"), 2.35f, 350.f, true); Ph(C, 0, 2.35f, false); St(C, 43, 0, 2.35f); Cz(C, 430.f);
	  Ev(C, 0.1f, TEXT("footstep"), TEXT("L")); Ev(C, 1.275f, TEXT("footstep"), TEXT("R")); Put("Walk", C); }
	{ URJClipData* C = MakeClip(O, TEXT("A_Idle"), 3.0f, 0.f, true); Ph(C, 0, 3, false); St(C, 43, 0, 3); Cz(C, 440.f); Put("Idle", C); }
	auto Fold = [&](const TCHAR* N, FName Role, float Dur, float V, const TCHAR* Foot, float Pitch, float Bnd, float SwitchT, float Ign)
	{
		URJClipData* C = MakeClip(O, N, Dur, V, false);
		C->PushFoot = FName(Foot); C->TakeoffTime = 0.343f; C->SwitchT = SwitchT; C->EndBodyRot = FRotator(Pitch, 0.f, 0.f);
		Ph(C, 0, 0.343f, false); Ph(C, 0.343f, Dur, true); Bd(C, 0.343f, TEXT("takeoff"), Bnd, 400.f); Cz(C, Bnd);
		const float S = SwitchT / 0.958f;
		St(C, 43, 0, 0.6083f * S); St(C, 41, 0.5667f * S, 0.6917f * S); St(C, 42, 0.65f * S, 0.775f * S); St(C, 34, 0.7333f * S, 0.9417f * S); St(C, 32, 0.9f * S, Dur);
		Ev(C, 0.042f, TEXT("footstep"), Foot); Ev(C, 0.083f, TEXT("pushoff"), Foot); Ev(C, 0.343f, TEXT("takeoff"));
		Ev(C, 0.427f * S, TEXT("fold_start")); Ev(C, 0.843f * S, TEXT("lock")); Ev(C, Ign, TEXT("ignite"));
		C->NoseBend = { FVector2D(0.0, 0.0), FVector2D(0.14, 1.0) };
		Put(Role, C);
	};
	Fold(TEXT("A_FoldLevel_L"), "FoldLevelL", 0.958f, 2050.f, TEXT("L"), 0.f, 440.f, 0.958f, 0.885f);
	Fold(TEXT("A_FoldLevel_R"), "FoldLevelR", 1.083f, 1850.f, TEXT("R"), 0.f, 440.f, 1.031f, 1.052f);
	Fold(TEXT("A_FoldDive_R"), "FoldDiveR", 1.083f, 1850.f, TEXT("R"), -60.f, 440.f, 1.031f, 1.052f);
	Fold(TEXT("A_FoldDive_L"), "FoldDiveL", 0.958f, 2050.f, TEXT("L"), -60.f, 440.f, 0.958f, 0.885f);
	{ URJClipData* C = MakeClip(O, TEXT("A_JetPose"), 0.5f, 0.f, true); Ph(C, 0, 0.5f, true); St(C, 32, 0, 0.5f); Cz(C, 400.f); Put("JetPose", C); }
	{ URJClipData* C = MakeClip(O, TEXT("A_UnfoldFall"), 0.792f, 2050.f, false); Ph(C, 0, 0.792f, true); Cz(C, 400.f); C->SwitchT = 0.354f;
	  St(C, 32, 0, 0.15f); St(C, 34, 0.104f, 0.25f); St(C, 42, 0.2f, 0.3f); St(C, 41, 0.27f, 0.375f); St(C, 43, 0.333f, 0.792f);
	  Ev(C, 0.f, TEXT("unfold_start")); Ev(C, 0.45f, TEXT("tuck")); Ev(C, 0.542f, TEXT("reach")); Put("UnfoldFall", C); }
	{ URJClipData* C = MakeClip(O, TEXT("A_FallPose"), 0.5f, 0.f, true); Ph(C, 0, 0.5f, true); St(C, 43, 0, 0.5f); Cz(C, 400.f); Put("FallPose", C); }
	{ URJClipData* C = MakeClip(O, TEXT("A_FallLoop"), 1.0f, 0.f, true); Ph(C, 0, 1, true); St(C, 43, 0, 1); Cz(C, 400.f); Put("FallLoop", C); }
	{ URJClipData* C = MakeClip(O, TEXT("A_LandRoll"), 2.375f, 2050.f, false); Ph(C, 0, 2.375f, false); St(C, 43, 0, 2.375f); Cz(C, 440.f);
	  Bd(C, 0.f, TEXT("touchdown"), 400.f, 440.f);
	  Ev(C, 0.f, TEXT("touchdown")); Ev(C, 0.15f, TEXT("hand_plant")); Ev(C, 0.3f, TEXT("shoulder_hit")); Ev(C, 0.45f, TEXT("roll_contact"));
	  Ev(C, 0.708f, TEXT("plant")); Ev(C, 0.9f, TEXT("getup")); Ev(C, 1.5f, TEXT("footstep"), TEXT("L")); Ev(C, 2.0f, TEXT("footstep"), TEXT("R"));
	  Put("LandRoll", C); }
	{ URJClipData* C = MakeClip(O, TEXT("A_LandHeavy"), 1.2f, 0.f, false); Ph(C, 0, 1.2f, false); St(C, 43, 0, 1.2f); Cz(C, 440.f);
	  Bd(C, 0.f, TEXT("touchdown"), 400.f, 440.f); Ev(C, 0.f, TEXT("touchdown")); Ev(C, 0.8f, TEXT("getup")); Put("LandHeavy", C); }
	{ URJClipData* C = MakeClip(O, TEXT("A_LandLight"), 0.5f, 0.f, false); Ph(C, 0, 0.5f, false); St(C, 43, 0, 0.5f); Cz(C, 440.f);
	  Bd(C, 0.f, TEXT("touchdown"), 400.f, 440.f); Ev(C, 0.f, TEXT("touchdown")); Ev(C, 0.25f, TEXT("footstep"), TEXT("R")); Put("LandLight", C); }
}

void ARJCharacter::LoadConfig()
{
	Cfg = (Def && Def->Config) ? Def->Config.Get() : URJGameConfig::Get();
	if (Cfg)
	{
		if (Cfg->MeshRobot43) GetMesh()->SetSkeletalMesh(Cfg->MeshRobot43);
		if (Cfg->MeshStage41) Stage41->SetSkeletalMesh(Cfg->MeshStage41);
		if (Cfg->MeshStage42) Stage42->SetSkeletalMesh(Cfg->MeshStage42);
		if (Cfg->MeshStage34) Stage34->SetSkeletalMesh(Cfg->MeshStage34);
		if (Cfg->MeshJet32) Jet32->SetSkeletalMesh(Cfg->MeshJet32);
		auto Role = [this](FName R, URJClipData* C) { if (C) Clips.Add(R, C); };
		Role("Run", Cfg->Run); Role("Walk", Cfg->Walk); Role("Idle", Cfg->Idle);
		Role("FoldLevelL", Cfg->FoldLevelL); Role("FoldLevelR", Cfg->FoldLevelR); Role("FoldDiveL", Cfg->FoldDiveL); Role("FoldDiveR", Cfg->FoldDiveR);
		Role("JetPose", Cfg->JetPose); Role("UnfoldFall", Cfg->UnfoldFall); Role("FallPose", Cfg->FallPose); Role("FallLoop", Cfg->FallLoop);
		Role("LandRoll", Cfg->LandRoll); Role("LandHeavy", Cfg->LandHeavy); Role("LandLight", Cfg->LandLight);
		// P44 clip roles (SPEC v3 11.1; empty slots = fallbacks)
		Role("PivotL", Cfg->PivotL); Role("PivotR", Cfg->PivotR); Role("TurnL90", Cfg->TurnL90); Role("TurnR90", Cfg->TurnR90);
		Role("TurnL180", Cfg->TurnL180); Role("TurnR180", Cfg->TurnR180);
		Role("PunchJab", Cfg->PunchJab); Role("PunchCross", Cfg->PunchCross); Role("PunchHook", Cfg->PunchHook); Role("KickFront", Cfg->KickFront);
		Role("ShootAim", Cfg->ShootAim); Role("ShootRecoil", Cfg->ShootRecoil); Role("HurtF", Cfg->HurtF); Role("HurtL", Cfg->HurtL); Role("HurtR", Cfg->HurtR);
		Role("KnockBack", Cfg->KnockBack); Role("LandRollMirror", Cfg->LandRollMirror); Role("LandRollTuck", Cfg->LandRollTuck);
		Role("CrashFallBack", Cfg->CrashFallBack); Role("LandBack", Cfg->LandBack); Role("GetupBack", Cfg->GetupBack);
		Role("StrafeL", Cfg->StrafeL); Role("StrafeR", Cfg->StrafeR);
	}
	if (!Def || Def->bPlaceholderClips) MakePlaceholderClips();
	else
	{
		// Lambo phase 1: a def without placeholders logs each role its config leaves empty (SPEC_LAMBO 3.10)
		for (const TCHAR* R : { TEXT("Run"), TEXT("Walk"), TEXT("Idle"), TEXT("FoldLevelL"), TEXT("FoldLevelR"), TEXT("JetPose"),
			TEXT("UnfoldFall"), TEXT("FallPose"), TEXT("FallLoop"), TEXT("LandRoll"), TEXT("LandHeavy"), TEXT("LandLight") })
			if (!ClipFor(R)) UE_LOG(LogRJ, Warning, TEXT("def %s: clip role %s missing (no placeholder)"), *Def->GetName(), R);
	}
	GetMesh()->SetAnimInstanceClass(URJAnimInstance::StaticClass());
	for (USkeletalMeshComponent* F : { Stage41.Get(), Stage42.Get(), Stage34.Get(), Jet32.Get() }) F->SetLeaderPoseComponent(GetMesh());
	Audio->Init(Cfg ? Cfg->AudioCues.Get() : nullptr);
	Fx->Init(Cfg);
	// unfold timings from the clip
	if (URJClipData* U = ClipFor("UnfoldFall"))
	{
		UnfoldReachT = U->EventTime(TEXT("reach"), 0.542f);
		UnfoldSoloT = U->SwitchT > 0.f ? U->SwitchT : 0.354f;
	}
	if (URJClipData* R = ClipFor("LandRoll")) { LandPlantT = R->EventTime(TEXT("plant"), 0.708f); RollContactT = R->EventTime(TEXT("hand_plant"), 0.417f); }
	// P40: the sonic boom's vapor cone (config slot, else /Game/RobotJet/FX/NS_VaporCone if it exists)
	VaporConeSys = Fx->VaporCone;
	// burners on the skeleton's sockets (Burner_L/R/C on the jet stage)
	if (Cfg && Cfg->Afterburner)
	{
		for (const TCHAR* S : { TEXT("Burner_L"), TEXT("Burner_R"), TEXT("Burner_C") })
		{
			if (!Jet32->DoesSocketExist(S)) continue;
			UNiagaraComponent* B = NewObject<UNiagaraComponent>(this);
			B->SetAsset(Cfg->Afterburner);
			B->SetupAttachment(Jet32, S);
			// P41 (fx README): NS_Afterburner is built for the 0.428 m foot nozzles; scale = nozzle R / 0.428
			B->SetRelativeScale3D(FVector(FCString::Strcmp(S, TEXT("Burner_C")) == 0 ? 0.664f : FCString::Strcmp(S, TEXT("Burner_R")) == 0 ? 0.977f : 1.f));
			B->SetAutoActivate(false);
			B->RegisterComponent();
			B->SetVariableFloat(TEXT("Level"), 0.f);
			Burners.Add(B);
		}
	}
}

void ARJCharacter::BeginPlay()
{
	Super::BeginPlay();
	if (Def) ApplyDef();   // Lambo phase 1: the jet (no def) keeps the constructor's CDO values
	LoadConfig();
	Combat->Init(this);   // P44-combat
	// tick order (engine: movement -> this actor): movement -> this actor (states, pose inputs, camera) -> meshes, boom
	GetMesh()->PrimaryComponentTick.AddPrerequisite(this, PrimaryActorTick);
	Boom->PrimaryComponentTick.AddPrerequisite(this, PrimaryActorTick);
	SpawnLoc = GetActorLocation();
	SpawnYaw = GetActorRotation().Yaw;
	CamRot = FRotator(-18.f, SpawnYaw, 0.f);
	Att = GetActorQuat();
	Aim = GetActorForwardVector();
	PlayClip(ClipFor("Idle"), 0.f, 1.f, true, 0.f);
	if (Cfg && Cfg->MasterLimiter) { /* added by the game mode once per world */ }
	// SPEC 3 pre-warm: draw every stage once (the game mode holds a short fade) and fire every effect once
	VisibleMask = 31;
	if (!bAI) { Fx->PreWarm(GetActorLocation()); InitLookResidency(); }   // P44-combat: enemies are pre-spawned by the director
	UE_LOG(LogRJ, Display, TEXT("RJCharacter ready: config=%s clips=%d burners=%d"), Cfg ? TEXT("yes") : TEXT("placeholders"), Clips.Num(), Burners.Num());
}

// ================================================================================================ input
void ARJCharacter::GatherInput(float Dt)
{
	const FRJInput Raw = bBotDriven ? BotInput : PlayerInput;
	In = Raw;
	// re-latch (SPEC 2.3): held axes are ignored after a mode switch until released once; throttle/boost carry over
	auto Gate = [](bool& bLatch, auto& V) { if (bLatch) { if (FMath::Abs(V) < 0.15f) bLatch = false; else V = 0.f; } };
	Gate(bLatchMoveX, In.Move.X); Gate(bLatchMoveY, In.Move.Y); Gate(bLatchYaw, In.Yaw); Gate(bLatchRoll, In.Roll);
	PrevRaw = Raw;
	UpdateMoveLatch(Dt);
	// edges are one-frame: clear them in the source after reading
	if (bBotDriven) BotInput.ClearEdges(); else PlayerInput.ClearEdges();   // P44-combat: + the combat edges
}

void ARJCharacter::UpdateMoveLatch(float Dt)
{
	// SPEC 2.6 drone follow (JC P26/P30): the move direction is latched in WORLD space when the input starts, so the
	// follow camera can turn behind the robot without turning the input. Re-latch when the stick turns > MoveRelatchDeg,
	// on release, and while the player looks (mouse / right stick steer the input with the view, as in any third-person game).
	const URJTuning& T = Tu();
	if (T.OnFootInputFrame != 1)
	{
		// P44-controls (SPEC v3 1.4, J1): the stick maps through the LIVE camera yaw every frame (MoveWorld); nothing is
		// latched and nothing re-latches. bMoveLatched here only means "movement input held" (camera follow, CSV column).
		// A press that reverses the robot from a standstill arms the fast follow, which swings once the stick is released.
		if (In.Move.Size() < 0.1f) { bMoveLatched = false; MoveHeldT = 0.f; return; }
		const float Ang = FMath::RadiansToDegrees(FMath::Atan2(In.Move.X, In.Move.Y));
		if (!bMoveLatched)
		{
			MoveHeldT = 0.f;
			const float InYaw = CamRot.Yaw + Ang;
			bFastFollow = GetVelocity().Size2D() < T.PivotSpeed && FMath::Abs(FRotator::NormalizeAxis(InYaw - GetActorRotation().Yaw)) > T.PivotEnterDeg;
		}
		bMoveLatched = true; MoveLatchAng = Ang; MoveLatchYaw = CamRot.Yaw;
		MoveHeldT += Dt;
		return;
	}
	if (In.Move.Size() < 0.1f) { bMoveLatched = false; MoveHeldT = 0.f; bFastFollow = false; return; }
	const float Ang = FMath::RadiansToDegrees(FMath::Atan2(In.Move.X, In.Move.Y));
	const bool bLook = !In.Look.IsNearlyZero(0.01f);
	const float Change = bMoveLatched ? FMath::Abs(FRotator::NormalizeAxis(Ang - MoveLatchAng)) : 0.f;
	const bool bTurned = Change > T.MoveRelatchDeg;
	if (!bMoveLatched || bLook || bTurned)
	{
		// a new direction (> 2 x the re-latch angle, e.g. W -> A) restarts the "steady input" clock: the follow swing waits
		// FollowAfterMove s; a sweeping stick (circle) re-latches in 30 deg steps and keeps the camera following
		if (!bMoveLatched || Change > 2.f * T.MoveRelatchDeg) MoveHeldT = 0.f;
		// a reversal from a standstill (input > ReversalDeg from the facing): the camera swings behind fast (TickCamera)
		if (!bMoveLatched || Change > 2.f * T.MoveRelatchDeg)
		{
			const float InYaw = CamRot.Yaw + Ang;
			bFastFollow = GetVelocity().Size2D() < T.PivotSpeed && FMath::Abs(FRotator::NormalizeAxis(InYaw - GetActorRotation().Yaw)) > T.ReversalDeg;
		}
		bMoveLatched = true; MoveLatchAng = Ang; MoveLatchYaw = CamRot.Yaw;
	}
	MoveHeldT += Dt;
}

FVector ARJCharacter::MoveWorld() const
{
	// P44-controls: Live (default) = the live camera yaw; Latched = the old SPEC 2.6 world-space latch
	const FRotator Yaw(0.f, (Tu().OnFootInputFrame == 1 && bMoveLatched) ? MoveLatchYaw : InputYaw(), 0.f);
	const FRotationMatrix R(Yaw);
	return R.GetUnitAxis(EAxis::X) * In.Move.Y + R.GetUnitAxis(EAxis::Y) * In.Move.X;
}

float ARJCharacter::InputYaw() const
{
	// P46-repair (critic_controls: during a combo stick-forward was ~70 deg off screen-forward): while the melee two-shot shows,
	// the stick follows the view on screen (blended by the two-shot's weight); otherwise CamRot (aim / hip views only shift)
	if (MeleeFrameA <= 0.f) return CamRot.Yaw;
	const float W = FMath::SmoothStep(0.f, 1.f, MeleeFrameA);
	return FRotator::NormalizeAxis(CamRot.Yaw + FRotator::NormalizeAxis(ViewYawNow - CamRot.Yaw) * W);
}

float ARJCharacter::CameraYaw() const { return Boom ? Boom->GetComponentRotation().Yaw : 0.f; }
float ARJCharacter::CameraPitch() const { return Boom ? Boom->GetComponentRotation().Pitch : 0.f; }

void ARJCharacter::ReLatch()
{
	const FRJInput& R = bBotDriven ? BotInput : PlayerInput;
	bLatchMoveX = FMath::Abs(R.Move.X) >= 0.15f;
	bLatchMoveY = FMath::Abs(R.Move.Y) >= 0.15f;
	bLatchYaw = FMath::Abs(R.Yaw) >= 0.15f;
	bLatchRoll = FMath::Abs(R.Roll) >= 0.15f;
}

void ARJCharacter::SetMode(ERJMode M)
{
	if (M == Mode) return;
	UE_LOG(LogRJ, Display, TEXT("t=%.3f mode %d -> %d  v=%.0f vh=%.0f vz=%.0f"), WorldTime, int32(Mode), int32(M), GetVelocity().Size(), GetVelocity().Size2D(), GetVelocity().Z);
	const bool bFormSwitch = (M == ERJMode::Jet && Mode == ERJMode::Fold) || (M == ERJMode::Unfold);
	if (Mode == ERJMode::Land) { bLandLoco = false; bWallStagger = false; bHoldFacing = false; }
	if (M == ERJMode::Jet || M == ERJMode::Robot || M == ERJMode::Dash) bAirWallHold = false;
	// Lambo finish (A15): the switch cooldown counts from the last change into or out of a transform mode (a write only)
	{
		auto IsTf = [](ERJMode X) { return X == ERJMode::Dash || X == ERJMode::Fold || X == ERJMode::Jet || X == ERJMode::JetBrake || X == ERJMode::Unfold || X == ERJMode::Drive; };
		if (IsTf(Mode) || IsTf(M)) LastTransformT = WorldTime;
	}
	Mode = M; ModeTime = 0.f;
	if (bFormSwitch) ReLatch();
}

void ARJCharacter::PressTransform()
{
	if (bBotDriven) BotInput.bTransform = true; else PlayerInput.bTransform = true;
}

// ================================================================================================ tick
void ARJCharacter::Tick(float Dt)
{
	Super::Tick(Dt);
	FrameTime = Dt;
	++TickCount;   // Lambo finish (rule 41: a parked pawn never ticks; a counter only)
	{
		const double Now = FPlatformTime::Seconds();
		RealFrameMs = LastRealTime > 0.0 ? float((Now - LastRealTime) * 1000.0) : 0.f;
		LastRealTime = Now;
	}
	WorldTime += Dt;
	ModeTime += Dt;
	// P44-combat: hit stop (CustomTimeDilation) counted in world time; crash / burst state only in their modes; safe ground
	if (HitStopLeft > 0.f) { HitStopLeft -= GetWorld()->GetDeltaSeconds(); if (HitStopLeft <= 0.f) CustomTimeDilation = 1.f; }
	if (Mode != ERJMode::Crash) { CrashPhase = 0; RJMove()->bCrashDrag = false; }   // P47-crash: the crash drag only in the crash
	if (!bAI) TickSafeGround(Dt);
	LastEventNames.Reset();
	LastCueNames.Reset();
	Audio->PlayedThisFrame.Reset();
	Audio->CueDbThisFrame.Reset();
	Fx->SpawnedThisFrame.Reset();
	// P45: what CharacterMovement raised after the last tick (crash touchdown) reaches this frame's row
	if (!PendingEventNames.IsEmpty()) { LastEventNames += PendingEventNames; PendingEventNames.Reset(); }
	if (!PendingCueNames.IsEmpty()) { Audio->PlayedThisFrame += PendingCueNames; Audio->CueDbThisFrame += PendingCueDb; PendingCueNames.Reset(); PendingCueDb.Reset(); }
	bInActorTick = true;
	bPoseClockDone = false;
	AttTickStart = Att;
	ON_SCOPE_EXIT { bInActorTick = false; };
	GatherInput(Dt);
	if (!PendingLandCue.IsNone())
	{
		// m3: a landing into the locomotion has no clip touchdown event: its cue and event are played here
		Audio->PlayCue(PendingLandCue);
		LastEventNames += TEXT("touchdown ");
		PendingLandCue = NAME_None;
	}
	if (In.bReset) { ResetToSpawn(); return; }
	LastAGL = RJMove()->GroundDistance(200000.f);
	{
		// m3 brief 6: the visible lean follows the lateral acceleration of the velocity the robot really has (a wall slide
		// whose input keeps turning into the wall is a straight path: no lean)
		const FVector Vh(GetVelocity().X, GetVelocity().Y, 0.f);
		float A = 0.f;
		if (Dt > 0.f && Vh.Size() > 100.f && PrevVelH.Size() > 100.f)
		{
			const float DAng = FMath::Atan2(FVector::CrossProduct(PrevVelH, Vh).Z, FVector::DotProduct(PrevVelH, Vh));
			if (FMath::Abs(DAng) < 0.35f) A = DAng / Dt * Vh.Size();   // larger = a teleport, a bounce or a pivot snap
			// a wall deflection turns the velocity in one frame: a collision, not cornering (no lean from it); real cornering
			// never exceeds the 0.6 g turn by much
			if (RJMove()->bGroundWallHit) A = 0.f;
			const float AMax = Tu().LateralAccelG * 980.f * 1.25f;
			A = FMath::Clamp(A, -AMax, AMax);
		}
		ActualLatAccel = FMath::FInterpTo(ActualLatAccel, A, Dt, 12.f);
		PrevVelH = Vh;
	}
	TickModes(Dt);
	TickPose(Dt);
	Combat->TickCombat(Dt);   // P44-combat: health, blaster, melee, jet guns; upper-body pose inputs (after TickPose)
	TickVisibility();
	TickEvents();
	TickLoops(Dt);
	TickFlyby(Dt);
	if (!bAI) { TickCamera(Dt); TickExposure(); }   // P44-combat: enemies have no view
	TickPreWarm();
	LastCueNames = Audio->PlayedThisFrame;
	LastCueDb = Audio->CueDbThisFrame;
	RJMove()->bLandedThisFrame = false;
}

// ================================================================================================ pose, visibility, events
void ARJCharacter::PlayClip(URJClipData* C, float At, float Rate, bool bLoop, float Blend)
{
	const bool bGuard = Clock.Clip != nullptr;
	const FVector Before = bGuard ? CentroidWorld() : FVector::ZeroVector;
	LandFadeZ = 0.f; LandFadeXY = FVector2D::ZeroVector;   // set again by BeginLanding for its own crossfade
	// P46-anim: a crossfade out of the locomotion starts from the weighted Idle / Walk / Run blend actually shown (not from the
	// dominant clip alone): that blend is kept as the A layer, weights frozen, its clips running at their rates
	bFadeFromLoco = false;
	if (P46IdleSet >= 0.f && (LocoIdleW != P46IdleSet || LocoRunW != P46RunSet)) SnapLocoW(LocoIdleW, LocoRunW);
	if (Blend > 0.f && IsLocoClip(Clock.Clip) && !IsLocoClip(C))
	{
		bFadeFromLoco = true;
		LocoTimes(FadeLocoT);
		URJClipData* LW = ClipFor("Walk"); URJClipData* LR = ClipFor("Run");
		for (int32 i = 0; i < 3; ++i) FadeLocoW[i] = LocoW3[i];
		FadeLocoRate[0] = 1.f;
		FadeLocoRate[1] = LW ? LocoPhaseRate * LW->GetLength() : 0.f;
		FadeLocoRate[2] = LR ? LocoPhaseRate * LR->GetLength() : 0.f;
	}
	if (Blend > 0.f && Clock.Clip) { PrevClock = Clock; Fade = 0.f; FadeDur = Blend; bSkipPrevAdvance = bInActorTick && bPoseClockDone; }
	else { PrevClock = FRJClipClock(); Fade = 1.f; FadeDur = 0.f; }
	Clock.Start(C, At, Rate, bLoop);
	if (bGuard) AbsorbJump(Before);
}

void ARJCharacter::AbsorbJump(const FVector& CentroidBefore)
{
	// SPEC 4 rule 8: whatever a cut / boundary / resize leaves of a centroid step goes into a visual pivot offset that eases out
	const FVector D = CentroidBefore - CentroidWorld();
	if (D.SizeSquared() < 0.01f) return;
	PivotOffset += GetCapsuleComponent()->GetComponentTransform().InverseTransformVectorNoScale(D);
	PivotOffset = PivotOffset.GetClampedToMaxSize(300.f);
	MeshPivot->SetRelativeLocation(PivotOffset);
}

FString ARJCharacter::ClipName() const
{
	return Clock.Clip ? Clock.Clip->ClipName.ToString() : FString(TEXT("none"));
}

float ARJCharacter::CentroidAboveRoot() const
{
	if (!Clock.Clip) return AirZ();
	if (Clock.Clip->IsAirAt(Clock.T)) return AirZ();
	return Clock.Clip->CentroidAt(Clock.T, AirZ()).Z;
}

FVector ARJCharacter::ClipCentroid(const URJClipData* C, float T) const
{
	if (!C) return FVector(0.f, 0.f, AirZ());
	FVector V = C->Centroid.Num() > 0 ? C->CentroidAt(T) : FVector(0.f, 0.f, AirZ());
	V.Y = SidecarY(V.Y);   // sidecar (Blender axes) -> UE mesh space
	return V;
}

// ================================================================================================ Lambo phase 1 seams
const URJTuning& ARJCharacter::Tu() const { return TuningOwned ? *TuningOwned : URJTuning::Get(); }
float ARJCharacter::AirZ() const { return Def ? Def->AirCentroidZ : 400.f; }
float ARJCharacter::CapsuleHalf() const { return Def ? Def->RobotCapsule.Y : 400.f; }
float ARJCharacter::CapsuleRadius() const { return Def ? Def->RobotCapsule.X : 160.f; }
double ARJCharacter::SidecarY(double Y) const { return (Def && Def->bSidecarYIsUE) ? Y : -Y; }

const TCHAR* ARJCharacter::VehicleLogHeader()
{
	// SPEC_LAMBO 4.2 (`throttle` is already the jet's column: the car's pedal is `car_throttle`)
	return TEXT("char,car_throttle,brake,handbrake,steer,steer_deg,slip,yaw_rate,gear,rpm,wheel_w,wheel_step_deg,wheel_blur,")
		TEXT("gap_fl,gap_fr,gap_rl,gap_rr,susp_pitch,susp_roll,cam_dist,cam_occl");
}

FString ARJCharacter::VehicleLogCols() const
{
	return TEXT("jet,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0");
}

void ARJCharacter::ApplyDef()
{
	if (!Def) return;
	TuningOwned = Def->MakeTuning(this);
	const URJTuning& T = Tu();
	// the constructor read these from the CDO (RJCharacter.cpp constructor, RJMovement.cpp constructor)
	GetCapsuleComponent()->SetCapsuleSize(CapsuleRadius(), CapsuleHalf());
	GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -CapsuleHalf()));
	Boom->TargetArmLength = T.RobotArm;
	Cam->SetFieldOfView(T.RobotFovH);
	if (URJMovement* M = RJMove())
	{
		M->BrakingDecelerationWalking = T.Braking;
		M->JumpZVelocity = T.JumpVz;
		M->MaxStepHeight = T.StepHeight;
		M->SetWalkableFloorAngle(T.WalkableDeg);
	}
	UE_LOG(LogRJ, Display, TEXT("RJCharacter def %s: air centroid %.0f, capsule %.0f / %.0f, %d tuning overrides"), *Def->GetName(),
		AirZ(), CapsuleRadius(), CapsuleHalf(), Def->Tuning.Num() + Def->TuningVec.Num());
}

// ---- P46-anim helpers
// every crossfade eases in and out (smoothstep of the linear clock): the first frame of a short crossfade no longer jumps by
// Dt / FadeDur of the pose difference (a 0.12 s roll-chain fade = 14 % in one frame); pose, centroid and the lift agree (rule 8)
static float FadeEase(float F) { F = FMath::Clamp(F, 0.f, 1.f); return F * F * (3.f - 2.f * F); }
bool ARJCharacter::IsLocoClip(const URJClipData* C) const
{
	return C && (C == ClipFor("Idle") || C == ClipFor("Walk") || C == ClipFor("Run"));
}

void ARJCharacter::LocoTimes(float* Tm) const
{
	const URJClipData* I = ClipFor("Idle"); const URJClipData* W = ClipFor("Walk"); const URJClipData* R = ClipFor("Run");
	Tm[0] = I ? FMath::Fmod(WorldTime, FMath::Max(I->GetLength(), 0.01f)) : 0.f;
	Tm[1] = W ? WalkPhase() * W->GetLength() : 0.f;
	Tm[2] = R ? LocoPhase * R->GetLength() : 0.f;
}

void ARJCharacter::SnapLocoW(float IdleW, float RunW)
{
	IdleW = FMath::Clamp(IdleW, 0.f, 1.f); RunW = FMath::Clamp(RunW, 0.f, 1.f);
	LocoW3[0] = IdleW; LocoW3[1] = (1.f - IdleW) * (1.f - RunW); LocoW3[2] = (1.f - IdleW) * RunW;
	LocoWV[0] = LocoWV[1] = LocoWV[2] = 0.f;
	LocoIdleW = IdleW; LocoRunW = RunW;
	P46IdleSet = IdleW; P46RunSet = RunW;
}

void ARJCharacter::EffLocoW(float* W) const
{
	// LocoIdleW / LocoRunW set elsewhere this frame (a landing into the run, the roll's get-up, a placement) win over LocoW3
	if (P46IdleSet >= 0.f && (LocoIdleW != P46IdleSet || LocoRunW != P46RunSet))
	{
		const float I = FMath::Clamp(LocoIdleW, 0.f, 1.f), R = FMath::Clamp(LocoRunW, 0.f, 1.f);
		W[0] = I; W[1] = (1.f - I) * (1.f - R); W[2] = (1.f - I) * R;
	}
	else { W[0] = LocoW3[0]; W[1] = LocoW3[1]; W[2] = LocoW3[2]; }
}

FVector ARJCharacter::LocoCentroidLocal(const float* W, const float* Tm) const
{
	const URJClipData* Cl[3] = { ClipFor("Idle"), ClipFor("Walk"), ClipFor("Run") };
	FVector C = FVector::ZeroVector; float Sum = 0.f;
	for (int32 i = 0; i < 3; ++i)
		if (Cl[i] && W[i] > 1e-4f) { C += ClipCentroid(Cl[i], Tm[i]) * W[i]; Sum += W[i]; }
	return Sum > 1e-4f ? C / Sum : ClipCentroid(Clock.Clip, Clock.T);
}

FVector ARJCharacter::PosedCentroidLocal() const
{
	// the centroid of the pose actually shown: crossfades and the locomotion blend mix their clips' tracks
	FVector C = ClipCentroid(Clock.Clip, Clock.T);
	// P46-anim: the locomotion pose = the weighted Idle / Walk / Run blend (TickPose); a crossfade in from another clip blends over
	// it; a crossfade out of the locomotion starts from the frozen blend
	if (IsLocoClip(Clock.Clip))
	{
		float Tm[3]; LocoTimes(Tm);
		float EW[3]; EffLocoW(EW);
		C = LocoCentroidLocal(EW, Tm);
		if (Fade < 1.f && PrevClock.Clip && !IsLocoClip(PrevClock.Clip)) C = FMath::Lerp(ClipCentroid(PrevClock.Clip, PrevClock.T), C, FadeEase(Fade));
	}
	else if (Fade < 1.f && bFadeFromLoco)
		C = FMath::Lerp(LocoCentroidLocal(FadeLocoW, FadeLocoT), C, FadeEase(Fade));
	else if (Fade < 1.f && PrevClock.Clip)
		C = FMath::Lerp(ClipCentroid(PrevClock.Clip, PrevClock.T), C, FadeEase(Fade));
	const float LiftA = (Fade < 1.f && PrevClock.Clip) ? 1.f - FadeEase(Fade) : 0.f;
	const FVector R = LeanQ.RotateVector(C + FVector(LandFadeXY.X * LiftA, LandFadeXY.Y * LiftA, 0.f)) + FVector(0.f, 0.f, DipZ + BodyKickZ + LandFadeZ * LiftA);
	if (!LeanPitchAboutCentroid()) return R;   // the jet: R exactly
	// (Lambo finish T1: the car's lean pivot from THIS centroid, so a clip change (the fold's switch to the car pose) keeps the pivot
	// consistent within the frame; TickPose hands the same offset to the pose)
	LeanPivotOff = LeanPivotOffAt(C + FVector(LandFadeXY.X * LiftA, LandFadeXY.Y * LiftA, DipZ + BodyKickZ + LandFadeZ * LiftA));
	return R + LeanPivotOff;
}

FVector ARJCharacter::LeanPivotOffAt(const FVector& Pc) const
{
	// the acceleration lean's pitch Qa about Pc instead of the root, the rest of LeanQ (kicks, turn roll) about the root:
	// X -> Qk (Qa (X - Pc) + Pc) = LeanQ X + Qk (Pc - Qa Pc)
	if (LeanPitch == 0.f) return FVector::ZeroVector;
	const FQuat Qa(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(-LeanPitch));
	const FQuat Qk = (LeanQ * Qa.Inverse()).GetNormalized();
	return Qk.RotateVector(Pc - Qa.RotateVector(Pc));
}

FVector ARJCharacter::CentroidWorld() const
{
	// composed from the capsule's transform (not the mesh's, which the movement component may update late inside a
	// scoped move): capsule -> pivot (offset + attitude) -> leader mesh relative -> posed centroid
	const FTransform Cap = GetCapsuleComponent()->GetComponentTransform();
	const FTransform Pivot(MeshPivot->GetRelativeRotation(), MeshPivot->GetRelativeLocation());
	const FTransform Mesh = GetMesh()->GetRelativeTransform();
	return (Mesh * Pivot * Cap).TransformPosition(PosedCentroidLocal());
}

FRotator ARJCharacter::WorldAttitude() const
{
	return MeshPivot->GetComponentRotation();
}

FRotator ARJCharacter::TorsoLocalRot() const
{
	const int32 Ti = GetMesh()->GetBoneIndex(URJAnimInstance::TorsoBone);
	const int32 Bi = GetMesh()->GetBoneIndex(URJAnimInstance::BodyBone);
	if (Ti == INDEX_NONE || Bi == INDEX_NONE) return FRotator::ZeroRotator;
	const FTransform T = GetMesh()->GetBoneTransform(Ti, FTransform::Identity);
	const FTransform B = GetMesh()->GetBoneTransform(Bi, FTransform::Identity);
	return T.GetRelativeTransform(B).Rotator();
}

void ARJCharacter::TickPose(float Dt)
{
	// crossfade alpha
	if (Fade < 1.f)
	{
		Fade = FadeDur > 0.f ? FMath::Min(1.f, Fade + Dt / FadeDur) : 1.f;
		if (!bSkipPrevAdvance)
		{
			PrevClock.Advance(Dt);
			// P46-anim: the locomotion blend a crossfade started from keeps running
			if (bFadeFromLoco) for (int32 i = 0; i < 3; ++i) FadeLocoT[i] += Dt * FadeLocoRate[i];
		}
		if (Fade >= 1.f) { PrevClock = FRJClipClock(); bFadeFromLoco = false; }
	}
	else bFadeFromLoco = false;
	bSkipPrevAdvance = false;
	// lean about root (mesh space: forward +Y, right -X): roll right = -angle about Y; pitch forward = -angle about X
	const URJTuning& T = Tu();
	const bool bGroundRobot = GetCharacterMovement()->IsMovingOnGround() && (Mode == ERJMode::Robot || Mode == ERJMode::Dash || Mode == ERJMode::Land);
	// lean = atan(a_lat / g); faded out below ~5 m/s so turning on the spot does not tip the robot
	// m2: the lean fades in from LeanFadeLo to LeanFadeHi, so pivots and low-speed corners stay nearly upright and the
	// sustained lean belongs to real high-speed curves
	const float LeanSpeedA = FMath::Clamp((GetVelocity().Size2D() - T.LeanFadeLo) / FMath::Max(T.LeanFadeHi - T.LeanFadeLo, 1.f), 0.f, 1.f);
	const float TargetRoll = bGroundRobot ? FMath::RadiansToDegrees(FMath::Atan(ActualLatAccel / 980.f)) * LeanSpeedA : 0.f;
	const bool bHeavy = T.MoveScheme == 1;
	const float PitchCap = bHeavy ? 4.f : T.LeanPitchMaxDeg;
	const float TargetPitch = bGroundRobot ? FMath::Clamp(RJMove()->LongAccel / 980.f * 12.f, -PitchCap, PitchCap) : 0.f;
	const bool bHold = Mode == ERJMode::Fold && !bFoldTookOff;   // the fold's ground phase keeps the stride's lean
	if (!bHold)
	{
		if (bHeavy)
		{
			// Heavy (old SPEC 2.1): physics lean up to 31 deg (0.6 g); the VISIBLE lean has a soft knee from 14 deg to
			// HeavyMaxVisibleLeanDeg (20)
			const float Phys = FMath::Clamp(TargetRoll, -T.MaxLeanDeg, T.MaxLeanDeg);
			const float Knee = FMath::Min(14.f, T.HeavyMaxVisibleLeanDeg);
			const float Head = FMath::Max(T.HeavyMaxVisibleLeanDeg - Knee, 0.f);
			const float Abs = FMath::Abs(Phys);
			const float Vis = Abs <= Knee || Head <= 0.f ? FMath::Min(Abs, T.HeavyMaxVisibleLeanDeg) : Knee + Head * (1.f - FMath::Exp(-(Abs - Knee) / Head));
			LeanRoll = FMath::FInterpTo(LeanRoll, FMath::Sign(Phys) * Vis, Dt, 6.f);
		}
		else
		{
			// P44-controls (SPEC v3 2.2, J2 "the body of the humanoid is swaying left and right ... fix that"): no visible roll
			// lean by default (MaxVisibleLeanDeg 0). When set (<= 2.5 deg suggested): only on the ground above LeanMinSpeed, on
			// turns lasting > LeanMinTurnTime, eased at LeanEaseRate; never while aiming, shooting or punching
			LeanTurnT = (bGroundRobot && FMath::Abs(ActualLatAccel) > 150.f) ? LeanTurnT + Dt : 0.f;
			float Want = 0.f;
			const bool bCombat = In.bAim || In.Fire > 0.05f || bMeleeDrive;
			if (T.MaxVisibleLeanDeg > 0.f && bGroundRobot && !bCombat && GetVelocity().Size2D() > T.LeanMinSpeed && LeanTurnT > T.LeanMinTurnTime)
				Want = FMath::Clamp(TargetRoll, -T.MaxVisibleLeanDeg, T.MaxVisibleLeanDeg);
			LeanRoll = FMath::FInterpTo(LeanRoll, Want, Dt, T.LeanEaseRate);
			if (FMath::Abs(LeanRoll) < 0.01f && Want == 0.f) LeanRoll = 0.f;
		}
		LeanPitch = FMath::FInterpTo(LeanPitch, TargetPitch, Dt, bGroundRobot ? 4.f : 1.5f);
	}
	// + the m3 body kick (wall stagger, landing stumble): a damped spring on top of the lean
	LeanQ = FQuat(FVector(0.f, 1.f, 0.f), FMath::DegreesToRadians(-(LeanRoll + BodyKickR))) * FQuat(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(-(LeanPitch + BodyKickP)));
	DipZ = FMath::FInterpTo(DipZ, 0.f, Dt, 10.f);

	URJAnimInstance* A = RJAnim();
	static FRJPoseInput Dummy;
	FRJPoseInput& P = A ? A->Pose : Dummy;
	P.B.Seq = Clock.Clip ? Clock.Clip->Anim.Get() : nullptr; P.B.Time = Clock.T; P.B.bLoop = Clock.bLoop;
	P.A = FRJPoseLayer(); P.Alpha = 1.f;
	// P46-anim (v8 finding 1, the pose snap at every run start / stop): ONE continuous locomotion blend. Layer B = Idle, Walk, Run
	// weighted by LocoW3 (TickLocomotionAnim: weights follow the smoothed speed and move <= 9 % per frame; walk / run share one
	// phase); the clock clip is only the dominant label (events). A crossfade in from another clip (landing, get-up) blends over it;
	// a crossfade out of it starts from the frozen blend (bFadeFromLoco)
	P.bLocoB = false; P.bLocoA = false;
	if (P46IdleSet >= 0.f && (LocoIdleW != P46IdleSet || LocoRunW != P46RunSet)) SnapLocoW(LocoIdleW, LocoRunW);   // set elsewhere
	URJClipData* LocoCl[3] = { ClipFor("Idle"), ClipFor("Walk"), ClipFor("Run") };
	auto FillLoco = [&LocoCl](FRJPoseLayer* L, float* LW, const float* W, const float* Tm)
	{
		for (int32 i = 0; i < 3; ++i)
		{
			L[i] = FRJPoseLayer();
			L[i].Seq = LocoCl[i] ? LocoCl[i]->Anim.Get() : nullptr; L[i].Time = Tm[i]; L[i].bLoop = true;
			LW[i] = L[i].Seq ? W[i] : 0.f;
		}
	};
	if (IsLocoClip(Clock.Clip))
	{
		float Tm[3]; LocoTimes(Tm);
		P.bLocoB = true;
		FillLoco(P.Loco, P.LocoW, LocoW3, Tm);
		P.B.Time = Clock.Clip == LocoCl[0] ? Tm[0] : Clock.Clip == LocoCl[1] ? Tm[1] : Tm[2];
		if (Fade < 1.f && PrevClock.Clip && !IsLocoClip(PrevClock.Clip))
		{
			P.A.Seq = PrevClock.Clip->Anim; P.A.Time = PrevClock.T; P.A.bLoop = PrevClock.bLoop; P.Alpha = FadeEase(Fade);
		}
	}
	else if (Fade < 1.f && bFadeFromLoco)
	{
		P.bLocoA = true;
		FillLoco(P.LocoA, P.LocoAW, FadeLocoW, FadeLocoT);
		int32 Dm = 0; for (int32 i = 1; i < 3; ++i) if (P.LocoAW[i] > P.LocoAW[Dm]) Dm = i;
		P.A = P.LocoA[Dm];   // logs only (the proxy samples LocoA)
		P.Alpha = FadeEase(Fade);
	}
	else if (Fade < 1.f && PrevClock.Clip)
	{
		P.A.Seq = PrevClock.Clip->Anim; P.A.Time = PrevClock.T; P.A.bLoop = PrevClock.bLoop; P.Alpha = FadeEase(Fade);
	}

	P.Lean = LeanQ;
	// P46-repair: the run's chest roll is cut by (1 - RunTorsoRollScale), weighted by the run share actually shown
	{
		float RunShown = 0.f;
		if (P.bLocoB) RunShown += P.LocoW[2] * (P.A.Seq || P.bLocoA ? P.Alpha : 1.f);
		if (P.bLocoA) RunShown += P.LocoAW[2] * (1.f - P.Alpha);
		P.TorsoRollCut = FMath::Clamp(RunShown, 0.f, 1.f) * FMath::Clamp(1.f - Tu().RunTorsoRollScale, 0.f, 1.f);
	}
	if (Fade >= 1.f) { LandFadeZ = 0.f; LandFadeXY = FVector2D::ZeroVector; }
	{
		const float LiftA = (Fade < 1.f && PrevClock.Clip) ? 1.f - FadeEase(Fade) : 0.f;
		P.BodyOffset = FVector(LandFadeXY.X * LiftA, LandFadeXY.Y * LiftA, DipZ + BodyKickZ + LandFadeZ * LiftA);
	}
	// Lambo finish (transforms T1, lead 14:25; clips' evidence): LeanPitchAboutCentroid (the car) turns the acceleration lean's pitch about
	// the posed centroid instead of the root: about the root the car's 255 cm-high centroid surged 4.4-5.1 cm forward at a walk start and
	// back after it (rule 8 A_Idle -> A_Walk; the cross's lunge start). The kicks (BodyKickP / R) and the turn roll stay about the root:
	// body point X -> Qk (Qa (X - Pc) + Pc) = LeanQ X + Qk (Pc - Qa Pc). The jet: no pivot, its lean untouched
	if (LeanPitchAboutCentroid())
	{
		(void)PosedCentroidLocal();   // sets LeanPivotOff from this frame's centroid and lean
		P.BodyOffset += LeanPivotOff;
	}
	// foot IK: ground under each foot relative to the root plane (component space)
	P.bFootIK = bGroundRobot && Clock.Clip && !Clock.Clip->IsAirAt(Clock.T);
	P.FootIKAlpha = FMath::FInterpTo(P.FootIKAlpha, P.bFootIK ? 1.f : 0.f, Dt, 8.f);
	if (P.FootIKAlpha > 0.01f)
	{
		auto Off = [this](FName Bone) -> float
		{
			const int32 Bi = GetMesh()->GetBoneIndex(Bone);
			if (Bi == INDEX_NONE) return 0.f;
			const FVector W = GetMesh()->GetBoneLocation(Bone);
			FHitResult H;
			FCollisionQueryParams Q(SCENE_QUERY_STAT(RJFootIK), false, this);
			const float Root = GetMesh()->GetComponentLocation().Z;
			if (!GetWorld()->LineTraceSingleByChannel(H, FVector(W.X, W.Y, Root + 250.f), FVector(W.X, W.Y, Root - 400.f), RJ_ECC_GROUND, Q)) return 0.f;
			return FMath::Clamp(H.ImpactPoint.Z - Root, -150.f, 150.f);
		};
		// P46-anim (rule 23): the ground under a foot moves the IK <= 900 cm/s (a probe that reached a deep water bottom / a ledge
		// for one frame dropped the body 1.5 m for two frames: water t=5.20)
		// (in the air the offsets ease to 0 while the IK weight fades: the take-off no longer drops a deep probe's body offset at once)
		const float GoL = P.bFootIK ? Off(URJAnimInstance::IkFootL) : 0.f, GoR = P.bFootIK ? Off(URJAnimInstance::IkFootR) : 0.f;
		P.GroundOffsetL = FMath::FInterpConstantTo(P.GroundOffsetL, GoL, Dt, 900.f);
		P.GroundOffsetR = FMath::FInterpConstantTo(P.GroundOffsetR, GoR, Dt, 900.f);
	}
	TickFootLock(Dt, P, bGroundRobot);
	// P46-anim: pose log for check_rules 23 / 24 (player, -rjlog runs): p46p = capsule-space body, FOOT_L, FOOT_R, HAND_L, HAND_R
	// (cm; x forward, y right, z up) and p46f = the same five points in world space, of the last evaluated pose; p46w = Idle / Walk / Run weights,
	// crossfade alpha, locked feet, settle steps so far
	{
		static const bool bLogOn = FString(FCommandLine::Get()).Contains(TEXT("-rjlog="));
		if (A) A->bWantPoseLog = bLogOn && !bAI;
		if (A && bLogOn && !bAI)
		{
			FVector L[10];
			if (A->LastPoseLog(L))
			{
				FString Tk = TEXT("p46p=");
				for (int32 k = 0; k < 10; ++k)
				{
					if (k == 5) Tk += TEXT(" p46f=");
					Tk += FString::Printf(TEXT("%.1f;%.1f;%.1f"), L[k].X, L[k].Y, L[k].Z);
					if (k != 4 && k != 9) Tk += TEXT(";");
				}
				LastEventNames += Tk + TEXT(" ");
			}
			LastEventNames += FString::Printf(TEXT("p46d=%.1f;%.1f;%.2f;%.2f;%.2f;%.2f;%.2f;%.2f;%d;%d;%.1f;%.1f "), (FootLockOffW[0] * FootLockA[0]).Size2D(), (FootLockOffW[1] * FootLockA[1]).Size2D(),
				FootLockA[0], FootLockA[1], A->LastUpperA, A->UpperFullS, A->OutUpperA, A->OutUpperFull, DbgLock[0], DbgLock[1], DbgZ[0], DbgZ[1]);
			LastEventNames += FString::Printf(TEXT("p46w=%.3f;%.3f;%.3f;%.3f;%d;%d;%d "), P.bLocoB ? LocoW3[0] : -1.f, P.bLocoB ? LocoW3[1] : -1.f,
				P.bLocoB ? LocoW3[2] : -1.f, P.Alpha, bFootLocked[0] ? 1 : 0, bFootLocked[1] ? 1 : 0, SettleSteps);
		}
	}
	bP46WasLoco = LocoPose() && IsLocoClip(Clock.Clip);
	// NoseBend morph from the pose's own clip time
	NoseBendW = Clock.Clip ? Clock.Clip->NoseBendAt(Clock.T) : 0.f;
	static const bool bP45Dbg = FParse::Param(FCommandLine::Get(), TEXT("rjp45dbg"));
	if (bP45Dbg && !bAI && (Mode == ERJMode::Fall || Mode == ERJMode::Land || Mode == ERJMode::Crash))
		UE_LOG(LogRJ, Display, TEXT("p45dbg t=%.4f cap %s piv %s loc %s fade %.3f prev %s %.3f clip %s %.3f lead %.1f att %s"), WorldTime, *GetActorLocation().ToCompactString(),
			*PivotOffset.ToCompactString(), *PosedCentroidLocal().ToCompactString(), Fade, PrevClock.Clip ? *PrevClock.Clip->ClipName.ToString() : TEXT("-"), PrevClock.T,
			Clock.Clip ? *Clock.Clip->ClipName.ToString() : TEXT("-"), Clock.T, RJMove()->LandLead, *Att.Rotator().ToCompactString());
	GetMesh()->SetMorphTarget(TEXT("NoseBend"), NoseBendW);
}

float ARJCharacter::WalkPhase() const
{
	const float P = LocoPhase - Tu().WalkPhaseOffset;
	return P - FMath::FloorToFloat(P);
}

void ARJCharacter::TickFootLock(float Dt, FRJPoseInput& P, bool bGroundRobot)
{
	// SPEC 2.1: stance feet stay locked while planted, so turning pivots about the stance foot instead of sliding it.
	// The clip's foot-flat intervals say when a foot is planted; the planted point is held in world space and the
	// difference to the clip's foot (horizontal, capped) goes to the two-bone IK as an effector offset.
	// P46-anim (v8 findings 1 / 2): the locomotion pose is a weighted blend, so a foot is planted when the weighted vote of its
	// clips says so (Idle = both feet flat); the lock also holds while standing (cap FootLockIdleMax) and a foot locked away from
	// the idle stance takes a settle step there (an arc, SettleStepTime); a lock that exceeds its cap fades out instead of snapping
	const URJTuning& T = Tu();
	static const FName Sides[2] = { FName("L"), FName("R") };
	static const FName Feet[2] = { URJAnimInstance::FootL, URJAnimInstance::FootR };
	FVector* Outs[2] = { &P.FootLockL, &P.FootLockR };
	const float V = GetVelocity().Size2D();
	const bool bLocoShown = IsLocoClip(Clock.Clip);
	// a punch clip's own legs (standing punches): no lock while they rise; once they hold or fade out the feet lock where they are
	// shown (not dragged along the ground into the idle stance) and the settle steps take them home
	PrevUpperLegW = UpperLegW;
	{
		// the leg weight actually shown (URJAnimInstance rate-limits it), else the raw request
		const URJAnimInstance* AIl = RJAnim();
		UpperLegW = AIl ? AIl->UpperFullS : (P.Upper.Seq ? FMath::Clamp(P.UpperAlpha, 0.f, 1.f) * FMath::Clamp(P.UpperFull, 0.f, 1.f) : 0.f);
		// P46-repair: the leg weight of a punch cut by the next one (the outgoing upper layer; see bEngage)
		OutUpperLegW = AIl ? AIl->OutUpperA * AIl->OutUpperFull : 0.f;
	}
	float FlatW[2] = { 0.f, 0.f };
	float FlatWM[2] = { 0.f, 0.f };   // the walk / run vote alone (a start's swing foot plants by it, not by the idle share)
	bool bHaveFlat = false;
	if (bLocoShown)
	{
		URJClipData* Cl[3] = { ClipFor("Idle"), ClipFor("Walk"), ClipFor("Run") };
		float Tm[3]; LocoTimes(Tm);
		// one frame ahead: a lock engages on the frame before the clip's foot-flat begins, so the foot keeps the place it touches
		// down at instead of finishing its approach along the ground (the pose shown lags the clock by that frame)
		// (Lambo finish, transforms: FootLockAheadFrames - the jet 1 - frames ahead: the car robot's flatter heel approach hovered 2-7 cm
		// over the floor for 4 frames before its flat window while a dash start ran on, car_fold_stand rule 24 28 cm)
		const float Ahead = Dt * FootLockAheadFrames();
		if (Cl[1]) Tm[1] = FMath::Fmod(Tm[1] + LocoPhaseRate * Cl[1]->GetLength() * Ahead, FMath::Max(Cl[1]->GetLength(), 0.01f));
		if (Cl[2]) Tm[2] = FMath::Fmod(Tm[2] + LocoPhaseRate * Cl[2]->GetLength() * Ahead, FMath::Max(Cl[2]->GetLength(), 0.01f));
		float Sum = 0.f;
		for (int32 i = 0; i < 3; ++i)
		{
			if (!Cl[i] || LocoW3[i] <= 1e-4f) continue;
			Sum += LocoW3[i];
			for (int32 s = 0; s < 2; ++s)
				FlatW[s] += LocoW3[i] * ((i == 0 || (Cl[i]->FootFlat.Num() > 0 && Cl[i]->IsFootFlatAt(Sides[s], Tm[i]))) ? 1.f : 0.f);
		}
		const float SumM = LocoW3[1] + LocoW3[2];
		if (SumM > 1e-3f)
			for (int32 s = 0; s < 2; ++s)
				FlatWM[s] = ((Cl[1] && Cl[1]->FootFlat.Num() > 0 && Cl[1]->IsFootFlatAt(Sides[s], Tm[1]) ? LocoW3[1] : 0.f)
					+ (Cl[2] && Cl[2]->FootFlat.Num() > 0 && Cl[2]->IsFootFlatAt(Sides[s], Tm[2]) ? LocoW3[2] : 0.f)) / SumM;
		if (Sum > 1e-4f) { FlatW[0] /= Sum; FlatW[1] /= Sum; bHaveFlat = true; }
	}
	else if (Clock.Clip && Clock.Clip->FootFlat.Num() > 0)
	{
		for (int32 s = 0; s < 2; ++s) FlatW[s] = Clock.Clip->IsFootFlatAt(Sides[s], Clock.T) ? 1.f : 0.f;
		bHaveFlat = true;
	}
	const bool bStill = bLocoShown && LocoW3[0] > 0.5f && V < 100.f;
	// the stop: both feet hold where they are (a swing foot comes down in place instead of being dragged along the ground by the
	// blend into the idle); the settle steps then bring them to the idle stance
	const bool bStopHold = bLocoShown && RJMove()->DesiredSpeed <= 0.f && V < 150.f && LocoW3[0] > 0.02f;
	FVector ClipCS[2];
	URJAnimInstance* AI = RJAnim();
	const bool bClipCS = AI && AI->LastClipFeetCS(ClipCS[0], ClipCS[1]);
	// P46-repair (v9 check / critic_controls: heavy landings slid both planted feet 0.9-2.7 m, rule 24 did not even count them):
	// an in-place landing (heavy / light / stagger: both feet flat through the clip) locks its feet too, from the end of the
	// touchdown crossfade (locking inside it caught the reach pose's far foot, 2.6 m off), at the standing cap; the capsule's
	// brake is shorter (HeavyBrakeTime 0.15, ini); the settle steps take the feet home in the idle after it
	const bool bInPlaceLand = Mode == ERJMode::Land && !bLandLoco && (LandKind == ERJLand::Heavy || LandKind == ERJLand::Light || LandKind == ERJLand::Stagger);
	const bool bAllow = T.FootLockMax > 0.f && bGroundRobot && bHaveFlat && Fade >= 1.f
		&& (bLocoShown ? (UpperLegW < 0.05f || UpperLegW <= PrevUpperLegW + 0.02f) : (bInPlaceLand || (V > 100.f && (Mode != ERJMode::Land || LandKind == ERJLand::Roll || bLandLoco))));
	// the standing cap holds until the idle share of a start is gone (a planted foot keeps its lock until it lifts)
	const bool bPivotHold = bLocoShown && RJMove()->bRunPivot;
	const float CapWant = (bStill || bInPlaceLand || bPivotHold || (bLocoShown && LocoW3[0] > 0.05f)) ? T.FootLockIdleMax : bLocoShown ? FMath::Max(T.FootLockMax, T.FootLockLocoMax) : T.FootLockMax;
	// a smaller cap arrives at 300 cm/s (an instant change pulled a far locked foot in one frame)
	LockCapS = (LockCapS <= 0.f || CapWant >= LockCapS) ? CapWant : FMath::FInterpConstantTo(LockCapS, CapWant, Dt, 300.f);
	const float Cap = LockCapS;
	// P46-repair (critic_controls: the reversal's planted foot skidded 1.2-1.4 m): during a run pivot's turn stage (the speed shed
	// to PivotPlantSpeed, the body turning) the feet hold (standing cap) and step one at a time to the turned stance (settle steps)
	const bool bPivotTurn = bLocoShown && RJMove()->bRunPivot && RJMove()->PivotStage == 1 && V < 250.f;
	const bool bSettleOk = bAllow && ((bStill && LocoW3[0] >= 0.85f && V < 40.f && RJMove()->DesiredSpeed <= 0.f) || bPivotTurn);
	const FTransform MeshT = GetMesh()->GetComponentTransform();
	FVector ClipFoot[2] = { FVector::ZeroVector, FVector::ZeroVector };
	bool bHasBone[2] = { false, false };
	for (int32 s = 0; s < 2; ++s)
	{
		const int32 Bi = GetMesh()->GetBoneIndex(Feet[s]);
		if (Bi == INDEX_NONE) { *Outs[s] = FVector::ZeroVector; continue; }
		bHasBone[s] = true;
		// engage on the clips' foot-flat vote (or the stop hold); once locked, hold until the clip lifts the foot (> 9 cm above its
		// height at the lock: the heel rise / toe-off of a planted foot stays put, as the rule-24 "down" test sees it)
		// (also a moving foot that comes down to the planted height (PlantRefZ + 14 cm) before its foot-flat begins: it plants where
		// it touches instead of finishing its approach along the ground)
		const bool bTouch = bLocoShown && bClipCS && PlantRefZ > -1e5f && ClipCS[s].Z <= PlantRefZ + 14.f && FlatW[s] < 0.5f
			&& ClipCS[s].Z < PrevClipCSZ[s] - 0.5f;
		// (a start's swing foot: no new lock, and its lock is held only by the flat vote, which the idle share carries until the
		// walk has more than half the weight: by then the walk has brought it beside the planted one)
		const bool bVote = bAllow && (FlatW[s] >= 0.5f || bStopHold || bTouch);
		const bool bEngage = bVote && (StartSwingFoot != s || bTouch || FlatWM[s] >= 0.5f);
		// (the reference follows the lowest clip height while locked: a foot locked in the air by the stop hold comes down first)
		if (bFootLocked[s] && bClipCS) FootLockCSZ[s] = FMath::Min(FootLockCSZ[s], ClipCS[s].Z);
		const bool bLowNow = bClipCS && ClipCS[s].Z <= FootLockCSZ[s] + 9.f;
		bool bFlat = bFootLocked[s] ? ((bVote && (StartSwingFoot != s || FlatWM[s] >= 0.5f)) || (bAllow && StartSwingFoot != s && bLowNow)) : bEngage;
		if (bCatchRelease[s]) { if (bFootLocked[s] && StepT[s] < 0.f) bFlat = false; bCatchRelease[s] = false; }   // P47-repair
		DbgLock[s] = (FlatW[s] >= 0.5f ? 1 : 0) + (bStopHold ? 2 : 0) + (bTouch ? 4 : 0) + (bLowNow ? 8 : 0) + (bAllow ? 16 : 0) + (StepT[s] >= 0.f ? 32 : 0);
		DbgZ[s] = bClipCS ? ClipCS[s].Z - FootLockCSZ[s] : -999.f;
		// the clip's own foot of the last evaluation (before its IK; one frame late, which a speed-matched planted foot cancels);
		// fallback: the last evaluated foot minus last frame's horizontal correction
		if (bClipCS) ClipFoot[s] = MeshT.TransformPosition(ClipCS[s]);
		else ClipFoot[s] = GetMesh()->GetBoneLocation(Feet[s]) - MeshT.TransformVectorNoScale(FVector(Outs[s]->X, Outs[s]->Y, 0.f));
		if (!bSettleOk && StepT[s] >= 0.f && !bCatchStep[s]) StepT[s] = -1.f;   // a start / input cancels a settle step (the lift eases out)
		if (StepT[s] < 0.f) bCatchStep[s] = false;
		// the last frame's engage: its exact shown position (captured at the evaluation) becomes the target
		{
			FVector Cap0;
			if (bLockFresh[s] && bFootLocked[s] && StepT[s] < 0.f && AI && AI->LastLockCaptured(s, Cap0)) { FootLockW[s].X = Cap0.X; FootLockW[s].Y = Cap0.Y; }
			bLockFresh[s] = false;
		}
		if (bFlat && !bFootLocked[s])
		{
			// engage where the foot is shown now (a lock still fading out keeps its offset: no pop)
			bFootLocked[s] = true;
			FootLockW[s] = ClipFoot[s] + FootLockOffW[s] * FootLockA[s];
			FootLockA[s] = 1.f;
			FootLockCSZ[s] = bClipCS ? ClipCS[s].Z : 0.f;
			if (bClipCS && FlatW[s] >= 0.5f && bLocoShown) PlantRefZ = PlantRefZ < -1e5f ? ClipCS[s].Z : FMath::Lerp(PlantRefZ, ClipCS[s].Z, 0.3f);
			bLockFresh[s] = true;
		}
		if (!bFlat && StepT[s] < 0.f && bFootLocked[s])
		{
			// release: fade out from the offset the foot really had at the last evaluation (no jump at a toe-off)
			bFootLocked[s] = false;
			// P46-repair (rule 23, melee_combo t 2.32: a foot 47 cm in one frame): a lock let go because a punch's legs rise fades
			// out at half the rate (the foot follows the punch stance over ~0.25 s instead of catching up in a few frames)
			bSoftRelease[s] = bLocoShown && UpperLegW > PrevUpperLegW + 0.02f;
			if (AI && FootLockA[s] > 0.01f) FootLockOffW[s] = MeshT.TransformVectorNoScale(AI->LastLockUsedCS(s)) / FootLockA[s];
			// a far offset fades out as a step (lifted on an arc), not along the ground
			ReleaseLiftH[s] = FMath::Clamp(0.3f * (FootLockOffW[s] * FootLockA[s]).Size2D() - 3.f, 0.f, 30.f);
		}
		FootLockA[s] = FMath::FInterpConstantTo(FootLockA[s], bFootLocked[s] ? 1.f : 0.f, Dt, bFootLocked[s] ? 20.f : (bSoftRelease[s] ? 4.f : 8.f));
		if (bFootLocked[s]) bSoftRelease[s] = false;
		float Lift = 0.f;
		if (bFootLocked[s])
		{
			if (StepT[s] >= 0.f)
			{
				// settle step: the locked point travels to the clip's (idle) foot on an arc
				StepT[s] += Dt;
				const float U = FMath::Clamp(StepT[s] / FMath::Max(StepDur[s], 0.05f), 0.f, 1.f);
				const float K = U * U * (3.f - 2.f * U);
				FootLockW[s].X = FMath::Lerp(StepFrom[s].X, ClipFoot[s].X, K);
				FootLockW[s].Y = FMath::Lerp(StepFrom[s].Y, ClipFoot[s].Y, K);
				Lift = StepLiftH[s] * FMath::Sin(PI * U);
				if (U >= 1.f)
				{
					StepT[s] = -1.f; StepGapT = 0.06f; ++SettleSteps;
					FootLockW[s] = ClipFoot[s];
					if (bClipCS) FootLockCSZ[s] = ClipCS[s].Z;
					// P47-repair: a catch-up step ends on the moving clip foot (often mid-swing): the lock lets go on the next frame through
					// the normal release (its one-frame lag fades out) instead of holding the foot in the air and dragging it at the cap
					if (bCatchStep[s]) { bCatchStep[s] = false; bCatchRelease[s] = true; }
					FRJClipEvent E; E.Name = "footstep"; E.Side = Sides[s];
					const FName Key = CueForEvent(E, nullptr);
					if (!Key.IsNone() && Audio) Audio->PlayCue(Key, 0.55f);
					DipZ -= 2.f;
					LastEventNames += TEXT("settle_step ");
				}
			}
			FVector D = FootLockW[s] - ClipFoot[s]; D.Z = 0.f;
			// P47-repair (check v11, probe_pad rule 24: after a pad reversal the stance foot was still locked 2.6 m from the turned body
			// (pivot cap FootLockIdleMax); when the walk started the cap shrank at 300 cm/s and dragged that foot 52 cm along the ground):
			// a locked foot the shrinking cap would drag takes a lifted catch-up step to the clip's foot instead (a start does not cancel it;
			// locomotion only: a landing roll keeps its own release)
			if (bLocoShown && StepT[s] < 0.f && CapWant < LockCapS - 1.f && D.Size() > CapWant + 25.f && (V > 100.f || RJMove()->DesiredSpeed > 0.f))
			{
				const float Dd = D.Size();
				StepT[s] = 0.f; bCatchStep[s] = true;
				StepFrom[s] = FootLockW[s];
				StepDur[s] = FMath::Clamp(0.2f + 0.04f * Dd / 100.f, 0.2f, 0.32f);
				StepLiftH[s] = FMath::Clamp(0.2f * Dd, 15.f, 50.f);
				LastEventNames += FString::Printf(TEXT("catch_step=%s;%.0f "), *Sides[s].ToString(), Dd);
			}
			if (D.Size() > FMath::Max(Cap, 100.f) * 4.f) { bFootLocked[s] = false; FootLockA[s] = 0.f; StepT[s] = -1.f; bCatchStep[s] = false; D = FVector::ZeroVector; }   // teleport / cut
			else if (D.Size() > Cap && StepT[s] < 0.f)
			{
				// past the cap the locked point is dragged along (a slide of the excess only; a later larger cap never pops)
				D = D.GetClampedToMaxSize(Cap);
				FootLockW[s].X = ClipFoot[s].X + D.X; FootLockW[s].Y = ClipFoot[s].Y + D.Y;
			}
			FootLockOffW[s] = D.GetClampedToMaxSize(Cap);
		}
		if (FootLockA[s] <= 0.f) FootLockOffW[s] = FVector::ZeroVector;   // fading out keeps the last offset, then clears
		// a start's swing foot leaves the idle stance on a small arc (the blend with the idle would drag it along the ground)
		if (StartSwingFoot == s && StepT[s] < 0.f && bLocoShown) Lift = FMath::Max(Lift, 32.f * 4.f * LocoW3[0] * (1.f - LocoW3[0]));
		// P46-repair (v9 check / critic_controls: heavy landings slid a planted foot ~2 m: the reach pose's foot, ~2.3 m ahead, was
		// pulled under the body along the ground by the touchdown crossfade): in an in-place landing's crossfade each foot travels
		// on an arc lifted by a quarter of its horizontal distance from the root at the touchdown (<= 60 cm): a step, not a slide
		// P46-repair (render rr_fm: a punch thrown from the run stopped on a mid-stride run pose, then the punch's legs (UpperFull,
		// <= 6 /s) pulled both feet 2.3-3 m along the ground into its stance): while the punch legs blend in over the locomotion
		// each unlocked foot travels on an arc lifted by 0.3 x its distance from the root at the blend's start (<= 60 cm)
		if (bLocoShown && !bFootLocked[s] && UpperLegW > 0.02f && UpperLegW < 0.98f && UpperLegW > PrevUpperLegW + 0.002f)
		{
			if (!bLegStepSet[s]) { const FVector Fc = bClipCS ? ClipCS[s] : GetMesh()->GetBoneLocation(Feet[s], EBoneSpaces::ComponentSpace); LegStepH[s] = FMath::Clamp(0.3f * FVector(Fc.X, Fc.Y, 0.f).Size() - 20.f, 0.f, 60.f); bLegStepSet[s] = true; }
			if (bLegStepSet[s]) Lift = FMath::Max(Lift, LegStepH[s] * FMath::Sin(PI * FMath::Clamp(UpperLegW, 0.f, 1.f)));
		}
		else if (UpperLegW <= 0.02f || UpperLegW >= 0.98f) bLegStepSet[s] = false;
		// (also the get-up's hand-over to the walk with the stick held: render rr_pad t 51.97, a foot pulled 1.06 m by that crossfade)
		const bool bStepFade = Fade < 1.f && (bInPlaceLand || (bLocoShown && PrevClock.Clip && PrevClock.Clip == ClipFor("GetupBack")));
		if (bStepFade)
		{
			// (the shown foot in component space: the pre-IK clip feet are not logged while the IK is off, as at a touchdown)
			if (!bLandStepSet[s]) { const FVector Fc = bClipCS ? ClipCS[s] : GetMesh()->GetBoneLocation(Feet[s], EBoneSpaces::ComponentSpace); LandStepH[s] = FMath::Clamp(0.25f * FVector(Fc.X, Fc.Y, 0.f).Size() - 15.f, 0.f, 60.f); bLandStepSet[s] = true; }
			if (bLandStepSet[s]) Lift = FMath::Max(Lift, LandStepH[s] * FMath::Sin(PI * FMath::Clamp(FadeEase(Fade), 0.f, 1.f)));
		}
		else bLandStepSet[s] = false;
		if (!bFootLocked[s] && FootLockA[s] > 0.f && ReleaseLiftH[s] > 0.f) Lift = FMath::Max(Lift, ReleaseLiftH[s] * FMath::Sin(PI * (1.f - FootLockA[s])));
		if (bFootLocked[s] || FootLockA[s] <= 0.f) ReleaseLiftH[s] = 0.f;
		StepLiftZ[s] = (StepT[s] >= 0.f || Lift > 0.f) ? Lift : FMath::FInterpConstantTo(StepLiftZ[s], 0.f, Dt, 300.f);
		if (bClipCS) PrevClipCSZ[s] = ClipCS[s].Z;
		*Outs[s] = MeshT.InverseTransformVectorNoScale(FootLockOffW[s] * FootLockA[s]) + FVector(0.f, 0.f, StepLiftZ[s]);
		// locked: the proxy resolves the world target against this frame's mesh transform (the offset above is its fallback)
		P.bLockWorld[s] = bFootLocked[s] && FootLockA[s] > 0.f && !bLockFresh[s];
		P.bLockCapture[s] = bLockFresh[s];
		P.LockWorld[s] = FootLockW[s];
		P.LockA[s] = FootLockA[s];
	}
	P.LockCap = Cap;
	// standing: the foot farther than SettleStepMin from its idle place steps there (one foot at a time)
	StepGapT -= Dt;
	if (bSettleOk && StepT[0] < 0.f && StepT[1] < 0.f && StepGapT <= 0.f)
	{
		int32 Best = -1; float BestD = T.SettleStepMin;
		for (int32 s = 0; s < 2; ++s)
		{
			if (!bHasBone[s] || !bFootLocked[s] || FootLockA[s] < 0.99f) continue;
			const float D = FVector::Dist2D(FootLockW[s], ClipFoot[s]);
			if (D > BestD) { BestD = D; Best = s; }
		}
		if (Best >= 0)
		{
			StepT[Best] = 0.f;
			StepFrom[Best] = FootLockW[Best];
			StepDur[Best] = FMath::Clamp(T.SettleStepTime + 0.1f * BestD / 100.f, T.SettleStepTime, 0.6f);
			StepLiftH[Best] = FMath::Clamp(T.SettleStepLift * (0.5f + 0.5f * BestD / 60.f), 10.f, T.SettleStepLift * 1.3f);
		}
	}
}

void ARJCharacter::TickVisibility()
{
	int32 M = 1;
	if (Clock.Clip)
	{
		M = Clock.Clip->StageMaskAt(Clock.T);
		// SPEC 4 rule 6: at least one rendered frame of overlap per swap, forced if a long frame skipped the window
		if (!Clock.bWrapped)
		{
			for (const FRJStageInterval& S : Clock.Clip->StageOn)
				if (S.T0 > Clock.PrevT && S.T1 <= Clock.T) M |= URJClipData::StageBit(S.Stage);
		}
	}
	if (M == 0) M = VisibleMask ? VisibleMask : 1;   // never a frame with no stage
	if (WorldTime < 0.2f) M = 31;                    // pre-warm: every stage drawn once behind the fade
	VisibleMask = M;
	GetMesh()->SetVisibility((M & 1) != 0);
	Stage41->SetVisibility((M & 2) != 0);
	Stage42->SetVisibility((M & 4) != 0);
	Stage34->SetVisibility((M & 8) != 0);
	Jet32->SetVisibility((M & 16) != 0);
	for (UNiagaraComponent* B : Burners) if (B) B->SetVisibility((M & 16) != 0);
}

float ARJCharacter::RollFirstDb() const
{
	// rules.roll_chain.speed_db on the FIRST roll (the touchdown speed): + 6 log10(clamp(v, 20, 40) / 20) dB
	const URJAudioCues* AC = Audio ? Audio->Cues.Get() : nullptr;
	const float Per = AC ? AC->RollSpeedDbPerDecade : 6.f;
	const FVector2D Rg = AC ? AC->RollSpeedRangeMps : FVector2D(20.0, 40.0);
	const float Lo = FMath::Max(float(Rg.X), 1.f), Hi = FMath::Max(float(Rg.Y), Lo);
	return Per * FMath::LogX(10.f, FMath::Clamp(LandSpeedH / 100.f, Lo, Hi) / Lo);
}

float ARJCharacter::RollRepeatDb(bool bOwnCue) const
{
	// rules.roll_chain.repeat_speed_db: + 6 log10(clamp(v, 20, 80) / 80) dB at the roll's current speed; fallback: -9 dB
	const URJAudioCues* AC = Audio ? Audio->Cues.Get() : nullptr;
	if (!bOwnCue) return AC ? AC->RollRepeatFallbackDb : -9.f;
	const float Per = AC ? AC->RollSpeedDbPerDecade : 6.f;
	const FVector2D Rg = AC ? AC->RollRepeatSpeedRangeMps : FVector2D(20.0, 80.0);
	const float Lo = FMath::Max(float(Rg.X), 1.f), Hi = FMath::Max(float(Rg.Y), Lo);
	return Per * FMath::LogX(10.f, FMath::Clamp(RollSpeed / 100.f, Lo, Hi) / Hi);
}

float ARJCharacter::LandImpactScale(const FRJClipEvent& E) const
{
	// a fast fall that takes the roll branch scales its impact by the vertical speed (SPEC 2.5 v2.1)
	if (E.Name != FName("touchdown") || LandKind != ERJLand::Roll) return 1.f;
	return FMath::Clamp(LandVz / 743.f, 1.f, 2.5f);
}

static bool Crossed(float Prev, float Now, bool bWrapped, float E)
{
	if (!bWrapped) return E > Prev && E <= Now;
	return E > Prev || E <= Now;
}

void ARJCharacter::TickEvents()
{
	if (!Clock.Clip) { Clock.Consume(); return; }
	URJClipData* C = Clock.Clip;
	for (const FRJClipEvent& E : C->Events)
	{
		// sound layers at event_t + delay on clip time (negative delays ahead, clamped at the clip start)
		FName Keys[2] = { CueForEvent(E, C), NAME_None };
		if (E.Name == FName("touchdown") && LandKind == ERJLand::Roll) Keys[1] = "roll";
		// P40: a roll-chain jump back into the roll replays clip times after the touchdown: its layers belong to the first
		// roll only (the repeats play their own `roll` cue below)
		const bool bChainRepeat = LandKind == ERJLand::Roll && RollCount > 0 && Mode == ERJMode::Land;
		// P41: the first roll of a landing roll gets rules.roll_chain.speed_db (faster rolls louder, max +1.8 dB); the landing
		// keeps LandImpactScale
		const float RollFirstScale = FMath::Pow(10.f, RollFirstDb() / 20.f);
		for (const FName& Key : Keys)
		{
			if (Key.IsNone() || (bChainRepeat && E.Name == FName("touchdown"))) continue;
			const float Scale = Key == FName("roll") ? RollFirstScale : LandImpactScale(E);
			if (const TArray<FRJSoundLayer>* Ls = Audio->Layers(Key))
			{
				for (const FRJSoundLayer& L : *Ls)
				{
					const float At = FMath::Max(E.T + L.Delay, 0.f);
					if (Crossed(Clock.PrevT, Clock.T, Clock.bWrapped, At)) Audio->PlayLayer(L, Scale, Mode == ERJMode::Jet);
				}
			}
		}
		if (Crossed(Clock.PrevT, Clock.T, Clock.bWrapped, E.T))
		{
			for (const FName& Key : Keys)
				if (!Key.IsNone())
				{
					Audio->PlayedThisFrame += Key.ToString() + TEXT(" ");
					Audio->NoteCueDb(Key, Key == FName("roll") ? RollFirstScale : LandImpactScale(E));
				}
			FireEvent(E, C);
		}
	}
	// P40/P41: a repeated roll of a roll chain (its layers on clip time from RepeatRollT0; the jump frame plays every layer due
	// by now at once). P41 (cues.json rules.roll_chain): the cue `roll_repeat` (a lighter subset) INSTEAD of `roll`, at
	// repeat_speed_db, its variants rotating k = 1, 2, 3, 0 per repeat; without that cue the fallback = layers 0 + 1 of `roll`
	// at -9 dB
	if (RepeatRollT0 >= 0.f && LandKind == ERJLand::Roll && Mode == ERJMode::Land)
	{
		const URJAudioCues* AC = Audio->Cues;
		// P44-combat (J8): R3 (the tuck roll) plays `roll_tuck` when cues.json has it
		const FName RepKey = (RollType == 3 && Audio->Layers("roll_tuck")) ? FName("roll_tuck") : FName("roll_repeat");
		const TArray<FRJSoundLayer>* Rep = Audio->Layers(RepKey);
		const bool bOwnCue = Rep != nullptr;
		if (!Rep) Rep = Audio->Layers("roll");
		const float Vol = FMath::Pow(10.f, RollRepeatDb(bOwnCue) / 20.f);
		if (Rep)
		{
			for (int32 Li = 0; Li < Rep->Num(); ++Li)
			{
				if (!bOwnCue && !(AC ? AC->RollRepeatFallbackLayers.Contains(Li) : (Li <= 1))) continue;
				const FRJSoundLayer& L = (*Rep)[Li];
				const float At = RepeatRollT0 + L.Delay;
				if (bRollJumpFrame ? At <= Clock.T : Crossed(Clock.PrevT, Clock.T, Clock.bWrapped, At)) Audio->PlayLayerVariant(L, RollCount, Vol);
			}
		}
		if (bRollJumpFrame) { Audio->PlayedThisFrame += RepKey.ToString() + TEXT(" "); Audio->NoteCueDb(RepKey, Vol); }
	}
	bRollJumpFrame = false;
	Clock.Consume();
}

FName ARJCharacter::CueForEvent(const FRJClipEvent& E, URJClipData* C) const
{
	static const FName Footstep("footstep"), Pushoff("pushoff"), FoldStart("fold_start"), Lock("lock"), Ignite("ignite"),
		UnfoldStart("unfold_start"), Reach("reach"), Touchdown("touchdown"), ShoulderHit("shoulder_hit"), RollContact("roll_contact"),
		Getup("getup"), HandPlant("hand_plant");
	const bool bAir = bFoldBeganInAir;
	if (E.Name == Footstep)
	{
		switch (SurfaceAt(GetActorLocation()))
		{
		case ERJSurface::Soft: return "footstep_soft";
		case ERJSurface::Snow: return "footstep_snow";
		case ERJSurface::Water: return "footstep_water";
		default: return "footstep_hard";
		}
	}
	if (E.Name == Pushoff) return bFoldIsDive ? FName("pushoff_roof") : FName("pushoff_ground");
	if (E.Name == FoldStart) return bAir ? FName("fold_air") : FName("fold_ground");
	if (E.Name == Lock) return bAir ? FName("lock_air") : FName("lock_ground");
	if (E.Name == Ignite) return bAir ? FName("ignite_air") : FName("ignite_ground");
	if (E.Name == UnfoldStart) return "unfold";
	if (E.Name == Reach) return "unfold_lock";
	if (E.Name == Touchdown)
	{
		switch (LandKind)
		{
		case ERJLand::Heavy: return "landing_heavy";
		case ERJLand::Light: return "landing_light";
		case ERJLand::Water: return "splash";
		case ERJLand::Stumble: return LandVz > Tu().HeavyMinVz ? FName("landing_heavy") : FName("landing");
		case ERJLand::Back: return NAME_None;   // P44-combat: crash_land is played by the pawn (CrashTouchdown)
		default: return "landing";
		}
	}
	if (E.Name == ShoulderHit || E.Name == HandPlant) return NAME_None;   // baked into the roll cue (INTERFACES E v2.1)
	if (E.Name == RollContact)
	{
		// only if more than 2 film frames (0.083 s) after the shoulder hit
		const float Sh = C ? C->EventTime(ShoulderHit, -10.f) : -10.f;
		return (E.T - Sh) > 0.083f ? FName("roll_contact") : NAME_None;
	}
	if (E.Name == Getup) return "getup";
	return NAME_None;
}

void ARJCharacter::FireEvent(const FRJClipEvent& E, URJClipData* C)
{
	LastEventNames += E.Name.ToString() + TEXT(" ");
	static const FName Footstep("footstep"), Pushoff("pushoff"), Ignite("ignite"), Touchdown("touchdown"), RollContact("roll_contact"), ShoulderHit("shoulder_hit"), Plant("plant");
	const FVector Foot = GetMesh()->GetComponentLocation();
	const ERJSurface Surf = SurfaceAt(GetActorLocation());
	if (E.Name == Footstep || E.Name == Pushoff)
	{
		FVector P = Foot;
		const FName Bone = E.Side == FName("L") ? URJAnimInstance::IkFootL : URJAnimInstance::IkFootR;
		if (GetMesh()->GetBoneIndex(Bone) != INDEX_NONE) P = GetMesh()->GetBoneLocation(Bone);
		// m3 brief 5: the effects' +X = travel direction
		const FVector Vh(GetVelocity().X, GetVelocity().Y, 0.f);
		const float TravelYaw = Vh.Size() > 50.f ? Vh.Rotation().Yaw : GetActorRotation().Yaw;
		Fx->Step(FVector(P.X, P.Y, Foot.Z), Surf, E.Name == Pushoff ? 1.6f : 1.f, TravelYaw);
		if (GetCharacterMovement()->IsMovingOnGround()) DipZ -= 5.f;   // 5 cm footfall dip (camera follows the body)
		if (E.Name == Footstep && StopSteps >= 0) ++StopSteps;
		if (E.Name == Pushoff) Kick(0.6f, 10.f, 0.15f);
	}
	else if (E.Name == Ignite)
	{
		IgniteFlashT = WorldTime;
		Kick(0.8f, 0.f, 0.3f);
	}
	else if (E.Name == ShoulderHit || E.Name == RollContact)
	{
		Fx->Sparks(Foot, FVector::UpVector, 1.f, false);
		// P40: every shoulder hit of a fast roll (the friction roll chain) kicks up dust and scrape sparks, with a light camera
		// kick, scaled by the roll's speed
		if (E.Name == ShoulderHit && LandKind == ERJLand::Roll && bRollFriction)
		{
			const FVector Vh(GetVelocity().X, GetVelocity().Y, 0.f);
			const float TravelYaw = Vh.Size() > 50.f ? Vh.Rotation().Yaw : GetActorRotation().Yaw;
			const float K = FMath::Clamp(RollSpeed / 8000.f, 0.f, 1.f);
			Fx->Land(Foot, Surf, FMath::Lerp(0.5f, 1.2f, K), false, TravelYaw);
			Fx->Sparks(Foot, FVector::UpVector, FMath::Lerp(0.8f, 2.f, K), true);
			Kick(0.3f + 0.4f * K, 5.f + 8.f * K, 0.15f + 0.3f * K);
		}
	}
	else if (E.Name == Plant)
	{
		// steering fades back in from the get-up plant (handled in TickLand)
	}
}

ERJSurface ARJCharacter::SurfaceAt(const FVector& Loc) const
{
	// water: an RJJet-channel hit (water surface) above the RJGround hit
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJSurf), false, this);
	Q.bReturnPhysicalMaterial = true;
	FHitResult G, W;
	const FVector A = Loc + FVector(0.f, 0.f, 200.f), B = Loc - FVector(0.f, 0.f, 1200.f);
	const bool bG = GetWorld()->LineTraceSingleByChannel(G, A, B, RJ_ECC_GROUND, Q);
	if (GetWorld()->LineTraceSingleByChannel(W, A, B, RJ_ECC_JET, Q) && (!bG || W.ImpactPoint.Z > G.ImpactPoint.Z + 20.f)) return ERJSurface::Water;
	if (bG && Cfg && G.PhysMaterial.IsValid())
	{
		if (const ERJSurface* S = Cfg->SurfaceByPhysMat.Find(G.PhysMaterial->GetFName())) return *S;
	}
	if (bG && G.PhysMaterial.IsValid())
	{
		// no table entry: the physical material's own name (PM_Soft / PM_Grass / PM_Dirt / PM_Snow / PM_Water / PM_Hard)
		const FString N = G.PhysMaterial->GetName();
		if (N.Contains(TEXT("Snow"))) return ERJSurface::Snow;
		if (N.Contains(TEXT("Water"))) return ERJSurface::Water;
		if (N.Contains(TEXT("Soft")) || N.Contains(TEXT("Grass")) || N.Contains(TEXT("Dirt")) || N.Contains(TEXT("Sand"))) return ERJSurface::Soft;
	}
	if (bG && G.ImpactPoint.Z > 90000.f) return ERJSurface::Snow;   // high mountains without a physical material
	return ERJSurface::Hard;
}

void ARJCharacter::Kick(float Pitch, float Down, float Rumble)
{
	KickVel += FVector(-Pitch * 60.f, 0.f, -Down * 6.f);
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
		if (Rumble > 0.f) PC->PlayDynamicForceFeedback(Rumble, 0.25f, true, true, true, true);
}

void ARJCharacter::TickLoops(float Dt)
{
	if (!Audio->HasCues()) return;
	const URJAudioCues* C = Audio->Cues;
	const float V = GetVelocity().Size();
	// Lambo phase 1: a vehicle form with its own loops (TickVehicleLoops true) keeps the jet's loops below silent; the jet: false
	const bool bOwnVehicleLoops = TickVehicleLoops(Dt);
	const bool bJet = !bOwnVehicleLoops && (Mode == ERJMode::Jet || Mode == ERJMode::JetBrake || (Mode == ERJMode::Fold && bThrottleLive));
	const URJTuning& T = Tu();
	const float Thr = RJMove()->Throttle == ERJThrottle::Boost ? 1.f : RJMove()->Throttle == ERJThrottle::Brake ? 0.15f : 0.5f;
	// Doppler on the jet sounds (SPEC 6): radial speed of the jet relative to the listener (the camera), c = 343 m/s
	{
		const FVector CamPos = Cam->GetComponentLocation();
		const FVector CamVel = Dt > 0.f ? (CamPos - LastCamPos) / Dt : FVector::ZeroVector;
		const FVector Rel = GetActorLocation() - CamPos;
		const float Radial = Rel.SizeSquared() > 1.f ? FVector::DotProduct(GetVelocity() - CamVel, Rel.GetSafeNormal()) : 0.f;   // + = receding
		const float Target = FMath::Clamp(34300.f / FMath::Max(34300.f + Radial, 1000.f), 0.8f, 1.25f);
		DopplerF = FMath::FInterpTo(DopplerF, bJet ? Target : 1.f, Dt, 6.f);
		Audio->JetPitchScale = DopplerF;
	}
	const float Pitch = DopplerF * FMath::Lerp(C->EnginePitch.X, C->EnginePitch.Y, FMath::Clamp(0.5f * Thr + 0.5f * V / T.JetMaxSpeed, 0.f, 1.f));
	// P41: the afterburner layer first (its fades drive what plays under it): rules.afterburner fade_in 0.35 s / fade_out 0.6 s
	// (linear), pitch rules.afterburner_pitch by speed 200 -> 400 m/s x Doppler; under it jet_roar_bright 0.6, jet_roar 0.3,
	// engine_sub +3 dB
	{
		const float FadeIn = FMath::Max(C->AfterburnerFadeIn, 0.01f), FadeOut = FMath::Max(C->AfterburnerFadeOut, 0.01f);
		AbVol = (bJet && bAfterburner) ? FMath::Min(AbVol + Dt / FadeIn, 1.f) : FMath::Max(AbVol - Dt / FadeOut, 0.f);
	}
	const float AbPitch = DopplerF * FMath::Lerp(float(C->AfterburnerPitch.X), float(C->AfterburnerPitch.Y), FMath::Clamp((V - 20000.f) / 20000.f, 0.f, 1.f));
	Audio->SetLoop("jet_afterburner", AbVol > 0.001f ? AbVol : 0.f, AbPitch);
	const float RoarN = bJet ? 0.6f + 0.4f * Thr : 0.f;
	const float BrightN = bJet ? FMath::Clamp((V - T.JetCruise) / (T.JetMaxSpeed - T.JetCruise), 0.f, 1.f) : 0.f;
	Audio->SetLoop("jet_roar", FMath::Lerp(RoarN, bJet ? C->AfterburnerRoarUnder : 0.f, AbVol), Pitch);
	Audio->SetLoop("jet_roar_bright", FMath::Lerp(BrightN, bJet ? C->AfterburnerBrightUnder : 0.f, AbVol), Pitch);
	// P41: jet_idle (cues.json loop, "idle throttle: engine at low throttle / LT brake"): full on the brake, a low bed at
	// neutral below cruise, gone on boost; the spooling engine of a fold before the ignition and the engine winding down
	// through the unfold while the jet stage is still visible
	{
		float IdleV = 0.f;
		const ERJThrottle Th = RJMove()->Throttle;
		if (bOwnVehicleLoops) IdleV = 0.f;
		else if (Mode == ERJMode::Jet && bThrottleLive)
			IdleV = Th == ERJThrottle::Brake ? 0.9f : Th == ERJThrottle::Boost ? 0.f : FMath::GetMappedRangeValueClamped(FVector2f(T.JetCruise, T.JetMaxSpeed), FVector2f(0.35f, 0.1f), V);
		else if (Mode == ERJMode::JetBrake) IdleV = 0.9f;
		else if (Mode == ERJMode::Fold && !bThrottleLive && (VisibleMask & 16)) IdleV = 0.6f;
		else if (Mode == ERJMode::Unfold && (VisibleMask & 16)) IdleV = 0.7f * FMath::Clamp(1.f - ModeTime / FMath::Max(UnfoldSoloT, 0.05f), 0.f, 1.f);
		JetIdleVol = FMath::FInterpTo(JetIdleVol, IdleV, Dt, 6.f);
		Audio->SetLoop("jet_idle", JetIdleVol > 0.005f ? JetIdleVol : 0.f, DopplerF * float(C->EnginePitch.X));
	}
	Audio->SetLoop("turbine_whine", bJet ? 0.5f : (Mode == ERJMode::JetBrake ? 0.3f : 0.f), Pitch);
	Audio->SetLoop("whistle_idle", Mode == ERJMode::JetBrake ? 0.7f : 0.f, 1.f);
	const bool bFall = Mode == ERJMode::Fall || Mode == ERJMode::Unfold;
	Audio->SetLoop("wind_fall", bFall ? FMath::Clamp(V / 3000.f, 0.f, 1.f) : 0.f, 0.9f + V / 20000.f);
	// P47-crash (item 7): crash_fall while the crashed robot is airborne (cues.json: fade in 0.3 s, + 20 log10(clamp(v, 15, 45) / 45) dB,
	// out 0.15 s at the touchdown)
	{
		const bool bCrashAir = Mode == ERJMode::Crash && !bKnockdown && CrashPhase >= 1 && CrashPhase <= 3 && !bCrashGroundUnfold;
		CrashFallVol = FMath::FInterpConstantTo(CrashFallVol, bCrashAir ? 1.f : 0.f, Dt, bCrashAir ? 1.f / 0.3f : 1.f / 0.15f);
		Audio->SetLoop("crash_fall", CrashFallVol > 0.001f ? CrashFallVol * FMath::Clamp(V, 1500.f, 4500.f) / 4500.f : 0.f, 1.f);
	}
	// (Lambo finish, transforms: a vehicle form with its own loops sets air_rush itself (the car's wind); the jet: as before)
	if (!bOwnVehicleLoops) Audio->SetLoop("air_rush", bJet ? FMath::Clamp((V - 3000.f) / 15000.f, 0.f, 1.f) : 0.f, 1.f);
	Audio->SetLoop("whistle_high", bJet ? FMath::Clamp((V - 6000.f) / 10000.f, 0.f, 1.f) * 0.6f : 0.f, Pitch);
	Audio->SetLoop("engine_sub", (bJet ? 0.5f + 0.5f * Thr : 0.f) * FMath::Pow(10.f, C->AfterburnerSubDb * AbVol / 20.f), Pitch);
	Audio->SetLoop("jetbed_original", bJet ? 0.35f : 0.f, Pitch);
	const float Vg = GetVelocity().Size2D();
	Audio->SetLoop("walk_servo", (Mode == ERJMode::Robot && Vg > 50.f && Vg < 900.f) ? 0.5f : 0.f, 1.f);
	const bool bRobot = !bJet && !bFall && Mode != ERJMode::Drive;   // (Lambo finish: no robot hum while the car drives; the jet never drives)
	Audio->SetLoop("robot_idle_hum", bRobot ? 0.4f : 0.f, 1.f);
	Audio->SetLoop("city_street", FMath::Clamp(1.f - LastAGL / 15000.f, 0.f, 1.f) * 0.5f, 1.f);
	Audio->SetLoop("wind_gusts_high", FMath::Clamp((GetActorLocation().Z - 30000.f) / 60000.f, 0.f, 1.f), 1.f);

	// burners: idle glow, plume above cruise throttle, ignition flash
	float Target = 0.f;
	// P40: normal flight stays <= 1 (neutral 1.0, brake 0.4); the afterburner stage = Level AfterburnerLevel rising to
	// AfterburnerLevelMax with the speed toward AfterburnerMaxSpeed (NS_Afterburner's long plume / shock diamonds)
	if (bJet)
	{
		if (bAfterburner)
			Target = FMath::GetMappedRangeValueClamped(FVector2f(T.JetMaxSpeed, T.AfterburnerMaxSpeed), FVector2f(T.AfterburnerLevel, T.AfterburnerLevelMax), V);
		else Target = RJMove()->Throttle == ERJThrottle::Brake ? 0.4f : 1.0f;
	}
	if (WorldTime - IgniteFlashT < 0.35f) Target = FMath::Max(Target, 2.6f);
	if (WorldTime < 0.25f) { Target = 1.f; ThrottleVis = 1.f; }   // SPEC 3 pre-warm: burners once behind the spawn fade
	ThrottleVis = FMath::FInterpTo(ThrottleVis, Target, Dt, Target > ThrottleVis && bAfterburner ? 14.f : 8.f);
	for (UNiagaraComponent* B : Burners)
	{
		if (!B) continue;
		if (ThrottleVis > 0.02f && !B->IsActive()) B->Activate(true);
		if (ThrottleVis <= 0.02f && B->IsActive()) B->Deactivate();
		B->SetVariableFloat(TEXT("Level"), ThrottleVis);
		B->SetVariableFloat(TEXT("Throttle"), FMath::Clamp(Thr, 0.f, 1.f));
	}
}

void ARJCharacter::TickFlyby(float Dt)
{
	// flyby at the predicted closest approach of the jet to the camera (layers up to 1.255 s ahead)
	static const float Lead = 1.255f;
	FlybyCooldown -= Dt;
	const FVector CamPos = Cam->GetComponentLocation();
	const FVector CamVel = Dt > 0.f ? (CamPos - LastCamPos) / Dt : FVector::ZeroVector;
	LastCamPos = CamPos;
	if (FlybyCooldown > 0.f || !(Mode == ERJMode::Jet || Mode == ERJMode::JetBrake) || GetVelocity().Size() < 5000.f) return;
	const FVector Rel = GetActorLocation() - CamPos, RelV = GetVelocity() - CamVel;
	const float V2 = RelV.SizeSquared();
	if (V2 < 1e4f) return;
	const float Tc = -FVector::DotProduct(Rel, RelV) / V2;
	if (Tc <= 0.f || Tc > Lead) return;
	if ((Rel + RelV * Tc).Size() > 2500.f) return;
	Audio->PlayCueIn("flyby", Tc);
	FlybyCooldown = 4.f;
}

// ================================================================================================ reset / test placement
void ARJCharacter::ResetToSpawn()
{
	TestPlaceRobot(SpawnLoc, SpawnYaw, 0.f);
}

void ARJCharacter::TestPlaceRobot(const FVector& Loc, float Yaw, float Speed)
{
	URJMovement* M = RJMove();
	const URJTuning& T = Tu();
	M->TryResize(T.CapsuleRadius, T.CapsuleHalfHeight, TEXT("RJ_RobotPawn"));
	SetActorLocationAndRotation(Loc, FRotator(0.f, Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	MeshPivot->SetRelativeRotation(FQuat::Identity);
	M->SetMovementMode(MOVE_Falling);
	M->Velocity = FRotator(0.f, Yaw, 0.f).Vector() * Speed;
	M->FallGravityScale = 1.f; M->bFallDrag = false; M->FallSteer = FVector::ZeroVector; M->LandLead = 0.f;
	M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 1.f; M->AirBrakeDecel = 0.f; M->bDiveEntry = false;
	M->HeadingDir = FVector::ZeroVector;
	M->bSteerKeepsSpeed = false;
	bFoldPending = false; bReverseQueued = false;
	bLandLoco = false; bWallStagger = false; LandKind = ERJLand::None; bHoldFacing = false; bAirWallHold = false;
	bRollFriction = false; bRollContact = false; RollCount = 0; RepeatRollT0 = -1.f; bAfterburner = false;
	bTeleportLog = true;
	BodyKickP = BodyKickPV = BodyKickR = BodyKickRV = BodyKickZ = BodyKickZV = 0.f; KickDrive = FVector::ZeroVector; KickDriveLeft = 0.f;
	PrevVelH = FVector::ZeroVector; ActualLatAccel = 0.f;
	Mode = ERJMode::Fall; ModeTime = 0.f; FallTime = 0.f; bFallFromUnfold = false; FallStartZ = Loc.Z;
	// m3 brief 3: a standing start on the ground stands (idle) at once: no fall pose, no settle landing, no landing dust
	FVector Gp;
	const float Gd = Speed <= 1.f ? M->GroundDistance(200.f, &Gp) : 1e9f;
	if (Gd < 120.f)
	{
		// within 1.2 m of the ground (start heights are snapped to a trace that can miss the landscape's collision by a
		// few dm on slopes): put the feet on it
		if (FMath::Abs(Gd) > 2.f) SetActorLocation(GetActorLocation() - FVector(0.f, 0.f, Gd - 2.f), false, nullptr, ETeleportType::TeleportPhysics);
		M->SetMovementMode(MOVE_Walking);
		M->Velocity = FVector::ZeroVector;
		M->HeadingDir = FRotator(0.f, Yaw, 0.f).Vector();
		Mode = ERJMode::Robot;
		LocoIdleW = 1.f; LocoRunW = 1.f; StopSteps = -1;
		PlayClip(ClipFor("Idle"), 0.f, 1.f, true, 0.f);
		PivotOffset = FVector::ZeroVector; MeshPivot->SetRelativeLocation(PivotOffset);
	}
	else PlayClip(ClipFor("FallPose"), 0.f, 1.f, true, 0.f);
	CamRot = FRotator(-18.f, Yaw, 0.f);
	CamBlend = 0.f; CamBlendDur = 0.f;
}

void ARJCharacter::TestPlaceJet(const FVector& Loc, float Yaw, float Speed, float PitchDeg)
{
	URJMovement* M = RJMove();
	const URJTuning& T = Tu();
	SetActorLocationAndRotation(Loc, FRotator(0.f, Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	M->TryResize(T.JetSphereRadius, T.JetSphereRadius, TEXT("RJ_JetPawn"));
	Att = FRotator(PitchDeg, Yaw, 0.f).Quaternion();
	Aim = Att.GetForwardVector();
	M->Attitude = Att;
	M->Velocity = Aim * Speed;
	M->EnterJet();
	M->Throttle = ERJThrottle::Neutral; M->bStallFloor = true; M->bDiveEntry = false; M->AirBrakeDecel = 0.f;
	bThrottleLive = true; bFoldPending = false; bReverseQueued = false;
	bHoldFacing = false; bAirWallHold = false; bLandLoco = false; bWallStagger = false;
	bAfterburner = false; PrevJetSpeed = 0.f; bSonicArmed = Speed < T.SonicSpeed; M->bSteerKeepsSpeed = false;
	bTeleportLog = true;
	Mode = ERJMode::Jet; ModeTime = 0.f;
	PlayClip(ClipFor("JetPose"), 0.f, 1.f, true, 0.f);
	CamBlend = 1.f; CamBlendDur = 0.f;
	CamRot = Att.Rotator();
	// P44-controls: a fresh jet state (rates, bank memory, camera transport, afterburner hold)
	AngVel = FVector::ZeroVector; JetBankPrev = JetBankDeg = JetBankOf(Att); JetPitchErrPrev = 0.f; AbHoldT = 0.f; bJetCamInit = false;
}

// ================================================================================================ m3: spawn look / pre-warm
void ARJCharacter::InitLookResidency()
{
	// m3 brief 4: the robot showed untextured (grey) for a moment ~3 s after load. Force every character texture resident
	// (all mips, for the whole session) and remember the materials; the spawn fade holds until both are ready.
	LookStartReal = FPlatformTime::Seconds();
	TSet<UTexture*> Tex;
	TSet<UMaterialInterface*> Mats;
	for (USkeletalMeshComponent* C : { GetMesh(), Stage41.Get(), Stage42.Get(), Stage34.Get(), Jet32.Get() })
	{
		if (!C || !C->GetSkinnedAsset()) continue;
		C->bForceMipStreaming = true;
		C->PrestreamTextures(30.f, true);
		TArray<UTexture*> Used;
		C->GetUsedTextures(Used, EMaterialQualityLevel::Num);
		for (UTexture* T : Used) if (T) Tex.Add(T);
		TArray<UMaterialInterface*> Ms;
		C->GetUsedMaterials(Ms);
		for (UMaterialInterface* M : Ms) if (M) Mats.Add(M);
	}
	for (UTexture* T : Tex)
	{
		T->bForceMiplevelsToBeResident = true;
		T->SetForceMipLevelsToBeResident(30.f);
		LookTextures.Add(T);
	}
	for (UMaterialInterface* M : Mats) LookMaterials.Add(M);
	UE_LOG(LogRJ, Display, TEXT("look residency: %d textures forced resident, %d materials watched"), LookTextures.Num(), LookMaterials.Num());
}

bool ARJCharacter::IsLookReady()
{
	if (bLookReady) return true;
	const double Waited = FPlatformTime::Seconds() - LookStartReal;
	bool bReady = !FApp::CanEverRender();
	int32 NotStreamed = 0, Compiling = 0, Jobs = 0;
	if (!bReady)
	{
		for (const TWeakObjectPtr<UTexture>& W : LookTextures)
			if (UTexture* T = W.Get()) if (!T->IsFullyStreamedIn()) ++NotStreamed;
		for (const TWeakObjectPtr<UMaterialInterface>& W : LookMaterials)
		{
			UMaterialInterface* M = W.Get();
			if (!M) continue;
			// (IsGameThreadShaderMapComplete stays false with on-demand shader compiles: not a readiness signal)
			if (M->IsCompiling()) ++Compiling;
		}
		Jobs = GShaderCompilingManager ? GShaderCompilingManager->GetNumRemainingJobs() : 0;
		bReady = NotStreamed == 0 && Compiling == 0 && Jobs == 0;
	}
	if (bReady || Waited > Tu().LookWaitMax)
	{
		bLookReady = true;
		LookReadyAt = WorldTime;
		UE_LOG(LogRJ, Display, TEXT("RJTEST t=%.3f look ready after %.2f s real (textures not streamed %d, materials compiling %d, shader jobs %d%s)"), WorldTime, Waited,
			NotStreamed, Compiling, Jobs, bReady ? TEXT("") : TEXT(", TIMEOUT"));
	}
	return bLookReady;
}

void ARJCharacter::TickPreWarm()
{
	// brief 3: the pre-warm effects live a few frames (systems compiled, PSOs requested), hidden, then go back to the pool
	if (WorldTime > 0.25f && Fx->PreWarmComps.Num() > 0) Fx->ReleasePreWarm();
}

// ================================================================================================ m3: ground wall hits
void ARJCharacter::HandleGroundWallHit()
{
	URJMovement* M = RJMove();
	if (!M->bGroundWallHit) return;
	M->bGroundWallHit = false;
	if (!(Mode == ERJMode::Robot || Mode == ERJMode::Dash || Mode == ERJMode::Land) || bWallStagger) return;
	const bool bCanStagger = Mode != ERJMode::Dash;   // a blocked dash keeps its hop-fold (SPEC 2.3)
	if (Mode == ERJMode::Land && LandKind == ERJLand::Stagger) return;
	const URJTuning& T = Tu();
	const float S = M->GroundWallImpactSpeed;
	const FVector N = M->GroundWallNormal;
	if (S < T.GroundWallBrushSpeed) return;   // a graze: the slide alone
	const FVector VIn = FVector(M->GroundWallVelIn.X, M->GroundWallVelIn.Y, 0.f).GetSafeNormal();
	const float Side = FVector::CrossProduct(VIn, N).Z >= 0.f ? 1.f : -1.f;   // the shoulder that met the wall
	if (M->bGroundWallTrunk)
	{
		// m4 brief 3: a tree trunk is brushed past (URJMovement slid the run around it): a shoulder bump away from the trunk
		// and a light camera kick; no stagger, no sparks
		const float A = FMath::Clamp(S / 2000.f, 0.f, 1.f);
		BodyKick(0.f, Side * (30.f + 80.f * A), -(40.f + 60.f * A));
		Kick(0.3f + 0.4f * A, 4.f + 6.f * A, 0.15f + 0.2f * A);
		if (WallHitCooldown <= 0.f) { Audio->PlayCue("wall_hit", FMath::Clamp(S / 2400.f, 0.25f, 0.6f)); WallHitCooldown = 0.6f; }
		LastEventNames += TEXT("wall_hit trunk ");
		UE_LOG(LogRJ, Display, TEXT("t=%.3f trunk slide: into-trunk %.0f cm/s, v %s -> %s"), WorldTime, S, *M->GroundWallVelIn.ToCompactString(), *M->Velocity.ToCompactString());
		return;
	}
	Fx->Sparks(M->GroundWallPoint, N, FMath::Clamp(S / 1500.f, 0.2f, 2.f), true);
	if (WallHitCooldown <= 0.f) { Audio->PlayCue("wall_hit", FMath::Clamp(S / 1200.f, 0.4f, 1.f)); WallHitCooldown = 0.6f; }
	LastEventNames += TEXT("wall_hit ");
	const float A = FMath::Clamp(S / 2000.f, 0.f, 1.f);
	// what the hit leaves along the wall: a fast oblique hit keeps running along it (an in-place stagger would skid)
	const FVector Vh(M->Velocity.X, M->Velocity.Y, 0.f);
	const float Along = (Vh - FVector::DotProduct(Vh, N) * N).Size();
	if (S < T.GroundWallStaggerSpeed || !bCanStagger || Along > T.WalkBandMax * 1.5f)
	{
		// glancing hit: a shoulder bump (roll away from the wall, a little back), the run goes on along the wall
		BodyKick(S >= T.GroundWallStaggerSpeed ? -T.WallKickPitch * 0.4f * A : 0.f, Side * (40.f + 120.f * A), -(60.f + 100.f * A));
		Kick(0.4f + 0.6f * A, 6.f + 9.f * A, 0.2f + 0.3f * A);
		UE_LOG(LogRJ, Display, TEXT("t=%.3f ground wall graze: into-wall %.0f cm/s, v %s -> %s"), WorldTime, S, *M->GroundWallVelIn.ToCompactString(), *M->Velocity.ToCompactString());
		return;
	}
	// a real hit: stagger back (body kick + A_LandLight's knee absorb), the bounce brakes out, the facing is held; the
	// player can turn away from WallTurnAwayTime on
	Kick(1.f + S / 2000.f, 15.f, 0.6f);
	BodyKick(-(T.WallKickPitch * (0.4f + A)), Side * 120.f * A, -(120.f + 150.f * A));
	bFoldPending = false;
	StaggerYaw = GetActorRotation().Yaw;
	StaggerWallN = N;
	WallMemoryUntil = WorldTime + 2.5f;
	M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 0.f; M->DesiredSpeed = 0.f; M->DesiredDir = FVector::ZeroVector;
	LandKind = ERJLand::Stagger;
	SetMode(ERJMode::Land);
	bWallStagger = true; bLandLoco = false;
	// from just after its touchdown event (no landing cue): only the absorb
	PlayClip(ClipFor("LandLight"), 0.002f, 0.9f, false, 0.12f);
	UE_LOG(LogRJ, Display, TEXT("t=%.3f ground wall hit: into-wall %.0f cm/s, v %s -> %s (stagger)"), WorldTime, S, *M->GroundWallVelIn.ToCompactString(), *M->Velocity.ToCompactString());
}

void ARJCharacter::FilterWallInput()
{
	// brief 2 "no standing pressed into walls": while the capsule touches a wall, the part of the input into it is dropped:
	// at an angle the robot runs along the wall, head-on it stands (idle) until the player turns away
	URJMovement* M = RJMove();
	if (M->DesiredDir.IsNearlyZero() || M->DesiredSpeed <= 0.f || !M->IsMovingOnGround()) return;
	const URJTuning& T = Tu();
	const UCapsuleComponent* Cap = GetCapsuleComponent();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJWallInput), false, this);
	const FVector Start = GetActorLocation() + FVector(0.f, 0.f, T.StepHeight + 20.f);
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Cap->GetScaledCapsuleRadius(), Cap->GetScaledCapsuleHalfHeight());
	FHitResult H;
	const float Look = WorldTime < WallMemoryUntil ? 400.f : 40.f;
	if (!GetWorld()->SweepSingleByChannel(H, Start, Start + M->DesiredDir * Look, FQuat::Identity, RJ_ECC_ROBOT, Shape, Q)) return;
	FVector N = H.bStartPenetrating ? H.Normal : H.ImpactNormal;
	if (FMath::Abs(N.Z) > 0.5f) return;
	N.Z = 0.f;
	if (!N.Normalize()) return;
	const float D = FVector::DotProduct(M->DesiredDir, N);
	if (D >= 0.f) return;
	const FVector Along = M->DesiredDir - D * N;
	if (URJMovement::IsTrunk(H))
	{
		// m4 brief 3: around a trunk, never stopped by it: the input goes along its tangent (head-on: the side URJMovement slid to)
		const FVector Side = Along.Size() > 0.05f ? Along.GetSafeNormal() : FVector::CrossProduct(FVector::UpVector, N).GetSafeNormal();
		// ... unless that way is blocked too (a trunk next to a wall or another trunk): stand until the player turns away
		FHitResult H2;
		if (GetWorld()->SweepSingleByChannel(H2, Start, Start + Side * Look, FQuat::Identity, RJ_ECC_ROBOT, Shape, Q))
		{
			FVector N2 = H2.bStartPenetrating ? H2.Normal : H2.ImpactNormal;
			N2.Z = 0.f;
			if (FMath::Abs((H2.bStartPenetrating ? H2.Normal : H2.ImpactNormal).Z) <= 0.5f && N2.Normalize() && FVector::DotProduct(Side, N2) < -0.35f)
			{
				M->DesiredDir = FVector::ZeroVector; M->DesiredSpeed = 0.f;
				return;
			}
		}
		M->DesiredSpeed *= FMath::Max(Along.Size(), 0.85f);
		M->DesiredDir = Side;
		return;
	}
	if (Along.Size() < 0.35f) { M->DesiredDir = FVector::ZeroVector; M->DesiredSpeed = 0.f; return; }
	M->DesiredSpeed *= Along.Size();
	M->DesiredDir = Along.GetSafeNormal();
}
