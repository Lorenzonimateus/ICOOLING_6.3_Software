"""Minimal reader of STEP AP214 files (ISO 10303-21) for the cooling channels.

Only what is needed to find the water channel faces of a mould assembly:
entity table, argument parsing, product structure with placements, solid
bodies, face colours and the analytic surfaces of the faces.

The file is read once into memory (entity id -> (type, argument text)).
"""

import math
import re

import numpy as np

ENTITY = re.compile(r"#(\d+)\s*=\s*([A-Z0-9_]*)\s*(\(.*\))\s*;\s*$", re.S)

# DRAUGHTING_PRE_DEFINED_COLOUR names (ISO 10303-46).
PREDEFINED = {"black": (0, 0, 0), "red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255),
              "yellow": (255, 255, 0), "magenta": (255, 0, 255), "cyan": (0, 255, 255),
              "white": (255, 255, 255)}


def read_entities(path):
    """Return {id: (type, text)}. Complex entities have type '' and their whole text."""
    entities = {}
    with open(path, "r", encoding="latin-1") as handle:
        data_started = False
        buffer = []
        for line in handle:
            if not data_started:
                if line.startswith("DATA;"):
                    data_started = True
                continue
            if line.startswith("ENDSEC;"):
                break
            buffer.append(line.rstrip("\r\n"))
            stripped = line.rstrip()
            if stripped.endswith(";") and not _inside_string("".join(buffer)):
                text = "".join(buffer)
                buffer = []
                match = ENTITY.match(text)
                if match:
                    entities[int(match.group(1))] = (match.group(2), match.group(3))
    return entities


def _inside_string(text):
    return text.count("'") % 2 == 1


def parse_args(text):
    """Parse '(a,b,(c,d),#1,'s',.T.)' into nested Python lists.

    References become ints wrapped in Ref, strings stay str, numbers float,
    enumerations stay '.X.' strings, '$' and '*' become None.
    """
    pos = 0
    n = len(text)

    def value():
        nonlocal pos
        while text[pos] in " \t":
            pos += 1
        c = text[pos]
        if c == "(":
            pos += 1
            items = []
            while True:
                while text[pos] in " \t":
                    pos += 1
                if text[pos] == ")":
                    pos += 1
                    return items
                items.append(value())
                while text[pos] in " \t":
                    pos += 1
                if text[pos] == ",":
                    pos += 1
        if c == "'":
            end = pos + 1
            while True:
                end = text.index("'", end)
                if end + 1 < n and text[end + 1] == "'":
                    end += 2
                    continue
                break
            s = text[pos + 1:end]
            pos = end + 1
            return s
        if c == "#":
            m = re.compile(r"#(\d+)").match(text, pos)
            pos = m.end()
            return Ref(int(m.group(1)))
        if c in "$*":
            pos += 1
            return None
        if c == ".":
            end = text.index(".", pos + 1)
            s = text[pos:end + 1]
            pos = end + 1
            return s
        m = re.compile(r"[A-Z_][A-Z0-9_]*").match(text, pos)
        if m and m.end() < n and text[m.end()] == "(":
            # typed value such as LENGTH_MEASURE(1.)
            pos = m.end()
            return (m.group(0), value())
        m = re.compile(r"[-+0-9.Ee]+").match(text, pos)
        pos = m.end()
        return float(m.group(0))

    return value()


class Ref(int):
    pass


