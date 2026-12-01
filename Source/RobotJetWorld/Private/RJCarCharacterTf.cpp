// ARJCarCharacter, Lambo finish round, role "transforms" (wave 2; docs/briefs/lambo_finish/lambo_transforms.md): the V12 and the
// tyres in Drive (item 6), the clip events at a clip's last key (item 7), the deny cue (item 8), the stage meshes' dynamic material
// instances: StageFade hand-over and LampOn (items 4 / 9), cruise-hold and run-hold (item 10). The car robot only: nothing here runs on
// the jet (no jet path calls it; the jet has no ARJCarCharacter), rule J.
#include "RJCarCharacter.h"
#include "RobotJetWorld.h"
#include "RJMovement.h"
#include "RJTransformerDef.h"
#include "RJGameConfig.h"
#include "RJClipData.h"
#include "RJTuning.h"
#include "RJAudioComponent.h"
#include "RJAudioCues.h"
#include "RJFxComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Engine/World.h"
#include "GameFramework/SpringArmComponent.h"
#include "Camera/CameraComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

static float CarSmooth01Tf(float X) { X = FMath::Clamp(X, 0.f, 1.f); return X * X * (3.f - 2.f * X); }

// ================================================================================================ item 6: the V12 (contract 2)
// SourceArt/car/sound/engine_bands.json (lambo_sound, "The engine model"): the numbers are C++ defaults (a packaged game cannot read
// SourceArt). Bands = the V12 loops at their recorded rpm (ascending); each band is pitched only 0.85-1.18
namespace RJCarEng
{
	struct FBand { const TCHAR* Key; float Rpm; };
	static const FBand Bands[] = { { TEXT("car_idle"), 968.1f }, { TEXT("car_e1291"), 1290.8f }, { TEXT("car_e1551"), 1550.6f },
		{ TEXT("car_e1938"), 1938.2f }, { TEXT("car_low"), 2325.9f }, { TEXT("car_e3095"), 3095.1f }, { TEXT("car_e3564"), 3563.8f },
		{ TEXT("car_mid"), 4276.5f }, { TEXT("car_e5033"), 5032.5f }, { TEXT("car_e6168"), 6168.3f }, { TEXT("car_e6998"), 6997.8f },
		{ TEXT("car_high"), 7903.5f } };
	static constexpr int32 NB = UE_ARRAY_COUNT(Bands);
	static constexpr float PitchLo = 0.85f, PitchHi = 1.18f;
	static constexpr float LimRpm = 7903.5f, LimFade = 0.05f;                 // car_limiter (car_high + fuel cuts)
	static constexpr float OffRpm = 3500.f;                                   // car_offload (throttle-off burble), pitch reference
	static const float OffWin[4] = { 2200.f, 2975.f, 4130.f, 5500.f };        // its window: 0 -> 1 -> 1 -> 0
	static constexpr float LaunchRpm = 3800.f;                                // the launch floor (gear 1 / reverse with the pedal)
	static constexpr float TauUp = 0.05f, TauDown = 0.11f, LoadTau = 0.05f;    // s
	static constexpr float GIdle = -3.f, GRed = 0.f, OffDb = -9.f, LpfHz = 1800.f;
	static constexpr float FadeIn = 0.3f, FadeOut = 0.4f;                     // entering Drive / leaving it (the unfold start)
	static constexpr float ShiftGap = 0.35f;                                  // never two gear_shift within this (rule 42)
	static constexpr float SquealTau = 0.08f, RollTau = 0.05f;
	static const FName& Key(int32 i)
	{
		static const FName K[NB] = { FName(Bands[0].Key), FName(Bands[1].Key), FName(Bands[2].Key), FName(Bands[3].Key), FName(Bands[4].Key),
			FName(Bands[5].Key), FName(Bands[6].Key), FName(Bands[7].Key), FName(Bands[8].Key), FName(Bands[9].Key), FName(Bands[10].Key),
			FName(Bands[11].Key) };
		return K[i];
	}
	static const FName KLim(TEXT("car_limiter")), KOff(TEXT("car_offload")), KRoll(TEXT("tyre_roll")), KSqueal(TEXT("tyre_squeal")),
		KWind(TEXT("air_rush")), KShift(TEXT("gear_shift"));
}

void ARJCarCharacter::CarCue(FName Key, FName Fallback, float Vol)
{
	if (!Audio) return;
	if (Fallback.IsNone() || Audio->Layers(Key) || !Audio->Layers(Fallback)) Audio->PlayCue(Key, Vol);
	else Audio->PlayCue(Fallback, Vol);
}

void ARJCarCharacter::StopCarLoops()
{
	using namespace RJCarEng;
	if (Audio)
	{
		auto Stop = [this](const FName& K) { if (TObjectPtr<UAudioComponent>* C = Audio->LoopComps.Find(K)) if (UAudioComponent* A = C->Get()) A->Stop(); };
		for (int32 i = 0; i < NB; ++i) Stop(Key(i));
		Stop(KLim); Stop(KOff); Stop(KRoll); Stop(KSqueal); Stop(KWind);
	}
	bEngLoopsOn = false;
}

