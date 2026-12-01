import bpy, json
out = {}
for mn in ["tripo_part_0_material", "tripo_part_6_material", "tripo_node_52f58da8-29ea-4faf-84af-e9117fba3ac8_material", "tripo_node_99fd92b4-2bed-4e57-8167-ad045f994825_material"]:
    m = bpy.data.materials[mn]; nt = m.node_tree
    links = [f"{l.from_node.type}:{l.from_socket.name} -> {l.to_node.type}:{l.to_socket.name}" for l in nt.links
             if l.to_node.type in ("BSDF_PRINCIPLED", "NORMAL_MAP", "OUTPUT_MATERIAL", "MIX_SHADER", "BUMP")]
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    vals = {k: (round(b.inputs[k].default_value, 3) if not b.inputs[k].is_linked else "linked") for k in
            ("Metallic", "Roughness", "Coat Weight", "Coat Roughness", "Specular IOR Level", "Alpha", "IOR")}
    nm = [round(n.inputs["Strength"].default_value, 3) for n in nt.nodes if n.type == "NORMAL_MAP"]
    imgs = [(n.image.name, n.image.colorspace_settings.name, n.interpolation, n.image.alpha_mode) for n in nt.nodes if n.type == "TEX_IMAGE" and n.image]
    out[mn] = {"links": links, "bsdf": vals, "normal_strength": nm, "images": imgs, "render_method": getattr(m, "surface_render_method", None),
               "nodes": len(nt.nodes), "uv_maps": [n.uv_map for n in nt.nodes if n.type == "NORMAL_MAP"]}
print("MATPROBE " + json.dumps(out))
