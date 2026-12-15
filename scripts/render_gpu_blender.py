"""GPU render bridge for 3d-agent (Blender headless, Cycles OptiX/CUDA).

3d-agent's built-in preview renderer is CPU-only on purpose (tiny, zero-GPU, ~ms).
For final-quality images on a discrete GPU (e.g. RTX 4060), export a `.glb` from
3d-agent and render it here with Blender Cycles on the GPU:

    blender --background --python scripts/render_gpu_blender.py -- \
        --input out/scene.glb --output out/scene_gpu.png \
        --device OPTIX --samples 128 --width 1280 --height 720

Options after `--`:
    --input PATH        .glb exported by sculta/3d-agent (required)
    --output PATH       PNG output (default: <input>.gpu.png)
    --device NAME       OPTIX | CUDA | CPU (default OPTIX, falls back CUDA -> CPU)
    --samples N         Cycles samples (default 96)
    --width N / --height N  resolution (default 1280 x 720)
    --azimuth DEG       camera azimuth around Z (default 145, i.e. +X/+Y like the CPU iso view)
    --elevation DEG     camera elevation above horizon (default 26)
    --lens MM           camera focal length (default 50)
    --no-ground         do not add a backdrop ground plane
    --no-denoise        disable Cycles denoising
    --transparent       transparent film (no world background/ground)
    --exposure EV       film exposure (default 0.0)

The script prints the selected Cycles device(s) so you can confirm the GPU
(e.g. "NVIDIA GeForce RTX 4060 Laptop GPU") is actually being used.
"""

import math
import os
import sys
import time

import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    opts = {
        "input": None,
        "output": None,
        "device": "OPTIX",
        "samples": 96,
        "width": 1280,
        "height": 720,
        "azimuth": 145.0,
        "elevation": 26.0,
        "lens": 50.0,
        "ground": True,
        "denoise": True,
        "transparent": False,
        "exposure": 0.0,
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
        elif a == "--exposure":
            opts["exposure"] = float(argv[i + 1]); i += 2
        elif a == "--no-ground":
            opts["ground"] = False; i += 1
        elif a == "--no-denoise":
            opts["denoise"] = False; i += 1
        elif a == "--transparent":
            opts["transparent"] = True; i += 1
        elif a in ("-h", "--help"):
            print(__doc__)
            sys.exit(0)
        else:
            raise SystemExit(f"unknown option: {a} (see --help)")
    if not opts["input"]:
        raise SystemExit("--input is required")
    if not opts["output"]:
        root, _ = os.path.splitext(opts["input"])
        opts["output"] = root + ".gpu.png"
    return opts


def setup_cycles_gpu(scene, requested):
    """Configure Cycles for GPU (OptiX -> CUDA -> CPU fallback) and return device names."""
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    chosen = []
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
            chosen = [f"{d.name} ({d.type})" for d in gpus]
            return chosen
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


def main():
    t0 = time.time()
    opts = parse_args()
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
    dist = radius / math.sin(fov * 0.5) * 1.08
    az = math.radians(opts["azimuth"])
    el = math.radians(opts["elevation"])
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.location = center + direction * dist
    look_at(cam, center)

    # World: soft neutral studio environment
    world = bpy.data.worlds.new("3d-agent world")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.72, 0.76, 0.82, 1.0)
        bg.inputs[1].default_value = 0.55

    # Three-point area lights scaled to the model size
    add_light("key", "AREA", center + Vector((-1.6, -1.9, 2.2)) * radius, center, 320.0 * radius * radius, radius * 1.6, (1.0, 0.96, 0.9))
    add_light("fill", "AREA", center + Vector((2.0, -0.6, 1.0)) * radius, center, 120.0 * radius * radius, radius * 2.0, (0.85, 0.92, 1.0))
    add_light("rim", "AREA", center + Vector((0.4, 2.1, 1.7)) * radius, center, 180.0 * radius * radius, radius * 1.2, (1.0, 1.0, 1.0))

    if opts["ground"] and not opts["transparent"]:
        bpy.ops.mesh.primitive_plane_add(size=radius * 24.0, location=(center.x, center.y, lo.z - 1e-3))
        ground = bpy.context.active_object
        ground.name = "3d-agent ground"
        mat = bpy.data.materials.new("3d-agent ground")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.78, 0.79, 0.81, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.85
        ground.data.materials.append(mat)

    # Render settings
    scene.cycles.samples = opts["samples"]
    scene.cycles.use_denoising = opts["denoise"]
    if opts["denoise"]:
        try:
            scene.cycles.denoiser = "OPTIX" if "OPTIX" in " ".join(devices) else "OPENIMAGEDENOISE"
        except Exception:
            pass
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 8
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
    scene.view_settings.exposure = opts["exposure"]

    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[3d-agent-gpu] wrote {dst} ({opts['width']}x{opts['height']}, {opts['samples']} spp) in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
