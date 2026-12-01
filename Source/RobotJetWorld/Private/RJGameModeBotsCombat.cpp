// P44-combat bot scenarios + CSV columns (cpp_combat; SPEC v3 5.6, 6.4, 7.6, 8.3, 9.6). Every scenario marks its phases in the
// events column (tokens k_<name>) for Tools/test/rules_p44_combat.py (rules 19-22).
#include "RJGameMode.h"
#include "RobotJetWorld.h"
#include "RJCharacter.h"
#include "RJCombatComponent.h"
#include "RJMovement.h"
#include "RJTuning.h"
#include "RJEnemy.h"
#include "RJEnemyController.h"
#include "RJEnemyDirector.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

static ARJEnemy* SpawnDummyEnemy(UWorld* W, const FVector& Loc, float Yaw, bool bJet, float Speed)
{
	FActorSpawnParameters P; P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ARJEnemy* E = W->SpawnActor<ARJEnemy>(ARJEnemy::StaticClass(), Loc, FRotator(0.f, Yaw, 0.f), P);
	if (!E) return nullptr;
	E->bDummy = true;
	E->Revive(Loc, Yaw, bJet, Speed);
	return E;
}

void ARJGameMode::SpawnDirector()
{
	// normal play: EnemyCount (default 4) enemies; a bot run: none unless -rjenemies=N (enemy_* scenarios spawn their own)
	const URJTuning& Tu = URJTuning::Get();
	int32 N = Scenario.IsEmpty() ? Tu.EnemyCount : 0;
	FParse::Value(FCommandLine::Get(), TEXT("rjenemies="), N);
	if (Scenario.StartsWith(TEXT("enemy_")) && !FParse::Param(FCommandLine::Get(), TEXT("rjenemies"))) N = 0;   // the scenario spawns its own
	if (N <= 0 || Director) return;
	FActorSpawnParameters P; P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Director = GetWorld()->SpawnActor<ARJEnemyDirector>(ARJEnemyDirector::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, P);
	if (Director) Director->Setup(N, !Scenario.IsEmpty());
	Note(FString::Printf(TEXT("enemy director: %d enemies"), N));
}

FString ARJGameMode::CombatLogCols(ARJCharacter* C, bool bTail) const
{
	const URJCombatComponent* K = C->Combat;
	if (bTail)
		return FString::Printf(TEXT("%.3f,%.1f,%d,%d,%d"), C->GetChestUp(), K ? K->Heat : 0.f, K ? K->Hits : 0, K ? K->Shots : 0, K ? K->Kills : 0);
	int32 Alive = 0;
	for (TActorIterator<ARJCharacter> It(GetWorld()); It; ++It) if (It->Team != C->Team && !It->IsDead() && !It->IsHidden()) ++Alive;
	const FRJInput& In = C->GetInput();
	return FString::Printf(TEXT("%.1f,%.2f,%d,%d,%d,%d,%d,%d"), K ? K->HP : 0.f, In.Fire, In.bAim ? 1 : 0, K ? K->MeleeStep : 0,
		K ? K->TargetId : -1, Alive, C->GetCrashPhase(), C->GetRollType());
}

