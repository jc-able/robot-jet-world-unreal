// P44 enemy director (SPEC v3 7.4). cpp_combat.
#include "RJEnemyDirector.h"
#include "RobotJetWorld.h"
#include "RJEnemy.h"
#include "RJEnemyController.h"
#include "RJCombatComponent.h"
#include "RJMovement.h"
#include "RJTuning.h"
#include "GameFramework/PlayerStart.h"
#include "Kismet/GameplayStatics.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "CollisionQueryParams.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

ARJEnemyDirector::ARJEnemyDirector()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
}

bool ARJEnemyDirector::UseSpawnRng() const
{
	// lambo_phase0b (phase 0 review: enemy_jet_duel / enemy_ground_assault respawned at a different random point in every
	// -Deterministic run): bot runs draw from SpawnRng, seeded once (rjseed, else a fixed seed, as RollRng); normal play: FMath
	if (SpawnRngMode < 0)
	{
		const TCHAR* Cmd = FCommandLine::Get();
		int32 Seed = 0;
		FString Bot;
		SpawnRngMode = 0;
		if (FParse::Value(Cmd, TEXT("rjseed="), Seed)) SpawnRngMode = 1;
		else if (FParse::Value(Cmd, TEXT("rjbot="), Bot)) { Seed = 4646; SpawnRngMode = 1; }   // lambo_phase1b: an empty -rjbot= too, as RollRng
		if (SpawnRngMode == 1) SpawnRng.Initialize(int32(HashCombine(uint32(Seed), GetTypeHash(GetName()))));
	}
	return SpawnRngMode == 1;
}

ARJCharacter* ARJEnemyDirector::Player() const { return Cast<ARJCharacter>(UGameplayStatics::GetPlayerPawn(this, 0)); }

ARJEnemy* ARJEnemyDirector::SpawnOne(int32 Role, const FVector& Loc, float Yaw, bool bJet, float Speed)
{
	FActorSpawnParameters P; P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ARJEnemy* E = GetWorld()->SpawnActor<ARJEnemy>(ARJEnemy::StaticClass(), Loc, FRotator(0.f, Yaw, 0.f), P);
	if (!E) return nullptr;
	E->EnemyIndex = Enemies.Num();
	E->Rng.Initialize(int32(E->EnemyIndex * 7919 + 17));
	Enemies.Add(E);
	if (ARJEnemyController* C = Cast<ARJEnemyController>(E->GetController()))
	{
		C->Role = ERJEnemyRole(FMath::Clamp(Role, 0, 2));
		C->Director = this;
		C->Home = Loc; C->HomeYaw = Yaw;
	}
	E->Unpark(Loc, Yaw, bJet, Speed);
	return E;
}

void ARJEnemyDirector::Setup(int32 Count, bool bActivateNow)
{
	// the spawn itself happens on the director's first tick (not inside the world's BeginPlay loop)
	PendingCount = Count;
	ActivateAt = bActivateNow ? 0.f : URJTuning::Get().EnemyActivateDelay;
}

void ARJEnemyDirector::DoSetup()
{
	// pre-spawn and park every enemy now (no hitch at runtime); default roles: 2 jets + 2 roof robots
	const int32 Count = PendingCount;
	PendingCount = 0;
	for (int32 i = 0; i < Count; ++i)
	{
		const int32 Role = (i % 4) < 2 ? 0 : 1;
		ARJEnemy* E = SpawnOne(Role, FVector(0.f, 0.f, -500000.f - i * 5000.f), 0.f, false, 0.f);
		if (E) E->Park();
	}
	UE_LOG(LogRJ, Display, TEXT("RJTEST enemy director: %d enemies parked, activate at %.0f s or the first transform"), Enemies.Num(), ActivateAt);
}

