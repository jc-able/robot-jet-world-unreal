"""probe: material instance parameters and slot assignment on a ground mesh."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import unreal, rjlib
MEL = unreal.MaterialEditingLibrary
REP = rjlib.Report("probe_mi")
out = {}
try:
    m = rjlib.load("/Game/RobotJet/City/Materials/M_CityTextured")
    out["master_vec"] = [str(x) for x in MEL.get_vector_parameter_names(m)]
    out["master_scalar"] = [str(x) for x in MEL.get_scalar_parameter_names(m)]
    out["master_tex"] = [str(x) for x in MEL.get_texture_parameter_names(m)]
    for n in ("MI_STREET_asphalt", "MI_STREET_sidewalk", "MI_ROOF_membrane", "MI_CAR_paint"):
        mi = rjlib.load(f"/Game/RobotJet/City/Materials/{n}")
        d = {"parent": str(mi.get_editor_property("parent").get_name())}
        for v in MEL.get_vector_parameter_names(mi):
            c = MEL.get_material_instance_vector_parameter_value(mi, v)
            d[str(v)] = [round(c.r, 3), round(c.g, 3), round(c.b, 3)]
        for v in MEL.get_scalar_parameter_names(mi):
            d[str(v)] = round(MEL.get_material_instance_scalar_parameter_value(mi, v), 3)
        for v in MEL.get_texture_parameter_names(mi):
            t = MEL.get_material_instance_texture_parameter_value(mi, v)
            d[str(v)] = t.get_name() if t else None
            if t:
                d[str(v) + "_srgb"] = t.get_editor_property("srgb")
        out[n] = d
    sm = rjlib.load("/Game/RobotJet/City/Meshes/Ground/SM_City_Ground_xp00_yp00")
    out["ground_slots"] = [[str(s.get_editor_property("material_slot_name")), str(s.get_editor_property("material_interface").get_name())] for s in sm.get_editor_property("static_materials")]
except Exception as ex:
    REP.err("probe", ex)
REP.check("mi", out)
REP.save()
