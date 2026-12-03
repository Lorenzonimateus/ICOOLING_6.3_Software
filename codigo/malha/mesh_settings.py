"""Mesh settings of the PyMechanical and PyFluent analyses.

PyMechanical: the element size is the "Thermal analysis mesh size [m]"
of the start window; codigo/solver/template_thermic_simulation.py meshes the mould
with it (quadratic elements) before solving.

PyFluent: codigo/solver/fluent_mesh_solve.py (mesh) meshes in Fluent meshing,
watertight workflow, with the sizes below. They match the Mechanical mesh of
the PyMechanical analysis: 8 mm, refined to 2 mm on curvature.
"""

# Surface mesh sizes in mm and curvature normal angle in degrees.
FLUENT_SIZES = {"min_size": 2.0, "max_size": 8.0, "curvature_angle": 18}

# Volume fill of each PyFluent case: steel only as Mechanical (tetrahedra),
# steel and water with boundary layers in the water (poly-hexcore).
FLUENT_FILL = {"steel": "tetrahedral", "water": "poly-hexcore"}
