import bpy
a = bpy.data.actions.new("t")
print("HAS fcurve_ensure_for_datablock", hasattr(a, "fcurve_ensure_for_datablock"))
print("Action attrs", [x for x in dir(a) if not x.startswith("_")][:80])
eb = bpy.types.EditBone.bl_rna.properties["matrix"]
print("EditBone.matrix readonly", eb.is_readonly)
print("engines", [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items])
sh = bpy.context.scene.display.shading
print("studio light", sh.studio_light, "light", sh.light, "color_type", sh.color_type)
me = bpy.data.meshes.new("x")
print("mesh attrs custom normals", [x for x in dir(me) if "normal" in x.lower()])
