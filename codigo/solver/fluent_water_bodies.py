"""PyFluent with water: water bodies of the mould circuits and conjugate heat transfer in Fluent.

The water in the channels is solved (k-omega SST, energy) together with the
steel, instead of the convection coefficient of the thermal model. Same
mould, same heat on the molding surfaces, same natural convection and same
flow per circuit as the steel only analyses, so the mould temperatures and
the heat taken by each circuit can be compared and the h of the model checked.

Steps:
  1. geometry: codigo/geometria/sc_build_cht.py in SpaceClaim adds the water bodies to
     the cleaned mould of the run (named selections inlet_i, outlet_i). The water
     of each circuit is made of the drillings read from the CAD by
     codigo/geometria/cad_circuits.py, so the circuits must be drawn from the CAD;
  2. Fluent meshing, watertight workflow, shared topology, poly-hexcore with
     boundary layers in the water;
  3. Fluent solver: materials, zones, boundary conditions, solve, reports.

Usage:
    python codigo/solver/fluent_water_bodies.py <run dir> <selected cad> <output dir> [geometry|mesh|solve|post|all]

<selected cad>: the *_selected.scdocx written by codigo/geometria/run_surface_selection.py.
<run dir>: a folder of codigo/pyansys/run_thermal.py (its results.json gives the task values).
"""
import ast
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pyansys"))
import common  # noqa: E402
common.add_paths()
ROOT = common.CODE  # the code folder (codigo)
import sc_run  # noqa: E402

WATER = {"density": 997.0, "cp": 4180.0, "k": 0.598, "mu": 0.001}   # as in the thermal model
STEEL = {"density": 7850.0, "cp": 434.0, "k": 60.5}                 # Acos_Simoldes.xml
H_NATURAL = 25.0


GEOMETRY = "mould_water.scdoc"   # written by codigo/geometria/sc_build_cht.py


def circuits_from_cad(case_dir):
    """The circuits drawn from the CAD in this run (codigo/geometria/cad_circuits.py)."""
    found = sorted((Path(case_dir) / "circuits_from_cad").glob("*_circuits.json"))
    if not found:
        raise RuntimeError("PyFluent with water needs the circuits drawn from the mould CAD (leave the "
                           "circuit files empty, with the inlets marked in the CAD): no "
                           "circuits_from_cad/*_circuits.json in {}".format(case_dir))
    return [r for r in json.loads(found[0].read_text(encoding="utf-8")) if r.get("points")]


def cht_spec(case_dir):
    """Water bodies: the drillings of each circuit as read from the CAD, numbered as
    the thermal model numbers the circuits (matched by the inlet point)."""
    data = ast.literal_eval((Path(case_dir) / "circuit_data.txt").read_text(encoding="utf-8"))
    drawn = circuits_from_cad(case_dir)
    circuits = []
    for number, segments in sorted(data.items()):
        inlet = segments[0]["start"]
        c = min(drawn, key=lambda r: math.dist(r["inlet"], inlet))
        if math.dist(c["inlet"], inlet) > 1.0:
            raise RuntimeError("circuit {}: no circuit drawn from the CAD starts at {}".format(number, inlet))
        circuits.append({"number": int(number), "zone": c["zone"], "d_mm": c["d_mm"], "cylinders": c["water"],
                         "inlet": list(c["inlet"]), "outlet": list(c["outlet"])})
    return {"circuits": circuits}


def build_geometry(cad, out_dir, case_dir):
    import os
    spec_path = out_dir / "cht_spec.json"
    spec_path.write_text(json.dumps(cht_spec(case_dir), indent=1))
    os.environ["ICOOLING_SC_CHT"] = str(spec_path)
    t = time.time()
    result = sc_run.run(ROOT / "geometria" / "sc_build_cht.py", cad, out_dir / "sc_build_cht.json", 900)
    (out_dir / "sc_build_cht.json").write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return time.time() - t, result


def main(run_dir, cad, out_dir, stage="all"):
    run_dir, out_dir = Path(run_dir).resolve(), Path(out_dir).resolve()
    cad = Path(cad).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else \
        {"analysis": "Fluent conjugate heat transfer", "timings_s": {}}
    if stage in ("geometry", "all"):
        seconds, result = build_geometry(cad, out_dir, run_dir)
        report["timings_s"]["geometry"] = seconds
        report["geometry"] = result
        report_path.write_text(json.dumps(report, indent=1))
    if stage in ("mesh", "solve", "post", "all"):
        import fluent_mesh_solve
        try:
            fluent_mesh_solve.run(run_dir, out_dir, report, stage)
        finally:
            report_path.write_text(json.dumps(report, indent=1, default=str))


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:5])
