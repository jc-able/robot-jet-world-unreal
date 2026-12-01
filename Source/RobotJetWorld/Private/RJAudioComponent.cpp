#include "RJAudioComponent.h"
#include "RJAudioCues.h"
#include "Components/AudioComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/Pawn.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"

URJAudioComponent::URJAudioComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
}

// ------------------------------------------------------------------------------------------------ P48-audio: the cue log
namespace
{
	int32 GCueLogState = -1;   // -1 not decided yet, 0 off (no -rjlog=), 1 on
	FString GCueLogPath;
	FString GCueLog;
	double GCueLogLastFlush = 0.0;
}

void URJAudioComponent::FlushCueLog()
{
	if (GCueLogState != 1 || GCueLog.IsEmpty()) return;
	FFileHelper::SaveStringToFile(GCueLog, *GCueLogPath, FFileHelper::EEncodingOptions::AutoDetect, &IFileManager::Get(), FILEWRITE_Append);
	GCueLog.Reset();
}

bool URJAudioComponent::IsPlayerOwned() const
{
	const APawn* P = Cast<APawn>(GetOwner());
	return P && P->IsPlayerControlled();
}

void URJAudioComponent::LogCue(const TCHAR* Src, FName Key, float VolumeScale, float PitchF, const FVector& Loc)
{
	if (GCueLogState < 0)
	{
		FString L;
		GCueLogState = 0;
		if (FParse::Value(FCommandLine::Get(), TEXT("rjlog="), L) && !L.IsEmpty())
		{
			if (FPaths::IsRelative(L)) L = FPaths::ProjectSavedDir() / TEXT("RJTest") / L;   // as ARJGameMode::BeginPlay
			GCueLogPath = FPaths::GetPath(L) / FPaths::GetBaseFilename(L) + TEXT("_cues.csv");
			IFileManager::Get().MakeDirectory(*FPaths::GetPath(GCueLogPath), true);
			FFileHelper::SaveStringToFile(TEXT("t,owner,player,src,key,vol_db,pitch,x,y,z,dist_m\n"), *GCueLogPath);
			GCueLogState = 1;
		}
	}
	if (GCueLogState != 1) return;
	const UWorld* W = GetWorld();
	if (!W) return;
	FVector Lis = Loc;
	if (const APlayerCameraManager* PCM = UGameplayStatics::GetPlayerCameraManager(this, 0)) Lis = PCM->GetCameraLocation();
	const AActor* O = GetOwner();
	GCueLog += FString::Printf(TEXT("%.4f,%s,%d,%s,%s,%.1f,%.4f,%.0f,%.0f,%.0f,%.1f\n"), W->GetTimeSeconds(), O ? *O->GetName() : TEXT("-"),
		IsPlayerOwned() ? 1 : 0, Src, *Key.ToString(), 20.f * FMath::LogX(10.f, FMath::Max(VolumeScale, 1e-4f)), PitchF,
		Loc.X, Loc.Y, Loc.Z, FVector::Dist(Loc, Lis) / 100.f);
	if (GCueLog.Len() > 16 * 1024) FlushCueLog();
}

void URJAudioComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	FlushCueLog();
	Super::EndPlay(Reason);
}

// ------------------------------------------------------------------------------------------------ setup
static USoundAttenuation* MakeAtt(UObject* Outer, float InnerM)
{
	USoundAttenuation* A = NewObject<USoundAttenuation>(Outer);
	A->Attenuation.bAttenuate = true;
	A->Attenuation.bSpatialize = true;
	A->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
	A->Attenuation.AttenuationShapeExtents = FVector(InnerM * 100.f, 0.f, 0.f);
	A->Attenuation.FalloffDistance = 60000.f;
	A->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
	return A;
}

void URJAudioComponent::Init(URJAudioCues* InCues)
{
	Cues = InCues;
	const float RobotM = Cues ? Cues->AttenuationInnerRobotM : 25.f;
	const float JetM = Cues ? Cues->AttenuationInnerJetM : 25.f;
	AttRobot = (Cues && Cues->Attenuation) ? Cues->Attenuation.Get() : MakeAtt(this, RobotM);
	AttJet = (Cues && Cues->Attenuation) ? Cues->Attenuation.Get() : MakeAtt(this, JetM);
}

