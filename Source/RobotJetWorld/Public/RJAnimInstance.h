#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "BonePose.h"
#include "RJAnimInstance.generated.h"

class UAnimSequence;

/** One sampled clip in the pose. Time in clip seconds (the game thread owns the clock). */
struct FRJPoseLayer
{
	const UAnimSequence* Seq = nullptr;
	float Time = 0.f;
	bool bLoop = false;
};

/** Lambo phase 2A2 (SPEC_LAMBO 2.7, 3.1, 3.10 Pose): one wheel PART bone of a visible stage: spun about its own hub */
struct FRJWheelPartPose
{
	FName Bone;
	FVector HubCm = FVector::ZeroVector;     // part_hub_cm (the part bone's own space)
	FVector Axle = FVector(1.f, 0.f, 0.f);  // part_axle (unit, the part bone's own space)
};

/** Lambo phase 1 (SPEC_LAMBO 3.10 Pose): one wheel's pose input (filled by the car robot in Drive, phase 2A2). The group bone
 *  gets T(HubBoneCm) Qsteer(SteerAxis, SteerRad) T(-HubBoneCm) plus TravelCm along SteerAxis (suspension); each part bone gets
 *  T(HubCm) Qspin(Axle, SpinRad) T(-HubCm) in its own space (SpinRad = the SHOWN, strobe-capped angle). UncRad (the UNCAPPED
 *  physical angle) is never shown: the post-pass applies it to a copy of the part bone and reads the angle back for the log */
struct FRJWheelPose
{
	FName Bone;                     // the wheel group bone (steer, travel)
	float SpinRad = 0.f;            // shown rotation about each part's axle (rad, wrapped)
	float UncRad = 0.f;             // uncapped physical rotation (rad, wrapped; readback only)
	float SteerRad = 0.f;           // steer angle about the steer axis (rad; + = the wheel's front toward the car's right)
	float TravelCm = 0.f;           // suspension travel along the steer axis (cm, + = up toward the body)
	FVector HubBoneCm = FVector::ZeroVector;     // hub in the group bone's space
	FVector Axis = FVector(1.f, 0.f, 0.f);       // axle in the group bone's space (gap readback)
	FVector SteerAxis = FVector(0.f, 0.f, 1.f);  // steer axis in the group bone's space
	TArray<FRJWheelPartPose> Parts; // the part bones of the VISIBLE stages
};

/** Lambo phase 2A2: what the wheel post-pass did (component space of the leader mesh), read back on the game thread */
struct FRJWheelOut
{
	FVector Hub0CS = FVector::ZeroVector;    // the hub before steer and travel (the ground trace starts here)
	FVector HubCS = FVector::ZeroVector;     // the hub after steer and travel (the gap readback)
	FVector AxleCS = FVector(1.f, 0.f, 0.f); // the axle after steer
	FVector UpCS = FVector(0.f, 0.f, 1.f);   // the steer axis
	float ShownDeg = 0.f;   // the first part bone's posed angle about its axle, read back from its transforms (deg, wrapped)
	float UncDeg = 0.f;     // the same read back from the uncapped copy (deg, wrapped)
	float UncInDeg = 0.f;   // the uncapped input it was built from (deg, wrapped)
	float SteerDeg = 0.f;   // the group bone's posed turn about the component up axis, read back (deg, + = right)
	float HubDriftCm = 0.f; // worst move of a part's own hub under its spin (0 = no orbit)
	bool bValid = false;
};

