"""GPU final-render bridge for 3d-agent (Blender headless, Cycles OptiX/CUDA).

3d-agent's built-in preview renderer is CPU-only on purpose (tiny, zero-GPU, ~ms) for fast
iteration. For the final, polished hero image on a discrete GPU (e.g. RTX 4060), export a
`.glb` from 3d-agent and render it here with Blender Cycles on the GPU:

    blender --background --python scripts/render_gpu_blender.py -- \
        --input out/scene.glb --output out/hero.png \
        --quality hero --device OPTIX --samples 160 --width 1920 --height 1080

Options after `--`:
    --input PATH        .glb exported by sculta/3d-agent (required)
    --output PATH       PNG output (default: <input>.gpu.png)
    --device NAME       OPTIX | CUDA | CPU (default OPTIX, falls back CUDA -> CPU)
    --quality NAME      draft | standard | hero (default standard) - bounce depth, adaptive
                        sampling, bloom, light softness and color look presets
    --look NAME         AgX look override (default: "AgX - Medium High Contrast" for hero/standard)
    --samples N         Cycles samples (default: 96 draft=32 / standard=96 / hero=160)
    --width N / --height N  resolution (default 1280 x 720)
    --azimuth DEG       camera azimuth around Z (default 145, i.e. +X/+Y like the CPU iso view)
    --elevation DEG     camera elevation above horizon (default 26)
    --lens MM           camera focal length (default 50)
    --zoom F            camera distance multiplier (<1 = closer, default 1.0)
    --target X,Y,Z      look-at point override (default: scene bounding-box center)
    --no-ground         do not add a backdrop ground plane
    --no-denoise        disable Cycles denoising
    --transparent       transparent film (no world background/ground)
    --exposure EV       film exposure (default 0.0)
    --bloom / --no-bloom  override bloom (glare) on/off (default: on for standard/hero, off for draft)
    --dof               enable depth of field focused on the scene center
    --fstop F           aperture f-stop when --dof is used (default 2.8)

The script prints the selected Cycles device(s) so you can confirm the GPU
(e.g. "NVIDIA GeForce RTX 4060 Laptop GPU (OPTIX)") is actually being used.
"""

import math
import os
import sys
import time

import bpy
from mathutils import Vector

