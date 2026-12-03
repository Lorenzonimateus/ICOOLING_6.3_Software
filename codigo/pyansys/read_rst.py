"""Print the main figures of one or more Mechanical result files (file.rst).

Uses DPF from the local Ansys installation, which also reads the compressed
result files of older Ansys versions.

Usage:
    python codigo/pyansys/read_rst.py <file.rst> [<file.rst> ...]
"""

import sys

import numpy as np
from ansys.dpf import core as dpf


def summarise(path):
    model = dpf.Model(path)
    mesh = model.metadata.meshed_region
    times = model.metadata.time_freq_support.time_frequencies.data
    last = len(times)
    displacement = model.results.displacement(time_scoping=[last]).outputs.fields_container()[0]
    u = displacement.data
    unit_system = model.metadata.result_info.unit_system
    available = [r.name for r in model.metadata.result_info.available_results]
    if "stress" in available:
        operator = dpf.operators.result.stress_von_mises(
            data_sources=model.metadata.data_sources, time_scoping=[last])
        stress = operator.outputs.fields_container()[0]
        max_stress, stress_unit = float(stress.data.max()), stress.unit
    else:
        # Some result files were written without element results.
        max_stress, stress_unit = None, "not stored"
    return {
        "results stored": ", ".join(available),
        "nodes": mesh.nodes.n_nodes,
        "elements": mesh.elements.n_elements,
        "load steps": [float(t) for t in times],
        "unit system": unit_system,
        "max |u|": float(np.linalg.norm(u, axis=1).max()),
        "uz min": float(u[:, 2].min()),
        "uz max": float(u[:, 2].max()),
        "max von Mises": max_stress,
        "units": "{} / {}".format(displacement.unit, stress_unit),
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for path in sys.argv[1:]:
        print(path)
        for key, value in summarise(path).items():
            print("   {:14s} {}".format(key, value))
