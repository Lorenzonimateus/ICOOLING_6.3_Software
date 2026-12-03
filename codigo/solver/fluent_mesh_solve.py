"""Fluent meshing and solver of the PyFluent analyses (called by codigo/solver/fluent_water_bodies.py and codigo/solver/fluent_thermal.py).

mesh:  Fluent meshing, watertight geometry workflow on mould_water.scdoc: water
       bodies as fluid regions, plates as solid regions, shared topology,
       boundary layers in the water, poly-hexcore volume mesh. Saves the mesh.
solve: Fluent solver on that mesh: steel and water with the model values,
       k-omega SST, energy; mass flow inlets at 20 C with the model flow of
       each circuit, pressure outlets; heat flow on the molding surfaces as a
       uniform flux; natural convection 25 W/(m2 K) at room temperature.
       Reports: mean temperature of the molding surfaces, heat taken by each
       circuit, outlet water temperature, mean wall heat transfer coefficient.
"""
import itertools
import json
import time
from pathlib import Path

PROCESSES = 16
# Fluent is started in out_dir and given bare file names: it cuts a path at its
# first dot (C:\Users\first.last\... became C:\Users.msh.h5).
VERSION = "25.2.0"
WATER = {"density": 997.0, "cp": 4180.0, "k": 0.598, "mu": 0.001}
STEEL = {"density": 7850.0, "cp": 434.0, "k": 60.5}
H_NATURAL = 25.0
# Core_molding_surface and Cavity_molding_surface of the face selection
# (simulacoes/surface_sel_20261028_fixed/surface_selection_report.json)
MOLDING_AREA_M2 = {"core": 6960.0e-6, "cavity": 12000.0e-6}


def load_task(source):
    """Task values (inputs, flow_l_min, convection_W_m2K, heat_W): a JSON file, or a
    run folder with its results.json."""
    source = Path(source)
    path = source if source.is_file() else source / "results.json"
    return json.loads(path.read_text(encoding="utf-8"))


def wait_for_fluent_exit(timeout=120):
    """Fluent processes take about 20 s to end after exit(); launching the next
    session before that finds its CFD licence still taken ("Unexpected license")."""
    import subprocess
    t0 = time.time()
    while time.time() - t0 < timeout:
        tasks = subprocess.run(["tasklist"], capture_output=True, text=True).stdout.lower()
        if not any(p in tasks for p in ("cx2520", "fl2520", "fl_mpi2520")):
            return time.time() - t0
        time.sleep(2)
    return time.time() - t0


def log(report, key, value):
    report.setdefault("log", []).append("{}: {}".format(key, value))
    print(key, value, flush=True)