QUALITY = {
    "draft": {
        "samples": 32, "max_bounces": 4, "diffuse": 2, "glossy": 2, "transmission": 4,
        "transparent": 4, "bloom": False, "bloom_strength": 0.0, "bloom_threshold": 1.0,
        "bloom_size": 0.4, "adaptive": False, "adaptive_threshold": 0.05, "adaptive_min": 16,
        "look": "AgX - Base Contrast", "key_softness": 1.4, "ground_rough": 0.85,
    },
    "standard": {
        "samples": 96, "max_bounces": 8, "diffuse": 4, "glossy": 4, "transmission": 6,
        "transparent": 8, "bloom": True, "bloom_strength": 0.18, "bloom_threshold": 1.1,
        "bloom_size": 0.45, "adaptive": True, "adaptive_threshold": 0.02, "adaptive_min": 24,
        "look": "AgX - Medium High Contrast", "key_softness": 1.6, "ground_rough": 0.80,
    },
    "hero": {
        "samples": 128, "max_bounces": 10, "diffuse": 4, "glossy": 4, "transmission": 6,
        "transparent": 8, "bloom": True, "bloom_strength": 0.28, "bloom_threshold": 1.0,
        "bloom_size": 0.55, "adaptive": True, "adaptive_threshold": 0.02, "adaptive_min": 24,
        "look": "AgX - Medium High Contrast", "key_softness": 1.9, "ground_rough": 0.74,
    },
}


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    opts = {
        "input": None,
        "output": None,
        "device": "OPTIX",
        "quality": "standard",
        "look": None,
        "samples": None,
        "width": 1280,
        "height": 720,
        "azimuth": 145.0,
        "elevation": 26.0,
        "lens": 50.0,
        "zoom": 1.0,
        "target": None,
        "ground": True,
        "denoise": True,
        "transparent": False,
        "exposure": 0.0,
        "bloom": None,
        "dof": False,
        "fstop": 2.8,
    }
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--input":
            opts["input"] = argv[i + 1]; i += 2
        elif a == "--output":
            opts["output"] = argv[i + 1]; i += 2
        elif a == "--device":
            opts["device"] = argv[i + 1].upper(); i += 2
        elif a == "--quality":
            opts["quality"] = argv[i + 1].lower(); i += 2
        elif a == "--look":
            opts["look"] = argv[i + 1]; i += 2
        elif a == "--samples":
            opts["samples"] = int(argv[i + 1]); i += 2
        elif a == "--width":
            opts["width"] = int(argv[i + 1]); i += 2
        elif a == "--height":
            opts["height"] = int(argv[i + 1]); i += 2
        elif a == "--azimuth":
            opts["azimuth"] = float(argv[i + 1]); i += 2
        elif a == "--elevation":
            opts["elevation"] = float(argv[i + 1]); i += 2
        elif a == "--lens":
            opts["lens"] = float(argv[i + 1]); i += 2
        elif a == "--zoom":
            opts["zoom"] = float(argv[i + 1]); i += 2
        elif a == "--target":
            opts["target"] = tuple(float(v) for v in argv[i + 1].split(",")); i += 2
        elif a == "--exposure":
            opts["exposure"] = float(argv[i + 1]); i += 2
        elif a == "--fstop":
            opts["fstop"] = float(argv[i + 1]); i += 2
        elif a == "--no-ground":
            opts["ground"] = False; i += 1
        elif a == "--no-denoise":
            opts["denoise"] = False; i += 1
        elif a == "--transparent":
            opts["transparent"] = True; i += 1
        elif a == "--bloom":
            opts["bloom"] = True; i += 1
        elif a == "--no-bloom":
            opts["bloom"] = False; i += 1
        elif a == "--dof":
            opts["dof"] = True; i += 1
        elif a in ("-h", "--help"):
            print(__doc__)
            sys.exit(0)
        else:
            raise SystemExit(f"unknown option: {a} (see --help)")
    if not opts["input"]:
        raise SystemExit("--input is required")
    if opts["quality"] not in QUALITY:
        raise SystemExit(f"--quality must be one of {list(QUALITY)}")
    if not opts["output"]:
        root, _ = os.path.splitext(opts["input"])
        opts["output"] = root + ".gpu.png"
    q = QUALITY[opts["quality"]]
    if opts["samples"] is None:
        opts["samples"] = q["samples"]
    if opts["bloom"] is None:
        opts["bloom"] = q["bloom"]
    if opts["look"] is None:
        opts["look"] = q["look"]
    return opts


def setup_cycles_gpu(scene, requested):
    """Configure Cycles for GPU (OptiX -> CUDA -> CPU fallback) and return device names."""
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in [requested] + [b for b in ("OPTIX", "CUDA") if b != requested] + ["CPU"]:
        try:
            if backend == "CPU":
                prefs.compute_device_type = "NONE"
                scene.cycles.device = "CPU"
                return ["CPU"]
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
            if not gpus:
                continue
            for d in prefs.devices:
                d.use = d.type == backend
            scene.cycles.device = "GPU"
            return [f"{d.name} ({d.type})" for d in gpus]
        except Exception as exc:  # noqa: BLE001 - backend probing must fall through
            print(f"[3d-agent-gpu] backend {backend} unavailable: {exc}")
    scene.cycles.device = "CPU"
    return ["CPU"]


