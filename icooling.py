"""iCOOLING 6.3: start window of the thermal analysis.

Asks for the mould CAD, the boundary conditions of the thermal analysis and
the analysis (PyMechanical, PyFluent steel only or PyFluent with water), and runs
codigo/pyansys/run_thermal.py with them. The cooling circuits are read from the
CAD (inlets marked in the CAD) unless circuit drawings are given. The log of the
run is shown in the window and the main results at the end.

Folders: the moulds go in geometria/<mould>/, what Ansys writes goes to
simulacoes/<run>/ and the result files to resultados/<run>/. The case that was
run is saved in both as case.toml.

Usage:
    python icooling.py [case.toml]

Without a case file the window opens with the default values of
codigo/default_case.toml. A case file runs without the window too:
    python codigo/pyansys/run_thermal.py <case.toml> --mechanical
"""

import datetime
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import tomllib
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

ROOT = Path(__file__).resolve().parent
GEOMETRY = ROOT / "geometria"
# default values of the window, shipped with the code
DEFAULT_CASE = ROOT / "codigo" / "default_case.toml"

# (section, key, label, kind)
FILES = [
    ("paths", "cad", "Mold file:", "file"),
    ("paths", "core_iges", "Core cooling circuit file (optional, otherwise read from the CAD):", "drawing"),
    ("paths", "cavity_iges", "Cavity cooling circuit file (optional, otherwise read from the CAD):", "drawing"),
    ("paths", "materials", "Material database file:", "file"),
    ("ansys", "root", "Ansys installation folder (v252):", "folder"),
]
# fixed folders of the software (kept from a case file that names others)
FOLDERS = {"simulations": "simulacoes", "results": "resultados"}
DRAWINGS = {("paths", "core_iges"), ("paths", "cavity_iges")}
CONDITIONS = [
    ("water_temperature_c", "Cooling fluid input temperature [C]:"),
    ("flow_rate_l_min", "Total fluid flowrate [L/min]:"),
    ("injection_temperature_c", "Plastic injection temperature [C]:"),
    ("ejection_temperature_c", "Part ejection temperature [C]:"),
    ("cp_plastic_j_kg_k", "Plastic specific heat at constant pressure [J/kg.K]:"),
    ("cp_fluid_j_kg_k", "Cooling fluid specific heat at constant pressure [J/kg.K]:"),
    ("fluid_density_kg_m3", "Density of the cooling fluid [kg/m³]:"),
    ("cooling_time_s", "Initial cooling time [s]:"),
    ("part_mass_kg", "Mass of the plastic part [kg]:"),
    ("room_temperature_c", "Room temperature [C]:"),
    ("mould_temperature_c", "Mold temperature [C]:"),
    ("mesh_m", "Thermal analysis mesh size [m]:"),
    ("node_search_radius", "Node search radius:"),
]
ANALYSES = [
    ("--mechanical", "PyMechanical: steel, convection coefficient h on the channel walls"),
    ("--fluent-steel", "PyFluent, steel only: steel, convection coefficient h on the channel walls"),
    ("--fluent-water", "PyFluent with water: steel and the water flow of the circuits solved"),
]


def load_case(path):
    with open(path, "rb") as handle:
        return tomllib.load(handle)


def toml_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    return json.dumps(str(value), ensure_ascii=False)


def write_case(cfg, path):
    """Write the case as TOML (flat sections of strings, numbers and booleans)."""
    lines = ["# Case written by icooling.py on {}".format(
        datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))]
    for section, values in cfg.items():
        lines += ["", "[{}]".format(section)]
        lines += ["{} = {}".format(key, toml_value(value)) for key, value in values.items()]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def relative(path):
    """A path inside the software folder is stored relative to it."""
    path = Path(path)
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def absolute(path):
    path = Path(path)
    return path if path.is_absolute() else ROOT / path