def mesh(out_dir, report, geometry="mould_water.scdoc", name="mould_water", min_size=0.6, max_size=8.0,
         fill="poly-hexcore", layers=5, solid_only=False, curvature_angle=12):
    """Watertight workflow; solid_only meshes the plates alone (no water), for the
    steel only case with the model h on the channel walls."""
    import ansys.fluent.core as pyfluent
    t0 = time.time()
    meshing = pyfluent.launch_fluent(mode="meshing", precision="double", processor_count=PROCESSES,
                                     product_version=VERSION, cwd=str(out_dir), start_timeout=600,
                                     ui_mode="no_gui")
    report["timings_s"]["start_meshing"] = time.time() - t0
    report["mesh_controls"] = {"min_mm": min_size, "max_mm": max_size, "fill": fill,
                               "layers": 0 if solid_only else layers}
    try:
        wf = meshing.workflow
        wf.InitializeWorkflow(WorkflowType="Watertight Geometry")
        t = time.time()
        task = wf.TaskObject["Import Geometry"]
        task.Arguments.set_state({"FileName": str(out_dir / geometry), "LengthUnit": "mm"})
        task.Execute()
        report["timings_s"]["import"] = time.time() - t

        t = time.time()
        task = wf.TaskObject["Generate the Surface Mesh"]
        task.Arguments.set_state({"CFDSurfaceMeshControls": {"MinSize": min_size, "MaxSize": max_size,
                                                             "SizeFunctions": "Curvature",
                                                             "CurvatureNormalAngle": curvature_angle}})
        task.Execute()
        task = wf.TaskObject["Describe Geometry"]
        task.UpdateChildTasks(SetupTypeChanged=False)
        setup_type = "The geometry consists of only solid regions" if solid_only else \
            "The geometry consists of both fluid and solid regions and/or voids"
        task.Arguments.set_state({"SetupType": setup_type, "InvokeShareTopology": "Yes", "WallToInternal": "No"})
        task.UpdateChildTasks(SetupTypeChanged=True)
        task.Execute()
        wf.TaskObject["Apply Share Topology"].Execute()
        wf.TaskObject["Update Boundaries"].Execute()
        if not solid_only:
            wf.TaskObject["Create Regions"].Execute()
        task = wf.TaskObject["Update Regions"]
        state = task.Arguments.get_state()
        log(report, "regions", state)
        names = list(state.get("OldRegionNameList") or state.get("RegionNameList") or [])
        types = ["fluid" if n.startswith("water") else "solid" for n in names]
        if names:
            task.Arguments.set_state({"OldRegionNameList": names,
                                      "OldRegionTypeList": state.get("OldRegionTypeList", types),
                                      "RegionNameList": names, "RegionTypeList": types})
        task.Execute()
        if not solid_only:
            task = wf.TaskObject["Add Boundary Layers"]
            task.Arguments.set_state({"NumberOfLayers": layers, "OffsetMethodType": "smooth-transition",
                                      "TransitionRatio": 0.272, "Rate": 1.2})
            task.Execute()
        task = wf.TaskObject["Generate the Volume Mesh"]
        controls = {"HexMaxCellLength": max_size} if fill == "poly-hexcore" else {}
        task.Arguments.set_state({"VolumeFill": fill, "VolumeFillControls": controls} if controls
                                 else {"VolumeFill": fill})
        task.Execute()
        report["timings_s"]["mesh"] = time.time() - t
        meshing.tui.file.write_mesh(name + ".msh.h5")
    finally:
        meshing.exit()
        report["timings_s"]["wait_meshing_exit"] = wait_for_fluent_exit()


