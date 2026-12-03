"""Cooling circuit centrelines from a mould STEP file, written as circuit IGES files.

For a mould received as a STEP assembly only, without the circuit IGES files
the thermal window needs, where each cooling circuit is a solid of its own
(product <mould>_Cooling_<plate>_C<nn>): the volume of all its drillings,
with the faces in the NX water colours. This script turns each of those
solids into the IGES drawing the thermal window expects:

1. Cylindrical faces with the same axis and radius are merged into
   drillings (axis, radius, extent along the axis).
2. Drillings are classed by radius (see RADIUS_*): water channels, connector
   bores (thread of the hose fitting) and others (plugs, counterbores),
   which are ignored.
3. A graph is built from the points where channel and connector axes cross.
   The terminals are the points where a connector bore meets a channel.
4. Each pair of terminals joined inside one solid gives one circuit: the
   shortest path between them. Drillings that leave the path and end blind
   are baffles when they are longer than BAFFLE_MIN_LENGTH beyond the path,
   and drill overshoots otherwise (dropped).
5. IGES per zone: the path as lines, a blue circle at the inlet (the first
   terminal), and for each baffle a line from the path to the tip with a
   black circle at the tip; the circle diameters are the drill diameters.

Cavity circuits are the solids of plate 100, core circuits those of plate 200.

Usage:
    python codigo/geometria/step_circuits.py <mould.stp> <output folder> [prefix]
Output: <prefix>_core.igs, <prefix>_cavity.igs and <prefix>_circuits.json.
"""

import heapq
import itertools
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pyansys"))
import common  # noqa: E402
common.add_paths()
ROOT = common.CODE  # the code folder (codigo)
import step_reader  # noqa: E402
from iges_writer import write_iges  # noqa: E402

WATER = {(114, 255, 205), (249, 215, 231), (153, 255, 102), (215, 129, 103), (255, 102, 0),
         (148, 87, 34), (204, 153, 255), (255, 102, 153), (153, 204, 204),
         (0, 0, 200)}  # last: iCOOLING inlet marking (codigo/geometria/cad_circuits.py)
# Radii (mm) as drilled in this tool shop's standard: channels 3.0 to 6.0 and
# the 19 mm baffle holes; the
# fitting thread bore is 6.025, always followed by a larger counterbore.
RADIUS_CONNECTOR = (6.02, 6.03)
RADIUS_CHANNEL = (2.5, 6.01)
RADIUS_BAFFLE = (9.49, 9.51)
BAFFLE_MIN_LENGTH = 15.0  # mm beyond the channel axis
INLET = (0, 0, 200)   # iCOOLING inlet marking: walls of each circuit's inlet drilling
PATTERN = re.compile(r"_Cooling_(100|200)_C(\d+)")
ZONE = {"100": "cavity", "200": "core"}


def canonical(axis):
    """Unit axis with a fixed sign (largest component positive)."""
    axis = np.asarray(axis, float)
    axis = axis / np.linalg.norm(axis)
    return -axis if axis[np.argmax(np.abs(axis))] < 0 else axis