bool ARJEnemyDirector::PickSpawn(int32 Role, FVector& OutLoc, float& OutYaw, bool& bOutJet) const
{
	// PlayerStarts tagged EnemyAir / EnemyRoof / EnemyStreet (>= EnemyRespawnMinDist from the player, behind the camera first),
	// else an auto layout around the player (air 2.5 km out at ~400 m AGL; street 1.5 km out on the ground)
	const URJTuning& Tu = URJTuning::Get();
	ARJCharacter* P = Player();
	const FVector PL = P ? P->GetActorLocation() : FVector::ZeroVector;
	const FVector CamF = P ? FRotator(0.f, P->GetBotCamYaw(), 0.f).Vector() : FVector::ForwardVector;
	static const TCHAR* Tags[3] = { TEXT("EnemyAir"), TEXT("EnemyRoof"), TEXT("EnemyStreet") };
	APlayerStart* Best = nullptr; float BestScore = -1e9f;
	for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
	{
		if (!It->PlayerStartTag.ToString().Equals(Tags[FMath::Clamp(Role, 0, 2)], ESearchCase::IgnoreCase)) continue;
		const FVector L = It->GetActorLocation();
		const float D = FVector::Dist2D(L, PL);
		const float Behind = -FVector::DotProduct((L - PL).GetSafeNormal2D(), CamF);
		const float Score = (D >= Tu.EnemyRespawnMinDist ? 1000.f : 0.f) + Behind * 10.f - D / 100000.f + (UseSpawnRng() ? SpawnRng.FRand() : FMath::FRand());
		// in use by a live enemy within 50 m: skip
		bool bUsed = false;
		for (const TObjectPtr<ARJEnemy>& E : Enemies) if (E && !E->bParked && !E->IsDead() && FVector::Dist(E->GetActorLocation(), L) < 5000.f) bUsed = true;
		if (!bUsed && Score > BestScore) { BestScore = Score; Best = *It; }
	}
	bOutJet = Role == 0;
	if (Best)
	{
		OutLoc = Best->GetActorLocation(); OutYaw = Best->GetActorRotation().Yaw;
		return true;
	}
	// auto layout
	const float Ang = (UseSpawnRng() ? SpawnRng.FRandRange(-60.f, 60.f) : FMath::FRandRange(-60.f, 60.f)) + 180.f;
	const FVector Dir = CamF.RotateAngleAxis(Ang, FVector::UpVector);
	const float R = Role == 0 ? 250000.f : Tu.EnemyRespawnMinDist;
	FVector L = PL + Dir * R;
	FHitResult H;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJEnemySpawn), false);
	const bool bG = GetWorld()->LineTraceSingleByChannel(H, FVector(L.X, L.Y, PL.Z + 300000.f), FVector(L.X, L.Y, PL.Z - 300000.f), RJ_ECC_GROUND, Q);
	const float Gz = bG ? H.ImpactPoint.Z : PL.Z - (P ? P->AirZ() : 400.f);   // Lambo phase 1: the player's body (jet 400)
	L.Z = Role == 0 ? Gz + 40000.f : Gz + 405.f;   // the enemy's body (a jet robot) stays 405
	OutLoc = L; OutYaw = (-Dir).Rotation().Yaw;
	return true;
}

void ARJEnemyDirector::Activate()
{
	if (bActive) return;
	bActive = true;
	for (const TObjectPtr<ARJEnemy>& E : Enemies)
	{
		if (!E) continue;
		const ARJEnemyController* C = Cast<ARJEnemyController>(E->GetController());
		const int32 Role = C ? int32(C->Role) : 0;
		FVector L; float Yaw = 0.f; bool bJet = false;
		PickSpawn(Role, L, Yaw, bJet);
		E->Unpark(L, Yaw, bJet, URJTuning::Get().EnemyPatrolSpeed);
		if (ARJEnemyController* EC = Cast<ARJEnemyController>(E->GetController())) { EC->Home = L; EC->HomeYaw = Yaw; }
		UE_LOG(LogRJ, Display, TEXT("RJTEST enemy %d active: role %d at %s (%s)"), E->EnemyIndex, Role, *L.ToCompactString(), bJet ? TEXT("jet") : TEXT("robot"));
	}
}

void ARJEnemyDirector::SetEnabled(bool bOn)
{
	bEnabled = bOn;
	for (const TObjectPtr<ARJEnemy>& E : Enemies) if (E && !bOn) E->Park();
	if (bOn && bActive) { bActive = false; Activate(); }
	Tokens.Reset(); RespawnAt.Reset();
	UE_LOG(LogRJ, Display, TEXT("RJTEST enemies %s"), bOn ? TEXT("on") : TEXT("off"));
}