bool ARJCarCharacter::TickVehicleLoops(float Dt)
{
	using namespace RJCarEng;
	if (!Audio || !Audio->HasCues() || Dt <= 0.f) return true;
	URJMovement* M = RJMove();
	const FRJCarModel& K = M->Car;
	const bool bDrive = Mode == ERJMode::Drive;
	// 9. the master fade: in over 0.3 s on entering Drive, out over 0.4 s from the unfold start (any mode out of Drive); on the world's
	// clock (a crash's hit stop dilates this actor's Dt)
	const float Wdt = GetWorld() ? FMath::Max(GetWorld()->GetDeltaSeconds(), 0.f) : Dt;
	EngFade = bDrive ? FMath::Min(EngFade + Wdt / FadeIn, 1.f) : FMath::Max(EngFade - Wdt / FadeOut, 0.f);
	if (EngFade <= 0.f)
	{
		if (bEngLoopsOn) StopCarLoops();
		bEngInit = false; TyreRollVol = TyreSquealVol = WindVol = OffloadVol = 0.f; EngLastGear = 0;
		return true;
	}
	bEngLoopsOn = true;
	// 1. the pedal that drives (reverse: the brake pedal); the rpm target with the launch floor
	const float DriveP = bDrive ? FMath::Clamp(K.bReverse ? M->CarBr : M->CarTh, 0.f, 1.f) : 0.f;
	float Target = bDrive ? K.Rpm : K.P.RpmIdle;
	if (bDrive && (K.Gear == 1 || K.bReverse) && DriveP > 0.f) Target = FMath::Max(Target, K.P.RpmIdle + (LaunchRpm - K.P.RpmIdle) * DriveP);
	if (!bEngInit) { EngRpm = Target; EngLoad = DriveP; EngLim = 0.f; bEngInit = true; }
	// 2. rpm smoothing (an upshift's drop is heard as a ~0.15 s fall); 3. load (0 during the 0.06 s shift cut)
	EngRpm += (Target - EngRpm) * (1.f - FMath::Exp(-Dt / (Target > EngRpm ? TauUp : TauDown)));
	const float Lt = (bDrive && K.ShiftT > 0.f) ? 0.f : DriveP;
	EngLoad += (Lt - EngLoad) * (1.f - FMath::Exp(-Dt / LoadTau));
	// 4. gain (dB): on-load -3 at idle -> 0 at the red line; off-load 9 dB under it
	const float GOn = GIdle + (GRed - GIdle) * FMath::Clamp(FMath::Log2(FMath::Max(EngRpm, 1.f) / 1000.f) / FMath::Log2(8.5f), 0.f, 1.f);
	const float GOff = GOn + OffDb;
	EngGainDb = GOff + (GOn - GOff) * EngLoad;
	const float G = FMath::Pow(10.f, EngGainDb / 20.f) * EngFade;
	// 5. the two bands around the rpm, equal-power cross-fade inside the window where both pitches stay in 0.85-1.18
	float W[NB];
	for (int32 i = 0; i < NB; ++i) W[i] = 0.f;
	if (EngRpm <= Bands[0].Rpm) { W[0] = 1.f; EngBand = 0; }
	else if (EngRpm >= Bands[NB - 1].Rpm) { W[NB - 1] = 1.f; EngBand = NB - 1; }
	else
	{
		int32 i = 0;
		while (i + 1 < NB && Bands[i + 1].Rpm <= EngRpm) ++i;
		const float A = Bands[i].Rpm, B = Bands[i + 1].Rpm;
		const float Lo = FMath::Max(A, B * PitchLo), Hi = FMath::Min(B, A * PitchHi);
		const float X = FMath::Clamp(FMath::Loge(EngRpm / Lo) / FMath::Max(FMath::Loge(Hi / Lo), 1e-6f), 0.f, 1.f);
		W[i] = FMath::Cos(X * UE_PI * 0.5f); W[i + 1] = FMath::Sin(X * UE_PI * 0.5f);
		EngBand = W[i + 1] > W[i] ? i + 1 : i;
	}
	// 6. the limiter replaces car_high (equal power over 0.05 s) at the red line with the pedal down
	const bool bWantLim = bDrive && EngRpm >= K.P.RpmRed - 100.f && DriveP >= 0.9f;
	EngLim = FMath::Clamp(EngLim + ((bWantLim ? 1.f : 0.f) - EngLim) * FMath::Min(Dt / LimFade, 1.f), 0.f, 1.f);
	// 7. throttle off: the bands low-passed (1800 Hz off-load .. 20 kHz on-load, L^2) and the off-load burble under them
	EngLpf = LpfHz + (20000.f - LpfHz) * EngLoad * EngLoad;
	auto Lpf = [this](const FName& Kk)
	{
		if (TObjectPtr<UAudioComponent>* C = Audio->LoopComps.Find(Kk))
			if (UAudioComponent* Ac = C->Get()) { Ac->SetLowPassFilterEnabled(true); Ac->SetLowPassFilterFrequency(EngLpf); }
	};
	for (int32 i = 0; i < NB; ++i)
	{
		float Vb = W[i] * G;
		if (i == NB - 1) Vb *= FMath::Sqrt(FMath::Max(1.f - EngLim, 0.f));
		Audio->SetLoop(Key(i), Vb, FMath::Clamp(EngRpm / Bands[i].Rpm, PitchLo, PitchHi));
		Lpf(Key(i));
	}
	Audio->SetLoop(KLim, EngLim > 1e-4f ? FMath::Sqrt(EngLim) * G : 0.f, FMath::Clamp(EngRpm / LimRpm, PitchLo, PitchHi));
	Lpf(KLim);
	{
		const float R = EngRpm;
		const float Win = R < OffWin[0] ? 0.f : R < OffWin[1] ? (R - OffWin[0]) / (OffWin[1] - OffWin[0]) : R < OffWin[2] ? 1.f
			: FMath::Max(0.f, 1.f - (R - OffWin[2]) / (OffWin[3] - OffWin[2]));
		OffloadVol = (1.f - EngLoad) * Win * FMath::Pow(10.f, GOn / 20.f) * EngFade;
		Audio->SetLoop(KOff, OffloadVol, FMath::Clamp(R / OffRpm, PitchLo, PitchHi));
	}
	// 11. tyre roll (a wheel on the ground), the squeal (slip > 8 deg, or wheelspin at a launch), the wind
	{
		const float Vms = GetVelocity().Size2D() / 100.f;
		const bool bGround = bDrive && M->IsMovingOnGround();
		const float RollWant = bGround ? FMath::Pow(FMath::Clamp((Vms - 1.5f) / 40.f, 0.f, 1.f), 1.5f) : 0.f;
		TyreRollVol += (RollWant - TyreRollVol) * (1.f - FMath::Exp(-Dt / RollTau));
		Audio->SetLoop(KRoll, TyreRollVol * EngFade, FMath::Clamp(0.85f + 0.33f * Vms / 97.f, 0.85f, 1.18f));
		const float S = FMath::Abs(FMath::RadiansToDegrees(K.Slip));
		float Sq = FMath::Clamp((S - 8.f) / 20.f, 0.f, 1.f) * FMath::Clamp(Vms / 10.f, 0.f, 1.f);
		if (bDrive && K.Gear == 1 && !K.bReverse && DriveP > 0.9f && Vms < 6.f) Sq = FMath::Max(Sq, 0.6f * (1.f - Vms / 6.f));
		if (!bGround) Sq = 0.f;
		TyreSquealVol += (Sq - TyreSquealVol) * (1.f - FMath::Exp(-Dt / SquealTau));
		Audio->SetLoop(KSqueal, TyreSquealVol > 1e-3f ? TyreSquealVol * EngFade : 0.f, FMath::Clamp(0.9f + 0.006f * (S - 8.f), 0.85f, 1.18f));
		WindVol = (bDrive ? FMath::Square(FMath::Clamp((GetVelocity().Size() / 100.f - 30.f) / 67.f, 0.f, 1.f)) : 0.f) * EngFade;
		Audio->SetLoop(KWind, WindVol, 1.f);
	}
	// 10. gear_shift once per gear change (never two within 0.35 s); every change is logged (car_gear:<from>:<to>:<cue 0/1>)
	if (bDrive)
	{
		if (EngLastGear != 0 && K.Gear != EngLastGear)
		{
			const bool bCue = WorldTime - EngShiftCueT >= ShiftGap;
			if (bCue) { Audio->PlayCue(KShift, 1.f); EngShiftCueT = WorldTime; }
			LastEventNames += FString::Printf(TEXT("car_gear:%d:%d:%d "), EngLastGear, K.Gear, bCue ? 1 : 0);
		}
		EngLastGear = K.Gear;
	}
	return true;
}