def read_solids(step_path):
    """({(zone, number): [solid, ...]}, fittings).

    Each solid is a list of cylinder faces in global mm; fittings are the
    instances of standard parts with a role in the circuits (fitting_kind).
    """
    s = step_reader.Step(step_path)
    products = s.products()
    reps = s.shape_rep_of_pd()
    colours = s.colours()
    root = next(pd for name, pd in products.items() if name.endswith("_Mold"))
    fittings = []
    for name, pd in products.items():
        kind = fitting_kind(name)
        if kind:
            for transform in s.instances(pd, root):
                fittings.append({"name": name, "kind": kind, "origin": transform[:3, 3].copy()})
    out = {}
    for name, pd in sorted(products.items()):
        m = PATTERN.search(name)
        if not m or pd not in reps:
            continue
        key = (ZONE[m.group(1)], int(m.group(2)))
        for transform in s.instances(pd, root):
            for brep in s.breps(reps[pd]):
                body_rgb = colours.get(brep)
                cylinders = []
                for face in s.brep_faces(brep):
                    if colours.get(face, body_rgb) not in WATER:
                        continue
                    surf = s.face_surface(face)
                    if surf["type"] != "cylinder":
                        continue
                    frame = transform @ surf["frame"]
                    pts = s.face_points(face)
                    pts = (transform[:3, :3] @ pts.T).T + transform[:3, 3]
                    cylinders.append({"origin": frame[:3, 3], "axis": frame[:3, 2],
                                      "radius": float(surf["radius"]), "points": pts,
                                      "inlet": colours.get(face, body_rgb) == INLET})
                out.setdefault(key, []).append({"product": name, "cylinders": cylinders})
    return out, fittings


def fitting_kind(name):
    """Role of a standard part, from its catalogue number in the product name."""
    if re.search(r"_17(20|27|30)_", name):
        return "hose"      # hose connectors (straight, 90 and 45 degrees)
    if re.search(r"_14(00|01|02|03)_|_173[56]_|_1728_", name):
        return "plug"      # BSP plugs 1/8 to 3/4, channel blockers D12 / D08, caps
    if re.search(r"_1787_", name):
        return "baffle"    # baffle plug with blade
    return None


def merge_drillings(cylinders):
    """Coaxial faces of the same radius -> drillings {point, axis, radius, t0, t1}."""
    drills = []
    for c in cylinders:
        axis = canonical(c["axis"])
        base = c["origin"] - np.dot(c["origin"], axis) * axis  # closest point to the origin
        t = (c["points"] - base) @ axis
        for d in drills:
            if (abs(d["radius"] - c["radius"]) < 1e-3 and abs(np.dot(d["axis"], axis)) > 0.99999
                    and np.linalg.norm(d["point"] - base) < 0.05):
                d["t0"], d["t1"] = min(d["t0"], t.min()), max(d["t1"], t.max())
                if c.get("inlet"):
                    d["inlet_spans"].append((float(t.min()), float(t.max())))
                break
        else:
            drills.append({"point": base, "axis": axis, "radius": c["radius"],
                           "inlet_spans": [(float(t.min()), float(t.max()))] if c.get("inlet") else [],
                           "t0": float(t.min()), "t1": float(t.max())})
    for d in drills:
        r = d["radius"]
        d["kind"] = ("connector" if RADIUS_CONNECTOR[0] <= r <= RADIUS_CONNECTOR[1] else
                     "channel" if RADIUS_CHANNEL[0] <= r <= RADIUS_CHANNEL[1] else
                     "baffle" if RADIUS_BAFFLE[0] <= r <= RADIUS_BAFFLE[1] else "other")
    return drills


def at(d, t):
    return d["point"] + t * d["axis"]


def on_axis(d, p, tol=1.5, reach=2.0):
    """Parameter of p on the axis of d when p lies on it (within reach of its ends)."""
    w = np.asarray(p, float) - d["point"]
    t = float(w @ d["axis"])
    if np.linalg.norm(w - t * d["axis"]) > tol:
        return None
    return t if d["t0"] - reach <= t <= d["t1"] + reach else None


