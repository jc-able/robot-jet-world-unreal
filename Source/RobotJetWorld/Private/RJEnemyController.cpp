// P44 enemy AI (SPEC v3 7.3). cpp_combat. A plain AController: each tick fills FRJInput and calls SetBotInput (the test-bot
// path), so enemies fold, dive, unfold at speed, roll-chain, crash and land exactly like the player.
#include "RJEnemyController.h"
#include "RobotJetWorld.h"
#include "RJEnemy.h"
#include "RJEnemyDirector.h"
#include "RJCombatComponent.h"
#include "RJMovement.h"
#include "RJTuning.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/BoxComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "CollisionQueryParams.h"

static FVector EFlat(const FVector& V) { return FVector(V.X, V.Y, 0.f); }

/** Lambo finish (B7, SPEC_LAMBO 3.9): a target in the car form (Drive) is shot at its body box (the combat hitbox's centre; the Drive
 *  capsule centre the old +150 cm aimed above sits 0.24 m over it), led by its velocity over Lead s (the rounds are hitscan: one
 *  frame); never used for a jet / robot target (their aim points are unchanged) */
static FVector CarAimPoint(const ARJCharacter* P, float Lead)
{
	const URJCombatComponent* K = P->Combat;
	const FVector C = (K && K->Hitbox) ? FVector(K->Hitbox->GetComponentLocation()) : P->GetActorLocation();
	return C + P->GetVelocity() * Lead;
}

ARJEnemyController::ARJEnemyController()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	bAttachToPawn = true;
}

ARJEnemy* ARJEnemyController::Me() const { return Cast<ARJEnemy>(GetPawn()); }
ARJCharacter* ARJEnemyController::Player() const { return Cast<ARJCharacter>(UGameplayStatics::GetPlayerPawn(this, 0)); }

void ARJEnemyController::SetState(ERJEnemyState S)
{
	if (S == State) return;
	State = S; StateT = 0.f; BurstT = 0.f; bBurstOn = false; TailT = 0.f; StuckT = 0.f; bAssaultPressed = false;
	if (ARJEnemy* E = Me()) UE_LOG(LogRJ, Display, TEXT("enemy %d state %d"), E->EnemyIndex, int32(S));
}

FVector ARJEnemyController::Avoid(ARJEnemy* E, const FVector& AimDir, float FloorAGL) const
{
	// 5 sphere feelers (r 6 m) along the velocity at 2-3 s horizons push the aim along the hit normal and up; the AGL floor
	const URJTuning& T = URJTuning::Get();
	const FVector P = E->GetActorLocation();
	const FVector V = E->GetVelocity();
	const float S = FMath::Max(V.Size(), 3000.f);
	const FVector Fwd = V.GetSafeNormal(UE_SMALL_NUMBER, AimDir);
	FVector Out = AimDir;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(RJEnemyFeel), false, E);
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd).GetSafeNormal();
	const FVector Dirs[5] = { Fwd, Fwd.RotateAngleAxis(15.f, FVector::UpVector), Fwd.RotateAngleAxis(-15.f, FVector::UpVector),
		Fwd.RotateAngleAxis(-12.f, Right), Fwd.RotateAngleAxis(10.f, Right) };
	for (int32 k = 0; k < 5; ++k)
	{
		const float Len = S * (k == 0 ? 3.f : 2.f);
		FHitResult H;
		if (GetWorld()->SweepSingleByChannel(H, P, P + Dirs[k] * Len, FQuat::Identity, RJ_ECC_JET, FCollisionShape::MakeSphere(600.f), Q))
		{
			const float W = (1.f - H.Time) * (k == 0 ? 2.f : 1.f);
			Out += (FVector(H.ImpactNormal) + FVector(0.f, 0.f, 0.8f)) * W;
		}
	}
	const float Agl = E->AGL();
	if (Agl < FloorAGL) Out += FVector(0.f, 0.f, FMath::Clamp((FloorAGL - Agl) / FloorAGL, 0.f, 1.f) * 2.f);
	(void)T;
	return Out.GetSafeNormal(UE_SMALL_NUMBER, AimDir);
}

