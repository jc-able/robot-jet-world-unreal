"""look_car.py - the Lamborghini robot <-> car look against JC's sheets (SPEC_LAMBO 5.2-5.4; Lambo finish round, role "look").
Applied AFTER every car import (Tools/ue/content/import_car_robot.py): import + look_car.py always gives this look. The jet's
M_RobotMaster and its instances are only READ (the car master is a duplicate); nothing outside the car folders is written.

One file, three runtimes (each picks its mode from what it can import):
  1. Blender 5.2 (bpy): dump the vehicle stage's faces at the A_CarPose hold (car-pose positions, UVs) for the tail-lamp mask
       RJ_CAR_TAG=r8B memgate.py run --need 6 -- Blender -b --factory-startup SourceArt/car/export/r8B/_input/car_master_p10.blend \
           --python Tools/ue/content/look_car.py
  2. python3 (numpy + PIL): prep the textures -> SourceArt/car/look/<tag>/ (git-ignored PNGs; the imported .uasset are the record)
       RJ_CAR_TAG=r8B /opt/homebrew/bin/python3 Tools/ue/content/look_car.py
       T_CarLook<id>_mask.png   the export's 5.3 mask with the class values of LOOK["classes"] (exact class colours re-mapped;
                                Tripo-ORM texels untouched). Imported ONLY when a class value differs from the export's; while
                                they are equal (as now: the v0 values match the sheets in the street) the MIs keep the import's
                                T_MS_Car<id>_mask and no duplicate texture lives in the repo
       T_CarLook<veh>_lamp.png  tail lamps: texels of faces in the rear 12 % of the car (A_CarPose) whose basecolor is red
       T_CarLook41/34_graphite_basecolor.png  the mid stages' graphite detail (LOOK["graphite"]); T_CarLook_White/Black/Graphite_mask.png
  3. Unreal (run_py.sh): RJ_LOOK_STEPS (default tex,master,mis,carmesh,wheelblur,verify)
       Tools/ue/run_py.sh Tools/ue/content/look_car.py look_car      -> Tools/ue/content/_out/look_car.json
       tex       imports the prepared PNGs -> /Game/RobotJet/Car/Materials/Textures/ (first: the master's lamp default)
       master    /Game/RobotJet/Car/Materials/M_CarRobotMaster = a DUPLICATE of the jet's M_RobotMaster (rebuilt when the jet's
                 graph changes) + StageFade (scalar, 1 solid .. 0 gone) -> DitherTemporalAA -> Opacity Mask (Masked) + lamp
                 emission LampMaskTex.R x LampColor x LampOn (defaults black / 1: no emission), added to the jet's emissive
       mis       re-parents MI_Car43/41/34/32, MI_Graphite41/34, MI_CarLamp to the car master and sets LOOK's values
                 (role midlook: MI_Car34 + MI_Graphite34 on T_CarLook34_mid_basecolor / _mask, imported by tex from
                 SourceArt/car/export/<tag>/patched/mid34/ when Tools/blender/car/export/patch_mid34_look.py made them from this export)
       carmesh   (role carmesh, added) MI_CarGlass / MI_CarTyre = children of the car master (constant basecolor + 5.3 class mask,
                 flat normal, StageFade) on the MS_CarGlass / MS_CarTyre slots of every stage mesh (patch_tyres_glass.py)
       wheelblur the spin-blur rim material's default Color (M_WheelBlur, the one car material whose path the C++ fixes)
       verify    reads everything back; the jet master's parameters and the jet MIs' parents unchanged
       mid34     (role midlook, optional) ONLY stage 34's patched look: its two textures + MI_Car34 / MI_Graphite34 (after a
                 stage-34 patch: RJ_LOOK_STEPS=mid34,verify; the default steps give the same state)
       fadeproof (optional, in memory, nothing saved) commandlet captures: the MIs on the jet master vs on the car master at
                 StageFade 1 (pixel identity), StageFade 0 / .25 / .5 / .75 coverage -> RJ_LOOK_OUT (default
                 ~/MiamiBlueTransformer/12_game/look/fadeproof)
       lookbox   builds the grey-box levels for the game's render runs: /Game/RobotJet/Car/Look/L_CarLook (car front + side
                 at the vehicle sheet's framing) and L_RobotLook (robot front + side at the robot sheet's framing), each with
                 its own CameraActor (auto-activated for player 0), a neutral grey cyclorama, a grey IsSky dome captured by a
                 real-time sky light, a key light from the camera side, plus a StageFade 0.5 copy for the dither check;
                 and the class-ID pass of each framing (commandlet capture, SCS_BASE_COLOR) -> RJ_LOOK_OUT/lookbox_id_*.png
Run order after a car import: (1 if the fold / UVs changed) -> 2 -> 3."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import os, sys, json, math, time, hashlib

TAG = os.environ.get("RJ_CAR_TAG", "r8B")
ROOT = f"{RJ_ROOT}"
EXPORT = f"{ROOT}/SourceArt/car/export/{TAG}"
LOOKSRC = f"{ROOT}/SourceArt/car/look/{TAG}"
STAGES = ["43", "41", "34", "32"]          # robot .. vehicle (the export's order)
VEH = "32"
MIDS = ["41", "34"]                        # the mid stages with a graphite section
MESHES = ["SK_CarRobot43", "SK_CarStage41", "SK_CarStage34", "SK_Car32"]
try:                                       # role carmesh: the tag's own stages (r8B 43 / 41 / 34 / 32, r9D 43 / 34 / 32)
    _slots = json.load(open(f"{EXPORT}/materials.json"))["slots"]
    STAGES = [v["stage"] for k, v in _slots.items() if k.startswith("MS_Car") and "stage" in v and "basecolor" in v]
    MIDS = [v["stage"] for k, v in _slots.items() if k.startswith("M_Graphite") and "stage" in v]
    MESHES = list(dict.fromkeys(v["mesh"] for k, v in _slots.items() if k.startswith("MS_Car") and "mesh" in v and "stage" in v))
    VEH = str(json.load(open(f"{EXPORT}/wheels.json")).get("stage", VEH))
except Exception as _ex:                   # no export folder (e.g. a docstring read): the r8B lists above
    print("look_car: tag lists from", EXPORT, "failed:", _ex)

# ------------------------------------------------------------------ the look (tuned against renders; see docs/status/lambo_look.md)
LOOK = {
    # SPEC_LAMBO 5.3 classes in the export's mask PNGs: exact source colour -> (R roughness, G metallic, B clear-coat weight)
    "classes": {
        "paint":    {"src": [89, 179, 255], "new": [0.35, 0.70, 1.0]},
        "glass":    {"src": [13, 0, 255],   "new": [0.05, 0.0, 1.0]},
        "rim":      {"src": [77, 230, 77],  "new": [0.30, 0.90, 0.3]},
        "tyre":     {"src": [217, 0, 0],    "new": [0.85, 0.0, 0.0]},
        "graphite": {"src": [128, 179, 26], "new": [0.50, 0.70, 0.1]},
    },
    # MI scalars on every car stage MI (the jet master's parameters)
    "mi": {"NormalStrength": 0.45, "Specular": 0.5, "CoatRoughness": 0.14, "RoughnessScale": 1.0},
    # the mid stages' graphite sections (M_Graphite_Mech_41 / 34 -> MI_Graphite41 / 34). v0 drew them a constant sRGB (128, 131,
    # 135), 2.8x lighter than the stages' own graphite texels (5.3 graphite class, median sRGB (45, 46, 47), V p10 / 50 / 90 =
    # 0.133 / 0.188 / 0.31 on every stage): now a detail texture per stage = the stage's basecolor luminance RANK mapped onto that
    # distribution (v_rank -> v_out), tinted like those texels; same 5.3 graphite mask
    "graphite": {"v_rank": [0.0, 0.1, 0.5, 0.9, 1.0], "v_out": [0.08, 0.133, 0.188, 0.31, 0.42], "tint": [0.957, 0.979, 1.0],
                 "mask": [0.5, 0.7, 0.1], "NormalStrength": 0.45},
    # MI_CarLamp (the robot's Y chest lamps + the car's Y headlamps): white, emissive through the car master's LampColor
    "head_lamp": {"LampColor": [6.0, 6.0, 5.6], "EyeGlow": [0.0, 0.0, 0.0]},
    # tail lamps (MI_Car32 + T_CarLook32_lamp): red emission on the red tail-lamp texels
    "tail_lamp": {"LampColor": [4.0, 0.12, 0.06]},
    "tail_rear_frac": 0.12,
    # the spin-blur rim (ARJCarCharacter::SetupBlurRims puts MIDs of /Game/RobotJet/Car/Proxy/Materials/M_WheelBlur on a cylinder
    # around each wheel at speed): its default Color was the C7 proxy's grey tyre + white mark (0.095 linear, a light grey disc);
    # the Lamborghini's wheels are black rims in black tyres (5.3 rim / tyre classes, texels sRGB ~20-40): set the default darker
    "wheel_blur_color": [0.025, 0.025, 0.027],
    # role carmesh (added; patch_tyres_glass.py slots): MI_CarGlass on MS_CarGlass (the windshield, the rear pane, the new side
    # panels), MI_CarTyre on MS_CarTyre (the revolved tyres); constant basecolor (linear) + the 5.3 class mask, flat normal
    "carmesh": {
        # glass: tuned in the grey box (L_CarLook, the look role's r2 studio) against JC's sheet (glass median V front 0.14,
        # side ~0.20): the 5.3 glass class (0.05 R, 0 metal, coat 1, Specular 0.5) mirrored the studio's overhead softbox on
        # the raked windshield (front V 0.749 > paint 0.737); coat 0 + Specular 0.1 (UE's Fresnel gate saturate(50 F0) dims
        # the grazing term) -> front 0.329, side 0.098, a faint sheen left (carmesh glass_tuning.jsonl: v1 / v2 / v3)
        "MI_CarGlass": {"slot": "MS_CarGlass", "basecolor_linear": [0.006, 0.0075, 0.009], "mask": [0.05, 0.0, 0.0],
                        "NormalStrength": 0.0, "CoatRoughness": 0.05, "Specular": 0.1, "RoughnessScale": 1.0},
        "MI_CarTyre": {"slot": "MS_CarTyre", "basecolor_linear": [0.012, 0.012, 0.013], "mask": [0.85, 0.0, 0.0],
                       "NormalStrength": 0.0, "CoatRoughness": 0.14, "Specular": 0.5, "RoughnessScale": 1.0},
    },
    # role midlook (wave 3b; docs/status/lambo_midlook.md): stage 34 (mid3)'s own look for the middle of every fold / unfold.
    # Tools/blender/car/export/patch_mid34_look.py makes both textures from the tag's export (SourceArt/car/export/<tag>/patched/
    # mid34/: mid3's texels on the car's skin at the 34 <-> 32 meeting take the car's colour class there, its pale / grey texels and
    # the graphite section go dark graphite); both stage-34 slots use them (MI_Car34 and MI_Graphite34, the same values), when
    # mid34_report.json matches the tag's export; without the patch MI_Car34 / MI_Graphite34 keep the export's look (as before)
    "mid34": {"stage": "34", "dir": "patched/mid34", "basecolor": "T_CarLook34_mid_basecolor", "mask": "T_CarLook34_mid_mask",
              "ext": {"basecolor": ".jpg", "mask": ".png"}, "mis": ["MI_Car34", "MI_Graphite34"]},
}
if os.environ.get("RJ_LOOK_OVERRIDE"):        # experiments: a JSON dict merged one level deep into LOOK
    for k, v in json.loads(os.environ["RJ_LOOK_OVERRIDE"]).items():
        if isinstance(v, dict) and isinstance(LOOK.get(k), dict):
            for kk, vv in v.items():
                if isinstance(vv, dict) and isinstance(LOOK[k].get(kk), dict):
                    LOOK[k][kk].update(vv)
                else:
                    LOOK[k][kk] = vv
        else:
            LOOK[k] = v


def mid34_report():
    """role midlook: the stage-34 patch's report when it was made from THIS export (the sha256 of T_MS_Car34_basecolor.jpg /
    _mask.png and of the two outputs match), else None (no patch, or a stale one: the export's own look is used)"""
    m = LOOK.get("mid34")
    if not m or m["stage"] not in STAGES:
        return None
    d = f"{EXPORT}/{m['dir']}"
    try:
        rp = json.load(open(f"{d}/mid34_report.json"))
        sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
        st = m["stage"]
        ok = (rp["inputs"][f"T_MS_Car{st}_basecolor.jpg"] == sha(f"{EXPORT}/textures/T_MS_Car{st}_basecolor.jpg")
              and rp["inputs"][f"T_MS_Car{st}_mask.png"] == sha(f"{EXPORT}/textures/T_MS_Car{st}_mask.png")
              and all(rp["outputs"][m[k] + m["ext"][k]] == sha(f"{d}/{m[k]}{m['ext'][k]}") for k in ("basecolor", "mask")))
        return rp if ok else None
    except Exception:
        return None


def classes_identity():
    """True when every 5.3 class keeps the export's own value: then the import's T_MS_Car<id>_mask are used as they are (no
    duplicate textures in the repo)"""
    return all([int(255 * v + 0.5) for v in c["new"]] == list(c["src"]) for c in LOOK["classes"].values())


def _mode():
    try:
        import unreal  # noqa: F401
        return "unreal"
    except ImportError:
        pass
    try:
        import bpy  # noqa: F401
        return "blender"
    except ImportError:
        return "prep"


# =================================================================== 1. Blender: faces of the vehicle stage at the car hold
def blender_dump():
    import bpy
    import numpy as np
    sc = bpy.context.scene
    mk = {m.name: m.frame for m in sc.timeline_markers}
    clips = sorted(mk.items(), key=lambda t: t[1])
    i = [n for n, _ in clips].index("A_CarPose")
    f0 = mk["A_CarPose"]
    f1 = clips[i + 1][1] if i + 1 < len(clips) else f0 + 60
    frame = int(round(0.5 * (f0 + f1)))                   # the middle of the car hold
    sc.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    C, UV, OB, names = [], [], [], []
    for o in sorted(bpy.data.collections[f"Stage_{VEH}"].objects, key=lambda x: x.name):
        if o.type != "MESH":
            continue
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        M = np.array(oe.matrix_world)
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        wc = co @ M[:3, :3].T + M[:3, 3]
        vi = np.empty(len(me.loops), np.int64); me.loops.foreach_get("vertex_index", vi)
        luv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", luv); luv = luv.reshape(-1, 2)
        ls = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("loop_start", ls)
        lt = np.empty(len(me.polygons), np.int64); me.polygons.foreach_get("loop_total", lt)
        for f in range(len(ls)):
            idx = np.arange(ls[f], ls[f] + lt[f])
            C.append(wc[vi[idx]].mean(0))
            UV.append(np.concatenate([luv[idx[:3]].reshape(-1), luv[idx].mean(0)]))
            OB.append(len(names))
        names.append(o.name)
        oe.to_mesh_clear()
    os.makedirs(LOOKSRC, exist_ok=True)
    out = f"{LOOKSRC}/faces{VEH}.npz"
    np.savez_compressed(out, centroid=np.array(C), uv=np.array(UV, np.float32), obj=np.array(OB), names=np.array(names),
                        frame=frame, master=bpy.data.filepath)
    print(f"LOOK_DUMP stage {VEH} frame {frame}: {len(C)} faces, {len(names)} parts -> {out}", flush=True)


# =================================================================== 2. python3: textures
def _hsv(a):
    import numpy as np
    mx = a.max(-1); mn = a.min(-1); d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-9), 0)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.zeros_like(mx); m = d > 1e-9
    rr = m & (mx == r); gg = m & (mx == g) & ~rr; bb = m & ~rr & ~gg
    h[rr] = ((g - b)[rr] / d[rr]) % 6; h[gg] = ((b - r)[gg] / d[gg]) + 2; h[bb] = ((r - g)[bb] / d[bb]) + 4
    return h * 60, s, mx


