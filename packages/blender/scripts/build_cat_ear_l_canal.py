"""Build a reusable feline ear L-canal scene and optional camera flythrough.

Clean plate only: no labels, logos, or baked-in text.
Run:
  blender --background --python packages/blender/scripts/build_cat_ear_l_canal.py -- --stills
  blender --background --python packages/blender/scripts/build_cat_ear_l_canal.py -- --render
"""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[2]
BLEND_PATH = SCRIPT_DIR.parent / "base" / "cat_ear_l_canal.blend"
EPISODE_DIR = REPO_ROOT / "episodes" / "ep001_ear_mites"
STILL_DIR = EPISODE_DIR / "renders" / "blender_l_canal"
FRAME_DIR = EPISODE_DIR / "renders" / "blender_l_canal" / "frames"
CLIP_PATH = EPISODE_DIR / "ai_shots" / "ep001_l_canal_blender.mp4"

FPS = 30
DURATION_SEC = 10
FRAME_END = FPS * DURATION_SEC
RES_X = 1080
RES_Y = 1920

# Educational scale, not surgical millimetres. Proportions keep the feline L readable in 9:16.
CANAL_RADIUS = 0.46
WALL = 0.11
BEND_Z = 2.15
HORIZONTAL_Y = 3.15
OPENING_Z = 7.55


def argv_after_double_dash() -> list[str]:
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1 :]
    return []


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01


def select_only(obj: bpy.types.Object) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def apply_object(obj: bpy.types.Object) -> None:
    select_only(obj)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)


def shade_smooth(obj: bpy.types.Object) -> None:
    select_only(obj)
    bpy.ops.object.shade_smooth()
    mesh = obj.data
    if hasattr(mesh, "use_auto_smooth"):
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(40)


def new_material(
    name: str,
    color: tuple[float, float, float],
    *,
    roughness: float = 0.38,
    subsurface: float = 0.18,
    transmission: float = 0.0,
    specular: float = 0.45,
    coat: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (-240, 0)
    out.location = (40, 0)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
    elif "Subsurface" in bsdf.inputs:
        bsdf.inputs["Subsurface"].default_value = subsurface
    if "Subsurface Radius" in bsdf.inputs:
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.25, 0.15)
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    elif "Transmission" in bsdf.inputs:
        bsdf.inputs["Transmission"].default_value = transmission
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = specular
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    elif "Clearcoat" in bsdf.inputs:
        bsdf.inputs["Clearcoat"].default_value = coat
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def assign_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def make_bezier_curve(name: str, points: list[tuple[float, float, float]]) -> bpy.types.Object:
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 24
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for i, point in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = Vector(point)
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    return obj


def canal_centerline() -> list[tuple[float, float, float]]:
    # Long vertical canal, then a tight feline L into a short horizontal canal.
    return [
        (0.00, 0.00, OPENING_Z),
        (0.00, 0.00, 6.55),
        (0.00, 0.00, 5.45),
        (0.00, 0.00, 4.35),
        (0.00, 0.00, 3.25),
        (0.00, 0.00, 2.45),
        (0.00, 0.04, 1.88),
        (0.00, 0.22, BEND_Z - 0.55),
        (0.00, 0.58, 1.42),
        (0.00, 1.15, 1.34),
        (0.00, 1.85, 1.34),
        (0.00, 2.50, 1.34),
        (0.00, HORIZONTAL_Y, 1.34),
    ]


def tighten_l_bend(path: bpy.types.Object) -> None:
    spline = path.data.splines[0]
    # Keep the vertical run straight, then force a readable 90-degree feline bend.
    for idx in range(0, 6):
        bp = spline.bezier_points[idx]
        bp.handle_left_type = "VECTOR"
        bp.handle_right_type = "VECTOR"
    for idx in (7, 8):
        bp = spline.bezier_points[idx]
        bp.handle_left_type = "ALIGNED"
        bp.handle_right_type = "ALIGNED"
    for idx in range(10, len(spline.bezier_points)):
        bp = spline.bezier_points[idx]
        bp.handle_left_type = "VECTOR"
        bp.handle_right_type = "VECTOR"