bool ARJGameMode::RunBotCombat(ARJCharacter* C, float Dt, FRJInput& I)
{
	static const TCHAR* Mine[] = { TEXT("crash_building"), TEXT("crash_low"), TEXT("crash_graze"), TEXT("crash_terrain"), TEXT("crash_roof_edge"),
		TEXT("melee_combo"), TEXT("melee_running"), TEXT("blaster_static"), TEXT("blaster_running_strafe"), TEXT("aim_mode_walk"),
		TEXT("jet_guns_target"), TEXT("jet_guns_overheat"), TEXT("player_death_respawn"), TEXT("knockdown"),
		TEXT("enemy_jet_duel"), TEXT("enemy_ground_assault"), TEXT("enemy_roofguard"), TEXT("enemy_stuck_escape"), TEXT("enemy_full_4"),
		TEXT("blaster_aim"), TEXT("blaster_hip"), TEXT("first_minutes"),   // P46-cam
		TEXT("crash_p47_a0"), TEXT("crash_p47_a30"), TEXT("crash_p47_a60"), TEXT("crash_p47_low"), TEXT("crash_p47_terrain"), TEXT("crash_p47_stick") };   // P47-crash
	bool bMine = false;
	for (const TCHAR* S : Mine) if (Scenario == S) { bMine = true; break; }
	if (!bMine) return false;
	auto Next = [this](int32 S) { Step = S; StepT = 0.f; };
	auto Mark = [C](const FString& Tok) { C->LastEventNames += Tok + TEXT(" "); };
	const ERJMode M = C->GetMode();
	const URJTuning& Tu = URJTuning::Get();
	I.bPad = false;
	CombatT += Dt;

	// P46-cam scenarios (blaster_aim, blaster_hip, first_minutes): the bot aims like a player, through the camera
	if (RunBotP46Cam(C, Dt, I)) return true;

	// ---------------------------------------------------------------- J9 crash scenarios (L_Test tower: x -46..46 m, y -33..33 m, 240 m)
	if (Scenario.StartsWith(TEXT("crash_")))
	{
		struct FCase { float V, Ang, Z, Pitch; };
		TArray<FCase> Cases;
		if (Scenario == TEXT("crash_building")) Cases = { { 8000.f, 90.f, 10000.f, 0.f }, { 20000.f, 60.f, 10000.f, 0.f }, { 8000.f, 30.f, 10000.f, 0.f } };
		else if (Scenario == TEXT("crash_low")) Cases = { { 8000.f, 90.f, 400.f, 0.f }, { 8000.f, 90.f, 1200.f, 0.f } };
		else if (Scenario == TEXT("crash_graze")) Cases = { { 15000.f, 10.f, 6000.f, 0.f } };
		else if (Scenario == TEXT("crash_terrain")) Cases = { { 8000.f, 0.f, 6000.f, -35.f } };
		// P47-crash (brief item 8): the crash matrix: 0 / 30 / 60 deg from head-on (Ang = to the wall plane 90 / 60 / 30) x 80 / 150 /
		// 250 m/s, 100 m up; a low (25 m) head-on; steep terrain at 150 m/s; a head-on with the stick held through the get-up
		else if (Scenario == TEXT("crash_p47_a0")) Cases = { { 8000.f, 90.f, 10000.f, 0.f }, { 15000.f, 90.f, 10000.f, 0.f }, { 25000.f, 90.f, 10000.f, 0.f } };
		else if (Scenario == TEXT("crash_p47_a30")) Cases = { { 8000.f, 60.f, 10000.f, 0.f }, { 15000.f, 60.f, 10000.f, 0.f }, { 25000.f, 60.f, 10000.f, 0.f } };
		else if (Scenario == TEXT("crash_p47_a60")) Cases = { { 8000.f, 30.f, 10000.f, 0.f }, { 15000.f, 30.f, 10000.f, 0.f }, { 25000.f, 30.f, 10000.f, 0.f } };
		else if (Scenario == TEXT("crash_p47_low")) Cases = { { 15000.f, 90.f, 2500.f, 0.f } };
		else if (Scenario == TEXT("crash_p47_terrain")) Cases = { { 15000.f, 0.f, 6000.f, -35.f } };
		else if (Scenario == TEXT("crash_p47_stick")) Cases = { { 15000.f, 90.f, 10000.f, 0.f } };
		else Cases = { { 8000.f, 90.f, 23600.f, 0.f } };   // crash_roof_edge: just below the roof edge
		if (Step == 0)
		{
			if (Sub >= Cases.Num()) { Next(9); return true; }
			const FCase& K = Cases[Sub];
			FVector P; float Yaw;
			if (Scenario == TEXT("crash_terrain") || Scenario == TEXT("crash_p47_terrain"))
			{
				P = FVector(-150000.f, -60000.f, K.Z); Yaw = 0.f;
			}
			else
			{
				// toward the tower's -X face at angle K.Ang to the wall plane, reaching it after ~0.8 s
				const float A = FMath::DegreesToRadians(K.Ang);
				const FVector D(FMath::Sin(A), FMath::Cos(A), 0.f);
				const FVector Hit(-4600.f, K.Ang < 89.f ? 1500.f : 0.f, K.Z);
				P = Hit - D * K.V * 0.8f; Yaw = D.Rotation().Yaw;
			}
			C->TestPlaceJet(P, Yaw, K.V, K.Pitch);
			CombatP0 = P;
			Mark(FString::Printf(TEXT("k_case_%d"), Sub));
			Note(FString::Printf(TEXT("%s case %d: %.0f m/s at %.0f deg, %.0f m up (start %s yaw %.1f pitch %.0f)"), *Scenario, Sub, K.V / 100.f, K.Ang, K.Z / 100.f, *P.ToCompactString(), Yaw, K.Pitch));
			Next(1);
		}
		else if (Step == 1)
		{
			if (M == ERJMode::Crash) { Note(FString::Printf(TEXT("crash at %.2f s after the start, v %.0f"), StepT, C->GetSpeed())); Next(2); }
			else if (StepT > 4.f) { Note(TEXT("no crash within 4 s")); Mark(TEXT("k_nocrash")); ++Sub; Next(0); }
		}
		else if (Step == 2)
		{
			// P47-crash: crash_p47_stick holds the stick (to the side of the facing) from the lie on: the get-up must hand over
			// to the run with a blend (no spin / skid)
			if (Scenario == TEXT("crash_p47_stick") && (C->GetCrashPhase() >= 5 || (M != ERJMode::Crash && StepT < 6.f + 20.f))) I.Move = FVector2D(1.f, 0.f);
			if (Scenario == TEXT("crash_p47_stick") && M == ERJMode::Robot && C->ModeTime > 2.5f)
			{
				Note(FString::Printf(TEXT("%s case %d done (stick): at %s"), *Scenario, Sub, *C->GetActorLocation().ToCompactString()));
				Mark(FString::Printf(TEXT("k_done_%d"), Sub));
				++Sub; Next(0);
			}
			else if (Scenario != TEXT("crash_p47_stick") && M == ERJMode::Robot && C->ModeTime > 1.f)
			{
				const float WallD = FMath::Abs(C->GetActorLocation().X + 4600.f);
				Note(FString::Printf(TEXT("%s case %d done: crash -> idle %.2f s, wall distance %.0f cm, at %s"), *Scenario, Sub, StepT, WallD, *C->GetActorLocation().ToCompactString()));
				Mark(FString::Printf(TEXT("k_done_%d"), Sub));
				++Sub; Next(0);
			}
			else if (StepT > 25.f) { Note(TEXT("crash case timed out")); ++Sub; Next(0); }
		}
		return true;
	}

	// ---------------------------------------------------------------- J5 melee / blaster / aim (L_Test street area)
	const FVector Street = StreetStart + FVector(0.f, -20000.f, 405.f);
	if (Scenario == TEXT("melee_combo") || Scenario == TEXT("melee_running") || Scenario == TEXT("blaster_static") || Scenario == TEXT("aim_mode_walk")
		|| Scenario == TEXT("blaster_running_strafe") || Scenario == TEXT("knockdown"))
	{
		const bool bRun = Scenario == TEXT("melee_running") || Scenario == TEXT("blaster_running_strafe");
		if (Step == 0)
		{
			C->TestPlaceRobot(Street, 0.f, 0.f);
			// Lambo finish: the car robot's melee reach is x s (MeleeMagnetRange P L, SPEC_LAMBO 3.10): melee_combo's start distance
			// scales with the pawn's magnet range (the jet: x 1.0 exactly)
			const float Ms = C->Tu().MeleeMagnetRange / URJTuning::Get().MeleeMagnetRange;
			const float Dist = Scenario == TEXT("melee_combo") ? 1000.f * Ms : Scenario == TEXT("melee_running") ? 8000.f : Scenario == TEXT("knockdown") ? 600.f : 4000.f;
			if (Scenario != TEXT("aim_mode_walk"))
			{
				ARJEnemy* D = SpawnDummyEnemy(GetWorld(), Street + FVector(Dist, 0.f, 0.f), 180.f, false, 0.f);
				Dummy = D;
				Note(FString::Printf(TEXT("%s: dummy %d at %.0f m"), *Scenario, D ? URJCombatComponent::IdOf(D) : -1, Dist / 100.f));
			}
			Next(1);
			return true;
		}
		ARJCharacter* D = Dummy.Get();
		if (Step == 1) { if (StepT > 1.0f) Next(2); return true; }
		if (Scenario == TEXT("knockdown"))
		{
			// the dummy punches the player 3 times (the 3rd knocks it down): the knockdown path (back landing, get-up)
			if (D && StepT > 0.2f && Sub < 3 && StepT > 0.3f + Sub * 0.35f) { FRJInput E; E.bMeleeEdge = true; D->SetBotInput(E); ++Sub; }
			if (C->GetCrashPhase() == 7 && !bWallSeen) { bWallSeen = true; Note(TEXT("player knocked down")); }
			if (StepT > 8.f) { Note(FString::Printf(TEXT("knockdown done: hp %.0f mode %d"), C->Combat->HP, int32(M))); Next(9); }
			return true;
		}
		if (Scenario == TEXT("melee_combo") || Scenario == TEXT("melee_running"))
		{
			if (bRun && Step == 2)
			{
				I.Move.Y = 1.f;
				if (D && FVector::Dist2D(D->GetActorLocation(), C->GetActorLocation()) < 1200.f * C->Tu().MeleeMagnetRange / URJTuning::Get().MeleeMagnetRange) { Note(FString::Printf(TEXT("press punch at %.0f cm/s"), C->GetVelocity().Size2D())); Next(3); }
				if (StepT > 8.f) Next(3);
				return true;
			}
			const int32 S0 = bRun ? 3 : 2;
			if (Step == S0)
			{
				// three taps 0.6 s apart (a press after each hit; one early press is buffered)
				if (Sub < 3 && StepT >= Sub * 0.6f) { I.bMeleeEdge = true; Mark(FString::Printf(TEXT("k_tap_%d"), Sub + 1)); ++Sub; }
				if (StepT > 4.f)
				{
					Note(FString::Printf(TEXT("%s done: dummy hp %.0f mode %d crash_phase %d, player hits %d"), *Scenario, D ? D->Combat->HP : -1.f,
						D ? int32(D->GetMode()) : -1, D ? D->GetCrashPhase() : -1, C->Combat->Hits));
					Next(9);
				}
			}
			return true;
		}
		if (Scenario == TEXT("blaster_static") || Scenario == TEXT("blaster_running_strafe"))
		{
			// fire held at the dummy's centre (bot aim hook: the combat component's AIAimDir), overheat at the 12th shot
			if (D) C->Combat->AIAimPoint = D->GetActorLocation() + FVector(0.f, 0.f, 150.f);
			I.Fire = StepT < 5.f ? 1.f : 0.f;
			if (bRun) { I.Move.X = FMath::Sin(StepT * 1.2f); I.Move.Y = 0.6f; }
			if (StepT > 7.f) { Note(FString::Printf(TEXT("%s done: shots %d hits %d heat %.0f dummy hp %.0f dead %d"), *Scenario, C->Combat->Shots, C->Combat->Hits, C->Combat->Heat, D ? D->Combat->HP : -1.f, D && D->IsDead() ? 1 : 0)); Next(9); }
			return true;
		}
		if (Scenario == TEXT("aim_mode_walk"))
		{
			I.bAim = StepT < 5.f; I.Move.Y = 1.f;
			if (StepT > 6.f) Next(9);
			return true;
		}
		return true;
	}

	// ---------------------------------------------------------------- J6 jet guns
	if (Scenario == TEXT("jet_guns_target") || Scenario == TEXT("jet_guns_overheat"))
	{
		const bool bTarget = Scenario == TEXT("jet_guns_target");
		const FVector P0(-300000.f, -250000.f, 20000.f);
		if (Step == 0)
		{
			C->TestPlaceJet(P0, 0.f, 15000.f, 0.f);
			if (bTarget) Dummy = SpawnDummyEnemy(GetWorld(), P0 + FVector(60000.f, 0.f, 0.f), 0.f, true, 10000.f);
			Next(1);
			return true;
		}
		ARJCharacter* D = Dummy.Get();
		if (Step == 1)
		{
			if (bTarget && D && !D->IsDead()) C->SetAimTarget(D->GetActorLocation());
			I.Fire = (StepT > 1.f && StepT < (bTarget ? 6.f : 10.f)) ? 1.f : 0.f;
			if (StepT > 12.f) { Note(FString::Printf(TEXT("%s done: rounds %d hits %d target dead %d"), *Scenario, C->Combat->Shots, C->Combat->Hits, D && D->IsDead() ? 1 : 0)); Next(9); }
		}
		return true;
	}

	// ---------------------------------------------------------------- J7 player death -> respawn
	if (Scenario == TEXT("player_death_respawn"))
	{
		if (Step == 0)
		{
			C->TestPlaceRobot(Street, 0.f, 0.f);
			Dummy = SpawnDummyEnemy(GetWorld(), Street + FVector(70000.f, 0.f, 0.f), 180.f, false, 0.f);
			Next(1);
			return true;
		}
		if (Step == 1 && StepT > 3.f)
		{
			Note(FString::Printf(TEXT("kill the player (hp %.0f)"), C->Combat->HP));
			C->Combat->ApplyDamage(10000.f, Dummy.Get(), FVector(1.f, 0.f, 0.f));
			Next(2);
		}
		if (Step == 2 && StepT > 0.1f && M != ERJMode::Dead && C->ModeTime > 0.f) { Note(FString::Printf(TEXT("respawned at %s hp %.0f after %.2f s"), *C->GetActorLocation().ToCompactString(), C->Combat->HP, StepT)); Next(3); }
		if (Step == 3 && StepT > 1.f)
		{
			// invulnerable right after the respawn
			const float Hp0 = C->Combat->HP;
			C->Combat->ApplyDamage(50.f, Dummy.Get(), FVector(1.f, 0.f, 0.f));
			Note(FString::Printf(TEXT("hit 1 s after the respawn: hp %.0f -> %.0f"), Hp0, C->Combat->HP));
			Next(9);
		}
		return true;
	}
	// ---------------------------------------------------------------- J7 enemies (the scenario makes its own director)
	if (Scenario.StartsWith(TEXT("enemy_")))
	{
		auto Dir = [this]() -> ARJEnemyDirector*
		{
			if (!Director)
			{
				FActorSpawnParameters P; P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
				Director = GetWorld()->SpawnActor<ARJEnemyDirector>(ARJEnemyDirector::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, P);
				Director->Setup(0, true);
				Director->Activate();
			}
			return Director;
		};
		auto Ctl = [](ARJEnemy* E) { return E ? Cast<ARJEnemyController>(E->GetController()) : nullptr; };
		ARJEnemy* E0 = Director && Director->Enemies.Num() > 0 ? Director->Enemies[0].Get() : nullptr;
		if (CombatT - StreetLogT > 1.f && Director)
		{
			StreetLogT = CombatT;
			FString S;
			for (const TObjectPtr<ARJEnemy>& E : Director->Enemies)
				if (E) { const ARJEnemyController* EC = Ctl(E); S += FString::Printf(TEXT(" [%d st%d m%d hp%.0f d%.0fm v%.0f agl%.0f in(%.1f,%.1f) f%.0f]"), E->EnemyIndex, EC ? int32(EC->State) : -1, int32(E->GetMode()),
					E->Combat->HP, FVector::Dist(E->GetActorLocation(), C->GetActorLocation()) / 100.f, E->GetSpeed() / 100.f, E->AGL() / 100.f,
					E->GetInput().Move.X, E->GetInput().Move.Y, E->GetInput().Fire); }
			Note(FString::Printf(TEXT("enemies: player m%d hp%.0f shooters %d%s"), int32(M), C->Combat->HP, Director->ShootersNow(), *S));
		}
		if (Scenario == TEXT("enemy_jet_duel"))
		{
			const FVector P0(-300000.f, -250000.f, 30000.f);
			if (Step == 0)
			{
				C->TestPlaceJet(P0, 0.f, 15000.f, 0.f);
				ARJEnemy* E = Dir()->SpawnOne(0, P0 + FVector(150000.f, 20000.f, 2000.f), 180.f, true, 12000.f);
				if (ARJEnemyController* EC = Ctl(E)) { EC->Home = P0; EC->SetState(ERJEnemyState::JetEngage); }
				Next(1);
				return true;
			}
			// the player bot pursues and fires when the enemy is within 3 deg and 1 km
			if (E0 && !E0->IsDead() && !E0->bParked)
			{
				const FVector To = E0->GetActorLocation() + E0->GetVelocity() * 0.3f - C->GetActorLocation();
				C->SetAimTarget(C->GetActorLocation() + To);
				const float Off = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(To.GetSafeNormal(), C->GetJetAttitude().GetForwardVector()), -1.f, 1.f)));
				I.Fire = (Off < 4.f && To.Size() < 100000.f) ? 1.f : 0.f;
				I.Brake = To.Size() < 25000.f ? 1.f : 0.f;
			}
			else { C->SetAimTarget(C->GetActorLocation() + FVector(100000.f, 0.f, (30000.f - C->GetActorLocation().Z) * 0.5f)); }
			if (StepT > 45.f && Step == 1) { Note(FString::Printf(TEXT("enemy_jet_duel done: player hp %.0f kills %d hits %d"), C->Combat->HP, C->Combat->Kills, C->Combat->Hits)); Next(9); }
			return true;
		}
		if (Scenario == TEXT("enemy_ground_assault"))
		{
			if (Step == 0)
			{
				C->TestPlaceRobot(Street, 0.f, 0.f);
				GaFightT = -1.f;
				ARJEnemy* E = Dir()->SpawnOne(0, Street + FVector(-250000.f, 0.f, 25000.f), 0.f, true, 9000.f);
				if (ARJEnemyController* EC = Ctl(E)) EC->Home = Street;
				Next(1);
				return true;
			}
			// the player stands, then walks a little (a ground target)
			if (StepT > 20.f && StepT < 24.f) I.Move.Y = 0.4f;
			// P46-repair (critic_combat: "it is the player who stands idle, never shooting, while unseen attackers hit him"): once
			// the attacker is on foot within 250 m the player turns the view onto it, aims and fires bursts (1 s on, 1.4 s off)
			if (E0 && !E0->IsDead() && E0->GetMode() == ERJMode::Robot && C->GetMode() == ERJMode::Robot
				&& FVector::Dist(E0->GetActorLocation(), C->GetActorLocation()) < 25000.f)
			{
				const FVector From = C->P46CamLoc.IsNearlyZero() ? C->GetActorLocation() : C->P46CamLoc;
				const FRotator Want = (E0->GetActorLocation() + FVector(0.f, 0.f, 120.f) - From).Rotation();
				const FRotator Cur = C->GetBotCamRot();
				const float Mx = 120.f * Dt;
				C->SetBotCamRot(Cur.Yaw + FMath::Clamp(FRotator::NormalizeAxis(Want.Yaw - Cur.Yaw), -Mx, Mx), Cur.Pitch + FMath::Clamp(FRotator::NormalizeAxis(Want.Pitch - Cur.Pitch), -Mx, Mx));
				if (GaFightT < 0.f) { GaFightT = 0.f; Note(TEXT("enemy_ground_assault: the player fights back (aim + fire)")); }
				GaFightT += Dt;
				I.bAim = GaFightT > 0.4f;
				I.Fire = (GaFightT > 1.2f && FMath::Fmod(GaFightT - 1.2f, 2.4f) < 1.f) ? 1.f : 0.f;
			}
			if (StepT > 88.f && Step == 1) { Note(FString::Printf(TEXT("enemy_ground_assault done: player hp %.0f, enemy mode %d"), C->Combat->HP, E0 ? int32(E0->GetMode()) : -1)); Next(9); }
			return true;
		}
		if (Scenario == TEXT("enemy_roofguard"))
		{
			if (Step == 0)
			{
				ARJEnemy* E = Dir()->SpawnOne(1, TowerRoof + FVector(1000.f, 0.f, 405.f), 180.f, false, 0.f);
				if (ARJEnemyController* EC = Ctl(E)) EC->SetState(ERJEnemyState::RoofGuard);
				C->TestPlaceJet(TowerRoof + FVector(-150000.f, 30000.f, 15000.f), 0.f, 9000.f, 0.f);
				Next(1);
				return true;
			}
			C->SetAimTarget(C->GetActorLocation() + FVector(100000.f, 0.f, 0.f));
			if (StepT > 25.f && Step == 1) { Note(FString::Printf(TEXT("enemy_roofguard done: player hp %.0f"), C->Combat->HP)); Next(9); }
			return true;
		}
		if (Scenario == TEXT("enemy_stuck_escape"))
		{
			// the enemy robot pressed against the street wall with the player behind it: stuck -> run, fold, fly within 4 s
			const FVector Wall = StreetStart + FVector(0.f, 20000.f, 0.f);
			if (Step == 0)
			{
				// the blocked-dash wall is a thin slab across X (x +-2 m, y +-30 m, 30 m tall): the enemy on its -X side facing it,
				// the player on the +X side
				C->TestPlaceRobot(Wall + FVector(3000.f, 0.f, 405.f), 180.f, 0.f);
				ARJEnemy* E = Dir()->SpawnOne(2, Wall + FVector(-600.f, 0.f, 405.f), 0.f, false, 0.f);
				if (ARJEnemyController* EC = Ctl(E)) EC->SetState(ERJEnemyState::RobotFight);
				Next(1);
				return true;
			}
			if (E0 && Sub == 0)
			{
				const ARJEnemyController* EC = Ctl(E0);
				if (EC && EC->State == ERJEnemyState::RobotToJet) { CombatP0.X = StepT; Sub = 1; Note(TEXT("enemy stuck -> RobotToJet")); }
			}
			if (E0 && Sub == 1 && E0->GetMode() == ERJMode::Jet) { Note(FString::Printf(TEXT("enemy in the jet %.2f s after the stuck decision"), StepT - CombatP0.X)); Sub = 2; }
			if (StepT > 20.f && Step == 1) Next(9);
			return true;
		}
		if (Scenario == TEXT("enemy_full_4"))
		{
			if (Step == 0)
			{
				C->TestPlaceJet(FVector(-300000.f, -250000.f, 30000.f), 0.f, 12000.f, 0.f);
				ARJEnemyDirector* D = Dir();
				for (int32 k = 0; k < 4; ++k)
				{
					const bool bJet = k < 2;
					const FVector L = bJet ? FVector(-300000.f + 200000.f * (k ? 1.f : -0.5f), -250000.f + 150000.f, 35000.f) : TowerRoof + FVector(k == 2 ? 2000.f : 4500.f, 0.f, 405.f);
					D->SpawnOne(bJet ? 0 : 1, L, 180.f, bJet, 9000.f);
				}
				Next(1);
				return true;
			}
			// the player circles wide around the area at 300 m and fires at whatever is ahead
			const float A = StepT * 0.08f;
			const FVector Goal = FVector(-200000.f, -150000.f, 30000.f) + FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * 200000.f;
			C->SetAimTarget(Goal);
			I.Fire = FMath::Fmod(StepT, 3.f) < 1.f ? 1.f : 0.f;
			if (StepT > 88.f && Step == 1) { Note(FString::Printf(TEXT("enemy_full_4 done: player hp %.0f kills %d deaths seen"), C->Combat->HP, C->Combat->Kills)); Next(9); }
			return true;
		}
		return true;
	}
	return true;
}

