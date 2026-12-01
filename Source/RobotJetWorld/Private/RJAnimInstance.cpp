#include "RJAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "Animation/AnimNodeBase.h"
#include "TwoBoneIK.h"
#include "RJCarCharacter.h"

const FName URJAnimInstance::RootBone(TEXT("root"));
const FName URJAnimInstance::BodyBone(TEXT("body"));
const FName URJAnimInstance::TorsoBone(TEXT("TORSO"));
const FName URJAnimInstance::ThighL(TEXT("THIGH_L"));
const FName URJAnimInstance::ShinL(TEXT("SHIN_L"));
const FName URJAnimInstance::FootL(TEXT("FOOT_L"));
const FName URJAnimInstance::ThighR(TEXT("THIGH_R"));
const FName URJAnimInstance::ShinR(TEXT("SHIN_R"));
const FName URJAnimInstance::FootR(TEXT("FOOT_R"));
const FName URJAnimInstance::IkFootL(TEXT("ik_foot_l"));
const FName URJAnimInstance::IkFootR(TEXT("ik_foot_r"));
// P44-combat
const FName URJAnimInstance::UpperArmL(TEXT("UPPERARM_L"));
const FName URJAnimInstance::ForeArmL(TEXT("FOREARM_L"));
const FName URJAnimInstance::HandL(TEXT("HAND_L"));
const FName URJAnimInstance::UpperArmR(TEXT("UPPERARM_R"));
const FName URJAnimInstance::ForeArmR(TEXT("FOREARM_R"));
const FName URJAnimInstance::HandR(TEXT("HAND_R"));
const FName URJAnimInstance::HeadBone(TEXT("HEAD"));

// P44-combat: is compact bone I in the subtree of Top (Top included)?
static bool InSubtree(const FBoneContainer& BC, FCompactPoseBoneIndex I, FCompactPoseBoneIndex Top)
{
	for (FCompactPoseBoneIndex B = I; B.IsValid(); B = BC.GetParentBoneIndex(B)) if (B == Top) return true;
	return false;
}
static uint32 Hash32(uint32 X) { X ^= X >> 16; X *= 0x7feb352dU; X ^= X >> 15; X *= 0x846ca68bU; X ^= X >> 16; return X; }
static float Rnd01(uint32 Seed, uint32 I, uint32 K) { return float(Hash32(Seed ^ (I * 9781u + K * 6271u + 1u)) & 0xFFFFFF) / float(0xFFFFFF); }

FAnimInstanceProxy* URJAnimInstance::CreateAnimInstanceProxy()
{
	return new FRJAnimProxy(this);
}

static void SampleLayer(const FRJPoseLayer& L, FPoseContext& Ctx)
{
	if (!L.Seq) { Ctx.ResetToRefPose(); return; }
	FAnimationPoseData Data(Ctx);
	const float T = FMath::Clamp(L.Time, 0.f, L.Seq->GetPlayLength());
	L.Seq->GetAnimationPose(Data, FAnimExtractContext(double(T), false, FDeltaTimeRecord(), L.bLoop));
}

