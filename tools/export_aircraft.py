"""Export the original Jetfield fleet for classic GTA San Andreas PC."""

import argparse
from math import cos, pi, sin, sqrt
from pathlib import Path
import sys

from PIL import Image
import airframes as geometry


RW_SA = 0x36003
PLANES = {
    "shamal": ("aster", 519, 2.05, "onyx"),
    "at400": ("vela", 577, 2.70, "champagne"),
    "androm": ("orion", 592, 2.78, "pearl"),
}
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
ROOT = Path(__file__).resolve().parents[1]


def frame(clump, name, parent, position=(0.0, 0.0, 0.0)):
    result = rw.Frame()
    result.rotation_matrix = rw.Matrix(*[rw.Vector(*axis) for axis in IDENTITY])
    result.position = rw.Vector(*position)
    result.parent = parent
    result.name = name
    clump.frame_list.append(result)
    return len(clump.frame_list) - 1


def normalize(vector):
    length = sqrt(sum(value*value for value in vector))
    return tuple(value / length for value in vector) if length else (0.0, 0.0, 1.0)


def surface(face, vertices):
    a, b, c = [vertices[index] for index in face[:3]]
    return normalize(geometry.cross(geometry.subtract(b, a), geometry.subtract(c, a)))


def paint_cell(swatch, normal):
    nx, ny, nz = normal
    light = 0.72 + 0.30*ny - 0.13*nx + 0.06*nz
    shade = min(range(len(geometry.SHADES)), key=lambda i: abs(geometry.SHADES[i] - light))
    if swatch in ("red", "green", "white"):
        shade = len(geometry.SHADES) - 1
    cell = geometry.SWATCHES.index(swatch)*len(geometry.SHADES) + shade
    return rw.TexCoords((cell % 4 + 0.5) / 4, (cell // 4 + 0.5) / 32)


def sa_vector(vector, scale=1):
    x, y, z = vector
    return rw.Vector(x*scale, z*scale, y*scale)


def add_atomic(clump, mesh, frame_index, scale, texture_name, origin=(0, 0, 0)):
    result = rw.Geometry()
    result.surface_properties = rw.GeomSurfPro(1.0, 0.8, 1.0)
    uv = []
    smooth_normals = {}
    for polygon, _, smooth in mesh.faces:
        if smooth:
            direction = surface(polygon, mesh.vertices)
            for vertex in polygon:
                previous = smooth_normals.get(vertex, (0, 0, 0))
                smooth_normals[vertex] = tuple(a+b for a, b in zip(previous, direction))

    for polygon, color, smooth in mesh.faces:
        normal = surface(polygon, mesh.vertices)
        base = len(result.vertices)
        for index in polygon:
            vertex = geometry.subtract(mesh.vertices[index], origin)
            result.vertices.append(sa_vector(vertex, scale))
            result.normals.append(sa_vector(normalize(smooth_normals[index]) if smooth else normal))
            uv.append(paint_cell(color, normal))
        for i in range(1, len(polygon) - 1):
            # Swapping the source Y/Z axes changes handedness.
            a, b, c = base, base + i + 1, base + i
            result.triangles.append(rw.Triangle(b, a, 0, c))

    center = tuple((min(v[i] for v in result.vertices) + max(v[i] for v in result.vertices))/2 for i in range(3))
    radius = max(sqrt(sum((v[i]-center[i])**2 for i in range(3))) for v in result.vertices)
    result.bounding_sphere = rw.Sphere(*center, radius)
    result.uv_layers = [uv]
    material = rw.Material()
    material.flags = 0
    material.color = rw.RGBA(255, 255, 255, 255)
    material.surface_properties = rw.GeomSurfPro(1.0, 0.8, 1.0)
    material.is_textured = True
    texture = rw.Texture()
    texture.name = texture_name
    texture.filters = 2
    texture.uv_addressing = 0x11
    material.textures.append(texture)
    result.materials.append(material)

    atomic = rw.Atomic()
    atomic.frame = frame_index
    atomic.geometry = len(clump.geometry_list)
    atomic.flags = 4
    clump.geometry_list.append(result)
    clump.atomic_list.append(atomic)


def wheel_unit(jet, x, z, radius):
    mesh = geometry.Mesh()
    y = radius - jet.clearance
    geometry.fin(mesh, x, [(y, z-0.065), (-jet.radius*0.30, z-0.055),
                          (-jet.radius*0.30, z+0.09), (y, z+0.065)],
                 0.105, ("chrome", "chrome", "fan"))
    outline = [(y + radius*cos(pi*i/8), z + radius*sin(pi*i/8)) for i in range(16)]
    geometry.fin(mesh, x, outline, 0.24, ("tire", "tire", "tire"))
    geometry.fin(mesh, x, [(y+(a-y)*0.49, z+(b-z)*0.49) for a, b in outline],
                 0.255, ("chrome", "chrome", "fan"))
    return mesh, (x, y, z)


def collision_file(slot, model_id, jet, scale, clump):
    source = [vertex for geom in clump.geometry_list for vertex in geom.vertices]
    max_x = max(abs(v.x) for v in source)
    # Geometry attached to the landing gear is stored in frame-local coordinates.
    low = (-max_x, -jet.length*0.52*scale, -jet.clearance*scale)
    high = (max_x, jet.length*0.52*scale, jet.height*scale)
    center = (0.0, 0.0, (low[2]+high[2])/2)
    radius = sqrt(max_x**2 + high[1]**2 + ((high[2]-low[2])/2)**2)
    native_col.Sections.init_sections(3)
    entry = native_col.ColModel()
    entry.version, entry.model_name, entry.model_id = 3, slot, model_id
    entry.bounds = native_col.TBounds(low, high, center, radius)
    metal = native_col.TSurface(13, 0, 0, 0)

    def box(lo, hi):
        entry.boxes.append(native_col.TBox(tuple(v*scale for v in lo), tuple(v*scale for v in hi), metal))

    box((-jet.radius, -jet.length*0.44, -jet.radius), (jet.radius, jet.length*0.48, jet.radius))
    box((-jet.span*0.48, -jet.length*0.17, -jet.radius*0.29), (jet.span*0.48, jet.length*0.06, jet.radius*0.18))
    box((-0.14, -jet.length*0.51, jet.radius*0.43), (0.14, -jet.length*0.39, jet.height))
    writer = native_col.coll()
    writer.models.append(entry)
    return writer.write_memory()


def export_model(destination, slot, model_id, jet, scale):
    clump = rw.Clump()
    top = frame(clump, slot, -1)
    root = frame(clump, "chassis_dummy", top)
    body = frame(clump, "chassis", root)
    texture_name = "jf_" + slot
    add_atomic(clump, geometry.build_airframe(jet), body, scale, texture_name)
    frame(clump, "ped_frontseat", root, sa_vector((jet.radius*0.27, 0.0, jet.length*0.28), scale))
    frame(clump, "door_lf_dummy", root, sa_vector((-jet.radius, 0.0, jet.length*0.19), scale))
    frame(clump, "door_rf_dummy", root, sa_vector((jet.radius, 0.0, jet.length*0.19), scale))

    for name, dummy, x, z, radius in (
        ("misc_a", "wheel_rf_dummy", 0, jet.length*0.30, 0.23),
        ("gear_l", "wheel_lb_dummy", -jet.radius*1.5, -jet.length*0.10, 0.29),
        ("gear_r", "wheel_rb_dummy", jet.radius*1.5, -jet.length*0.10, 0.29),
    ):
        part_mesh, hub = wheel_unit(jet, x, z, radius)
        pivot = (x, -jet.radius*0.30, z)
        gear_frame = frame(clump, name, root, sa_vector(pivot, scale))
        frame(clump, dummy, gear_frame, sa_vector(geometry.subtract(hub, pivot), scale))
        add_atomic(clump, part_mesh, gear_frame, scale, texture_name, pivot)

    clump.collisions.append(rw.ExtensionColl(rw.types["Collision Model"], collision_file(
        slot, model_id, jet, scale, clump,
    )))
    file = rw.dff()
    file.clumps.append(clump)
    file.write_file(str(destination), RW_SA)
    return round(jet.clearance*scale, 3)


def export_texture(destination, texture_name, palette):
    # The same native texture name is used by each livery for this aircraft slot.
    self_contained = destination.with_suffix(".png")
    geometry.build_atlas(geometry.PAINT[palette] | geometry.DETAIL, self_contained)
    with Image.open(self_contained) as image:
        rgba = image.convert("RGBA")
    self_contained.unlink()
    native = rwtxd.TextureNative()
    native.platform_id = rw.NativePlatformType.D3D9
    native.d3d_format = rwtxd.D3DFormat.D3D_8888
    native.raster_format_flags = rwtxd.RasterFormat.RASTER_8888 << 8
    native.width, native.height = rgba.size
    native.name, native.raster_type, native.depth = texture_name, 4, 32
    native.filter_mode, native.uv_addressing = 2, 0x11
    native.pixels = [rgba.tobytes("raw", "BGRA")]
    dictionary = rwtxd.txd()
    dictionary.device_id = rwtxd.DeviceType.DEVICE_D3D9
    dictionary.native_textures.append(native)
    dictionary.write_file(destination, RW_SA)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dragonff", type=Path, required=True)
    options = parser.parse_args()
    sys.path.insert(0, str(options.dragonff.resolve()))
    global rw, rwtxd, native_col
    from gtaLib import dff as rw, txd as rwtxd, col as native_col

    target = ROOT / "models"
    skins = ROOT / "liveries"
    target.mkdir(exist_ok=True)
    for slot, (variant, model_id, scale, default) in PLANES.items():
        clearance = export_model(target / (slot + ".dff"), slot, model_id, geometry.FLEET[variant], scale)
        export_texture(target / (slot + ".txd"), "jf_" + slot, default)
        for palette in geometry.PAINT:
            out = skins / palette
            out.mkdir(parents=True, exist_ok=True)
            export_texture(out / (slot + ".txd"), "jf_" + slot, palette)
        print(slot, model_id, default, "floor clearance", clearance)


if __name__ == "__main__":
    main()
