"""Run the CAD cleaning (codigo/limpeza/) and the thermal surface selection in SpaceClaim.

Both scripts are built with the circuits of the run (Circuit_data), run one
after the other in a headless SpaceClaim, and a JSON report lists the named
selections with their number of faces and area; an exception is written to
the report.

Usage:
    python codigo/geometria/run_surface_selection.py <cad file> <circuit_data.txt> <output dir> [timeout s]


circuit_data.txt is the file written by codigo/pyansys/run_thermal.py (str of the
IronPython circuits, mm).
"""

import ast
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pyansys"))
import common  # noqa: E402
common.add_paths()
ROOT = common.CODE  # the code folder (codigo)
from clean_mould import SPACECLAIM, WRAPPER_HEAD, build_script  # noqa: E402

TAIL = '''
    _report["ok"] = True
except:
    _report["error"] = traceback.format_exc()
try:
    _report["bodies"] = [b.Parent.GetName() + "/" + b.GetName()
                         for b in GetRootPart().GetAllBodies() if not b.IsSuppressed]
    for _g in GetActiveWindow().Groups:
        _entry = {"name": _g.GetName()}
        try:
            _faces = [m for m in _g.Members]
            _entry["members"] = len(_faces)
            _entry["area_mm2"] = round(sum(f.Area for f in _faces) * 1e6, 2)
        except:
            _entry["members_error"] = traceback.format_exc().splitlines()[-1]
        _report["named_selections"].append(_entry)
except:
    _report["inspection_error"] = traceback.format_exc()
# The document with the thermal named selections, imported by Mechanical or Fluent.
try:
    DocumentSave.Execute(r"@SELECTED@")
    _report["saved_with_selections"] = r"@SELECTED@"
except:
    _report["save_error"] = traceback.format_exc()
with open(r"@REPORT@", "w") as _handle:
    json.dump(_report, _handle, indent=1)
'''


def surface_selection_script(circuit_data):
    scope = {}
    exec((ROOT / "geometria" / "template_surface_selection.py").read_text(encoding="utf-8"), scope)
    lines = scope["template_surface_selection"].splitlines()
    for i, line in enumerate(lines):
        if line.startswith("Circuit_data"):
            # The task goes through JSON on its way to the extension: integer
            # keys become strings and tuples lists, as here.
            lines[i] = "Circuit_data = {}".format(json.loads(json.dumps(circuit_data)))
    return "\n".join(lines)


def main(cad, circuit_file, out_dir, timeout=3600):
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    cad = Path(shutil.copy2(cad, out_dir))
    circuit_data = ast.literal_eval(Path(circuit_file).read_text())
    code = build_script(cad, out_dir, "all") + "\n" + surface_selection_script(circuit_data)
    report = out_dir / "surface_selection_report.json"
    body = "\n".join("    " + line if line.strip() else "" for line in code.splitlines())
    wrapper = out_dir / "run_surface_selection.py"
    wrapper.write_text(WRAPPER_HEAD + body + TAIL.replace("@REPORT@", str(report)).replace("@SELECTED@", str(out_dir / (cad.stem + "_selected.scdocx"))), encoding="utf-8")
    report.unlink(missing_ok=True)
    cmd = [str(SPACECLAIM), "/RunScript={}".format(wrapper), "/ScriptAPI=252",
           "/Headless=True", "/Splash=False", "/Welcome=False", "/ExitAfterScript=True"]
    subprocess.run(cmd, cwd=out_dir, timeout=float(timeout), check=False)
    if not report.exists():
        print("SpaceClaim finished without writing its report: the script did not run.")
        return 1
    result = json.loads(report.read_text())
    print(json.dumps(result, indent=1))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    sys.exit(main(*sys.argv[1:5]))