def _png_const(path, rgb, n=4):
    from PIL import Image
    Image.new("RGB", (n, n), tuple(int(round(255 * c)) for c in rgb)).save(path)


def _srgb8(c):
    return int(round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)))


def prep():
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    os.makedirs(LOOKSRC, exist_ok=True)
    rep = {"tag": TAG, "look": LOOK, "masks": {}}
    # (a) re-classed masks: exact class colours of the export's PNG -> LOOK values (Tripo-ORM texels keep theirs)
    for st in STAGES:
        src = np.asarray(Image.open(f"{EXPORT}/textures/T_MS_Car{st}_mask.png").convert("RGB")).copy()
        out = src.copy()
        counts = {}
        for cname, c in LOOK["classes"].items():
            sel = np.all(src == np.array(c["src"], np.uint8), axis=-1)
            out[sel] = [int(255 * v + 0.5) for v in c["new"]]
            counts[cname] = round(100.0 * sel.mean(), 2)
        Image.fromarray(out).save(f"{LOOKSRC}/T_CarLook{st}_mask.png")
        rep["masks"][st] = counts
    # (b) tail lamps: rear faces (car pose) x red texels, soft weight, max-pooled 4096 -> 2048
    d = np.load(f"{LOOKSRC}/faces{VEH}.npz")
    C, UV = d["centroid"], d["uv"]
    tex = np.asarray(Image.open(f"{EXPORT}/textures/T_MS_Car{VEH}_basecolor.jpg").convert("RGB")).astype(np.float32) / 255.0
    H, W = tex.shape[:2]
    y0, y1 = C[:, 1].min(), C[:, 1].max()                  # Blender: the car's nose at -Y, its rear at +Y (A_CarPose)
    rear = np.where(C[:, 1] >= y1 - LOOK["tail_rear_frac"] * (y1 - y0))[0]
    cov = np.zeros((H, W), bool)
    for f in rear:
        x = (UV[f, [0, 2, 4]] % 1.0) * W
        y = (1.0 - (UV[f, [1, 3, 5]] % 1.0)) * H              # image rows from the top
        xa, xb = int(max(np.floor(x.min()), 0)), int(min(np.ceil(x.max()), W - 1))
        ya, yb = int(max(np.floor(y.min()), 0)), int(min(np.ceil(y.max()), H - 1))
        if xb < xa or yb < ya:
            continue
        gx, gy = np.meshgrid(np.arange(xa, xb + 1) + 0.5, np.arange(ya, yb + 1) + 0.5)
        den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(den) < 1e-12:
            continue
        a = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / den
        b = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / den
        cov[ya:yb + 1, xa:xb + 1] |= (a >= -0.02) & (b >= -0.02) & (1 - a - b >= -0.02)
    h, s, v = _hsv(tex)
    dh = np.minimum(np.abs(h), 360 - np.abs(h))
    w = np.clip((40 - dh) / 15.0, 0, 1) * np.clip((s - 0.30) / 0.20, 0, 1) * np.clip((v - 0.10) / 0.15, 0, 1) * cov
    k = W // 2048
    m = w.reshape(2048, k, 2048, k).max(axis=(1, 3))
    Image.fromarray((m * 255 + 0.5).astype(np.uint8), "L").convert("RGB").save(f"{LOOKSRC}/T_CarLook{VEH}_lamp.png")
    rep["tail_lamp"] = {"rear_faces": int(len(rear)), "red_texels_4096": int((w > 0.5).sum()), "mask_texels_2048": int((m > 0.5).sum())}
    # (c) the mid stages' graphite detail: basecolor luminance rank -> the stages' own graphite value distribution
    g = LOOK["graphite"]
    for st in MIDS:
        bc = np.asarray(Image.open(f"{EXPORT}/textures/T_MS_Car{st}_basecolor.jpg").convert("RGB").resize((2048, 2048), Image.BOX)).astype(np.float32) / 255.0
        lum = bc @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        rank = np.argsort(np.argsort(lum.reshape(-1))).reshape(lum.shape) / float(lum.size - 1)
        v = np.interp(rank, g["v_rank"], g["v_out"])
        out = np.clip(v[..., None] * np.array(g["tint"], np.float32)[None, None], 0, 1)
        Image.fromarray((out * 255 + 0.5).astype(np.uint8)).save(f"{LOOKSRC}/T_CarLook{st}_graphite_basecolor.png")
    # (d) constants
    _png_const(f"{LOOKSRC}/T_CarLook_Black_mask.png", (0, 0, 0))
    _png_const(f"{LOOKSRC}/T_CarLook_White_mask.png", (1, 1, 1))
    _png_const(f"{LOOKSRC}/T_CarLook_Graphite_mask.png", g["mask"])
    for name, c in LOOK["carmesh"].items():                   # role carmesh: glass / tyre constants (sRGB basecolor, linear mask)
        k = name.replace("MI_Car", "")
        Image.new("RGB", (4, 4), tuple(_srgb8(v) for v in c["basecolor_linear"])).save(f"{LOOKSRC}/T_CarLook_{k}_basecolor.png")
        _png_const(f"{LOOKSRC}/T_CarLook_{k}_mask.png", c["mask"])
    rep["files"] = {f: hashlib.sha256(open(f"{LOOKSRC}/{f}", "rb").read()).hexdigest()[:16] for f in sorted(os.listdir(LOOKSRC)) if f.endswith(".png")}
    json.dump(rep, open(f"{LOOKSRC}/prep.json", "w"), indent=1)
    print("LOOK_PREP", json.dumps({k: rep[k] for k in ("masks", "tail_lamp")}), flush=True)