// ================================================================================================ item 8: the deny cue
bool ARJCarCharacter::FoldDeniedHere(FString& Why) const
{
	// 3.6 item 7: on a floor steeper than FoldMaxSlopeDeg (30) the fold is refused (the chassis could not take the floor normal). The
	// robot's own walkable limit is 30 deg too (RJTuning WalkableDeg), so on a steeper face it slides along it in the fall: the ground
	// within 60 cm under the capsule decides then
	const URJMovement* M = RJMove();
	if (!Def || Mode == ERJMode::Drive) return false;
	// a standing / slow press facing a wall within 3 m: the dash could not reach the fold band (3.6 item 5: deny, never a hop): at once
	if (M->IsMovingOnGround() && GetVelocity().Size2D() < Tu().RunBandMin)
	{
		FHitResult H;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJFoldWall), false, this);
		const UCapsuleComponent* Cap = GetCapsuleComponent();
		const FVector Fw = FRotator(0.f, GetActorRotation().Yaw, 0.f).Vector();
		const FVector P0 = GetActorLocation() + FVector(0.f, 0.f, 20.f);
		if (GetWorld()->SweepSingleByChannel(H, P0, P0 + Fw * 300.f, FQuat::Identity, RJ_ECC_ROBOT, FCollisionShape::MakeCapsule(Cap->GetScaledCapsuleRadius(), Cap->GetScaledCapsuleHalfHeight() - 25.f), Q)
			&& !H.bStartPenetrating && H.ImpactNormal.Z < 0.5f)
		{
			Why = FString::Printf(TEXT("blocked_%.0f"), H.Distance); return true;
		}
	}
	FVector N = FVector::UpVector;
	if (M->IsMovingOnGround() && M->CurrentFloor.bBlockingHit) N = M->CurrentFloor.HitResult.ImpactNormal;
	else
	{
		FHitResult H;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJFoldSlope), false, this);
		const FVector Bot = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
		if (!GetWorld()->LineTraceSingleByChannel(H, Bot + FVector(0.f, 0.f, 10.f), Bot - FVector(0.f, 0.f, 60.f), RJ_ECC_GROUND, Q)) return false;
		N = H.ImpactNormal;
	}
	const float Deg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(float(N.Z), -1.f, 1.f)));
	if (Deg <= Def->FoldMaxSlopeDeg + 0.05f) return false;
	Why = FString::Printf(TEXT("slope_%.1f"), Deg);
	return true;
}

