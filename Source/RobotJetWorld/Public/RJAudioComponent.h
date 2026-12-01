#pragma once
#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "RJTypes.h"
#include "RJAudioComponent.generated.h"

class URJAudioCues; class UAudioComponent; class USoundAttenuation;

/** Plays cue layers (INTERFACES E) and pitched loops. Clip-event scheduling (event_t + delay on clip time) is done by
 *  ARJCharacter, which calls PlayLayer when a layer's clip time is crossed; PlayCue schedules on world time. */
UCLASS(ClassGroup = (RJ), meta = (BlueprintSpawnableComponent))
class ROBOTJETWORLD_API URJAudioComponent : public USceneComponent
{
	GENERATED_BODY()
public:
	URJAudioComponent();
	virtual void TickComponent(float Dt, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	void Init(URJAudioCues* InCues);
	const TArray<FRJSoundLayer>* Layers(FName Key) const;
	/** all layers of a cue; negative delays play at once, positive ones later (world time) */
	void PlayCue(FName Key, float VolumeScale = 1.f);
	/** a cue whose event happens EventIn seconds from now (layers with negative delays start earlier, never before now) */
	void PlayCueIn(FName Key, float EventIn, float VolumeScale = 1.f);
	void PlayLayer(const FRJSoundLayer& L, float VolumeScale = 1.f, bool bJet = false);
	/** Lambo finish (transforms): one layer InSeconds from now on world time (<= 0: at once) */
	void PlayLayerIn(const FRJSoundLayer& L, float InSeconds, float VolumeScale = 1.f);
	/** P41: all layers of a cue as 2D (non-spatialised) sounds (rules.sonic_boom: the world's event, not a point on the jet) */
	void PlayCue2D(FName Key, float VolumeScale = 1.f);
	/** P41: duck every loop (the beds) by Db for Hold s, then back over Release s (dB-linear) */
	void Duck(float Db, float Hold, float Release);
	float DuckGain() const;
	/** P41: log token "key@<dB>" (the cue's extra gain this trigger) -> CSV column cue_db */
	void NoteCueDb(FName Key, float VolumeScale);
	FString CueDbThisFrame;
	/** the layer's sound for this trigger: Variants rotate per trigger (per layer), else Sound */
	USoundBase* Pick(const FRJSoundLayer& L);
	/** P41: the layer with variant K (mod the variant count; Sound without variants), e.g. the roll-chain repeats' k = 1, 2, 3, 0 */
	void PlayLayerVariant(const FRJSoundLayer& L, int32 K, float VolumeScale = 1.f);
	/** pitch multiplier on jet one-shots (Doppler; set by the pawn every frame) */
	float JetPitchScale = 1.f;
	/** loop by cues.json key; Volume 0 stops it after a fade */
	void SetLoop(FName Key, float Volume, float Pitch = 1.f);
	void StopAllLoops();
	/** Lambo finish (A5, rule 41): the owner is parked: every loop stopped and forgotten, the scheduled cue layers dropped */
	void ParkAudio();
	/** Lambo finish (sound): a key's layers from ANOTHER cue asset (From) on this component (its attenuation, its cue log owner):
	 *  the character switch's char_switch / deny live in the car's DA_AudioCues_Car only and play from it in both directions on the
	 *  outgoing pawn. From null or this component's own asset = PlayCue */
	void PlayCueFrom(URJAudioCues* From, FName Key, float VolumeScale = 1.f);
	static bool HasKey(const URJAudioCues* C, FName Key);
	bool HasCues() const { return Cues != nullptr; }
	/** every cue key played this frame (cleared by the owner) */
	FString PlayedThisFrame;

	// ---- P48-audio ----
	/** this trigger's random pitch factor for Key (cues PitchSpread; 1 when the key has none); deterministic per owner */
	float RandPitch(FName Key);
	/** all layers of a cue at a world point (impacts far from the shooter), 3D with the robot attenuation, one random pitch
	 *  factor for every layer; layer delays are ignored (one-shots). Logged like PlayCue (cues / cue_db / the cue log) */
	void PlayCueAt(FName Key, const FVector& Loc, float VolumeScale = 1.f);
	/** P48 cue log (offline soundtrack): with -rjlog=<x>.csv every cue of EVERY character (player, enemies, world points) and
	 *  the enemies' loops (every 0.1 s while they sound) go to <x>_cues.csv: t,owner,player,src,key,vol_db,pitch,x,y,z,dist_m
	 *  (t = world seconds, dist_m from the listener = player camera; src self / at / 2d / loop) */
	static void FlushCueLog();

	UPROPERTY(Transient) TObjectPtr<URJAudioCues> Cues;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> AttRobot;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> AttJet;
	UPROPERTY(Transient) TMap<FName, TObjectPtr<UAudioComponent>> LoopComps;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
	struct FPending { float At; USoundBase* Sound; float GainDb; float Pitch; float Vol; bool bJet; bool b2D = false; FName Key; int32 Trigger = 0; };
	UAudioComponent* PlaySound(USoundBase* S, float GainDb, float Pitch, float VolumeScale, bool bJet, bool b2D = false);
	// P48-audio: echo duck (EchoDuckKeys), random pitch, the cue log
	void BeginTrigger(FName Key);
	void LogCue(const TCHAR* Src, FName Key, float VolumeScale, float PitchF, const FVector& Loc);
	bool IsPlayerOwned() const;
	TMap<FName, int32> TriggerNo;                                   // per key: the current trigger's number
	TMap<FName, TArray<TWeakObjectPtr<UAudioComponent>>> TailVoices; // per echo-duck key: the delayed voices of the last trigger
	TMap<FName, FVector2D> LoopState;                               // last requested loop volume, pitch (the cue log)
	float LoopLogT = 0.f;
	FRandomStream PitchRng;
	bool bPitchSeeded = false;
	float DuckDb = 0.f, DuckUntil = -1.f, DuckRelease = 1.f;
	TMap<const void*, int32> VariantIdx;
	TArray<FPending> Pending;
	float Now = 0.f;
};
