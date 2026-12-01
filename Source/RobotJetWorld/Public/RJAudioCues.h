#pragma once
#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "RJTypes.h"
#include "RJAudioCues.generated.h"

/** cues.json as an asset (INTERFACES E). Event keys are the fixed cue keys (footstep_hard, fold_air, ...). */
UCLASS(BlueprintType)
class ROBOTJETWORLD_API URJAudioCues : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") TMap<FName, FRJSoundLayers> Events;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") TMap<FName, FRJLoopCue> Loops;
	/** rules.engine_pitch [min, max] */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") FVector2D EnginePitch = FVector2D(0.92, 1.12);
	/** rules.attenuation_inner_m (metres) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float AttenuationInnerRobotM = 25.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float AttenuationInnerJetM = 25.f;
	/** optional shared attenuation asset (ue_content); null = built in C++ from the inner radii */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") TObjectPtr<class USoundAttenuation> Attenuation;

	// ---- P41 runtime rules (cues.json `rules`; the defaults ARE the cues.json values of Nov 27, so an import that does not
	// set them keeps the rules) ----
	/** rules.afterburner_pitch: jet_afterburner pitch = lerp(X, Y, clamp((v - 200) / 200, 0, 1)) x Doppler */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") FVector2D AfterburnerPitch = FVector2D(0.96, 1.08);
	/** rules.afterburner fade_in_s / fade_out_s / retrigger_s */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float AfterburnerFadeIn = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float AfterburnerFadeOut = 0.6f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float AfterburnerRetrigger = 1.5f;
	/** rules.afterburner.under_it: jet_roar_bright / jet_roar volumes under the afterburner, engine_sub boost (dB) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float AfterburnerBrightUnder = 0.6f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float AfterburnerRoarUnder = 0.3f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float AfterburnerSubDb = 3.f;
	/** rules.sonic_boom: 2D cue; the beds (every loop) duck by DuckDb, hold, release (s) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float BoomDuckDb = -8.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float BoomDuckHold = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float BoomDuckRelease = 1.f;
	/** rules.roll_chain.speed_db (the FIRST roll): + DbPerDecade x log10(clamp(v_mps, X, Y) / X) dB (max +1.8 dB at 40 m/s) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float RollSpeedDbPerDecade = 6.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") FVector2D RollSpeedRangeMps = FVector2D(20.0, 40.0);
	/** rules.roll_chain.repeat_speed_db (each REPEATED roll, cue `roll_repeat` instead of `roll`):
	 *  + DbPerDecade x log10(clamp(v_mps, X, Y) / Y) dB (0 dB at >= 80 m/s, -3.6 dB at 20 m/s); variants rotate k = 1, 2, 3, 0 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") FVector2D RollRepeatSpeedRangeMps = FVector2D(20.0, 80.0);
	/** rules.roll_chain.repeat_fallback (no `roll_repeat` cue): these layers of `roll` only, at RollRepeatFallbackDb */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") TArray<int32> RollRepeatFallbackLayers = { 0, 1 };
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float RollRepeatFallbackDb = -9.f;

	// P48-audio (cues.json rules.p44.blaster / rules.p48; the defaults are the cues.json values of Nov 27, import_audio.py sets them)
	/** per-trigger random pitch: cue key -> half-width s (pitch x U(1 - s, 1 + s), one factor for every layer of the trigger) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") TMap<FName, float> PitchSpread = { { FName("blaster_fire"), 0.03f }, { FName("bullet_hit_metal"), 0.06f } };
	/** rules.p48.blaster_fire.echo_duck: when the same shooter triggers the cue again, its previous trigger's delayed layers
	 *  (the echo) fade out over EchoDuckFade s (held fire keeps only the newest echo) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") TArray<FName> EchoDuckKeys = { FName("blaster_fire") };
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float EchoDuckFade = 0.03f;
	/** rules.p48.bullet_hit_metal: volume of a jet-gun round's metal hit, the shortest gap per shooter (s), enemy shooters' scale */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float MetalHitJetGunVolume = 0.6f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float MetalHitMinGap = 0.05f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Audio") float EnemyShotVolume = 0.708f;   // -3 dB
};