void ARJCarCharacter::OnFoldDenied(const TCHAR* Why)
{
	// 3.6 item 5: the deny pip's cue (DA_AudioCues_Car `deny`; an asset without it: ack_fold), never a pop or a hop
	CarCue(TEXT("deny"), TEXT("ack_fold"), 1.f);
	LastEventNames += FString::Printf(TEXT("fold_deny:%s "), Why);
	bFoldPending = false;
	UE_LOG(LogRJ, Display, TEXT("car %s: fold denied (%s) at v %.0f cm/s"), *GetName(), Why, GetVelocity().Size2D());
}

// ================================================================================================ item 7: the events at a clip's end
void ARJCarCharacter::FlushClipEnd()
{
	URJClipData* C = Clock.Clip;
	if (!C) return;
	const float T0 = Clock.PrevT, T1 = Clock.T, R = FMath::Max(Clock.Rate, 0.05f);
	// the base's event pass for this frame of the clip it is leaving: every event in (PrevT, T] fires with its cue and the layers due by
	// T (the clock is clamped at the clip's end, so the fold's `lock` AT the end is crossed: before, the car pose replaced the clip first
	// and the lock never played: lambo_sound item 4)
	TickEvents();
	// the layers after T (positive delays past the clip's last key) wait on world time at the clip's rate
	int32 NLate = 0;
	for (const FRJClipEvent& E : C->Events)
	{
		if (!(E.T > T0 && E.T <= T1)) continue;
		const FName Kk = CueForEvent(E, C);
		if (Kk.IsNone()) continue;
		if (const TArray<FRJSoundLayer>* Ls = Audio->Layers(Kk))
			for (const FRJSoundLayer& L : *Ls)
			{
				const float At = FMath::Max(E.T + L.Delay, 0.f);
				if (At > T1) { Audio->PlayLayerIn(L, (At - T1) / R, 1.f); ++NLate; }
			}
	}
	LastEventNames += FString::Printf(TEXT("clip_end:%s:%.4f:%d "), *C->ClipName.ToString(), T1, NLate);
}

// ================================================================================================ items 4 / 9: StageFade, LampOn
static int32 StageBitIndex(int32 Bit) { return Bit == 1 ? 0 : Bit == 2 ? 1 : Bit == 4 ? 2 : Bit == 8 ? 3 : Bit == 16 ? 4 : -1; }

void ARJCarCharacter::SetupStageMids()
{
	// one MID per material slot of every stage mesh whose material carries the car master's StageFade (M_CarRobotMaster: the look
	// role's dithered opacity mask + LampOn); never a jet material (they have no StageFade: the proxy car gets none)
	StageMids.Reset(); StageMidBit.Reset(); StageMidComp.Reset();
	const TPair<USkeletalMeshComponent*, int32> Comps[] = { { GetMesh(), 1 }, { Stage41.Get(), 2 }, { Stage42.Get(), 4 }, { Stage34.Get(), 8 }, { Jet32.Get(), 16 } };
	for (const TPair<USkeletalMeshComponent*, int32>& P : Comps)
	{
		USkeletalMeshComponent* C = P.Key;
		if (!C || !C->GetSkinnedAsset()) continue;
		for (int32 i = 0; i < C->GetNumMaterials(); ++i)
		{
			UMaterialInterface* Mi = C->GetMaterial(i);
			float Cur = 0.f;
			if (!Mi || !Mi->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("StageFade")), Cur)) continue;
			UMaterialInstanceDynamic* D = C->CreateDynamicMaterialInstance(i);
			if (!D) continue;
			D->SetScalarParameterValue(TEXT("StageFade"), 1.f);
			StageMids.Add(D); StageMidBit.Add(P.Value); StageMidComp.Add(C);
		}
	}
	bStageMids = StageMids.Num() > 0;
	for (int32 i = 0; i < 5; ++i) StageFadeNow[i] = 1.f;
	LampOnNow = 1.f;
	UE_LOG(LogRJ, Display, TEXT("car %s: %d stage material instances with StageFade / LampOn"), *GetName(), StageMids.Num());
}

