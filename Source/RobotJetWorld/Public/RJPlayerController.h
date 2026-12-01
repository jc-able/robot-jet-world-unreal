#pragma once
#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "RJCharacter.h"
#include "RJPlayerController.generated.h"

/** P44-controls: jet pad scheme (SPEC v3 4.2): Standard = stick sideways turns with an automatic bank, wings level on release;
 *  Expert = the old roll-rate mapping (roll, catch, pull) */
UENUM()
enum class ERJJetScheme : uint8 { Standard, Expert };
/** P44-controls: on-foot camera follow (SPEC v3 1.4): Lazy = slow yaw follow only while running straight; Off = none */
UENUM()
enum class ERJCamFollow : uint8 { Lazy, Off };

/** Per-user settings (SPEC 2.9) in GameUserSettings.ini, section [/Script/RobotJetWorld.RJUserSettings]. */
UCLASS(Config = GameUserSettings)
class ROBOTJETWORLD_API URJUserSettings : public UObject
{
	GENERATED_BODY()
public:
	/** degrees of look per mouse count */
	UPROPERTY(Config) float MouseSensitivity = 0.12f;
	UPROPERTY(Config) bool bInvertMousePitch = false;
	UPROPERTY(Config) bool bInvertPadPitch = false;
	UPROPERTY(Config) float PadDeadZone = 0.2f;
	UPROPERTY(Config) float PadLookYawRate = 180.f;
	UPROPERTY(Config) float PadLookPitchRate = 120.f;
	// P44-controls
	/** radial dead zone of both sticks (P44: 0.15; the old PadDeadZone 0.2 is no longer read) */
	UPROPERTY(Config) float PadStickDeadZone = 0.15f;
	UPROPERTY(Config) ERJJetScheme JetScheme = ERJJetScheme::Standard;
	UPROPERTY(Config) ERJCamFollow OnFootCameraFollow = ERJCamFollow::Lazy;
	// P44-controls end
	/** Lambo finish (A5 bRememberCharacter): the character of the last switch ("jet" / "car"; empty = never switched = a first
	 *  launch). Read and written by ARJGameMode only (a bot run: only through the -rjfirstlaunch -rjsettings=<file> test hook) */
	UPROPERTY(Config) FString Character;
	static URJUserSettings* Get() { return GetMutableDefault<URJUserSettings>(); }
};

/** Reads keyboard/mouse and the Xbox pad directly each frame into FRJInput (one map for both forms; SPEC 2.2/2.3/2.7). */
UCLASS()
class ROBOTJETWORLD_API ARJPlayerController : public APlayerController
{
	GENERATED_BODY()
public:
	ARJPlayerController();
	virtual void PlayerTick(float Dt) override;
	virtual void BeginPlay() override;

	bool IsPausedMenu() const { return bPausedMenu; }
	int32 QuitPresses() const { return QuitCount; }
	bool bNoWrite = false;   // QA runs never change the owner's GameUserSettings.ini
	/** P41: -rjbot run: the real keyboard/mouse (and, outside the Slate pad paths, the real pad) are not read */
	bool bBotRun = false, bMuteKbMouse = false, bMutePad = false;
	FRJInput Last;
private:
	bool Key(const FKey& K) const;
	float Axis(const FKey& K) const;
	bool Pressed(const FKey& K);
	TSet<FKey> Down;
	bool bPadMode = false;
	// P44-controls: jet throttle re-latch (an RT used for firing on foot does not carry over as throttle), keys held last frame
	float LastRTFireT = -10.f;
	bool bRTLatched = false;
	bool bWasJet = false;
	// Lambo finish (A15, SPEC_LAMBO 3.8): the car robot's trigger re-latches (fold: RT fired / LT aimed -> no throttle / brake;
	// unfold: RT / LT held -> no fire / aim; each until released once)
	bool bCarRTLatched = false, bCarLTLatched = false, bFootRTLatched = false, bFootLTLatched = false, bWasCar = false;
	float LastLTAimT = -10.f;
	float Now = 0.f;
	float MouseNoiseDeg = 0.f, NoiseSign = 1.f;
	bool bPausedMenu = false;
	int32 QuitCount = 0;
	float ViewHeldT = -1.f;
};