void URJAnimInstance::NativeUpdateAnimation(float Dt)
{
	Super::NativeUpdateAnimation(Dt);
	FRJAnimProxy& Px = GetProxyOnGameThread<FRJAnimProxy>();
	// Lambo phase 2A2: the car fills its wheel pose here, after this frame's movement step (the mesh ticks after the movement
	// component), so the posed wheel angles are the angles of this frame's CSV row; the jet is no ARJCarCharacter (NumWheels 0)
	if (ARJCarCharacter* Car = Cast<ARJCarCharacter>(GetOwningActor())) { Car->FillWheelPose(Pose); Pose.WheelFrame = GFrameCounter; }
	// P46-anim: the last evaluation's log points (that evaluation finished before this update), then this frame's transforms
	Px.In = Pose;
	// P46-anim (rule 23): an upper clip that is cut (the next punch of a combo starts at alpha 0, an abrupt end) does not vanish in
	// one frame: it keeps playing as an outgoing layer that fades at 7 per s; the same clip's alpha drops at most 7 per s
	{
		// (the same one-shot clip restarted from its start = a cut too: a second hit restarts the hurt flinch)
		const bool bSame = Pose.Upper.Seq && Pose.Upper.Seq == LastUpper.Seq && (Pose.Upper.bLoop || Pose.Upper.Time >= LastUpper.Time - 0.02f);
		if (!bSame && LastUpper.Seq && LastUpperA > 0.05f && (!OutUpper.Seq || LastUpperA >= OutUpperA))
		{
			OutUpper = LastUpper; OutUpperA = LastUpperA; OutUpperFull = LastUpperFull; bOutKeepLeft = bLastKeepLeft;
		}
		if (OutUpper.Seq && Dt > 0.f) { OutUpper.Time += Dt; OutUpperA = FMath::Max(OutUpperA - 7.f * Dt, 0.f); if (OutUpperA <= 0.f) OutUpper = FRJPoseLayer(); }
		float ShownA = FMath::Clamp(Pose.UpperAlpha, 0.f, 1.f);
		if (bSame && Dt > 0.f) ShownA = FMath::Max(ShownA, LastUpperA - 7.f * Dt);
		// P46-repair (rule 23, v9 first_minutes t 11.32: a hurt flinch shown from mid-clip at 0.85 the frame the combo ended, the
		// hands 132 cm in one frame): a NEW clip that enters past its start (or a loop entered at a high alpha) eases in over
		// 0.2 s; a punch / flinch from its own start keeps its own ramp
		if (!bSame) { UpperAge = 0.f; bUpperMidEntry = Pose.Upper.Seq && (Pose.Upper.Time > 0.04f || Pose.Upper.bLoop) && ShownA > 0.1f; }
		else UpperAge += FMath::Max(Dt, 0.f);
		if (bUpperMidEntry) { const float x = FMath::Clamp(UpperAge / 0.2f, 0.f, 1.f); ShownA = FMath::Min(ShownA, x * x * (3.f - 2.f * x)); if (x >= 1.f) bUpperMidEntry = false; }
		Px.In.UpperAlpha = Pose.Upper.Seq ? ShownA : 0.f;
		Px.In.UpperOut = OutUpper; Px.In.UpperOutAlpha = OutUpperA; Px.In.UpperOutFull = OutUpperFull; Px.In.bUpperOutKeepLeft = bOutKeepLeft;
		LastUpper = Pose.Upper; LastUpperA = Pose.Upper.Seq ? ShownA : 0.f; LastUpperFull = Pose.UpperFull; bLastKeepLeft = Pose.bUpperKeepLeftArm;
	}
	// P46-anim (rule 23): the full-body share of an upper-body clip (punch legs when standing) moves <= 8 per s: a lunge that starts
	// at speed in one frame no longer switches the legs from the punch stance to the locomotion in that frame
	// (the LEG weight = shown alpha x UpperFull moves <= 6 per s: a punch whose alpha rises in 0.06 s no longer swings the legs
	// from the last stance to its own in four frames)
	{
		const float A = Px.In.UpperAlpha;
		const float Want = A * FMath::Clamp(Pose.UpperFull, 0.f, 1.f);
		UpperFullS = (Pose.Upper.Seq && Dt > 0.f) ? FMath::FInterpConstantTo(UpperFullS, Want, Dt, 6.f) : Want;
		Px.In.UpperFull = A > 0.001f ? FMath::Clamp(UpperFullS / A, 0.f, 1.f) : 0.f;
	}
	if (const USkeletalMeshComponent* SKm = GetSkelMeshComponent()) Px.MeshToWorldNow = SKm->GetComponentTransform();
	Px.bLogWanted = bWantPoseLog;
	if (bWantPoseLog)
	{
		const USkeletalMeshComponent* SK = GetSkelMeshComponent();
		const AActor* Own = GetOwningActor();
		const USceneComponent* Root = Own ? Own->GetRootComponent() : nullptr;
		if (SK && Root)
		{
			Px.LogCapToWorld = Root->GetComponentTransform();
			Px.LogMeshToCap = SK->GetComponentTransform().GetRelativeTransform(Px.LogCapToWorld);
		}
		else Px.bLogWanted = false;
	}
}

// P46-anim: the last evaluation's outputs, read on the game thread (that evaluation is complete before the next actor tick)
bool URJAnimInstance::LastClipFeetCS(FVector& L, FVector& R)
{
	FRJAnimProxy& Px = GetProxyOnGameThread<FRJAnimProxy>();
	if (!Px.bClipFeetOut) return false;
	L = Px.ClipFootCS[0]; R = Px.ClipFootCS[1];
	return true;
}

bool URJAnimInstance::LastLockCaptured(int32 Side, FVector& OutW)
{
	FRJAnimProxy& Px = GetProxyOnGameThread<FRJAnimProxy>();
	if (!Px.bLockCaptured[Side & 1]) return false;
	OutW = Px.LockCapturedW[Side & 1];
	return true;
}

FVector URJAnimInstance::LastLockUsedCS(int32 Side)
{
	return GetProxyOnGameThread<FRJAnimProxy>().LockUsedCS[Side & 1];
}

bool URJAnimInstance::LastWheelOut(FRJWheelOut* Out4, FTransform& MeshToWorld, uint64& Frame)
{
	FRJAnimProxy& Px = GetProxyOnGameThread<FRJAnimProxy>();
	if (!Px.bWheelOut) return false;
	for (int32 i = 0; i < 4; ++i) Out4[i] = Px.WheelOut[i];
	MeshToWorld = Px.WheelMeshToWorld;
	Frame = Px.WheelOutFrame;
	return true;
}

// Lambo phase 2A2 (SPEC_LAMBO 2.7, 3.1, 3.10 Pose): the wheel post-pass. Each wheel GROUP bone: steer about its steer axis
// through the hub, plus the suspension travel along that axis (children follow); then each listed PART bone of the visible
// stages spins about its OWN hub and axle (stage_hubs), so a swap's outgoing and incoming wheels each turn in place. The
// readback (WheelOut) is measured from the bone transforms before / after, never copied from the input.
static float TwistDeg(const FQuat& Q, const FVector& Axis)
{
	const FVector V(Q.X, Q.Y, Q.Z);
	const double A = 2.0 * FMath::Atan2(double(FVector::DotProduct(V, Axis)), double(Q.W));
	return float(FMath::RadiansToDegrees(FMath::UnwindRadians(A)));
}