void ARJEnemyController::Tick(float Dt)
{
	Super::Tick(Dt);
	ARJEnemy* E = Me();
	if (!E || E->bParked || E->bDummy) return;
	ARJCharacter* P = Player();
	StateT += Dt;
	MeleeCooldown -= Dt;
	URJCombatComponent* K = E->Combat;
	ARJEnemyDirector* D = Director.Get();
	if (E->IsDead())
	{
		if (State != ERJEnemyState::Dead) { SetState(ERJEnemyState::Dead); if (D) D->ReleaseToken(E); }
		return;
	}
	if (State == ERJEnemyState::Dead || State == ERJEnemyState::Idle)
		SetState(E->GetMode() == ERJMode::Jet ? ERJEnemyState::JetPatrol : (Role == ERJEnemyRole::Roof ? ERJEnemyState::RoofGuard : ERJEnemyState::RobotFight));
	// animation only near the view (SPEC 7.2 performance)
	if (P)
	{
		const float Dist = FVector::Dist(P->GetActorLocation(), E->GetActorLocation());
		E->GetMesh()->VisibilityBasedAnimTickOption = Dist > URJTuning::Get().EnemyAnimRange ? EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered
			: EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		// player-form timers
		const bool bPGround = P->GetMode() == ERJMode::Robot || P->GetMode() == ERJMode::Land;
		PlayerGroundT = bPGround ? PlayerGroundT + Dt : 0.f;
		PlayerJetT = P->GetMode() == ERJMode::Jet ? PlayerJetT + Dt : 0.f;
	}
	FRJInput I;
	I.bPad = false;
	K->AIAimDir = FVector::ZeroVector;
	K->AIAimPoint = FVector::ZeroVector;
	K->AimErrorDeg = 0.f;
	const ERJMode M = E->GetMode();
	if (!P || P->IsDead())
	{
		// no target: patrol / stand
		if (M == ERJMode::Jet) TickJet(E, nullptr, Dt, I);
		if (D) D->ReleaseToken(E);
		K->bFireToken = false;
		E->SetBotInput(I);
		return;
	}
	if (M == ERJMode::Crash)
	{
		if (!bWasCrash && E->GetCrashPhase() >= 1 && E->GetCrashPhase() <= 2) UE_LOG(LogRJ, Display, TEXT("RJTEST enemy %d CRASH t=%.2f state %d at %s speed %.0f m/s"), E->EnemyIndex, E->GetWorldTime(), int32(State), *E->GetActorLocation().ToCompactString(), E->GetSpeed() / 100.f);   // P46-cam
		bWasCrash = true; bWasFiring = false;
		E->SetBotInput(I); return;
	}
	bWasCrash = false;   // P46-cam
	if (M == ERJMode::Jet) TickJet(E, P, Dt, I);
	else if (M == ERJMode::Robot || M == ERJMode::Land || M == ERJMode::Dash) TickRobot(E, P, Dt, I);
	else
	{
		// folding / unfolding / falling: hold forward (the fold's climb / the roll chain into the run)
		if (M == ERJMode::Fall || M == ERJMode::Unfold) { E->SetBotCamYaw(EFlat(E->GetVelocity()).Size() > 100.f ? E->GetVelocity().Rotation().Yaw : E->GetActorRotation().Yaw); I.Move.Y = 1.f; }
		if (M == ERJMode::Fold) { I.Move.Y = 1.f; E->SetAimTarget(E->GetActorLocation() + E->GetActorForwardVector() * 100000.f + FVector(0.f, 0.f, 40000.f)); }
	}
	// fire tokens: at most EnemyMaxShooters enemies shoot the player at once
	const bool bWantShoot = I.Fire > 0.5f;
	K->bFireToken = bWantShoot && (!D || D->RequestToken(E));
	if (!bWantShoot && D) D->ReleaseToken(E);
	if (!K->bFireToken) I.Fire = 0.f;
	// P46-cam: burst / crash log lines (Tools/test/rules_p46_cam.py --log: bursts per enemy jet per 10 s, no crashes)
	{
		const bool bFiring = I.Fire > 0.5f;
		if (bFiring && !bWasFiring)
		{
			++Bursts;
			UE_LOG(LogRJ, Display, TEXT("RJTEST enemy %d burst %d t=%.2f mode %d state %d dist %.0f m agl %.0f m player_mode %d"), E->EnemyIndex, Bursts, E->GetWorldTime(),
				int32(M), int32(State), FVector::Dist(P->GetActorLocation(), E->GetActorLocation()) / 100.f, E->AGL() / 100.f, int32(P->GetMode()));
		}
		bWasFiring = bFiring;
	}
	E->SetBotInput(I);
}