const TArray<ARJCarCharacter::FFadeRamp>& ARJCarCharacter::RampsFor(const URJClipData* C)
{
	if (const TArray<FFadeRamp>* F = FadeRamps.Find(C)) return *F;
	TArray<FFadeRamp>& Out = FadeRamps.Add(C);
	if (!C) return Out;
	// the master's round-8 hand-over (Tools/blender/car/master/car_master.py fade_weights 'handover' / stage_fade_sidecar), from the
	// clip's stage intervals: over a swap overlap of m keys (k0 .. k1, the keys inside both intervals) the incoming stage fades in
	// 0 -> 1 from key k0 - 1 to the middle key c = k0 + (m - 1) / 2 under the opaque outgoing one, both are opaque at c, then the
	// outgoing one fades out 1 -> 0 from c to key k1 + 1 under the opaque incoming one (the same ramps as the sidecar's stage_fade)
	const float Fps = C->Fps > 1.f ? C->Fps : 120.f;
	FString Log;
	for (const FRJStageInterval& O : C->StageOn)
		for (const FRJStageInterval& I : C->StageOn)
		{
			if (O.Stage == I.Stage || !(I.T0 > O.T0 && I.T0 < O.T1 && I.T1 > O.T1)) continue;
			const int32 K0 = FMath::CeilToInt(I.T0 * Fps - 1e-3f), K1 = FMath::CeilToInt(O.T1 * Fps - 1e-3f) - 1;
			const int32 Mk = K1 - K0 + 1;
			if (Mk < 1) continue;
			const int32 Cc = (Mk - 1) / 2;
			const float Ts = float(K0 + Cc) / Fps, Ta = float(K0 - 1) / Fps, Tb = float(K1 + 1) / Fps;
			FFadeRamp In; In.Bit = URJClipData::StageBit(I.Stage); In.T0 = Ta; In.A0 = 0.f; In.T1 = Ts; In.A1 = 1.f; In.TSolid = Ts;
			FFadeRamp Ot; Ot.Bit = URJClipData::StageBit(O.Stage); Ot.T0 = Ts; Ot.A0 = 1.f; Ot.T1 = Tb; Ot.A1 = 0.f; Ot.TSolid = Ts;
			In.TStart = Ot.TStart = I.T0; In.TEnd = Ot.TEnd = O.T1;
			Out.Add(In); Out.Add(Ot);
			Log += FString::Printf(TEXT(" %d>%d: in %d [%.5f 0 %.5f 1] out %d [%.5f 1 %.5f 0] solid %.5f;"), O.Stage, I.Stage, I.Stage, Ta, Ts, O.Stage, Ts, Tb, Ts);
		}
	UE_LOG(LogRJ, Display, TEXT("car stage_fade %s:%s"), *C->ClipName.ToString(), Log.IsEmpty() ? TEXT(" none") : *Log);
	return Out;
}

void ARJCarCharacter::TickStageLook()
{
	if (!bStageMids) return;
	float A[5] = { 1.f, 1.f, 1.f, 1.f, 1.f };
	const URJClipData* C = Clock.Clip;
	if (C && C->StageOn.Num() > 1 && WorldTime >= 0.2f)
	{
		const float T = Clock.T;
		const float Tp = (LookPrevClip == C && !Clock.bWrapped) ? LookPrevT : -1.f;
		const float Step = FMath::Max(Clock.Rate, 0.f) * FMath::Max(FrameTime, 1e-4f);   // this clip's time per rendered frame
		for (const FFadeRamp& R : RampsFor(C))
		{
			const int32 Ix = StageBitIndex(R.Bit);
			if (Ix < 0 || T < R.T0 || T > R.T1 + 1e-5f) continue;
			float a = R.T1 > R.T0 ? FMath::Lerp(R.A0, R.A1, FMath::Clamp((T - R.T0) / (R.T1 - R.T0), 0.f, 1.f)) : R.A1;
			// rule 31: the rendered frame that crossed the solid key shows the outgoing stage still fully opaque (the incoming one is at
			// 1 past its ramp): both opaque on at least one rendered frame at any clip rate
			if (R.A0 >= 1.f && Tp >= 0.f && Tp < R.TSolid && T >= R.TSolid) a = 1.f;
			// ... and at a fast rate (the crash's emergency unfold, ~x2: one frame steps 4 keys) the last frame that still shows both
			// stages (the next one is past the outgoing stage's interval) is that frame: both opaque on it
			if (T >= R.TStart && T < R.TEnd && T + Step >= R.TEnd) a = 1.f;
			A[Ix] = FMath::Min(A[Ix], a);
		}
	}
	LookPrevClip = C; LookPrevT = Clock.T;
	// lamps: on, dark when the robot is destroyed (Dead)
	const float Lamp = Mode == ERJMode::Dead ? 0.f : 1.f;
	for (int32 i = 0; i < StageMids.Num(); ++i)
	{
		UMaterialInstanceDynamic* D = StageMids[i].Get();
		const int32 Ix = StageBitIndex(StageMidBit[i]);
		if (!D || Ix < 0) continue;
		if (A[Ix] != StageFadeNow[Ix]) D->SetScalarParameterValue(TEXT("StageFade"), A[Ix]);
		if (Lamp != LampOnNow) D->SetScalarParameterValue(TEXT("LampOn"), Lamp);
	}
	for (int32 i = 0; i < 5; ++i) StageFadeNow[i] = A[i];
	LampOnNow = Lamp;
}

