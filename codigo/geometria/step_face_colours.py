"""Exact colours of the thermal faces of a STEP mould, keyed by their vertices.

SpaceClaim 2025 R2 reads the STEP face colours as pale tones (each channel
squeezed into 143..175), and several of them then look alike (cavity
engraving green and threaded holes, one water blue and the parting clearance
cyan). The exact colour is only in the STEP. This tool lists every face whose
colour (own, or its body's) is one the software looks for (water, core or cavity
engraving), with a key made of its vertices in global mm, so that
codigo/geometria/sc_apply_face_colours.py can give the same faces the exact colour in
SpaceClaim.

Key: the face's distinct vertex points (edge ends, no circle samples),
rounded to 0.01 mm and sorted, written as text.

Usage:
    python codigo/geometria/step_face_colours.py <mould.stp> <out.json>
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step_reader  # noqa: E402

WATER = [(114, 255, 205), (249, 215, 231), (153, 255, 102), (215, 129, 103), (255, 102, 0),
         (148, 87, 34), (204, 153, 255), (255, 102, 153), (153, 204, 204),
         (0, 0, 200)]  # last: iCOOLING inlet marking (codigo/geometria/cad_circuits.py)
CORE, CAVITY = (0, 153, 255), (0, 255, 0)
THERMAL = set(WATER) | {CORE, CAVITY}


def vertex_points(s, face):
    pts = []
    for bound in s.args(face)[1]:
        loop = s.args(bound)[1]
        if s.kind(loop) == "VERTEX_LOOP":
            pts.append(s.point(s.args(s.args(loop)[1])[1]))
            continue
        for oe in s.args(loop)[1]:
            edge = s.args(s.args(oe)[3])
            for v in (edge[1], edge[2]):
                pts.append(s.point(s.args(v)[1]))
    return np.array(pts)


def face_key(points):
    unique = sorted({tuple(round(float(c), 2) for c in p) for p in points})
    return ";".join("{:.2f},{:.2f},{:.2f}".format(*p) for p in unique)


def main(step_path, out_path):
    started = time.time()
    s = step_reader.Step(step_path)
    products = s.products()
    reps = s.shape_rep_of_pd()
    colours = s.colours(predefined=True)
    root = next(pd for name, pd in products.items() if name.endswith("_Mold"))
    faces = {}
    count = {"water": 0, "core": 0, "cavity": 0}
    clashes = 0
    for name, pd in sorted(products.items()):
        if pd not in reps:
            continue
        transforms = s.instances(pd, root)
        for brep in s.breps(reps[pd]):
            body_rgb = colours.get(brep)
            for face in s.brep_faces(brep):
                rgb = colours.get(face, body_rgb)
                if rgb not in THERMAL:
                    continue
                local = vertex_points(s, face)
                if len(local) == 0:
                    continue
                for m in transforms:
                    pts = (m[:3, :3] @ local.T).T + m[:3, 3]
                    key = face_key(pts)
                    if key in faces and tuple(faces[key]["rgb"]) != rgb:
                        clashes += 1
                    faces[key] = {"rgb": list(rgb), "product": name}
                    count["water" if rgb in WATER else "core" if rgb == CORE else "cavity"] += 1
    out = {"step": str(step_path), "faces": faces, "count": count, "clashes": clashes,
           "seconds": round(time.time() - started, 1)}
    Path(out_path).write_text(json.dumps(out), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "faces"}, indent=1))
    by_product = {}
    for v in faces.values():
        by_product[v["product"]] = by_product.get(v["product"], 0) + 1
    for name, n in sorted(by_product.items(), key=lambda x: -x[1])[:25]:
        print("  {:45s} {}".format(name, n))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
