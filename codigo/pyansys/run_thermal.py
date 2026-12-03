"""Run the iCOOLING thermal analysis end to end with PyAnsys.

The script plays the role of the thermal window (codigo/python/thermal_gui.py): its
ThermalGUI methods read the circuit IGES files through SpaceClaim, sort
the circuits, solve the flow and the convection, and read the Ansys outputs.
Only the tkinter entries are replaced by the values of the case file (TOML),
which the start window (icooling.py) writes.

Usage (from the software folder):
    python codigo/pyansys/run_thermal.py <case.toml>
        (--mechanical | --fluent-steel | --fluent-water | --circuits-only)

--mechanical: the Ansys part runs as SpaceClaim headless (CAD cleaning and face
selection, codigo/geometria/run_surface_selection.py) and the thermal Mechanical
template in Mechanical embedded in Python (codigo/solver/mechanical_thermal.py).
--fluent-steel and --fluent-water: the same with Fluent in place of
Mechanical (codigo/solver/fluent_thermal.py, run with the Python that has
ansys-fluent-core, see codigo/pyansys/common.py): steel only with the model h, or with
the water of the circuits solved (the water is built from the drillings read in
the CAD, so the circuits must be drawn from the CAD). Fluent writes the same output files
as Mechanical, so the results and checks are the same.
--circuits-only stops after the circuit reading and circuit_data.txt.

Output: simulacoes/<name>_<mechanical|fluent_steel|fluent_water>_<timestamp>/ with everything Ansys writes,
case.toml (copy of the case file), run.log and results.json; then
resultados/<same name>/ with the result files (codigo/pyansys/export_results.py).
The two folders are [paths] simulations and results of the case file
(default simulacoes and resultados).
"""

import ast
import datetime
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pyansys"))
import common  # noqa: E402
common.add_paths()
ROOT = common.CODE  # the code folder (codigo)
os.environ.setdefault("MPLBACKEND", "Agg")

from common import ConsoleInterface, resolve  # noqa: E402
import export_results  # noqa: E402

# Thermal acceptance criteria quoted at the 16 Oct 2026 meeting (deg C).
CAVITY_SPREAD_C = 12.0   # +/- 6
CORE_SPREAD_C = 20.0     # +/- 10
CORE_CAVITY_DIFF_C = 20.0
NATURAL_CONVECTION_H = 25.0  # W/(m2 K), template_thermic_simulation


class Entry:
    """Stands in for a tkinter Entry: only get() is used."""

    def __init__(self, value):
        self.value = value

    def get(self):
        return str(self.value)


class ConsoleText:
    """Stands in for the tkinter Text box of the window."""

    def __init__(self, interface):
        self.interface = interface

    def insert(self, _position, text):
        text = text.strip()
        if text:
            self.interface.log("[window] " + text)


def make_gui(thermal_gui, case_dir, cfg, interface):
    """ThermalGUI without a window, entries filled from the case file."""
    window = cfg["window"]
    gui = thermal_gui.ThermalGUI.__new__(thermal_gui.ThermalGUI)
    gui.text = ConsoleText(interface)
    gui.circuit_file_interpreted = False
    gui.determined_convection_coefficient = False
    entries = {
        "water_in_temp": window["water_temperature_c"],
        "flowrate": window["flow_rate_l_min"],
        "injection_temp": window["injection_temperature_c"],
        "ejection_temp": window["ejection_temperature_c"],
        "cp_plastic": window["cp_plastic_j_kg_k"],
        "cp_fluid": window["cp_fluid_j_kg_k"],
        "rho_fluid": window["fluid_density_kg_m3"],
        "core_circuitfile": Path(cfg["paths"]["core_iges"]).name,
        "cavity_circuitfile": Path(cfg["paths"]["cavity_iges"]).name,
        "cooldown": window["cooling_time_s"],
        "mass": window["part_mass_kg"],
        "room_temp": window["room_temperature_c"],
        "spaceclaim_path": (Path(cfg["ansys"]["root"]) / "scdm").as_posix(),
        "atol": window["node_search_radius"],
        "mold_temp": window["mould_temperature_c"],
        "material_path": Path(cfg["paths"]["materials"]).name,
        "mold_file": Path(cfg["paths"]["cad"]).name,
        "mesh": window["mesh_m"],
        "case_path": case_dir.as_posix(),
    }
    for name, value in entries.items():
        setattr(gui, name + "_entry", Entry(value))
    return gui


