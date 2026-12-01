"""Shared helpers for the ue_content build scripts (run inside UnrealEditor-Cmd -run=pythonscript).
Every script: `import sys, os; sys.path.insert(0, os.path.dirname(__file__)); import rjlib`."""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import json, os, time, traceback
import unreal

R = f"{RJ_ROOT}"
SA = f"{R}/SourceArt"
OUT = f"{R}/Tools/ue/content/_out"
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary


class Report:
    def __init__(self, name):
        self.name = name
        self.t0 = time.time()
        self.d = {"script": name, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "log": [], "errors": [], "checks": {}}
        os.makedirs(OUT, exist_ok=True)

    def log(self, *a):
        s = " ".join(str(x) for x in a)
        self.d["log"].append(f"{time.time() - self.t0:7.1f} {s}")
        unreal.log_warning(f"RJC[{self.name}] {s}")

    def err(self, where, ex=None):
        tb = traceback.format_exc() if ex is not None else ""
        self.d["errors"].append({"where": where, "error": str(ex) if ex is not None else "", "tb": tb[-2000:]})
        unreal.log_error(f"RJC[{self.name}] ERROR {where}: {ex}\n{tb}")

    def check(self, key, value):
        self.d["checks"][key] = value

    def save(self):
        self.d["seconds"] = round(time.time() - self.t0, 1)
        self.d["ok"] = not self.d["errors"]
        with open(f"{OUT}/{self.name}.json", "w") as f:
            json.dump(self.d, f, indent=1, default=str)
        unreal.log_warning(f"RJC[{self.name}] DONE ok={self.d['ok']} errors={len(self.d['errors'])} {self.d['seconds']} s")


def setp(obj, name, val, rep=None):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception as ex:
        if rep:
            rep.log("setp fail", type(obj).__name__, name, ex)
        return False


def load(path):
    return EAL.load_asset(path) if EAL.does_asset_exist(path) else None


def ensure_asset(name, folder, cls, factory):
    """Load folder/name if it exists with the right class, else create it."""
    path = f"{folder}/{name}"
    a = load(path)
    if a is not None and isinstance(a, cls):
        return a, False
    if a is not None:
        EAL.delete_asset(path)
        unreal.SystemLibrary.collect_garbage()
    a = AT.create_asset(name, folder, cls, factory)
    if a is None:
        raise RuntimeError(f"create_asset failed {path}")
    return a, True


def import_file(filename, dest, pipeline=None, name=None, replace=True):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", filename)
    task.set_editor_property("destination_path", dest)
    if name:
        task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", replace)
    task.set_editor_property("save", False)
    if pipeline is not None:
        so = unreal.InterchangePipelineStackOverride()
        so.add_pipeline(pipeline)
        task.set_editor_property("options", so)
    AT.import_asset_tasks([task])
    return [str(p) for p in task.get_editor_property("imported_object_paths")]


def save_folder(folder):
    return EAL.save_directory(folder, only_if_is_dirty=False, recursive=True)


def asset_class(path):
    d = unreal.EditorAssetLibrary.find_asset_data(path)
    return str(d.asset_class_path.asset_name) if d else None


def fix_redirectors(folder, rep=None):
    reds = []
    for p in EAL.list_assets(folder, recursive=True, include_folder=False):
        if asset_class(p) == "ObjectRedirector":
            reds.append(unreal.load_asset(p))
    if reds:
        AT.fixup_referencers(reds)
        if rep:
            rep.log("fixed redirectors", len(reds))
    return len(reds)


def folder_bytes(rel):
    p = f"{R}/Content/{rel}"
    n = 0
    for dp, _, fs in os.walk(p):
        for f in fs:
            n += os.path.getsize(os.path.join(dp, f))
    return n