void ARJEnemyController::TickJet(ARJEnemy* E, ARJCharacter* P, float Dt, FRJInput& I)
{
	const URJTuning& T = URJTuning::Get();
	URJCombatComponent* K = E->Combat;
	const FVector Me = E->GetActorLocation();
	FVector Goal = Me + E->GetVelocity().GetSafeNormal(UE_SMALL_NUMBER, E->GetActorForwardVector()) * 100000.f;
	float Floor = T.EnemyFloorAGL;
	if (State == ERJEnemyState::RobotFight || State == ERJEnemyState::RobotToJet || State == ERJEnemyState::RoofGuard)
	{
		// just folded into the jet: climb out, then patrol / engage
		Goal = Me + EFlat(E->GetActorForwardVector()) * 100000.f + FVector(0.f, 0.f, 40000.f);
		if (StateT > 4.f || E->AGL() > 25000.f) SetState(ERJEnemyState::JetPatrol);
	}
	const float Dist = P ? FVector::Dist(P->GetActorLocation(), Me) : 1e9f;
	if (P && State == ERJEnemyState::JetPatrol)
	{
		FHitResult H;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJEnemyLOS), false, E); Q.AddIgnoredActor(P);
		const bool bLOS = !GetWorld()->LineTraceSingleByChannel(H, Me, P->GetActorLocation(), RJ_ECC_GROUND, Q);
		// P46-cam: gun passes at the player in either form within EnemyEngageRange (no line of sight needed to start the run-in);
		// a ground assault (unfold + fight on foot) only after EnemyPassesBeforeAssault passes
		(void)bLOS;
		if (PlayerGroundT > T.EnemyGroundAssaultAfter && PassCount >= T.EnemyPassesBeforeAssault && EFlat(P->GetActorLocation() - Me).Size() < 150000.f) { PassCount = 0; SetState(ERJEnemyState::GroundAssault); }
		else if (Dist < T.EnemyEngageRange) SetState(ERJEnemyState::JetEngage);
	}
	switch (State)
	{
	case ERJEnemyState::JetPatrol:
	{
		// waypoint orbit 300-600 m AGL around the home point at ~90 m/s
		const float R = 150000.f;
		OrbitAng += Dt * FMath::Max(E->GetVelocity().Size(), 1000.f) / R;
		const FVector C = Home.IsNearlyZero() ? Me : Home;
		Goal = C + FVector(FMath::Cos(OrbitAng), FMath::Sin(OrbitAng), 0.f) * R;
		const float Gz = Me.Z - E->AGL() - 400.f;
		Goal.Z = Gz + FMath::Lerp(T.EnemyPatrolAGL.X, T.EnemyPatrolAGL.Y, 0.5f);
		I.Brake = E->GetVelocity().Size() > T.EnemyPatrolSpeed * 1.1f ? 1.f : 0.f;
		break;
	}
	case ERJEnemyState::JetEngage:
	{
		// P46-cam (P44 open item "they hang ~600 m off and rarely shoot"): GUN PASSES at the player, jet or robot:
		// 0 attack run: lead pursuit at EnemyPassSpeed (a ground target: high until ~1.3 km, then a dive no steeper than
		//   EnemyPassMaxDiveDeg), bursts EnemyPassBurst within EnemyGunRange and EnemyPassConeDeg of the nose;
		// 1 break at EnemyPassBreakDist / when the target is passed / after 14 s: a climbing turn away for EnemyPassBreakTime;
		// 2 (a ground target) extend away to EnemyPassExtendDist (<= 4.5 s), then the next run. The director's tokens still cap the shooters at 2.
		if (!P) { SetState(ERJEnemyState::JetPatrol); break; }
		if (StateT < Dt * 1.5f) { PassStage = 0; PassT = 0.f; PassMinDist = 1e9f; bRunAhead = false; }
		const bool bPGround = !(P->GetMode() == ERJMode::Jet || P->GetMode() == ERJMode::JetBrake || P->GetMode() == ERJMode::Fold);
		// the ground assault after EnemyPassesBeforeAssault passes: from a lined-up run 0.7-1.5 km out, straight into the low
		// run-in (from a break it flew to an entry point behind itself at afterburner speed and never lined up, p46c4)
		if (bPGround && PlayerGroundT > T.EnemyGroundAssaultAfter && PassCount >= T.EnemyPassesBeforeAssault && PassStage == 0)
		{
			const float D2a = FVector::Dist2D(Me, P->GetActorLocation());
			if (D2a > 80000.f && D2a < 180000.f && E->AGL() < 18000.f && FVector::DotProduct(EFlat(E->GetVelocity()).GetSafeNormal(), EFlat(P->GetActorLocation() - Me).GetSafeNormal()) > 0.85f)
			{
				PassCount = 0; bAssaultFromRun = true; AssaultDir = EFlat(P->GetActorLocation() - Me).GetSafeNormal();
				SetState(ERJEnemyState::GroundAssault); break;
			}
		}
		PassT += Dt;
		const FVector PP = P->GetActorLocation() + FVector(0.f, 0.f, bPGround ? 150.f : 0.f);
		const FVector PV = P->GetVelocity();
		const FVector Lead = PP + PV * (Dist / 100000.f);
		const FVector Nose = E->GetJetAttitude().GetForwardVector();
		const FVector ToP = (PP - Me).GetSafeNormal();
		const float Off = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Nose, (Lead - Me).GetSafeNormal()), -1.f, 1.f)));
		const float Spd = E->GetVelocity().Size();
		const float Agl = E->AGL();
		if (PassStage == 0)
		{
			Goal = Lead;
			PassMinDist = FMath::Min(PassMinDist, Dist);
			{
				// a ground target: stay ~250 m over it until ~1.3 km out; any target: a dive no steeper than EnemyPassMaxDiveDeg
				// and never aimed below EnemyPassFloorAGL over the ground / roofs under the jet (first_minutes p46c2: an enemy
				// diving after the player's low jet hit a city block)
				const float D2 = FVector::Dist2D(Me, PP);
				// (the run before a ground assault comes in low, ~120 m: the assault's run-in descends to ~12 m from it)
				const bool bAssaultNext = PassCount >= T.EnemyPassesBeforeAssault && PlayerGroundT > T.EnemyGroundAssaultAfter;
				if (bPGround && D2 > 130000.f) Goal.Z = FMath::Max(bAssaultNext ? FMath::Min(Goal.Z, PP.Z + 12000.f) : Goal.Z, PP.Z + (bAssaultNext ? 10000.f : 25000.f));
				const float MaxDrop = FMath::Tan(FMath::DegreesToRadians(T.EnemyPassMaxDiveDeg)) * FMath::Max(D2, 1.f);
				Goal.Z = FMath::Max(Goal.Z, Me.Z - MaxDrop);
				Goal.Z = FMath::Max(Goal.Z, Me.Z - Agl + T.EnemyPassFloorAGL);
				Floor = T.EnemyPassFloorAGL;
			}
			// throttle only (no brake: a braking jet slows into the jet-brake hover and sank into the ground, first_minutes p46c1)
			// (a faster target pulling away beyond gun range: match its speed)
			I.Boost = Spd < FMath::Max(T.EnemyPassSpeed * 0.9f, Dist > T.EnemyGunRange ? PV.Size() * 1.1f : 0.f) || Dist > 150000.f ? 1.f : 0.f;
			// (a jet target: a wider cone, the target ahead: the rounds go to the aim point; a merge rarely lines up 12 deg)
			// P46-repair (v9 check: bursts per jet 15-28 s apart in first_minutes against the player's jet): a jet target opens fire
			// within 2.5 x the cone (30 deg: the rounds still go to the aim point with the aim error) out to 1.25 x the gun range
			const bool bInCone = Off < T.EnemyPassConeDeg * (bPGround ? 1.f : 2.5f) && Dist < T.EnemyGunRange * (bPGround ? 1.f : 1.25f) && FVector::DotProduct(Nose, ToP) > (bPGround ? 0.5f : 0.4f);
			TailT = (bInCone && !bPGround) ? TailT + Dt : FMath::Max(TailT - Dt * 0.5f, 0.f);
			BurstT += Dt;
			if (bBurstOn && BurstT > T.EnemyPassBurst.X) { bBurstOn = false; BurstT = 0.f; }
			else if (!bBurstOn && BurstT > T.EnemyPassBurst.Y) { bBurstOn = true; BurstT = 0.f; }
			if (bInCone && !bBurstOn && BurstT > T.EnemyPassBurst.Y * 0.5f && !bWasFiring) { bBurstOn = true; BurstT = 0.f; }   // open fire as soon as the run lines up
			if (bInCone && bBurstOn)
			{
				I.Fire = 1.f;
				K->AIAimPoint = P->GetMode() == ERJMode::Drive ? CarAimPoint(P, Dt) : PP + PV * 0.04f;   // Lambo finish (B7)
				K->AimErrorDeg = T.EnemyAimErrDeg + T.EnemyAimErrPer100 * PV.Size() / 10000.f;
			}
			if (FVector::DotProduct(Nose, ToP) > 0.7f && Dist < T.EnemyGunRange * 1.5f) bRunAhead = true;
			const bool bPassed = bRunAhead && Dist < 60000.f && FVector::DotProduct(Nose, ToP) < 0.3f;
			const bool bLow = Agl < T.EnemyPassFloorAGL * 0.8f && (StateT > 0.5f || PassT > 0.5f);   // (AGL reads 0 on the spawn frame)
			// (P46-repair, critic_combat "the enemy jets are never seen as jets": against a jet the break waits for 60 % of the
			// break distance, ~150 m: the merge passes close enough to read the jet)
			if (Dist < T.EnemyPassBreakDist * (bPGround ? 1.f : 0.6f) || bPassed || bLow || PassT > 14.f || TailT > T.EnemyTailTime)
			{
				// break: climbing turn away (a ground target: pull up hard, 40 deg off; a jet: 100 deg off, slight climb)
				const FVector Fl = EFlat(Nose).GetSafeNormal(UE_SMALL_NUMBER, EFlat(ToP).GetSafeNormal());
				const bool bFlatBreak = bPGround && PassCount + 1 >= T.EnemyPassesBeforeAssault && PlayerGroundT > T.EnemyGroundAssaultAfter;   // the assault follows
				BreakDir = bPGround ? (Fl.RotateAngleAxis(StrafeSign * 45.f, FVector::UpVector) + FVector(0.f, 0.f, bFlatBreak ? 0.12f : 0.45f)).GetSafeNormal()
					: (Fl.RotateAngleAxis(StrafeSign * 100.f, FVector::UpVector) + FVector(0.f, 0.f, 0.2f)).GetSafeNormal();
				if (Agl < T.EnemyBreakAGL) BreakDir = (BreakDir + FVector(0.f, 0.f, 0.6f)).GetSafeNormal();
				StrafeSign = -StrafeSign;
				++PassCount;
				UE_LOG(LogRJ, Display, TEXT("RJTEST enemy %d pass %d t=%.2f closest %.0f m, break at %.0f m (%s), agl %.0f m"), E->EnemyIndex, PassCount, E->GetWorldTime(),
					PassMinDist / 100.f, Dist / 100.f, bPassed ? TEXT("passed") : bLow ? TEXT("low") : PassT > 14.f ? TEXT("time") : TEXT("range"), Agl / 100.f);
				PassStage = 1; PassT = 0.f; bBurstOn = false; BurstT = 0.f; TailT = 0.f; PassMinDist = 1e9f; bRunAhead = false;
			}
		}
		else if (PassStage == 1)
		{
			Goal = Me + BreakDir * 100000.f;
			I.Boost = 1.f;
			// a jet target: straight back into the next run (extending away from a fast jet only loses it)
			if (PassT > T.EnemyPassBreakTime) { PassStage = bPGround ? 2 : 0; PassT = 0.f; }
		}
		else
		{
			// extend: away from the target and up to ~300 m over it, then the next run
			const FVector Away = EFlat(Me - PP).GetSafeNormal(UE_SMALL_NUMBER, EFlat(Nose).GetSafeNormal());
			Goal = Me + (EFlat(Nose).GetSafeNormal() + Away).GetSafeNormal() * 100000.f;
			const bool bLowNext = bPGround && PassCount >= T.EnemyPassesBeforeAssault && PlayerGroundT > T.EnemyGroundAssaultAfter;   // the assault follows: stay low
			Goal.Z = FMath::Max(PP.Z + (bLowNext ? 12000.f : 25000.f), Me.Z - Agl + T.EnemyFloorAGL * 2.f);
			I.Boost = Spd < T.EnemyPassSpeed ? 1.f : 0.f;
			if (Dist > T.EnemyPassExtendDist || PassT > 4.5f)
			{
				PassStage = 0; PassT = 0.f;
				// the passes are flown: the ground assault (unfold + fight on foot) from here, through its entry point
				// (straight into the pursuit run-in: the entry-point loop never lined up this close, p46c12)
				if (bLowNext) { PassCount = 0; bAssaultFromRun = true; AssaultDir = EFlat(PP - Me).GetSafeNormal(); SetState(ERJEnemyState::GroundAssault); break; }
			}
		}
		break;
	}
	case ERJEnemyState::JetBreak:
	{
		Goal = Me + (BreakDir + FVector(0.f, 0.f, 0.15f)).GetSafeNormal() * 100000.f;
		if (StateT > 3.f) SetState(P ? ERJEnemyState::JetEngage : ERJEnemyState::JetPatrol);
		break;
	}
	case ERJEnemyState::GroundAssault:
	{
		if (!P) { SetState(ERJEnemyState::JetPatrol); break; }
		// a straight run-in (the P41 film bot's recipe): fly to an entry point 1.2 km before the player at ~150 m AGL, then
		// descend along the line to ~12 m and press transform within ~400 m: the unfold at speed + the roll chain
		const FVector PP = P->GetActorLocation();
		if ((StateT < 0.05f && !bAssaultFromRun) || AssaultDir.IsNearlyZero())
		{
			AssaultDir = EFlat(PP - Me).GetSafeNormal(UE_SMALL_NUMBER, EFlat(E->GetActorForwardVector()).GetSafeNormal());
			AssaultStage = 0;
		}
		if (bAssaultFromRun) { AssaultStage = 1; if (StateT >= 0.05f) bAssaultFromRun = false; }   // P46-cam (kept past the init window)
		const FVector Entry = PP - AssaultDir * 120000.f;
		const float Agl = E->AGL();
		const float Gz = Me.Z - Agl - 400.f;
		if (AssaultStage == 0)
		{
			Goal = Entry; Goal.Z = Gz + 15000.f;
			I.Boost = FVector::Dist2D(Me, Entry) > 30000.f && E->GetVelocity().Size() < 18000.f ? 1.f : 0.f;   // P46-cam: no 400 m/s loops
			I.Brake = (FVector::Dist2D(Me, Entry) < 40000.f && E->GetVelocity().Size() > 9000.f) ? 1.f : 0.f;
			if (FVector::Dist2D(Me, Entry) < 20000.f && FVector::DotProduct(EFlat(E->GetVelocity()).GetSafeNormal(), AssaultDir) > 0.8f) AssaultStage = 1;
			// re-aim the entry from the far side when it lies behind
			if (StateT > 1.f && FVector::Dist2D(Me, Entry) < 20000.f && FVector::DotProduct(EFlat(E->GetVelocity()).GetSafeNormal(), AssaultDir) <= 0.8f)
				Goal = Me + EFlat(E->GetVelocity()).GetSafeNormal() * 60000.f + FVector(0.f, 0.f, Gz + 15000.f - Me.Z);
		}
		else
		{
			// P46-cam: pure pursuit of the player until 300 m out (a run-in started off a pass is not on the exact line)
			if (FVector::DotProduct(EFlat(PP - Me), AssaultDir) > 30000.f) AssaultDir = EFlat(PP - Me).GetSafeNormal(UE_SMALL_NUMBER, AssaultDir);
			const float Along = FVector::DotProduct(EFlat(PP - Me), AssaultDir);   // distance still to go to the player
			const float WantAgl = FMath::Lerp(1200.f, 15000.f, FMath::Clamp((Along - 50000.f) / 70000.f, 0.f, 1.f));
			Goal = Me + AssaultDir * 30000.f; Goal.Z = Gz + WantAgl + 400.f;
			Floor = FMath::Min(WantAgl * 0.6f, Floor);
			I.Brake = E->GetVelocity().Size() > 9000.f ? 1.f : 0.f;
			// P46-cam: a strafing run on the way in (bursts within gun range / the pass cone, the target ahead)
			{
				const FVector ToPa = (PP + FVector(0.f, 0.f, 150.f) - Me).GetSafeNormal();
				const FVector NoseA = E->GetJetAttitude().GetForwardVector();
				const float DA = FVector::Dist(PP, Me);
				const bool bConeA = DA < T.EnemyGunRange && DA > 15000.f && FVector::DotProduct(NoseA, ToPa) > FMath::Cos(FMath::DegreesToRadians(T.EnemyPassConeDeg * 1.5f));
				BurstT += Dt;
				if (bBurstOn && BurstT > T.EnemyPassBurst.X) { bBurstOn = false; BurstT = 0.f; }
				else if (!bBurstOn && BurstT > T.EnemyPassBurst.Y) { bBurstOn = true; BurstT = 0.f; }
				if (bConeA && bBurstOn) { I.Fire = 1.f; K->AIAimPoint = P->GetMode() == ERJMode::Drive ? CarAimPoint(P, Dt) : PP + FVector(0.f, 0.f, 150.f); K->AimErrorDeg = T.EnemyAimErrDeg; }   // Lambo finish (B7)
			}
			const float Vz = E->GetVelocity().Z;
			if (!bAssaultPressed && Along < 60000.f && Along > -10000.f && Agl < 3000.f && Vz > -500.f && Vz < 200.f)
			{
				I.bTransform = true; bAssaultPressed = true;
				UE_LOG(LogRJ, Display, TEXT("enemy %d ground assault: unfold at %.0f cm/s, %.0f m up, %.0f m before the player"), E->EnemyIndex, E->GetSpeed(), Agl / 100.f, Along / 100.f);
			}
			if (Along < -20000.f || Along > 140000.f) { AssaultStage = 0; AssaultDir = EFlat(PP - Me).GetSafeNormal(); }
		}
		if (StateT > 40.f) SetState(ERJEnemyState::JetPatrol);
		if (P->GetMode() == ERJMode::Jet && PlayerJetT > 2.f) SetState(ERJEnemyState::JetEngage);
		break;
	}
	default: break;
	}
	// avoidance (feelers + the AGL floor), then the MouseFlight aim
	const FVector Want = (Goal - Me).GetSafeNormal(UE_SMALL_NUMBER, E->GetActorForwardVector());
	FVector Dir = State == ERJEnemyState::GroundAssault && AssaultStage == 1 && E->AGL() < 5000.f ? Want : Avoid(E, Want, Floor);
	// P46-cam (first_minutes p46c2 / p46r4: a goal behind the jet made the MouseFlight aim pull a split-S, ~150 m/s straight down
	// into a city block): turn flat. The aim stays within 75 deg of the flight path's heading, its pitch within
	// [-(EnemyPassMaxDiveDeg + 5), +40] deg (the Avoid push may still lift it); the low ground-assault run-in is left alone
	if (!(State == ERJEnemyState::GroundAssault && AssaultStage == 1 && E->AGL() < 5000.f))
	{
		FRotator R = Dir.Rotation();
		const FVector Vh = EFlat(E->GetVelocity());
		const float H = Vh.Size() > 500.f ? Vh.Rotation().Yaw : E->GetJetAttitude().Rotator().Yaw;
		R.Yaw = H + FMath::Clamp(FRotator::NormalizeAxis(R.Yaw - H), -75.f, 75.f);
		R.Pitch = FMath::Clamp(R.Pitch, -(T.EnemyPassMaxDiveDeg + 5.f), 40.f);
		Dir = R.Vector();
	}
	E->SetAimTarget(Me + Dir * 100000.f);
}

