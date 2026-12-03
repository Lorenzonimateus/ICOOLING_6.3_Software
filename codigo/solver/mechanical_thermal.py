"""PyMechanical analysis, Mechanical stage: the thermal Mechanical script in Mechanical embedded in Python.

codigo/solver/template_thermic_simulation.py, with a few lines replaced by the
values of the run, runs in Mechanical embedded in this Python process
(ansys-mechanical-core App): boundary conditions, mesh, solve, results,
exported files and images. Mechanical imports the SpaceClaim document saved
with the face selections.

Usage:
    python codigo/solver/mechanical_thermal.py <task json or circuits run dir> <selected cad> <output dir>

<task json>: task_values_mechanical.json written by `codigo/pyansys/run_thermal.py --mechanical` (window
values, h of each circuit and the heat flows), or a folder written by
`codigo/pyansys/run_thermal.py --circuits-only` (its results.json has the same keys).
<selected cad>: the *_selected.scdocx written by codigo/geometria/run_surface_selection.py.
"""
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # the code folder (codigo)
TEMPLATE = ROOT / "solver" / "template_thermic_simulation.py"


def template_text(case_dir, results):
    """The template with the values of the run."""
    scope = {}
    exec(TEMPLATE.read_text(encoding="utf-8"), scope)
    w = results["inputs"]
    # through JSON, as the template reads it: integer keys become strings
    conv = json.loads(json.dumps(results["convection_W_m2K"]))
    values = {
        "PATH": 'PATH = "{}"'.format(str(case_dir).replace("\\", "/")),
        "water_temperature": "water_temperature = float({})".format(w["water_temperature_c"]),
        "channel_convection_temp": "channel_convection_temp = {}".format(json.dumps(conv)),
        "core_surface_hf": "core_surface_hf = float({})".format(results["heat_W"]["core"]),
        "cavity_surface_hf": "cavity_surface_hf = float({})".format(results["heat_W"]["cavity"]),
        "room_temperature": "room_temperature = float({})".format(w["room_temperature_c"]),
        "element_size": "element_size = float({})".format(w["mesh_m"]),
    }
    lines = scope["template_thermic_simulation"].splitlines()
    for i, line in enumerate(lines):
        for key, new in values.items():
            if line.startswith(key):
                lines[i] = new
    return "\n".join(lines)


def main(circuits_dir, cad, out_dir):
    circuits_dir, out_dir = Path(circuits_dir).resolve(), Path(out_dir).resolve()
    cad = Path(cad).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    # a task file (task_values_mechanical.json, written by run_thermal.py --mechanical) or a folder
    # with the results.json of `run_thermal.py --circuits-only`
    source = circuits_dir if circuits_dir.is_file() else circuits_dir / "results.json"
    results = json.loads(source.read_text(encoding="utf-8"))
    report = {"analysis": "PyMechanical: thermal template in embedded Mechanical", "cad": str(cad),
              "circuits_run": str(circuits_dir), "timings_s": {}, "errors": []}
    t0 = time.time()

    def step(text):
        print("[{:7.1f} s] {}".format(time.time() - t0, text), flush=True)

    app = None
    try:
        step("starting Mechanical")
        from ansys.mechanical.core import App
        app = App(version=252)
        report["timings_s"]["start_mechanical"] = time.time() - t0
        g = {}
        app.update_globals(g)
        Model, Ansys = g["Model"], g["Ansys"]
        enums = Ansys.Mechanical.DataModel.Enums

        step("importing " + str(cad))
        t = time.time()
        geometry_import = Model.GeometryImportGroup.AddGeometryImport()
        prefs = Ansys.ACT.Mechanical.Utilities.GeometryImportPreferences()
        prefs.ProcessNamedSelections = True
        prefs.NamedSelectionKey = ""
        geometry_import.Import(str(cad), enums.GeometryImportPreference.Format.Automatic, prefs)
        # Steady-State Thermal analysis: the template looks it up by this name
        Model.AddSteadyStateThermalAnalysis()
        report["timings_s"]["geometry_import"] = time.time() - t
        report["bodies"] = [b.Name for b in
                            Model.Geometry.GetChildren(enums.DataModelObjectCategory.Body, True)]
        report["named_selections"] = sorted(ns.Name for ns in Model.NamedSelections.Children)
        report["contacts"] = len(Model.Connections.GetChildren(
            enums.DataModelObjectCategory.ContactRegion, True))

        step("running template_thermic_simulation (loads, mesh, solve, export)")
        script = template_text(out_dir, results)
        (out_dir / "template_thermic_simulation_sent.py").write_text(script, encoding="utf-8")
        t = time.time()
        app.execute_script(script)
        report["timings_s"]["mechanical_template"] = time.time() - t
        mesh = Model.Mesh
        report["nodes"], report["elements"] = mesh.Nodes, mesh.Elements
        status = out_dir / "solve_status.txt"
        report["solve_status"] = status.read_text() if status.exists() else None

        step("saving")
        t = time.time()
        app.save(str(out_dir / "mechanical_project.mechdat"))
        report["timings_s"]["save"] = time.time() - t
    except Exception:
        report["errors"].append(traceback.format_exc())
    finally:
        report["timings_s"]["total"] = time.time() - t0
        report["files"] = sorted(p.name for p in out_dir.iterdir())
        (out_dir / "report.json").write_text(json.dumps(report, indent=1, default=str),
                                             encoding="utf-8")
        step("done")
        if app is not None:
            try:
                app.close()
            except Exception:
                pass
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    sys.exit(main(*sys.argv[1:4]))
