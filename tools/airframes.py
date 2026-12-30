"""Original Jetfield aircraft geometry and livery atlas generation."""


from bisect import bisect_right
from dataclasses import dataclass
from math import ceil, copysign, cos, hypot, pi, sin


PAINT = {
    "onyx": {"hull": (38, 44, 56), "belly": (23, 28, 36), "wing": (52, 61, 74), "stripe": (241, 179, 80), "accent": (103, 101, 96)},
    "champagne": {"hull": (209, 180, 139), "belly": (155, 121, 89), "wing": (198, 166, 126), "stripe": (42, 47, 63), "accent": (236, 209, 157)},
    "pearl": {"hull": (228, 235, 238), "belly": (141, 160, 176), "wing": (213, 222, 230), "stripe": (75, 124, 156), "accent": (160, 178, 186)},
}


DETAIL = {
    "window": (24, 45, 57), "chrome": (141, 158, 168), "tire": (24, 29, 35),
    "panel": (93, 108, 114),
    "intake": (32, 37, 45), "fan": (74, 83, 95), "red": (255, 75, 72),
    "green": (86, 237, 161), "white": (231, 247, 255),
}


SWATCHES = tuple(PAINT["onyx"]) + tuple(DETAIL)


SHADES = (0.55, 0.66, 0.75, 0.83, 0.90, 0.98, 1.08)


@dataclass(frozen=True)
class Aircraft:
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
    def has_propellers(self):
        return self.engines in {"piston", "radial"}

    @property
    def clearance(self):
        return round(self.radius + 0.49, 3)


