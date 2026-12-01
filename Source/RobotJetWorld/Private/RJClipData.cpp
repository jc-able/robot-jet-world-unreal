#include "RJClipData.h"
#include "Animation/AnimSequence.h"

int32 URJClipData::StageBit(int32 Stage)
{
	switch (Stage)
	{
	case 43: return 1;
	case 41: return 2;
	case 42: return 4;
	case 34: return 8;
	case 32: return 16;
	default: return 0;
	}
}

float URJClipData::GetLength() const
{
	if (Duration > 0.f) return Duration;
	return Anim ? Anim->GetPlayLength() : 0.f;
}

int32 URJClipData::StageMaskAt(float T) const
{
	int32 M = 0;
	for (const FRJStageInterval& S : StageOn)
		if (T >= S.T0 && T < S.T1) M |= StageBit(S.Stage);
	// the last interval of a clip stays on at the very end (held / last frame)
	if (M == 0)
	{
		const float L = GetLength();
		for (const FRJStageInterval& S : StageOn)
			if (T >= L - 1e-4f && S.T1 >= L - 1e-4f) M |= StageBit(S.Stage);
	}
	return M;
}

float URJClipData::NoseBendAt(float T) const
{
	if (NoseBend.Num() == 0) return 0.f;
	if (T <= NoseBend[0].X) return NoseBend[0].Y;
	for (int32 i = 1; i < NoseBend.Num(); ++i)
	{
		if (T <= NoseBend[i].X)
		{
			const FVector2D& A = NoseBend[i - 1]; const FVector2D& B = NoseBend[i];
			const float D = B.X - A.X;
			return D > 1e-6f ? FMath::Lerp(A.Y, B.Y, (T - A.X) / D) : B.Y;
		}
	}
	return NoseBend.Last().Y;
}

FVector URJClipData::CentroidAt(float T, float NoCentroidZ) const
{
	if (Centroid.Num() == 0) return FVector(0.f, 0.f, NoCentroidZ);
	if (T <= Centroid[0].T) return Centroid[0].Loc;
	for (int32 i = 1; i < Centroid.Num(); ++i)
	{
		if (T <= Centroid[i].T)
		{
			const FRJCentroidKey& A = Centroid[i - 1]; const FRJCentroidKey& B = Centroid[i];
			// a ground<->air boundary between the two keys is a step, not a ramp: hold each side's value
			for (const FRJBoundary& Bd : Boundaries)
			{
				if (Bd.T > A.T && Bd.T < B.T)
				{
					if (T < Bd.T) { FVector V = A.Loc; V.Z = Bd.CentroidBefore > 0.f ? Bd.CentroidBefore : A.Loc.Z; return V; }
					FVector V = B.Loc; V.Z = Bd.CentroidAfter > 0.f ? Bd.CentroidAfter : B.Loc.Z; return V;
				}
			}
			const float D = B.T - A.T;
			return D > 1e-6f ? FMath::Lerp(A.Loc, B.Loc, (T - A.T) / D) : B.Loc;
		}
	}
	return Centroid.Last().Loc;
}

bool URJClipData::IsAirAt(float T) const
{
	for (const FRJPhase& P : Phases)
		if (T >= P.T0 && T < P.T1) return P.bAir;
	return Phases.Num() > 0 ? Phases.Last().bAir : false;
}

float URJClipData::EventTime(FName Name, float Default) const
{
	for (const FRJClipEvent& E : Events) if (E.Name == Name) return E.T;
	return Default;
}

bool URJClipData::IsFootFlatAt(FName Side, float T) const
{
	for (const FRJFootFlat& F : FootFlat)
		if (F.Side == Side && T >= F.T0 && T < F.T1) return true;
	return false;
}
