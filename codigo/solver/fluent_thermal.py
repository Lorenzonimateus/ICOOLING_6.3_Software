"""PyFluent analysis, Fluent stage: the Ansys part of the thermal analysis in Fluent.

Called by `codigo/pyansys/run_thermal.py --fluent-steel` or `--fluent-water`, in
place of Mechanical, after SpaceClaim headless has cleaned the CAD and selected
the faces (the same scripts as the PyMechanical analysis). Two cases:

  steel       steel only, the physics of Mechanical: the model h at the water
              temperature on the channel walls, the heat on the molding surfaces,
              natural convection; tetrahedral mesh.
  water       the water of each circuit is a fluid body (k-omega SST, energy) with
              the model flow of each circuit at the inlet; poly-hexcore mesh with
              layers in the water; iterated until the energy balance closes.

Both use the mesh size of Mechanical (8 mm, 2 mm on curvature; codigo/malha/mesh_settings.py) and 16
processes, as Mechanical uses in the PyMechanical analysis. The results are written as
Mechanical writes them (ansys_outputs.txt, ansys_areas.txt and the
T_*_molding_surface.txt node tables), so run_thermal.py reads them with the
window's own code. Temperature means are area weighted.

Usage (with the Python that has ansys-fluent-core, see codigo/pyansys/common.py):
    python codigo/solver/fluent_thermal.py water_bodies <selected cad> <case dir>
    python codigo/solver/fluent_thermal.py fluent <task json> <selected cad> <case dir> <steel|water>
"""
import json
import shutil
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pyansys"))
import common  # noqa: E402
common.add_paths()
ROOT = common.CODE  # the code folder (codigo)
from mesh_settings import FLUENT_FILL, FLUENT_SIZES  # noqa: E402

SIZES = FLUENT_SIZES
NAME = "fluent_case"


def work_dir(case_dir):
    out = Path(case_dir) / "fluent"
    out.mkdir(parents=True, exist_ok=True)
    return out


def water_bodies(cad, case_dir):
    """SpaceClaim headless: the water of each circuit added to the selected document."""
    import fluent_water_bodies
    out = work_dir(case_dir)
    seconds, result = fluent_water_bodies.build_geometry(Path(cad).resolve(), out, Path(case_dir).resolve())
    ok = bool(result) and not result.get("error") and (out / fluent_water_bodies.GEOMETRY).exists()
    print("water bodies {} after {:.0f} s".format("done" if ok else "FAILED", seconds), flush=True)
    return 0 if ok else 1


def expected_molding_areas(cad):
    """Molding areas (m2) of this run's face selection, to find the walls in the Fluent mesh."""
    report = json.loads((Path(cad).parent / "surface_selection_report.json").read_text(encoding="utf-8"))
    ns = {s["name"]: s for s in report["named_selections"]}
    return {"core": ns["Core_molding_surface"]["area_mm2"] * 1e-6,
            "cavity": ns["Cavity_molding_surface"]["area_mm2"] * 1e-6}


def write_mechanical_files(case_dir, report, case):
    """ansys_outputs.txt and ansys_areas.txt as the Mechanical template writes them:
    str(dict), heat flux in W/mm2, areas in mm2."""
    res = report["results"]
    outputs = {
        # Mechanical's total heat flux over the whole mould has no counterpart here;
        # the window skips None values
        "THF_Complete_mold": None,
        "T_Cavity_molding_surface": "{!r} [C]".format(res["surfaces"]["cavity"]["mean_C"]),
        "T_Core_molding_surface": "{!r} [C]".format(res["surfaces"]["core"]["mean_C"]),
    }
    areas = {}
    for n, c in sorted(res["circuits"].items(), key=lambda kv: int(kv[0])):
        area_m2 = c["area_m2"] if case == "steel" else c["wetted_area_m2"]
        outputs["THF_Cooling_circuit_" + n] = "{!r} [W mm^-1 mm^-1]".format(c["heat_W"] / (area_m2 * 1e6))
        areas[int(n)] = area_m2 * 1e6
    (Path(case_dir) / "ansys_outputs.txt").write_text(str(outputs))
    (Path(case_dir) / "ansys_areas.txt").write_text(str(areas))


def fluent(task_file, cad, case_dir, case):
    import fluent_mesh_solve as fr
    case_dir = Path(case_dir).resolve()
    out = work_dir(case_dir)
    cad = Path(cad).resolve()
    report = {"analysis": "PyFluent, " + case, "cad": str(cad), "timings_s": {}, "errors": []}
    t0 = time.time()
    try:
        expected = expected_molding_areas(cad)
        if case == "steel":
            # SpaceClaim writes .scdocx; Fluent meshing reads it under the .scdoc name
            geometry = cad.stem + ".scdoc"
            shutil.copy(cad, out / geometry)
        else:
            geometry = "mould_water.scdoc"
        report["timings_s"]["wait_previous_fluent"] = fr.wait_for_fluent_exit()
        fr.mesh(out, report, geometry=geometry, name=NAME,
                fill=FLUENT_FILL[case],
                solid_only=case == "steel", **SIZES)
        if case == "steel":
            fr.solve_conduction(task_file, out, report, NAME, expected_areas=expected,
                                node_tables_dir=case_dir)
        else:
            fr.solve(task_file, out, report, name=NAME, expected_areas=expected, until_closed=True,
                     node_tables_dir=case_dir)
        write_mechanical_files(case_dir, report, case)
        res = report["results"]
        status = {"solver": "Fluent 2025 R2", "case": case, "processes": fr.PROCESSES,
                  "mesh": report.get("mesh_controls"), "energy": res.get("energy")}
        if case == "water":
            status.update({"iterations": report.get("iterations"), "converged": report.get("converged"),
                           "outlet_C": {n: c["T_outlet_C"] for n, c in res["circuits"].items()},
                           "h_fluent_W_m2K": {n: c["h_W_m2K"] for n, c in res["circuits"].items()}})
        (case_dir / "solve_status.txt").write_text(json.dumps(status, default=str))
    except Exception:
        report["errors"].append(traceback.format_exc())
        print(report["errors"][-1], flush=True)
    finally:
        report["timings_s"]["total"] = time.time() - t0
        t = time.time()
        report["timings_s"]["wait_fluent_exit"] = fr.wait_for_fluent_exit()
        report["timings_s"]["total_with_exit"] = time.time() - t0
        (out / "report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
        print("Fluent stage done after {:.0f} s (exit wait {:.0f} s)".format(
            report["timings_s"]["total"], time.time() - t), flush=True)
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "water_bodies":
        sys.exit(water_bodies(sys.argv[2], sys.argv[3]))
    if len(sys.argv) >= 6 and sys.argv[1] == "fluent":
        sys.exit(fluent(*sys.argv[2:6]))
    raise SystemExit(__doc__)