/** Per-frame inputs from the character (SPEC 3). Everything in the LEADER mesh's component space (robot faces +Y). */
struct FRJPoseInput
{
	FRJPoseLayer A, B;          // pose = blend(A, B, Alpha); Alpha = 1 -> B only (crossfades and walk/run blends)
	float Alpha = 1.f;
	FQuat Lean = FQuat::Identity;   // rotation of `body` about `root` (the ground point at the component origin)
	FVector BodyOffset = FVector::ZeroVector;   // extra body translation (footfall dip, IK pelvis drop)
	bool bFootIK = false;
	float FootIKAlpha = 0.f;
	float GroundOffsetL = 0.f;  // cm along component Z: ground under the left foot relative to the root plane
	float GroundOffsetR = 0.f;
	FVector FootLockL = FVector::ZeroVector;   // component-space horizontal correction of a planted foot (stance lock)
	FVector FootLockR = FVector::ZeroVector;
	// ---- P44-combat: upper-body layer, TORSO twist, procedural punch fallback, parts burst (cpp_combat) ----
	/** a clip sampled for the upper body only (the TORSO subtree: arms, hands, HEAD; legs, body, root untouched) */
	FRJPoseLayer Upper;
	float UpperAlpha = 0.f;
	/** 0..1: the Upper clip also drives the legs / body (full-body punches when standing; never root) */
	float UpperFull = 0.f;
	/** P45: the Upper clip leaves the LEFT arm (UPPERARM_L subtree) on the base pose (A_ShootAim_R: its left guard fist beside
	 *  the head read as a waving open hand; the left arm keeps the run / idle swing while the right arm aims) */
	bool bUpperKeepLeftArm = false;
	/** procedural yaw of TORSO about the component up axis (deg; aim twist, melee wind-up); never a roll (J2) */
	float TorsoTwistYaw = 0.f;
	/** extra TORSO pitch / roll kick (deg, + pitch = forward; hurt flinch, recoil) */
	FVector2D TorsoKick = FVector2D::ZeroVector;
	/** right-arm aim (the blaster arm): 0..1 weight that points UPPERARM_R / FOREARM_R along AimDirCS (no ShootAim clip) */
	float ArmAimW = 0.f;
	FVector AimDirCS = FVector(0.f, 1.f, 0.f);
	/** procedural punch (no punch clips): weight 0..1 of the fist extension, side +1 = right arm, -1 = left, kind 0 jab /
	 *  1 cross / 2 hook (wider arc) */
	float PunchW = 0.f;
	float PunchSide = 1.f;
	int32 PunchKind = 0;
	/** parts burst (death): seconds since the burst (< 0 = none), seed, outward speed range (cm/s) */
	float BurstT = -1.f;
	uint32 BurstSeed = 0;
	FVector2D BurstSpeed = FVector2D(800.f, 2500.f);
	FVector BurstGravityCS = FVector(0.f, 0.f, -980.f);
	float BurstFloorCS = -1e6f;   // parts stop at this component-space height (the ground under the death)
	// ---- P44-combat end ----
	// ---- P46-anim: one continuous locomotion blend (Idle <-> Walk <-> Run) and crossfades out of it ----
	/** layer B is the weighted blend of Loco[0..2] (Idle, Walk, Run; LocoW sums to 1) instead of the B clip (B still names the
	 *  dominant clip for logs) */
	bool bLocoB = false;
	FRJPoseLayer Loco[3];
	float LocoW[3] = { 0.f, 0.f, 0.f };
	/** layer A is the weighted blend of LocoA[0..2] (a crossfade that starts from a mixed locomotion pose) */
	bool bLocoA = false;
	FRJPoseLayer LocoA[3];
	float LocoAW[3] = { 0.f, 0.f, 0.f };
	/** an upper clip that was cut, fading out under the current one (set by URJAnimInstance, not the character) */
	FRJPoseLayer UpperOut;
	float UpperOutAlpha = 0.f, UpperOutFull = 0.f;
	bool bUpperOutKeepLeft = false;
	// FootLockL / FootLockR .Z (component space) now lifts the foot effector (settle steps); X / Y stay the stance lock offset
	/** a locked foot's world target (XY), resolved at evaluation against this frame's mesh transform (no one-frame lag at a heel
	 *  strike); its offset from the clip foot is capped at LockCap and weighted by LockA. Unlocked = FootLockL/R offsets (fading) */
	bool bLockWorld[2] = { false, false };
	FVector LockWorld[2] = { FVector::ZeroVector, FVector::ZeroVector };
	float LockA[2] = { 0.f, 0.f };
	float LockCap = 60.f;
	/** the frame a lock engages: the foot keeps its offset path and the proxy captures where it is shown (the exact world target) */
	bool bLockCapture[2] = { false, false };
	// ---- P46-anim end ----
	/** P46-repair (critic_controls "the run still visibly rocks left and right": the run clip rolls the chest +-10 deg each stride):
	 *  0..1 share of the TORSO's roll about the facing axis (the shoulder line against level) that is taken out (the run's weight
	 *  x (1 - RunTorsoRollScale)); the legs keep their transforms */
	float TorsoRollCut = 0.f;
	// ---- P47-crash: the crash fall's limb dynamics (ARJCharacter::CrashP47Air). Each limb root (UPPERARM_L, UPPERARM_R, THIGH_L,
	// THIGH_R) turns so its root -> end (HAND / FOOT) direction moves from the clip's toward CrashLimbDirCS[i] (component space)
	// by CrashLimbW (0 = the clip only); the elbow / knee keep the clip's bend ----
	float CrashLimbW = 0.f;
	FVector CrashLimbDirCS[4] = { FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector };
	// ---- P47-crash end ----
	/** Lambo phase 1: wheel pose input, INERT (NumWheels 0 = no wheels: the jet's path is untouched; the wheel post-pass is
	 *  phase 2, B2) */
	FRJWheelPose Wheels[4];
	int32 NumWheels = 0;
	/** Lambo phase 2A2: the game frame this input was filled on (echoed by the readback) */
	uint64 WheelFrame = 0;
};

