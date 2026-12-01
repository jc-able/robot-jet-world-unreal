"""probe: face normal statistics of a few imported city meshes (are the ground meshes facing up?)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import unreal, rjlib
REP = rjlib.Report("probe_normals")
G = unreal.GeometryScript_AssetUtils
Q = unreal.GeometryScript_MeshQueries
out = {}
try:
    REP.log("Q funcs", [n for n in dir(Q) if "normal" in n.lower() or "triangle" in n.lower()][:40])
    for p in ["/Game/RobotJet/City/Meshes/Ground/SM_City_Ground_xp00_yp00", "/Game/RobotJet/City/Meshes/Buildings/SM_City_Bld_xp00_yp00",
              "/Game/RobotJet/City/Meshes/Tower/SM_City_Tower"]:
        sm = rjlib.load(p)
        dm = unreal.DynamicMesh()
        opts = unreal.GeometryScriptCopyMeshFromAssetOptions()
        req = unreal.GeometryScriptMeshReadLOD()
        r = G.copy_mesh_from_static_mesh(sm, dm, opts, req)
        dm = r[0] if isinstance(r, tuple) else dm
        n = Q.get_num_triangle_i_ds(dm) if hasattr(Q, "get_num_triangle_i_ds") else Q.get_triangle_count(dm)
        up = down = side = 0
        for t in range(0, n, max(1, n // 4000)):
            res = Q.get_triangle_face_normal(dm, t)
            nv = res[0] if isinstance(res, tuple) else res
            if nv.z > 0.7: up += 1
            elif nv.z < -0.7: down += 1
            else: side += 1
        mats = [str(s.get_editor_property("material_slot_name")) for s in sm.get_editor_property("static_materials")]
        ns = sm.get_editor_property("nanite_settings")
        out[p.rsplit("/", 1)[1]] = {"tris": n, "up": up, "down": down, "side": side, "slots": mats, "nanite": ns.get_editor_property("enabled")}
except Exception as ex:
    REP.err("probe", ex)
REP.check("normals", out)
REP.save()