const TArray<FRJSoundLayer>* URJAudioComponent::Layers(FName Key) const
{
	if (!Cues) return nullptr;
	const FRJSoundLayers* L = Cues->Events.Find(Key);
	return L ? &L->Layers : nullptr;
}

USoundBase* URJAudioComponent::Pick(const FRJSoundLayer& L)
{
	if (L.Variants.Num() == 0) return L.Sound;
	int32& I = VariantIdx.FindOrAdd(&L);
	USoundBase* S = L.Variants[I % L.Variants.Num()];
	I = (I + 1) % L.Variants.Num();
	return S ? S : L.Sound.Get();
}

// P48-audio: rules.p44.blaster "pitch x U(0.97, 1.03)", rules.p48.bullet_hit_metal "x U(0.94, 1.06) per hit"; one factor per
// trigger for every layer (the shot and its echo stay one sound). Seeded per owner: -Deterministic runs repeat.
float URJAudioComponent::RandPitch(FName Key)
{
	if (!Cues) return 1.f;
	const float* S = Cues->PitchSpread.Find(Key);
	if (!S || *S <= 0.f) return 1.f;
	if (!bPitchSeeded)
	{
		PitchRng.Initialize(int32(GetTypeHash(GetOwner() ? GetOwner()->GetName() : GetName())));
		bPitchSeeded = true;
	}
	return 1.f + PitchRng.FRandRange(-*S, *S);
}

// P48-audio: rules.p48.blaster_fire.echo_duck: a new trigger of an echo-duck key fades the previous trigger's delayed voices
// (the echo) out over EchoDuckFade and drops its not yet started ones
void URJAudioComponent::BeginTrigger(FName Key)
{
	int32& N = TriggerNo.FindOrAdd(Key);
	++N;
	if (!Cues || !Cues->EchoDuckKeys.Contains(Key)) return;
	if (TArray<TWeakObjectPtr<UAudioComponent>>* V = TailVoices.Find(Key))
	{
		for (const TWeakObjectPtr<UAudioComponent>& C : *V)
			if (C.IsValid() && C->IsPlaying()) C->FadeOut(FMath::Max(Cues->EchoDuckFade, 0.005f), 0.f);
		V->Reset();
	}
	for (int32 i = Pending.Num() - 1; i >= 0; --i)
		if (Pending[i].Key == Key && Pending[i].Trigger < N) Pending.RemoveAtSwap(i);
}

UAudioComponent* URJAudioComponent::PlaySound(USoundBase* S, float GainDb, float Pitch, float VolumeScale, bool bJet, bool b2D)
{
	if (!S) return nullptr;
	const float Vol = FMath::Pow(10.f, GainDb / 20.f) * VolumeScale;
	if (b2D) return UGameplayStatics::SpawnSound2D(this, S, Vol, FMath::Max(Pitch, 0.1f));
	return UGameplayStatics::SpawnSoundAttached(S, this, NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset,
		false, Vol, FMath::Max(Pitch * (bJet ? JetPitchScale : 1.f), 0.1f), 0.f, bJet ? AttJet.Get() : AttRobot.Get());
}

void URJAudioComponent::PlayLayer(const FRJSoundLayer& L, float VolumeScale, bool bJet)
{
	PlaySound(Pick(L), L.GainDb, L.Pitch, VolumeScale, bJet);
}

void URJAudioComponent::PlayLayerIn(const FRJSoundLayer& L, float InSeconds, float VolumeScale)
{
	// Lambo finish (transforms): one layer on world time InSeconds from now (the car's clip-end events: their layers after the clip's
	// last key, which no clip clock crosses); never called on the jet's paths
	if (InSeconds <= 0.f) { PlayLayer(L, VolumeScale, false); return; }
	Pending.Add({ Now + InSeconds, Pick(L), L.GainDb, L.Pitch, VolumeScale, false, false, NAME_None, 0 });
}

void URJAudioComponent::PlayLayerVariant(const FRJSoundLayer& L, int32 K, float VolumeScale)
{
	USoundBase* S = L.Variants.Num() > 0 ? L.Variants[((K % L.Variants.Num()) + L.Variants.Num()) % L.Variants.Num()].Get() : nullptr;
	PlaySound(S ? S : L.Sound.Get(), L.GainDb, L.Pitch, VolumeScale, false);
}