/** Native proxy (no AnimBP): samples up to two clips, pins `root` at the component origin, applies lean/dip about root
 *  and two-bone foot IK on THIGH/SHIN/FOOT toward the ground. */
USTRUCT()
struct FRJAnimProxy : public FAnimInstanceProxy
{
	GENERATED_BODY()
	FRJAnimProxy() {}
	FRJAnimProxy(UAnimInstance* In) : FAnimInstanceProxy(In) {}
	virtual bool Evaluate(FPoseContext& Output) override;

	FRJPoseInput In;
	// ---- P46-anim: pose log (rules 23 / 24). Set on the game thread at the update: mesh -> capsule and capsule -> world; written by
	// Evaluate: capsule-space then world body, FOOT_L, FOOT_R, HAND_L, HAND_R of the evaluated pose ----
	bool bLogWanted = false;
	FTransform LogMeshToCap = FTransform::Identity;
	FTransform LogCapToWorld = FTransform::Identity;
	FTransform MeshToWorldNow = FTransform::Identity;   // the mesh component transform at this frame's update (locked feet)
	FVector LogOut[10];
	bool bLogOut = false;
	/** the clip's FOOT_L / FOOT_R in component space before the foot IK (the stance lock's reference) */
	FVector ClipFootCS[2];
	bool bClipFeetSet = false, bClipFeetOut = false;
	/** the horizontal lock offset each foot got at the last evaluation (component space; the fade-out starts from it) */
	FVector LockUsedCS[2];
	FVector LockCapturedW[2];
	bool bLockCaptured[2] = { false, false };
	/** Lambo phase 2A2: the wheel post-pass readback (game thread reads the last evaluation's) */
	FRJWheelOut WheelOut[4];
	FTransform WheelMeshToWorld = FTransform::Identity;   // the mesh transform of that evaluation's update
	uint64 WheelOutFrame = 0;
	bool bWheelOut = false;
private:
	void WheelPostPass(FCSPose<FCompactPose>& CS, const FBoneContainer& BC);
	bool EvaluatePose(FPoseContext& Output);
	void SampleBlend(const FRJPoseLayer* L, const float* W, FPoseContext& Out);
	// ---- P46-anim end ----
};

UCLASS(Transient, NotBlueprintable)
class ROBOTJETWORLD_API URJAnimInstance : public UAnimInstance
{
	GENERATED_BODY()
public:
	/** set every frame by ARJCharacter before the mesh ticks */
	FRJPoseInput Pose;

	static const FName RootBone, BodyBone, TorsoBone;
	static const FName ThighL, ShinL, FootL, ThighR, ShinR, FootR, IkFootL, IkFootR;
	// P44-combat
	static const FName UpperArmL, ForeArmL, HandL, UpperArmR, ForeArmR, HandR, HeadBone;
	// P46-anim: the last evaluated pose's log points / pre-IK clip feet (game thread; see FRJAnimProxy)
	bool bWantPoseLog = false;
	float UpperFullS = 0.f;   // the rate-limited leg weight (alpha x UpperFull) of the upper clip
	FRJPoseLayer LastUpper, OutUpper;
	float LastUpperA = 0.f, LastUpperFull = 0.f, OutUpperA = 0.f, OutUpperFull = 0.f;
	bool bLastKeepLeft = false, bOutKeepLeft = false;
	float UpperAge = 0.f;            // P46-repair: seconds the current upper clip has been shown
	bool bUpperMidEntry = false;     // P46-repair: it entered past its start (eased in)
	bool LastPoseLog(FVector* Out10);
	bool LastClipFeetCS(FVector& L, FVector& R);
	FVector LastLockUsedCS(int32 Side);
	bool LastLockCaptured(int32 Side, FVector& OutW);
	/** Lambo phase 2A2: the last wheel post-pass readback (false before the first one) */
	bool LastWheelOut(FRJWheelOut* Out4, FTransform& MeshToWorld, uint64& Frame);
protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;
};