def make_circle_bevel(name: str, radius: float) -> bpy.types.Object:
    bpy.ops.curve.primitive_bezier_circle_add(radius=radius, location=(0.0, 0.0, 0.0))
    obj = bpy.context.object
    obj.name = name
    obj.data.resolution_u = 12
    obj.hide_render = True
    obj.hide_viewport = True
    return obj


def curve_to_mesh(obj: bpy.types.Object, name: str) -> bpy.types.Object:
    select_only(obj)
    bpy.ops.object.convert(target="MESH")
    mesh_obj = bpy.context.object
    mesh_obj.name = name
    return mesh_obj


def add_solidify(obj: bpy.types.Object, thickness: float) -> None:
    mod = obj.modifiers.new("Wall", "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = 1.0
    mod.use_even_offset = True
    select_only(obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def add_boolean_difference(target: bpy.types.Object, cutter: bpy.types.Object, name: str) -> None:
    mod = target.modifiers.new(name, "BOOLEAN")
    mod.operation = "DIFFERENCE"
    try:
        mod.solver = "FLOAT"
    except TypeError:
        pass
    mod.object = cutter
    select_only(target)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def bisect_cutaway(obj: bpy.types.Object) -> None:
    """Remove the +X half so the camera can see into the L-canal."""
    select_only(obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.bisect(
        plane_co=(0.0, 0.0, 0.0),
        plane_no=(1.0, 0.0, 0.0),
        clear_inner=False,
        clear_outer=True,
        use_fill=False,
    )
    bpy.ops.object.mode_set(mode="OBJECT")
    shade_smooth(obj)


def build_canal_wall(materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    path = make_bezier_curve("CanalPath", canal_centerline())
    tighten_l_bend(path)
    bevel = make_circle_bevel("CanalBevel", CANAL_RADIUS)
    path.data.bevel_mode = "OBJECT"
    path.data.bevel_object = bevel
    path.data.use_fill_caps = False
    wall = curve_to_mesh(path, "CanalWall")
    add_solidify(wall, WALL)
    assign_material(wall, materials["mucosa"])
    shade_smooth(wall)
    return wall


def build_outer_sheath(materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    path = make_bezier_curve("CanalSheathPath", canal_centerline())
    tighten_l_bend(path)
    bevel = make_circle_bevel("CanalSheathBevel", CANAL_RADIUS + WALL + 0.02)
    path.data.bevel_mode = "OBJECT"
    path.data.bevel_object = bevel
    path.data.use_fill_caps = False
    sheath = curve_to_mesh(path, "CanalSheath")
    add_solidify(sheath, 0.08)
    assign_material(sheath, materials["cartilage"])
    shade_smooth(sheath)
    return sheath


def build_pinna(materials: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=48,
        ring_count=24,
        radius=1.0,
        location=(0.0, -0.18, OPENING_Z + 0.95),
    )
    pinna = bpy.context.object
    pinna.name = "Pinna"
    pinna.scale = (1.25, 0.62, 2.05)
    pinna.rotation_euler = Euler((math.radians(8), math.radians(-6), math.radians(-8)), "XYZ")
    apply_object(pinna)
    mesh = pinna.data
    for vert in mesh.vertices:
        local = vert.co
        tip = max(0.0, local.z / 2.1)
        local.x *= 1.0 - 0.42 * tip
        local.y *= 1.0 - 0.18 * tip
        if local.z < -0.7:
            local.x *= 0.62
            local.y *= 0.72
        if local.y > 0.05:
            local.y -= 0.12
    mesh.update()
    assign_material(pinna, materials["pinna"])
    shade_smooth(pinna)

    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=32,
        ring_count=16,
        radius=0.78,
        location=(-0.08, 0.04, OPENING_Z + 0.78),
    )
    inner = bpy.context.object
    inner.name = "PinnaInner"
    inner.scale = (0.95, 0.28, 1.35)
    apply_object(inner)
    assign_material(inner, materials["mucosa"])
    shade_smooth(inner)
    return [pinna, inner]


def build_eardrum(materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=48,
        ring_count=24,
        radius=1.0,
        location=(0.0, HORIZONTAL_Y + 0.10, 1.34),
    )
    drum = bpy.context.object
    drum.name = "TympanicMembrane"
    drum.scale = (CANAL_RADIUS * 0.90, 0.028, CANAL_RADIUS * 0.98)
    drum.rotation_euler = Euler((math.radians(8), 0.0, 0.0), "XYZ")
    apply_object(drum)
    assign_material(drum, materials["eardrum"])
    shade_smooth(drum)

    bpy.ops.mesh.primitive_torus_add(
        major_radius=CANAL_RADIUS * 0.96,
        minor_radius=0.035,
        major_segments=48,
        minor_segments=12,
        location=(0.0, HORIZONTAL_Y + 0.08, 1.34),
        rotation=(math.radians(90), 0.0, 0.0),
    )
    annulus = bpy.context.object
    annulus.name = "TympanicAnnulus"
    assign_material(annulus, materials["umbo"])
    shade_smooth(annulus)

    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=24,
        ring_count=12,
        radius=0.055,
        location=(0.03, HORIZONTAL_Y + 0.05, 1.28),
    )
    umbo = bpy.context.object
    umbo.name = "Umbo"
    umbo.scale = (1.0, 0.45, 1.15)
    apply_object(umbo)
    assign_material(umbo, materials["umbo"])
    shade_smooth(umbo)
    return drum


def build_debris(materials: dict[str, bpy.types.Material]) -> list[bpy.types.Object]:
    specs = [
        ((0.02, 0.38, 1.62), (0.22, 0.18, 0.14), 11),
        ((-0.05, 0.62, 1.42), (0.18, 0.24, 0.12), 23),
        ((0.04, 0.88, 1.28), (0.16, 0.14, 0.11), 37),
        ((-0.03, 1.45, 1.08), (0.14, 0.16, 0.10), 41),
        ((0.03, 2.20, 1.06), (0.13, 0.15, 0.09), 53),
        ((-0.02, 0.12, 2.55), (0.12, 0.10, 0.09), 67),
        ((0.05, 0.50, 1.38), (0.11, 0.13, 0.08), 79),
    ]
    objs: list[bpy.types.Object] = []
    for i, (loc, scale, seed) in enumerate(specs):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=loc)
        blob = bpy.context.object
        blob.name = f"Cerumen_{i:02d}"
        blob.scale = (scale[0] * 0.82, scale[1] * 0.95, scale[2] * 0.55)
        blob.rotation_euler = Euler((seed * 0.11, seed * 0.07, seed * 0.05), "XYZ")
        apply_object(blob)
        tex = bpy.data.textures.new(f"CerumenDisp_{i:02d}", type="CLOUDS")
        tex.noise_scale = 0.28
        disp = blob.modifiers.new("Crumble", "DISPLACE")
        disp.texture = tex
        disp.strength = 0.32
        select_only(blob)
        bpy.ops.object.modifier_apply(modifier=disp.name)
        assign_material(blob, materials["cerumen"])
        shade_smooth(blob)
        objs.append(blob)
    return objs


def build_head_hint(materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=32,
        ring_count=16,
        radius=1.0,
        location=(-1.55, -0.55, OPENING_Z + 0.35),
    )
    head = bpy.context.object
    head.name = "HeadHint"
    head.scale = (1.35, 1.05, 1.45)
    apply_object(head)
    assign_material(head, materials["fur"])
    shade_smooth(head)
    return head


def setup_world_and_lights() -> None:
    world = bpy.data.worlds.new("ClinicWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.025, 0.035, 0.05, 1.0)
    bg.inputs["Strength"].default_value = 0.55

    def add_light(name: str, type_: str, loc: tuple[float, float, float], energy: float, size: float = 2.0):
        bpy.ops.object.light_add(type=type_, location=loc)
        light = bpy.context.object
        light.name = name
        light.data.energy = energy
        if type_ == "AREA":
            light.data.size = size
            light.data.shape = "DISK"
        return light

    key = add_light("KeyLight", "AREA", (4.8, -2.4, 7.2), 650.0, 3.4)
    key.rotation_euler = Euler((math.radians(55), 0.0, math.radians(50)), "XYZ")
    fill = add_light("FillLight", "AREA", (3.2, 4.5, 3.4), 220.0, 4.0)
    fill.rotation_euler = Euler((math.radians(75), 0.0, math.radians(140)), "XYZ")
    rim = add_light("RimLight", "AREA", (-2.5, -3.0, 5.5), 180.0, 2.2)
    rim.rotation_euler = Euler((math.radians(70), 0.0, math.radians(-40)), "XYZ")

    bpy.ops.object.light_add(type="POINT", location=(1.15, 0.2, 5.4))
    otoscope = bpy.context.object
    otoscope.name = "OtoscopeLight"
    otoscope.data.energy = 18.0
    otoscope.data.shadow_soft_size = 0.25
    return otoscope


def keyframe(obj: bpy.types.Object, frame: int, location: tuple[float, float, float]) -> None:
    obj.location = Vector(location)
    obj.keyframe_insert(data_path="location", frame=frame)


def smooth_fcurves(obj: bpy.types.Object) -> None:
    if not obj.animation_data or not obj.animation_data.action:
        return
    action = obj.animation_data.action
    fcurves = getattr(action, "fcurves", None)
    if not fcurves and hasattr(action, "layers"):
        # Blender 5.x layered actions store F-curves on channelbags.
        fcurves = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    fcurves.extend(bag.fcurves)
    if not fcurves:
        return
    for fc in fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "EASE_IN_OUT"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def setup_camera(otoscope: bpy.types.Object) -> bpy.types.Object:
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.15, 5.2))
    target = bpy.context.object
    target.name = "LookTarget"

    bpy.ops.object.camera_add(location=(5.6, -1.8, 5.4))
    cam = bpy.context.object
    cam.name = "CanalCamera"
    cam.data.lens = 35
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 36
    cam.data.clip_start = 0.05
    cam.data.clip_end = 120
    cam.data.dof.use_dof = False
    bpy.context.scene.camera = cam

    track = cam.constraints.new("TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    # Hold the L-profile, travel down the vertical canal, then turn to face the eardrum.
    cam_keys = [
        (1, (9.80, -5.40, 6.15)),
        (90, (8.20, -3.80, 6.05)),
        (150, (6.60, -1.70, 4.90)),
        (210, (5.30, 0.15, 2.55)),
        (255, (3.80, 0.95, 2.05)),
        (300, (2.35, 1.20, 1.70)),
    ]
    target_keys = [
        (1, (0.00, 1.05, 5.35)),
        (90, (0.00, 0.85, 5.45)),
        (150, (0.00, 0.25, 3.95)),
        (210, (0.00, 0.45, 1.85)),
        (255, (0.00, 1.70, 1.42)),
        (300, (0.00, 3.05, 1.34)),
    ]
    for frame, loc in cam_keys:
        keyframe(cam, frame, loc)
    for frame, loc in target_keys:
        keyframe(target, frame, loc)
    smooth_fcurves(cam)
    smooth_fcurves(target)

    # Keep a small inspection light near the camera as it enters the canal.
    copy = otoscope.constraints.new("COPY_LOCATION")
    copy.target = cam
    copy.use_offset = True
    otoscope.location = Vector((0.15, 0.05, -0.1))
    return cam


def setup_render(preview: bool) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = FRAME_END
    scene.frame_current = 1
    if preview:
        scene.render.resolution_x = 540
        scene.render.resolution_y = 960
        scene.eevee.taa_render_samples = 16
    else:
        scene.render.resolution_x = RES_X
        scene.render.resolution_y = RES_Y
        scene.eevee.taa_render_samples = 32
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(FRAME_DIR / "frame_")
    scene.eevee.use_raytracing = True
    scene.eevee.use_shadows = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"


def apply_cutaway(objects: list[bpy.types.Object]) -> None:
    for obj in objects:
        bisect_cutaway(obj)


def build_scene() -> None:
    clear_scene()
    materials = {
        "pinna": new_material("PinnaSkin", (0.73, 0.52, 0.46), roughness=0.48, subsurface=0.22),
        "fur": new_material("HeadFur", (0.42, 0.33, 0.28), roughness=0.72, subsurface=0.08),
        "cartilage": new_material("CanalCartilage", (0.62, 0.38, 0.36), roughness=0.42, subsurface=0.28),
        "mucosa": new_material("CanalMucosa", (0.70, 0.30, 0.33), roughness=0.34, subsurface=0.42, coat=0.12),
        "eardrum": new_material(
            "Eardrum",
            (0.82, 0.74, 0.68),
            roughness=0.22,
            subsurface=0.16,
            transmission=0.18,
            specular=0.62,
            coat=0.18,
        ),
        "umbo": new_material("Umbo", (0.55, 0.42, 0.38), roughness=0.3, subsurface=0.1),
        "cerumen": new_material("Cerumen", (0.12, 0.06, 0.03), roughness=0.78, subsurface=0.02),
    }

    wall = build_canal_wall(materials)
    pinna_parts = build_pinna(materials)
    drum = build_eardrum(materials)
    debris = build_debris(materials)
    head = build_head_hint(materials)

    apply_cutaway([wall, head])

    otoscope = setup_world_and_lights()
    setup_camera(otoscope)
    setup_render(preview=False)

    # Keep anatomy collections readable for later layer renders.
    for obj, coll_name in (
        (pinna_parts[0], "PINNA"),
        (wall, "VERTICAL_AND_L_CANAL"),
        (drum, "EARDRUM"),
        (debris[0], "DEBRIS"),
    ):
        coll = bpy.data.collections.get(coll_name) or bpy.data.collections.new(coll_name)
        if coll.name not in bpy.context.scene.collection.children:
            bpy.context.scene.collection.children.link(coll)

    BLEND_PATH.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    print(f"SAVED_BLEND {BLEND_PATH}")


def render_stills() -> None:
    STILL_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    setup_render(preview=True)
    for frame, name in (
        (1, "t00_establish"),
        (90, "t03_enter"),
        (180, "t06_vertical"),
        (230, "t08_lbend"),
        (300, "t10_eardrum"),
    ):
        scene.frame_set(frame)
        scene.render.filepath = str(STILL_DIR / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        print(f"STILL {name} frame={frame}")


def encode_clip() -> None:
    CLIP_PATH.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-framerate",
        str(FPS),
        "-i",
        str(FRAME_DIR / "frame_%04d.png"),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "16",
        "-movflags",
        "+faststart",
        str(CLIP_PATH),
    ]
    subprocess.run(cmd, check=True)
    print(f"CLIP {CLIP_PATH}")


def render_animation() -> None:
    FRAME_DIR.mkdir(parents=True, exist_ok=True)
    setup_render(preview=False)
    scene = bpy.context.scene
    scene.render.filepath = str(FRAME_DIR / "frame_")
    bpy.ops.render.render(animation=True)
    print(f"FRAMES {FRAME_DIR}")
    encode_clip()


def main() -> None:
    args = set(argv_after_double_dash())
    build_scene()
    if "--stills" in args:
        render_stills()
    if "--render" in args:
        render_animation()


if __name__ == "__main__":
    main()
