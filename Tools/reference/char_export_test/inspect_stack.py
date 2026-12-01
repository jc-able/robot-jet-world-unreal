import sys, json
from io_scene_fbx import parse_fbx
root, ver = parse_fbx.parse(sys.argv[sys.argv.index("--") + 1])
objs = [c for c in root.elems if c.id == b"Objects"][0]
TICKS = 46186158000
for s in [c for c in objs.elems if c.id == b"AnimationStack"]:
    for p70 in [e for e in s.elems if e.id == b"Properties70"]:
        for p in p70.elems:
            k = p.props[0].decode(); v = p.props[4]
            print("STACK", k, v, "->frame", round(v / TICKS * 24, 3) if isinstance(v, int) else "")