def scene_bounds(scene):
    lo = Vector((float("inf"),) * 3)
    hi = Vector((float("-inf"),) * 3)
    found = False
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            p = obj.matrix_world @ Vector(corner)
            lo = Vector((min(lo.x, p.x), min(lo.y, p.y), min(lo.z, p.z)))
            hi = Vector((max(hi.x, p.x), max(hi.y, p.y), max(hi.z, p.z)))
            found = True
    if not found:
        raise SystemExit("no mesh objects in imported scene")
    return lo, hi


def look_at(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_light(name, kind, location, target, energy, size, color=(1.0, 1.0, 1.0)):
    data = bpy.data.lights.new(name, type=kind)
    data.energy = energy
    data.color = color
    if kind == "AREA":
        data.size = size
    elif kind == "SUN":
        data.angle = math.radians(4.0)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    look_at(obj, target)
    return obj


def setup_world(scene, transparent):
    """Soft studio gradient environment (falls back to a flat background)."""
    world = bpy.data.worlds.new("3d-agent world")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    try:
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputWorld")
        bg = nt.nodes.new("ShaderNodeBackground")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        els = ramp.color_ramp.elements
        els[0].position = 0.46
        els[0].color = (0.38, 0.43, 0.52, 1.0)   # horizon: cool grey-blue
        els[1].position = 0.95
        els[1].color = (0.75, 0.80, 0.88, 1.0)   # zenith: soft studio light
        mid = els.new(0.68)
        mid.color = (0.56, 0.62, 0.71, 1.0)
        nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.70
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    except Exception as exc:  # noqa: BLE001
        print(f"[3d-agent-gpu] world gradient fallback: {exc}")
        bg = nt.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.72, 0.76, 0.82, 1.0)
            bg.inputs[1].default_value = 0.55


def setup_bloom(scene, strength, threshold, size):
    """Subtle Bloom via the Blender 5.x compositor node group (best-effort)."""
    try:
        ng = bpy.data.node_groups.new("3d-agent Compositor", "CompositorNodeTree")
        scene.compositing_node_group = ng
        rl = ng.nodes.new("CompositorNodeRLayers")
        glare = ng.nodes.new("CompositorNodeGlare")
        out = ng.nodes.new("NodeGroupOutput")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")

        def setin(name, val):
            if name in glare.inputs:
                try:
                    glare.inputs[name].default_value = val
                except Exception:
                    pass

        setin("Type", "Bloom")
        setin("Quality", "High")
        setin("Threshold", threshold)
        setin("Smoothness", 0.1)
        setin("Strength", strength)
        setin("Size", size)
        setin("Saturation", 1.0)
        ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
        ng.links.new(glare.outputs["Image"], out.inputs[0])
        try:
            scene.render.use_compositing = True
            scene.render.compositor_device = "GPU"
        except Exception:
            pass
        return True
    except Exception as exc:  # noqa: BLE001 - compositor API varies across Blender versions
        print(f"[3d-agent-gpu] bloom unavailable: {exc}")
        return False


