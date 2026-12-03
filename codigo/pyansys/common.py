"""Paths, Ansys installation and console log shared by every part of the software.

Folders: the code is in codigo/ (CODE); the user's folders are at the root of
the software (ROOT): geometria/ (moulds, circuit files, case files and
materials), simulacoes/ (what Ansys writes for each run) and resultados/ (the
result files of each run).

Each script adds this folder to sys.path, imports this module and calls
add_paths(), so that the modules of codigo/geometria, malha, solver, python and
pyansys import each other by name.

Ansys installation: C:/Program Files/ANSYS Inc/v252 unless the environment
variable ICOOLING_ANSYS_ROOT names another folder (run_thermal.py sets it from
the [ansys] root of the case file, so its child processes use the same one).

Python with ansys-fluent-core (PyFluent analyses): ICOOLING_FLUENT_PYTHON, else the
[python] fluent entry of the case file, else .venv_fluent in the software
folder (root), else the Python running this script.
"""

import datetime
import os
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = CODE.parent
USER_GEOMETRY = ROOT / "geometria"
SIMULATIONS = ROOT / "simulacoes"
RESULTS = ROOT / "resultados"
FOLDERS = ("python", "limpeza", "geometria", "malha", "solver", "pyansys")
DEFAULT_ANSYS_ROOT = "C:/Program Files/ANSYS Inc/v252"


def add_paths():
    for folder in FOLDERS:
        path = str(CODE / folder)
        if path not in sys.path:
            sys.path.insert(0, path)


def ansys_root():
    return Path(os.environ.get("ICOOLING_ANSYS_ROOT", DEFAULT_ANSYS_ROOT))


def spaceclaim_exe():
    return ansys_root() / "scdm" / "SpaceClaim.exe"


def fluent_python(cfg=None):
    """Python interpreter that has ansys-fluent-core."""
    candidates = [os.environ.get("ICOOLING_FLUENT_PYTHON"),
                  (cfg or {}).get("python", {}).get("fluent")]
    for candidate in candidates:
        if candidate:
            return Path(resolve(candidate))
    venv = ROOT / ".venv_fluent" / "Scripts" / "python.exe"
    return venv if venv.exists() else Path(sys.executable)


def resolve(path):
    """A path of a case file: absolute, or relative to the software folder (root)."""
    path = Path(path)
    return path if path.is_absolute() else ROOT / path


class ConsoleInterface:
    """Receives the log of a run: printed, and written to run.log."""

    def __init__(self, log_path):
        self.log_path = log_path
        self.lines = []

    def log(self, string):
        stamp = datetime.datetime.now().strftime("%H:%M:%S")
        line = "[{}] {}".format(stamp, string)
        self.lines.append(line)
        print(line, flush=True)
        with open(self.log_path, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def request_approval(self, text):
        self.log("Approval requested and granted automatically: {}".format(text))
        return True
