import bpy
sc = bpy.context.scene
print("FPS", sc.render.fps, sc.render.fps_base, "frames", sc.frame_start, sc.frame_end)
for n in ("car_sedan_0", "car_suv_3"):
    o = bpy.data.objects[n]
    act = o.animation_data.action
    for L in act.layers:
        for s in L.strips:
            for cb in s.channelbags:
                for fc in cb.fcurves:
                    print(n, fc.data_path, fc.array_index, [(round(k.co[0], 1), round(k.co[1], 2), k.interpolation) for k in fc.keyframe_points][:6])
    for f in (1, 25, 241, 720):
        sc.frame_set(f); print(n, f, tuple(round(c, 2) for c in o.matrix_world.translation))
print("PROBE_CAR_DONE")