def read_dict(path):
    return ast.literal_eval(path.read_text(errors="replace")) if path.exists() else None


def read_node_table(path):
    """Temperatures of an exported result table ('Node Number X Y Z T')."""
    rows = []
    for line in path.read_text(errors="replace").splitlines()[1:]:
        parts = line.replace(",", ".").split("\t")
        if len(parts) >= 5:
            try:
                rows.append([float(p) for p in parts[:5]])
            except ValueError:
                pass
    return rows


def unit_factor(unit):
    """SI factor of a heat flux unit as Mechanical prints it."""
    unit = unit.replace(" ", "")
    if "mm" in unit:
        return 1e6
    return 1.0


def run_checks(gui, case_dir, cfg, raw_outputs, raw_areas, interface):
    """Energy balance, flow sum, Re and h, surface temperatures, channel areas."""
    window = cfg["window"]
    checks = {}
    rho, cp = gui.rho_fluid, gui.cp_fluid
    mu, k = 0.001, 0.598

    # Flow sum.
    total_lmin = sum(gui.circuit_flowrates.values())
    checks["flow"] = {
        "input_l_min": window["flow_rate_l_min"],
        "sum_of_circuits_l_min": total_lmin,
        "circuits_l_min": gui.circuit_flowrates,
        "pass": math.isclose(total_lmin, window["flow_rate_l_min"], rel_tol=1e-3),
    }

    # Re and h per circuit, using the inlet diameter of each circuit. The
    # IronPython copy is used: it is in mm and the solvers do not change it.
    per_circuit = {}
    for key, channel in gui.iron_python_sorted_channels.items():
        d = channel[0]["diameter"] / 1000.0
        q = gui.circuit_flowrates[key] / 60000.0
        v = q / (math.pi * d * d / 4)
        re_number = rho * v * d / mu
        length_mm = sum(float(math.dist(s["start"], s["end"])) for s in channel)
        per_circuit[key] = {
            "zone": channel[0].get("zone"),
            "inlet_diameter_mm": d * 1000.0,
            "length_mm": length_mm,
            "flow_l_min": gui.circuit_flowrates[key],
            "velocity_m_s": v,
            "Re": re_number,
            "h_applied_W_m2K": gui.avg_conv_coefficient[key],
            "h_dittus_boelter_W_m2K": k / d * 0.023 * re_number ** 0.8 * (cp * mu / k) ** 0.4,
        }
    checks["circuits"] = per_circuit
    checks["h_plausible"] = all(500 < c["h_applied_W_m2K"] < 50000 for c in per_circuit.values())

    # Channel heat flow and areas (unit of the areas).
    # Wetted area of each circuit from its centrelines (pi d L, each baffle once):
    # close enough to tell the unit of the Ansys areas.
    expected_area = {}
    for key, channel in gui.iron_python_sorted_channels.items():
        seen, area = set(), 0.0
        for seg in channel:
            ends = frozenset((tuple(seg["start"]), tuple(seg["end"])))
            if ends not in seen:
                seen.add(ends)
                area += math.pi * seg["diameter"] * math.dist(seg["start"], seg["end"])
        expected_area[int(key)] = area
    channel_q = {}
    for key, value in (raw_outputs or {}).items():
        match = re.match(r"THF_Cooling_circuit_(\d+)$", key)
        if match and value is not None:
            number, unit = value.split(" ", 1)
            channel_q[int(match.group(1))] = (float(number), unit)
    areas = {int(k): float(v) for k, v in (raw_areas or {}).items()}
    sum_areas = sum(areas.values())
    sum_expected = sum(expected_area.values())
    if sum_expected:
        ratio = sum_areas / (sum_expected)
        area_unit = "mm2" if 0.5 < ratio < 2 else ("m2" if 0.5e-6 < ratio < 2e-6 else "unknown")
    else:
        area_unit = "m2"
    to_m2 = 1e-6 if area_unit == "mm2" else 1.0
    q_channels = 0.0
    for key, (flux, unit) in channel_q.items():
        flux_si = flux * unit_factor(unit)
        area_m2 = areas.get(key, 0.0) * to_m2
        q = flux_si * area_m2
        q_channels += q
        c = per_circuit.get(key, {})
        c.update({"heat_flux_W_m2": flux_si, "area_ansys_raw": areas.get(key),
                  "area_m2": area_m2, "heat_W": q})
        if c.get("h_applied_W_m2K"):
            c["wall_minus_water_C"] = flux_si / c["h_applied_W_m2K"]
        if c.get("flow_l_min"):
            c["water_rise_C"] = q / (rho * c["flow_l_min"] / 60000.0 * cp)
    checks["areas"] = {
        "ansys_raw": areas,
        "expected_wetted_mm2": expected_area,
        "sum_ratio_ansys_to_expected_mm2": sum_areas / sum_expected if sum_expected else None,
        "inferred_unit": area_unit,
    }
    q_in = gui.core_surface_hf + gui.cavity_surface_hf
    checks["energy"] = {
        "heat_in_W": q_in,
        "core_heat_W": gui.core_surface_hf,
        "cavity_heat_W": gui.cavity_surface_hf,
        "heat_out_channels_W": q_channels,
        "residual_natural_convection_W": q_in - q_channels,
        "channel_fraction": q_channels / q_in if q_in else None,
        "pass": q_in > 0 and 0.5 < q_channels / q_in <= 1.02,
    }

    # Molding surface temperatures.
    surfaces = {}
    for zone, file_name in (("cavity", "T_Cavity_molding_surface.txt"),
                            ("core", "T_Core_molding_surface.txt")):
        path = case_dir / file_name
        if path.exists():
            temps = [r[4] for r in read_node_table(path)]
            if temps:
                surfaces[zone] = {"nodes": len(temps), "min_C": min(temps), "max_C": max(temps),
                                  "mean_C": sum(temps) / len(temps), "spread_C": max(temps) - min(temps)}
    crit = {}
    if "cavity" in surfaces:
        crit["cavity_spread_le_12C"] = surfaces["cavity"]["spread_C"] <= CAVITY_SPREAD_C
    if "core" in surfaces:
        crit["core_spread_le_20C"] = surfaces["core"]["spread_C"] <= CORE_SPREAD_C
    if len(surfaces) == 2:
        crit["mean_difference_lt_20C"] = abs(surfaces["core"]["mean_C"] - surfaces["cavity"]["mean_C"]) < CORE_CAVITY_DIFF_C
    checks["surfaces"] = surfaces
    checks["criteria_meeting_2026_10_16"] = crit
    # Plausible range: between the water and the melt temperature.
    checks["surfaces_plausible"] = bool(surfaces) and all(
        gui.water_in_temp - 0.5 < s["min_C"] and s["max_C"] < gui.injection_temp for s in surfaces.values())
    interface.log("Checks: " + json.dumps(checks, indent=1, default=float))
    return checks


