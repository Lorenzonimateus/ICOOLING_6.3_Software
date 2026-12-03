"""Cleaning of the mould CAD before the simulation, run in SpaceClaim headless.

The cleaning (codigo/limpeza/geom_preprocess4.py) opens the mould CAD,
suppresses every body whose component is not in the list of parts to simulate
(Simoldes part names: guides, bushings, mechanical, hydraulic and pneumatic
movements, extraction parts and the like are left out) or lies outside the
zone asked for (cavity, core or all), and creates the named selections of the
boundary conditions (pressure, fixed support on the clamp plate, remote force).
Every analysis runs it first, through codigo/geometria/run_surface_selection.py,
before the thermal faces are selected; this script runs it alone and reports
the errors.

The script is wrapped so that a traceback is written to a JSON report.

Usage:
    python codigo/limpeza/clean_mould.py <cad file> <output dir> [zone] [script api]

zone is cavity, core or all (default cavity). script api defaults to 252.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pyansys"))
import common  # noqa: E402
common.add_paths()
ROOT = common.CODE  # the code folder (codigo)
SPACECLAIM = common.spaceclaim_exe()
RUN_CALL = {"cavity": "run100", "core": "run200", "all": "runall"}

WRAPPER_HEAD = '''# encoding: utf-8
import json
import traceback

_report = {"ok": False, "error": "", "bodies": [], "named_selections": []}
try:
'''

WRAPPER_TAIL = '''
    _report["ok"] = True
except:
    _report["error"] = traceback.format_exc()
try:
    _report["bodies"] = [b.Parent.GetName() + "/" + b.GetName()
                         for b in GetRootPart().GetAllBodies() if not b.IsSuppressed]
    _report["named_selections"] = [g.GetName() for g in GetActiveWindow().Groups]
except:
    _report["inspection_error"] = traceback.format_exc()
with open(r"@REPORT@", "w") as _handle:
    json.dump(_report, _handle, indent=2)
'''


def wrap(code, report):
    """Indent the script into a try block.

    The code has to stay in the main script: SpaceClaim resolves methods such as
    GetAllBodies only there, not in code run through exec.
    """
    body = "\n".join("    " + line if line.strip() else "" for line in code.splitlines())
    return WRAPPER_HEAD + body + WRAPPER_TAIL.replace("@REPORT@", str(report))


def build_script(cad, case_dir, zone, symmetry=False, sym_axis="x"):
    """The cleaning script with the mould, folder, zone and options of this run."""
    scope = {}
    exec((ROOT / "limpeza" / "geom_preprocess4.py").read_text(encoding="utf-8"), scope)
    lines = scope["cmd_geom"].splitlines()
    for i, line in enumerate(lines):
        if line.startswith("MOLDPATH"):
            lines[i] = 'MOLDPATH = "{}"'.format(cad.as_posix())
        if line.startswith("MOLDNAME"):
            lines[i] = 'MOLDNAME = "{}"'.format(cad.stem)
        if line.startswith("CASEPATH"):
            lines[i] = 'CASEPATH = "{}"'.format(case_dir.as_posix())
        if line.startswith("FINAL"):
            lines[i] = "FINAL = False"
        if line.startswith("SYMMETRY"):
            lines[i] = "SYMMETRY = {}".format(symmetry)
        if line.startswith("SYM_AXIS"):
            lines[i] = 'SYM_AXIS = "{}"'.format(sym_axis)
        if line.startswith("PLATE"):
            # no injection plate is drawn
            lines[i] = "PLATE = False"
        if line.startswith("run"):
            lines[i] = "{}(MOLDPATH, MOLDNAME, FINAL, CASEPATH, SYMMETRY)".format(RUN_CALL[zone])
    return "\n".join(lines)


def main(cad, out_dir, zone="cavity", api="252"):
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    cad = Path(shutil.copy2(cad, out_dir))
    report = out_dir / "spaceclaim_report_{}.json".format(zone)
    wrapper = out_dir / "run_{}.py".format(zone)
    wrapper.write_text(wrap(build_script(cad, out_dir, zone), report),
                       encoding="utf-8")
    report.unlink(missing_ok=True)

    cmd = [str(SPACECLAIM), "/RunScript={}".format(wrapper), "/ScriptAPI={}".format(api),
           "/Headless=True", "/Splash=False", "/Welcome=False", "/ExitAfterScript=True"]
    subprocess.run(cmd, cwd=out_dir, timeout=600, check=False)
    if not report.exists():
        print("SpaceClaim finished without writing its report: the script did not run.")
        return 1
    result = json.loads(report.read_text())
    print("ok:", result["ok"])
    print("bodies:", result["bodies"])
    print("named selections:", result["named_selections"])
    if result.get("error"):
        print(result["error"])
    if result.get("inspection_error"):
        print(result["inspection_error"])
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    sys.exit(main(*sys.argv[1:5]))
