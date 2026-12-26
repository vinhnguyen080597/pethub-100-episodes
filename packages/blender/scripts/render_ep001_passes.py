"""Render ep001 Blender clay/beauty + depth passes without touching the base .blend.

Run:
  blender -b packages/blender/base/cat_ear_l_canal.blend \\
    --python packages/blender/scripts/render_ep001_passes.py -- --shot s03 --out episodes/ep001_ear_mites/renders/passes
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[2]
BASE_BLEND = SCRIPT_DIR.parent / "base" / "cat_ear_l_canal.blend"
WORK_BLEND = SCRIPT_DIR.parent / "work" / "ep001_ear_mites.blend"
ASSET_GLB = SCRIPT_DIR.parent / "assets" / "otodectes_cynotis.glb"

WAN_FPS = 16
PASS_W = 720
PASS_H = 1280
SHOT_FRAMES = {
    "s03": 109,  # 4*27+1, 6.81s at 16 fps
    "s04": 85,  # 4*21+1, 5.31s at 16 fps
}
DEPTH_RANGE = {
    "s03": (3.9, 14.2),
    "s04": (1.95, 3.85),
}


def argv_after_double_dash() -> list[str]:
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1 :]
    return []


def parse_args() -> tuple[str, Path]:
    args = argv_after_double_dash()
    shot = "s03"
    out = REPO_ROOT / "episodes" / "ep001_ear_mites" / "renders" / "passes"
    if "--shot" in args:
        shot = args[args.index("--shot") + 1]
    if "--out" in args:
        out = Path(args[args.index("--out") + 1])
        if not out.is_absolute():
            out = REPO_ROOT / out
    if shot not in SHOT_FRAMES:
        raise SystemExit(f"Unsupported shot {shot}. Use s03 or s04.")
    return shot, out


def select_only(obj: bpy.types.Object) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def new_material(
    name: str,
    color: tuple[float, float, float],
    *,
    roughness: float = 0.4,
    subsurface: float = 0.12,
    coat: float = 0.0,
    alpha: float = 1.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if alpha < 1.0:
        mat.blend_method = "BLEND"
        bsdf.inputs["Alpha"].default_value = alpha
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def assign_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def shade_smooth(obj: bpy.types.Object) -> None:
    select_only(obj)
    bpy.ops.object.shade_smooth()


def keyframe_loc(obj: bpy.types.Object, frame: int, loc: tuple[float, float, float]) -> None:
    obj.location = Vector(loc)
    obj.keyframe_insert(data_path="location", frame=frame)


def keyframe_rot(obj: bpy.types.Object, frame: int, rot: tuple[float, float, float]) -> None:
    obj.rotation_euler = Euler(rot, "XYZ")
    obj.keyframe_insert(data_path="rotation_euler", frame=frame)


def iter_fcurves(obj: bpy.types.Object):
    action = getattr(getattr(obj, "animation_data", None), "action", None)
    if not action:
        return
    fcurves = getattr(action, "fcurves", None)
    if fcurves:
        yield from fcurves
        return
    for layer in getattr(action, "layers", []):
        for strip in getattr(layer, "strips", []):
            for bag in getattr(strip, "channelbags", []):
                yield from bag.fcurves


def smooth_fcurves(obj: bpy.types.Object) -> None:
    for fc in iter_fcurves(obj):
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "EASE_IN_OUT"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def clear_animation(obj: bpy.types.Object) -> None:
    obj.animation_data_clear()


def ensure_work_copy() -> None:
    WORK_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK_BLEND), copy=True)
    print(f"WORK_BLEND {WORK_BLEND}")


def setup_pass_render(frame_end: int) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.fps = WAN_FPS
    scene.frame_start = 1
    scene.frame_end = frame_end
    scene.render.resolution_x = PASS_W
    scene.render.resolution_y = PASS_H
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.eevee.taa_render_samples = 24
    scene.render.use_compositing = False
    scene.view_layers[0].use_pass_z = True


def make_depth_material(near: float, far: float) -> bpy.types.Material:
    """Stable camera-Z depth: white = near, black = far. Fixed range avoids flicker."""
    mat = bpy.data.materials.get("Ep001DepthPass") or bpy.data.materials.new("Ep001DepthPass")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    cam = nodes.new("ShaderNodeCameraData")
    # Inverse depth keeps close-up contrast while one fixed near/far covers the shot.
    zmax = nodes.new("ShaderNodeMath")
    recip = nodes.new("ShaderNodeMath")
    sub = nodes.new("ShaderNodeMath")
    div = nodes.new("ShaderNodeMath")
    clamp = nodes.new("ShaderNodeClamp")
    inv_near = 1.0 / near
    inv_far = 1.0 / far
    zmax.operation = "MAXIMUM"
    zmax.inputs[1].default_value = near * 0.85
    recip.operation = "DIVIDE"
    recip.inputs[0].default_value = 1.0
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = inv_far
    div.operation = "DIVIDE"
    div.inputs[1].default_value = max(inv_near - inv_far, 1e-6)
    links.new(cam.outputs["View Z Depth"], zmax.inputs[0])
    links.new(zmax.outputs["Value"], recip.inputs[1])
    links.new(recip.outputs["Value"], sub.inputs[0])
    links.new(sub.outputs["Value"], div.inputs[0])
    links.new(div.outputs["Value"], clamp.inputs["Value"])
    links.new(clamp.outputs["Result"], emit.inputs["Color"])
    emit.inputs["Strength"].default_value = 1.0
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def apply_depth_override(near: float, far: float) -> dict:
    scene = bpy.context.scene
    depth_mat = make_depth_material(near, far)
    previous: dict[str, list[bpy.types.Material]] = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.hide_render:
            continue
        previous[obj.name] = list(obj.data.materials)
        obj.data.materials.clear()
        obj.data.materials.append(depth_mat)
    world_state = None
    world = scene.world
    if world and world.use_nodes:
        bg = world.node_tree.nodes.get("Background")
        if bg:
            world_state = (
                tuple(bg.inputs["Color"].default_value),
                bg.inputs["Strength"].default_value,
            )
            bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
            bg.inputs["Strength"].default_value = 0.0
    view_state = (
        scene.view_settings.view_transform,
        scene.view_settings.look,
        scene.view_settings.exposure,
    )
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    bpy.context.view_layer.material_override = depth_mat
    return {"materials": previous, "world": world_state, "view": view_state}


def restore_materials(previous: dict) -> None:
    scene = bpy.context.scene
    bpy.context.view_layer.material_override = None
    for name, mats in previous["materials"].items():
        obj = bpy.data.objects.get(name)
        if not obj or obj.type != "MESH":
            continue
        obj.data.materials.clear()
        for mat in mats:
            obj.data.materials.append(mat)
    world = scene.world
    if world and world.use_nodes and previous.get("world"):
        bg = world.node_tree.nodes.get("Background")
        if bg:
            color, strength = previous["world"]
            bg.inputs["Color"].default_value = color
            bg.inputs["Strength"].default_value = strength
    if previous.get("view"):
        transform, look, exposure = previous["view"]
        scene.view_settings.view_transform = transform
        scene.view_settings.look = look
        scene.view_settings.exposure = exposure


def encode_mp4(frame_dir: Path, output: Path, fps: int) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-framerate",
        str(fps),
        "-i",
        str(frame_dir / "frame_%04d.png"),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "16",
        "-movflags",
        "+faststart",
        str(output),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"MP4 {output}")


def render_sequence(frame_dir: Path, frame_end: int) -> None:
    frame_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = frame_end
    scene.render.filepath = str(frame_dir / "frame_")
    bpy.ops.render.render(animation=True)


def save_endpoint_frames(frame_dir: Path, out_dir: Path, shot: str, kind: str) -> None:
    first = frame_dir / "frame_0001.png"
    last = frame_dir / f"frame_{SHOT_FRAMES[shot]:04d}.png"
    if first.exists():
        (out_dir / f"{shot}_{kind}_first_frame.png").write_bytes(first.read_bytes())
    if last.exists():
        (out_dir / f"{shot}_{kind}_last_frame.png").write_bytes(last.read_bytes())
    if kind == "beauty" and first.exists():
        (out_dir / f"{shot}_first_frame.png").write_bytes(first.read_bytes())
        if last.exists():
            (out_dir / f"{shot}_last_frame.png").write_bytes(last.read_bytes())


def hide_named(prefixes: tuple[str, ...], hide: bool) -> None:
    for obj in bpy.data.objects:
        if obj.name.startswith(prefixes):
            obj.hide_render = hide
            obj.hide_viewport = hide


def add_cotton_swab() -> bpy.types.Object:
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 6.3))
    root = bpy.context.object
    root.name = "CottonSwab"

    wood = new_material("SwabWood", (0.62, 0.48, 0.32), roughness=0.55, subsurface=0.02)
    cotton = new_material("SwabCotton", (0.92, 0.91, 0.88), roughness=0.72, subsurface=0.08)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=16, radius=0.035, depth=2.4, location=(0.0, 0.0, 1.15)
    )
    shaft = bpy.context.object
    shaft.name = "CottonSwabShaft"
    shaft.parent = root
    assign_material(shaft, wood)
    shade_smooth(shaft)

    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=24, ring_count=12, radius=0.13, location=(0.0, 0.0, 0.0)
    )
    tip = bpy.context.object
    tip.name = "CottonSwabTip"
    tip.scale = (1.0, 1.0, 1.35)
    tip.parent = root
    assign_material(tip, cotton)
    shade_smooth(tip)
    return root


def animate_s03(frame_end: int) -> None:
    swab = bpy.data.objects.get("CottonSwab") or add_cotton_swab()
    # Root is at the cotton tip. Descend the vertical canal, then jam at the L-bend.
    keys = [
        (1, (0.00, 0.02, 6.92), (0.0, 0.0, 0.0)),
        (28, (0.00, 0.02, 6.55), (0.0, 0.0, 0.0)),
        (58, (0.00, 0.04, 4.20), (0.0, 0.0, 0.0)),
        (82, (0.00, 0.10, 2.32), (math.radians(18), 0.0, 0.0)),
        (frame_end, (0.00, 0.16, 2.18), (math.radians(28), 0.0, 0.0)),
    ]
    clear_animation(swab)
    for frame, loc, rot in keys:
        keyframe_loc(swab, frame, loc)
        keyframe_rot(swab, frame, rot)
    smooth_fcurves(swab)

    # After the swab jams, push cerumen deeper toward the eardrum.
    push = {
        "Cerumen_00": ((0.02, 0.38, 1.62), (0.03, 1.35, 1.18)),
        "Cerumen_01": ((-0.05, 0.62, 1.42), (-0.04, 1.62, 1.12)),
        "Cerumen_02": ((0.04, 0.88, 1.28), (0.05, 1.88, 1.10)),
        "Cerumen_05": ((-0.02, 0.12, 2.55), (-0.01, 0.55, 1.62)),
        "Cerumen_06": ((0.05, 0.50, 1.38), (0.04, 1.48, 1.14)),
    }
    for name, (start, end) in push.items():
        obj = bpy.data.objects.get(name)
        if not obj:
            continue
        clear_animation(obj)
        keyframe_loc(obj, 1, start)
        keyframe_loc(obj, 78, start)
        keyframe_loc(obj, frame_end, end)
        smooth_fcurves(obj)

    cam = bpy.data.objects["CanalCamera"]
    target = bpy.data.objects["LookTarget"]
    clear_animation(cam)
    clear_animation(target)
    cam_keys = [
        (1, (9.80, -5.40, 6.15)),
        (28, (7.40, -3.10, 5.70)),
        (58, (5.60, -0.80, 3.90)),
        (82, (4.55, 0.15, 2.45)),
        (frame_end, (4.20, 0.55, 2.20)),
    ]
    target_keys = [
        (1, (0.00, 0.35, 5.55)),
        (28, (0.00, 0.10, 5.20)),
        (58, (0.00, 0.08, 3.40)),
        (82, (0.00, 0.55, 1.72)),
        (frame_end, (0.00, 1.15, 1.48)),
    ]
    for frame, loc in cam_keys:
        keyframe_loc(cam, frame, loc)
    for frame, loc in target_keys:
        keyframe_loc(target, frame, loc)
    smooth_fcurves(cam)
    smooth_fcurves(target)
    hide_named(("Mite", "Irritation"), True)
    hide_named(("CottonSwab",), False)


def make_placeholder_mite(name: str) -> bpy.types.Object:
    body_mat = new_material("MiteBody", (0.28, 0.18, 0.10), roughness=0.46, subsurface=0.06)
    leg_mat = new_material("MiteLeg", (0.18, 0.11, 0.07), roughness=0.5, subsurface=0.03)
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.0))
    root = bpy.context.object
    root.name = name

    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.11, location=(0.0, 0.0, 0.0))
    body = bpy.context.object
    body.name = f"{name}_Body"
    body.scale = (1.20, 0.88, 0.52)
    body.parent = root
    assign_material(body, body_mat)
    shade_smooth(body)

    for i, yaw in enumerate((-50, -20, 20, 50, 130, 160, 200, 230)):
        rad = math.radians(yaw)
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=8,
            radius=0.012,
            depth=0.14,
            location=(math.cos(rad) * 0.11, math.sin(rad) * 0.085, -0.015),
        )
        leg = bpy.context.object
        leg.name = f"{name}_Leg{i}"
        leg.rotation_euler = Euler((math.radians(75), 0.0, rad), "XYZ")
        leg.parent = root
        assign_material(leg, leg_mat)
    return root


def import_mite_asset() -> bool:
    if not ASSET_GLB.exists():
        return False
    bpy.ops.import_scene.gltf(filepath=str(ASSET_GLB))
    return True


def animate_s04(frame_end: int) -> None:
    hide_named(("CottonSwab",), True)
    imported = import_mite_asset()
    if not imported:
        print("PLACEHOLDER_MITES otodectes_cynotis.glb missing; using simple body+8-leg placeholders")

    starts = [
        (-0.28, 1.35, 1.24),
        (-0.26, 1.70, 1.20),
        (-0.30, 2.05, 1.27),
        (-0.25, 2.35, 1.22),
        (-0.29, 2.65, 1.18),
        (-0.27, 1.95, 1.32),
    ]
    ends = [
        (-0.27, 1.55, 1.20),
        (-0.25, 1.92, 1.24),
        (-0.28, 2.28, 1.22),
        (-0.26, 2.55, 1.25),
        (-0.28, 2.90, 1.20),
        (-0.25, 2.15, 1.29),
    ]
    irrit_mat = new_material(
        "IrritationFlush", (0.78, 0.22, 0.24), roughness=0.4, subsurface=0.2, alpha=0.28
    )
    for i, (start, end) in enumerate(zip(starts, ends)):
        mite = bpy.data.objects.get(f"Mite_{i:02d}") or make_placeholder_mite(f"Mite_{i:02d}")
        hide_named((f"Mite_{i:02d}",), False)
        clear_animation(mite)
        keyframe_loc(mite, 1, start)
        mid = (
            (start[0] + end[0]) * 0.5,
            (start[1] + end[1]) * 0.5,
            (start[2] + end[2]) * 0.5 + 0.015,
        )
        keyframe_loc(mite, frame_end // 2, mid)
        keyframe_loc(mite, frame_end, end)
        keyframe_rot(mite, 1, (0.0, 0.0, math.radians(12 * i)))
        keyframe_rot(mite, frame_end, (0.0, 0.0, math.radians(12 * i + 18)))
        smooth_fcurves(mite)

        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=16, ring_count=8, radius=0.11, location=start
        )
        flush = bpy.context.object
        flush.name = f"Irritation_{i:02d}"
        flush.scale = (0.7, 1.1, 0.35)
        assign_material(flush, irrit_mat)

    cam = bpy.data.objects["CanalCamera"]
    target = bpy.data.objects["LookTarget"]
    clear_animation(cam)
    clear_animation(target)
    cam_keys = [
        (1, (2.55, 0.70, 2.05)),
        (28, (2.35, 1.25, 1.92)),
        (56, (2.20, 1.85, 1.82)),
        (frame_end, (2.05, 2.40, 1.74)),
    ]
    target_keys = [
        (1, (-0.18, 1.55, 1.24)),
        (28, (-0.18, 1.90, 1.24)),
        (56, (-0.18, 2.25, 1.23)),
        (frame_end, (-0.16, 2.58, 1.22)),
    ]
    for frame, loc in cam_keys:
        keyframe_loc(cam, frame, loc)
    for frame, loc in target_keys:
        keyframe_loc(target, frame, loc)
    smooth_fcurves(cam)
    smooth_fcurves(target)


def write_meta(out_dir: Path, shot: str, frame_end: int) -> None:
    meta = {
        "shot": shot,
        "frames": frame_end,
        "native_fps": WAN_FPS,
        "target_fps": 30,
        "resolution": [PASS_W, PASS_H],
        "wan_frame_rule": "4n+1",
        "base_blend": str(BASE_BLEND.relative_to(REPO_ROOT)),
        "work_blend": str(WORK_BLEND.relative_to(REPO_ROOT)),
        "placeholder_mites": shot == "s04" and not ASSET_GLB.exists(),
        "depth_near_far": list(DEPTH_RANGE[shot]),
        "depth_convention": "white=near, black=far, fixed inverse-depth range for the whole shot",
    }
    (out_dir / f"{shot}_pass_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    shot, out_dir = parse_args()
    out_dir.mkdir(parents=True, exist_ok=True)
    if Path(bpy.data.filepath).resolve() != BASE_BLEND.resolve() and not WORK_BLEND.exists():
        # Opened from CLI with the base file; keep going.
        pass
    ensure_work_copy()

    frame_end = SHOT_FRAMES[shot]
    setup_pass_render(frame_end)
    if shot == "s03":
        animate_s03(frame_end)
    else:
        animate_s04(frame_end)

    bpy.ops.wm.save_as_mainfile(filepath=str(WORK_BLEND))

    beauty_dir = out_dir / f"{shot}_beauty_frames"
    depth_dir = out_dir / f"{shot}_depth_frames"

    bpy.context.scene.render.use_compositing = False
    render_sequence(beauty_dir, frame_end)
    encode_mp4(beauty_dir, out_dir / f"{shot}_beauty.mp4", WAN_FPS)
    save_endpoint_frames(beauty_dir, out_dir, shot, "beauty")

    near, far = DEPTH_RANGE[shot]
    previous = apply_depth_override(near=near, far=far)
    render_sequence(depth_dir, frame_end)
    encode_mp4(depth_dir, out_dir / f"{shot}_depth.mp4", WAN_FPS)
    save_endpoint_frames(depth_dir, out_dir, shot, "depth")
    restore_materials(previous)
    write_meta(out_dir, shot, frame_end)
    print(f"DONE {shot} frames={frame_end} fps={WAN_FPS}")


if __name__ == "__main__":
    main()
