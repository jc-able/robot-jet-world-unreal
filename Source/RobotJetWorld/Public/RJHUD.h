#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "RJHUD.generated.h"

/** Canvas HUD (SPEC 2.7, minimal): control card, jet aim circle + nose cross, speed/height, transform pip, boundary cue,
 *  pause menu. */
UCLASS()
class ROBOTJETWORLD_API ARJHUD : public AHUD
{
	GENERATED_BODY()
public:
	virtual void DrawHUD() override;
	float Fade = 1.f;   // spawn fade (pre-warm), 1 = black
private:
	void Text(const FString& S, float X, float Y, const FLinearColor& C, float Scale = 1.f);
	void Circle(const FVector2D& C, float R, const FLinearColor& Col, int32 Seg = 32);
	/** P44-combat (SPEC v3 7.5): health bar, vignette, crosshair + heat arc, gun cross, hit marker, damage arcs, enemy markers */
	void DrawCombat(class ARJCharacter* P, float W, float H, float S);
};