def crossing(a, b):
    """Parameters (ta, tb) where the axes of a and b meet, or None."""
    w = a["point"] - b["point"]
    u, v = a["axis"], b["axis"]
    uv = np.dot(u, v)
    denom = 1 - uv * uv
    if denom < 1e-10:
        # Parallel axes: only a coaxial continuation (e.g. 11.9 then 12 mm) counts.
        if np.linalg.norm(np.cross(w, u)) > 0.1:
            return None
        lo, hi = sorted(((b["t0"] - np.dot(w, u)) * np.sign(uv), (b["t1"] - np.dot(w, u)) * np.sign(uv)))
        if lo > a["t1"] + 1.0 or hi < a["t0"] - 1.0:
            return None
        ta = a["t1"] if lo > a["t0"] else a["t0"]
        return float(ta), float(np.dot(at(a, ta) - b["point"], v))
    ta = (uv * np.dot(w, v) - np.dot(w, u)) / denom
    tb = (np.dot(w, v) - uv * np.dot(w, u)) / denom
    # The drillings are joined when their volumes overlap, even with axes
    # that do not meet (a channel may pass 8.6 mm from the axis of a
    # 19 mm baffle hole).
    if np.linalg.norm(at(a, ta) - at(b, tb)) > 0.9 * (a["radius"] + b["radius"]):
        return None
    if not (a["t0"] - 1.5 * b["radius"] <= ta <= a["t1"] + 1.5 * b["radius"]
            and b["t0"] - 1.5 * a["radius"] <= tb <= b["t1"] + 1.5 * a["radius"]):
        return None
    return float(ta), float(tb)


class Network:
    """Water network of one solid: channel drillings cut by the plugs."""

    def __init__(self, drills, fittings):
        self.drills = drills
        self.nodes = []
        # Thread bores carry water up to the plug screwed into them.
        flow = [i for i, d in enumerate(drills) if d["kind"] in ("channel", "baffle", "connector")]
        self.stations = {i: {} for i in flow}   # drilling -> {t: node}
        self.blocks = {i: [] for i in flow}     # drilling -> [t of plugs]
        self.terminals = []                     # (node, fitting name)
        self.baffle_plug = {}                   # baffle drilling -> t of its plug
        # A baffle hole holds water up to the head of its baffle plug:
        # some channels may enter it through the plug's threaded part.
        for f in fittings:
            if f["kind"] != "baffle":
                continue
            for i in flow:
                d = drills[i]
                if d["kind"] == "baffle":
                    t = on_axis(d, f["origin"], reach=60.0)
                    if t is not None:
                        self.baffle_plug[i] = t
                        d["t0"], d["t1"] = min(d["t0"], t), max(d["t1"], t)
        for i, j in itertools.combinations(flow, 2):
            hit = crossing(drills[i], drills[j])
            if hit:
                k = self.node_at(0.5 * (at(drills[i], hit[0]) + at(drills[j], hit[1])))
                self.stations[i][hit[0]] = k
                self.stations[j][hit[1]] = k
        for f in fittings:
            for i in flow:
                d = drills[i]
                if f["kind"] == "plug":
                    t = on_axis(d, f["origin"])
                    if t is not None:
                        self.blocks[i].append(t)
                elif f["kind"] == "hose" and d["kind"] == "channel":
                    # The connector sits in a 3/8 bore in line with the channel.
                    t = on_axis(d, f["origin"], reach=60.0)
                    if t is not None:
                        t = min(max(t, d["t0"]), d["t1"])
                        k = self.node_at(at(d, t))
                        self.stations[i][t] = k
                        self.terminals.append((k, f["name"]))
        for i in flow:
            d = drills[i]
            for t in (d["t0"], d["t1"]):
                if all(abs(t - s) > 0.5 for s in self.stations[i]):
                    self.stations[i][t] = self.node_at(at(d, t))
        self.terminals = list(dict.fromkeys(self.terminals))
        self.edges = {}
        for i in flow:
            # Baffle holes are part of the network too: they may join
            # channels drilled at two levels.
            order = sorted(self.stations[i].items())
            for (ta, ka), (tb, kb) in zip(order[:-1], order[1:]):
                if ka == kb or any(ta + 0.5 < t < tb - 0.5 for t in self.blocks[i]):
                    continue
                self.edges.setdefault(ka, []).append((kb, tb - ta, i))
                self.edges.setdefault(kb, []).append((ka, tb - ta, i))

    def node_at(self, p):
        for k, q in enumerate(self.nodes):
            if np.linalg.norm(q - p) < 0.5:
                return k
        self.nodes.append(p)
        return len(self.nodes) - 1

    def path(self, start, goal):
        best, back, queue = {start: 0.0}, {}, [(0.0, start)]
        while queue:
            dist, k = heapq.heappop(queue)
            if k == goal:
                break
            if dist > best.get(k, math.inf):
                continue
            for n, length, drill in self.edges.get(k, []):
                if dist + length < best.get(n, math.inf):
                    best[n] = dist + length
                    back[n] = (k, drill)
                    heapq.heappush(queue, (dist + length, n))
        if goal not in best:
            return None, None
        nodes, drills = [goal], []
        while nodes[-1] != start:
            k, drill = back[nodes[-1]]
            nodes.append(k)
            drills.append(drill)
        return nodes[::-1], drills[::-1]

    def channel_length(self):
        return sum(length for edges in self.edges.values() for _, length, _ in edges) / 2