void ARJEnemyController::TickRobot(ARJEnemy* E, ARJCharacter* P, float Dt, FRJInput& I)
{
	const URJTuning& T = URJTuning::Get();
	URJCombatComponent* K = E->Combat;
	const FVector Me = E->GetActorLocation();
	const FVector To = EFlat(P->GetActorLocation() - Me);
	const float D = To.Size();
	const float ToYaw = To.Rotation().Yaw;
	E->SetBotCamYaw(ToYaw);
	if (State == ERJEnemyState::JetPatrol || State == ERJEnemyState::JetEngage || State == ERJEnemyState::GroundAssault || State == ERJEnemyState::JetBreak)
		SetState(Role == ERJEnemyRole::Roof && D > 20000.f ? ERJEnemyState::RoofGuard : ERJEnemyState::RobotFight);
	const bool bPInJet = P->GetMode() == ERJMode::Jet;
	// Lambo finish (SPEC_LAMBO 3.9: "enemies do NOT melee a Drive target, they shoot"): the car form is shot at, never punched (the
	// jet player is never in Drive: its path is unchanged)
	const bool bPCar = P->GetMode() == ERJMode::Drive;
	auto Shoot = [&](float ErrDeg)
	{
		BurstT += Dt;
		if (bBurstOn && BurstT > T.EnemyBurst.X) { bBurstOn = false; BurstT = 0.f; }
		else if (!bBurstOn && BurstT > T.EnemyBurst.Y) { bBurstOn = true; BurstT = 0.f; }
		if (!bBurstOn) return;
		I.Fire = 1.f;
		K->AIAimPoint = bPCar ? CarAimPoint(P, Dt)
			: P->GetActorLocation() + FVector(0.f, 0.f, bPInJet ? 0.f : 150.f) + (bPInJet ? P->GetVelocity() * (D / 60000.f) : FVector::ZeroVector);
		K->AimErrorDeg = ErrDeg;
	};
	switch (State)
	{
	case ERJEnemyState::RoofGuard:
	{
		// idle on the roof until the player is within 600 m, then low-accuracy anti-air; melee if the player lands on the roof
		if (D < T.EnemyRoofGuardRange) Shoot(bPInJet ? 6.f : 4.f);
		if (!bPInJet && D < 4000.f && FMath::Abs(P->GetActorLocation().Z - Me.Z) < 600.f) SetState(ERJEnemyState::RobotFight);
		break;
	}
	case ERJEnemyState::RobotFight:
	{
		if ((bPInJet && PlayerJetT > 4.f) || D > 40000.f) { SetState(ERJEnemyState::RobotToJet); break; }
		const float PSpeed = P->GetVelocity().Size();
		const float Err = (T.EnemyAimErrDeg + T.EnemyAimErrPer100 * PSpeed / 10000.f) * (PSpeed < 100.f ? FMath::Max(0.4f, 1.f - StateT / 10.f) : 1.f);
		if (D > 6000.f) { I.Move.Y = 1.f; if (D < 9000.f) Shoot(Err); }
		else if (D > 2500.f)
		{
			// circle at walk speed, blaster bursts
			I.Move = FVector2D(StrafeSign, 0.15f); I.bWalk = true;
			if (StateT > 4.f && FMath::Fmod(StateT, 5.f) < Dt) StrafeSign = -StrafeSign;
			Shoot(Err);
		}
		else if (D > 800.f) { I.Move.Y = 1.f; }
		if (bPCar && D <= 2500.f) Shoot(Err);   // Lambo finish: a car close by is shot, not punched
		// Lambo finish (3.9 playfeel-13): a robot of another height (the car robot) is punched from closer: within its capsule radius +
		// the arrival distance x the height ratio + 60 cm (an 8 m reach from 8 m away lands short of a 5 m robot; the combo's lunge then
		// closes to URJCombatComponent::TickMelee's arrival); equal heights = the jet's 8 m exactly
		// (never closer than the two capsules + 40 cm: the walk-in must end where the capsules can still go)
		float MeleeD = 800.f;
		if (P->CapsuleHalf() != E->CapsuleHalf() && !bPInJet && !bPCar)
		{
			const float Rt = FMath::Min(P->CapsuleHalf(), E->CapsuleHalf()) / FMath::Max(FMath::Max(P->CapsuleHalf(), E->CapsuleHalf()), 1.f);
			MeleeD = FMath::Min(800.f, P->CapsuleRadius() + T.MeleeArriveDist * Rt + 60.f);   // (the combo's lunge closes the rest)
			MeleeD = FMath::Max(MeleeD, P->CapsuleRadius() + E->CapsuleRadius() + 40.f);
			if (D <= 800.f && D > MeleeD) I.Move.Y = 1.f;
		}
		// Lambo finish (3.9 playfeel-13): a robot of another height lying on the ground (knocked down, the crash's get-up) is not
		// punched: the punch aims at the target's chest, and a lying chest is under an 8 m robot's reach (equal heights: the jet's
		// combos exactly)
		const bool bPDownSmall = P->CapsuleHalf() != E->CapsuleHalf() && P->IsDowned();
		// punch combo within 8 m (three taps), then a cooldown
		if (D < MeleeD && MeleeCooldown <= 0.f && !bPInJet && !bPCar && !bPDownSmall)
		{
			const float Ph = FMath::Fmod(StateT, 0.35f);
			if (Ph < Dt) { I.bMeleeEdge = true; ++MeleeTaps; }
			if (MeleeTaps >= 3) { MeleeTaps = 0; MeleeCooldown = 2.5f; }
		}
		// stuck: < 0.5 m/s with input for 2 s, or no line of sight to the player for 3 s (a wall between): run, fold and fly
		StuckT = (I.Move.Size() > 0.3f && E->GetVelocity().Size2D() < 50.f) ? StuckT + Dt : 0.f;
		{
			FHitResult H;
			FCollisionQueryParams Q(SCENE_QUERY_STAT(RJEnemyLOS), false, E); Q.AddIgnoredActor(P);
			const bool bBlocked = GetWorld()->LineTraceSingleByChannel(H, Me + FVector(0.f, 0.f, 300.f), P->GetActorLocation() + FVector(0.f, 0.f, 300.f), RJ_ECC_GROUND, Q);
			NoLosT = bBlocked ? NoLosT + Dt : 0.f;
		}
		if (StuckT > 2.f || NoLosT > 2.f) { UE_LOG(LogRJ, Display, TEXT("enemy %d stuck (%.1f s) / no line of sight (%.1f s): to the jet"), E->EnemyIndex, StuckT, NoLosT); NoLosT = 0.f; SetState(ERJEnemyState::RobotToJet); }
		break;
	}
	case ERJEnemyState::RobotToJet:
	{
		// run (away from the obstacle when stuck) and fold into the jet once at run speed
		if (StateT < 0.05f)
		{
			HomeYaw = ToYaw + 180.f;   // away from the obstacle between us
			// P46-cam: the clearest of 8 headings near that (the fold's climb hit a wall at 25 m/s, first_minutes p46r4)
			float Best = -1.f; const float Base = HomeYaw;
			for (int32 k = 0; k < 8; ++k)
			{
				const float Y = Base + k * 45.f;
				FHitResult H; FCollisionQueryParams Q(SCENE_QUERY_STAT(RJEnemyClear), false, E);
				const FVector A = Me + FVector(0.f, 0.f, 200.f);
				const float Clear = GetWorld()->SweepSingleByChannel(H, A, A + FRotator(0.f, Y, 0.f).Vector() * 25000.f, FQuat::Identity, RJ_ECC_JET, FCollisionShape::MakeSphere(400.f), Q) ? H.Time : 1.f;
				const float Score = Clear - 0.002f * FMath::Abs(FRotator::NormalizeAxis(Y - Base));
				if (Score > Best) { Best = Score; HomeYaw = Y; }
			}
		}
		E->SetBotCamYaw(HomeYaw);
		I.Move.Y = 1.f;
		if (E->GetVelocity().Size2D() > T.RunBandMin && StateT > 0.4f && E->GetMode() == ERJMode::Robot) I.bTransform = true;
		if (StateT > 0.8f && E->GetVelocity().Size2D() < 50.f) { HomeYaw += 90.f; StateT = 0.06f; }
		if (StateT > 6.f) { I.bTransform = true; }
		break;
	}
	default:
		SetState(ERJEnemyState::RobotFight);
		break;
	}
}
