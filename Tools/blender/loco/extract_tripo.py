"""Headless, factory scene: import the Tripo retarget GLB (rig v2.5, presets idle/walk/fall/jump on our robot) and dump, per
action, every bone's armature-space matrix per frame at the native 30 fps, plus the rest matrices.
Usage: Blender -b --factory-startup --python extract_tripo.py -- <model.glb> <out.npz>
Output frame: raw Tripo (normalised 1.0 tall, front +X, up +Z, soles z 0)."""
import bpy, sys, numpy as np
argv = sys.argv[sys.argv.index("--") + 1:]
GLB, OUT = argv[0], argv[1]
FPS = 30
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
sc = bpy.context.scene
sc.render.fps = FPS; sc.render.fps_base = 1.0
bpy.ops.import_scene.gltf(filepath=GLB)
arm = [o for o in sc.objects if o.type == "ARMATURE"][0]
bones = [b.name for b in arm.data.bones]
parent = [arm.data.bones[n].parent.name if arm.data.bones[n].parent else "" for n in bones]
rest = np.array([np.array(arm.data.bones[n].matrix_local) for n in bones])
ad = arm.animation_data
acts = list(bpy.data.actions)
print("actions", [(a.name, tuple(a.frame_range)) for a in acts])


def fcurves(ac):
    try:
        return list(ac.fcurves)
    except Exception:
        return [fc for l in ac.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]


data = dict(bones=np.array(bones), parent=np.array(parent), rest=rest, fps=np.array(FPS),
            arm_mw=np.array(arm.matrix_world), actions=np.array([a.name for a in acts]))
if ad is None:
    arm.animation_data_create(); ad = arm.animation_data
for ai, ac in enumerate(acts):
    for t in ad.nla_tracks:
        t.mute = True
    ad.action = ac
    try:
        if len(ac.slots):
            ad.action_slot = ac.slots[0]
    except Exception as e:
        print("slot", e)
    kt = sorted(set(round(k.co[0], 4) for fc in fcurves(ac) for k in fc.keyframe_points))
    frac = max(abs(t - round(t)) for t in kt)
    f0, f1 = int(round(kt[0])), int(round(kt[-1]))
    print("action", ac.name, "keys", len(kt), "first/last", kt[0], kt[-1], "max frac", frac)
    P = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        P.append(np.array([np.array(arm.pose.bones[n].matrix) for n in bones]))
    data[f"A{ai}_frames"] = np.arange(f0, f1 + 1)
    data[f"A{ai}_pose"] = np.array(P)
np.savez_compressed(OUT, **data)
print("SAVED", OUT, flush=True)