class Step:
    def __init__(self, path):
        self.entities = read_entities(path)
        self.by_type = {}
        for key, (kind, _) in self.entities.items():
            self.by_type.setdefault(kind, []).append(key)
        self._cache = {}

    def args(self, key):
        if key not in self._cache:
            self._cache[key] = parse_args(self.entities[key][1])
        return self._cache[key]

    def kind(self, key):
        return self.entities[key][0]

    def complex_parts(self, key):
        """For a complex entity, {type: args}."""
        text = self.entities[key][1].strip()[1:-1]
        parts = {}
        for m in re.finditer(r"([A-Z_][A-Z0-9_]*)\s*(\((?:[^()]|\([^()]*\))*\))", text):
            parts[m.group(1)] = parse_args(m.group(2))
        return parts

    # Geometry -------------------------------------------------------------
    def point(self, key):
        return np.array(self.args(key)[1], float)

    def direction(self, key):
        v = np.array(self.args(key)[1], float)
        return v / np.linalg.norm(v)

    def placement(self, key):
        """AXIS2_PLACEMENT_3D -> 4x4 matrix from local to the placement's parent frame."""
        _, loc, axis, ref = self.args(key)
        origin = self.point(loc)
        z = self.direction(axis) if axis is not None else np.array([0.0, 0, 1])
        x = self.direction(ref) if ref is not None else np.array([1.0, 0, 0])
        x = x - z * np.dot(x, z)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        m = np.eye(4)
        m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, origin
        return m

    # Products ------------------------------------------------------------
    def products(self):
        """{product name: PRODUCT_DEFINITION id}."""
        product_of_pdf = {}
        for k in self.by_type.get("PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE", []) + \
                self.by_type.get("PRODUCT_DEFINITION_FORMATION", []):
            product_of_pdf[k] = self.args(k)[2]
        out = {}
        for k in self.by_type.get("PRODUCT_DEFINITION", []):
            pdf = self.args(k)[2]
            name = self.args(product_of_pdf[pdf])[0]
            out[name] = k
        return out

    def shape_rep_of_pd(self):
        """{PRODUCT_DEFINITION id: shape representation id}."""
        pds_of = {}
        for k in self.by_type.get("PRODUCT_DEFINITION_SHAPE", []):
            pds_of[k] = self.args(k)[2]
        out = {}
        for k in self.by_type.get("SHAPE_DEFINITION_REPRESENTATION", []):
            pds, rep = self.args(k)
            target = pds_of.get(pds)
            if target is not None and self.kind(target) == "PRODUCT_DEFINITION":
                out[target] = rep
        return out

    def assembly_links(self):
        """List of (parent pd, child pd, 4x4 child->parent transform)."""
        nauo_of_pds = {}
        for k in self.by_type.get("PRODUCT_DEFINITION_SHAPE", []):
            target = self.args(k)[2]
            if self.kind(target) == "NEXT_ASSEMBLY_USAGE_OCCURRENCE":
                nauo_of_pds[k] = target
        links = []
        for k in self.by_type.get("CONTEXT_DEPENDENT_SHAPE_REPRESENTATION", []):
            rel, pds = self.args(k)
            nauo = nauo_of_pds[pds]
            parent_pd, child_pd = self.args(nauo)[3], self.args(nauo)[4]
            parts = self.complex_parts(rel)
            idt = parts["REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION"][0]
            _, _, item1, item2 = self.args(idt)
            # item1 belongs to the child representation, item2 to the parent's.
            m = self.placement(item2) @ np.linalg.inv(self.placement(item1))
            links.append((parent_pd, child_pd, m))
        return links

    def instances(self, pd, root_pd=None):
        """All 4x4 transforms from pd to the root of the assembly."""
        parents = {}
        for parent, child, m in self.assembly_links():
            parents.setdefault(child, []).append((parent, m))
        out = []

        def climb(node, acc):
            if node == root_pd or node not in parents:
                out.append(acc)
                return
            for parent, m in parents[node]:
                climb(parent, m @ acc)

        climb(pd, np.eye(4))
        return out

    def breps(self, rep):
        """MANIFOLD_SOLID_BREP ids under a shape representation (one level of relationships)."""
        reps = {rep}
        for k in self.by_type.get("SHAPE_REPRESENTATION_RELATIONSHIP", []):
            a = self.args(k)
            if a[2] == rep or a[3] == rep:
                reps.update((a[2], a[3]))
        out = []
        for r in reps:
            for item in self.args(r)[1]:
                if self.kind(item) in ("MANIFOLD_SOLID_BREP", "BREP_WITH_VOIDS"):
                    out.append(item)
        return out

    def brep_faces(self, brep):
        shell = self.args(brep)[1]
        return list(self.args(shell)[1])

    # Colours ------------------------------------------------------------------
    def colours(self, predefined=False):
        """{styled item id: (r, g, b) in 0..255}, for faces and bodies.

        With predefined=False a colour given by name counts as no colour, so
        the face takes its body's colour (some STEP drilling solids name
        some faces' colours while the body carries the water colour).
        """
        colour_of_style = {}
        out = {}
        for k in self.by_type.get("STYLED_ITEM", []) + self.by_type.get("OVER_RIDING_STYLED_ITEM", []):
            a = self.args(k)
            styles, item = a[1], a[2]
            for psa in styles:
                rgb = colour_of_style.get(psa)
                if rgb is None:
                    rgb = self._style_colour(psa, predefined)
                    colour_of_style[psa] = rgb
                if rgb is not None:
                    out[item] = rgb
                    break
        return out

    def _style_colour(self, psa, predefined=False):
        try:
            for usage in self.args(psa)[0]:
                if self.kind(usage) != "SURFACE_STYLE_USAGE":
                    continue
                side = self.args(usage)[1]
                for fill in self.args(side)[1]:
                    if self.kind(fill) != "SURFACE_STYLE_FILL_AREA":
                        continue
                    fas = self.args(fill)[0]
                    for fasc in self.args(fas)[1]:
                        colour = self.args(fasc)[1]
                        if self.kind(colour) == "COLOUR_RGB":
                            _, r, g, b = self.args(colour)
                            return tuple(int(round(v * 255)) for v in (r, g, b))
                        # NX writes some colours by name, among them 'green',
                        # the cavity engraving colour (0, 255, 0).
                        if predefined and self.kind(colour) == "DRAUGHTING_PRE_DEFINED_COLOUR":
                            return PREDEFINED.get(self.args(colour)[0])
        except (KeyError, IndexError, TypeError):
            return None
        return None

    # Faces ----------------------------------------------------------------
    def face_points(self, face):
        """Vertex points of a face's bounds, plus sample points of circles."""
        pts = []
        for bound in self.args(face)[1]:
            loop = self.args(bound)[1]
            if self.kind(loop) == "VERTEX_LOOP":
                pts.append(self.point(self.args(self.args(loop)[1])[1]))
                continue
            for oe in self.args(loop)[1]:
                edge = self.args(oe)[3]
                ea = self.args(edge)
                for v in (ea[1], ea[2]):
                    pts.append(self.point(self.args(v)[1]))
                curve = ea[3]
                if self.kind(curve) == "CIRCLE":
                    m = self.placement(self.args(curve)[1])
                    r = self.args(curve)[2]
                    for t in np.linspace(0, 2 * math.pi, 8, endpoint=False):
                        pts.append((m @ np.array([r * math.cos(t), r * math.sin(t), 0, 1]))[:3])
        return np.array(pts)

    def face_surface(self, face):
        a = self.args(face)
        surf = a[2]
        kind = self.kind(surf)
        sa = self.args(surf)
        if kind == "CYLINDRICAL_SURFACE":
            return {"type": "cylinder", "frame": self.placement(sa[1]), "radius": sa[2]}
        if kind == "CONICAL_SURFACE":
            return {"type": "cone", "frame": self.placement(sa[1]), "radius": sa[2], "angle": sa[3]}
        if kind == "SPHERICAL_SURFACE":
            return {"type": "sphere", "frame": self.placement(sa[1]), "radius": sa[2]}
        if kind == "TOROIDAL_SURFACE":
            return {"type": "torus", "frame": self.placement(sa[1]), "radius": sa[2], "minor": sa[3]}
        if kind == "PLANE":
            return {"type": "plane", "frame": self.placement(sa[1])}
        return {"type": kind.lower()}