def draw_circuits_from_cad(case_dir, cfg, interface, timings):
    """Circuit IGES drawings from the mould CAD (codigo/geometria/cad_circuits.py),
    when the case gives none; they are written and used in the run folder."""
    import cad_circuits
    cad = case_dir / Path(cfg["paths"]["cad"]).name
    interface.log("Circuit drawings: none given, drawn from the CAD channel walls (SpaceClaim headless)")
    t = time.time()
    files, report = cad_circuits.main(cad, case_dir / "circuits_from_cad", cad.stem, child_timeout(cfg))
    timings["circuit_drawings_s"] = time.time() - t
    for zone in ("core", "cavity"):
        target = case_dir / files[zone].name
        shutil.copy2(files[zone], target)
        cfg["paths"][zone + "_iges"] = str(target)
    for r in report:
        if r.get("points"):
            interface.log("  {} circuit: {} points, d {:.1f} mm, {:.0f} mm long, {} baffle(s), inlet {}".format(
                r["zone"], len(r["points"]), r["d_mm"], r["length_mm"], len(r["baffles"]),
                tuple(round(v, 1) for v in r["inlet"])))
        else:
            interface.log("  {}".format(r))
    interface.log("Circuit drawings: {} and {} after {:.0f} s".format(
        files["core"].name, files["cavity"].name, timings["circuit_drawings_s"]))


