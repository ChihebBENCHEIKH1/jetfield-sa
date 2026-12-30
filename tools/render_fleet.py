"""Render the same original geometry that is exported to RenderWare."""
import argparse
from math import radians
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from airframes import (
    DETAIL, FLEET, PAINT, SWATCHES, build_airframe, gear_layout,
    propeller_locations, propeller_mesh, wheel_unit,
)


def linear(value):
    channel = value/255
    return channel/12.92 if channel <= .04045 else ((channel+.055)/1.055)**2.4


def surface(name, rgb, metal, roughness):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    color = (*map(linear, rgb), 1)
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = roughness
    material.diffuse_color = color
    return material


def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z", "Y").to_euler()


def airframe(variant, livery):
    jet = FLEET[variant]
    sources = [(build_airframe(jet), (0, 0, 0))]
    for _, _, x, z, radius in gear_layout(jet):
        wheel, _hub = wheel_unit(jet, x, z, radius)
        sources.append((wheel, (0, 0, 0)))
    for x, y, z, radius, blades in propeller_locations(jet):
        sources.append((propeller_mesh(radius, blades), (x, y, z)))

    vertices = []
    faces = []
    styles = []
    for source, (dx, dy, dz) in sources:
        base = len(vertices)
        vertices.extend((x+dx, -(z+dz), y+dy+jet.clearance) for x, y, z in source.vertices)
        for indices, swatch, smooth in source.faces:
            faces.append(tuple(base+index for index in indices))
            styles.append((swatch, smooth))
    mesh = bpy.data.meshes.new(jet.title)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    special = {"stripe": (.26, .32), "chrome": (.58, .28), "window": (.26, .13),
               "tire": (0, .82), "intake": (0, .64), "panel": (.13, .56)}
    for name, rgb in (PAINT[livery] | DETAIL).items():
        mesh.materials.append(surface(name, rgb, *special.get(name, (.29, .31))))
    for polygon, (swatch, smooth) in zip(mesh.polygons, styles):
        polygon.material_index = SWATCHES.index(swatch)
        polygon.use_smooth = smooth
    obj = bpy.data.objects.new(jet.title, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def slab(name, at, size, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    obj.data.materials.append(material)


def softbox(name, at, target, rgb, power, size, breadth):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = power
    data.color = rgb
    data.shape = "RECTANGLE"
    data.size = size
    data.size_y = breadth
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = at
    aim(obj, target)


def hangar(scene, fleet):
    concrete = surface("Apron", (55, 61, 66), .11, .47)
    texture = concrete.node_tree.nodes.new("ShaderNodeTexNoise")
    texture.inputs["Scale"].default_value = 1280
    bump = concrete.node_tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .21
    bump.inputs["Distance"].default_value = .042
    links = concrete.node_tree.links
    links.new(texture.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], concrete.node_tree.nodes.get("Principled BSDF").inputs["Normal"])
    slab("Apron", (0, 0, -.06), (220, 220, .1), concrete)

    marker = surface("Markings", (120, 101, 65), .04, .63)
    for x in ((-19, -7, 7, 20) if fleet else (13,)):
        for y in range(-24, 27, 4):
            slab("Lead-in dashes", (x, y, -.006), (.09, 1.8, .012), marker)

    wall = surface("Hangar panels", (42, 48, 55), .23, .67)
    ribs = surface("Hangar ribs", (55, 61, 69), .29, .55)
    wall_y = 26 if fleet else 20
    slab("Hangar wall", (0, wall_y, 5), (85, .35, 10), wall)
    for x in range(-40, 41, 2):
        slab("Rib", (x, wall_y-.24, 5), (.048, .14, 10), ribs)
    for x in (-20, 1, 22):
        slab("Steel column", (x, wall_y-.41, 5), (.27, .48, 10), ribs)
        softbox("Wall wash", (x, wall_y-1.7, 7.6), (x, wall_y-.18, 3), (.60, .73, .91), 310, 2, .6)

    world = bpy.data.worlds.new("Evening light")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (.28, .34, .45, 1)
    background.inputs["Strength"].default_value = .30
    scene.world = world
    softbox("Overhead", (4, -6, 12), (4, 0, 0), (.92, .96, 1), 4250, 11, 7)
    softbox("Warm rim", (11, 8, 9), (5, 0, 0), (1, .78, .51), 4550, 9, 5)
    softbox("Nose fill", (-3, -11, 5), (4, 0, 1), (.63, .79, 1), 1550, 8, 6)
    softbox("Apron fill", (19, -4, 5), (5, 1, 1), (.78, .85, 1), 2180, 8, 5)
    if fleet:
        softbox("Left apron fill", (-17, -7, 15), (-12, 4, 1), (.87, .92, 1), 5100, 13, 9)
        softbox("Aster rim", (-17, 9, 8), (-12, 1, 1), (1, .77, .52), 2800, 7, 5)
        softbox("Brant overhead", (17, 8, 14), (12, 13, 1), (.92, .97, 1), 4200, 12, 8)


def render(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    fleet = args.view == "fleet"
    if fleet:
        for variant, paint, position in (
            ("aster", "onyx", (-8.7, -5.3, 0)),
            ("vela", "champagne", (3.1, -3.5, 0)),
            ("orion", "pearl", (16.9, -.2, 0)),
            ("rook", "pearl", (-14.0, 7.9, 0)),
            ("brant", "champagne", (-.5, 12.6, 0)),
        ):
            plane = airframe(variant, paint)
            plane.location = position
            plane.rotation_euler.z = radians(-10)
        origin, target, scale, aspect = (12, -40, 36), (1.6, 5.2, 1), 49, 1.72
    else:
        plane = airframe("orion", "pearl")
        plane.location = (4.2, 0, 0)
        plane.rotation_euler.z = radians(-16)
        origin = (16, -26, 10.5)
        target, scale, aspect = ((4.2, .0, 1.3), 20.7, 1.57) if args.view == "mobile" else ((-3.0, .0, 1.2), 31.8, 2.15)

    hangar(scene, fleet)
    camera = bpy.data.cameras.new("Presentation camera")
    camera.type = "ORTHO"
    camera.ortho_scale = scale
    obj = bpy.data.objects.new("Presentation camera", camera)
    bpy.context.collection.objects.link(obj)
    obj.location = origin
    aim(obj, target)
    scene.camera = obj

    scene.render.engine = "CYCLES"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x = args.width
    scene.render.resolution_y = round(args.width/aspect)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "WEBP" if args.output.suffix == ".webp" else "PNG"
    scene.render.image_settings.quality = 88
    scene.render.filepath = str(args.output.resolve())
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("view", choices=("fleet", "cover", "mobile"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=1720)
    parser.add_argument("--samples", type=int, default=24)
    render(parser.parse_args(sys.argv[sys.argv.index("--")+1:]))