def main():
    t0 = time.time()
    opts = parse_args()
    q = QUALITY[opts["quality"]]
    src = os.path.abspath(opts["input"])
    dst = os.path.abspath(opts["output"])
    if not os.path.isfile(src):
        raise SystemExit(f"input not found: {src}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=src)

    lo, hi = scene_bounds(scene)
    center = (lo + hi) * 0.5
    radius = max((Vector((x, y, z)) - center).length for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z))
    radius = max(radius, 1e-4)

    devices = setup_cycles_gpu(scene, opts["device"])
    print(f"[3d-agent-gpu] Cycles device(s): {', '.join(devices)} (requested {opts['device']})")

    # Camera framing (perspective, whole bounding sphere visible)
    cam_data = bpy.data.cameras.new("3d-agent camera")
    cam_data.lens = opts["lens"]
    cam = bpy.data.objects.new("3d-agent camera", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    fov = 2.0 * math.atan(36.0 / (2.0 * opts["lens"]))
    dist = radius / math.sin(fov * 0.5) * 1.08 * opts["zoom"]
    target = Vector(opts["target"]) if opts["target"] else center
    az = math.radians(opts["azimuth"])
    el = math.radians(opts["elevation"])
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.location = target + direction * dist
    look_at(cam, target)
    if opts["dof"]:
        cam_data.dof.use_dof = True
        cam_data.dof.focus_distance = dist
        cam_data.dof.aperture_fstop = opts["fstop"]

    setup_world(scene, opts["transparent"])

    # Three-point area lights scaled to the model size (soft studio look)
    soft = q["key_softness"]
    add_light("key", "AREA", center + Vector((-1.6, -1.9, 2.2)) * radius, center, 300.0 * radius * radius, radius * soft * 1.4, (1.0, 0.96, 0.9))
    add_light("fill", "AREA", center + Vector((2.0, -0.6, 1.0)) * radius, center, 110.0 * radius * radius, radius * soft * 1.8, (0.85, 0.92, 1.0))
    add_light("rim", "AREA", center + Vector((0.4, 2.1, 1.7)) * radius, center, 210.0 * radius * radius, radius * soft * 1.1, (1.0, 1.0, 1.0))

    if opts["ground"] and not opts["transparent"]:
        bpy.ops.mesh.primitive_plane_add(size=radius * 26.0, location=(center.x, center.y, lo.z - 1e-3))
        ground = bpy.context.active_object
        ground.name = "3d-agent ground"
        mat = bpy.data.materials.new("3d-agent ground")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.70, 0.72, 0.76, 1.0)
            bsdf.inputs["Roughness"].default_value = q["ground_rough"]
        ground.data.materials.append(mat)

    # Render settings
    scene.cycles.samples = opts["samples"]
    scene.cycles.use_denoising = opts["denoise"]
    if opts["denoise"]:
        for denoiser in (("OPTIX" if any("OPTIX" in d for d in devices) else None), "OPENIMAGEDENOISE"):
            if not denoiser:
                continue
            try:
                scene.cycles.denoiser = denoiser
                break
            except Exception:
                pass
    scene.cycles.max_bounces = q["max_bounces"]
    scene.cycles.diffuse_bounces = q["diffuse"]
    scene.cycles.glossy_bounces = q["glossy"]
    scene.cycles.transmission_bounces = q["transmission"]
    scene.cycles.transparent_max_bounces = q["transparent"]
    for attr, val in (("use_light_tree", True), ("blur_glossy", 1.0), ("use_adaptive_sampling", q["adaptive"]),
                      ("adaptive_threshold", q["adaptive_threshold"]), ("adaptive_min_samples", q["adaptive_min"]),
                      ("sample_clamp_indirect", 10.0)):
        if hasattr(scene.cycles, attr):
            try:
                setattr(scene.cycles, attr, val)
            except Exception:
                pass
    scene.render.resolution_x = opts["width"]
    scene.render.resolution_y = opts["height"]
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = opts["transparent"]
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = dst
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        pass
    try:
        scene.view_settings.look = opts["look"]
    except Exception:
        print(f"[3d-agent-gpu] look '{opts['look']}' unavailable; keeping default")
    scene.view_settings.exposure = opts["exposure"]

    bloom_note = "off"
    if opts["bloom"] and not opts["transparent"]:
        if setup_bloom(scene, q["bloom_strength"], q["bloom_threshold"], q["bloom_size"]):
            bloom_note = f"on (strength={q['bloom_strength']}, threshold={q['bloom_threshold']})"
    print(f"[3d-agent-gpu] quality={opts['quality']} samples={opts['samples']} size={opts['width']}x{opts['height']} "
          f"look={scene.view_settings.look} bloom={bloom_note} dof={'on' if opts['dof'] else 'off'}")

    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[3d-agent-gpu] wrote {dst} ({opts['width']}x{opts['height']}, {opts['samples']} spp, quality={opts['quality']}) in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