def child_timeout(cfg):
    """Longest time of each SpaceClaim, Mechanical or Fluent stage (s): [run] timeout_s."""
    return float(cfg["run"].get("timeout_s", 3600))


def main(config_path, circuits_only=False, mechanical=False, fluent=None):
    """fluent: None, "steel" (steel only, model h) or "water" (water flow solved)."""
    if not (circuits_only or mechanical or fluent):
        raise SystemExit("Choose an analysis: --mechanical, --fluent-steel, --fluent-water "
                         "or --circuits-only.")
    config_path = Path(config_path)
    with open(config_path, "rb") as handle:
        cfg = tomllib.load(handle)
    # run name: the case's, or the mould CAD's file name
    cfg["run"]["name"] = cfg["run"].get("name") or Path(cfg["paths"]["cad"]).stem
    if mechanical:
        cfg["run"]["name"] += "_mechanical"
    if fluent:
        cfg["run"]["name"] += "_fluent_" + fluent
    if fluent == "water" and all(cfg["paths"].get(key) for key in ("core_iges", "cavity_iges")):
        raise SystemExit("PyFluent with water builds the water from the drillings read in the CAD: "
                         "leave the circuit files empty (inlets marked in the CAD).")
    os.environ["ICOOLING_ANSYS_ROOT"] = str(cfg["ansys"]["root"])

    import thermal_gui

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    paths = cfg["paths"]
    case_dir = resolve(paths.get("simulations", "simulacoes")) / "{}_{}".format(cfg["run"]["name"], stamp)
    case_dir.mkdir(parents=True)
    shutil.copy2(config_path, case_dir / "case.toml")
    drawings_given = all(cfg["paths"].get(key) and resolve(cfg["paths"][key]).is_file()
                         for key in ("core_iges", "cavity_iges"))
    for key in ("cad", "materials") + (("core_iges", "cavity_iges") if drawings_given else ()):
        shutil.copy2(resolve(cfg["paths"][key]), case_dir)
    interface = ConsoleInterface(case_dir / "run.log")
    interface.log("Run folder: {}".format(case_dir))
    started = time.time()
    timings = {}
    if not drawings_given:
        draw_circuits_from_cad(case_dir, cfg, interface, timings)

    # 1. The window part: inputs, circuit reading (SpaceClaim), flow and convection.
    gui = make_gui(thermal_gui, case_dir, cfg, interface)
    gui.validate_input()
    gui.circuit_mapping()
    interface.log(gui.channel_report_text())
    gui.circuit_file_interpreted = True
    timings["circuit_reading_s"] = time.time() - started
    gui.determine_convection_coefficient()
    interface.log("Circuit flow rates (L/min): {}".format(gui.circuit_flowrates))
    interface.log("Convection coefficients (W/m2K): {}".format(gui.avg_conv_coefficient))
    interface.log("Heat flow core / cavity (W): {} / {}".format(gui.core_surface_hf, gui.cavity_surface_hf))
    (case_dir / "circuit_data.txt").write_text(str(gui.iron_python_sorted_channels))
    if circuits_only:
        interface.log("Stopped after the circuit reading (--circuits-only), {:.0f} s".format(
            time.time() - started))
        timings["total_s"] = time.time() - started
        summary = {"outcome": "circuits_only", 
                   "timings_s": timings, "inputs": cfg["window"],
                   "circuit_data": gui.iron_python_sorted_channels,
                   "convection_W_m2K": gui.avg_conv_coefficient, "flow_l_min": gui.circuit_flowrates,
                   "heat_W": {"core": gui.core_surface_hf, "cavity": gui.cavity_surface_hf}}
        (case_dir / "results.json").write_text(json.dumps(summary, indent=1, default=float),
                                               encoding="utf-8")
        return 0

    # 2. The Ansys part.
    if mechanical:
        # SpaceClaim headless cleans the CAD and selects the faces, then the
        # thermal Mechanical template runs in Mechanical
        # embedded in Python; both write into the case folder.
        outcome = run_mechanical(case_dir, cfg, gui, interface, timings)
        return finish_run(gui, case_dir, cfg, interface, timings, started, outcome)
    # Fluent in place of Mechanical, the rest unchanged
    outcome = run_fluent(case_dir, cfg, gui, interface, timings, fluent)
    return finish_run(gui, case_dir, cfg, interface, timings, started, outcome,
                      solver="Fluent")