bool ARJEnemyDirector::RequestToken(ARJEnemy* E)
{
	for (int32 i = Tokens.Num() - 1; i >= 0; --i)
		if (!Tokens[i].IsValid() || Tokens[i]->IsDead() || Tokens[i]->bParked) Tokens.RemoveAt(i);
	const float Now = E ? E->GetWorldTime() : 0.f;
	for (const TWeakObjectPtr<ARJEnemy>& W : Tokens) if (W.Get() == E) { TokenFireT.Add(E, Now); return true; }
	if (Tokens.Num() >= URJTuning::Get().EnemyMaxShooters)
	{
		// P46-repair (v9 check: jet bursts 15-28 s apart in first_minutes): a JET that has not fired for 7 s takes the token of the
		// shooter holding the longest-running fire (still at most EnemyMaxShooters at once); ground robots keep the old queue
		const float* Last = TokenFireT.Find(E);
		if (!E || E->GetMode() != ERJMode::Jet || (Last && Now - *Last < 7.f)) return false;
		int32 Oldest = -1; float OldestT = 1e9f;
		for (int32 i = 0; i < Tokens.Num(); ++i)
			if (const float* Got = TokenGotT.Find(Tokens[i].Get())) { if (*Got < OldestT) { OldestT = *Got; Oldest = i; } }
		if (Oldest < 0 || Now - OldestT < 1.5f) return false;
		Tokens.RemoveAt(Oldest);
	}
	Tokens.Add(E);
	TokenGotT.Add(E, Now); TokenFireT.Add(E, Now);
	return true;
}

void ARJEnemyDirector::ReleaseToken(ARJEnemy* E)
{
	Tokens.RemoveAll([E](const TWeakObjectPtr<ARJEnemy>& W) { return !W.IsValid() || W.Get() == E; });
}

int32 ARJEnemyDirector::AliveCount() const
{
	int32 N = 0;
	for (const TObjectPtr<ARJEnemy>& E : Enemies) if (E && !E->bParked && !E->IsDead()) ++N;
	return N;
}

void ARJEnemyDirector::OnEnemyDied(ARJEnemy* E)
{
	if (E && !RespawnAt.Contains(E)) RespawnAt.Add(E, T + URJTuning::Get().EnemyRespawnDelay);
	ReleaseToken(E);
}

void ARJEnemyDirector::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	if (PendingCount > 0) { DoSetup(); return; }
	ARJCharacter* P = Player();
	if (P && P->GetInput().bEnemiesToggleEdge) SetEnabled(!bEnabled);
	if (!bEnabled) return;
	if (!bActive && (T >= ActivateAt || (P && P->TransformCount > 0))) Activate();
	if (!bActive) return;
	for (const TObjectPtr<ARJEnemy>& E : Enemies)
	{
		if (!E) continue;
		if (E->IsDead() && !RespawnAt.Contains(E.Get())) OnEnemyDied(E);
		// the burst plays 2.5 s, then the enemy is parked until its respawn
		if (E->IsDead() && !E->bParked && E->IsHidden()) E->Park();
	}
	if (bNoAutoRespawn) return;
	TArray<TWeakObjectPtr<ARJEnemy>> Due;
	for (const TPair<TWeakObjectPtr<ARJEnemy>, float>& R : RespawnAt) if (T >= R.Value) Due.Add(R.Key);
	for (const TWeakObjectPtr<ARJEnemy>& W : Due)
	{
		RespawnAt.Remove(W);
		ARJEnemy* E = W.Get();
		if (!E) continue;
		const ARJEnemyController* C = Cast<ARJEnemyController>(E->GetController());
		FVector L; float Yaw = 0.f; bool bJet = false;
		PickSpawn(C ? int32(C->Role) : 0, L, Yaw, bJet);
		E->Unpark(L, Yaw, bJet, URJTuning::Get().EnemyPatrolSpeed);
		UE_LOG(LogRJ, Display, TEXT("RJTEST enemy %d respawn at %s, %.0f m from the player"), E->EnemyIndex, *L.ToCompactString(), P ? FVector::Dist(L, P->GetActorLocation()) / 100.f : -1.f);
	}
}
