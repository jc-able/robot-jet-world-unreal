#include "RJFxComponent.h"
#include "RJGameConfig.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Components/DecalComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

UNiagaraComponent* URJFxComponent::Spawn(UNiagaraSystem* Sys, const FVector& Loc, const FRotator& Rot, const TMap<FName, float>& Params, float CompScale)
{
	if (!Sys || !GetWorld()) return nullptr;
	UNiagaraComponent* C = UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), Sys, Loc, Rot, FVector(CompScale), true, true, ENCPoolMethod::AutoRelease);
	if (C) for (const auto& P : Params) C->SetVariableFloat(P.Key, P.Value);
	++SpawnCount;
	SpawnedThisFrame += Sys->GetName() + TEXT(" ");
	return C;
}

bool URJFxComponent::UseFxRng()
{
	// lambo_phase0b: bot runs (-rjbot= / -rjseed=) draw from FxRng, seeded once per owner (rjseed, else a fixed seed); normal play: FMath
	if (FxRngMode < 0)
	{
		const TCHAR* Cmd = FCommandLine::Get();
		int32 Seed = 0;
		FString Bot;
		FxRngMode = 0;
		if (FParse::Value(Cmd, TEXT("rjseed="), Seed)) FxRngMode = 1;
		else if (FParse::Value(Cmd, TEXT("rjbot="), Bot)) { Seed = 4646; FxRngMode = 1; }   // lambo_phase1b: an empty -rjbot= too, as RollRng
		if (FxRngMode == 1) FxRng.Initialize(int32(HashCombine(uint32(Seed), GetTypeHash(GetOwner() ? GetOwner()->GetName() : GetName()))));
	}
	return FxRngMode == 1;
}

void URJFxComponent::Init(URJGameConfig* InCfg)
{
	Cfg = InCfg;
	FootGrass = Cfg ? Cfg->FootGrass.Get() : nullptr;
	if (!FootGrass) FootGrass = LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/RobotJet/FX/NS_FootGrass.NS_FootGrass"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	VaporCone = Cfg ? Cfg->VaporCone.Get() : nullptr;
	if (!VaporCone) VaporCone = LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/RobotJet/FX/NS_VaporCone.NS_VaporCone"), nullptr, LOAD_NoWarn | LOAD_Quiet);
}

void URJFxComponent::Step(const FVector& Loc, ERJSurface Surf, float Scale, float Yaw)
{
	if (!Cfg) return;
	// m2 brief 8: by physical material. Soft (grass / dirt) = a light grass-bit puff, never the brown dust cloud.
	// m3 brief 5: yaw = travel (the systems kick their dust / chips back along -X); NS_SnowPuff has no Scale input: the
	// component is scaled instead
	const FRotator R(0.f, Yaw, 0.f);
	switch (Surf)
	{
	case ERJSurface::Snow: Spawn(Cfg->SnowPuff, Loc, R, { { TEXT("Scale"), Scale } }, FMath::Clamp(Scale, 0.5f, 2.f)); break;
	case ERJSurface::Water: Spawn(Cfg->Splash, Loc, R, { { TEXT("Scale"), Scale * 0.6f } }); break;
	case ERJSurface::Soft:
		if (FootGrass) Spawn(FootGrass, Loc, R, { { TEXT("Scale"), Scale } });
		else Spawn(Cfg->FootDust, Loc, R, { { TEXT("Scale"), Scale * 0.35f } });
		break;
	default: Spawn(Cfg->FootDust, Loc, R, { { TEXT("Scale"), Scale } }); break;
	}
}

void URJFxComponent::Land(const FVector& Loc, ERJSurface Surf, float Scale, bool bHeavy, float Yaw)
{
	if (!Cfg) return;
	const FRotator R(0.f, Yaw, 0.f);
	if (Surf == ERJSurface::Water)
	{
		Spawn(Cfg->Splash, Loc, R, { { TEXT("Scale"), Scale } });
		Spawn(Cfg->Wake, Loc, R, { { TEXT("Scale"), Scale } });
		return;
	}
	// snow: the puff scaled by the landing (component scale; it has no Scale input)
	if (Surf == ERJSurface::Snow) Spawn(Cfg->SnowPuff, Loc, R, { { TEXT("Scale"), Scale * 1.5f } }, FMath::Clamp(Scale * 1.5f, 0.75f, 3.f));
	else if (Surf == ERJSurface::Soft)
	{
		if (FootGrass) Spawn(FootGrass, Loc, R, { { TEXT("Scale"), Scale * 1.6f } });
		Spawn(Cfg->LandDust, Loc, R, { { TEXT("Scale"), Scale * 0.3f } });   // a light dusty puff
	}
	else Spawn(Cfg->LandDust, Loc, R, { { TEXT("Scale"), Scale } });
	if (bHeavy && Surf != ERJSurface::Snow)
	{
		Spawn(Cfg->Debris, Loc, R, { { TEXT("Scale"), Scale } });
		if (Cfg->CrackDecal && Surf == ERJSurface::Hard)
		{
			UGameplayStatics::SpawnDecalAtLocation(GetWorld(), Cfg->CrackDecal, FVector(300.f, 600.f * Scale, 600.f * Scale), Loc,
				FRotator(-90.f, UseFxRng() ? FxRng.FRandRange(0.f, 360.f) : FMath::FRandRange(0.f, 360.f), 0.f), 30.f);
		}
	}
}

void URJFxComponent::Sparks(const FVector& Loc, const FVector& Normal, float Rate, bool bScrape)
{
	if (!Cfg) return;
	Spawn(bScrape ? Cfg->ScrapeSparks.Get() : Cfg->Sparks.Get(), Loc, Normal.Rotation(), { { TEXT("Rate"), Rate } });
}

void URJFxComponent::PreWarm(const FVector& Loc)
{
	if (!Cfg) return;
	// m3 brief 3: the pre-warm burst stayed around the robot ~1-1.5 s after the fade (dust, debris chunks, a white puff).
	// Now: 500 m below the start (under the ground), at 1/100 scale, released after a few frames; the systems still
	// compile and request their PSOs.
	const FVector Hidden = Loc - FVector(0.f, 0.f, 50000.f);
	for (UNiagaraSystem* S : { FootGrass.Get(), Cfg->FootDust.Get(), Cfg->SnowPuff.Get(), Cfg->Splash.Get(), Cfg->Wake.Get(), Cfg->LandDust.Get(),
		Cfg->Debris.Get(), Cfg->Sparks.Get(), Cfg->ScrapeSparks.Get(), Cfg->JetWash.Get(), VaporCone.Get() })
	{
		if (UNiagaraComponent* C = Spawn(S, Hidden, FRotator::ZeroRotator, { { TEXT("Scale"), 0.05f }, { TEXT("Rate"), 0.05f }, { TEXT("Strength"), 0.05f }, { TEXT("Intensity"), 0.01f } }, 0.01f))
		{
			C->SetPaused(false);
			PreWarmComps.Add(C);
		}
	}
	SpawnedThisFrame.Reset();
}

void URJFxComponent::ReleasePreWarm()
{
	for (UNiagaraComponent* C : PreWarmComps) if (IsValid(C)) C->DeactivateImmediate();
	PreWarmComps.Reset();
}
