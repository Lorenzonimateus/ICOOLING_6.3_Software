# encoding: utf-8
# SpaceClaim script (IronPython, run with codigo/geometria/sc_run.py): lists the
# cooling channel walls of the mould ICOOLING_SC_DOC, that is the cylindrical faces
# in the water colours or the inlet colour, with their axis, radius and points on their edges
# (global mm), body by body with the body's component name and bounding box.
# codigo/geometria/cad_circuits.py turns them into the circuit IGES drawings.
# Writes the list to ICOOLING_SC_OUT.
import json
import os
import traceback

# NX water colours read as cooling channel walls
WATER = [(114, 255, 205), (249, 215, 231), (153, 255, 102), (215, 129, 103), (255, 102, 0),
         (148, 87, 34), (204, 153, 255), (255, 102, 153), (153, 204, 204)]
# iCOOLING inlet marking: the walls of each circuit's inlet drilling
INLET = (0, 0, 200)
PROPORTIONS = (0.0, 0.25, 0.5, 0.75, 1.0)

out = {"error": "", "bodies": []}


def mm(p):
    return [1000.0 * p.X, 1000.0 * p.Y, 1000.0 * p.Z]


def edge_points(face):
    points = []
    for edge in face.Edges:
        shape = edge.Shape
        try:
            bounds = shape.Bounds
            for t in PROPORTIONS:
                points.append(mm(shape.Geometry.Evaluate(bounds.Start + t * (bounds.End - bounds.Start)).Point))
        except:
            pass
    if not points:
        box = face.Shape.GetBoundingBox(Matrix())
        points = [mm(box.MinCorner), mm(box.MaxCorner)]
    return points


try:
    DocumentOpen.Execute(os.environ["ICOOLING_SC_DOC"])
    for body in GetRootPart().GetAllBodies():
        if body.IsSuppressed:
            continue
        box = body.Shape.GetBoundingBox(Matrix())
        entry = {"component": body.Parent.GetName(), "body": body.GetName(),
                 "box_mm": [mm(box.MinCorner), mm(box.MaxCorner)], "cylinders": [], "water_faces": 0}
        for face in body.Faces:
            rgb = ColorHelper.GetColor(Selection.Create(face))
            colour = (rgb.R, rgb.G, rgb.B)
            if colour not in WATER and colour != INLET:
                continue
            entry["water_faces"] += 1
            geometry = face.Shape.Geometry
            if type(geometry).__name__ != "Cylinder":
                continue
            axis = geometry.Axis
            d = axis.Direction
            entry["cylinders"].append({"origin": mm(axis.Origin), "axis": [d.X, d.Y, d.Z],
                                       "radius": 1000.0 * geometry.Radius,
                                       "points": edge_points(face), "inlet": colour == INLET})
        out["bodies"].append(entry)
except:
    out["error"] = traceback.format_exc()
with open(os.environ["ICOOLING_SC_OUT"], "w") as handle:
    json.dump(out, handle, indent=1)