// =====================================================================================================================
// P46-cam (p46_cam_ai): scenarios that aim THROUGH THE CAMERA like a player (the view turns onto the target, the reticle at
// the screen centre picks the aim point; no AIAimPoint), and first_minutes = the real game as JC starts it.
// =====================================================================================================================
namespace RJP46
{
	/** turn the view (CamRot) toward a world point from this frame's camera, at most RateDeg/s (a mouse / right stick) */
	static void CamToward(ARJCharacter* C, const FVector& Target, float Dt, float RateDeg = 160.f, float PitchOff = 0.f)
	{
		const FVector From = C->P46CamLoc.IsNearlyZero() ? C->GetActorLocation() : C->P46CamLoc;
		const FRotator Want = (Target - From).Rotation();
		const FRotator Cur = C->GetBotCamRot();
		const float Mx = RateDeg * Dt;
		C->SetBotCamRot(Cur.Yaw + FMath::Clamp(FRotator::NormalizeAxis(Want.Yaw - Cur.Yaw), -Mx, Mx),
			Cur.Pitch + FMath::Clamp(FRotator::NormalizeAxis(Want.Pitch + PitchOff - Cur.Pitch), -Mx, Mx));
	}
	/** turn the view's yaw toward a heading (pitch toward PitchDeg) at RateDeg/s */
	static void CamYawTo(ARJCharacter* C, float Yaw, float PitchDeg, float Dt, float RateDeg = 160.f)
	{
		const FRotator Cur = C->GetBotCamRot();
		const float Mx = RateDeg * Dt;
		C->SetBotCamRot(Cur.Yaw + FMath::Clamp(FRotator::NormalizeAxis(Yaw - Cur.Yaw), -Mx, Mx), Cur.Pitch + FMath::Clamp(PitchDeg - Cur.Pitch, -Mx, Mx));
	}
	/** the stick that moves toward a world heading through the live camera yaw (Move.X = right, Move.Y = forward) */
	static FVector2D StickToward(const ARJCharacter* C, float WorldYaw, float Mag)
	{
		const float A = FMath::DegreesToRadians(FRotator::NormalizeAxis(WorldYaw - C->InputYaw()));   // P46-repair: the stick's frame
		return FVector2D(FMath::Sin(A), FMath::Cos(A)) * Mag;
	}
	/** a jet bot turns like a person would: the aim no more than MaxOff deg off the flight path (mouse flight banks past 90 deg
	 *  for a target far off the nose: rule 18) */
	static float GentleYaw(const ARJCharacter* C, float Yaw, float MaxOff = 30.f)
	{
		const float H = C->GetVelocity().Size2D() > 500.f ? C->GetVelocity().Rotation().Yaw : C->GetJetAttitude().Rotator().Yaw;
		return H + FMath::Clamp(FRotator::NormalizeAxis(Yaw - H), -MaxOff, MaxOff);
	}
	static FVector GentleDir(const ARJCharacter* C, const FVector& Want, float MaxOff = 30.f)
	{
		const FVector Vd = C->GetVelocity().GetSafeNormal(UE_SMALL_NUMBER, C->GetJetAttitude().GetForwardVector());
		const FVector W = Want.GetSafeNormal(UE_SMALL_NUMBER, Vd);
		const float Ang = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Vd, W), -1.f, 1.f)));
		if (Ang <= MaxOff) return W;
		return FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(Vd, W), MaxOff / Ang).RotateVector(Vd);
	}
	static FVector Chest(const ARJCharacter* E) { return E->GetActorLocation() + FVector(0.f, 0.f, 120.f); }
	// first_minutes state
	static TWeakObjectPtr<ARJCharacter> GTarget;   // the roof enemy (shot, punched)
	static TWeakObjectPtr<ARJCharacter> GJetTgt;   // the enemy jet the player guns
	static FVector GBase = FVector::ZeroVector, GLine0 = FVector::ZeroVector, GPress = FVector::ZeroVector;
	static float GYaw0 = 90.f, GLineYaw = 30.f, GBoomT = -1.f, GPhaseT0 = 0.f;
	static int32 GJoin = 0;
	static bool bFmFired = false;   // P46-repair: the first jet-gun burst logged
}