def solve(run_dir, out_dir, report, name="mould_water", iterations=600, expected_areas=None,
          until_closed=False, node_tables_dir=None):
    """until_closed: iterate in chunks until the energy balance closes (see
    iterate_until_closed) instead of a fixed number of iterations.
    node_tables_dir: write the molding surface temperatures per node there, in
    Mechanical's format (export_node_temperatures)."""
    import ansys.fluent.core as pyfluent
    wb = load_task(run_dir)
    inputs = wb["inputs"]
    t0 = time.time()
    # Intel MPI: the default on this machine is MS-MPI, and the solver aborted
    # with it on start ("Failed to construct hwtree for collect command");
    # the solver runs here with -mpi=intel.
    solver = pyfluent.launch_fluent(mode="solver", precision="double", processor_count=PROCESSES,
                                    product_version=VERSION, cwd=str(out_dir), start_timeout=300,
                                    ui_mode="no_gui", additional_arguments="-mpi=intel")
    report["timings_s"]["start_solver"] = time.time() - t0
    try:
        solver.settings.file.read_mesh(file_name=name + ".msh.h5")
        setup = solver.settings.setup
        setup.models.energy.enabled = True
        setup.models.viscous.model = "k-omega"
        setup.models.viscous.k_omega_model = "sst"

        mats = setup.materials
        mats.database.copy_by_name(type="fluid", name="water-liquid")
        water = mats.fluid["water-liquid"]
        water.density.value = WATER["density"]
        water.specific_heat.value = WATER["cp"]
        water.thermal_conductivity.value = WATER["k"]
        water.viscosity.value = WATER["mu"]
        mats.database.copy_by_name(type="solid", name="steel")
        steel = mats.solid["steel"]
        steel.density.value = STEEL["density"]
        steel.specific_heat.value = STEEL["cp"]
        steel.thermal_conductivity.value = STEEL["k"]

        czc = setup.cell_zone_conditions
        zones = {"fluid": list(czc.fluid.keys()), "solid": list(czc.solid.keys())}
        log(report, "cell zones", zones)
        for z in zones["fluid"]:
            czc.fluid[z].general.material = "water-liquid"
        for z in zones["solid"]:
            czc.solid[z].general.material = "steel"

        bcs = setup.boundary_conditions
        walls = list(bcs.wall.keys())
        log(report, "walls", walls)
        log(report, "other boundaries", {k: list(getattr(bcs, k).keys())
                                         for k in ("velocity_inlet", "pressure_outlet", "mass_flow_inlet")
                                         if hasattr(bcs, k)})
        t_water = inputs["water_temperature_c"] + 273.15
        rho = WATER["density"]
        for n, q in wb["flow_l_min"].items():
            inlet, outlet = "inlet_" + n, "outlet_" + n
            bcs.set_zone_type(zone_list=[inlet], new_type="mass-flow-inlet")
            bcs.set_zone_type(zone_list=[outlet], new_type="pressure-outlet")
            mfi = bcs.mass_flow_inlet[inlet]
            mfi.momentum.mass_flow_rate.value = q / 60000.0 * rho
            mfi.thermal.total_temperature.value = t_water
            mfi.turbulence.turbulent_intensity = 0.05
            bcs.pressure_outlet[outlet].thermal.backflow_total_temperature.value = t_water
        areas = molding_walls(solver, walls, report, expected_areas)
        for zone, (faces, area) in areas.items():
            for f in faces:
                bcs.wall[f].thermal.thermal_condition = "Heat Flux"
                bcs.wall[f].thermal.heat_flux.value = wb["heat_W"][zone] / area
        t_room = inputs["room_temperature_c"] + 273.15
        for f in [w for w in walls if w.startswith("natural_convection_surfaces")]:
            bcs.wall[f].thermal.thermal_condition = "Convection"
            bcs.wall[f].thermal.heat_transfer_coeff.value = H_NATURAL
            bcs.wall[f].thermal.free_stream_temp.value = t_room
        report["timings_s"]["read_and_setup"] = time.time() - t0 - report["timings_s"]["start_solver"]

        solver.settings.solution.initialization.hybrid_initialize()
        t = time.time()
        if until_closed:
            iterate_until_closed(solver, wb, areas["core"][0], report)
        else:
            solver.settings.solution.run_calculation.iterate(iter_count=iterations)
        report["timings_s"]["solve"] = time.time() - t
        t = time.time()
        solver.settings.file.write_case_data(file_name=name + ".cas.h5")
        report["timings_s"]["write_case_data"] = time.time() - t
        post(solver, wb, areas, report)
        if node_tables_dir:
            export_node_temperatures(solver, areas, node_tables_dir, report)
    finally:
        report["timings_s"]["solver_total"] = time.time() - t0
        solver.exit()


def molding_walls(solver, walls, report, expected_areas=None):
    """{zone: (walls, area m2)} of the core and cavity molding surfaces.

    Each mesh face keeps one name only, so the core molding faces come out as
    "cavity_molding_surface-<core body>-solid"; the body decides the zone. The
    floor of the cavity pocket beside the core boss (3 600 mm2) gets the same
    name; it faces the closed gap and stays adiabatic, as in Mechanical. The
    subset of walls of the body closest to the selected area is used.
    expected_areas: {zone: m2} of this run's face selection; MOLDING_AREA_M2 if None.
    """
    red = solver.fields.reduction
    areas = {}
    for zone, body in (("core", "_core-solid"), ("cavity", "_cavity-solid")):
        candidates = {w: red.area(locations=[w]) for w in walls
                      if ("molding_surface" in w or "pressure" in w) and body in w}
        log(report, zone + " molding walls m2", candidates)
        expected = (expected_areas or MOLDING_AREA_M2)[zone]
        subsets = [c for k in range(1, len(candidates) + 1)
                   for c in itertools.combinations(sorted(candidates), k)]
        faces = list(min(subsets, key=lambda c: abs(sum(candidates[w] for w in c) - expected))) \
            if subsets else []
        area = sum(candidates[w] for w in faces)
        if abs(area - expected) > 0.05 * expected:
            raise RuntimeError("{} molding area {:.6f} m2 in the mesh, {:.6f} m2 in the selection: {}"
                               .format(zone, area, expected, candidates))
        log(report, zone + " molding walls used", faces)
        areas[zone] = (faces, area)
    report["molding_areas_m2"] = {k: v[1] for k, v in areas.items()}
    return areas


