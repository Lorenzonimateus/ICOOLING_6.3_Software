# encoding: utf-8
# SpaceClaim script (run with codigo/geometria/sc_run.py): gives the faces of the
# document ICOOLING_SC_DOC the exact thermal colours listed by
# codigo/geometria/step_face_colours.py (JSON file in ICOOLING_SC_COLOURS), matching the
# faces by their vertices. Saves <name>_colours.scdocx and copies it to
# <name>_colours.scdoc. Writes counts to ICOOLING_SC_OUT.
import json
import os
import traceback

out = {"error": "", "matched": 0, "faces": 0, "set": {}, "unmatched_keys": 0}


def face_key(face):
    pts = set()
    for edge in face.Edges:
        shape = edge.Shape
        for p in (shape.StartPoint, shape.EndPoint):
            pts.add((round(p.X * 1000.0, 2), round(p.Y * 1000.0, 2), round(p.Z * 1000.0, 2)))
    return ";".join("{:.2f},{:.2f},{:.2f}".format(*p) for p in sorted(pts))


try:
    table = json.load(open(os.environ["ICOOLING_SC_COLOURS"]))["faces"]
    doc = os.environ["ICOOLING_SC_DOC"]
    DocumentOpen.Execute(doc)
    by_colour = {}
    seen = set()
    for body in GetRootPart().GetAllBodies():
        for face in body.Faces:
            out["faces"] += 1
            key = face_key(face)
            hit = table.get(key)
            if hit is None:
                continue
            seen.add(key)
            by_colour.setdefault(tuple(hit["rgb"]), []).append(face)
    for rgb, faces in by_colour.items():
        ColorHelper.SetColor(Selection.Create(faces), SetColorOptions(),
                             Color.FromArgb(255, rgb[0], rgb[1], rgb[2]))
        out["set"]["{},{},{}".format(*rgb)] = len(faces)
        out["matched"] += len(faces)
    out["unmatched_keys"] = len(table) - len(seen)
    # check: read back one face of each colour
    out["read_back"] = {}
    for rgb, faces in by_colour.items():
        c = ColorHelper.GetColor(Selection.Create(faces[0]))
        out["read_back"]["{},{},{}".format(*rgb)] = "{},{},{}".format(int(c.R), int(c.G), int(c.B))
    base = os.path.splitext(doc)[0] + "_colours"
    DocumentSave.Execute(base + ".scdocx")
    import System
    System.IO.File.Copy(base + ".scdocx", base + ".scdoc", True)
    out["saved"] = base + ".scdoc"
except:
    out["error"] = traceback.format_exc()
with open(os.environ["ICOOLING_SC_OUT"], "w") as handle:
    json.dump(out, handle, indent=1)
