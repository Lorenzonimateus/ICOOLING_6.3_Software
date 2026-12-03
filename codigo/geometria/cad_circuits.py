"""Cooling circuit drawings (IGES) from the mould CAD itself.

The thermal window reads the circuits from two IGES drawings (core and cavity):
centrelines, a blue circle at each inlet and a black circle at each baffle tip.
When a mould comes without them, this module draws them from the CAD:

1. SpaceClaim headless (codigo/geometria/sc_channel_faces.py) lists the channel
   walls: cylindrical faces in the water colours, body by body.
2. Coaxial faces of the same radius are merged into drillings, and a graph is
   built from the points where drilling axes cross (codigo/geometria/step_circuits.py).
3. The terminals are the drilling ends that open on the outside of the plate.
   Each pair of terminals joined by drillings gives one circuit: the shortest
   path between them. Blind drillings that leave the path and reach more than
   BAFFLE_MIN_LENGTH beyond it are baffles; shorter ones (drill overshoots at
   the corners) are dropped.
4. The zone comes from the component names: plate 100 is the cavity,
   plate 200 the core.

The inlet of each circuit is never guessed: the CAD marks it. The wall of the
inlet drilling next to the inlet opening is painted RGB (0, 0, 200); when the
drilling runs straight to the outlet, its face is split first (for example
15 mm from the opening), so that only the inlet end is marked.
Without that marking, or with both ends marked, the drawing stops and names the
openings of the circuit at fault.

Usage:
    python codigo/geometria/cad_circuits.py <mould.scdoc> <output folder> [prefix]
Output: <prefix>_core.igs, <prefix>_cavity.igs, <prefix>_circuits.json (each
circuit with its points, inlet, outlet, baffles and the cylinders of its water,
used by PyFluent with water) and channel_faces.json (the SpaceClaim list).
"""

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
import sc_run  # noqa: E402
import step_circuits  # noqa: E402
from iges_writer import write_iges  # noqa: E402

TERMINAL_TOL_MM = 1.0       # a drilling end this close to the plate's outer box opens outside
BAFFLE_MIN_LENGTH = step_circuits.BAFFLE_MIN_LENGTH
ZONES = (("cavity", re.compile(r"(^|_)100($|_|[a-z])|cavity|cavidade", re.I)),
         ("core", re.compile(r"(^|_)200($|_|[a-z])|core|macho", re.I)))


def zone_of(name):
    for zone, pattern in ZONES:
        if pattern.search(name):
            return zone
    return None


def drillings(cylinders):
    faces = [{"origin": np.asarray(c["origin"], float), "axis": np.asarray(c["axis"], float),
              "radius": float(c["radius"]), "points": np.asarray(c["points"], float),
              "inlet": bool(c.get("inlet"))} for c in cylinders]
    drills = step_circuits.merge_drillings(faces)
    for d in drills:
        d["kind"] = "channel"   # radii are not classed here: every water drilling carries water
    return drills


def opens_outside(p, box):
    lo, hi = np.asarray(box[0], float), np.asarray(box[1], float)
    return bool(np.any(np.abs(p - lo) < TERMINAL_TOL_MM) or np.any(np.abs(p - hi) < TERMINAL_TOL_MM))


def terminals(net, box):
    found = []
    for i, d in enumerate(net.drills):
        for t_end in (d["t0"], d["t1"]):
            if opens_outside(step_circuits.at(d, t_end), box):
                t, k = min(net.stations[i].items(), key=lambda s: abs(s[0] - t_end))
                found.append(k)
    return list(dict.fromkeys(found))


def circuits_of_body(cylinders, box):
    drills = drillings(cylinders)
    net = step_circuits.Network(drills, [])
    ends = terminals(net, box)
    pairs = []
    for a, b in itertools.combinations(ends, 2):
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
        nodes, used = step_circuits.orient_by_inlet(net, nodes, used)
        on_path = set(nodes)
        for i, d in enumerate(drills):
            branch = i not in used and any(k in on_path for k in net.stations[i].values())
            d["kind"] = "baffle" if branch else "channel"
        circuit = step_circuits.make_circuit(net, nodes, used)
        # the water of the circuit: its drillings as drilled (corner overshoots
        # included) and its baffles from the channel axis to the tip
        circuit["water"] = [{"start": list(map(float, step_circuits.at(drills[i], drills[i]["t0"]))),
                             "end": list(map(float, step_circuits.at(drills[i], drills[i]["t1"]))),
                             "r": float(drills[i]["radius"])} for i in dict.fromkeys(used)]
        circuit["water"] += [{"start": list(map(float, b["base"])), "end": list(map(float, b["tip"])),
                              "r": b["d"] / 2} for b in circuit["baffles"]]
        circuits.append(circuit)
    info = {"drillings": len(drills), "terminals": len(ends), "unpaired_terminals": len(ends) - len(taken),
            "channel_length_mm": net.channel_length()}
    return circuits, info