float ARJCarCharacter::LandRollBlendFrom(const URJClipData* PrevC) const
{
	// 3.7: the ground unfold's foot strike (a running stride) into the roll's touchdown pose: a short blend, not a cut (rule 43). 0.06 s:
	// over 0.12 s the roll's fast dive (rate ~2 at 38 m/s) turned a leg past the half turn away from the stride's under the per-bone
	// blend: the shortest path flipped (a foot 2.6 m in one frame, rule 23)
	if (Def && PrevC && (PrevC == Def->UnfoldRunL.Get() || PrevC == Def->UnfoldRunR.Get())) return 0.06f;
	return Super::LandRollBlendFrom(PrevC);
}

// ================================================================================================ item 10: run-hold (A16)
void ARJCarCharacter::TickRunHold(float Dt)
{
	if (!bRunHold) return;
	const URJTuning& T = Tu();
	URJMovement* M = RJMove();
	if (Mode == ERJMode::Unfold || Mode == ERJMode::Land || Mode == ERJMode::Fall) return;   // armed: it takes over when the robot runs on its own
	if (Mode != ERJMode::Robot) { bRunHold = false; LastEventNames += TEXT("car_runhold_end:mode "); return; }
	RunHoldT += Dt;
	// the raw stick (before the form switch's re-latch): centred once, then pushed = the player steers again
	const float RawMag = PrevRaw.Move.Size();
	if (RawMag < 0.1f) bRunHoldCentred = true;
	const float HoldMax = Def ? Def->RunHoldTime : 2.f;
	if ((bRunHoldCentred && RawMag > 0.1f) || RunHoldT >= HoldMax)
	{
		bRunHold = false;
		LastEventNames += FString::Printf(TEXT("car_runhold_end:%s:%.3f "), RunHoldT >= HoldMax ? TEXT("time") : TEXT("stick"), RunHoldT);
		return;
	}
	// the robot keeps min(entry, run speed) along the car's last heading (the movement reads these next frame, as TickRobot's)
	M->bRobotDrive = true; M->LockedSpeed = -1.f; M->bZeroBraking = false; M->SteerScale = 1.f;
	M->DesiredDir = RunHoldDir; M->InputDir = RunHoldDir; M->DesiredSpeed = RunHoldV;
	(void)T;
}