void URJAudioComponent::NoteCueDb(FName Key, float VolumeScale)
{
	CueDbThisFrame += FString::Printf(TEXT("%s@%.1f "), *Key.ToString(), 20.f * FMath::LogX(10.f, FMath::Max(VolumeScale, 1e-4f)));
}

void URJAudioComponent::PlayCue2D(FName Key, float VolumeScale)
{
	PlayedThisFrame += Key.ToString() + TEXT(" ");
	NoteCueDb(Key, VolumeScale);
	const float P = RandPitch(Key);
	LogCue(TEXT("2d"), Key, VolumeScale, P, GetComponentLocation());
	const TArray<FRJSoundLayer>* L = Layers(Key);
	if (!L) return;
	BeginTrigger(Key);
	const int32 Tr = TriggerNo.FindRef(Key);
	for (const FRJSoundLayer& Layer : *L)
	{
		if (Layer.Delay <= 0.f) PlaySound(Pick(Layer), Layer.GainDb, Layer.Pitch * P, VolumeScale, false, true);
		else Pending.Add({ Now + Layer.Delay, Pick(Layer), Layer.GainDb, Layer.Pitch * P, VolumeScale, false, true, Key, Tr });
	}
}

void URJAudioComponent::Duck(float Db, float Hold, float Release)
{
	DuckDb = FMath::Min(Db, 0.f); DuckUntil = Now + FMath::Max(Hold, 0.f); DuckRelease = FMath::Max(Release, 0.01f);
}

float URJAudioComponent::DuckGain() const
{
	if (DuckUntil < 0.f || DuckDb >= 0.f) return 1.f;
	const float A = FMath::Clamp((Now - DuckUntil) / DuckRelease, 0.f, 1.f);   // 0 while holding, 1 when released
	return FMath::Pow(10.f, DuckDb * (1.f - A) / 20.f);
}

void URJAudioComponent::PlayCue(FName Key, float VolumeScale)
{
	PlayedThisFrame += Key.ToString() + TEXT(" ");
	NoteCueDb(Key, VolumeScale);
	const float P = RandPitch(Key);
	LogCue(TEXT("self"), Key, VolumeScale, P, GetComponentLocation());
	const TArray<FRJSoundLayer>* L = Layers(Key);
	if (!L) return;
	BeginTrigger(Key);
	const int32 Tr = TriggerNo.FindRef(Key);
	for (const FRJSoundLayer& Layer : *L)
	{
		if (Layer.Delay <= 0.f) PlaySound(Pick(Layer), Layer.GainDb, Layer.Pitch * P, VolumeScale, false);
		else Pending.Add({ Now + Layer.Delay, Pick(Layer), Layer.GainDb, Layer.Pitch * P, VolumeScale, false, false, Key, Tr });
	}
}

void URJAudioComponent::PlayCueIn(FName Key, float EventIn, float VolumeScale)
{
	PlayedThisFrame += Key.ToString() + TEXT(" ");
	NoteCueDb(Key, VolumeScale);
	const float P = RandPitch(Key);
	LogCue(TEXT("in"), Key, VolumeScale, P, GetComponentLocation());
	const TArray<FRJSoundLayer>* L = Layers(Key);
	if (!L) return;
	BeginTrigger(Key);
	const int32 Tr = TriggerNo.FindRef(Key);
	for (const FRJSoundLayer& Layer : *L)
	{
		const float At = EventIn + Layer.Delay;
		if (At <= 0.f) PlaySound(Pick(Layer), Layer.GainDb, Layer.Pitch * P, VolumeScale, true);
		else Pending.Add({ Now + At, Pick(Layer), Layer.GainDb, Layer.Pitch * P, VolumeScale, true, false, Key, Tr });
	}
}

void URJAudioComponent::PlayCueAt(FName Key, const FVector& Loc, float VolumeScale)
{
	PlayedThisFrame += Key.ToString() + TEXT(" ");
	NoteCueDb(Key, VolumeScale);
	const float P = RandPitch(Key);
	LogCue(TEXT("at"), Key, VolumeScale, P, Loc);
	const TArray<FRJSoundLayer>* Ls = Layers(Key);
	if (!Ls) return;
	for (const FRJSoundLayer& L : *Ls)
	{
		USoundBase* S = Pick(L);
		if (S) UGameplayStatics::PlaySoundAtLocation(this, S, Loc, FMath::Pow(10.f, L.GainDb / 20.f) * VolumeScale, FMath::Max(L.Pitch * P, 0.1f), 0.f, AttRobot.Get());
	}
}