void FRJAnimProxy::WheelPostPass(FCSPose<FCompactPose>& CS, const FBoneContainer& BC)
{
	auto ToIdx = [&BC](FName N) -> FCompactPoseBoneIndex
	{
		const int32 M = BC.GetPoseBoneIndexForBoneName(N);
		return M == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(M));
	};
	const int32 N = FMath::Min(In.NumWheels, 4);
	for (int32 i = 0; i < N; ++i)
	{
		const FRJWheelPose& W = In.Wheels[i];
		FRJWheelOut& O = WheelOut[i];
		O = FRJWheelOut();
		const FCompactPoseBoneIndex G = ToIdx(W.Bone);
		if (!G.IsValid()) continue;
		const FVector Ax = W.SteerAxis.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
		const FTransform T0 = CS.GetComponentSpaceTransform(G);
		O.Hub0CS = T0.TransformPosition(W.HubBoneCm);
		const FQuat Qs(Ax, W.SteerRad);
		const FTransform Dg(Qs, W.HubBoneCm - Qs.RotateVector(W.HubBoneCm) + Ax * W.TravelCm);
		FTransform T1 = Dg * T0;
		T1.NormalizeRotation();
		{
			TArray<FBoneTransform> One; One.Add(FBoneTransform(G, T1));
			CS.SafeSetCSBoneTransforms(One);
		}
		const FTransform T1s = CS.GetComponentSpaceTransform(G);
		O.HubCS = T1s.TransformPosition(W.HubBoneCm);
		O.AxleCS = T1s.TransformVectorNoScale(W.Axis.GetSafeNormal());
		O.UpCS = T1s.TransformVectorNoScale(Ax);
		{
			const FVector A0 = T0.TransformVectorNoScale(W.Axis.GetSafeNormal()), A1 = O.AxleCS;
			const FVector A0h(A0.X, A0.Y, 0.f), A1h(A1.X, A1.Y, 0.f);
			O.SteerDeg = FMath::RadiansToDegrees(FMath::Atan2(FVector::CrossProduct(A0h, A1h).Z, FVector::DotProduct(A0h, A1h)));
		}
		bool bFirst = true;
		for (const FRJWheelPartPose& P : W.Parts)
		{
			const FCompactPoseBoneIndex Pi = ToIdx(P.Bone);
			if (!Pi.IsValid()) continue;
			const FVector A = P.Axle.GetSafeNormal(UE_SMALL_NUMBER, FVector(1.f, 0.f, 0.f));
			const FTransform P0 = CS.GetComponentSpaceTransform(Pi);
			const FQuat Q(A, W.SpinRad), Qu(A, W.UncRad);
			FTransform P1 = FTransform(Q, P.HubCm - Q.RotateVector(P.HubCm)) * P0;
			const FTransform Pu = FTransform(Qu, P.HubCm - Qu.RotateVector(P.HubCm)) * P0;
			P1.NormalizeRotation();
			O.HubDriftCm = FMath::Max(O.HubDriftCm, float(FVector::Dist(P1.TransformPosition(P.HubCm), P0.TransformPosition(P.HubCm))));
			if (bFirst)
			{
				bFirst = false;
				O.ShownDeg = TwistDeg((P0.GetRotation().Inverse() * P1.GetRotation()).GetNormalized(), A);
				O.UncDeg = TwistDeg((P0.GetRotation().Inverse() * Pu.GetRotation()).GetNormalized(), A);
				O.UncInDeg = float(FMath::RadiansToDegrees(FMath::UnwindRadians(double(W.UncRad))));
			}
			TArray<FBoneTransform> One; One.Add(FBoneTransform(Pi, P1));
			CS.SafeSetCSBoneTransforms(One);
		}
		O.bValid = true;
	}
	WheelMeshToWorld = MeshToWorldNow;
	WheelOutFrame = In.WheelFrame;
	bWheelOut = true;
}

bool URJAnimInstance::LastPoseLog(FVector* Out7)
{
	FRJAnimProxy& Px = GetProxyOnGameThread<FRJAnimProxy>();
	if (!Px.bLogOut) return false;
	for (int32 i = 0; i < 10; ++i) Out7[i] = Px.LogOut[i];
	return true;
}

// P46-anim: a weighted blend of up to three clips (the locomotion: Idle, Walk, Run) into Out
void FRJAnimProxy::SampleBlend(const FRJPoseLayer* L, const float* W, FPoseContext& Out)
{
	float Acc = 0.f;
	bool bAny = false;
	for (int32 i = 0; i < 3; ++i)
	{
		if (!L[i].Seq || W[i] <= 1e-4f) continue;
		if (!bAny) { SampleLayer(L[i], Out); Acc = W[i]; bAny = true; continue; }
		FPoseContext Ctx(this);
		SampleLayer(L[i], Ctx);
		FAnimationPoseData OD(Out), CD(Ctx);
		// Out = Out * W1 + Ctx * (1 - W1) with W1 = the accumulated share (UE 5.9: pose one = the in-place output)
		FAnimationRuntime::BlendTwoPosesTogetherInPlace(OD, CD, Acc / (Acc + W[i]));
		Acc += W[i];
	}
	if (!bAny) Out.ResetToRefPose();
}

