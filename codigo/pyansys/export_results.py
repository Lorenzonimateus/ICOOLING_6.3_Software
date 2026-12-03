"""Result files of a run: from simulacoes/<run>/ to resultados/<run>/.

simulacoes/<run>/ keeps everything Ansys writes. resultados/<run>/ gets what a
user reads:

    summary.md              inputs, circuits (flow, Re, h, heat), molding surface
                            temperatures, energy balance, criteria, times
    results.json            the same values, for scripts
    case.toml               the case that was run
    run.log                 log of the run
    ansys_outputs.txt       Ansys output values as the solver wrote them
    ansys_areas.txt         channel wall areas (mm2)
    T_*_molding_surface.csv node temperatures of the molding surfaces
    THF_*.csv               node heat fluxes (PyMechanical: channel walls, whole mould)
    All_circuits_plot.png   circuits as read from the IGES files
    *.igs                   circuit drawings used (given, or drawn from the CAD)

Usage:
    python codigo/pyansys/export_results.py <simulation folder> [results folder]
"""

import csv
import json
import shutil
import sys
from pathlib import Path

COPIES = {
    "results.json": "results.json",
    "case.toml": "case.toml",
    "run.log": "run.log",
    "ansys_outputs_copy.txt": "ansys_outputs.txt",
    "ansys_areas_copy.txt": "ansys_areas.txt",
    "All_circuits_plot.png": "All_circuits_plot.png",
}


def value_column(header):
    """CSV name of the last column of a Mechanical or Fluent node table."""
    last = header.split("\t")[-1]
    if "Temperature" in last:
        return "temperature_C"
    if "Heat Flux" in last:
        return "heat_flux_W_mm2" if "W/mm" in last else "heat_flux_W_m2"
    return "value"


def node_table_to_csv(source, target):
    """'Node Number X Y Z value' (tab separated, mm) to CSV; returns the number of rows."""
    lines = source.read_text(encoding="latin-1").splitlines()
    if not lines:
        return 0
    rows = []
    for line in lines[1:]:
        parts = line.replace(",", ".").split("\t")
        if len(parts) >= 5:
            try:
                rows.append([int(float(parts[0]))] + [float(p) for p in parts[1:5]])
            except ValueError:
                pass
    with open(target, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["node", "x_mm", "y_mm", "z_mm", value_column(lines[0])])
        writer.writerows(rows)
    return len(rows)


def fmt(value, digits=1):
    return "-" if value is None else "{:.{}f}".format(value, digits)


def summary_markdown(results, run_name):
    checks = results.get("checks", {})
    inputs = results.get("inputs", {})
    lines = ["# Thermal analysis: {}".format(run_name), "",
             "Outcome: **{}**.".format(results.get("outcome")), "",
             "## Inputs", "", "| Input | Value |", "|---|---|"]
    lines += ["| {} | {} |".format(key, value) for key, value in inputs.items()]
    heat = results.get("heat_W", {})
    lines += ["", "Heat brought by the part: core {} W, cavity {} W.".format(
        fmt(heat.get("core")), fmt(heat.get("cavity"))), ""]

    circuits = checks.get("circuits", {})
    if circuits:
        lines += ["## Circuits", "",
                  "| Circuit | Zone | Inlet d [mm] | Flow [L/min] | Re | h [W/m2K] | Heat [W] | Water rise [C] |",
                  "|---|---|---|---|---|---|---|---|"]
        for key, c in sorted(circuits.items(), key=lambda kv: int(kv[0])):
            lines.append("| {} | {} | {} | {} | {} | {} | {} | {} |".format(
                key, c.get("zone"), fmt(c.get("inlet_diameter_mm")), fmt(c.get("flow_l_min"), 2),
                fmt(c.get("Re"), 0), fmt(c.get("h_applied_W_m2K"), 0), fmt(c.get("heat_W")),
                fmt(c.get("water_rise_C"), 2)))
        lines.append("")

    surfaces = checks.get("surfaces", {})
    if surfaces:
        lines += ["## Molding surface temperatures", "",
                  "| Surface | Nodes | Mean [C] | Min [C] | Max [C] | Spread [C] |", "|---|---|---|---|---|---|"]
        for zone, s in surfaces.items():
            lines.append("| {} | {} | {} | {} | {} | {} |".format(
                zone, s["nodes"], fmt(s["mean_C"], 2), fmt(s["min_C"], 2), fmt(s["max_C"], 2),
                fmt(s["spread_C"], 2)))
        lines.append("")

    energy = checks.get("energy", {})
    if energy:
        lines += ["## Energy balance", "",
                  "Heat in {} W, taken by the circuits {} W ({}), natural convection {} W.".format(
                      fmt(energy.get("heat_in_W")), fmt(energy.get("heat_out_channels_W")),
                      "{:.0%}".format(energy["channel_fraction"]) if energy.get("channel_fraction") else "-",
                      fmt(energy.get("residual_natural_convection_W"))), ""]

    criteria = checks.get("criteria_meeting_2026_10_16", {})
    if criteria:
        lines += ["## Criteria (meeting of 16 Oct 2026)", ""]
        lines += ["- {}: {}".format(key, "pass" if value else "fail") for key, value in criteria.items()]
        lines.append("")

    timings = results.get("timings_s", {})
    if timings:
        lines += ["## Times", ""]
        lines += ["- {}: {:.0f} s".format(key, value) for key, value in timings.items()]
        lines.append("")
    return "\n".join(lines)


def export(simulation_dir, results_dir):
    """Write resultados/<run>/ from simulacoes/<run>/; returns the results folder."""
    simulation_dir, results_dir = Path(simulation_dir), Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    for source, target in COPIES.items():
        if (simulation_dir / source).exists():
            shutil.copy2(simulation_dir / source, results_dir / target)
    for drawing in sorted(simulation_dir.glob("*.igs")):
        shutil.copy2(drawing, results_dir / drawing.name)
    for table in sorted(simulation_dir.glob("T_*.txt")) + sorted(simulation_dir.glob("THF_*.txt")):
        node_table_to_csv(table, results_dir / (table.stem + ".csv"))
    results_file = simulation_dir / "results.json"
    if results_file.exists():
        results = json.loads(results_file.read_text(encoding="utf-8"))
        (results_dir / "summary.md").write_text(summary_markdown(results, simulation_dir.name),
                                                encoding="utf-8")
    return results_dir


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sim = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parents[2] / "resultados" / sim.name
    print(export(sim, out))
