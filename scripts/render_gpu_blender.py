"""GPU final-render bridge for 3d-agent (Blender headless, Cycles OptiX/CUDA).

Two modes:
  * still  : one polished hero image (or any still) from a `.glb` exported by 3d-agent.
  * animate: N looping frames (gentle camera sway / orbit + optional per-object motion from an
             anim JSON file) for GIF/WebM demos.

Examples:
    blender --background --python scripts/render_gpu_blender.py -- \
        --input out/scene.glb --output out/hero.png \
        --mood golden --quality hero --device OPTIX --samples 128 --width 1600 --height 900

    blender --background --python scripts/render_gpu_blender.py -- \
        --input out/scene.glb --output out/anim_last.png --anim scenes/x/anim.json \
        --seq-dir out/anim_frames --quality standard --samples 24 --width 896 --height 504

Key options after `--`:
    --input PATH        .glb exported by sculta/3d-agent (required)
    --output PATH       still output PNG (in --anim mode: last frame path, optional)
    --device NAME       OPTIX | CUDA | CPU (default OPTIX, falls back CUDA -> CPU)
    --quality NAME      draft | standard | hero (default standard)
    --mood NAME         studio | morning | golden (lighting + world + bloom presets, default studio)
    --samples N         Cycles samples (default: quality preset)
    --width N / --height N  resolution (default 1280 x 720)
    --azimuth / --elevation / --lens / --zoom / --target X,Y,Z  camera control
    --exposure EV       film exposure (default 0.0)
    --ground / --no-ground, --transparent, --bloom / --no-bloom, --dof --fstop F, --no-denoise
    --anim FILE         anim JSON (enables looping-frame mode)
    --seq-dir DIR       where frames frame_000.png ... are written (required with --anim)
    --frames N / --fps N  override anim JSON frame count / fps

anim JSON schema (all keys optional):
    {
      "frames": 28, "fps": 12,
      "camera": {"sway_deg": 5.0, "speed": 1, "orbit_deg": 0},
      "float":  [{"prefix": "bfly1_", "amp": [0.16, 0.04, 0.08], "speed": 1, "phase": 0.6}],
      "sway":   [{"prefix": "leaf_", "amp_deg": 2.2, "axis": "y", "speed": 2, "step": 0.7, "phase": 0}],
      "rotate": [{"prefix": "bfly1_wl", "pivot": [x, y, z], "axis": "z", "amp_deg": 55, "speed": 8, "sign": 1}]
    }
"""

import json
import math
import os
import sys
import time

import bpy
from mathutils import Matrix, Vector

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

