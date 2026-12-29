"""Original Jetfield aircraft geometry and livery atlas generation."""


from bisect import bisect_right
from dataclasses import dataclass
from math import cos, pi, sin

from PIL import Image, ImageDraw


PAINT = {
    "onyx": {"hull": (38, 44, 56), "belly": (23, 28, 36), "wing": (52, 61, 74), "stripe": (241, 179, 80)},
    "champagne": {"hull": (219, 174, 111), "belly": (160, 113, 68), "wing": (201, 158, 102), "stripe": (42, 47, 63)},
    "pearl": {"hull": (228, 235, 238), "belly": (141, 160, 176), "wing": (213, 222, 230), "stripe": (93, 146, 179)},
}


DETAIL = {
    "window": (20, 48, 63), "chrome": (144, 170, 184), "tire": (24, 29, 35),
    "intake": (32, 37, 45), "fan": (74, 83, 95), "red": (255, 75, 72),
    "green": (86, 237, 161), "white": (231, 247, 255),
}


SWATCHES = tuple(PAINT["onyx"]) + tuple(DETAIL)


SHADES = (0.55, 0.66, 0.75, 0.83, 0.90, 0.98, 1.08)


@dataclass(frozen=True)
class Jet:
    key: str
    title: str
    length: float
    span: float
    radius: float
    height: float
    windows: int
    engines: str
    tail: str
    winglet: float

    @property
    def clearance(self):
        return round(self.radius + 0.49, 3)


FLEET = {
    jet.key: jet for jet in (
        Jet("aster", "Aster", 10.4, 10.8, 0.72, 2.48, 4, "rear", "low", 0.34),
        Jet("vela", "Vela", 13.6, 13.0, 0.86, 3.12, 6, "rear", "high", 0.68),
        Jet("orion", "Orion", 17.0, 17.8, 1.04, 3.62, 9, "wing", "low", 0.92),
    )
}


def cross(a, b):
    return a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]


def subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


class Mesh:
    def __init__(self):
        self.vertices = []
        self.faces = []

    def points(self, vertices):
        first = len(self.vertices)
        self.vertices.extend(vertices)
        return tuple(range(first, len(self.vertices)))

    def face(self, indices, swatch, smooth=False):
        self.faces.append((tuple(indices), swatch, smooth))

    def solid(self, first, second, paints):
        """Connect two matching outlines into a closed convex part."""
        a, b = self.points(first), self.points(second)
        corners = first + second
        center = tuple(sum(p[i] for p in corners) / len(corners) for i in range(3))
        outlines = [(a, paints[0]), (b, paints[1])]
        outlines.extend(((a[i - 1], a[i], b[i], b[i - 1]), paints[2]) for i in range(len(a)))
        for face, paint in outlines:
            p, q, r = (self.vertices[i] for i in face[:3])
            normal = cross(subtract(q, p), subtract(r, p))
            if sum(x*y for x, y in zip(normal, subtract(p, center))) < 0:
                face = face[::-1]
            self.face(face, paint)


HULL = (
    (-0.51, 0.025, 0.17), (-0.48, 0.20, 0.13), (-0.41, 0.48, 0.08),
    (-0.32, 0.78, 0.02), (-0.21, 0.98, 0), (0.23, 1.00, 0),
    (0.32, 0.93, -0.012), (0.37, 0.77, -0.05), (0.43, 0.55, -0.10),
    (0.48, 0.30, -0.18), (0.51, 0.055, -0.24), (0.515, 0.008, -0.24),
)


ANGLES = tuple(2*pi*i/40 for i in range(40))


def hull_point(jet, station, angle, offset=1):
    left = max(0, min(bisect_right([s[0] for s in HULL], station) - 1, len(HULL) - 2))
    u0, r0, y0 = HULL[left]
    u1, r1, y1 = HULL[left + 1]
    t = (station - u0) / (u1 - u0)
    radius = (r0 + t*(r1-r0)) * jet.radius
    center = (y0 + t*(y1-y0)) * jet.radius
    return radius * cos(angle) * offset, center + radius * sin(angle) * offset, station * jet.length


def cabin(mesh, jet):
    rings = [mesh.points([hull_point(jet, s, a) for a in ANGLES]) for s, _, _ in HULL]
    mesh.face(rings[0][::-1], "hull")
    for lo, hi in zip(rings, rings[1:]):
        for i, a in enumerate(ANGLES):
            j = (i + 1) % len(ANGLES)
            center_angle = a + pi / len(ANGLES)
            paint = "hull"
            if -0.17 < sin(center_angle) < -0.075:
                paint = "stripe"
            elif sin(center_angle) <= -0.17:
                paint = "belly"
            mesh.face((lo[i], lo[j], hi[j], hi[i]), paint, True)
    mesh.face(rings[-1], "hull")

    for side in (1, -1):
        def patch(u0, u1, a0, a1, paint, offset, bevel=0.14):
            profile = (
                (bevel, 0), (1-bevel, 0), (1, bevel), (1, 1-bevel),
                (1-bevel, 1), (bevel, 1), (0, 1-bevel), (0, bevel),
            )
            vertices = []
            for u, a in profile:
                angle = a0 + (a1-a0)*a
                vertices.append(hull_point(jet, u0 + (u1-u0)*u, angle if side == 1 else pi-angle, offset))
            indices = mesh.points(vertices)
            mesh.face(indices[::-1] if side == 1 else indices, paint)

        for index in range(jet.windows):
            station = -0.155 + index * (0.360 / max(1, jet.windows - 1))
            width = 0.013 if jet.windows < 7 else 0.009
            patch(station-width, station+width, 0.17, 0.43, "chrome", 1.018)
            patch(station-width*0.8, station+width*0.8, 0.195, 0.405, "window", 1.027)

        for angle in (0.39, 0.76, 1.13):
            patch(0.306, 0.401, angle, angle+0.322, "chrome", 1.026)
            patch(0.311, 0.398, angle+0.018, angle+0.303, "window", 1.043)