bool ARJGameMode::RunBotP46Cam(ARJCharacter* C, float Dt, FRJInput& I)
{
	using namespace RJP46;
	if (Scenario != TEXT("blaster_aim") && Scenario != TEXT("blaster_hip") && Scenario != TEXT("first_minutes")) return false;
	auto Next = [this](int32 S) { Step = S; StepT = 0.f; };
	auto Mark = [C](const FString& Tok) { C->LastEventNames += Tok + TEXT(" "); };
	const ERJMode M = C->GetMode();
	const URJTuning& Tu = URJTuning::Get();
	const FVector Street = StreetStart + FVector(0.f, -20000.f, 405.f);

	// ------------------------------------------------ blaster_aim: RMB aim, the view turns onto a robot 40 m ahead / 15 m
	// right, fire 1.5 s, then aim-walk right firing bursts (the over-the-shoulder view, the arm into the screen)
	if (Scenario == TEXT("blaster_aim"))
	{
		if (Step == 0)
		{
			C->TestPlaceRobot(Street, 0.f, 0.f);
			C->SetBotCamRot(0.f, -19.f);
			Dummy = SpawnDummyEnemy(GetWorld(), Street + FVector(4000.f, 1500.f, 0.f), 200.f, false, 0.f);
			Next(1); return true;
		}
		ARJCharacter* D = Dummy.Get();
		if (Step == 1) { if (StepT > 1.f) Next(2); return true; }
		if (Step == 2)
		{
			I.bAim = StepT > 0.3f && StepT < 5.6f;
			if (D && !D->IsDead() && StepT > 0.3f) CamToward(C, Chest(D), Dt, 140.f);
			I.Fire = ((StepT > 1.3f && StepT < 2.8f) || (StepT > 4.0f && StepT < 4.6f) || (StepT > 5.0f && StepT < 5.4f)) ? 1.f : 0.f;
			if (StepT > 3.2f && StepT < 5.6f) I.Move = StickToward(C, C->GetBotCamRot().Yaw + 90.f, 0.6f);
			if (StepT > 0.3f && StepT < 0.32f) Mark(TEXT("k_aim_on"));
			if (StepT > 7.f) { Note(FString::Printf(TEXT("blaster_aim done: shots %d hits %d dummy hp %.0f dead %d"), C->Combat->Shots, C->Combat->Hits, D ? D->Combat->HP : -1.f, D && D->IsDead() ? 1 : 0)); Next(9); }
		}
		return true;
	}
	// ------------------------------------------------ blaster_hip: jog at a robot 60 m ahead firing from the hip (no aim), the
	// view on the target; stop firing at 2.6 s (the hip view eases back ~1 s later), keep jogging, stop
	if (Scenario == TEXT("blaster_hip"))
	{
		if (Step == 0)
		{
			C->TestPlaceRobot(Street, 0.f, 0.f);
			C->SetBotCamRot(0.f, -19.f);
			Dummy = SpawnDummyEnemy(GetWorld(), Street + FVector(7000.f, 2200.f, 0.f), 190.f, false, 0.f);
			Next(1); return true;
		}
		ARJCharacter* D = Dummy.Get();
		if (Step == 1) { if (StepT > 1.f) Next(2); return true; }
		if (Step == 2)
		{
			if (D && !D->IsDead() && StepT < 2.8f) CamToward(C, Chest(D), Dt, 120.f);   // the view on the target while firing, then held
			I.Fire = (StepT > 0.5f && StepT < 2.6f) ? 1.f : 0.f;
			if (StepT < 4.5f) I.Move = StickToward(C, 0.f, 0.4f);   // jog along +X (the target ahead-right), the view on the target
			if (StepT > 6.5f) { Note(FString::Printf(TEXT("blaster_hip done: shots %d hits %d dummy hp %.0f"), C->Combat->Shots, C->Combat->Hits, D ? D->Combat->HP : -1.f)); Next(9); }
		}
		return true;
	}

	// ------------------------------------------------ first_minutes (L_World, the tower roof, 4 enemies on, -rjseed): run, turn,
	// stop, aim + shoot the roof enemy, punch combo (knockdown), run off the roof edge, fold, gun an enemy jet, line up on the SE
	// plain, afterburner through Mach 1, unfold low at speed, roll chain, run. The player is -rjgod-like (HP floored at 1) so
	// the script always completes; HP / hits are logged.
	ARJCharacter* Tg = GTarget.Get();
	ARJEnemy* TgE = Cast<ARJEnemy>(Tg);
	const float Agl = C->AGL();
	if (Director && CombatT - StreetLogT > 1.f)
	{
		StreetLogT = CombatT;
		FString S;
		for (const TObjectPtr<ARJEnemy>& E : Director->Enemies)
			if (E) { const ARJEnemyController* EC = Cast<ARJEnemyController>(E->GetController()); S += FString::Printf(TEXT(" [%d st%d m%d hp%.0f d%.0fm v%.0f agl%.0f f%.0f]"), E->EnemyIndex, EC ? int32(EC->State) : -1, int32(E->GetMode()),
				E->Combat->HP, FVector::Dist(E->GetActorLocation(), C->GetActorLocation()) / 100.f, E->GetSpeed() / 100.f, E->AGL() / 100.f, E->GetInput().Fire); }
		Note(FString::Printf(TEXT("first_minutes step %d: player m%d hp%.0f at %s shooters %d%s"), Step, int32(M), C->Combat->HP, *C->GetActorLocation().ToCompactString(), Director->ShootersNow(), *S));
	}
	switch (Step)
	{
	case 0:
	{
		GBase = C->GetActorLocation(); GYaw0 = C->GetActorRotation().Yaw;
		C->Combat->bGod = true;
		C->SetBotCamRot(GYaw0, -19.f);
		const FVector F = FRotator(0.f, GYaw0, 0.f).Vector(), Rt = FRotator(0.f, GYaw0 + 90.f, 0.f).Vector();
		FActorSpawnParameters P; P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Director = GetWorld()->SpawnActor<ARJEnemyDirector>(ARJEnemyDirector::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, P);
		Director->Setup(0, true);
		Director->Activate();
		Director->bNoAutoRespawn = true;
		// 2 jets ~2 km out over the city, the roof enemy 36 m ahead / 18 m right on this roof, a ground robot 1.5 km ahead
		const FVector J0 = GBase + F * 180000.f - Rt * 120000.f + FVector(0.f, 0.f, 15000.f);
		const FVector J1 = GBase - F * 150000.f + Rt * 170000.f + FVector(0.f, 0.f, 20000.f);
		ARJEnemy* E0 = Director->SpawnOne(0, J0, (GBase - J0).Rotation().Yaw, true, 9000.f);
		ARJEnemy* E1 = Director->SpawnOne(0, J1, (GBase - J1).Rotation().Yaw, true, 9000.f);
		const FVector RoofE = GBase + F * 3600.f + Rt * 1800.f;
		ARJEnemy* E2 = Director->SpawnOne(1, RoofE, (GBase - RoofE).Rotation().Yaw, false, 0.f);
		FVector GE = GBase + F * 150000.f;
		const float Gz = GroundZ(FVector(GE.X, GE.Y, GBase.Z + 50000.f), 0.f, 200000.f);
		GE.Z = (Gz > -1e8f ? Gz : 0.f) + 405.f;
		ARJEnemy* E3 = Director->SpawnOne(1, GE, 0.f, false, 0.f);
		for (ARJEnemy* E : { E0, E1, E2, E3 })
			if (ARJEnemyController* EC = E ? Cast<ARJEnemyController>(E->GetController()) : nullptr) EC->Home = GBase;
		if (E2) { E2->bDummy = true; GTarget = E2; }   // a passive target until its get-up (then its AI fights)
		// the SE plain line (afterburner_unfold's): press point, heading, the join point 1.2 km before the run-in start
		GPress = FVector(590000.f, 120000.f, 0.f); GLineYaw = 30.f;
		const float Gp = GroundZ(FVector(GPress.X, GPress.Y, 300000.f), 0.f, 400000.f);
		GPress.Z = Gp > -1e8f ? Gp : 0.f;
		GLine0 = GPress - FRotator(0.f, GLineYaw, 0.f).Vector() * (AbuRunIn + 120000.f);
		GBoomT = -1.f; GJoin = 0; GJetTgt = nullptr; bFmFired = false;
		Note(FString::Printf(TEXT("first_minutes: roof %s yaw %.0f; enemies 4 (jets %s %s, roof %s, ground %s); line join %s press %s"), *GBase.ToCompactString(), GYaw0,
			*J0.ToCompactString(), *J1.ToCompactString(), *RoofE.ToCompactString(), *GE.ToCompactString(), *GLine0.ToCompactString(), *GPress.ToCompactString()));
		Mark(TEXT("k_fm_start"));
		Next(1);
		break;
	}
	case 1: if (StepT > 1.f) { Mark(TEXT("k_fm_run")); Next(2); } break;
	case 2:
		// run forward 0.9 s, turn left 1.0 s, release (stop)
		if (StepT < 0.9f) I.Move = StickToward(C, GYaw0, 1.f);
		else if (StepT < 1.9f) I.Move = StickToward(C, GYaw0 - 90.f, 1.f);
		if (StepT > 3.2f) { Mark(TEXT("k_fm_aim")); Note(FString::Printf(TEXT("first_minutes: stopped at %s, target %.0f m"), *C->GetActorLocation().ToCompactString(), Tg ? FVector::Dist2D(Tg->GetActorLocation(), C->GetActorLocation()) / 100.f : -1.f)); Next(3); }
		break;
	case 3:
		// aim (RMB): the view turns onto the roof enemy, fire 1 s, release
		// P46-repair (critic_combat "enemy robots stand still and take hits"): the roof enemy's AI is on from the aim (it shoots
		// back; the player is HP-floored)
		if (StepT <= Dt * 1.5f && TgE && TgE->bDummy) { TgE->bDummy = false; Note(TEXT("first_minutes: roof enemy AI on (fights back)")); }
		I.bAim = StepT < 2.6f;
		if (Tg && !Tg->IsDead()) CamToward(C, Chest(Tg), Dt, 150.f);
		// (a short burst: ~4 hits = 48 of its 120 HP, so the punch combo knocks it down instead of killing it)
		I.Fire = (StepT > 1.1f && StepT < 1.75f) ? 1.f : 0.f;
		if (StepT > 2.8f) { Mark(TEXT("k_fm_close")); Next(4); }
		break;
	case 4:
		// close in for the punches
		if (Tg && !Tg->IsDead())
		{
			CamToward(C, Chest(Tg), Dt, 120.f, -8.f);
			const FVector To = Tg->GetActorLocation() - C->GetActorLocation();
			I.Move = StickToward(C, To.Rotation().Yaw, To.Size2D() > 2500.f ? 1.f : 0.5f);
			if (To.Size2D() < 1100.f) { Mark(TEXT("k_fm_punch")); Next(5); }
		}
		else Next(5);
		if (StepT > 5.f) Next(5);
		break;
	case 5:
		// three taps 0.6 s apart; hold still through the knockdown, then the roof enemy's AI takes over
		if (Sub < 3 && StepT >= Sub * 0.6f) { I.bMeleeEdge = true; ++Sub; }
		if (StepT > 6.f && TgE && TgE->bDummy && !TgE->IsDead()) { TgE->bDummy = false; Note(TEXT("first_minutes: roof enemy AI on")); }
		if (StepT > 6.5f) { Sub = 0; Mark(TEXT("k_fm_edge")); Next(6); }
		break;
	case 6:
	{
		// run off the roof edge (the dive fold when the edge rule allows it, else the air fold off the edge)
		const float Yaw = GYaw0;
		CamYawTo(C, Yaw, -15.f, Dt, 150.f);
		I.Move = StickToward(C, Yaw, 1.f);
		if (M == ERJMode::Robot && C->GetVelocity().Size2D() > C->Tu().RunBandMin && C->WouldDive()) { I.bTransform = true; Note(TEXT("first_minutes: press dive fold at the edge")); Mark(TEXT("k_fm_fold")); Next(7); }
		else if (M == ERJMode::Fall && C->GetVelocity().Z < -520.f) { I.bTransform = true; Note(TEXT("first_minutes: press air fold off the edge")); Mark(TEXT("k_fm_fold")); Next(7); }
		if (StepT > 10.f) { I.bTransform = true; Next(7); }
		break;
	}
	case 7:
		if (M == ERJMode::Jet) SteerAim(C, I, 12.f, GentleYaw(C, GYaw0));
		if (M == ERJMode::Jet && StepT > 2.5f) { Mark(TEXT("k_fm_guns")); Next(8); }
		if (StepT > 8.f) Next(8);
		break;
	case 8:
	{
		// guns on the nearest enemy jet: lead pursuit, fire within 4 deg / 1 km, never below 200 m over the ground; up to 16 s
		if (StepT <= Dt * 1.5f) CombatP0.X = float(C->Combat->Kills);   // kills before the dogfight (the roof enemy may be one)
		ARJCharacter* J = GJetTgt.Get();
		if (!J || J->IsDead() || J->GetMode() != ERJMode::Jet)
		{
			J = nullptr; float Best = 1e12f;
			for (const TObjectPtr<ARJEnemy>& E : Director->Enemies)
				if (E && !E->IsDead() && !E->bParked && E->GetMode() == ERJMode::Jet) { const float D = FVector::DistSquared(E->GetActorLocation(), C->GetActorLocation()); if (D < Best) { Best = D; J = E; } }
			GJetTgt = J;
		}
		const FVector Me = C->GetActorLocation();
		const float Gz = GroundZ(Me, 0.f, 300000.f);
		if (J)
		{
			// P46-repair (critic_combat: in v9 take F the player jet never fired, and the chase climbed near-vertically at 125-210
			// km/h with only sky in view): the aim on the target, the chase held within -20..+30 deg of the
			// horizon (a player keeps the horizon in view; the jet keeps its speed), the throttle above cruise, and fire whenever
			// the target is within 10 deg of the nose inside 1.2 km (a player fires as the box nears the reticle)
			const float Dist = FVector::Dist(J->GetActorLocation(), Me);
			// (the guns are hitscan: the aim point is the target itself; the tracers only show the stream)
			const FVector To = J->GetActorLocation() - Me;
			FVector AimD = To.GetSafeNormal();
			const float El = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(AimD.Z, -1.f, 1.f)));
			const float ElC = FMath::Clamp(El, -20.f, 30.f);
			if (ElC != El) { const FVector H = FVector(AimD.X, AimD.Y, 0.f).GetSafeNormal(UE_SMALL_NUMBER, C->GetJetAttitude().GetForwardVector()); AimD = (H * FMath::Cos(FMath::DegreesToRadians(ElC)) + FVector::UpVector * FMath::Sin(FMath::DegreesToRadians(ElC))).GetSafeNormal(); }
			if (Me.Z + AimD.Z * 50000.f < (Gz > -1e8f ? Gz : 0.f) + 20000.f) AimD = FVector(AimD.X, AimD.Y, FMath::Max(AimD.Z, 0.05f)).GetSafeNormal();
			C->SetAimTarget(Me + GentleDir(C, AimD, 35.f) * 100000.f);
			const float Off = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(To.GetSafeNormal(), C->GetJetAttitude().GetForwardVector()), -1.f, 1.f)));
			I.Fire = (Off < 10.f && Dist < 120000.f) ? 1.f : 0.f;
			I.Brake = Dist < 20000.f && FVector::DotProduct(J->GetActorLocation() - Me, C->GetVelocity()) > 0.f ? 1.f : 0.f;
			I.Boost = Dist > 150000.f ? 1.f : 0.45f;
			if (I.Fire > 0.f && !bFmFired) { bFmFired = true; Note(FString::Printf(TEXT("first_minutes: jet guns open at %.0f m, %.1f deg off"), Dist / 100.f, Off)); }
		}
		else SteerAim(C, I, 5.f, GentleYaw(C, (GLine0 - Me).Rotation().Yaw));
		if ((StepT > 4.f && !J) || StepT > 16.f || (float(C->Combat->Kills) > CombatP0.X && StepT > 1.f))
		{
			Note(FString::Printf(TEXT("first_minutes: guns done after %.1f s, kills %d, hits %d"), StepT, C->Combat->Kills, C->Combat->Hits));
			Mark(TEXT("k_fm_transit")); GJoin = 0; Next(9);
		}
		break;
	}
	case 9:
	{
		// fly to the SE plain's line (1.2 km before the run-in start), >= 200 m over the ground, then onto the line
		const FVector Me = C->GetActorLocation();
		const FVector Dir = FRotator(0.f, GLineYaw, 0.f).Vector();
		const FVector Rt = FVector::CrossProduct(FVector::UpVector, Dir);
		const float Along = FVector::DotProduct(Me - GPress, Dir), Lat = FVector::DotProduct(Me - GPress, Rt);
		const float Gz = GroundZ(Me, 0.f, 300000.f);
		const float G = Gz > -1e8f ? Gz : 0.f;
		FVector Goal;
		if (GJoin == 0)
		{
			Goal = GLine0;
			if (FVector::Dist2D(Me, GLine0) < 60000.f) GJoin = 1;
		}
		if (GJoin == 1) Goal = GPress + Dir * (Along + 90000.f) - Rt * 0.f;
		const float WantAgl = GJoin == 0 ? 25000.f : FMath::GetMappedRangeValueClamped(FVector2f(-AbuRunIn - 60000.f, -AbuRunIn), FVector2f(20000.f, 12000.f), Along);
		const float Spd = FMath::Max(C->GetVelocity().Size2D(), 1000.f);
		const float Pitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(G + WantAgl - Me.Z, Spd * 1.5f)), -12.f, 12.f);
		float Yaw = (Goal - Me).Rotation().Yaw;
		if (GJoin == 1) Yaw = GLineYaw - FMath::RadiansToDegrees(FMath::Atan2(Lat, 90000.f));
		SteerAim(C, I, Pitch, GentleYaw(C, Yaw));
		I.Brake = Spd > 18000.f ? 1.f : 0.f;
		I.Boost = (GJoin == 0 && Spd < 15000.f) ? 1.f : 0.f;   // the transit at speed (the run-in itself starts from cruise)
		const float HeadErr = FMath::Abs(FRotator::NormalizeAxis(C->GetVelocity().Rotation().Yaw - GLineYaw));
		if (GJoin == 1 && FMath::Abs(Lat) < 6000.f && HeadErr < 6.f && Along > -AbuRunIn - 40000.f)
		{
			Note(FString::Printf(TEXT("first_minutes: on the line %.0f m before the press point, lateral %.0f cm, %.0f m/s"), -Along / 100.f, Lat, Spd / 100.f));
			Mark(TEXT("k_fm_ab")); Next(10);
		}
		if (StepT > 45.f) { Note(TEXT("first_minutes: no line within 45 s")); Next(10); }
		break;
	}
	case 10: case 11: case 12:
	{
		// afterburner_unfold's run (P41): cruise 1.5 s, afterburner to Mach 1 (+0.3 s), ease off, low and level, press at the point
		if (M != ERJMode::Jet) { Next(13); break; }
		const FVector Dir = FRotator(0.f, GLineYaw, 0.f).Vector();
		const FVector Right = FVector::CrossProduct(FVector::UpVector, Dir);
		const FVector P = C->GetActorLocation();
		const float Along = FVector::DotProduct(P - GPress, Dir);
		const float Lat = FVector::DotProduct(P - GPress, Right);
		const float Spd = FMath::Max(C->GetVelocity().Size2D(), 1000.f);
		const float V = C->GetVelocity().Size();
		const float YawCmd = GLineYaw - FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(0.5f * Lat / Spd, -0.1f, 0.1f)));
		const float Rem = -Along;
		const float WantAgl = FMath::GetMappedRangeValueClamped(FVector2f(80000.f, 200000.f), FVector2f(1500.f, 12000.f), Rem);
		float GAhead = GPress.Z;
		for (float Ts : { 0.f, 0.5f, 1.f, 1.5f, 2.f })
		{
			const FVector A = P + Dir * Spd * Ts;
			GAhead = FMath::Max(GAhead, GroundZ(FVector(A.X, A.Y, P.Z), 300000.f, 400000.f));
		}
		const float Pitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(GAhead + WantAgl - P.Z, Spd * 1.2f)), -10.f, 8.f);
		SteerAim(C, I, Pitch, YawCmd);
		if (C->LastEventNames.Contains(TEXT("sonic_boom")) && GBoomT < 0.f) { GBoomT = T; Note(FString::Printf(TEXT("first_minutes: Mach 1 at %.0f m before the press point"), Rem / 100.f)); }
		if (Step == 10) { if (StepT > 1.5f) Next(11); }
		else if (Step == 11)
		{
			I.Boost = 1.f;
			if ((GBoomT > 0.f && T - GBoomT > 0.3f) || StepT > 20.f) { Note(FString::Printf(TEXT("first_minutes: ease off at %.0f cm/s, %.0f m before the press point"), V, Rem / 100.f)); Next(12); }
		}
		else
		{
			const bool bLowLevel = Agl < 2500.f && C->GetVelocity().Z > -300.f && FMath::Abs(Lat) < 2000.f;
			if (Along >= 0.f && ((V <= 20500.f && bLowLevel) || Along > 40000.f))
			{
				I.bTransform = true;
				Note(FString::Printf(TEXT("first_minutes: press unfold at %.0f cm/s, agl %.0f cm, %.0f m past the press point"), V, Agl, Along / 100.f));
				Mark(TEXT("k_fm_unfold")); Next(13);
			}
			if (StepT > 30.f) { Note(TEXT("first_minutes: no press within 30 s")); Next(13); }
		}
		break;
	}
	case 13:
		if (M == ERJMode::Land || M == ERJMode::Robot) { I.Move.Y = 1.f; CamYawTo(C, GLineYaw, -19.f, Dt, 60.f); }
		if ((M == ERJMode::Robot && C->ModeTime > 4.f) || StepT > 25.f)
		{
			Note(FString::Printf(TEXT("first_minutes done: land=%d rolls=%d hp %.0f shots %d hits %d kills %d"), int32(C->GetLandKind()), C->GetRollCount(), C->Combat->HP, C->Combat->Shots, C->Combat->Hits, C->Combat->Kills));
			Mark(TEXT("k_fm_done")); Next(14);
		}
		break;
	default: break;
	}
	return true;
}