bool FRJAnimProxy::Evaluate(FPoseContext& Output)
{
	bClipFeetSet = false;
	LockUsedCS[0] = LockUsedCS[1] = FVector::ZeroVector;
	bLockCaptured[0] = bLockCaptured[1] = false;
	const bool bRet = EvaluatePose(Output);
	// P46-anim: no foot IK this frame: the evaluated feet are the clip's
	if (!bClipFeetSet)
	{
		const FBoneContainer& BC = Output.Pose.GetBoneContainer();
		const int32 Ml = BC.GetPoseBoneIndexForBoneName(URJAnimInstance::FootL), Mr = BC.GetPoseBoneIndexForBoneName(URJAnimInstance::FootR);
		if (Ml != INDEX_NONE && Mr != INDEX_NONE)
		{
			FCSPose<FCompactPose> CS;
			CS.InitPose(Output.Pose);
			ClipFootCS[0] = CS.GetComponentSpaceTransform(BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(Ml))).GetLocation();
			ClipFootCS[1] = CS.GetComponentSpaceTransform(BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mr))).GetLocation();
			bClipFeetSet = true;
		}
	}
	bClipFeetOut = bClipFeetSet;
	// P46-anim: pose log (rules 23 / 24): capsule-space body / feet / hands and world feet of the pose just evaluated
	if (bLogWanted)
	{
		const FBoneContainer& BC = Output.Pose.GetBoneContainer();
		static const FName Names[5] = { URJAnimInstance::BodyBone, URJAnimInstance::FootL, URJAnimInstance::FootR, URJAnimInstance::HandL, URJAnimInstance::HandR };
		FCSPose<FCompactPose> CS;
		CS.InitPose(Output.Pose);
		bool bOk = true;
		for (int32 k = 0; k < 5; ++k)
		{
			const int32 M = BC.GetPoseBoneIndexForBoneName(Names[k]);
			if (M == INDEX_NONE) { bOk = false; break; }
			const FVector Pm = CS.GetComponentSpaceTransform(BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(M))).GetLocation();
			LogOut[k] = LogMeshToCap.TransformPosition(Pm);
			LogOut[5 + k] = LogCapToWorld.TransformPosition(LogOut[k]);
		}
		bLogOut = bOk;
	}
	return bRet;
}