class InletError(ValueError):
    """A circuit without (or with two) inlet markings in the CAD."""


def marked_end(net, node, drill):
    """True when a wall in the colour INLET reaches the opening at node."""
    d = net.drills[drill]
    t = float((net.nodes[node] - d["point"]) @ d["axis"])
    return any(lo - 1.0 <= t <= hi + 1.0 for lo, hi in d.get("inlet_spans", []))


def orient_by_inlet(net, nodes, used):
    """(nodes, used) running from the marked inlet. The CAD must mark exactly one
    end of the circuit: the walls of the inlet drilling next to the inlet opening
    (from the opening to a split of the face) in the colour INLET."""
    first, last = marked_end(net, nodes[0], used[0]), marked_end(net, nodes[-1], used[-1])
    if first == last:
        ends = ["({:.1f}, {:.1f}, {:.1f})".format(*net.nodes[k]) for k in (nodes[0], nodes[-1])]
        raise InletError("circuit with openings at {} and {}: {} inlet marked. Paint the walls of the "
                         "inlet drilling next to the inlet opening (split the face if the drilling runs to the outlet) in RGB {} "
                         "in the CAD.".format(
                             ends[0], ends[1], "both ends" if first else "no", INLET))
    return (nodes, used) if first else (nodes[::-1], used[::-1])


def circuits_of_solid(cylinders, fittings):
    drills = merge_drillings(cylinders)
    net = Network(drills, fittings)
    pairs = []
    for (a, name_a), (b, name_b) in itertools.combinations(net.terminals, 2):
        nodes, used = net.path(a, b)
        if nodes:
            length = sum(np.linalg.norm(net.nodes[p] - net.nodes[q]) for p, q in zip(nodes[:-1], nodes[1:]))
            pairs.append((length, a, b, nodes, used))
    pairs.sort(key=lambda x: x[0])
    taken, circuits = set(), []
    for length, a, b, nodes, used in pairs:
        if a in taken or b in taken:
            continue
        taken.update((a, b))
        circuits.append(make_circuit(net, *orient_by_inlet(net, nodes, used)))
    info = {"terminals": len(net.terminals), "unpaired_terminals": len(net.terminals) - len(taken),
            "channel_length_mm": net.channel_length(),
            "drillings": {k: sum(1 for d in drills if d["kind"] == k)
                          for k in ("channel", "connector", "baffle", "other")}}
    return circuits, info


