"""Reference for the UE check: armature-space (cm) bone head positions + rotations of every bone of the re-imported FBX at
frames 445, 452, 470, and the rest pose. Fresh factory Blender, anim_offset 0."""
import bpy, json, os, sys
argv = sys.argv[sys.argv.index("--") + 1:]
FBX, OUT = argv[0], argv[1]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.import_scene.fbx(filepath=FBX, use_anim=True, automatic_bone_orientation=False, anim_offset=0.0)
arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
out = {"rest": {b.name: [list(b.matrix_local.translation), list(b.matrix_local.to_quaternion())] for b in arm.data.bones}}
for f in (445, 452, 470):
    bpy.context.scene.frame_set(f)
    out[str(f)] = {pb.name: [list(pb.matrix.translation), list(pb.matrix.to_quaternion()), list(pb.matrix.to_scale())] for pb in arm.pose.bones}
json.dump(out, open(OUT, "w"))
print("REF_DONE", len(out["rest"]))