# =================================================================== 3. Unreal
def ue_main():
    import unreal
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import rjlib
    from rjlib import EAL, MEL, setp
    REP = rjlib.Report("look_car")
    STEPS = [s.strip() for s in os.environ.get("RJ_LOOK_STEPS", "tex,master,mis,carmesh,wheelblur,verify").split(",") if s.strip()]
    G_CHAR = "/Game/RobotJet/Car/Character"
    G_MIS = f"{G_CHAR}/Materials"
    G_MAT = "/Game/RobotJet/Car/Materials"
    G_TEX = f"{G_MAT}/Textures"
    G_LOOK = "/Game/RobotJet/Car/Look"
    JET_MASTER = "/Game/RobotJet/Character/Materials/M_RobotMaster"
    CAR_MASTER = f"{G_MAT}/M_CarRobotMaster"
    DITHER = "/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA.DitherTemporalAA"
    OUT = os.environ.get("RJ_LOOK_OUT", os.path.expanduser("~/MiamiBlueTransformer/12_game/look/fadeproof"))
    CLIP = float(os.environ.get("RJ_LOOK_CLIP", "0.5"))
    STAGE_MIS = [f"MI_Car{s}" for s in STAGES]
    ALL_MIS = STAGE_MIS + [f"MI_Graphite{s_}" for s_ in MIDS] + ["MI_CarLamp"]

    def guard(path):
        if not any(path == f or path.startswith(f + "/") for f in (G_MAT, G_MIS, G_LOOK, "/Game/RobotJet/Car/Proxy/Materials/M_WheelBlur")):
            raise RuntimeError(f"look_car writes only car material / look assets, not {path}")
        return path

    def save(asset):
        guard(asset.get_path_name())
        EAL.save_loaded_asset(asset, only_if_is_dirty=False)

    def jet_signature():
        m = unreal.load_asset(JET_MASTER)
        em = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        code = em.get_editor_property("code") if em else ""
        return {"n_expr": MEL.get_num_material_expressions(m),
                "scalars": sorted(str(x) for x in MEL.get_scalar_parameter_names(m)),
                "vectors": sorted(str(x) for x in MEL.get_vector_parameter_names(m)),
                "textures": sorted(str(x) for x in MEL.get_texture_parameter_names(m)),
                "custom_sha": hashlib.sha256(code.encode()).hexdigest()[:16],
                "blend": str(m.get_editor_property("blend_mode")), "shading": str(m.get_editor_property("shading_model"))}

    # ---------------------------------------------------------- master
    # StageFade -> the dither's AlphaThreshold. DitherTemporalAA at clip 0.5 draws nothing below ~0.15 and is about linear above
    # (measured, fadeproof2: drawn share 0 / .03 / .17 / .27 / .40 / .53 / .63 / .77 / .87 at 0.1 .. 0.9); the remap makes the
    # drawn share ~= StageFade (exact 0 and 1 at the ends), so the sidecars' linear stage_fade ramps can drive it as they are
    FADE_REMAP = "return F <= 0.0 ? 0.0 : (F >= 1.0 ? 1.0 : saturate(0.16 + 0.84 * F));"

    def add_fade_remap(mb, fade, call):
        rm = mb.custom(FADE_REMAP, [("F", fade)], -520, 760, out_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1,
                       desc="StageFade -> dither coverage (linear)")
        mb.link(rm, call, "Alpha Threshold")
        return rm

    def step_master():
        sig = jet_signature()
        REP.check("jet_master_signature", sig)
        cm = rjlib.load(CAR_MASTER)
        if cm is not None:
            meta = EAL.get_metadata_tag(cm, "RJLookJetSig")
            ver = EAL.get_metadata_tag(cm, "RJLookVersion")
            same = meta == json.dumps(sig, sort_keys=True) and abs(cm.get_editor_property("opacity_mask_clip_value") - CLIP) < 1e-6
            if same and ver == "3":
                REP.log("car master up to date (jet signature unchanged)")
                return cm
            if same and ver == "2":                      # v2 -> v3 in place: the StageFade remap between the scalar and the dither
                call = MEL.get_material_property_input_node(cm, unreal.MaterialProperty.MP_OPACITY_MASK)
                fade = MEL.get_inputs_for_material_expression(cm, call)[0]
                add_fade_remap(rjlib.MatBuilder(cm), fade, call)
                errs = MEL.recompile_material(cm)
                REP.check("car_master_compile_errors", [str(e) for e in errs] if errs else [])
                EAL.set_metadata_tag(cm, "RJLookVersion", "3")
                save(cm)
                REP.log("car master v2 -> v3 (StageFade remap)")
                return cm
            REP.log("car master rebuilt (jet signature / version / clip changed)")
            EAL.delete_asset(CAR_MASTER)
            unreal.SystemLibrary.collect_garbage()
        cm = EAL.duplicate_asset(JET_MASTER, guard(CAR_MASTER))
        if cm is None:
            raise RuntimeError("duplicate of the jet master failed")
        mb = rjlib.MatBuilder(cm)
        # StageFade -> DitherTemporalAA -> Opacity Mask
        cm.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        cm.set_editor_property("opacity_mask_clip_value", CLIP)
        fade = mb.scalar("StageFade", 1.0, -650, 700)
        fade.set_editor_property("group", "Car")
        fn = unreal.load_asset(DITHER)
        if fn is None:
            raise RuntimeError(f"{DITHER} missing")
        call = mb.node(unreal.MaterialExpressionMaterialFunctionCall, -400, 700)
        call.set_editor_property("material_function", fn)
        add_fade_remap(mb, fade, call)
        mb.out(call, unreal.MaterialProperty.MP_OPACITY_MASK)
        # lamp emission added to the jet's emissive (the enemy tint's Emis output)
        em = MEL.get_material_property_input_node(cm, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        try:
            em_out = MEL.get_material_property_input_node_output_name(cm, unreal.MaterialProperty.MP_EMISSIVE_COLOR) or "Emis"
        except Exception:
            em_out = "Emis"
        black = rjlib.load(f"{G_TEX}/T_CarLook_Black_mask")
        if black is None:
            raise RuntimeError("T_CarLook_Black_mask missing: run step tex before master")
        lm = mb.node(unreal.MaterialExpressionTextureSampleParameter2D, -900, 900, parameter_name="LampMaskTex",
                     sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        lm.set_editor_property("texture", black)
        lm.set_editor_property("group", "Car")
        lc = mb.vec("LampColor", (0.0, 0.0, 0.0), -650, 950); lc.set_editor_property("group", "Car")
        lo = mb.scalar("LampOn", 1.0, -650, 1050); lo.set_editor_property("group", "Car")
        m1 = mb.node(unreal.MaterialExpressionMultiply, -450, 900); mb.link(lm, m1, "A", "R"); mb.link(lc, m1, "B")
        m2 = mb.node(unreal.MaterialExpressionMultiply, -300, 950); mb.link(m1, m2, "A"); mb.link(lo, m2, "B")
        add = mb.node(unreal.MaterialExpressionAdd, -150, 500); mb.link(em, add, "A", em_out); mb.link(m2, add, "B")
        mb.out(add, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        errs = MEL.recompile_material(cm)
        REP.check("car_master_compile_errors", [str(e) for e in errs] if errs else [])
        EAL.set_metadata_tag(cm, "RJLookJetSig", json.dumps(sig, sort_keys=True))
        EAL.set_metadata_tag(cm, "RJLookVersion", "3")
        save(cm)
        REP.log("car master built", CAR_MASTER, "clip", CLIP)
        return cm

    # ---------------------------------------------------------- textures
    def import_tex(fname, kind, srcdir=None):
        name = os.path.splitext(fname)[0]
        path = f"{G_TEX}/{name}"
        src = f"{srcdir or LOOKSRC}/{fname}"
        if not os.path.exists(src):
            raise RuntimeError(f"{src} missing: run the prep (python3 look_car.py) first")
        sha = hashlib.sha256(open(src, "rb").read()).hexdigest()[:16]
        t = rjlib.load(path)
        if t is None or EAL.get_metadata_tag(t, "RJLookSha") != sha:
            rjlib.import_file(src, guard(G_TEX), None, name=name)
            t = rjlib.load(path)
            if t is None:
                raise RuntimeError(f"import failed {src}")
            EAL.set_metadata_tag(t, "RJLookSha", sha)
        if kind == "basecolor":
            setp(t, "srgb", True, REP)
            setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT, REP)
        else:
            setp(t, "srgb", False, REP)
            setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_MASKS, REP)
        save(t)
        return t

    def step_tex():
        got = {"classes_identity": classes_identity()}
        if not classes_identity():
            for st in STAGES:
                got[f"T_CarLook{st}_mask"] = import_tex(f"T_CarLook{st}_mask.png", "mask").get_path_name()
        for f, k in ((f"T_CarLook{VEH}_lamp.png", "mask"), ("T_CarLook_Black_mask.png", "mask"), ("T_CarLook_White_mask.png", "mask"),
                     *[(f"T_CarLook{s_}_graphite_basecolor.png", "basecolor") for s_ in MIDS],
                     ("T_CarLook_Graphite_mask.png", "mask"),
                     *[(f"T_CarLook_{n_.replace('MI_Car', '')}_{t_}.png", t_ if t_ == "basecolor" else "mask")
                       for n_ in LOOK["carmesh"] for t_ in ("basecolor", "mask")]):
            got[os.path.splitext(f)[0]] = import_tex(f, k).get_path_name()
        m34 = LOOK["mid34"]                                   # role midlook: stage 34's patched look (when it matches the export)
        if mid34_report() is not None:
            for k in ("basecolor", "mask"):
                got[m34[k]] = import_tex(m34[k] + m34["ext"][k], k, f"{EXPORT}/{m34['dir']}").get_path_name()
        else:
            got["mid34"] = "no patch for this export (patch_mid34_look.py): stage 34 keeps the export's look"
        REP.check("textures", got)

    # ---------------------------------------------------------- material instances
    def tex(name):
        t = rjlib.load(f"{G_TEX}/{name}")
        if t is None:
            raise RuntimeError(f"{G_TEX}/{name} missing (step tex)")
        return t

    def step_mis():
        cm = rjlib.load(CAR_MASTER)
        if cm is None:
            raise RuntimeError("car master missing (step master)")
        done = {}
        for name in ALL_MIS:
            mi = rjlib.load(f"{G_MIS}/{name}")
            if mi is None:
                REP.err(f"{name} missing", RuntimeError("no MI")); continue
            MEL.set_material_instance_parent(mi, cm)
            for k, v in LOOK["mi"].items():
                MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
            MEL.set_material_instance_scalar_parameter_value(mi, "StageFade", 1.0)
            MEL.set_material_instance_scalar_parameter_value(mi, "LampOn", 1.0)
            MEL.set_material_instance_vector_parameter_value(mi, "LampColor", unreal.LinearColor(0, 0, 0, 1))
            MEL.set_material_instance_texture_parameter_value(mi, "LampMaskTex", tex("T_CarLook_Black_mask"))
            if name in STAGE_MIS:
                st = name.replace("MI_Car", "")
                if classes_identity():                       # the import's own 5.3 mask (the export's class values)
                    mt = rjlib.load(f"{G_CHAR}/Textures/T_MS_Car{st}_mask")
                    if mt is None:
                        raise RuntimeError(f"T_MS_Car{st}_mask missing (run import_car_robot.py)")
                    MEL.set_material_instance_texture_parameter_value(mi, "MaskTex", mt)
                else:
                    MEL.set_material_instance_texture_parameter_value(mi, "MaskTex", tex(f"T_CarLook{st}_mask"))
                if st == VEH:
                    c = LOOK["tail_lamp"]["LampColor"]
                    MEL.set_material_instance_texture_parameter_value(mi, "LampMaskTex", tex(f"T_CarLook{VEH}_lamp"))
                    MEL.set_material_instance_vector_parameter_value(mi, "LampColor", unreal.LinearColor(c[0], c[1], c[2], 1))
            elif name.startswith("MI_Graphite"):
                g = LOOK["graphite"]
                MEL.set_material_instance_texture_parameter_value(mi, "BaseColorTex", tex(f"T_CarLook{name[-2:]}_graphite_basecolor"))
                MEL.set_material_instance_texture_parameter_value(mi, "MaskTex", tex("T_CarLook_Graphite_mask"))
                MEL.set_material_instance_scalar_parameter_value(mi, "NormalStrength", float(g["NormalStrength"]))
            elif name == "MI_CarLamp":
                hl = LOOK["head_lamp"]
                MEL.set_material_instance_texture_parameter_value(mi, "LampMaskTex", tex("T_CarLook_White_mask"))
                MEL.set_material_instance_vector_parameter_value(mi, "LampColor", unreal.LinearColor(*hl["LampColor"], 1))
                MEL.set_material_instance_vector_parameter_value(mi, "EyeGlow", unreal.LinearColor(*hl["EyeGlow"], 1))
            m34 = LOOK["mid34"]                              # role midlook: both stage-34 slots on the patched mid3 look
            if name in m34["mis"]:
                if mid34_report() is not None:
                    MEL.set_material_instance_texture_parameter_value(mi, "BaseColorTex", tex(m34["basecolor"]))
                    MEL.set_material_instance_texture_parameter_value(mi, "MaskTex", tex(m34["mask"]))
                    MEL.set_material_instance_scalar_parameter_value(mi, "NormalStrength", float(LOOK["mi"]["NormalStrength"]))
                elif name == f"MI_Car{m34['stage']}":         # no patch: the import's own basecolor (undo an earlier patch)
                    bt = rjlib.load(f"{G_CHAR}/Textures/T_MS_Car{m34['stage']}_basecolor")
                    if bt is not None:
                        MEL.set_material_instance_texture_parameter_value(mi, "BaseColorTex", bt)
            MEL.update_material_instance(mi)
            save(mi)
            done[name] = mi.get_editor_property("parent").get_path_name()
        REP.check("mis_parents", done)
        # textures no MI uses any more (after the MIs above point elsewhere): the duplicate masks when the classes are the
        # export's own, the round-1 constant graphite basecolor
        stale = [f"T_CarLook{st}_mask" for st in STAGES] if classes_identity() else []
        stale.append("T_CarLook_Graphite_basecolor")
        gone = {}
        for nm in stale:
            if EAL.does_asset_exist(f"{G_TEX}/{nm}"):
                gone[nm] = EAL.delete_asset(f"{G_TEX}/{nm}")
        REP.check("deleted_textures", gone)

    # ---------------------------------------------------------- role midlook: ONLY stage 34's patched look
    def step_mid34():
        """the two patched textures (imported when their source changed) on MI_Car34 + MI_Graphite34 (BaseColorTex, MaskTex,
        NormalStrength); nothing else is written: RJ_LOOK_STEPS=mid34,verify after a stage-34 patch (the full default run gives
        the same state through tex + mis)"""
        m34 = LOOK["mid34"]
        if mid34_report() is None:
            REP.log("mid34: no patch made from this export (Tools/blender/car/export/patch_mid34_look.py): nothing changed")
            return
        t = {k: import_tex(m34[k] + m34["ext"][k], k, f"{EXPORT}/{m34['dir']}") for k in ("basecolor", "mask")}
        done = {}
        for name in m34["mis"]:
            mi = rjlib.load(f"{G_MIS}/{name}")
            if mi is None:
                REP.err(f"{name} missing", RuntimeError("no MI")); continue
            MEL.set_material_instance_texture_parameter_value(mi, "BaseColorTex", t["basecolor"])
            MEL.set_material_instance_texture_parameter_value(mi, "MaskTex", t["mask"])
            MEL.set_material_instance_scalar_parameter_value(mi, "NormalStrength", float(LOOK["mi"]["NormalStrength"]))
            MEL.update_material_instance(mi)
            save(mi)
            done[name] = mi.get_editor_property("parent").get_path_name()
        REP.check("mid34_applied", {"textures": {k: v.get_path_name() for k, v in t.items()}, "mis_parents": done})

    # ---------------------------------------------------------- role carmesh: glass + tyre instances and their slots
    def save_mesh(sk):
        path = sk.get_path_name().split(".")[0]
        if path.rsplit("/", 1)[0] != G_CHAR or path.rsplit("/", 1)[1] not in MESHES:
            raise RuntimeError(f"look_car (carmesh) writes only the car stage meshes' slots, not {path}")
        EAL.save_loaded_asset(sk, only_if_is_dirty=False)

    def step_carmesh():
        cm = rjlib.load(CAR_MASTER)
        if cm is None:
            raise RuntimeError("car master missing (step master)")
        made, slots = {}, {}
        for name, c in LOOK["carmesh"].items():
            k = name.replace("MI_Car", "")
            mi, created = rjlib.ensure_asset(name, guard(G_MIS), unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            MEL.set_material_instance_parent(mi, cm)
            MEL.set_material_instance_texture_parameter_value(mi, "BaseColorTex", tex(f"T_CarLook_{k}_basecolor"))
            MEL.set_material_instance_texture_parameter_value(mi, "MaskTex", tex(f"T_CarLook_{k}_mask"))
            nt = rjlib.load(f"{G_CHAR}/Textures/T_MS_Car{VEH}_normal")
            if nt is not None:                                       # any normal map: NormalStrength 0 = flat
                MEL.set_material_instance_texture_parameter_value(mi, "NormalTex", nt)
            for pn in ("NormalStrength", "CoatRoughness", "Specular", "RoughnessScale"):
                MEL.set_material_instance_scalar_parameter_value(mi, pn, float(c[pn]))
            MEL.set_material_instance_scalar_parameter_value(mi, "StageFade", 1.0)
            MEL.set_material_instance_scalar_parameter_value(mi, "LampOn", 1.0)
            MEL.set_material_instance_vector_parameter_value(mi, "LampColor", unreal.LinearColor(0, 0, 0, 1))
            MEL.set_material_instance_vector_parameter_value(mi, "EyeGlow", unreal.LinearColor(0, 0, 0, 1))
            MEL.set_material_instance_texture_parameter_value(mi, "LampMaskTex", tex("T_CarLook_Black_mask"))
            MEL.update_material_instance(mi)
            save(mi)
            made[name] = {"created": bool(created), "parent": mi.get_editor_property("parent").get_path_name()}
            for m in MESHES:
                sk = rjlib.load(f"{G_CHAR}/{m}")
                if sk is None:
                    continue
                arr = list(sk.get_editor_property("materials"))
                hit = False
                for sm in arr:
                    sn = str(sm.get_editor_property("material_slot_name"))
                    isn = str(sm.get_editor_property("imported_material_slot_name"))
                    if sn.startswith(c["slot"]) or isn.startswith(c["slot"]):
                        sm.set_editor_property("material_interface", mi); hit = True
                        slots.setdefault(m, []).append([sn, name])
                if hit:
                    sk.set_editor_property("materials", arr)
                    save_mesh(sk)
        REP.check("carmesh", {"mis": made, "slots": slots})

    # ---------------------------------------------------------- the spin-blur rim's colour (a car material, path fixed in C++)
    WHEEL_BLUR = "/Game/RobotJet/Car/Proxy/Materials/M_WheelBlur"

    def step_wheelblur():
        m = rjlib.load(WHEEL_BLUR)
        if m is None:
            REP.log("no", WHEEL_BLUR); return
        e = MEL.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
        if not isinstance(e, unreal.MaterialExpressionVectorParameter) or str(e.get_editor_property("parameter_name")) != "Color":
            raise RuntimeError(f"{WHEEL_BLUR}: base colour is not the Color parameter ({e})")
        c = LOOK["wheel_blur_color"]
        old = e.get_editor_property("default_value")
        e.set_editor_property("default_value", unreal.LinearColor(c[0], c[1], c[2], 1.0))
        MEL.recompile_material(m)
        EAL.save_loaded_asset(m, only_if_is_dirty=False)
        REP.check("wheel_blur_color", {"was": [round(old.r, 4), round(old.g, 4), round(old.b, 4)], "now": c})

    # ---------------------------------------------------------- verify
    def mi_values(mi):
        e = {"parent": mi.get_editor_property("parent").get_path_name(), "scalars": {}, "vectors": {}, "textures": {}}
        for sp in mi.get_editor_property("scalar_parameter_values"):
            e["scalars"][str(sp.parameter_info.name)] = round(sp.parameter_value, 4)
        for vp in mi.get_editor_property("vector_parameter_values"):
            c = vp.parameter_value; e["vectors"][str(vp.parameter_info.name)] = [round(c.r, 4), round(c.g, 4), round(c.b, 4)]
        for tp in mi.get_editor_property("texture_parameter_values"):
            e["textures"][str(tp.parameter_info.name)] = tp.parameter_value.get_name() if tp.parameter_value else None
        return e

    def step_verify():
        REP.check("jet_master_signature_after", jet_signature())
        cm = rjlib.load(CAR_MASTER)
        REP.check("car_master", {"blend": str(cm.get_editor_property("blend_mode")), "clip": cm.get_editor_property("opacity_mask_clip_value"),
                                 "scalars": sorted(str(x) for x in MEL.get_scalar_parameter_names(cm)),
                                 "vectors": sorted(str(x) for x in MEL.get_vector_parameter_names(cm)),
                                 "textures": sorted(str(x) for x in MEL.get_texture_parameter_names(cm))})
        REP.check("mis", {n: mi_values(rjlib.load(f"{G_MIS}/{n}")) for n in ALL_MIS + list(LOOK["carmesh"]) if rjlib.load(f"{G_MIS}/{n}")})
        # role carmesh: every slot of every stage mesh carries StageFade (its material's parent chain has the parameter)
        fade = {}
        for m in MESHES:
            sk = rjlib.load(f"{G_CHAR}/{m}")
            if sk is None:
                continue
            for sm in sk.get_editor_property("materials"):
                mi = sm.get_editor_property("material_interface")
                ok = bool(mi) and "StageFade" in [str(x) for x in MEL.get_scalar_parameter_names(mi.get_base_material())]
                fade[f"{m}/{sm.get_editor_property('material_slot_name')}"] = ok
        REP.check("stagefade_on_every_slot", {"all": all(fade.values()), "slots": fade})
        if not all(fade.values()):
            REP.err("StageFade missing on a slot", RuntimeError(str([k for k, v in fade.items() if not v])))
        jet = {}
        for p in EAL.list_assets("/Game/RobotJet/Character/Materials", recursive=False, include_folder=False):
            a = unreal.load_asset(p)
            if isinstance(a, unreal.MaterialInstanceConstant):
                jet[a.get_name()] = a.get_editor_property("parent").get_name()
        REP.check("jet_mi_parents", jet)
        bad = [k for k, v in jet.items() if v != "M_RobotMaster"]
        if bad:
            REP.err("jet MIs not on M_RobotMaster", RuntimeError(str(bad)))
        meshes = {}
        for m in MESHES:
            sk = rjlib.load(f"{G_CHAR}/{m}")
            meshes[m] = [[str(s.get_editor_property("material_slot_name")),
                          s.get_editor_property("material_interface").get_name() if s.get_editor_property("material_interface") else None]
                         for s in sk.get_editor_property("materials")]
        REP.check("mesh_slots", meshes)
        rp = mid34_report()                                   # role midlook
        REP.check("mid34", {"patch": rp is not None, "texels": rp.get("texels") if rp else None,
                            "mis": {n: mi_values(rjlib.load(f"{G_MIS}/{n}"))["textures"] for n in LOOK["mid34"]["mis"]
                                    if rjlib.load(f"{G_MIS}/{n}")}})

    # ---------------------------------------------------------- commandlet captures (direct light only: identity / dither)
    EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    VV = unreal.Vector

    def spawn(cls, loc=(0, 0, 0), rot=(0, 0, 0)):
        return EAS.spawn_actor_from_class(cls, VV(*loc), unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))

    def capture_rig(world, w=1920, h=1080, fov=15.0, bias=2.5, source=None):
        rt = unreal.RenderingLibrary.create_render_target2d(world, w, h, unreal.TextureRenderTargetFormat.RTF_RGBA8,
                                                            unreal.LinearColor(0, 0, 0, 1), False)
        cap = spawn(unreal.SceneCapture2D, (4000, 0, 60))
        c = cap.capture_component2d
        c.set_editor_property("texture_target", rt)
        c.set_editor_property("capture_source", source or unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        c.set_editor_property("capture_every_frame", False)
        c.set_editor_property("capture_on_movement", False)
        c.set_editor_property("fov_angle", fov)
        pp = c.get_editor_property("post_process_settings")
        for k, v in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_bias", bias),
                     ("auto_exposure_apply_physical_camera_exposure", False), ("motion_blur_amount", 0.0), ("bloom_intensity", 0.0)):
            pp.set_editor_property("override_" + k, True)
            pp.set_editor_property(k, v)
        c.set_editor_property("post_process_settings", pp)
        return cap, c, rt

    def shoot(world, c, rt, name, cam, tgt, n=2):
        rot = unreal.MathLibrary.find_look_at_rotation(VV(*cam), VV(*tgt))
        c.set_world_location_and_rotation(VV(*cam), rot, False, False)
        for _ in range(n):
            c.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, OUT, name + ".png")

    def step_fadeproof():
        """in memory only: A = the MIs on the jet master (twice: the capture noise floor), B = the same MIs on the car master
        (StageFade 1 twice, LampOn 0), then StageFade .75 / .5 / .25 / 0 via MIDs; a base-colour pass per view gives the
        subject's silhouette. Lit grey walls behind every view. Nothing is saved."""
        os.makedirs(OUT, exist_ok=True)
        # an empty, never saved level: a loaded look level would keep MICs of the re-parented MIs on screen (stale shader maps)
        LES.new_level("/Temp/LookFadeProof", False)
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        jm, cm = unreal.load_asset(JET_MASTER), rjlib.load(CAR_MASTER)
        bsm = unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
        cube = unreal.load_asset("/Engine/BasicShapes/Cube")
        env = []
        for loc, scale in (((0, 0, -50), (1200, 1200, 1)), ((-2000, 0, 0), (1, 1200, 600)), ((0, -2000, 0), (1200, 1, 600))):
            b = spawn(unreal.StaticMeshActor, loc)
            b.static_mesh_component.set_static_mesh(cube)
            fm = unreal.MaterialLibrary.create_dynamic_material_instance(world, bsm)
            fm.set_vector_parameter_value("Color", unreal.LinearColor(0.45, 0.45, 0.45, 1))
            b.static_mesh_component.set_material(0, fm); b.set_actor_scale3d(VV(*scale)); env.append(b)
        sun = spawn(unreal.DirectionalLight, (0, 0, 1000), (-45, -150, 0)); sun.light_component.set_intensity(3.0)
        subj = {}
        for key, mesh, anim, t, loc in (("car", "SK_Car32", "A_CarPose", 0.25, (0, 0, 0)), ("robot", "SK_CarRobot43", "A_Idle", 0.0, (3000, 3000, 0))):
            a = spawn(unreal.SkeletalMeshActor, loc)
            k = a.skeletal_mesh_component
            k.set_skeletal_mesh_asset(unreal.load_asset(f"{G_CHAR}/{mesh}"))
            k.override_animation_data(unreal.load_asset(f"{G_CHAR}/Anims/{anim}"), False, False, t, 0.0)
            subj[key] = (a, k)
        cap, c, rt = capture_rig(world)
        views = {"car_side": ((3990, 0, 62), (0, 0, 62), "car"), "car_front": ((0, 4200, 62), (0, 0, 62), "car"),
                 "robot_front": ((3000, 3000 + 3910, 245), (3000, 3000, 245), "robot"),
                 "robot_side": ((3000 + 3910, 3000, 245), (3000, 3000, 245), "robot")}
        mis = {n: rjlib.load(f"{G_MIS}/{n}") for n in ALL_MIS}
        parents0 = {n: mi.get_editor_property("parent") for n, mi in mis.items()}
        res = {"views": list(views), "clip": cm.get_editor_property("opacity_mask_clip_value")}

        def reparent(m):
            for mi in mis.values():
                MEL.set_material_instance_parent(mi, m)
                MEL.update_material_instance(mi)          # re-caches the uniform expressions for the new shader map
            unreal.AutomationLibrary.finish_loading_before_screenshot()
        try:
            reparent(jm)                                     # A: every MI on the jet master
            for rep_i in ("", "2"):
                for v, (cam, tgt, _) in views.items():
                    shoot(world, c, rt, f"A{rep_i}_jet_{v}", cam, tgt)
            reparent(cm)                                     # B: the car master; MIDs carry StageFade / LampOn
            mids = {key: [k.create_dynamic_material_instance(i, m) for i, m in enumerate(k.get_materials())] for key, (a, k) in subj.items()}
            for fade, tag in ((1.0, "f100"), (1.0, "f100b"), (0.75, "f075"), (0.5, "f050"), (0.25, "f025"), (0.0, "f000")):
                for key in mids:
                    for d in mids[key]:
                        d.set_scalar_parameter_value("StageFade", fade)
                        d.set_scalar_parameter_value("LampOn", 0.0)
                unreal.AutomationLibrary.finish_loading_before_screenshot()
                for v, (cam, tgt, _) in views.items():
                    shoot(world, c, rt, f"B_car_{tag}_{v}", cam, tgt)
            for key in mids:                                 # silhouette pass (StageFade 1)
                for d in mids[key]:
                    d.set_scalar_parameter_value("StageFade", 1.0)
            c.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_BASE_COLOR)
            c.set_editor_property("primitive_render_mode", unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
            for v, (cam, tgt, key) in views.items():
                c.clear_show_only_components()
                c.show_only_actor_components(subj[key][0], False)
                shoot(world, c, rt, f"S_{v}", cam, tgt)
            # dither coverage per StageFade (base colour, the subject alone: a clipped pixel shows the black clear colour)
            cov_views = {k: views[k] for k in ("car_side", "robot_front")}
            for fv in [i / 10.0 for i in range(1, 10)]:
                for key in mids:
                    for d in mids[key]:
                        d.set_scalar_parameter_value("StageFade", fv)
                for v, (cam, tgt, key) in cov_views.items():
                    c.clear_show_only_components()
                    c.show_only_actor_components(subj[key][0], False)
                    shoot(world, c, rt, f"C_f{int(round(fv * 100)):03d}_{v}", cam, tgt, n=1)
            res["shots"] = sorted(f for f in os.listdir(OUT) if f.endswith(".png"))
        finally:
            for key, (a, k) in subj.items():                 # no MID may be drawn once the parents change back
                EAS.destroy_actor(a)
            for n, mi in mis.items():                        # back to what was loaded (nothing is saved here)
                MEL.set_material_instance_parent(mi, parents0[n])
                MEL.update_material_instance(mi)
        json.dump(res, open(f"{OUT}/fadeproof.json", "w"), indent=1, default=str)
        REP.check("fadeproof", res)

    # ---------------------------------------------------------- grey-box levels for the game's render runs
    BIAS = float(os.environ.get("RJ_LOOK_BIAS", "1.0"))
    BOX_SKY = float(os.environ.get("RJ_LOOK_SKY", "1.0"))       # sky light intensity (the grey IsSky dome, radiance 1)
    BOX_SUN = float(os.environ.get("RJ_LOOK_SUN", str(math.pi)))  # key light (lux), from the camera side, 45 deg up, 30 deg left
    BOX_GREY = float(os.environ.get("RJ_LOOK_GREY", "0.45"))     # wall albedo (the sheets' backdrop)
    BOX_FLOOR = float(os.environ.get("RJ_LOOK_FLOOR", "0.45"))   # floor albedo (a studio floor is dark: what the car's sides reflect)
    BOX_SOFTBOX = float(os.environ.get("RJ_LOOK_SOFTBOX", "0"))  # overhead softbox emissive (0 = none): what the hood / roof reflect
    BOX_SOFTBOX_X = float(os.environ.get("RJ_LOOK_SOFTBOX_X", "0"))   # its centre along x (cm; < 0 = behind the subjects)
    BOX_FILL = float(os.environ.get("RJ_LOOK_FILL", "0"))        # camera-axis fill (lux, 10 deg down, no shadows; 0 = none)
    # framing per level (UE cm): camera on +X looking -X (screen left = +Y), horizontal FOV 15 deg, 1920 x 1080; subjects at
    # the sheets' screen positions and scale (vehicle sheet: 1.83 px/cm, ground at y 654; robot sheet: 1.87 px/cm, feet at y 996)
    LEVELS = {
        "L_CarLook": {"cam": (3942.0, 0.0, 62.0), "wall_x": -2000.0,
                      "subjects": [("car_front", "SK_Car32", "A_CarPose", 0.25, (0.0, 258.0, 0.0), -90.0, None),
                                   ("car_side", "SK_Car32", "A_CarPose", 0.25, (0.0, -261.0, 0.0), 0.0, None)]},
        "L_RobotLook": {"cam": (3909.0, 0.0, 244.5), "wall_x": -800.0,
                        "subjects": [("robot_front", "SK_CarRobot43", "A_Idle", 0.0, (0.0, 254.0, 0.0), -90.0, None),
                                     ("robot_side", "SK_CarRobot43", "A_Idle", 0.0, (0.0, -256.0, 0.0), 0.0, None)]},
        # the mid stages' graphite: SK_CarStage41 (left) and SK_CarStage34 (right), front views in their bind poses
        "L_MidLook": {"cam": (3909.0, 0.0, 244.5), "wall_x": -800.0,
                      "subjects": [("mid41", "SK_CarStage41", None, 0.0, (0.0, 254.0, 0.0), -90.0, None),
                                   ("mid34", "SK_CarStage34", None, 0.0, (0.0, -256.0, 0.0), -90.0, None)]},
        # the dither check: the same car side view solid (left) and at StageFade 0.5 (right)
        "L_FadeLook": {"cam": (8355.0, 0.0, 62.0), "wall_x": -2000.0,
                       "subjects": [("fade_solid", "SK_Car32", "A_CarPose", 0.25, (0.0, 780.0, 0.0), 0.0, None),
                                    ("fade_075", "SK_Car32", "A_CarPose", 0.25, (0.0, 260.0, 0.0), 0.0, 0.75),
                                    ("fade_050", "SK_Car32", "A_CarPose", 0.25, (0.0, -260.0, 0.0), 0.0, 0.5),
                                    ("fade_025", "SK_Car32", "A_CarPose", 0.25, (0.0, -780.0, 0.0), 0.0, 0.25)]},
    }

    for _lv in LEVELS.values():                      # role carmesh: a tag without a stage (r9D: no 41) skips its subject
        _lv["subjects"] = [s_ for s_ in _lv["subjects"] if s_[1] in MESHES]

    LOOKMATS = {}

    def look_assets():
        """MI_LookGrey (BasicShapeMaterial, 0.45), M_LookSky (unlit IsSky dome), fade MICs: saved under /Game/RobotJet/Car/Look"""
        AT = unreal.AssetToolsHelpers.get_asset_tools()
        grey, _ = rjlib.ensure_asset("MI_LookGrey", guard(G_LOOK), unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(grey, unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
        MEL.set_material_instance_vector_parameter_value(grey, "Color", unreal.LinearColor(BOX_GREY, BOX_GREY, BOX_GREY, 1))
        MEL.update_material_instance(grey); save(grey)
        floor, _ = rjlib.ensure_asset("MI_LookFloor", guard(G_LOOK), unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(floor, unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
        MEL.set_material_instance_vector_parameter_value(floor, "Color", unreal.LinearColor(BOX_FLOOR, BOX_FLOOR, BOX_FLOOR, 1))
        MEL.update_material_instance(floor); save(floor)
        sb = rjlib.load(f"{G_LOOK}/M_LookSoftbox")
        if sb is None:
            sb = AT.create_asset("M_LookSoftbox", guard(G_LOOK), unreal.Material, unreal.MaterialFactoryNew())
            sb.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
            sb.set_editor_property("two_sided", True)
            mb = rjlib.MatBuilder(sb)
            mb.out(mb.vec("Emit", (1.0, 1.0, 1.0), -400, 0), unreal.MaterialProperty.MP_EMISSIVE_COLOR)
            MEL.recompile_material(sb); save(sb)
        sbi, _ = rjlib.ensure_asset("MI_LookSoftbox", guard(G_LOOK), unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(sbi, sb)
        MEL.set_material_instance_vector_parameter_value(sbi, "Emit", unreal.LinearColor(BOX_SOFTBOX, BOX_SOFTBOX, BOX_SOFTBOX, 1))
        MEL.update_material_instance(sbi); save(sbi)
        LOOKMATS["floor"], LOOKMATS["softbox"] = floor, sbi
        sky = rjlib.load(f"{G_LOOK}/M_LookSky")
        if sky is None:
            sky = AT.create_asset("M_LookSky", guard(G_LOOK), unreal.Material, unreal.MaterialFactoryNew())
            sky.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
            sky.set_editor_property("is_sky", True)
            sky.set_editor_property("two_sided", True)
            mb = rjlib.MatBuilder(sky)
            mb.out(mb.vec("SkyColor", (1.0, 1.0, 1.0), -400, 0), unreal.MaterialProperty.MP_EMISSIVE_COLOR)
            MEL.recompile_material(sky); save(sky)
        fades = {}
        for fv in (0.75, 0.5, 0.25):
            for base in ("MI_Car32", "MI_CarLamp"):
                mi, _ = rjlib.ensure_asset(f"MI_LookFade{int(fv * 100):03d}_{base[3:]}", guard(G_LOOK), unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
                MEL.set_material_instance_parent(mi, rjlib.load(f"{G_MIS}/{base}"))
                MEL.set_material_instance_scalar_parameter_value(mi, "StageFade", fv)
                MEL.update_material_instance(mi); save(mi)
                fades[(fv, base)] = mi
        return grey, sky, fades

    def place_subject(sub, fades):
        key, mesh, anim, t, loc, yaw, fade = sub
        a = spawn(unreal.SkeletalMeshActor, loc, (0.0, yaw, 0.0))
        a.set_actor_label(key)
        k = a.skeletal_mesh_component
        k.set_skeletal_mesh_asset(unreal.load_asset(f"{G_CHAR}/{mesh}"))
        if anim is None:                                     # the mesh's bind pose
            return a
        k.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
        ad = unreal.SingleAnimationPlayData()
        ad.set_editor_property("anim_to_play", unreal.load_asset(f"{G_CHAR}/Anims/{anim}"))
        ad.set_editor_property("saved_looping", False)
        ad.set_editor_property("saved_playing", False)
        ad.set_editor_property("saved_position", float(t))
        ad.set_editor_property("saved_play_rate", 0.0)
        k.set_editor_property("animation_data", ad)
        k.override_animation_data(ad.get_editor_property("anim_to_play"), False, False, float(t), 0.0)
        if fade is not None:
            for i, m in enumerate(k.get_materials()):
                nm = m.get_name() if m else ""
                if nm in ("MI_Car32", "MI_CarLamp"):
                    k.set_material(i, fades[(fade, nm)])
        return a

    def step_lookbox():
        os.makedirs(OUT, exist_ok=True)
        grey, sky, fades = look_assets()
        cube = unreal.load_asset("/Engine/BasicShapes/Cube")
        sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
        made = {}
        for lname, L in LEVELS.items():
            path = f"{G_LOOK}/{lname}"
            guard(path)
            if EAL.does_asset_exist(path):                   # rebuilt in place: load it and clear its actors
                if not LES.load_level(path):
                    raise RuntimeError(f"load_level {path} failed")
                for a in EAS.get_all_level_actors():
                    if not isinstance(a, (unreal.WorldSettings, unreal.Brush)):
                        EAS.destroy_actor(a)
            elif not LES.new_level(path, False):
                raise RuntimeError(f"new_level {path} failed")
            boxes = [((0.0, 0.0, -50.0), (1200.0, 1200.0, 1.0), LOOKMATS["floor"]), ((L["wall_x"] - 50.0, 0.0, 0.0), (1.0, 1200.0, 600.0), grey)]
            if BOX_SOFTBOX > 0:                              # 8 x 24 m panel 9 m up, no shadow
                boxes.append(((BOX_SOFTBOX_X, 0.0, 905.0), (8.0, 24.0, 0.1), LOOKMATS["softbox"]))
            for loc, scale, mat in boxes:
                b = spawn(unreal.StaticMeshActor, loc)
                b.static_mesh_component.set_static_mesh(cube)
                b.static_mesh_component.set_material(0, mat)
                b.set_actor_scale3d(VV(*scale))
                if mat is LOOKMATS["softbox"]:
                    b.static_mesh_component.set_cast_shadow(False)
            dome = spawn(unreal.StaticMeshActor, (0, 0, 0))
            dome.static_mesh_component.set_static_mesh(sphere)
            dome.static_mesh_component.set_material(0, sky)
            dome.static_mesh_component.set_cast_shadow(False)
            dome.set_actor_scale3d(VV(2000.0, 2000.0, 2000.0))
            sl = spawn(unreal.SkyLight, (0, 0, 500))
            slc = sl.light_component
            slc.set_mobility(unreal.ComponentMobility.MOVABLE)
            setp(slc, "real_time_capture", True, REP)
            slc.set_intensity(BOX_SKY)
            sun = spawn(unreal.DirectionalLight, (0, 0, 1000), (-45.0, -150.0, 0.0))
            lc = sun.light_component
            lc.set_mobility(unreal.ComponentMobility.MOVABLE)
            lc.set_intensity(BOX_SUN)
            lc.set_light_color(unreal.LinearColor(1, 1, 1, 1))
            setp(lc, "light_source_angle", 2.0, REP)
            if BOX_FILL > 0:
                fl = spawn(unreal.DirectionalLight, (0, 0, 1200), (-10.0, 180.0, 0.0))
                flc = fl.light_component
                flc.set_mobility(unreal.ComponentMobility.MOVABLE)
                flc.set_intensity(BOX_FILL)
                flc.set_light_color(unreal.LinearColor(1, 1, 1, 1))
                flc.set_cast_shadows(False)
            cam = spawn(unreal.CameraActor, L["cam"], (0.0, 180.0, 0.0))
            cam.set_actor_label("LookCamera")
            setp(cam, "auto_activate_for_player", unreal.AutoReceiveInput.PLAYER0, REP)
            cc = cam.camera_component
            cc.set_editor_property("field_of_view", 15.0)
            cc.set_editor_property("constrain_aspect_ratio", False)
            pp = unreal.PostProcessSettings()                # a fresh struct (a get_editor_property copy went stale once)
            for k, v in (("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_bias", BIAS),
                         ("auto_exposure_apply_physical_camera_exposure", False), ("motion_blur_amount", 0.0),
                         ("white_temp", 6500.0), ("bloom_intensity", 0.3), ("bloom_threshold", 1.0),
                         ("vignette_intensity", 0.0), ("scene_fringe_intensity", 0.0)):
                pp.set_editor_property("override_" + k, True)
                pp.set_editor_property(k, v)
            cc.set_editor_property("post_process_settings", pp)
            cc.set_editor_property("post_process_blend_weight", 1.0)
            ps = spawn(unreal.PlayerStart, (L["cam"][0] + 4000.0, 0.0, 300.0), (0.0, 0.0, 0.0))
            ps.set_editor_property("player_start_tag", "LookStart")
            subs = [place_subject(sub, fades) for sub in L["subjects"]]
            wobj = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
            ok = bool(EAL.save_loaded_asset(wobj, only_if_is_dirty=False))   # (LES.save_current_level() asks revision control for an existing map)
            if not ok:
                ok = bool(LES.save_current_level())
            made[lname] = {"saved": ok, "bias": BIAS, "sky": BOX_SKY, "sun": BOX_SUN, "wall": BOX_GREY, "floor": BOX_FLOOR, "softbox": BOX_SOFTBOX, "softbox_x": BOX_SOFTBOX_X, "fill": BOX_FILL,
                           "subjects": [s.get_actor_label() for s in subs]}
            # class-ID pass of this framing (commandlet capture, the same camera; materials swapped in memory, not saved)
            world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
            idm = id_material()
            orig = {a.get_actor_label(): [a.skeletal_mesh_component.get_material(i) for i in range(len(a.skeletal_mesh_component.get_materials()))] for a in subs}
            overridden = {a.get_actor_label(): list(a.skeletal_mesh_component.get_editor_property("override_materials")) for a in subs}
            for a in subs:
                k = a.skeletal_mesh_component
                for i, m in enumerate(k.get_materials()):
                    d = unreal.MaterialLibrary.create_dynamic_material_instance(world, idm)
                    nm = m.get_name() if m else ""
                    if "Lamp" in nm:
                        d.set_scalar_parameter_value("UseID", 1.0)
                        d.set_vector_parameter_value("IDColor", unreal.LinearColor(1, 1, 0, 1))
                    else:
                        tx = None
                        mi = m
                        while mi is not None and tx is None and isinstance(mi, unreal.MaterialInstance):
                            for tp in mi.get_editor_property("texture_parameter_values"):
                                if str(tp.parameter_info.name) == "MaskTex":
                                    tx = tp.parameter_value
                            mi = mi.get_editor_property("parent")
                        if tx is not None:
                            d.set_texture_parameter_value("MaskTex", tx)
                    k.set_material(i, d)
            unreal.AutomationLibrary.finish_loading_before_screenshot()
            capa, c, rt = capture_rig(world, source=unreal.SceneCaptureSource.SCS_BASE_COLOR)
            c.set_editor_property("primitive_render_mode", unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
            cam_loc = L["cam"]
            tgt = (cam_loc[0] - 1000.0, cam_loc[1], cam_loc[2])
            c.clear_show_only_components()
            for a in subs:
                c.show_only_actor_components(a, False)
            shoot(world, c, rt, f"lookbox_id_{lname}", cam_loc, tgt)
            for a in subs:                                   # one silhouette per subject (show only that one)
                c.clear_show_only_components()
                c.show_only_actor_components(a, False)
                shoot(world, c, rt, f"lookbox_sil_{lname}_{a.get_actor_label()}", cam_loc, tgt)
            EAS.destroy_actor(capa)
            for a in subs:                                   # back to the saved state, saved again (clean for the next load)
                a.skeletal_mesh_component.set_editor_property("override_materials", overridden[a.get_actor_label()])
            EAL.save_loaded_asset(wobj, only_if_is_dirty=False)
        for oldmi in ("MI_LookFade05_Car32", "MI_LookFade05_CarLamp"):     # round-1 names, no longer referenced
            if EAL.does_asset_exist(f"{G_LOOK}/{oldmi}"):
                REP.log("delete", oldmi, EAL.delete_asset(f"{G_LOOK}/{oldmi}"))
        REP.check("lookbox", made)

    _IDM = {}

    def id_material():
        if "m" in _IDM:
            return _IDM["m"]
        AT = unreal.AssetToolsHelpers.get_asset_tools()
        m = AT.create_asset("M_LookIDTmp", G_LOOK + "/_tmp", unreal.Material, unreal.MaterialFactoryNew())   # never saved
        m.set_editor_property("used_with_skeletal_mesh", True)
        m.set_editor_property("used_with_morph_targets", True)
        mb = rjlib.MatBuilder(m)
        tp = mb.node(unreal.MaterialExpressionTextureSampleParameter2D, -700, 0, parameter_name="MaskTex",
                     sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        tp.set_editor_property("texture", tex("T_CarLook_Black_mask"))
        idc = mb.vec("IDColor", (0, 0, 0), -700, 300)
        use = mb.scalar("UseID", 0.0, -700, 450)
        lp = mb.node(unreal.MaterialExpressionLinearInterpolate, -300, 100)
        mb.link(tp, lp, "A", "RGB"); mb.link(idc, lp, "B"); mb.link(use, lp, "Alpha")
        mb.out(lp, unreal.MaterialProperty.MP_BASE_COLOR)
        MEL.recompile_material(m)
        _IDM["m"] = m
        return m

    # ---------------------------------------------------------- run
    for st in STEPS:
        try:
            REP.log("step", st)
            {"master": step_master, "tex": step_tex, "mis": step_mis, "verify": step_verify, "fadeproof": step_fadeproof,
             "lookbox": step_lookbox, "wheelblur": step_wheelblur, "carmesh": step_carmesh, "mid34": step_mid34}[st]()
        except Exception as ex:
            REP.err(f"step {st}", ex)
            break
    REP.save()


if __name__ == "__main__":
    {"unreal": ue_main, "blender": blender_dump, "prep": prep}[_mode()]()