# Lighting / world / bloom presets.  Sun lights give the directional shadows that read as "outdoors".
MOODS = {
    "studio": {
        "horizon": (0.42, 0.46, 0.54), "mid": (0.58, 0.63, 0.72), "zenith": (0.74, 0.79, 0.88),
        "ramp": (-0.45, -0.10, 0.30), "bg_strength": 1.0,
        "ambient": (0.82, 0.86, 0.94), "ambient_strength": 0.55, "sun": None,
        "key": 260.0, "fill": 70.0, "rim": 150.0,
        "bloom_boost": 0.0, "ground": (0.42, 0.45, 0.50), "look": None,
    },
    "morning": {
        "horizon": (0.85, 0.45, 0.18), "mid": (0.20, 0.48, 0.90), "zenith": (0.05, 0.22, 0.75),
        "ramp": (-0.42, -0.03, 0.32), "bg_strength": 1.0,
        "ambient": (0.72, 0.82, 1.0), "ambient_strength": 0.44,
        "sun": {"dir": (2.4, 1.6, 2.4), "color": (1.0, 0.85, 0.64), "strength": 5.4, "angle": 1.4},
        "key": None, "fill": 11.0, "rim": 24.0,
        "bloom_boost": 0.06, "ground": (0.10, 0.34, 0.07), "look": "AgX - Punchy",
    },
    "golden": {
        "horizon": (0.78, 0.22, 0.05), "mid": (0.70, 0.28, 0.12), "zenith": (0.10, 0.16, 0.50),
        "ramp": (-0.42, 0.08, 0.55), "bg_strength": 1.0,
        "ambient": (0.78, 0.60, 0.76), "ambient_strength": 0.30,
        "sun": {"dir": (2.6, 1.9, 1.0), "color": (1.0, 0.50, 0.22), "strength": 6.2, "angle": 2.0},
        "key": None, "fill": 8.0, "rim": 34.0,
        "bloom_boost": 0.12, "ground": (0.09, 0.28, 0.06), "look": "AgX - Punchy",
    },
}


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    opts = {
        "input": None, "output": None, "device": "OPTIX", "quality": "standard", "mood": "studio",
        "look": None, "samples": None, "width": 1280, "height": 720,
        "azimuth": 145.0, "elevation": 26.0, "lens": 50.0, "zoom": 1.0, "target": None,
        "ground": True, "denoise": True, "transparent": False, "exposure": 0.0,
        "bloom": None, "dof": False, "fstop": 2.8,
        "anim": None, "seq_dir": None, "frames": None, "fps": None,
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
        elif a == "--mood":
            opts["mood"] = argv[i + 1].lower(); i += 2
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
        elif a == "--anim":
            opts["anim"] = argv[i + 1]; i += 2
        elif a == "--seq-dir":
            opts["seq_dir"] = argv[i + 1]; i += 2
        elif a == "--frames":
            opts["frames"] = int(argv[i + 1]); i += 2
        elif a == "--fps":
            opts["fps"] = int(argv[i + 1]); i += 2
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
    if opts["mood"] not in MOODS:
        raise SystemExit(f"--mood must be one of {list(MOODS)}")
    q = QUALITY[opts["quality"]]
    if opts["samples"] is None:
        opts["samples"] = q["samples"]
    if opts["bloom"] is None:
        opts["bloom"] = q["bloom"]
    if opts["look"] is None:
        opts["look"] = MOODS[opts["mood"]].get("look") or q["look"]
    anim = None
    if opts["anim"]:
        with open(opts["anim"], "r", encoding="utf-8") as fh:
            anim = json.load(fh)
        if not opts["seq_dir"]:
            raise SystemExit("--seq-dir is required with --anim")
        if opts["frames"] is None:
            opts["frames"] = int(anim.get("frames", 24))
        if opts["fps"] is None:
            opts["fps"] = int(anim.get("fps", 12))
    if not opts["output"]:
        opts["output"] = os.path.splitext(opts["input"])[0] + ".gpu.png"
    return opts, q, MOODS[opts["mood"]], anim


def setup_cycles_gpu(scene, requested):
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
        except Exception as exc:  # noqa: BLE001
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


def setup_world(scene, mood):
    world = bpy.data.worlds.new("3d-agent world")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    try:
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputWorld")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        mr = nt.nodes.new("ShaderNodeMapRange")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        zl, zm, zh = mood.get("ramp", (-0.45, -0.10, 0.30))
        mr.inputs["From Min"].default_value = zl
        mr.inputs["From Max"].default_value = zh
        nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
        els = ramp.color_ramp.elements
        els[0].position = 0.0
        els[0].color = (*mood["horizon"], 1.0)
        els[1].position = 1.0
        els[1].color = (*mood["zenith"], 1.0)
        mid = els.new(max(0.05, min(0.95, (zm - zl) / max(1e-4, zh - zl))))
        mid.color = (*mood["mid"], 1.0)
        bg_cam = nt.nodes.new("ShaderNodeBackground")
        nt.links.new(ramp.outputs["Color"], bg_cam.inputs["Color"])
        bg_cam.inputs["Strength"].default_value = mood.get("bg_strength", 1.0)
        bg_amb = nt.nodes.new("ShaderNodeBackground")
        bg_amb.inputs["Color"].default_value = (*mood.get("ambient", (0.78, 0.84, 0.95)), 1.0)
        bg_amb.inputs["Strength"].default_value = mood.get("ambient_strength", 0.45)
        lp = nt.nodes.new("ShaderNodeLightPath")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(bg_amb.outputs["Background"], mix.inputs[1])
        nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    except Exception as exc:  # noqa: BLE001
        print(f"[3d-agent-gpu] world gradient fallback: {exc}")
        bg = nt.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (*mood["mid"], 1.0)
            bg.inputs[1].default_value = mood.get("bg_strength", 1.0)


def setup_bloom(scene, strength, threshold, size):
    # Blender 5.x: compositor node group API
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
    except Exception:
        pass
    # Blender 4.x: legacy scene compositor tree (Glare node has properties, no Strength socket)
    try:
        scene.use_nodes = True
        nt = scene.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        rl = nt.nodes.new("CompositorNodeRLayers")
        glare = nt.nodes.new("CompositorNodeGlare")
        comp = nt.nodes.new("CompositorNodeComposite")
        glare.glare_type = "BLOOM"
        glare.quality = "HIGH"
        glare.threshold = threshold
        glare.size = int(max(6, min(9, round(6 + size * 4))))
        glare.mix = max(-0.95, min(0.0, -1.0 + strength * 0.6))
        nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
        nt.links.new(glare.outputs["Image"], comp.inputs["Image"])
        try:
            scene.render.use_compositing = True
        except Exception:
            pass
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[3d-agent-gpu] bloom unavailable: {exc}")
        return False


def setup_lighting(scene, mood, center, radius, soft):
    """Sun + sky fill for outdoor moods; soft 3-point areas for studio."""
    if mood["sun"]:
        sun = mood["sun"]
        add_light("sun", "SUN", center + Vector(sun["dir"]) * radius, center, sun["strength"], 1.0, sun["color"])
        try:
            bpy.data.lights["sun"].angle = math.radians(sun["angle"])
        except Exception:
            pass
        if mood["fill"]:
            add_light("sky_fill", "AREA", center + Vector((2.2, -0.4, 1.4)) * radius, center,
                      mood["fill"] * radius * radius, radius * 2.4, (0.72, 0.82, 1.0))
        if mood["rim"]:
            add_light("rim", "AREA", center + Vector((0.3, 2.0, 1.5)) * radius, center,
                      mood["rim"] * radius * radius, radius * 1.2, (1.0, 0.9, 0.78))
        return
    add_light("key", "AREA", center + Vector((-1.6, -1.9, 2.2)) * radius, center, mood["key"] * radius * radius, radius * soft * 1.4, (1.0, 0.96, 0.9))
    add_light("fill", "AREA", center + Vector((2.0, -0.6, 1.0)) * radius, center, mood["fill"] * radius * radius, radius * soft * 1.8, (0.85, 0.92, 1.0))
    add_light("rim", "AREA", center + Vector((0.4, 2.1, 1.7)) * radius, center, mood["rim"] * radius * radius, radius * soft * 1.1, (1.0, 1.0, 1.0))


def axis_vector(axis):
    if isinstance(axis, str):
        return {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1))}[axis.lower()]
    return Vector(axis).normalized()


