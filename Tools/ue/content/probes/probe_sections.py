"""probe: per material slot of a few city meshes, triangle count, up-facing area and mean z (is each slot on the right faces?)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import unreal, rjlib
REP = rjlib.Report("probe_sections")
G = unreal.GeometryScript_AssetUtils
Q = unreal.GeometryScript_MeshQueries
out = {}
try:
    libs = [n for n in dir(unreal) if n.startswith("GeometryScript_") and "aterial" in n]
    REP.log("libs", libs)
    ML = getattr(unreal, libs[0]) if libs else None
    REP.log("ML funcs", [n for n in dir(ML) if not n.startswith("_")][:40] if ML else None)
    for p in ["/Game/RobotJet/City/Meshes/Ground/SM_City_Ground_xp00_yp00", "/Game/RobotJet/City/Meshes/Buildings/SM_City_Bld_xp00_yp01"]:
        sm = rjlib.load(p)
        dm = unreal.DynamicMesh()
        r = G.copy_mesh_from_static_mesh(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
        dm = r[0] if isinstance(r, tuple) else dm
        n = Q.get_num_triangle_i_ds(dm)
        slots = [str(s.get_editor_property("material_slot_name")) for s in sm.get_editor_property("static_materials")]
        st = {}
        for t in range(n):
            mid = ML.get_triangle_material_id(dm, t)
            mid = mid[0] if isinstance(mid, tuple) else mid
            pos = Q.get_triangle_positions(dm, t)
            pts = [v for v in pos if isinstance(v, unreal.Vector)]
            nv = Q.get_triangle_face_normal(dm, t)
            nv = nv[0] if isinstance(nv, tuple) else nv
            a, b, c = pts[0], pts[1], pts[2]
            area = ((b - a).cross(c - a)).length() * 0.5 / 1e4
            d = st.setdefault(slots[mid] if 0 <= mid < len(slots) else str(mid), {"tris": 0, "up_area_m2": 0.0, "zsum": 0.0, "zmin": 1e9, "zmax": -1e9})
            d["tris"] += 1
            if nv.z > 0.7:
                d["up_area_m2"] += area
            zc = (a.z + b.z + c.z) / 3.0
            d["zsum"] += zc; d["zmin"] = min(d["zmin"], zc); d["zmax"] = max(d["zmax"], zc)
        for d in st.values():
            d["z_mean_cm"] = round(d.pop("zsum") / d["tris"], 1); d["up_area_m2"] = round(d["up_area_m2"])
            d["zmin"] = round(d["zmin"], 1); d["zmax"] = round(d["zmax"], 1)
        out[p.rsplit("/", 1)[1]] = {"slots": slots, "by_slot": st}
except Exception as ex:
    REP.err("probe", ex)
REP.check("sections", out)
REP.save()