def airfoil(mesh, polygon, thickness, paints):
    low = [(x, y-d/2, z) for (x, y, z), d in zip(polygon, thickness)]
    high = [(x, y+d/2, z) for (x, y, z), d in zip(polygon, thickness)]
    mesh.solid(low, high, paints)


def fin(mesh, x, polygon, thickness, paints):
    mesh.solid([(x-thickness/2, y, z) for y, z in polygon],
               [(x+thickness/2, y, z) for y, z in polygon], paints)


def body_attachments(mesh, jet):
    length, half_span, r = jet.length, jet.span / 2, jet.radius
    fin(mesh, 0, [(r*0.44, -length*0.225), (jet.height, -length*0.425),
                  (jet.height*0.97, -length*0.505), (r*0.43, -length*0.495)],
        0.16, ("wing", "wing", "stripe"))
    fin(mesh, 0, [(jet.height*0.83, -length*0.390), (jet.height, -length*0.426),
                  (jet.height*0.97, -length*0.504), (jet.height*0.82, -length*0.502)],
        0.18, ("stripe", "stripe", "stripe"))

    for sign in (-1, 1):
        airfoil(mesh, [
            (sign*r*0.55, -r*0.29, length*0.129),
            (sign*(half_span-0.22), r*0.23, -length*0.13),
            (sign*(half_span-0.20), r*0.23, -length*0.195),
            (sign*r*0.56, -r*0.30, -length*0.16),
        ], [0.22, 0.074, 0.064, 0.18], ("belly", "wing", "chrome"))
        fin(mesh, sign*(half_span-0.18), [(r*0.18, -length*0.132),
            (r*0.24+jet.winglet, -length*0.168), (r*0.25+jet.winglet, -length*0.199),
            (r*0.17, -length*0.207)], 0.134, ("stripe", "stripe", "chrome"))
        airfoil(mesh, [
            (sign*(half_span-0.26), r*0.28, -length*0.141),
            (sign*(half_span-0.10), r*0.28, -length*0.141),
            (sign*(half_span-0.10), r*0.28, -length*0.161),
            (sign*(half_span-0.26), r*0.28, -length*0.161),
        ], [0.10]*4, ("red", "red", "red") if sign < 0 else ("green", "green", "green"))

        tail_y = jet.height*0.82 if jet.tail == "high" else r*0.5
        stab = half_span*0.34
        airfoil(mesh, [
            (sign*0.04, tail_y, -length*(0.34 if jet.tail == "high" else 0.30)),
            (sign*stab, tail_y+0.11, -length*0.456),
            (sign*stab, tail_y+0.11, -length*0.510),
            (sign*0.04, tail_y, -length*0.465),
        ], [0.11, 0.05, 0.05, 0.085], ("belly", "wing", "chrome"))

        if jet.engines == "rear":
            x, y, z = sign*r*1.22, r*0.26, -length*0.289
            radius, depth = r*0.46, length*0.17
            pylon_y = y
        else:
            x, y, z = sign*half_span*0.38, -r*0.59, -length*0.015
            radius, depth = r*0.53, length*0.17
            pylon_y = -r*0.26
        inner_x = sign*r*0.65 if jet.engines == "rear" else x-sign*0.19
        airfoil(mesh, [(inner_x, pylon_y, z+depth*0.23), (x, y, z+depth*0.2),
                       (x, y, z-depth*0.28), (inner_x, pylon_y, z-depth*0.32)],
                [0.18]*4, ("belly", "wing", "chrome"))
        nacelle(mesh, x, y, z, radius, depth)


def nacelle(mesh, x, y, z, radius, length):
    angles = [2*pi*i/20 for i in range(20)]
    rings = [mesh.points([(x+radius*r*cos(a), y+radius*r*sin(a), z+length*s) for a in angles])
             for s, r in ((-0.52, 0.52), (-0.40, 0.78), (0.14, 1.0), (0.46, 0.97),
                         (0.50, 0.82), (0.31, 0.77))]
    for i, (lo, hi) in enumerate(zip(rings, rings[1:])):
        paint = ("fan", "belly", "hull", "chrome", "intake")[i]
        for j in range(len(angles)):
            k = (j+1) % len(angles)
            mesh.face((lo[j], lo[k], hi[k], hi[j]), paint, True)
    mesh.face(rings[0][::-1], "intake")
    hub, = mesh.points([(x, y, z+length*0.32)])
    for i, outer in enumerate(rings[-1]):
        mesh.face((hub, outer, rings[-1][(i+1) % len(angles)]), "fan" if i % 3 == 0 else "intake")


def build_atlas(colors, destination):
    atlas = Image.new("RGB", (64, 512))
    draw = ImageDraw.Draw(atlas)
    for i, swatch in enumerate(SWATCHES):
        for j, shade in enumerate(SHADES):
            cell = i*len(SHADES) + j
            x, y = (cell % 4)*16, (cell // 4)*16
            shaded = tuple(min(255, round(c*shade)) for c in colors[swatch])
            draw.rectangle((x, y, x+15, y+15), fill=shaded)
    atlas.save(destination)


def build_airframe(jet):
    mesh = Mesh()
    cabin(mesh, jet)
    body_attachments(mesh, jet)
    return mesh