def unit(a, b):
    v = np.asarray(b, float) - np.asarray(a, float)
    return tuple(v / np.linalg.norm(v))


def draw(faces, out_dir, prefix):
    """IGES drawings and report from the SpaceClaim list of channel faces."""
    report = []
    drawings = {"core": [], "cavity": []}
    for body in faces["bodies"]:
        if not body["cylinders"]:
            continue
        zone = zone_of(body["component"]) or zone_of(body["body"])
        base = {"component": body["component"], "body": body["body"], "zone": zone}
        if zone is None:
            report.append(dict(base, skipped="no zone: the component name has neither 100 nor 200"))
            continue
        try:
            circuits, info = circuits_of_body(body["cylinders"], body["box_mm"])
        except step_circuits.InletError as error:
            raise step_circuits.InletError("{} ({}): {}".format(body["component"], zone, error)) from None
        base.update(info)
        if not circuits:
            report.append(dict(base, circuit=None))
        for c in circuits:
            drawings[zone].append(c)
            pts = [tuple(map(float, p)) for p in c["points"]]
            report.append(dict(base, inlet=pts[0], outlet=pts[-1], points=pts, d_mm=c["d"],
                               length_mm=sum(math.dist(p, q) for p, q in zip(pts[:-1], pts[1:])),
                               baffles=[{"base": list(map(float, x["base"])), "tip": list(map(float, x["tip"])),
                                         "d_mm": x["d"]} for x in c["baffles"]],
                               water=c["water"]))
    files = {}
    for zone, circuits in drawings.items():
        lines, circles = [], []
        for c in sorted(circuits, key=lambda c: tuple(np.round(c["points"][0], 3))):
            pts = [tuple(map(float, p)) for p in c["points"]]
            lines += list(zip(pts[:-1], pts[1:]))
            circles.append((pts[0], unit(pts[0], pts[1]), c["d"], "Blue"))
            for baffle in c["baffles"]:
                bb, tip = tuple(map(float, baffle["base"])), tuple(map(float, baffle["tip"]))
                lines.append((bb, tip))
                circles.append((tip, unit(bb, tip), baffle["d"], "Black"))
        path = Path(out_dir) / "{}_{}.igs".format(prefix, zone)
        write_iges(str(path), lines, circles)
        files[zone] = path
    (Path(out_dir) / "{}_circuits.json".format(prefix)).write_text(json.dumps(report, indent=1), encoding="utf-8")
    return files, report


def main(cad, out_dir, prefix=None, timeout=900):
    cad, out_dir = Path(cad).resolve(), Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    prefix = prefix or cad.stem
    faces = sc_run.run(ROOT / "geometria" / "sc_channel_faces.py", cad, out_dir / "channel_faces.json",
                       float(timeout))
    if not faces or faces.get("error"):
        raise RuntimeError("SpaceClaim could not list the channel faces of {}: {}".format(
            cad, (faces or {}).get("error", "no output")))
    files, report = draw(faces, out_dir, prefix)
    counts = {zone: sum(1 for r in report if r.get("zone") == zone and r.get("points")) for zone in files}
    if not any(counts.values()):
        raise RuntimeError("No cooling circuit found in {} (water coloured cylindrical faces with "
                           "openings on the plate faces); see {}".format(cad, out_dir / (prefix + "_circuits.json")))
    return files, report


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    files, report = main(*sys.argv[1:4])
    for r in report:
        if r.get("points"):
            print("{zone} {component}: {n} points, d {d_mm:.1f} mm, {length_mm:.0f} mm, {b} baffle(s), "
                  "inlet {inlet}".format(n=len(r["points"]), b=len(r["baffles"]), **r))
        else:
            print(r)
    print({k: str(v) for k, v in files.items()})