def write_task(case_dir, cfg, gui, solver):
    """The task the window would send to the extension, as a file."""
    task = {"inputs": cfg["window"], "convection_W_m2K": gui.avg_conv_coefficient,
            "flow_l_min": gui.circuit_flowrates,
            "heat_W": {"core": gui.core_surface_hf, "cavity": gui.cavity_surface_hf}}
    task_file = case_dir / "task_values_{}.json".format(solver)
    task_file.write_text(json.dumps(task, indent=1, default=float), encoding="utf-8")
    return task_file


def select_faces(case_dir, cfg, interface, timings, solver):
    """CAD cleaning and face selection in SpaceClaim headless;
    returns the selected document, or None if it failed."""
    cad = case_dir / Path(cfg["paths"]["cad"]).name
    faces_dir = case_dir / "face_selection"
    interface.log("{}: CAD cleaning and face selection in SpaceClaim headless".format(solver))
    t = time.time()
    with open(case_dir / "face_selection.log", "w", encoding="utf-8") as log:
        code = subprocess.run([sys.executable, str(ROOT / "geometria" / "run_surface_selection.py"),
                               str(cad), str(case_dir / "circuit_data.txt"), str(faces_dir),
                               str(child_timeout(cfg))],
                              stdout=log, stderr=subprocess.STDOUT, timeout=child_timeout(cfg)).returncode
    timings["faces_s"] = time.time() - t
    interface.log("{}: faces {} after {:.0f} s".format(solver, "done" if code == 0 else "FAILED",
                                                            timings["faces_s"]))
    selected = faces_dir / (cad.stem + "_selected.scdocx")
    return selected if code == 0 and selected.exists() else None


def run_mechanical(case_dir, cfg, gui, interface, timings):
    """CAD and faces in SpaceClaim headless, then Mechanical embedded in Python."""
    ansys_started = time.time()
    task_file = write_task(case_dir, cfg, gui, "mechanical")
    selected = select_faces(case_dir, cfg, interface, timings, "PyMechanical")
    outcome = "faces_failed"
    if selected is not None:
        interface.log("PyMechanical: thermal Mechanical template in Mechanical embedded in Python")
        t = time.time()
        with open(case_dir / "mechanical_thermal.log", "w", encoding="utf-8") as log:
            code = subprocess.run([sys.executable, str(ROOT / "solver" / "mechanical_thermal.py"),
                                   str(task_file), str(selected), str(case_dir)],
                                  stdout=log, stderr=subprocess.STDOUT,
                                  timeout=child_timeout(cfg)).returncode
        timings["mechanical_s"] = time.time() - t
        interface.log("PyMechanical: Mechanical {} after {:.0f} s".format(
            "done" if code == 0 else "FAILED", timings["mechanical_s"]))
        outcome = "completed" if code == 0 else "mechanical_failed"
    timings["ansys_s"] = time.time() - ansys_started
    interface.log("Ansys outcome: {} after {:.0f} s".format(outcome, timings["ansys_s"]))
    return outcome


