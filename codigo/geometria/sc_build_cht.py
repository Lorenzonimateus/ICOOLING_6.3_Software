# encoding: utf-8
# SpaceClaim script (run with codigo/geometria/sc_run.py): adds the water of each circuit
# as a fluid body to the cleaned mould of the run (with its named
# selections), for the PyFluent analysis with water.
#
# ICOOLING_SC_DOC: the cleaned mould (*_new.scdocx of a surface selection run).
# ICOOLING_SC_CHT: JSON written by codigo/solver/fluent_water_bodies.py with, per circuit, the
#   drilling cylinders as read from the CAD (start, end, r), and the inlet and
#   outlet points (mm).
# Saves <folder>/mould_water.scdocx (copied to .scdoc) next to the JSON file and
# writes the bodies, named selections and areas to ICOOLING_SC_OUT.
import json
import math
import os
import traceback

out = {"error": "", "fluid": [], "named_selections": {}}


def P(p):
    return Point.Create(MM(p[0]), MM(p[1]), MM(p[2]))


def radius_point(start, end, r):
    v = [end[i] - start[i] for i in range(3)]
    helper = [1.0, 0.0, 0.0] if abs(v[0]) < 0.9 * math.sqrt(sum(c * c for c in v)) else [0.0, 1.0, 0.0]
    w = [v[1] * helper[2] - v[2] * helper[1], v[2] * helper[0] - v[0] * helper[2],
         v[0] * helper[1] - v[1] * helper[0]]
    n = math.sqrt(sum(c * c for c in w))
    return [start[i] + r * w[i] / n for i in range(3)]


def cylinder(part, name, s, e, r):
    axis = [e[i] - s[i] for i in range(3)]
    length = math.sqrt(sum(c * c for c in axis))
    rp = radius_point(s, e, 1.0)
    dir_x = Direction.Create(rp[0] - s[0], rp[1] - s[1], rp[2] - s[2])
    dir_z = Direction.Create(axis[0], axis[1], axis[2])
    dir_y = Direction.Cross(dir_z, dir_x)
    plane = Plane.Create(Frame.Create(P(s), dir_x, dir_y))
    shape = Body.ExtrudeProfile(CircleProfile(plane, MM(r), PointUV.Create(0, 0)), MM(length))
    return DesignBody.Create(part, name, shape)


def name_faces(faces, name):
    if not faces:
        return
    NamedSelection.Create(Selection.Create(faces), Selection.Empty())
    NamedSelection.Rename("Group1", name)
    out["named_selections"][name] = round(sum(f.Area for f in faces) * 1e6, 3)


try:
    DocumentOpen.Execute(os.environ["ICOOLING_SC_DOC"])
    spec = json.load(open(os.environ["ICOOLING_SC_CHT"]))
    folder = os.path.dirname(os.environ["ICOOLING_SC_CHT"])
    for c in spec["circuits"]:
        # At the root: Combine.Merge failed on bodies made in a new component.
        before = set(id(b) for b in GetRootPart().Bodies)
        bodies = [cylinder(GetRootPart(), "w", s["start"], s["end"], s["r"]) for s in c["cylinders"]]
        if len(bodies) > 1:
            Combine.Merge(BodySelection.Create(bodies), None)
        body = [b for b in GetRootPart().Bodies if id(b) not in before][0]
        body.SetName("water_{}".format(c["number"]))
        # inlet and outlet: the planar faces whose centre is at those points
        ends = {"inlet": [], "outlet": []}
        for face in body.Faces:
            if type(face.Shape.Geometry).__name__ != "Plane":
                continue
            m = face.EvalMid().Point
            q = (m.X * 1000.0, m.Y * 1000.0, m.Z * 1000.0)
            for key in ("inlet", "outlet"):
                if math.sqrt(sum((q[i] - c[key][i]) ** 2 for i in range(3))) < 0.5:
                    ends[key].append(face)
        for key in ("inlet", "outlet"):
            name_faces(ends[key], "{}_{}".format(key, c["number"]))
        out["fluid"].append({"circuit": c["number"], "volume_mm3": round(body.Shape.Volume * 1e9, 1),
                             "faces": body.Faces.Count, "inlet": len(ends["inlet"]),
                             "outlet": len(ends["outlet"])})
    out["bodies"] = [b.Parent.GetName() + "/" + b.GetName() for b in GetRootPart().GetAllBodies()]
    out["groups"] = [g.GetName() for g in GetActiveWindow().Groups]
    path = os.path.join(folder, "mould_water.scdocx")
    DocumentSave.Execute(path)
    import System
    System.IO.File.Copy(path, os.path.join(folder, "mould_water.scdoc"), True)
    out["saved"] = os.path.join(folder, "mould_water.scdoc")
except:
    out["error"] = traceback.format_exc()
with open(os.environ["ICOOLING_SC_OUT"], "w") as handle:
    json.dump(out, handle, indent=1)