// ================================================================================================ item 3: the air unfold
bool ARJCarCharacter::StartAirUnfold()
{
	// contract 3 / SPEC_LAMBO 2.11: the car in the air unfolds into the falling robot: A_UnfoldFall from the car pose (its key 0 = the
	// car pose, the centroid c_car over the root) into A_FallPose (the centroid at AirZ over the root = the robot capsule's centre), then
	// the robot's own fall and landing (rolls by jet rule 20). Gravity stays on (the car is already falling; the jet's unfold ramps it
	// from its flight); no hop (the jet's low-unfold hop is for a jet at speed near the ground)
	URJMovement* M = RJMove();
	const URJTuning& T = Tu();
	URJClipData* U = ClipFor(TEXT("UnfoldFall"));
	if (!Def || Mode != ERJMode::Drive || M->IsMovingOnGround() || CarCrashPhase > 0 || !U || !U->ClipName.ToString().Contains(TEXT("UnfoldFall"))) return false;
	const FVector C0 = CentroidWorld();
	const FRotator PivotRot0 = MeshPivot->GetRelativeRotation();
	const FVector V = GetVelocity();
	const FRotator CamRot0 = CarCamRot; const FVector CamAt0 = CarCamAt; const float Fov0 = CarCamFovNow;
	if (!M->TryResize(T.CapsuleRadius, T.CapsuleHalfHeight, TEXT("RJ_RobotPawn")))
	{
		UE_LOG(LogRJ, Display, TEXT("car %s: no room for the robot capsule in the air: stays the car"), *GetName());
		return true;
	}
	LeaveDrive();
	// the robot capsule's centre onto the car's visible centroid (A_UnfoldFall holds the centroid there)
	M->SweepVertical(float(C0.Z - GetActorLocation().Z));
	SetActorRotation(FRotator(0.f, GetActorRotation().Yaw, 0.f));
	CarUnfoldPivot = FRotator(PivotRot0.Pitch, 0.f, PivotRot0.Roll);
	Att = FRotator(CarUnfoldPivot.Pitch, GetActorRotation().Yaw, CarUnfoldPivot.Roll).Quaternion(); UnfoldStartAtt = Att;
	M->SetMovementMode(MOVE_Falling);
	M->Velocity = V;
	M->FallGravityScale = 1.f; M->bFallDrag = false; M->FallSteer = FVector::ZeroVector; M->LandLead = 0.f; M->LockedSpeed = -1.f; M->SteerScale = 1.f;
	M->AirBrakeDecel = 0.f; M->bDiveEntry = false; M->bSteerKeepsSpeed = false;
	bCarAirUnfold = true; bCarGroundUnfold = false; bReverseQueued = false; bFoldPending = false;
	bUnfoldHopDone = true; bFoldBeganInAir = false; bFallFromUnfold = true; bUnfoldRobotShape = true;
	PivotOffset = FVector::ZeroVector;
	MeshPivot->SetRelativeLocation(PivotOffset);
	MeshPivot->SetRelativeRotation(CarUnfoldPivot);
	PlayClip(U, 0.f, 1.f, false, 0.f);
	AbsorbJump(C0);
	SnapLocoW(0.f, 1.f); LocoSpeedS = V.Size2D();   // (the robot lands into the run: no stale idle / walk weights at the get-up, rule 23 / 8)
	++TransformCount;
	SetMode(ERJMode::Unfold);
	// item 10: the run-hold for the robot's first run after the landing (A16); item 5: the camera from the car rig back to the robot rig
	const float Vh = V.Size2D();
	bRunHold = Def->bRunHoldAfterUnfold && Vh > T.WalkSpeed; RunHoldT = 0.f; RunHoldV = FMath::Min(Vh, FMath::Max(T.RunSpeed, T.RunBandMin));
	RunHoldDir = Vh > 10.f ? FVector(V.X, V.Y, 0.f).GetSafeNormal() : GetActorForwardVector(); bRunHoldCentred = false;
	bCruise = false; UnfoldLockT = -1.f; bUnfoldLockDone = false;
	if (FMath::IsFinite(CamAt0.X)) { TfCamRel = CamAt0 - CentroidWorld(); TfCamRot = FRotator(CamRot0.Pitch + 6.f - CarCamLookUp, CamRot0.Yaw, 0.f); TfCamRelPitch = -6.f + CarCamLookUp; TfCamFov = Fov0; }
	StartTfCam(1.f, 0.f, U->GetLength(), true);
	LastEventNames += FString::Printf(TEXT("car_unfold_air:%.1f:%.1f "), Vh, V.Z);
	UE_LOG(LogRJ, Display, TEXT("car %s: air unfold %s at vh %.0f vz %.0f (pitch %.1f roll %.1f)"), *GetName(), *U->ClipName.ToString(), Vh, V.Z, PivotRot0.Pitch, PivotRot0.Roll);
	return true;
}

// ================================================================================================ item 5: the transform camera
void ARJCarCharacter::StartTfCam(float FromW, float ToW, float Dur, bool bFromCarRig)
{
	if (bAI) return;
	bTfCam = true; TfCamT0 = WorldTime; TfCamDur = FMath::Max(Dur, 0.1f); TfCamFrom = FromW; TfCamTo = ToW; TfCamW = FromW;
	bTfCamFixed = bFromCarRig;
	// the base camera stays on the ROBOT rig while this blend runs (its jet-rig blend is not the car's chase rig)
	CamBlend = 0.f; CamBlendFrom = CamBlendTo = 0.f; CamBlendDur = 0.f;
	LastEventNames += FString::Printf(TEXT("car_tfcam:%.2f:%.2f:%.3f "), FromW, ToW, TfCamDur);
}

