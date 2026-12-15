#!/usr/bin/env python3
"""3d-agent scene pipeline: spec -> strict eval -> CPU preview -> optional GPU final render.

One command turns a Sculta-Pipe scene file into a complete, verified deliverable:

    scripts/scene.sh scenes/<slug>/scene.sculta                    # standard preset (CPU + GPU auto)
    scripts/scene.sh scenes/<slug>/scene.sculta --preset fast      # CPU only, ~0.2 s (iteration)
    scripts/scene.sh scenes/<slug>/scene.sculta --preset hero      # GPU 128spp 1600x900 polished hero
    scripts/scene.sh scenes/<slug>/scene.sculta --preset hero --samples 256 --width 2560 --height 1440

Presets (each individual flag below overrides the preset):
  fast      GPU off,  32 spp,  960x600,  quality draft     - pure CPU iteration (~0.2 s)
  standard  GPU auto, 96 spp, 1280x720,  quality standard  - good default deliverable
  hero      GPU auto, 128 spp, 1600x900, quality hero      - studio look, bloom, soft lights

Stages (all timed and recorded in <out>/manifest.json + summary.md):
  1. eval     sculta eval --strict --scene --critique --json --out scene.glb[,extra...]
              --render preview.png --draw blueprint.svg scene.sculta       (CPU, ~ms)
  2. lint     reads the structured lint findings from the JSON observation
  3. gpu      optional Blender Cycles OptiX/CUDA final render -> hero.png   (skipped if no GPU/Blender)
  4. report   manifest.json, summary.md, eval.log/json, gpu.log

Exit codes: eval failure propagates sculta's code (1/2/3); --strict-lint with findings -> 1;
explicit --gpu mode that fails -> 1; otherwise 0.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
IS_WIN = os.name == "nt"


def exe(name: str) -> str:
    return name + ".exe" if IS_WIN else name


def find_sculta() -> str | None:
    env = os.environ.get("SCULTA_BIN")
    if env and Path(env).is_file():
        return env
    for rel in ("target/release", "target/debug"):
        cand = REPO / rel / exe("sculta")
        if cand.is_file():
            return str(cand)
    return shutil.which("sculta")


def find_blender() -> str | None:
    env = os.environ.get("BLENDER_BIN")
    if env and Path(env).is_file():
        return env
    found = shutil.which("blender")
    if found:
        return found
    patterns = [
        str(REPO.parent / ".tools" / "blender-*" / exe("blender")),
        str(REPO / ".tools" / "blender-*" / exe("blender")),
        str(REPO / "tools" / "blender-*" / exe("blender")),
    ]
    for pat in patterns:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[-1]
    return None


def resolve_scene(arg: str) -> Path:
    p = Path(arg)
    if p.is_dir():
        cand = p / "scene.sculta"
        if cand.is_file():
            return cand.resolve()
        raise SystemExit(f"pipeline: no scene.sculta in directory {p}")
    if p.is_file():
        return p.resolve()
    # Convenience: `scripts/scene.sh <slug>` resolves scenes/<slug>/scene.sculta
    cand = REPO / "scenes" / arg / "scene.sculta"
    if cand.is_file():
        return cand.resolve()
    cand = REPO / "examples" / "scenes" / f"{arg}.sculta"
    if cand.is_file():
        return cand.resolve()
    raise SystemExit(f"pipeline: scene file not found: {arg}")


def run(cmd: list[str], timeout: float | None = None) -> tuple[int, str, str, float]:
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        dt = (time.perf_counter() - t0) * 1000.0
        return proc.returncode, proc.stdout, proc.stderr, dt
    except subprocess.TimeoutExpired as exc:
        dt = (time.perf_counter() - t0) * 1000.0
        out = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return 124, out, err + f"\n[pipeline] timeout after {timeout}s", dt
    except OSError as exc:
        dt = (time.perf_counter() - t0) * 1000.0
        return 127, "", f"[pipeline] failed to launch {cmd[0]}: {exc}", dt


def parse_json_output(stdout: str) -> dict | None:
    try:
        return json.loads(stdout)
    except Exception:
        start = stdout.find("{")
        end = stdout.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(stdout[start : end + 1])
            except Exception:
                return None
    return None


def human_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / 1024 / 1024:.1f} MB"


def ms(v: float | None) -> str:
    if v is None:
        return "-"
    return f"{v:.0f} ms" if v < 1000 else f"{v / 1000:.1f} s"


def main() -> int:
    ap = argparse.ArgumentParser(
        description="3d-agent scene pipeline: eval -> CPU preview -> optional GPU render -> manifest",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("scene", help="path to .sculta file, a scene directory containing scene.sculta, or a slug under scenes/")
    ap.add_argument("--name", default=None, help="output base name (default: scene file stem)")
    ap.add_argument("--out-dir", default=None, help="output directory (default: <scene dir>/out/<name>)")
    ap.add_argument("--unit", default=None, choices=["m", "cm", "mm", "um", "in", "ft"], help="scene model unit (overrides script default)")
    ap.add_argument("--formats", default="glb", help="comma-separated model exports in the same eval call (glb is always included)")
    ap.add_argument("--preview-view", default="quad", choices=["quad", "front", "back", "right", "left", "top", "iso"])
    ap.add_argument("--preview-size", type=int, default=768, help="CPU preview PNG size in px")
    ap.add_argument("--no-preview", action="store_true", help="skip CPU preview PNG")
    ap.add_argument("--no-draw", action="store_true", help="skip SVG blueprint")
    ap.add_argument("--preset", default="standard", choices=["fast", "standard", "hero"],
                    help="fast=CPU only (~ms); standard=GPU auto 96spp 1280x720; hero=GPU auto 128spp 1600x900 with bloom/studio look")
    ap.add_argument("--gpu", default=None, choices=["auto", "off", "optix", "cuda", "cpu"],
                    help="override preset GPU mode (auto = use Blender GPU when found; off = CPU preview only)")
    ap.add_argument("--quality", default=None, choices=["draft", "standard", "hero"], help="override GPU render quality preset")
    ap.add_argument("--samples", type=int, default=None, help="override preset GPU samples")
    ap.add_argument("--width", type=int, default=None, help="override preset GPU render width")
    ap.add_argument("--height", type=int, default=None, help="override preset GPU render height")
    ap.add_argument("--no-bloom", action="store_true", help="disable bloom/glare in GPU render")
    ap.add_argument("--azimuth", type=float, default=145.0, help="GPU camera azimuth (deg)")
    ap.add_argument("--elevation", type=float, default=26.0, help="GPU camera elevation (deg)")
    ap.add_argument("--lens", type=float, default=50.0, help="GPU camera focal length (mm)")
    ap.add_argument("--zoom", type=float, default=1.0, help="GPU camera distance multiplier (<1 = closer)")
    ap.add_argument("--target", default=None, help="GPU look-at override: x,y,z (default: scene bbox center)")
    ap.add_argument("--exposure", type=float, default=0.0, help="GPU film exposure (EV)")
    ap.add_argument("--transparent", action="store_true", help="GPU transparent film")
    ap.add_argument("--no-ground", action="store_true", help="GPU no backdrop ground plane")
    ap.add_argument("--no-denoise", action="store_true", help="GPU disable denoiser")
    ap.add_argument("--strict-lint", action="store_true", help="exit 1 if --critique reports any warning")
    ap.add_argument("--gpu-timeout", type=float, default=900.0, help="seconds before GPU render is aborted")
    ap.add_argument("--json", action="store_true", help="print manifest JSON to stdout instead of the summary lines")
    args = ap.parse_args()

    presets = {
        "fast": {"gpu": "off", "samples": 32, "width": 960, "height": 600, "quality": "draft"},
        "standard": {"gpu": "auto", "samples": 96, "width": 1280, "height": 720, "quality": "standard"},
        "hero": {"gpu": "auto", "samples": 128, "width": 1600, "height": 900, "quality": "hero"},
    }
    preset = presets[args.preset]
    args.gpu = args.gpu or preset["gpu"]
    args.samples = args.samples if args.samples is not None else preset["samples"]
    args.width = args.width if args.width is not None else preset["width"]
    args.height = args.height if args.height is not None else preset["height"]
    render_quality = args.quality or preset["quality"]

    t_start = time.perf_counter()
    scene = resolve_scene(args.scene)
    name = args.name or (scene.parent.name if scene.stem == "scene" else scene.stem)
    if args.out_dir:
        out_dir = Path(args.out_dir).resolve()
    elif scene.stem == "scene" and scene.parent.name != "out":
        out_dir = scene.parent / "out"
    elif scene.parent.name == "out":
        out_dir = scene.parent
    else:
        out_dir = scene.parent / "out" / name
    out_dir.mkdir(parents=True, exist_ok=True)

    sculta = find_sculta()
    if not sculta:
        print("pipeline: sculta binary not found. Build with: cargo build --locked --release (or set SCULTA_BIN)", file=sys.stderr)
        return 127

    formats = []
    for f in [x.strip().lower().lstrip(".") for x in args.formats.split(",") if x.strip()]:
        if f not in formats:
            formats.append(f)
    if "glb" not in formats:
        formats.insert(0, "glb")

    out_files = {f: out_dir / f"scene.{f}" for f in formats}
    preview_path = out_dir / "preview.png"
    blueprint_path = out_dir / "blueprint.svg"
    hero_path = out_dir / "hero.png"

    eval_cmd = [sculta, "eval", "--strict", "--scene", "--critique", "--json"]
    if args.unit:
        eval_cmd += ["--unit", args.unit]
    eval_cmd += ["--out", ",".join(str(out_files[f]) for f in formats)]
    if not args.no_preview:
        eval_cmd += ["--render", str(preview_path), "--view", args.preview_view, "--size", str(args.preview_size)]
    if not args.no_draw:
        eval_cmd += ["--draw", str(blueprint_path)]
    eval_cmd.append(str(scene))

    rc, stdout, stderr, eval_wall = run(eval_cmd)
    obs = parse_json_output(stdout)
    (out_dir / "eval.log").write_text(
        (obs.get("text", "") if obs else stdout)
        + ("\n\n--- stderr ---\n" + stderr if stderr.strip() else ""),
        encoding="utf-8",
    )
    if obs is not None:
        (out_dir / "eval.json").write_text(json.dumps(obs, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest: dict = {
        "pipeline": "3d-agent/scripts/scene_pipeline.py",
        "name": name,
        "scene": str(scene),
        "out_dir": str(out_dir),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "failed" if rc != 0 else "ok",
        "exit_code": rc,
        "preset": args.preset,
        "eval_wall_ms": eval_wall,
        "eval_ms_reported": obs.get("elapsed_ms") if obs else None,
        "parts_count": None,
        "watertight_parts": None,
        "lint": {"clean": None, "findings": []},
        "warnings": [],
        "gpu": {"requested": args.gpu, "preset": args.preset, "quality": render_quality, "used": False, "device": None, "error": None,
                "samples": args.samples, "width": args.width, "height": args.height, "bloom": not args.no_bloom},
        "outputs": {},
        "commands": {"eval": eval_cmd},
    }

    if rc != 0 or obs is None or not obs.get("ok"):
        if obs is None:
            manifest["error"] = "eval did not return JSON; see eval.log"
        else:
            manifest["error"] = obs.get("text", "")[:2000]
        if stderr.strip():
            print(stderr.strip(), file=sys.stderr)
        (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[pipeline] FAILED eval (exit {rc}) - see {out_dir / 'eval.log'}")
        return rc if rc != 0 else 1

    parts = obs.get("parts") or {}
    lint_obj = obs.get("lint") or {}
    findings = lint_obj.get("findings") or []
    lint_clean = bool(lint_obj.get("clean", not findings))
    manifest["status"] = "ok"
    manifest["parts_count"] = len(parts)
    manifest["watertight_parts"] = sum(1 for p in parts.values() if p.get("watertight"))
    manifest["lint"] = {"clean": lint_clean, "findings": findings}
    manifest["warnings"] = obs.get("warnings") or []
    manifest["outputs"] = {"eval_log": str(out_dir / "eval.log"), "eval_json": str(out_dir / "eval.json")}
    for f, path in out_files.items():
        if path.exists():
            manifest["outputs"][f] = str(path)
    if not args.no_preview and preview_path.exists():
        manifest["outputs"]["preview"] = str(preview_path)
    if not args.no_draw and blueprint_path.exists():
        manifest["outputs"]["blueprint"] = str(blueprint_path)

    print(f"[pipeline] eval OK: {len(parts)} parts (watertight {manifest['watertight_parts']}/{len(parts)}), "
          f"{'lint clean' if lint_clean else str(len(findings)) + ' lint warning(s)'}, {ms(obs.get('elapsed_ms'))}")
    for fnd in findings:
        print(f"[pipeline]   lint {fnd.get('severity', 'warn')} {fnd.get('code', '?')}: {fnd.get('part', '-')}: {fnd.get('message', '')}")

    if args.strict_lint and findings:
        manifest["status"] = "lint-failed"
        manifest["exit_code"] = 1
        (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[pipeline] --strict-lint: {len(findings)} finding(s), skipping GPU render")
        return 1

    # --- optional GPU final render -------------------------------------------------------
    gpu_device_line = None
    gpu_wall = None
    explicit_gpu = args.gpu in ("optix", "cuda", "cpu")
    blender = find_blender() if args.gpu != "off" else None
    if args.gpu != "off" and not blender:
        if explicit_gpu:
            manifest["gpu"]["error"] = "Blender not found (set BLENDER_BIN or add blender to PATH)"
            manifest["exit_code"] = 1
            (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[pipeline] GPU requested ({args.gpu}) but Blender was not found", file=sys.stderr)
            return 1
        print("[pipeline] GPU: Blender not found -> CPU preview only (hero = preview)")

    glb_path = out_files.get("glb")
    if args.gpu != "off" and blender and glb_path and glb_path.exists():
        device = "OPTIX" if args.gpu == "auto" else args.gpu.upper()
        gpu_cmd = [blender, "--background", "--python", str(REPO / "scripts" / "render_gpu_blender.py"), "--",
                   "--input", str(glb_path), "--output", str(hero_path), "--device", device,
                   "--quality", render_quality,
                   "--samples", str(args.samples), "--width", str(args.width), "--height", str(args.height),
                   "--azimuth", str(args.azimuth), "--elevation", str(args.elevation), "--lens", str(args.lens)]
        if args.zoom != 1.0:
            gpu_cmd += ["--zoom", str(args.zoom)]
        if args.target:
            gpu_cmd += ["--target", args.target]
        if args.exposure:
            gpu_cmd += ["--exposure", str(args.exposure)]
        if args.transparent:
            gpu_cmd.append("--transparent")
        if args.no_ground:
            gpu_cmd.append("--no-ground")
        if args.no_denoise:
            gpu_cmd.append("--no-denoise")
        if args.no_bloom:
            gpu_cmd.append("--no-bloom")
        manifest["commands"]["gpu"] = gpu_cmd
        grc, gout, gerr, gpu_wall = run(gpu_cmd, timeout=args.gpu_timeout)
        (out_dir / "gpu.log").write_text(gout + ("\n\n--- stderr ---\n" + gerr if gerr.strip() else ""), encoding="utf-8")
        for line in (gout + "\n" + gerr).splitlines():
            if "Cycles device(s):" in line:
                gpu_device_line = line.split("Cycles device(s):", 1)[1].strip()
                break
        if grc == 0 and hero_path.exists():
            manifest["gpu"].update({"used": True, "device": gpu_device_line, "wall_ms": gpu_wall, "log": str(out_dir / "gpu.log"),
                                 "zoom": args.zoom, "target": args.target})
            manifest["outputs"]["hero"] = str(hero_path)
            manifest["outputs"]["hero_source"] = "gpu"
            print(f"[pipeline] GPU: {gpu_device_line or device} - {ms(gpu_wall)} -> {hero_path}")
        else:
            manifest["gpu"]["error"] = (gerr or gout or f"exit {grc}")[-1200:]
            manifest["gpu"]["wall_ms"] = gpu_wall
            print(f"[pipeline] GPU render FAILED (exit {grc}); see {out_dir / 'gpu.log'}", file=sys.stderr)
            if explicit_gpu:
                manifest["exit_code"] = 1
                (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
                return 1

    # --- hero fallback + totals + reports -------------------------------------------------
    if "hero" not in manifest["outputs"]:
        fallback = preview_path if (not args.no_preview and preview_path.exists()) else glb_path
        if fallback:
            manifest["outputs"]["hero"] = str(fallback)
            manifest["outputs"]["hero_source"] = "preview" if fallback == preview_path else "model"
    total_ms = (time.perf_counter() - t_start) * 1000.0
    manifest["gpu_wall_ms"] = gpu_wall
    manifest["total_wall_ms"] = total_ms
    manifest["outputs"]["manifest"] = str(out_dir / "manifest.json")
    manifest["outputs"]["summary"] = str(out_dir / "summary.md")
    manifest["exit_code"] = 0

    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # summary.md (human + agent readable)
    lines = [
        f"# Scene build: {name}",
        "",
        f"- **status**: {manifest['status']}",
        f"- **preset**: {args.preset} (gpu={args.gpu}, quality={render_quality})",
        f"- **scene**: `{scene}`",
        f"- **parts**: {manifest['parts_count']} (watertight {manifest['watertight_parts']}/{manifest['parts_count']})",
        f"- **lint**: {'clean' if lint_clean else str(len(findings)) + ' warning(s)'}",
        f"- **timings**: eval {ms(obs.get('elapsed_ms'))} (wall {ms(eval_wall)})"
        + (f" · gpu {ms(gpu_wall)}" if gpu_wall is not None else "")
        + f" · total {ms(total_ms)}",
    ]
    if findings:
        lines += ["", "## Lint findings"] + [f"- `{f.get('code')}` ({f.get('part', '-')}): {f.get('message')}" for f in findings]
    lines += ["", "## Outputs"]
    labels = [("hero", "Hero image"), ("preview", "CPU preview"), ("blueprint", "SVG blueprint"),
              ("glb", "GLB (glTF 2.0)"), ("step", "STEP (B-Rep)"), ("3mf", "3MF"), ("stl", "STL"), ("obj", "OBJ"), ("blend", "Blend")]
    for key, label in labels:
        if key in manifest["outputs"]:
            extra = ""
            if key == "hero":
                extra = f" — source: {manifest['outputs'].get('hero_source')}"
            if key == "glb":
                extra = " — input for GPU render / Blender / web"
            lines.append(f"- **{label}** (`{key}`): `{manifest['outputs'][key]}`{extra}")
    if manifest["gpu"].get("used"):
        lines.append(f"- **GPU**: {manifest['gpu'].get('device')} · {args.samples} spp · {args.width}x{args.height}")
    lines += ["", f"_Generated by 3d-agent scene pipeline at {manifest['timestamp_utc']}_", ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")

    if args.json:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    else:
        for key in ("hero", "preview", "blueprint", "glb", "step"):
            if key in manifest["outputs"]:
                print(f"[pipeline] {key}: {manifest['outputs'][key]}")
        print(f"[pipeline] DONE in {ms(total_ms)} (eval {ms(obs.get('elapsed_ms'))}"
              + (f", gpu {ms(gpu_wall)}" if gpu_wall is not None else "") + f") - summary: {out_dir / 'summary.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