class StartWindow(tk.Tk):

    def __init__(self, case_path):
        super().__init__()
        self.title("iCOOLING 6.3: thermal analysis inputs")
        self.geometry("900x980")
        self.minsize(700, 600)
        self.process = None
        self.messages = queue.Queue()
        self.entries = {}
        self.build()
        self.fill(load_case(case_path))
        self.after(200, self.poll_messages)

    # layout
    def build(self):
        files = ttk.LabelFrame(self, text="Files")
        files.pack(fill="x", padx=8, pady=4)
        for row, (section, key, label, kind) in enumerate(FILES):
            ttk.Label(files, text=label).grid(row=row, column=0, sticky="w", padx=4, pady=2)
            entry = ttk.Entry(files, width=70)
            entry.grid(row=row, column=1, sticky="we", padx=4)
            ttk.Button(files, text="...", width=3,
                       command=lambda e=entry, k=kind: self.browse(e, k)).grid(row=row, column=2)
            self.entries[(section, key)] = entry
        files.columnconfigure(1, weight=1)

        conditions = ttk.LabelFrame(self, text="Boundary conditions and process")
        conditions.pack(fill="x", padx=8, pady=4)
        for row, (key, label) in enumerate(CONDITIONS):
            ttk.Label(conditions, text=label).grid(row=row, column=0, sticky="w", padx=4, pady=1)
            entry = ttk.Entry(conditions, width=14)
            entry.grid(row=row, column=1, sticky="w", padx=4)
            self.entries[("window", key)] = entry

        options = ttk.LabelFrame(self, text="Analysis and options")
        options.pack(fill="x", padx=8, pady=4)
        self.analysis = tk.StringVar(value=ANALYSES[0][0])
        for row, (flag, label) in enumerate(ANALYSES):
            ttk.Radiobutton(options, text=label, value=flag, variable=self.analysis).grid(
                row=row, column=0, columnspan=3, sticky="w", padx=4)
        ttk.Label(options, text="Run name (empty: the mould file name):").grid(row=4, column=0, sticky="w", padx=4)
        self.name = ttk.Entry(options, width=30)
        self.name.grid(row=4, column=1, sticky="w", padx=4)
        ttk.Label(options, text="Maximum time of each Ansys stage [s]:").grid(row=5, column=0, sticky="w", padx=4)
        self.timeout = ttk.Entry(options, width=10)
        self.timeout.grid(row=5, column=1, sticky="w", padx=4)

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", padx=8, pady=4)
        ttk.Button(buttons, text="Load case file", command=self.load).pack(side="left")
        ttk.Button(buttons, text="Save case file", command=self.save).pack(side="left", padx=4)
        self.run_button = ttk.Button(buttons, text="Submit thermal analysis", command=self.run)
        self.run_button.pack(side="right")

        self.log = scrolledtext.ScrolledText(self, height=16, font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, padx=8, pady=4)

    def browse(self, entry, kind):
        path = filedialog.askdirectory() if kind == "folder" else filedialog.askopenfilename(initialdir=GEOMETRY)
        if path:
            entry.delete(0, "end")
            entry.insert(0, relative(path))

    # case file <-> window
    def fill(self, cfg):
        for (section, key), entry in self.entries.items():
            entry.delete(0, "end")
            entry.insert(0, str(cfg.get(section, {}).get(key, "")))
        run = cfg.get("run", {})
        self.name.delete(0, "end")
        self.name.insert(0, run.get("name", ""))
        self.timeout.delete(0, "end")
        self.timeout.insert(0, str(run.get("timeout_s", 3600)))
        self.case = cfg

    def collect(self):
        """The case from the window; raises ValueError with the field at fault."""
        cfg = {"ansys": {}, "paths": {}, "window": {}, "run": {}}
        if "python" in self.case:
            cfg["python"] = dict(self.case["python"])
        for (section, key), entry in self.entries.items():
            text = entry.get().strip()
            if section == "window":
                try:
                    cfg[section][key] = float(text.replace(",", "."))
                except ValueError:
                    raise ValueError("Not a number: " + dict(CONDITIONS)[key]) from None
            elif text:
                cfg[section][key] = text
            elif (section, key) not in DRAWINGS:
                raise ValueError("Missing: " + next(f[2] for f in FILES if f[:2] == (section, key)))
        for key, folder in FOLDERS.items():
            cfg["paths"][key] = self.case.get("paths", {}).get(key, folder)
        if len([key for _, key in DRAWINGS if key in cfg["paths"]]) == 1:
            raise ValueError("Give both circuit files, or leave both empty to draw them from the CAD.")
        for section, key, label, kind in FILES:
            if kind in ("file", "drawing") and key in cfg[section] and not absolute(cfg[section][key]).is_file():
                raise ValueError("File not found: {} {}".format(label, cfg[section][key]))
        name = self.name.get().strip() or Path(cfg["paths"]["cad"]).stem
        try:
            timeout = float(self.timeout.get())
        except ValueError:
            raise ValueError("Not a number: maximum time of each Ansys stage") from None
        cfg["run"] = {"name": name, "timeout_s": timeout}
        if self.analysis.get() == "--fluent-water" and any(key in cfg["paths"] for _, key in DRAWINGS):
            raise ValueError("PyFluent with water builds the water from the drillings read in the CAD: "
                             "leave the circuit files empty.")
        return cfg

    def load(self):
        path = filedialog.askopenfilename(initialdir=GEOMETRY, filetypes=[("Case file", "*.toml")])
        if path:
            self.fill(load_case(path))

    def save(self):
        try:
            cfg = self.collect()
        except ValueError as error:
            messagebox.showerror("iCOOLING", str(error))
            return
        path = filedialog.asksaveasfilename(initialdir=GEOMETRY, defaultextension=".toml",
                                            filetypes=[("Case file", "*.toml")])
        if path:
            write_case(cfg, path)

    # run
    def run(self):
        if self.process is not None:
            return
        try:
            cfg = self.collect()
        except ValueError as error:
            messagebox.showerror("iCOOLING", str(error))
            return
        # run_thermal copies the case into the run folders as case.toml; this
        # file only passes it on
        case_file = Path(tempfile.mkdtemp(prefix="icooling_")) / "case.toml"
        write_case(cfg, case_file)
        command = [sys.executable, "-u", str(ROOT / "codigo" / "pyansys" / "run_thermal.py"),
                   str(case_file), self.analysis.get()]
        self.write("Running: {}\n".format(" ".join(command)))
        self.run_button.state(["disabled"])
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        self.process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                        errors="replace", env=env)
        threading.Thread(target=self.read_output, daemon=True).start()

    def read_output(self):
        results_folder = None
        for line in self.process.stdout:
            if "Result files: " in line:
                results_folder = line.split("Result files: ", 1)[1].strip()
            self.messages.put(line)
        code = self.process.wait()
        self.messages.put(("done", code, results_folder))

    def poll_messages(self):
        while not self.messages.empty():
            message = self.messages.get()
            if isinstance(message, tuple):
                self.finished(*message[1:])
            else:
                self.write(message)
        self.after(200, self.poll_messages)

    def finished(self, code, results_folder):
        self.process = None
        self.run_button.state(["!disabled"])
        self.write("\nFinished with code {} ({}).\n".format(code, "completed" if code == 0 else "failed"))
        if results_folder:
            self.write(summary_text(Path(results_folder)))

    def write(self, text):
        self.log.insert("end", text)
        self.log.see("end")


def summary_text(results_folder):
    """Main results of a run, from resultados/<run>/results.json."""
    path = results_folder / "results.json"
    if not path.exists():
        return "No results.json in {}\n".format(results_folder)
    results = json.loads(path.read_text(encoding="utf-8"))
    checks = results.get("checks", {})
    lines = ["Results (summary.md and CSV tables in {}):".format(results_folder)]
    for zone, s in checks.get("surfaces", {}).items():
        lines.append("  {} molding surface: mean {:.1f} C, min {:.1f} C, max {:.1f} C".format(
            zone, s["mean_C"], s["min_C"], s["max_C"]))
    energy = checks.get("energy", {})
    if energy.get("heat_in_W"):
        lines.append("  heat in {:.1f} W, taken by the circuits {:.1f} W ({:.0%})".format(
            energy["heat_in_W"], energy["heat_out_channels_W"], energy["channel_fraction"]))
    for key, value in checks.get("criteria_meeting_2026_10_16", {}).items():
        lines.append("  {}: {}".format(key, "pass" if value else "FAIL"))
    lines.append("  total time {:.0f} s".format(results.get("timings_s", {}).get("total_s", 0)))
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    StartWindow(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CASE).mainloop()
