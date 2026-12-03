# encoding: utf-8
# SpaceClaim script (run with codigo/geometria/sc_run.py): opens the STEP file
# ICOOLING_SC_DOC, saves it next to it as <name>.scdocx and copies that to
# <name>.scdoc (the extension the software reads; SpaceClaim
# 2025 R2 writes the scdocx format whatever the extension). Writes to
# ICOOLING_SC_OUT an inventory: bodies per component, with face colours counted
# as water (NX water colours), core or cavity molding.
import json
import os
import traceback

WATER = [(114, 255, 205), (249, 215, 231), (153, 255, 102), (215, 129, 103), (255, 102, 0),
         (148, 87, 34), (204, 153, 255), (255, 102, 153), (153, 204, 204),
         (0, 0, 200)]  # last: iCOOLING inlet marking (codigo/geometria/cad_circuits.py)
CORE, CAVITY = (0, 153, 255), (0, 255, 0)
out = {"error": "", "components": {}, "bodies": 0}
try:
    step = os.environ["ICOOLING_SC_DOC"]
    DocumentOpen.Execute(step)
    base = os.path.splitext(step)[0]
    DocumentSave.Execute(base + ".scdocx")
    import System
    System.IO.File.Copy(base + ".scdocx", base + ".scdoc", True)
    out["saved"] = base + ".scdoc"
    for body in GetRootPart().GetAllBodies():
        name = body.Parent.GetName()
        entry = out["components"].setdefault(name, {"bodies": 0, "faces": 0, "water": 0,
                                                    "core": 0, "cavity": 0})
        entry["bodies"] += 1
        out["bodies"] += 1
        for face in body.Faces:
            entry["faces"] += 1
            rgb = ColorHelper.GetColor(Selection.Create(face))
            colour = (rgb.R, rgb.G, rgb.B)
            if colour in WATER:
                entry["water"] += 1
            elif colour == CORE:
                entry["core"] += 1
            elif colour == CAVITY:
                entry["cavity"] += 1
except:
    out["error"] = traceback.format_exc()
with open(os.environ["ICOOLING_SC_OUT"], "w") as handle:
    json.dump(out, handle, indent=1)
