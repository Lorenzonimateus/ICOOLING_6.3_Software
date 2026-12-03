"""Run a SpaceClaim script headless on one document and print its JSON output.

The script receives the document in ICOOLING_SC_DOC and must write JSON to the
file named in ICOOLING_SC_OUT (see codigo/geometria/sc_build_cht.py). SpaceClaim is ended if it
does not exit by itself.

Usage:
    python codigo/geometria/sc_run.py <script.py> <document> <output.json> [timeout s]
"""

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pyansys"))
import common  # noqa: E402
common.add_paths()
ROOT = common.CODE  # the code folder (codigo)
SPACECLAIM = common.spaceclaim_exe()


def run(script, document, output, timeout=240):
    output = Path(output).resolve()
    output.unlink(missing_ok=True)
    env = {**os.environ, "ICOOLING_SC_DOC": str(Path(document).resolve()), "ICOOLING_SC_OUT": str(output)}
    cmd = [str(SPACECLAIM), "/RunScript={}".format(Path(script).resolve()), "/ScriptAPI=252",
           "/Headless=True", "/Splash=False", "/Welcome=False", "/ExitAfterScript=True"]
    process = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
    return json.loads(output.read_text()) if output.exists() else None


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    result = run(sys.argv[1], sys.argv[2], sys.argv[3],
                 int(sys.argv[4]) if len(sys.argv) > 4 else 240)
    print(json.dumps(result, indent=1))