def post(solver, wb, areas, report):
    """Mould temperatures, water balance and wall h of each circuit."""
    red = solver.fields.reduction
    t_in = wb["inputs"]["water_temperature_c"]
    walls = list(solver.settings.setup.boundary_conditions.wall.keys())
    res = {"surfaces": {}, "circuits": {}}
    for zone, (faces, area) in areas.items():
        res["surfaces"][zone] = {
            "mean_C": red.area_average(expression="StaticTemperature", locations=faces) - 273.15,
            "min_C": red.minimum(expression="StaticTemperature", locations=faces) - 273.15,
            "max_C": red.maximum(expression="StaticTemperature", locations=faces) - 273.15}
    heat_out = 0.0
    for n in wb["flow_l_min"]:
        inlet, outlet = "inlet_" + n, "outlet_" + n
        # Solid side of the steel to water interface of this circuit
        wetted = [w for w in walls if w.endswith("-water_" + n)]
        m_in = red.mass_flow_integral(expression="1", locations=[inlet])
        m_out = red.mass_flow_integral(expression="1", locations=[outlet])
        t_out = red.mass_flow_average(expression="StaticTemperature", locations=[outlet]) - 273.15
        heat = abs(m_in) * WATER["cp"] * (t_out - t_in)
        area = red.area(locations=wetted)
        t_wall = red.area_average(expression="StaticTemperature", locations=wetted) - 273.15
        t_bulk = 0.5 * (t_in + t_out)
        res["circuits"][n] = {"mass_in_kg_s": m_in, "mass_out_kg_s": m_out, "T_outlet_C": t_out,
                              "water_rise_C": t_out - t_in, "heat_W": heat, "wetted_area_m2": area,
                              "wall_C": t_wall, "wall_minus_water_C": t_wall - t_bulk,
                              "h_W_m2K": heat / (area * (t_wall - t_bulk)) if t_wall > t_bulk else None,
                              "h_model_W_m2K": wb["convection_W_m2K"][n], "wetted_walls": wetted}
        heat_out += heat
    res["energy"] = energy_balance(solver, wb)
    report["results"] = res
    log(report, "results", res)


def energy_balance(solver, wb):
    """Heat in (molding surfaces) against heat out: heat taken by the water and
    natural convection.

    The water heat is m_out cp (T_out - T_in), relative to the inlet
    temperature. With absolute enthalpies a mass imbalance of 0.4 % already
    reads as about 1 650 W, so the mass imbalance is reported on its own."""
    red = solver.fields.reduction
    walls = list(solver.settings.setup.boundary_conditions.wall.keys())
    t_in = wb["inputs"]["water_temperature_c"] + 273.15
    water, m_in_total, m_out_total = 0.0, 0.0, 0.0
    for n in wb["flow_l_min"]:
        m_in = abs(red.mass_flow_integral(expression="1", locations=["inlet_" + n]))
        m_out = abs(red.mass_flow_integral(expression="1", locations=["outlet_" + n]))
        t_out = red.mass_flow_average(expression="StaticTemperature", locations=["outlet_" + n])
        water += WATER["cp"] * m_out * (t_out - t_in)
        m_in_total += m_in
        m_out_total += m_out
    natural = [w for w in walls if w.startswith("natural_convection_surfaces")]
    t_room = wb["inputs"]["room_temperature_c"] + 273.15
    q_nat = H_NATURAL * red.area(locations=natural) * \
        (red.area_average(expression="StaticTemperature", locations=natural) - t_room)
    heat_in = sum(wb["heat_W"].values())
    return {"heat_in_W": heat_in, "heat_out_water_W": water, "natural_convection_W": q_nat,
            "imbalance_W": heat_in - water - q_nat, "imbalance_frac": (heat_in - water - q_nat) / heat_in,
            "channel_fraction": water / heat_in,
            "mass_imbalance_frac": (m_in_total - m_out_total) / m_in_total}