def build_sky(rep, eas, spatial=None):
    """Sun / SkyAtmosphere / SkyLight / VolumetricCloud / HeightFog / unbound PostProcess per SPEC 5 (same values as L_Test).
    spatial=False marks every actor not spatially loaded (World Partition). Returns the actors."""
    out = []
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 50000), unreal.Rotator(roll=0.0, pitch=-59.3, yaw=-64.4))
    sun.set_actor_label("Sun")
    lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(lc, "atmosphere_sun_light", True, rep)
    setp(lc, "intensity", 10.0, rep)
    setp(lc, "light_color", unreal.Color(r=255, g=230, b=194, a=255), rep)   # (1.0, 0.90, 0.76)
    setp(lc, "light_source_angle", 0.55, rep)
    try:
        lc.set_lighting_channels(True, True, False)
    except Exception as ex:
        rep.log("sun lighting channels", ex)
    out.append(sun)
    atm = eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    atm.set_actor_label("SkyAtmosphere")
    out.append(atm)
    sl = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1000), unreal.Rotator(0, 0, 0))
    sl.set_actor_label("SkyLight")
    slc = sl.get_component_by_class(unreal.SkyLightComponent)
    slc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(slc, "real_time_capture", True, rep)
    setp(slc, "intensity", 0.8, rep)
    out.append(sl)
    cl = eas.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    cl.set_actor_label("VolumetricCloud")
    cc = cl.get_component_by_class(unreal.VolumetricCloudComponent)
    setp(cc, "layer_bottom_altitude", 1.5, rep)   # km
    setp(cc, "layer_height", 1.75, rep)
    out.append(cl)
    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    fog.set_actor_label("HeightFog")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    setp(fc, "start_distance", 8000.0, rep)
    setp(fc, "fog_density", 0.012, rep)
    setp(fc, "fog_height_falloff", 0.2, rep)
    setp(fc, "fog_inscattering_luminance", unreal.LinearColor(0.55, 0.62, 0.72, 1.0), rep)
    out.append(fog)
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    ppv.set_actor_label("PostProcess")
    ppv.set_editor_property("unbound", True)
    s = ppv.get_editor_property("settings")
    for k, v in (("white_temp", 6800.0), ("bloom_intensity", 0.3), ("vignette_intensity", 0.25), ("motion_blur_amount", 0.25)):
        setp(s, "override_" + k, True, rep)
        setp(s, k, v, rep)
    setp(s, "override_color_saturation", True, rep)
    setp(s, "color_saturation", unreal.Vector4(1.12, 1.12, 1.12, 1.0), rep)
    setp(s, "override_auto_exposure_method", True, rep)
    setp(s, "auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM, rep)
    setp(s, "override_dynamic_global_illumination_method", True, rep)
    setp(s, "dynamic_global_illumination_method", unreal.DynamicGlobalIlluminationMethod.LUMEN, rep)
    setp(s, "override_reflection_method", True, rep)
    setp(s, "reflection_method", unreal.ReflectionMethod.LUMEN, rep)
    ppv.set_editor_property("settings", s)
    out.append(ppv)
    if spatial is not None:
        for a in out:
            setp(a, "is_spatially_loaded", bool(spatial), rep)
    return out


def import_texture(src, folder, name, kind, rep=None):
    """Import (or reuse) a texture; kind basecolor (sRGB) / normal (OpenGL source: green flipped) / mask (linear)."""
    path = f"{folder}/{name}"
    t = load(path)
    if t is None:
        import_file(src, folder, None, name=name)
        t = load(path)
    if t is None:
        raise RuntimeError(f"texture import failed {src}")
    if kind == "basecolor":
        setp(t, "srgb", True, rep)
        setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT, rep)
    elif kind == "normal":
        setp(t, "srgb", False, rep)
        setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP, rep)
        setp(t, "flip_green_channel", True, rep)
    else:
        setp(t, "srgb", False, rep)
        setp(t, "compression_settings", unreal.TextureCompressionSettings.TC_MASKS, rep)
    EAL.save_loaded_asset(t)
    return t


def mkstruct(cls, **kw):
    """UE structs whose constructors refuse keywords: create, then set each property."""
    o = cls()
    for k, v in kw.items():
        o.set_editor_property(k, v)
    return o


class MatBuilder:
    """Small helper around MaterialEditingLibrary node creation (x advances left to right)."""
    def __init__(self, m):
        self.m = m

    def node(self, cls, x, y, **props):
        e = MEL.create_material_expression(self.m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def const(self, v, x, y):
        if isinstance(v, (int, float)):
            return self.node(unreal.MaterialExpressionConstant, x, y, r=float(v))
        if len(v) == 2:
            return self.node(unreal.MaterialExpressionConstant2Vector, x, y, r=float(v[0]), g=float(v[1]))
        return self.node(unreal.MaterialExpressionConstant3Vector, x, y, constant=unreal.LinearColor(v[0], v[1], v[2], 1.0))

    def scalar(self, name, v, x, y):
        return self.node(unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=float(v))

    def vec(self, name, v, x, y):
        a = v[3] if len(v) > 3 else 1.0
        return self.node(unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name,
                         default_value=unreal.LinearColor(v[0], v[1], v[2], a))

    def link(self, a, b, pin="", out=""):
        ok = MEL.connect_material_expressions(a, out, b, pin)
        if not ok:
            raise RuntimeError(f"connect failed {a.get_name()}:{out} -> {b.get_name()}:{pin}")
        return b

    def op(self, cls, a, b, x, y):
        e = self.node(cls, x, y)
        self.link(a, e, "A")
        if isinstance(b, (int, float)):
            e.set_editor_property("const_b", float(b))
        else:
            self.link(b, e, "B")
        return e

    def out(self, e, prop, out=""):
        if not MEL.connect_material_property(e, out, prop):
            raise RuntimeError(f"connect property failed {prop}")

    def custom(self, code, inputs, x, y, out_type=None, extra_outputs=None, desc="Custom"):
        c = self.node(unreal.MaterialExpressionCustom, x, y)
        c.set_editor_property("code", code)
        c.set_editor_property("description", desc)
        c.set_editor_property("output_type", out_type or unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        c.set_editor_property("inputs", [mkstruct(unreal.CustomInput, input_name=n) for n, _ in inputs])
        if extra_outputs:
            c.set_editor_property("additional_outputs", [mkstruct(unreal.CustomOutput, output_name=n, output_type=t) for n, t in extra_outputs])
        for n, src in inputs:
            if isinstance(src, tuple):
                self.link(src[0], c, n, src[1])
            else:
                self.link(src, c, n)
        return c
