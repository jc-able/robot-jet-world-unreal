using UnrealBuildTool;

public class RobotJetWorld : ModuleRules
{
	public RobotJetWorld(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] {
			"Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "Niagara", "PhysicsCore", "AudioMixer", "AnimationCore", "AnimGraphRuntime",
			"Slate", "SlateCore", "ApplicationCore", "Json", "RHI"
		});
	}
}