void ARJCarCharacter::TickTfCam(float Dt)
{
	if (!bTfCam || bAI) return;
	if (Mode == ERJMode::Drive || (Mode != ERJMode::Fold && Mode != ERJMode::Unfold && !(TfCamTo < TfCamFrom && (Mode == ERJMode::Robot || Mode == ERJMode::Fall || Mode == ERJMode::Land))))
	{
		bTfCam = false; return;
	}
	static const bool bDbg = FString(FCommandLine::Get()).Contains(TEXT("-rjdbgcam="));
	if (bDbg) { bTfCam = false; return; }
	const float A = FMath::Clamp((WorldTime - TfCamT0) / TfCamDur, 0.f, 1.f);
	const float S = A * A * (3.f - 2.f * A);
	TfCamW = FMath::Lerp(TfCamFrom, TfCamTo, S);
	if (A >= 1.f && TfCamTo <= 0.f) { bTfCam = false; return; }   // back on the robot rig
	// the robot rig this frame (the base TickCamera's boom: the spring arm puts the camera at origin - rot x arm + rot(socket))
	const FRotator Rr = Boom->GetComponentRotation();
	const FVector Origin = Boom->GetComponentLocation() + Boom->TargetOffset;
	const FVector RLoc = Origin - Rr.Vector() * Boom->TargetArmLength + FRotationMatrix(Rr).TransformVector(Boom->SocketOffset);
	const FQuat RArm = Rr.Quaternion();
	const FRotator RRel = Cam->GetRelativeRotation();
	const float RFov = Cam->FieldOfView;
	// the car chase rig on the clip's visible centroid: the fold = the rig's rest pose (pivot 100 cm over the car's centre, arm
	// 720-900 cm at -8 deg, the camera 6 deg under it, along the travel); the unfold = the rig's last pose relative to the centroid
	const FVector Cw = CentroidWorld();
	// (each rig as an arm rotation (the boom's) + the camera's own rotation under it: the chase rig looks CarCamAim (-6 deg) + its look-up
	// below its arm; blending both parts keeps the boom AND the view continuous at the hand-over to the chase rig)
	FVector CLoc; FQuat CArm; FRotator CRel; float CFov;
	if (bTfCamFixed)
	{
		CLoc = Cw + TfCamRel; CArm = TfCamRot.Quaternion(); CRel = FRotator(TfCamRelPitch, 0.f, 0.f); CFov = TfCamFov;
	}
	else
	{
		const FVector V = GetVelocity();
		const float Spd = V.Size2D();
		const float Yaw = Spd > 200.f ? V.Rotation().Yaw : GetActorRotation().Yaw;
		const float Arm = 720.f + 180.f * CarSmooth01Tf(Spd / 9700.f);
		const FVector Pivot = Cw + FVector(0.f, 0.f, 100.f);
		const FRotator ArmRot(-8.f, Yaw, 0.f);
		float L = Arm;
		FHitResult H;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RJTfCam), false, this);
		if (GetWorld()->SweepSingleByChannel(H, Pivot, Pivot - ArmRot.Vector() * Arm, FQuat::Identity, RJ_ECC_CAMERA, FCollisionShape::MakeSphere(30.f), Q) && !H.bStartPenetrating)
			L = FMath::Max(Arm * H.Time - 20.f, 60.f);
		CLoc = Pivot - ArmRot.Vector() * L;
		CArm = ArmRot.Quaternion(); CRel = FRotator(-6.f, 0.f, 0.f);
		CFov = FMath::Lerp(70.f, 84.f, CarSmooth01Tf(Spd / 9700.f));
	}
	const FVector Lc = FMath::Lerp(RLoc, CLoc, TfCamW);
	const FQuat Qa = FQuat::Slerp(RArm, CArm, TfCamW).GetNormalized();
	const FRotator Rl(FMath::Lerp(RRel.Pitch, CRel.Pitch, TfCamW), FMath::Lerp(RRel.Yaw, CRel.Yaw, TfCamW), FMath::Lerp(RRel.Roll, CRel.Roll, TfCamW));
	Boom->SetWorldRotation(Qa);
	Boom->TargetArmLength = 0.f;
	Boom->SocketOffset = FVector::ZeroVector;
	Boom->TargetOffset = Lc - Boom->GetComponentLocation();
	Cam->SetRelativeRotation(Rl);
	const float Fov = FMath::Lerp(RFov, CFov, TfCamW);
	Cam->SetFieldOfView(Fov);
	P46CamLoc = Lc; P46CamQ = Qa * Rl.Quaternion(); P46CamFov = Fov;
}

bool ARJCarCharacter::DbgCamDrive()
{
	// the base's P45 hook (-rjdbgcam=<yaw off>,<arm cm>,<pitch>: a fixed orbit camera around the body, actor yaw + off) for Drive: the
	// side views of the fold / the drive / the tyres (car_slow_roll) for evidence renders; never used by the game
	static FString Spec;
	static const bool bOn = FParse::Value(FCommandLine::Get(), TEXT("rjdbgcam="), Spec);
	if (!bOn || bAI) return false;
	TArray<FString> Parts; Spec.ParseIntoArray(Parts, TEXT(","));
	const float Yo = Parts.Num() > 0 ? FCString::Atof(*Parts[0]) : 90.f;
	const float Len = Parts.Num() > 1 ? FCString::Atof(*Parts[1]) : 1800.f;
	const float Pi = Parts.Num() > 2 ? FCString::Atof(*Parts[2]) : -10.f;
	const FRotator R(Pi, GetActorRotation().Yaw + Yo, 0.f);
	Boom->SetWorldRotation(R);
	Boom->TargetArmLength = Len;
	Boom->SocketOffset = FVector::ZeroVector;
	Boom->TargetOffset = CentroidWorld() - Boom->GetComponentLocation();
	Cam->SetRelativeRotation(FRotator::ZeroRotator);
	P46CamQ = R.Quaternion(); P46CamLoc = CentroidWorld() - P46CamQ.GetForwardVector() * Len;
	return true;
}

void ARJCarCharacter::PlaceForSwitch(const FVector& Loc, float Yaw, const FVector& VelH, const FRotator& CamRotIn)
{
	// a pawn parked in the middle of a run-hold / cruise-hold (a switch on the first robot frame after an unfold) does not resume it
	bRunHold = false; bCruise = false; bTfCam = false; bCarAirUnfold = false; bCarGroundUnfold = false;
	Super::PlaceForSwitch(Loc, Yaw, VelH, CamRotIn);
}
