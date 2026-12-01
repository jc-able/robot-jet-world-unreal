"""Lambo 2A fix (SPEC_LAMBO 3.1 / rule 35, check_2a medium 5): the proxy's spin-blur rim material
/Game/RobotJet/Car/Proxy/Materials/M_WheelBlur (new asset; nothing of the jet is read or written).
Translucent, lit (TLM surface volume), base colour = the proxy tyre's dark grey mixed with its painted mark's share of the
circumference (2 of 32 segments white -> 6 %), roughness 0.85; parameters: `Blur` (scalar, opacity; ARJCarCharacter sets
0.95 x the blur weight per wheel) and `Color` (vector). ARJCarCharacter::SetupBlurRims puts it on an engine cylinder that encloses
each proxy wheel; it cross-fades over the sharp rim as the shown step reaches the anti-strobe cap.
Run: Tools/ue/run_py.sh Tools/ue/content/make_wheel_blur.py <tag>  -> Tools/ue/content/_out/make_wheel_blur.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal
import rjlib

REP = rjlib.Report("make_wheel_blur")
FOLDER = "/Game/RobotJet/Car/Proxy/Materials"
NAME = "M_WheelBlur"
TYRE = (0.035, 0.035, 0.038)
MARK_SHARE = 2.0 / 32.0
try:
    col = tuple(TYRE[i] * (1.0 - MARK_SHARE) + 1.0 * MARK_SHARE for i in range(3))
    m, created = rjlib.ensure_asset(NAME, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    REP.log("asset", f"{FOLDER}/{NAME}", "created" if created else "rebuilt in place")
    rjlib.MEL.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    try:
        m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    except Exception as ex:
        REP.log("translucency_lighting_mode not set:", ex)
    b = rjlib.MatBuilder(m)
    c = b.vec("Color", (col[0], col[1], col[2], 1.0), -500, -100)
    o = b.scalar("Blur", 0.0, -500, 150)
    r = b.const(0.85, -500, 50)
    b.out(c, unreal.MaterialProperty.MP_BASE_COLOR)
    b.out(r, unreal.MaterialProperty.MP_ROUGHNESS)
    b.out(o, unreal.MaterialProperty.MP_OPACITY)
    rjlib.MEL.recompile_material(m)
    rjlib.EAL.save_asset(f"{FOLDER}/{NAME}", only_if_is_dirty=False)
    REP.check("color", [round(x, 4) for x in col])
    REP.check("exists", rjlib.EAL.does_asset_exist(f"{FOLDER}/{NAME}"))
except Exception as ex:
    REP.err("build", ex)
REP.save()
