import bpy, math, sys
sc = bpy.context.scene
print('FPS', sc.render.fps, 'range', sc.frame_start, sc.frame_end)
rigs = sorted([o for o in bpy.data.objects if o.name.startswith('RIG_') and o.name != 'RIG_WORLD'], key=lambda o: o.name)
print('n rig objs', len(rigs), [o.name for o in rigs][:30])
def mats(f):
    sc.frame_set(f); return {o.name: o.matrix_world.copy() for o in rigs}
# W_L t0 = 1.5333 s -> frame 184 at 120 fps; W_R t0 = 4.2167 -> 506
for label, frames in (('W_L start', range(182, 188)), ('W_L 0.3417', range(223, 229)), ('W_L 0.4667', range(238, 243)),
                      ('W_R start', range(504, 510)), ('W_R 0.3167', range(542, 547)), ('W_R 0.475', range(561, 566))):
    prev = None
    for f in frames:
        M = mats(f)
        if prev:
            big = []
            for n in M:
                q0 = prev[n].to_quaternion(); q1 = M[n].to_quaternion()
                a = math.degrees(q0.rotation_difference(q1).angle)
                d = (M[n].translation - prev[n].translation).length
                if a > 30: big.append((n, round(a, 1), round(d, 2)))
            print(label, f - 1, '->', f, big)
        prev = M