def bbox_center_world(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return sum(pts, Vector()) / len(pts)


def rot_about(pivot, axis, angle):
    return Matrix.Translation(pivot) @ Matrix.Rotation(angle, 4, axis_vector(axis)) @ Matrix.Translation(-pivot)


def main():
    t0 = time.time()
    opts, q, mood, anim = parse_args()
    src = os.path.abspath(opts["input"])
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

    cam_data = bpy.data.cameras.new("3d-agent camera")
    cam_data.lens = opts["lens"]
    cam = bpy.data.objects.new("3d-agent camera", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    fov = 2.0 * math.atan(36.0 / (2.0 * opts["lens"]))
    dist = radius / math.sin(fov * 0.5) * 1.08 * opts["zoom"]
    target = Vector(opts["target"]) if opts["target"] else center
    el = math.radians(opts["elevation"])

    def place_camera(azimuth_deg):
        az = math.radians(azimuth_deg)
        d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        cam.location = target + d * dist
        look_at(cam, target)

    place_camera(opts["azimuth"])
    if opts["dof"]:
        cam_data.dof.use_dof = True
        cam_data.dof.focus_distance = dist
        cam_data.dof.aperture_fstop = opts["fstop"]

    setup_world(scene, mood)
    setup_lighting(scene, mood, center, radius, q["key_softness"])

    if opts["ground"] and not opts["transparent"]:
        bpy.ops.mesh.primitive_plane_add(size=radius * 26.0, location=(center.x, center.y, lo.z - 1e-3))
        ground = bpy.context.active_object
        ground.name = "3d-agent ground"
        mat = bpy.data.materials.new("3d-agent ground")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (*mood["ground"], 1.0)
            bsdf.inputs["Roughness"].default_value = q["ground_rough"]
        ground.data.materials.append(mat)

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
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        pass
    try:
        scene.view_settings.look = opts["look"]
    except Exception:
        print(f"[3d-agent-gpu] look '{opts['look']}' unavailable; keeping default")
    exposure = opts["exposure"] + ({"morning": 0.0, "golden": -0.05}.get(opts["mood"], 0.0))
    scene.view_settings.exposure = exposure

    bloom_note = "off"
    if opts["bloom"] and not opts["transparent"]:
        strength = q["bloom_strength"] + mood["bloom_boost"]
        if setup_bloom(scene, strength, q["bloom_threshold"], q["bloom_size"]):
            bloom_note = f"on (strength={strength:.2f}, threshold={q['bloom_threshold']})"

    print(f"[3d-agent-gpu] mood={opts['mood']} quality={opts['quality']} samples={opts['samples']} size={opts['width']}x{opts['height']} "
          f"look={scene.view_settings.look} bloom={bloom_note} dof={'on' if opts['dof'] else 'off'}")

    # ---------- still mode ----------
    if not anim:
        dst = os.path.abspath(opts["output"])
        os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
        scene.render.filepath = dst
        bpy.ops.render.render(write_still=True)
        print(f"[3d-agent-gpu] wrote {dst} ({opts['width']}x{opts['height']}, {opts['samples']} spp, mood={opts['mood']}) in {time.time() - t0:.1f}s")
        return

    # ---------- animated mode ----------
    frames = max(1, int(opts["frames"]))
    seq_dir = os.path.abspath(opts["seq_dir"])
    os.makedirs(seq_dir, exist_ok=True)
    cam_anim = anim.get("camera") or {}
    base_az = opts["azimuth"]
    base_mats = {o.name: o.matrix_world.copy() for o in scene.objects if o.type == "MESH"}
    centers = {o.name: bbox_center_world(o) for o in scene.objects if o.type == "MESH"}

    def matches(spec, name):
        if "name" in spec:
            return name == spec["name"]
        prefix = spec.get("prefix", "")
        return name.startswith(prefix)

    sway_entries = []
    for spec in anim.get("sway", []):
        k = 0
        for name in base_mats:
            if matches(spec, name):
                sway_entries.append((name, spec, k))
                k += 1
    rotate_entries = []
    for spec in anim.get("rotate", []):
        for name in base_mats:
            if matches(spec, name):
                rotate_entries.append((name, spec))
    float_entries = []
    for spec in anim.get("float", []):
        for name in base_mats:
            if matches(spec, name):
                float_entries.append((name, spec))

    print(f"[3d-agent-gpu] anim: {frames} frames @ {opts['fps']} fps, sway={len(sway_entries)} rotate={len(rotate_entries)} float={len(float_entries)} "
          f"camera={cam_anim}")
    for i in range(frames):
        t = i / frames
        # camera
        orbit = float(cam_anim.get("orbit_deg", 0.0))
        sway_deg = float(cam_anim.get("sway_deg", 0.0))
        speed = float(cam_anim.get("speed", 1.0))
        place_camera(base_az + orbit * t + sway_deg * math.sin(2 * math.pi * t * speed))
        # reset transforms
        for name, mat in base_mats.items():
            scene.objects[name].matrix_world = mat
        # rotations (about explicit pivot or bbox center)
        for name, spec in rotate_entries:
            ang = math.radians(float(spec.get("amp_deg", 20.0))) * math.sin(2 * math.pi * t * float(spec.get("speed", 2.0)) + float(spec.get("phase", 0.0)))
            ang *= float(spec.get("sign", 1.0))
            pivot = Vector(spec["pivot"]) if "pivot" in spec else centers[name]
            obj = scene.objects[name]
            obj.matrix_world = rot_about(pivot, spec.get("axis", "z"), ang) @ base_mats[name]
        for name, spec, k in sway_entries:
            ang = math.radians(float(spec.get("amp_deg", 2.0))) * math.sin(
                2 * math.pi * t * float(spec.get("speed", 2.0)) + float(spec.get("phase", 0.0)) + k * float(spec.get("step", 0.6)))
            obj = scene.objects[name]
            obj.matrix_world = rot_about(centers[name], spec.get("axis", "y"), ang) @ obj.matrix_world
        for name, spec in float_entries:
            amp = spec.get("amp", [0.1, 0.0, 0.05])
            ph = float(spec.get("phase", 0.0))
            sp = float(spec.get("speed", 1.0))
            off = Vector((amp[0] * math.sin(2 * math.pi * t * sp + ph),
                          amp[1] * math.cos(2 * math.pi * t * sp + ph),
                          amp[2] * math.sin(2 * math.pi * t * sp * 2 + ph)))
            obj = scene.objects[name]
            obj.matrix_world = Matrix.Translation(off) @ obj.matrix_world

        scene.render.filepath = os.path.join(seq_dir, f"frame_{i:03d}.png")
        bpy.ops.render.render(write_still=True)
        if i == 0 or (i + 1) % 4 == 0 or i + 1 == frames:
            print(f"[3d-agent-gpu] frame {i + 1}/{frames} ({time.time() - t0:.1f}s)", flush=True)

    print(f"[3d-agent-gpu] anim done: {frames} frames in {seq_dir} ({time.time() - t0:.1f}s, mood={opts['mood']}, {opts['width']}x{opts['height']}, {opts['samples']} spp)")


if __name__ == "__main__":
    main()
