#include "RJTransformerDef.h"
#include "RobotJetWorld.h"
#include "RJTuning.h"
#include "UObject/UnrealType.h"

URJTuning* URJTransformerDef::MakeTuning(UObject* Outer) const
{
	// lambo_phase1b (phase1_review nit): a plain transient instance with the CDO as its template (every ini value copied),
	// never a DuplicateObject of the CDO (which would carry the CDO's name / flags questions)
	URJTuning* T = NewObject<URJTuning>(Outer, NAME_None, RF_Transient, GetMutableDefault<URJTuning>());
	if (!T) return nullptr;
	UClass* Cls = URJTuning::StaticClass();
	for (const TPair<FName, float>& KV : Tuning)
	{
		FProperty* P = FindFProperty<FProperty>(Cls, KV.Key);
		void* Ptr = P ? P->ContainerPtrToValuePtr<void>(T) : nullptr;
		if (FFloatProperty* F = CastField<FFloatProperty>(P)) F->SetPropertyValue(Ptr, KV.Value);
		else if (FDoubleProperty* D = CastField<FDoubleProperty>(P)) D->SetPropertyValue(Ptr, double(KV.Value));
		else if (FIntProperty* I = CastField<FIntProperty>(P)) I->SetPropertyValue(Ptr, FMath::RoundToInt(KV.Value));
		else if (FBoolProperty* B = CastField<FBoolProperty>(P)) B->SetPropertyValue(Ptr, KV.Value != 0.f);
		else UE_LOG(LogRJ, Warning, TEXT("def %s: tuning override %s is not a float / int / bool field of URJTuning"), *GetName(), *KV.Key.ToString());
	}
	for (const TPair<FName, FVector>& KV : TuningVec)
	{
		FStructProperty* S = CastField<FStructProperty>(FindFProperty<FProperty>(Cls, KV.Key));
		void* Ptr = S ? S->ContainerPtrToValuePtr<void>(T) : nullptr;
		if (S && S->Struct == TBaseStructure<FVector>::Get()) *static_cast<FVector*>(Ptr) = KV.Value;
		else if (S && S->Struct == TBaseStructure<FVector2D>::Get()) *static_cast<FVector2D*>(Ptr) = FVector2D(KV.Value.X, KV.Value.Y);
		else UE_LOG(LogRJ, Warning, TEXT("def %s: vector override %s is not an FVector / FVector2D field of URJTuning"), *GetName(), *KV.Key.ToString());
	}
	// lambo_phase1b (phase1_review option A): ONE capsule source. RobotCapsule is written into the copy last, so every reader of
	// Tu().CapsuleRadius / CapsuleHalfHeight (TestPlaceRobot, StartUnfold / TickUnfold, crash recovery) and CapsuleRadius() /
	// CapsuleHalf() agree; a Tuning entry for these two fields is ignored (logged)
	for (const TCHAR* F : { TEXT("CapsuleRadius"), TEXT("CapsuleHalfHeight") })
		if (Tuning.Contains(F)) UE_LOG(LogRJ, Warning, TEXT("def %s: tuning override %s ignored: the capsule comes from RobotCapsule"), *GetName(), F);
	T->CapsuleRadius = float(RobotCapsule.X);
	T->CapsuleHalfHeight = float(RobotCapsule.Y);
	UE_LOG(LogRJ, Display, TEXT("def %s: tuning copy %s (outer %s, flags 0x%x, transient %d, CDO %d), capsule %.0f / %.0f"), *GetName(),
		*T->GetName(), *GetNameSafe(Outer), uint32(T->GetFlags()), T->HasAnyFlags(RF_Transient) ? 1 : 0,
		T->HasAnyFlags(RF_ClassDefaultObject) ? 1 : 0, T->CapsuleRadius, T->CapsuleHalfHeight);
	return T;
}

bool URJTransformerDef::CheckWheels(FString& OutError) const
{
	if (Car.Wheels.Num() == 0) return true;   // no car form (the jet def, phase 1b's zero-override def)
	if (Car.Wheels.Num() != 4) { OutError = FString::Printf(TEXT("%d wheels (FL, FR, RL, RR expected)"), Car.Wheels.Num()); return false; }
	for (const FRJWheel& W : Car.Wheels)
	{
		if (W.StageHubs.Num() == 0) { OutError = FString::Printf(TEXT("wheel %s has no stage_hubs (part bones)"), *W.Bone.ToString()); return false; }
		if (W.RadiusCm <= 1.f) { OutError = FString::Printf(TEXT("wheel %s radius %.2f cm"), *W.Bone.ToString(), W.RadiusCm); return false; }
		for (const FRJWheelPart& P : W.StageHubs)
			if (P.PartBone.IsNone() || P.PartAxle.IsNearlyZero())
			{ OutError = FString::Printf(TEXT("wheel %s stage %s: empty part bone or axle"), *W.Bone.ToString(), *P.Stage.ToString()); return false; }
	}
	return true;
}