void URJAudioComponent::SetLoop(FName Key, float Volume, float Pitch)
{
	LoopState.Add(Key, FVector2D(Volume, Pitch));   // P48-audio: the cue log (enemy loops)
	TObjectPtr<UAudioComponent>* Found = LoopComps.Find(Key);
	UAudioComponent* C = Found ? Found->Get() : nullptr;
	if (!C)
	{
		if (Volume <= 0.001f || !Cues) return;
		const FRJLoopCue* Cue = Cues->Loops.Find(Key);
		if (!Cue || !Cue->Sound) return;
		C = UGameplayStatics::SpawnSoundAttached(Cue->Sound, this, NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset,
			false, 0.f, 1.f, 0.f, AttJet.Get(), nullptr, false);
		if (!C) return;
		LoopComps.Add(Key, C);
	}
	const FRJLoopCue* Cue = Cues ? Cues->Loops.Find(Key) : nullptr;
	const float Base = Cue ? FMath::Pow(10.f, Cue->GainDb / 20.f) : 1.f;
	C->SetVolumeMultiplier(FMath::Max(Volume, 0.f) * Base * DuckGain());   // P41: the sonic boom ducks the beds
	C->SetPitchMultiplier(FMath::Clamp(Pitch, 0.2f, 4.f));
	if (!C->IsPlaying() && Volume > 0.001f) C->Play();
}

void URJAudioComponent::StopAllLoops()
{
	for (auto& P : LoopComps) if (P.Value) P.Value->Stop();
}

void URJAudioComponent::ParkAudio()
{
	// Lambo finish (A5, rule 41): a parked pawn plays nothing: loops stopped (their state forgotten: no loop row in the cue log after an
	// unpark until the pawn asks for it again), the delayed layers of its last cues dropped
	StopAllLoops();
	LoopState.Reset();
	Pending.Reset();
}

bool URJAudioComponent::HasKey(const URJAudioCues* C, FName Key)
{
	return C && C->Events.Find(Key) != nullptr;
}

void URJAudioComponent::PlayCueFrom(URJAudioCues* From, FName Key, float VolumeScale)
{
	// the other asset only for this trigger (its layers, its pitch spread, its echo-duck keys); the component's own asset back after
	if (!From || From == Cues) { PlayCue(Key, VolumeScale); return; }
	TObjectPtr<URJAudioCues> Own = Cues;
	Cues = From;
	PlayCue(Key, VolumeScale);
	Cues = Own;
}

void URJAudioComponent::TickComponent(float Dt, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(Dt, TickType, ThisTickFunction);
	Now += Dt;
	for (int32 i = Pending.Num() - 1; i >= 0; --i)
	{
		if (Pending[i].At <= Now)
		{
			const FPending P = Pending[i];
			Pending.RemoveAtSwap(i);
			UAudioComponent* C = PlaySound(P.Sound, P.GainDb, P.Pitch, P.Vol, P.bJet, P.b2D);
			// P48-audio: the echo voice of the newest trigger, faded by the next one (rules.p48.blaster_fire.echo_duck)
			if (C && Cues && !P.Key.IsNone() && Cues->EchoDuckKeys.Contains(P.Key) && P.Trigger == TriggerNo.FindRef(P.Key))
				TailVoices.FindOrAdd(P.Key).Add(C);
		}
	}
	// P48-audio: the cue log carries the enemies' loops (the player's loops are rebuilt from its CSV row), every 0.1 s
	if (GCueLogState == 1)
	{
		const bool bPlayer = IsPlayerOwned();
		if (!bPlayer)
		{
			LoopLogT += Dt;
			if (LoopLogT >= 0.1f)
			{
				LoopLogT = 0.f;
				for (const auto& P : LoopComps)
				{
					const FVector2D* St = LoopState.Find(P.Key);
					if (P.Value && P.Value->IsPlaying() && St && St->X > 0.001f) LogCue(TEXT("loop"), P.Key, St->X * DuckGain(), St->Y, GetComponentLocation());
				}
			}
		}
		else if (const UWorld* W = GetWorld())
		{
			if (W->GetTimeSeconds() - GCueLogLastFlush > 1.0) { FlushCueLog(); GCueLogLastFlush = W->GetTimeSeconds(); }
		}
	}
}