bool FRJAnimProxy::EvaluatePose(FPoseContext& Output)
{
	// ---- sample ----
	// P46-anim: B may be the weighted locomotion blend, A the locomotion blend a crossfade started from
	const bool bUseA = (In.bLocoA || In.A.Seq != nullptr) && In.Alpha < 1.f;
	if (In.bLocoB) SampleBlend(In.Loco, In.LocoW, Output);
	else SampleLayer(In.B, Output);
	if (bUseA)
	{
		FPoseContext ACtx(this);
		if (In.bLocoA) SampleBlend(In.LocoA, In.LocoAW, ACtx);
		else SampleLayer(In.A, ACtx);
		FAnimationPoseData OutData(Output);
		FAnimationPoseData AData(ACtx);
		// P45: UE 5.9 BlendTwoPosesTogetherInPlace(PoseOne, PoseTwo, WeightOfPoseOne): Out = PoseOne * W + PoseTwo * (1 - W).
		// PoseOne is Output (= layer B), so W = weight of B = Alpha (v1-P44 passed 1 - Alpha: every crossfade and walk/run
		// blend ran backwards, e.g. the run start showed idle for ~1 s while the capsule already ran)
		FAnimationRuntime::BlendTwoPosesTogetherInPlace(OutData, AData, FMath::Clamp(In.Alpha, 0.f, 1.f));
	}
	// P44-combat: the upper-body layer (TORSO subtree; legs, body, root keep the base pose).
	// P45: THIGH_L / THIGH_R are children of TORSO on this skeleton (the film rig), so the old "TORSO subtree" blend also put the
	// clip's standing legs over the run (hip fire while running = legs frozen in A_ShootAim_R's idle stance, the capsule gliding).
	// Now the legs get UpperFull only, and each thigh is re-expressed under the blended TORSO so its pose relative to `body` is the
	// base pose's (blended toward the clip's thigh by UpperFull).
	auto ApplyUpper = [&](const FRJPoseLayer& UL, float UAlpha, float UFull, bool bKeepLeft)
	{
		if (!UL.Seq || UAlpha <= 0.001f) return;
		const FBoneContainer& UBC = Output.Pose.GetBoneContainer();
		auto UIdx = [&UBC](FName N) -> FCompactPoseBoneIndex
		{
			const int32 M = UBC.GetPoseBoneIndexForBoneName(N);
			return M == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : UBC.MakeCompactPoseIndex(FMeshPoseBoneIndex(M));
		};
		const FCompactPoseBoneIndex TopI = UIdx(URJAnimInstance::TorsoBone);
		if (TopI.IsValid())
		{
			const FCompactPoseBoneIndex ThL = UIdx(URJAnimInstance::ThighL), ThR = UIdx(URJAnimInstance::ThighR);
			const FCompactPoseBoneIndex ArmL = bKeepLeft ? UIdx(URJAnimInstance::UpperArmL) : FCompactPoseBoneIndex(INDEX_NONE);
			const FTransform TorsoBase = Output.Pose[TopI];
			const FTransform ThLBase = ThL.IsValid() ? Output.Pose[ThL] : FTransform::Identity;
			const FTransform ThRBase = ThR.IsValid() ? Output.Pose[ThR] : FTransform::Identity;
			FPoseContext UCtx(this);
			SampleLayer(UL, UCtx);
			const float W = FMath::Clamp(UAlpha, 0.f, 1.f);
			const float Full = FMath::Clamp(UFull, 0.f, 1.f);
			const float WFull = W * Full;
			for (FCompactPoseBoneIndex I : Output.Pose.ForEachBoneIndex())
			{
				float Wi;
				if (I.GetInt() == 0) Wi = 0.f;
				else if ((ThL.IsValid() && InSubtree(UBC, I, ThL)) || (ThR.IsValid() && InSubtree(UBC, I, ThR))) Wi = WFull;
				else if (InSubtree(UBC, I, TopI)) Wi = (ArmL.IsValid() && InSubtree(UBC, I, ArmL)) ? 0.f : W;
				else Wi = WFull;
				if (Wi <= 0.f) continue;
				FTransform R; R.Blend(Output.Pose[I], UCtx.Pose[I], Wi);
				Output.Pose[I] = R;
			}
			// the thighs under the new TORSO: base pose relative to `body` (ThighLocal' * Torso' = ThighBase * TorsoBase), toward the
			// clip's own thigh by UpperFull
			auto FixThigh = [&](FCompactPoseBoneIndex Th, const FTransform& ThBase)
			{
				if (!Th.IsValid() || UBC.GetParentBoneIndex(Th) != TopI) return;
				FTransform Comp = (ThBase * TorsoBase).GetRelativeTransform(Output.Pose[TopI]);
				Comp.NormalizeRotation();
				// P46-anim: toward the clip's thigh by the layer's own weight x UpperFull (P45 used UpperFull alone: a punch starting at
				// alpha 0 snapped both thighs to the clip in one frame, a 2-3 m foot jump; rule 23)
				FTransform R; R.Blend(Comp, UCtx.Pose[Th], WFull);
				Output.Pose[Th] = R;
			};
			FixThigh(ThL, ThLBase);
			FixThigh(ThR, ThRBase);
		}
	};
	// P46-anim: an upper clip that was cut (a punch -> the next punch, an abrupt end) blends out under the new one
	ApplyUpper(In.UpperOut, In.UpperOutAlpha, In.UpperOutFull, In.bUpperOutKeepLeft);
	ApplyUpper(In.Upper, In.UpperAlpha, In.UpperFull, In.bUpperKeepLeftArm);

	const FBoneContainer& BC = Output.Pose.GetBoneContainer();
	auto ToIdx = [&BC](FName N) -> FCompactPoseBoneIndex
	{
		const int32 M = BC.GetPoseBoneIndexForBoneName(N);
		return M == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(M));
	};
	const FCompactPoseBoneIndex RootI = ToIdx(URJAnimInstance::RootBone);
	const FCompactPoseBoneIndex BodyI = ToIdx(URJAnimInstance::BodyBone);
	if (!RootI.IsValid()) return true;   // placeholder skeleton

	// ---- root pinned at the component origin (translation only; the carrier's travel is the capsule's) ----
	Output.Pose[RootI].SetTranslation(FVector::ZeroVector);

	const bool bLean = !In.Lean.Equals(FQuat::Identity, 1e-5) || !In.BodyOffset.IsNearlyZero(0.01);
	const bool bLock = !In.FootLockL.IsNearlyZero(0.1) || !In.FootLockR.IsNearlyZero(0.1) || In.bLockWorld[0] || In.bLockWorld[1];
	// P46-anim: the IK also runs while its weight fades out after the take-off (its ground terms ease out instead of vanishing)
	const bool bIK = ((In.FootIKAlpha > 0.01f && (In.bFootIK || FMath::Abs(In.GroundOffsetL) + FMath::Abs(In.GroundOffsetR) > 0.5f)) || bLock) && BodyI.IsValid();
	// P44-combat: TORSO twist / kick, the blaster arm, the procedural punch, the parts burst
	const bool bP44 = FMath::Abs(In.TorsoTwistYaw) > 0.05f || !In.TorsoKick.IsNearlyZero(0.05f) || In.ArmAimW > 0.001f || In.PunchW > 0.001f || In.BurstT >= 0.f;
	const bool bRollCut = In.TorsoRollCut > 0.01f;   // P46-repair
	const bool bCrashLimbs = In.CrashLimbW > 0.001f;   // P47-crash
	const bool bWheels = In.NumWheels > 0;   // Lambo phase 1: gated on wheels (the jet: none); the post-pass (2A2) runs last
	if (!bLean && !bIK && !bP44 && !bRollCut && !bCrashLimbs && !bWheels) return true;

	FCSPose<FCompactPose> CS;
	CS.InitPose(Output.Pose);

	// ---- lean / dip: rotate `body` about root (= component origin), then offset ----
	float Drop = 0.f;
	// P46-anim: the ground terms fade with the IK weight; in the air the character eases the offsets to 0 (a stance lock fading out
	// in the air no longer pulls the feet to the ground, and the take-off no longer drops the IK body offset in one frame)
	const float GroundA = In.FootIKAlpha;
	if (bIK) Drop = FMath::Min3(In.GroundOffsetL, In.GroundOffsetR, 0.f) * GroundA;
	if (BodyI.IsValid() && (bLean || Drop != 0.f))
	{
		FTransform T = CS.GetComponentSpaceTransform(BodyI);
		T.SetLocation(In.Lean.RotateVector(T.GetLocation()) + In.BodyOffset + FVector(0.f, 0.f, Drop));
		T.SetRotation((In.Lean * T.GetRotation()).GetNormalized());
		TArray<FBoneTransform> One; One.Add(FBoneTransform(BodyI, T));
		CS.SafeSetCSBoneTransforms(One);
	}

	// ---- two-bone foot IK toward the ground under each foot ----
	if (bIK)
	{
		// P46-anim: the clip's feet before the IK (the stance lock's reference; no feedback from an IK that could not reach)
		for (int32 s = 0; s < 2; ++s)
		{
			const FCompactPoseBoneIndex Fi = ToIdx(s == 0 ? URJAnimInstance::FootL : URJAnimInstance::FootR);
			if (Fi.IsValid()) { ClipFootCS[s] = CS.GetComponentSpaceTransform(Fi).GetLocation(); bClipFeetSet = true; }
		}
		auto Leg = [&](FName Thigh, FName Shin, FName Foot, float GroundOff, FVector Lock, int32 Side)
		{
			const FCompactPoseBoneIndex A = ToIdx(Thigh), B = ToIdx(Shin), C = ToIdx(Foot);
			if (!A.IsValid() || !B.IsValid() || !C.IsValid()) return;
			FTransform TA = CS.GetComponentSpaceTransform(A);
			FTransform TB = CS.GetComponentSpaceTransform(B);
			FTransform TC = CS.GetComponentSpaceTransform(C);
			// P46-anim: a locked foot = its world target in this frame's component space (capped, weighted); the lift stays in Lock.Z
			if (In.bLockWorld[Side])
			{
				FVector D = MeshToWorldNow.InverseTransformPosition(In.LockWorld[Side]) - TC.GetLocation();
				D.Z = 0.f;
				D = D.GetClampedToMaxSize(In.LockCap) * In.LockA[Side];
				Lock.X = D.X; Lock.Y = D.Y;
			}
			LockUsedCS[Side] = FVector(Lock.X, Lock.Y, 0.f);
			if (In.bLockCapture[Side]) { LockCapturedW[Side] = MeshToWorldNow.TransformPosition(TC.GetLocation() + FVector(Lock.X, Lock.Y, 0.f)); bLockCaptured[Side] = true; }
			// the clip's foot (before the body drop) moved onto this foot's ground; the drop is already in TA/TB/TC
			// P46-anim: Lock.Z = a settle step's lift (component up)
			const FVector Effector = TC.GetLocation() + FVector(Lock.X, Lock.Y, (GroundOff - Drop) * GroundA + Lock.Z);
			if (FVector::DistSquared(Effector, TC.GetLocation()) < 0.01f) return;
			const FVector KneeDir = (TB.GetLocation() - 0.5f * (TA.GetLocation() + TC.GetLocation())).GetSafeNormal();
			const FVector JointTarget = TB.GetLocation() + (KneeDir.IsNearlyZero() ? FVector(0.f, 100.f, 0.f) : KneeDir * 100.f);
			AnimationCore::SolveTwoBoneIK(TA, TB, TC, JointTarget, Effector, false, 1.0, 1.0);
			TArray<FBoneTransform> Out;
			Out.Add(FBoneTransform(A, TA)); Out.Add(FBoneTransform(B, TB)); Out.Add(FBoneTransform(C, TC));
			CS.SafeSetCSBoneTransforms(Out);
		};
		Leg(URJAnimInstance::ThighL, URJAnimInstance::ShinL, URJAnimInstance::FootL, In.GroundOffsetL, In.FootLockL, 0);
		Leg(URJAnimInstance::ThighR, URJAnimInstance::ShinR, URJAnimInstance::FootR, In.GroundOffsetR, In.FootLockR, 1);
	}
	// ---- P46-repair: cut part of the run's chest roll (the shoulder line against level, about the facing axis = component +Y);
	// TORSO turns about its own pivot, its thigh children keep their component-space transforms (IK included) ----
	if (bRollCut)
	{
		const FCompactPoseBoneIndex TorsoI = ToIdx(URJAnimInstance::TorsoBone);
		const FCompactPoseBoneIndex SL = ToIdx(URJAnimInstance::UpperArmL), SR = ToIdx(URJAnimInstance::UpperArmR);
		if (TorsoI.IsValid() && SL.IsValid() && SR.IsValid())
		{
			FVector D = CS.GetComponentSpaceTransform(SR).GetLocation() - CS.GetComponentSpaceTransform(SL).GetLocation();
			D.Y = 0.f;   // the roll only (about the facing axis)
			if (D.SizeSquared() > 1.f)
			{
				const FVector Dn = D.GetSafeNormal();
				const FVector Lv = FVector(FMath::Sign(Dn.X) * 1.f, 0.f, 0.f);
				const float Ang = FMath::Acos(FMath::Clamp(FVector::DotProduct(Dn, Lv), -1.f, 1.f));
				const FVector Ax = FVector::CrossProduct(Dn, Lv).GetSafeNormal();
				if (Ang > 1e-4f && !Ax.IsNearlyZero())
				{
					const FQuat Q(Ax, Ang * FMath::Clamp(In.TorsoRollCut, 0.f, 1.f));
					FTransform T = CS.GetComponentSpaceTransform(TorsoI);
					T.SetRotation((Q * T.GetRotation()).GetNormalized());
					TArray<FBoneTransform> Legs;
					for (FName Th : { URJAnimInstance::ThighL, URJAnimInstance::ThighR })
					{
						const FCompactPoseBoneIndex Ti = ToIdx(Th);
						if (Ti.IsValid() && BC.GetParentBoneIndex(Ti) == TorsoI) Legs.Add(FBoneTransform(Ti, CS.GetComponentSpaceTransform(Ti)));
					}
					TArray<FBoneTransform> One; One.Add(FBoneTransform(TorsoI, T));
					CS.SafeSetCSBoneTransforms(One);
					if (Legs.Num())
					{
						Legs.Sort([](const FBoneTransform& X, const FBoneTransform& Y) { return X.BoneIndex.GetInt() < Y.BoneIndex.GetInt(); });
						CS.SafeSetCSBoneTransforms(Legs);
					}
				}
			}
		}
	}
	// ---- P44-combat (after the lean / IK: the upper body rides on them) ----
	if (bP44)
	{
		const FCompactPoseBoneIndex TorsoI = ToIdx(URJAnimInstance::TorsoBone);
		// TORSO: yaw twist about the component up axis (aim / melee), pitch / roll kick (recoil, flinch); never a roll from aim
		if (TorsoI.IsValid() && (FMath::Abs(In.TorsoTwistYaw) > 0.05f || !In.TorsoKick.IsNearlyZero(0.05f)))
		{
			FTransform T = CS.GetComponentSpaceTransform(TorsoI);
			const FQuat Q = FQuat(FVector::UpVector, FMath::DegreesToRadians(In.TorsoTwistYaw))
				* FQuat(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(-In.TorsoKick.X))
				* FQuat(FVector(0.f, 1.f, 0.f), FMath::DegreesToRadians(-In.TorsoKick.Y));
			T.SetRotation((Q * T.GetRotation()).GetNormalized());
			// P45: the thighs are TORSO's children: a waist twist / kick must not turn the legs (they ran sideways under a hip-fire
			// twist): keep their component-space transforms (IK included)
			TArray<FBoneTransform> Legs;
			for (FName Th : { URJAnimInstance::ThighL, URJAnimInstance::ThighR })
			{
				const FCompactPoseBoneIndex Ti = ToIdx(Th);
				if (Ti.IsValid() && BC.GetParentBoneIndex(Ti) == TorsoI) Legs.Add(FBoneTransform(Ti, CS.GetComponentSpaceTransform(Ti)));
			}
			TArray<FBoneTransform> One; One.Add(FBoneTransform(TorsoI, T));
			CS.SafeSetCSBoneTransforms(One);
			if (Legs.Num())
			{
				Legs.Sort([](const FBoneTransform& X, const FBoneTransform& Y) { return X.BoneIndex.GetInt() < Y.BoneIndex.GetInt(); });
				CS.SafeSetCSBoneTransforms(Legs);
			}
		}
		// an arm chain pointed along Dir by weight W: the upper arm turns shoulder->hand onto Dir, then the forearm elbow->hand
		auto PointArm = [&](FName Upper, FName Fore, FName Hand, const FVector& Dir, float W)
		{
			const FCompactPoseBoneIndex U = ToIdx(Upper), F = ToIdx(Fore), H = ToIdx(Hand);
			if (!U.IsValid() || !F.IsValid() || !H.IsValid() || W <= 0.f || Dir.IsNearlyZero()) return;
			const FVector D = Dir.GetSafeNormal();
			{
				FTransform TU = CS.GetComponentSpaceTransform(U);
				const FVector Cur = (CS.GetComponentSpaceTransform(H).GetLocation() - TU.GetLocation()).GetSafeNormal();
				if (Cur.IsNearlyZero()) return;
				const FQuat R = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(Cur, D), W);
				TU.SetRotation((R * TU.GetRotation()).GetNormalized());
				TArray<FBoneTransform> One; One.Add(FBoneTransform(U, TU));
				CS.SafeSetCSBoneTransforms(One);
			}
			{
				FTransform TF = CS.GetComponentSpaceTransform(F);
				const FVector Cur = (CS.GetComponentSpaceTransform(H).GetLocation() - TF.GetLocation()).GetSafeNormal();
				if (Cur.IsNearlyZero()) return;
				const FQuat R = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(Cur, D), W);
				TF.SetRotation((R * TF.GetRotation()).GetNormalized());
				TArray<FBoneTransform> One; One.Add(FBoneTransform(F, TF));
				CS.SafeSetCSBoneTransforms(One);
			}
		};
		if (In.ArmAimW > 0.001f)
		{
			PointArm(URJAnimInstance::UpperArmR, URJAnimInstance::ForeArmR, URJAnimInstance::HandR, In.AimDirCS, In.ArmAimW);
			// P45: the hand straight on the forearm (its reference-pose rotation relative to FOREARM_R: the fist end in line with the
			// blaster barrel), so the hand points at the target too instead of keeping the clip's / run's wrist angle
			const FCompactPoseBoneIndex F = ToIdx(URJAnimInstance::ForeArmR), H = ToIdx(URJAnimInstance::HandR);
			if (F.IsValid() && H.IsValid() && BC.GetParentBoneIndex(H) == F)
			{
				const FTransform Want = BC.GetRefPoseTransform(H) * CS.GetComponentSpaceTransform(F);
				FTransform TH = CS.GetComponentSpaceTransform(H);
				TH.SetRotation(FQuat::Slerp(TH.GetRotation(), Want.GetRotation(), FMath::Clamp(In.ArmAimW, 0.f, 1.f)).GetNormalized());
				TArray<FBoneTransform> One; One.Add(FBoneTransform(H, TH));
				CS.SafeSetCSBoneTransforms(One);
			}
		}
		if (In.PunchW > 0.001f)
		{
			// the fist toward the front (+Y) at chest height; the hook sweeps in from the side
			const bool bR = In.PunchSide >= 0.f;
			const float Side = bR ? -1.f : 1.f;   // component -X = the robot's right
			FVector D(0.08f * -Side, 1.f, 0.05f);
			if (In.PunchKind == 2) D = FVector(Side * -1.f, 0.4f, 0.1f).GetSafeNormal() * (1.f - In.PunchW) + FVector(0.05f * -Side, 1.f, 0.05f) * In.PunchW;
			PointArm(bR ? URJAnimInstance::UpperArmR : URJAnimInstance::UpperArmL, bR ? URJAnimInstance::ForeArmR : URJAnimInstance::ForeArmL,
				bR ? URJAnimInstance::HandR : URJAnimInstance::HandL, D, FMath::Clamp(In.PunchW, 0.f, 1.f));
		}
		// parts burst (death): every bone flies from where it was: outward 8-25 m/s + spin + gravity, stopped at the floor
		if (In.BurstT >= 0.f)
		{
			const int32 N = Output.Pose.GetNumBones();
			TArray<FTransform> Base; Base.SetNum(N);
			FVector Ctr = FVector::ZeroVector;
			for (FCompactPoseBoneIndex I : Output.Pose.ForEachBoneIndex()) { Base[I.GetInt()] = CS.GetComponentSpaceTransform(I); Ctr += Base[I.GetInt()].GetLocation(); }
			Ctr /= FMath::Max(N, 1);
			const float t = In.BurstT;
			TArray<FBoneTransform> All; All.Reserve(N);
			for (FCompactPoseBoneIndex I : Output.Pose.ForEachBoneIndex())
			{
				if (I.GetInt() == 0) continue;
				const uint32 Ui = uint32(I.GetInt());
				FTransform X = Base[Ui];
				FVector Out = (X.GetLocation() - Ctr).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
				const FVector Rn(Rnd01(In.BurstSeed, Ui, 1) * 2.f - 1.f, Rnd01(In.BurstSeed, Ui, 2) * 2.f - 1.f, Rnd01(In.BurstSeed, Ui, 3) * 1.5f - 0.3f);
				const FVector Dir = (Out + Rn).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
				const float Sp = FMath::Lerp(In.BurstSpeed.X, In.BurstSpeed.Y, Rnd01(In.BurstSeed, Ui, 4));
				FVector P = X.GetLocation() + Dir * Sp * t + 0.5f * In.BurstGravityCS * t * t;
				P.Z = FMath::Max(P.Z, In.BurstFloorCS);
				const FVector Ax = FVector(Rnd01(In.BurstSeed, Ui, 5) - 0.5f, Rnd01(In.BurstSeed, Ui, 6) - 0.5f, Rnd01(In.BurstSeed, Ui, 7) - 0.5f).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
				const float Spin = FMath::DegreesToRadians(FMath::Lerp(180.f, 720.f, Rnd01(In.BurstSeed, Ui, 8))) * t;
				X.SetLocation(P);
				X.SetRotation((FQuat(Ax, Spin) * X.GetRotation()).GetNormalized());
				All.Add(FBoneTransform(I, X));
			}
			CS.SafeSetCSBoneTransforms(All);
		}
	}
	// P47-crash: the crash fall's trailing limbs (the root bone turns root -> end toward the dynamics' direction; children follow)
	if (bCrashLimbs)
	{
		static const FName Roots[4] = { URJAnimInstance::UpperArmL, URJAnimInstance::UpperArmR, URJAnimInstance::ThighL, URJAnimInstance::ThighR };
		static const FName Ends[4] = { URJAnimInstance::HandL, URJAnimInstance::HandR, URJAnimInstance::FootL, URJAnimInstance::FootR };
		const float W = FMath::Clamp(In.CrashLimbW, 0.f, 1.f);
		for (int32 i = 0; i < 4; ++i)
		{
			const FCompactPoseBoneIndex R = ToIdx(Roots[i]), E = ToIdx(Ends[i]);
			if (!R.IsValid() || !E.IsValid() || In.CrashLimbDirCS[i].IsNearlyZero()) continue;
			FTransform TR = CS.GetComponentSpaceTransform(R);
			const FVector Cur = (CS.GetComponentSpaceTransform(E).GetLocation() - TR.GetLocation()).GetSafeNormal();
			if (Cur.IsNearlyZero()) continue;
			const FQuat Q = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(Cur, In.CrashLimbDirCS[i].GetSafeNormal()), W);
			TR.SetRotation((Q * TR.GetRotation()).GetNormalized());
			TArray<FBoneTransform> One; One.Add(FBoneTransform(R, TR));
			CS.SafeSetCSBoneTransforms(One);
		}
	}
	// Lambo phase 2A2: the wheel post-pass last (the jet has no wheels: never reached on its path)
	if (bWheels) WheelPostPass(CS, BC);
	FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(CS), Output.Pose);
	return true;
}