def iterate_until_closed(solver, wb, core_faces, report, chunk=100, tol_frac=0.01, max_iterations=3000):
    """Iterate in chunks until the energy balance closes: the imbalance below
    tol_frac of the heat in and the core mean moving less than 0.05 C, for two
    chunks in a row. Residual checks are switched off so a chunk is never cut short."""
    equations = solver.settings.solution.monitor.residual.equations
    for eq in list(equations.keys()):
        equations[eq].check_convergence = False
    red = solver.fields.reduction
    history = report.setdefault("convergence", [])
    done, closed, last_core, total = 0, 0, None, 0.0
    while done < max_iterations:
        t = time.time()
        solver.settings.solution.run_calculation.iterate(iter_count=chunk)
        total += time.time() - t
        done += chunk
        bal = energy_balance(solver, wb)
        core = red.area_average(expression="StaticTemperature", locations=core_faces) - 273.15
        step = {"iterations": done, "seconds": total, "imbalance_W": bal["imbalance_W"],
                "imbalance_frac": bal["imbalance_frac"], "mass_imbalance_frac": bal["mass_imbalance_frac"],
                "core_C": core}
        history.append(step)
        log(report, "convergence", step)
        steady = last_core is not None and abs(core - last_core) < 0.05
        closed = closed + 1 if abs(bal["imbalance_frac"]) < tol_frac and steady else 0
        last_core = core
        if closed >= 2:
            break
    report["iterations"] = done
    report["converged"] = closed >= 2
    return done