FLEET = {
    jet.key: jet for jet in (
        Aircraft("aster", "Aster", 10.4, 9.2, 0.72, 2.48, 5, "rear", "low", 0.22),
        Aircraft("vela", "Vela", 13.6, 13.3, 0.86, 3.12, 7, "rear", "high", 0.57),
        Aircraft("orion", "Orion", 17.0, 17.8, 1.04, 3.62, 10, "wing", "low", 0.74),
        Aircraft("rook", "Rook", 7.8, 10.8, 0.64, 1.91, 2, "piston", "low", 0),
        Aircraft("brant", "Brant", 14.4, 19.5, 1.19, 3.64, 3, "radial", "low", 0),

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


# Length fraction, radius fraction and vertical offset from the cabin center.
# Closely spaced nose stations round off the radome and leave room for the windscreen.
HULL = (
    (-0.516, .023, .205), (-.502, .16, .183), (-.476, .32, .145),
    (-.431, .50, .099), (-.388, .70, .052), (-.337, .88, .022),
    (-.276, .98, .003), (-.21, 1, 0), (.20, 1, 0), (.25, .99, -.006),
    (.291, .961, -.021), (.331, .896, -.051), (.367, .774, -.091),
    (.402, .624, -.125), (.433, .465, -.151), (.456, .298, -.164),
    (.469, .162, -.171), (.474, .067, -.174), (.476, .008, -.175),
)
PROPELLER_HULLS = {
    "piston": (
        (-.507, .05, .15), (-.48, .16, .14), (-.38, .30, .12), (-.27, .58, .045),
        (-.16, .89, 0), (-.05, 1, 0), (.20, 1, 0), (.265, .96, -.025),
        (.315, .82, -.10), (.365, .69, -.18), (.44, .55, -.18), (.488, .43, -.15),
    ),
    "radial": (
        (-.518, .06, .15), (-.475, .25, .12), (-.414, .48, .075), (-.332, .73, .029),
        (-.245, .92, .012), (-.148, 1, 0), (.226, 1, 0), (.291, .985, 0),
        (.35, .91, -.01), (.402, .77, -.036), (.448, .52, -.07), (.478, .24, -.086), (.489, .06, -.09),
    ),
}
PROFILES = {"jet": HULL, **PROPELLER_HULLS}
STATIONS = {key: tuple(section[0] for section in profile) for key, profile in PROFILES.items()}
ANGLES = tuple(2*pi*i/48 for i in range(48))


def hull_point(jet, station, angle, offset=1):
    key = jet.engines if jet.has_propellers else "jet"
    profile = PROFILES[key]
    left = max(0, min(bisect_right(STATIONS[key], station) - 1, len(profile) - 2))
    u0, r0, y0 = profile[left]
    u1, r1, y1 = profile[left + 1]
    t = (station - u0) / (u1 - u0)
    radius = (r0 + t*(r1-r0)) * jet.radius
    center = (y0 + t*(y1-y0)) * jet.radius
    across, vertical = cos(angle), sin(angle)
    if jet.engines == "piston":
        # Round the cabin's corners without shrinking its flat side and windscreen.
        across = copysign(abs(across)**.67, across)
        vertical = copysign(abs(vertical)**.69, vertical)
    return radius * across * offset, center + radius * vertical * offset, station * jet.length


def surface_detail(mesh, jet, side, points, paint, offset=1.024):
    # Subdivide in cabin coordinates so the patch stays above the curved shell.
    # A large flat window polygon would cut through the windscreen profile.
    center = tuple(sum(value)/len(points) for value in zip(*points))
    cache = {}

    def vertex(station, angle):
        key = (round(station, 9), round(angle, 9))
        if key not in cache:
            cache[key], = mesh.points([hull_point(jet, station, angle if side == 1 else pi-angle, offset)])
        return cache[key]

    for first, second in zip(points, (*points[1:], points[0])):
        count = max(2, ceil(abs(first[1]-second[1])/.18))
        rows = []
        for row in range(count+1):
            t = row/count
            rows.append([
                vertex(*[c+(a-c)*t+(b-a)*column/count for c, a, b in zip(center, first, second)])
                for column in range(row+1)
            ])
        for row in range(count):
            for column in range(row+1):
                faces = [(rows[row][column], rows[row+1][column], rows[row+1][column+1])]
                if column < row:
                    faces.append((rows[row][column], rows[row+1][column+1], rows[row][column+1]))
                for face in faces:
                    mesh.face(face[::-1] if side == 1 else face, paint, True)


def cabin_panel(mesh, jet, side, span, arc, paint, offset, sweep=0, bevel=.17):
    s0, s1 = span
    a0, a1 = arc
    outline = (
        (bevel, 0), (1-bevel, 0), (1, bevel), (1, 1-bevel),
        (1-bevel, 1), (bevel, 1), (0, 1-bevel), (0, bevel),
    )
    surface_detail(mesh, jet, side, [
        (s0 + (s1-s0)*u + (v-.5)*sweep, a0 + (a1-a0)*v)
        for u, v in outline
    ], paint, offset)


def entry_door(mesh, jet, side, begin, end, low=-.25, high=.63):
    # An inset outline drawn on the curved cabin, leaving the actual fuselage closed.
    inset = .004
    points = [(begin+inset, low), (end-inset, low), (end, low+.10), (end, high-.10),
              (end-inset, high), (begin+inset, high), (begin, high-.10), (begin, low+.10)]
    center = ((begin+end)/2, (low+high)/2)
    inner = [(center[0] + (s-center[0])*.86, center[1] + (a-center[1])*.94) for s, a in points]
    for i in range(len(points)):
        j = (i+1) % len(points)
        surface_detail(mesh, jet, side, [points[i], points[j], inner[j], inner[i]], "panel", 1.019)
    cabin_panel(mesh, jet, side, (begin+.006, begin+.015), (.11, .15), "chrome", 1.027)


def cabin(mesh, jet):
    key = jet.engines if jet.has_propellers else "jet"
    rings = [mesh.points([hull_point(jet, s, a) for a in ANGLES]) for s in STATIONS[key]]
    mesh.face(rings[0][::-1], "panel")
    for station_index, (rear, front) in enumerate(zip(rings, rings[1:])):
        for i, angle in enumerate(ANGLES):
            j = (i+1) % len(ANGLES)
            vertical = sin(angle + pi/len(ANGLES))
            paint = "hull"
            if 2 <= station_index < len(rings)-4:
                if -.24 < vertical < -.12:
                    paint = "stripe"
                elif -.37 < vertical <= -.24:
                    paint = "accent"
                elif vertical <= -.37:
                    paint = "belly"
            elif vertical <= -.37:
                paint = "belly"
            mesh.face((rear[i], rear[j], front[j], front[i]), paint, True)
    mesh.face(rings[-1], "hull")

    if jet.has_propellers:
        propeller_cabin_details(mesh, jet)
        return

    for side in (1, -1):
        for index in range(jet.windows):
            station = -.184 + index*(.356/(jet.windows-1))
            width = .0125 if jet.windows < 8 else .0091
            cabin_panel(mesh, jet, side, (station-width, station+width), (.125, .39), "panel", 1.021)
            cabin_panel(mesh, jet, side, (station-width*.84, station+width*.84), (.149, .366), "window", 1.029)

        # Front windscreens follow the nose slope. The side panes extend aft across the shoulder.
        for span, arc, sweep in (
            ((.288, .350), (.238, .56), -.010),
            ((.325, .390), (.596, .963), .017),
            ((.339, .410), (1.003, 1.527), .018),
        ):
            cabin_panel(mesh, jet, side, span, arc, "panel", 1.026, sweep)
            cabin_panel(mesh, jet, side, (span[0]+.0028, span[1]-.0028),
                        (arc[0]+.023, arc[1]-.023), "window", 1.038, sweep)

        entry_door(mesh, jet, side, .202, .258)
        if jet.engines == "wing":
            entry_door(mesh, jet, side, -.273, -.220)


# Chord fraction and section thickness for a cambered loft.
PROFILE = (
    (0, 0), (.085, .62), (.24, 1), (.45, .83), (.67, .53), (.73, .43),
    (.749, .40), (.89, .19), (1, .025), (.93, -.072), (.70, -.21),
    (.45, -.37), (.22, -.49), (.075, -.36),
)


def lifting_surface(mesh, sections, side=1, vertical=False, tip="chrome", controls=False):
    """Loft the wing or tail through tapered chord sections."""
    rings = []
    for index, (span, height, leading, chord, thick) in enumerate(sections):
        previous = sections[max(0, index-1)]
        following = sections[min(len(sections)-1, index+1)]
        dx, dy = following[0]-previous[0], following[1]-previous[1]
        run = hypot(dx, dy)
        ring = []
        for fraction, depth in PROFILE:
            x = side*(span-dy*depth*thick/run)
            y = height+dx*depth*thick/run
            z = leading-fraction*chord
            ring.append((y, x, z) if vertical else (x, y, z))
        rings.append(mesh.points(ring))

    reverse = (side == -1) != vertical
    for index, (inner, outer) in enumerate(zip(rings, rings[1:])):
        winglet = controls and index == len(rings)-2
        for i in range(len(PROFILE)):
            j = (i+1) % len(PROFILE)
            paint = "wing" if i < 8 else "belly"
            if winglet:
                paint = "stripe" if i < 8 else "wing"
            elif controls and index in (1, 2) and i == 5:
                paint = "panel"
            face = (inner[i], outer[i], outer[j], inner[j])
            mesh.face(face[::-1] if reverse else face, paint, True)
    mesh.face(rings[-1] if reverse else rings[-1][::-1], tip)


def fin(mesh, x, polygon, thickness, paints):
    mesh.solid([(x-thickness/2, y, z) for y, z in polygon],
               [(x+thickness/2, y, z) for y, z in polygon], paints)


def body_attachments(mesh, jet):
    length, half_span, r = jet.length, jet.span/2, jet.radius
    lifting_surface(mesh, [
        (.35*r, 0, -.205*length, .307*length, .16),
        (jet.height*.50, 0, -.307*length, .216*length, .118),
        (jet.height*.86, 0, -.392*length, .140*length, .083),
        (jet.height, 0, -.428*length, .088*length, .048),
    ], vertical=True, tip="stripe")

    for side in (-1, 1):
        leading = .167 if jet.engines == "wing" else .144
        sweep = .817 if jet.key == "aster" else 1
        lifting_surface(mesh, [
            (.48*r, -.34*r, leading*length, .314*length, r*.32),
            (.25*half_span, -.28*r, .094*length, .268*length, r*.21),
            (.56*half_span, -.12*r, -.008*length*sweep, .215*length, r*.122),
            (.89*half_span, .14*r, -.120*length*sweep, .141*length, r*.069),
            (.96*half_span, .26*r, -.143*length*sweep, .108*length, r*.050),
            (half_span, .26*r+jet.winglet, -.205*length*sweep, .063*length, r*.023),
        ], side=side, tip="red" if side == -1 else "green", controls=True)

        tail_y = jet.height*.91 if jet.tail == "high" else r*.64
        tail_forward = -.397 if jet.tail == "high" else -.334
        lifting_surface(mesh, [
            (.035, tail_y, length*tail_forward, .170*length, .092),
            (.19*half_span, tail_y+.09, length*(tail_forward-.080), .115*length, .065),
            (.34*half_span, tail_y+.16, length*(tail_forward-.125), .069*length, .035),
        ], side=side)

        if jet.engines == "rear":
            x, y, z = side*r*1.30, r*.34, -length*.283
            radius, depth = r*.51, length*.178
            inside, height = side*r*.69, y-r*.035
        else:
            x, y, z = side*half_span*.36, -r*.59, length*.013
            radius, depth = r*.61, length*.188
            inside, height = x-side*.22, -r*.24
        mesh.solid(
            [(inside, height, z+depth*.08), (inside, height, z-depth*.34),
             (x, y+radius*.66, z-depth*.31), (x, y+radius*.82, z+depth*.08)],
            [(inside, height+.16, z+depth*.08), (inside, height+.16, z-depth*.34),
             (x, y+radius*.62, z-depth*.31), (x, y+radius*.88, z+depth*.08)],
            ("belly", "wing", "wing"),
        )
        nacelle(mesh, x, y, z, radius, depth)


def nacelle(mesh, x, y, z, radius, length):
    angles = [2*pi*i/28 for i in range(28)]
    profile = ((-.53, .43), (-.48, .49), (-.40, .62), (-.24, .82),
               (.16, 1), (.36, 1.017), (.47, .958), (.50, .865),
               (.455, .811), (.35, .79), (.215, .78))
    rings = [mesh.points([
        (x+radius*r*cos(a), y+radius*r*sin(a), z+length*s) for a in angles
    ]) for s, r in profile]
    paints = ("panel", "chrome", "belly", "hull", "hull", "hull", "chrome", "chrome", "intake", "intake")
    for (rear, front), paint in zip(zip(rings, rings[1:]), paints):
        for i in range(len(angles)):
            j = (i+1) % len(angles)
            mesh.face((rear[i], rear[j], front[j], front[i]), paint, True)
    mesh.face(rings[0][::-1], "intake")
    mesh.face(rings[-1], "intake")
    for index in range(12):
        angle = index*2*pi/12
        blade = mesh.points([
            (x+radius*r*cos(angle+a), y+radius*r*sin(angle+a), z+length*s)
            for r, a, s in ((.18, .04, .255), (.77, .18, .251), (.77, .30, .238), (.18, .23, .25))
        ])
        mesh.face(blade, "fan", True)
    hub = mesh.points([(x, y, z+length*.345)])[0]
    ring = mesh.points([(x+radius*.215*cos(a), y+radius*.215*sin(a), z+length*.215) for a in angles])
    for i, start in enumerate(ring):
        mesh.face((hub, start, ring[(i+1) % len(ring)]), "panel", True)


def propeller_cabin_details(mesh, aircraft):
    bush = aircraft.engines == "piston"
    for side in (-1, 1):
        for span, arcs in (
            ((.26, .38) if bush else (.322, .414), (.94, 1.534)),
            ((.124, .275) if bush else (.236, .342), (.109, .91)),
        ):
            cabin_panel(mesh, aircraft, side, span, arcs, "panel", 1.027)
            cabin_panel(mesh, aircraft, side, (span[0]+.007, span[1]-.007),
                        (arcs[0]+.041, arcs[1]-.041), "window", 1.040)
        for index in range(aircraft.windows):
            middle = .070-index*(.135 if bush else .078)
            width = .048 if bush else .018
            cabin_panel(mesh, aircraft, side, (middle-width, middle+width), (.10, .53), "panel", 1.022)
            cabin_panel(mesh, aircraft, side, (middle-width+.005, middle+width-.005), (.14, .49), "window", 1.035)
        if bush:
            entry_door(mesh, aircraft, side, -.125, .134, -.42, .62)
        else:
            entry_door(mesh, aircraft, side, .13, .205)
    if not bush:
        entry_door(mesh, aircraft, -1, -.238, -.043, -.52, .64)
        entry_door(mesh, aircraft, -1, -.043, .089, -.52, .64)


def bearing(mesh, center, section, paints):
    """Build a cowl, spinner or hub around the longitudinal propeller axis."""
    x, y, z = center
    angles = [2*pi*i/24 for i in range(24)]
    rings = [mesh.points([(x+r*cos(a), y+r*sin(a), z+advance) for a in angles])
             for advance, r in section]
    mesh.face(rings[0][::-1], paints[0])
    for (rear, front), paint in zip(zip(rings, rings[1:]), paints):
        for index in range(24):
            next_index = (index+1) % 24
            mesh.face((rear[index], rear[next_index], front[next_index], front[index]), paint, True)
    mesh.face(rings[-1], paints[-1])


def propeller_locations(aircraft):
    if aircraft.engines == "piston":
        return [(0, -.10, aircraft.length*.503, .94, 2)]
    if aircraft.engines == "radial":
        return [(side*aircraft.span*.153, -.28, aircraft.length*.208, 1.34, 3) for side in (-1, 1)]
    return []


def propeller_mesh(radius, blades):
    mesh = Mesh()
    bearing(mesh, (0, 0, 0), [(-.11, .17), (0, .20), (.13, .14), (.23, .034)],
            ("panel", "chrome", "wing"))
    for index in range(blades):
        a = pi/6+index*2*pi/blades
        def outline(start, end, depth):
            return [(radius*r*cos(a)-width*sin(a), radius*r*sin(a)+width*cos(a), depth)
                    for r, width in ((start, -.035), (end, -.055), (end, .021), (start, .094))]
        mesh.solid(outline(.16, .89, -.025), outline(.16, .89, .024),
                   ("intake", "fan", "panel"))
        mesh.solid(outline(.89, 1, -.021), outline(.89, 1, .020),
                   ("white", "white", "chrome"))
    return mesh


def spar(mesh, start, end, width):
    def corners(point):
        x, y, z = point
        return [(x, y-width*.45, z-width*.50), (x, y-width*.45, z+width*.70),
                (x, y+width*.45, z+width*.70), (x, y+width*.45, z-width*.50)]
    mesh.solid(corners(start), corners(end), ("chrome", "chrome", "wing"))


def propeller_airframe(mesh, aircraft):
    l, span, r = aircraft.length, aircraft.span/2, aircraft.radius
    bush = aircraft.engines == "piston"
    lifting_surface(mesh, [
        (.31*r, 0, -.286*l, .235*l, .115),
        (aircraft.height*.57, 0, -.362*l, .168*l, .075),
        (aircraft.height, 0, -.42*l, .090*l, .038),
    ], vertical=True, tip="stripe")

    for side in (-1, 1):
        wing_y = r*.95 if bush else -r*.40
        lifting_surface(mesh, [
            (.44*r, wing_y, .145*l, .294*l, r*.25),
            (.29*span, wing_y+.035, .142*l, .283*l, r*.23),
            (.69*span, wing_y+.18, .13*l, .220*l, r*.144),
            (.963*span, wing_y+.32, .088*l, .132*l, r*.069),
            (span, wing_y+.35, .068*l, .088*l, r*.040),
        ], side=side, tip="red" if side == -1 else "green", controls=False)
        lifting_surface(mesh, [
            (.035, r*.36, -.352*l, .175*l, .090),
            (.20*span, r*.40, -.371*l, .134*l, .061),
            (.29*span, r*.45, -.418*l, .080*l, .033),
        ], side=side)
        if bush:
            spar(mesh, (side*r*.79, -r*.47, .052*l),
                 (side*span*.50, wing_y+.10, .043*l), .105)

    if not bush:
        for x, y, z, _, _ in propeller_locations(aircraft):
            bearing(mesh, (x, y, z), [
                (-.162*l, .12), (-.125*l, .49), (-.061*l, .63),
                (-.026*l, .64), (-.010*l, .56), (0, .43),
            ], ("belly", "hull", "hull", "chrome", "panel"))


def gear_layout(aircraft):
    length, radius = aircraft.length, aircraft.radius
    nose_x, main_x = 0, radius*1.5
    nose_z, main_z = length*.30, -length*.10
    nose_radius, main_radius = .23, .29
    if aircraft.engines == "piston":
        main_x, main_z, main_radius = radius*1.74, -length*.042, .31
    elif aircraft.engines == "radial":
        main_x, main_z, main_radius = aircraft.span*.153, length*.015, .37
    return (
        ("misc_a", "wheel_rf_dummy", nose_x, nose_z, nose_radius),
        ("gear_l", "wheel_lb_dummy", -main_x, main_z, main_radius),
        ("gear_r", "wheel_rb_dummy", main_x, main_z, main_radius),
    )


def wheel_unit(jet, x, z, radius):
    mesh = Mesh()
    y = radius-jet.clearance
    fin(mesh, x, [(y, z-.04), (-jet.radius*.25, z-.07),
                  (-jet.radius*.25, z+.082), (y, z+.045)], .105, ("chrome", "chrome", "fan"))
    dual = jet.engines == "wing" or (x != 0 and jet.tail == "high")
    for center in (x-.10, x+.10) if dual else (x,):
        width = .178 if dual else .222
        angles = [2*pi*i/20 for i in range(20)]
        rings = [mesh.points([(center+width*dx, y+radius*r*cos(a), z+radius*r*sin(a)) for a in angles])
                 for dx, r in ((-.5, .72), (-.39, .94), (-.25, 1), (.25, 1), (.39, .94), (.5, .72))]
        for left, right in zip(rings, rings[1:]):
            for i in range(len(angles)):
                j = (i+1) % len(angles)
                mesh.face((left[i], left[j], right[j], right[i]), "tire", True)
        mesh.face(rings[0][::-1], "panel")
        mesh.face(rings[-1], "panel")
        outline = [(y+radius*.48*cos(a), z+radius*.48*sin(a)) for a in angles]
        fin(mesh, center, outline, width+.015, ("chrome", "chrome", "fan"))
    return mesh, (x, y, z)

def build_atlas(colors, destination):
    from PIL import Image, ImageDraw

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
    if jet.has_propellers:
        propeller_airframe(mesh, jet)
    else:
        body_attachments(mesh, jet)
    return mesh