def run_fluent(case_dir, cfg, gui, interface, timings, case):
    """As run_mechanical with Fluent in place of Mechanical; case is
    "steel" (steel only, model h) or "water" (water bodies solved)."""
    ansys_started = time.time()
    python = common.fluent_python(cfg)  # has ansys-fluent-core
    interface.log("PyFluent: Python for Fluent: {}".format(python))
    script = str(ROOT / "solver" / "fluent_thermal.py")
    task_file = write_task(case_dir, cfg, gui, "fluent")
    selected = select_faces(case_dir, cfg, interface, timings, "PyFluent")
    outcome = "faces_failed"
    if selected is not None and case == "water":
        interface.log("PyFluent: water bodies in SpaceClaim headless")
        t = time.time()
        with open(case_dir / "fluent_water_bodies.log", "w", encoding="utf-8") as log:
            code = subprocess.run([str(python), script, "water_bodies", str(selected), str(case_dir)],
                                  stdout=log, stderr=subprocess.STDOUT,
                                  timeout=child_timeout(cfg)).returncode
        timings["water_bodies_s"] = time.time() - t
        interface.log("PyFluent: water bodies {} after {:.0f} s".format(
            "done" if code == 0 else "FAILED", timings["water_bodies_s"]))
        if code != 0:
            selected, outcome = None, "water_bodies_failed"
    if selected is not None:
        interface.log("PyFluent: Fluent ({}) meshing and solving".format(case))
        t = time.time()
        with open(case_dir / "fluent.log", "w", encoding="utf-8") as log:
            code = subprocess.run([str(python), script, "fluent", str(task_file), str(selected),
                                   str(case_dir), case],
                                  stdout=log, stderr=subprocess.STDOUT,
                                  timeout=child_timeout(cfg)).returncode
        timings["fluent_s"] = time.time() - t
        interface.log("PyFluent: Fluent {} after {:.0f} s".format(
            "done" if code == 0 else "FAILED", timings["fluent_s"]))
        outcome = "completed" if code == 0 else "fluent_failed"
    timings["ansys_s"] = time.time() - ansys_started
    interface.log("Ansys outcome: {} after {:.0f} s".format(outcome, timings["ansys_s"]))
    return outcome


def finish_run(gui, case_dir, cfg, interface, timings, started, outcome,
               solver="Mechanical"):
    """Results, checks and summary, the same for Mechanical and Fluent."""
    # 3. Results, read by the window's own methods (they delete the two files,
    # so a copy is kept first).
    checks = {}
    outputs_file, areas_file = case_dir / "ansys_outputs.txt", case_dir / "ansys_areas.txt"
    if outputs_file.exists() and areas_file.exists():
        shutil.copy2(outputs_file, case_dir / "ansys_outputs_copy.txt")
        shutil.copy2(areas_file, case_dir / "ansys_areas_copy.txt")
        raw_outputs, raw_areas = read_dict(outputs_file), read_dict(areas_file)
        gui.get_thermal_results()
        try:
            gui.print_thermal_results()
        except Exception as error:  # reported, not hidden
            interface.log("print_thermal_results failed: {!r}".format(error))
        checks = run_checks(gui, case_dir, cfg, raw_outputs, raw_areas, interface)
    else:
        interface.log("Ansys output files missing.")
    status_file = case_dir / "solve_status.txt"
    if status_file.exists():
        interface.log(solver + " solve status: " + status_file.read_text(errors="replace"))
    timings["total_s"] = time.time() - started

    summary = {
        "outcome": outcome,
        "timings_s": timings,
        "inputs": cfg["window"],
        "circuit_data": gui.iron_python_sorted_channels,
        "convection_W_m2K": gui.avg_conv_coefficient,
        "flow_l_min": gui.circuit_flowrates,
        "heat_W": {"core": gui.core_surface_hf, "cavity": gui.cavity_surface_hf},
        "checks": checks,
    }
    (case_dir / "results.json").write_text(json.dumps(summary, indent=1, default=float), encoding="utf-8")
    interface.log("Total time {:.0f} s".format(timings["total_s"]))
    results_dir = export_results.export(
        case_dir, resolve(cfg["paths"].get("results", "resultados")) / case_dir.name)
    interface.log("Result files: {}".format(results_dir))
    return 0 if outcome == "completed" else 1


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    flags = sys.argv[2:]
    fluent = "steel" if "--fluent-steel" in flags else \
        ("water" if "--fluent-water" in flags else None)
    sys.exit(main(sys.argv[1], "--circuits-only" in flags, "--mechanical" in flags, fluent))