def make_circuit(net, nodes, used):
    """Points at changes of drilling, inlet diameter, baffles along the path."""
    drills = net.drills
    on_path = set(nodes)
    baffles = []
    for i, d in enumerate(drills):
        if d["kind"] != "baffle" or i not in net.stations:
            continue
        joins = [t for t, k in net.stations[i].items() if k in on_path]
        if not joins:
            continue
        # Tip: the end away from the baffle plug (or the farther end).
        plug = net.baffle_plug.get(i)
        if plug is not None:
            t_tip = d["t1"] if abs(d["t1"] - plug) > abs(d["t0"] - plug) else d["t0"]
        else:
            t_tip = max((d["t0"], d["t1"]), key=lambda t: min(abs(t - j) for j in joins))
        t_base = min(joins, key=lambda t: abs(t - t_tip))
        if abs(t_tip - t_base) < BAFFLE_MIN_LENGTH:
            continue
        k_base = net.stations[i][t_base]
        baffles.append({"base": net.nodes[k_base], "tip": at(d, t_tip), "d": 2 * d["radius"],
                        "has_blade": plug is not None, "node": k_base})
    # The thermal model joins a baffle line to its circuit only at a vertex of the
    # circuit polyline, so every baffle base is a point of the path too.
    bases = {b["node"] for b in baffles}
    points = [net.nodes[nodes[0]]]
    diameters = [2 * drills[used[0]]["radius"]]
    for k in range(1, len(nodes) - 1):
        if used[k] != used[k - 1] or nodes[k] in bases:
            points.append(net.nodes[nodes[k]])
            diameters.append(2 * drills[used[k]]["radius"])
    points.append(net.nodes[nodes[-1]])
    return {"points": points, "d": diameters[0], "diameters": diameters, "baffles": baffles}


def unit(a, b):
    v = np.asarray(b, float) - np.asarray(a, float)
    return tuple(v / np.linalg.norm(v))


def main(step_path, out_dir, prefix=None):
    prefix = prefix or Path(step_path).stem
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    solids, fittings = read_solids(step_path)
    report = []
    drawings = {"core": ([], []), "cavity": ([], [])}
    for (zone, number), bodies in sorted(solids.items()):
        for b, body in enumerate(bodies):
            circuits, info = circuits_of_solid(body["cylinders"], fittings)
            base = {"zone": zone, "solid": "C{:02d}".format(number), "body": b, **info}
            if not circuits:
                report.append(dict(base, circuit=None))
            for c_index, c in enumerate(circuits):
                lines, circles = drawings[zone]
                pts = [tuple(map(float, p)) for p in c["points"]]
                lines += list(zip(pts[:-1], pts[1:]))
                circles.append((pts[0], unit(pts[0], pts[1]), c["d"], "Blue"))
                for baffle in c["baffles"]:
                    bb, tip = tuple(map(float, baffle["base"])), tuple(map(float, baffle["tip"]))
                    lines.append((bb, tip))
                    circles.append((tip, unit(bb, tip), baffle["d"], "Black"))
                length = sum(math.dist(p, q) for p, q in zip(pts[:-1], pts[1:]))
                report.append(dict(base, circuit=c_index, inlet=pts[0], outlet=pts[-1], points=pts,
                                   d_mm=c["d"], diameters_mm=c["diameters"], length_mm=length,
                                   baffles=[{"base": list(map(float, x["base"])),
                                             "tip": list(map(float, x["tip"])),
                                             "d_mm": x["d"], "has_blade": x["has_blade"]}
                                            for x in c["baffles"]]))
    files = {}
    for zone, (lines, circles) in drawings.items():
        path = out_dir / "{}_{}.igs".format(prefix, zone)
        write_iges(str(path), lines, circles)
        files[zone] = str(path)
    (out_dir / "{}_circuits.json".format(prefix)).write_text(json.dumps(report, indent=1), encoding="utf-8")
    return files, report


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    files, report = main(*sys.argv[1:4])
    for r in report:
        head = "{zone} {solid} body {body}: {terminals} connectors, channels {channel_length_mm:.0f} mm".format(**r)
        if r.get("circuit") is None:
            print(head + ", no circuit", r["drillings"])
        else:
            print(head + ", circuit {}: {} points, d {:.1f}, {:.0f} mm, {} baffle(s)".format(
                r["circuit"], len(r["points"]), r["d_mm"], r["length_mm"], len(r["baffles"])))
    print(files)