def export_node_temperatures(solver, areas, out_dir, report):
    """T_Core_molding_surface.txt and T_Cavity_molding_surface.txt with the node
    temperatures of the molding walls, in the format Mechanical exports
    (tab separated: node, X, Y, Z in mm, temperature in C). A node shared by two
    walls is written once."""
    from ansys.fluent.core import ScalarFieldDataRequest, SurfaceDataType, SurfaceFieldDataRequest
    fd = solver.fields.field_data
    out_dir = Path(out_dir)
    counts = {}
    for zone, file_name in (("core", "T_Core_molding_surface.txt"),
                            ("cavity", "T_Cavity_molding_surface.txt")):
        faces = areas[zone][0]
        temps = fd.get_field_data(ScalarFieldDataRequest(surfaces=faces, field_name="temperature",
                                                         node_value=True))
        verts = fd.get_field_data(SurfaceFieldDataRequest(surfaces=faces,
                                                          data_types=[SurfaceDataType.Vertices]))
        rows = {}
        for f in faces:
            v = verts[f]
            if isinstance(v, dict):
                v = v.get(SurfaceDataType.Vertices, v.get("vertices"))
            else:
                v = getattr(v, "vertices", v)
            xyz = [float(c) * 1000.0 for c in list(_flat(v))]
            t = [float(c) - 273.15 for c in list(_flat(temps[f]))]
            for i, temp in enumerate(t):
                p = tuple(round(c, 6) for c in xyz[3 * i:3 * i + 3])
                rows.setdefault(p, temp)
        lines = ["Node Number\tX Location (mm)\tY Location (mm)\tZ Location (mm)\tTemperature (C)"]
        for i, (p, temp) in enumerate(rows.items(), start=1):
            lines.append("{}\t{}\t{}\t{}\t{}".format(i, p[0], p[1], p[2], temp))
        (out_dir / file_name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        counts[zone] = len(rows)
    log(report, "node tables", counts)


def _flat(values):
    """Numbers of a numpy array or nested lists, in order."""
    try:
        return values.ravel().tolist()
    except AttributeError:
        out = []
        for v in values:
            out.extend(_flat(v) if hasattr(v, "__len__") else [v])
        return out


def converge(run_dir, out_dir, report, name, chunk=100, tol_frac=0.01, max_iterations=3000):
    """Continue a saved water case until the energy balance closes.

    Residual checks are switched off; the case iterates in chunks and stops when
    the imbalance stays below tol_frac of the heat in for two chunks in a row
    and the core mean temperature moves less than 0.05 C over a chunk."""
    import ansys.fluent.core as pyfluent
    wb = load_task(run_dir)
    t0 = time.time()
    wait_for_fluent_exit()
    solver = pyfluent.launch_fluent(mode="solver", precision="double", processor_count=PROCESSES,
                                    product_version=VERSION, cwd=str(out_dir), start_timeout=300,
                                    ui_mode="no_gui", additional_arguments="-mpi=intel")
    report["timings_s"]["converge_start_solver"] = time.time() - t0
    history = report.setdefault("convergence", [])
    try:
        solver.settings.file.read_case_data(file_name=name + ".cas.h5")
        equations = solver.settings.solution.monitor.residual.equations
        for eq in list(equations.keys()):
            equations[eq].check_convergence = False
        walls = list(solver.settings.setup.boundary_conditions.wall.keys())
        areas = molding_walls(solver, walls, report)
        red = solver.fields.reduction
        core_faces = areas["core"][0]
        done, closed, last_core, total = 0, 0, None, 0.0
        while done < max_iterations:
            t = time.time()
            solver.settings.solution.run_calculation.iterate(iter_count=chunk)
            total += time.time() - t
            done += chunk
            bal = energy_balance(solver, wb)
            core = red.area_average(expression="StaticTemperature", locations=core_faces) - 273.15
            step = {"extra_iterations": done, "seconds": total, "imbalance_W": bal["imbalance_W"],
                    "imbalance_frac": bal["imbalance_frac"], "mass_imbalance_frac": bal["mass_imbalance_frac"],
                    "core_C": core}
            history.append(step)
            log(report, "convergence", step)
            steady = last_core is not None and abs(core - last_core) < 0.05
            closed = closed + 1 if abs(bal["imbalance_frac"]) < tol_frac and steady else 0
            last_core = core
            if closed >= 2:
                break
        report["timings_s"]["converge_iterations"] = total
        report["converged"] = closed >= 2
        solver.settings.file.write_case_data(file_name=name + "_conv.cas.h5")
        post(solver, wb, areas, report)
    finally:
        report["timings_s"]["converge_total"] = time.time() - t0
        solver.exit()


def post_only(run_dir, out_dir, report, name="mould_water"):
    """Read the saved case and data and run post() again, without solving."""
    import ansys.fluent.core as pyfluent
    wb = load_task(run_dir)
    t0 = time.time()
    solver = pyfluent.launch_fluent(mode="solver", precision="double", processor_count=PROCESSES,
                                    product_version=VERSION, cwd=str(out_dir), start_timeout=300,
                                    ui_mode="no_gui", additional_arguments="-mpi=intel")
    try:
        solver.settings.file.read_case_data(file_name=name + ".cas.h5")
        walls = list(solver.settings.setup.boundary_conditions.wall.keys())
        post(solver, wb, molding_walls(solver, walls, report), report)
    finally:
        report["timings_s"]["post_total"] = time.time() - t0
        solver.exit()


def circuit_walls(walls, n):
    """Walls of Cooling_circuit_<n>, with Fluent's suffixes (".1", ":1") but not circuit 1<n>."""
    stem = "cooling_circuit_" + n
    return [w for w in walls if w.startswith(stem) and not w[len(stem):len(stem) + 1].isdigit()]


def solve_conduction(run_dir, out_dir, report, name, iterations=1000, expected_areas=None,
                     node_tables_dir=None):
    """Steel only, as Mechanical solves it: h of the model at water temperature on the
    channel walls, heat flux on the molding surfaces, natural convection.
    Stops on Fluent's residuals (a linear problem: a few iterations); the energy
    balance is reported."""
    import ansys.fluent.core as pyfluent
    wb = load_task(run_dir)
    inputs = wb["inputs"]
    t0 = time.time()
    solver = pyfluent.launch_fluent(mode="solver", precision="double", processor_count=PROCESSES,
                                    product_version=VERSION, cwd=str(out_dir), start_timeout=300,
                                    ui_mode="no_gui", additional_arguments="-mpi=intel")
    report["timings_s"]["start_solver"] = time.time() - t0
    try:
        t = time.time()
        solver.settings.file.read_mesh(file_name=name + ".msh.h5")
        setup = solver.settings.setup
        # The closed gap between core and cavity is meshed as a fluid zone, coupled
        # to the molding surfaces. In Mechanical it is empty, so it is deleted and
        # the molding surfaces become plain walls with the heat flux.
        gaps = list(setup.cell_zone_conditions.fluid.keys())
        if gaps:
            solver.settings.mesh.modify_zones.delete_cell_zone(cell_zones=gaps)
            log(report, "deleted fluid zones", gaps)
        setup.models.energy.enabled = True
        mats = setup.materials
        mats.database.copy_by_name(type="solid", name="steel")
        steel = mats.solid["steel"]
        steel.density.value = STEEL["density"]
        steel.specific_heat.value = STEEL["cp"]
        steel.thermal_conductivity.value = STEEL["k"]
        czc = setup.cell_zone_conditions
        solids = list(czc.solid.keys())
        log(report, "cell zones", {"solid": solids, "fluid": list(czc.fluid.keys())})
        for z in solids:
            czc.solid[z].general.material = "steel"

        bcs = setup.boundary_conditions
        walls = list(bcs.wall.keys())
        log(report, "walls", walls)
        t_water = inputs["water_temperature_c"] + 273.15
        channels = {}
        for n, h in wb["convection_W_m2K"].items():
            channels[n] = circuit_walls(walls, n)
            for w in channels[n]:
                bcs.wall[w].thermal.thermal_condition = "Convection"
                bcs.wall[w].thermal.heat_transfer_coeff.value = h
                bcs.wall[w].thermal.free_stream_temp.value = t_water
        log(report, "channel walls", channels)
        if not all(channels.values()):
            raise RuntimeError("circuit without walls: {}".format(channels))
        areas = molding_walls(solver, walls, report, expected_areas)
        for zone, (faces, area) in areas.items():
            for f in faces:
                bcs.wall[f].thermal.thermal_condition = "Heat Flux"
                bcs.wall[f].thermal.heat_flux.value = wb["heat_W"][zone] / area
        t_room = inputs["room_temperature_c"] + 273.15
        natural = [w for w in walls if w.startswith("natural_convection_surfaces")]
        for f in natural:
            bcs.wall[f].thermal.thermal_condition = "Convection"
            bcs.wall[f].thermal.heat_transfer_coeff.value = H_NATURAL
            bcs.wall[f].thermal.free_stream_temp.value = t_room
        report["timings_s"]["read_and_setup"] = time.time() - t

        solver.settings.solution.initialization.hybrid_initialize()
        t = time.time()
        solver.settings.solution.run_calculation.iterate(iter_count=iterations)
        report["timings_s"]["solve"] = time.time() - t
        solver.settings.file.write_case_data(file_name=name + ".cas.h5")

        red = solver.fields.reduction
        res = {"surfaces": {}, "circuits": {}}
        for zone, (faces, area) in areas.items():
            res["surfaces"][zone] = {
                "mean_C": red.area_average(expression="StaticTemperature", locations=faces) - 273.15,
                "min_C": red.minimum(expression="StaticTemperature", locations=faces) - 273.15,
                "max_C": red.maximum(expression="StaticTemperature", locations=faces) - 273.15}
        # Convection is linear, so the heat is h x area x (area mean wall T - fluid T)
        heat_out = 0.0
        for n, h in wb["convection_W_m2K"].items():
            area = red.area(locations=channels[n])
            t_wall = red.area_average(expression="StaticTemperature", locations=channels[n])
            heat = h * area * (t_wall - t_water)
            res["circuits"][n] = {"heat_W": heat, "wall_C": t_wall - 273.15, "area_m2": area}
            heat_out += heat
        t_nat = red.area_average(expression="StaticTemperature", locations=natural)
        q_nat = H_NATURAL * red.area(locations=natural) * (t_nat - t_room)
        heat_in = sum(wb["heat_W"].values())
        res["energy"] = {"heat_in_W": heat_in, "heat_out_channels_W": heat_out, "natural_convection_W": q_nat,
                         "balance_W": heat_in - heat_out - q_nat}
        report["results"] = res
        log(report, "results", res)
        if node_tables_dir:
            export_node_temperatures(solver, areas, node_tables_dir, report)
    finally:
        report["timings_s"]["solver_total"] = time.time() - t0
        solver.exit()


def run(run_dir, out_dir, report, stage):
    if stage in ("mesh", "all"):
        mesh(out_dir, report)
    if stage in ("solve", "all"):
        solve(run_dir, out_dir, report)
    if stage == "post":
        post_only(run_dir, out_dir, report)
