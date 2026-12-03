template_thermic_simulation = (r"""

import os

PATH = "output"
water_temperature = 22
channel_convection_temp = {1: 2.0, 2: 3.0}
core_surface_hf = 1
cavity_surface_hf = 1
room_temperature = 22
element_size = 0.1

channel_convection = {}
for key, value in channel_convection_temp.items():
    channel_convection[int(key)] = float(value)
    

#print(PATH, water_temperature, channel_convection, core_surface_hf, cavity_surface_hf, room_temperature, element_size)

class ThermalAnalysis:
    def __init__(self):
        pass
    
    def prepare_analysis(
            self, water_temperature = 22, channel_convection = {1: 2.0, 2: 3.0}, 
            core_surface_hf = 0, cavity_surface_hf = 0, room_temperature = 22,
            element_size = 0.3, element_order = "Quadratic", 
            physics_pref = "NonlinearMechanical"
        ):
        analysis = DataModel.GetObjectsByName('Steady-State Thermal')[0]
        
        self.get_named_selections()
        
        self.create_boundary_conditions(
            analysis, water_temperature, channel_convection, core_surface_hf,
            cavity_surface_hf, room_temperature
        )
        
        self.create_mesh(element_size, element_order, physics_pref)
        
        self.create_output_request()
    
    def create_output_request(self):
        solution = DataModel.GetObjectsByName('Solution')[0]
        
        location = self.named_selections['Cavity_molding_surface']
        if location != None:
            temperature_result = solution.AddTemperature()
            temperature_result.ScopingMethod = GeometryDefineByType.Component
            temperature_result.Location = location
            temperature_result.Name = "T_cavity_molding_surface"
        
        location = self.named_selections['Core_molding_surface']
        if location != None:
            temperature_result = solution.AddTemperature()
            temperature_result.ScopingMethod = GeometryDefineByType.Component
            temperature_result.Location = location
            temperature_result.Name = "T_core_molding_surface"
        
        temperature_result = solution.AddTotalHeatFlux()
        temperature_result.Name = "THF_Complete_mold"
        
        for key, value in self.named_selections.items():
            if (
                key[:16] == "Cooling_circuit_"
            ):
                location = value
                thf_result = solution.AddTotalHeatFlux()
                thf_result.ScopingMethod = GeometryDefineByType.Component
                thf_result.Location = location
                thf_result.Name = "THF_" + key
    
    def run_thermal_analysis(self):
        analysis = DataModel.GetObjectsByName('Steady-State Thermal')[0]
        
        try:
            # V252: wait for the solver; without it the results were read
            # before the solve finished (all zero, nothing exported).
            analysis.Solve(True)
        except:
            raise Exception(
                "Unexpected error when executing the thermal analysis. Please "
                "confirm the integrity and correct functioning of the "
                "numerical model."
            )
        # V252: record the solution state and the Mechanical messages, as a
        # failed solve does not raise.
        try:
            mesh = DataModel.Project.Model.Mesh
            status = {
                "solution_status": str(analysis.Solution.Status),
                "solution_state": str(analysis.Solution.ObjectState),
                "nodes": mesh.Nodes, "elements": mesh.Elements,
                "bodies": [(b.Name, str(b.ObjectState), str(b.Suppressed), b.Nodes, b.Elements)
                           for b in DataModel.GetObjectsByType(DataModelObjectCategory.Body)],
                "messages": [str(m.Severity) + ": " + m.DisplayString
                             for m in ExtAPI.Application.Messages]}
        except Exception as e:
            status = {"status_error": str(e)}
        with open(PATH + "\\solve_status.txt", "w+") as f:
            f.write(str(status))
    
    def extract_results(self, path):
        thf_complete_mold = \
                DataModel.GetObjectsByName('THF_Complete_mold')[0]
        
        t_cavity_molding_surface = None
        if self.named_selections['Cavity_molding_surface'] != None:
            t_cavity_molding_surface = \
                DataModel.GetObjectsByName('T_cavity_molding_surface')[0]
        
        t_core_molding_surface = None
        if self.named_selections['Core_molding_surface'] != None:
            t_core_molding_surface = \
                DataModel.GetObjectsByName('T_core_molding_surface')[0]
        
        output = {
            "THF_Complete_mold": thf_complete_mold,
            # "THF_Core_channels": thf_core_channels,
            # "THF_Cavity_channels": thf_cavity_channels,
            "T_Cavity_molding_surface": t_cavity_molding_surface,
            "T_Core_molding_surface": t_core_molding_surface
        }
        
        thf_individual_core_channels = {}
        thf_individual_cavity_channels = {}
        for key in self.named_selections.keys():
            if key[:16] == "Cooling_circuit_":
                name = "THF_" + key
                k = int(key[16:])
                data = DataModel.GetObjectsByName(name)[0]
                output[name] = data
                thf_individual_cavity_channels[k] = data
            else:
                pass
        
        output_ansys = {}
        for key, value in output.items():
            if value != None:
                value.ExportToTextFile(True, PATH + "\\" + key+".txt")
                output_ansys[key] = str(value.Average)
            else:
               output_ansys[key] = None
        
        file_name = PATH + "\\ansys_outputs.txt"
        with open(file_name, "w+") as f:
            f.write(str(output_ansys))
        
        circuit_areas = {}
        for key, value in self.named_selections.items():
            if key[:16] == "Cooling_circuit_":
                k = int(key[16:])
                area = value.PropertyByName('AreaOfFaces').InternalValue
                circuit_areas[k] = area
            else:
                pass
        
        file_name = PATH + "\\ansys_areas.txt"
        with open(file_name, "w+") as f:
            f.write(str(circuit_areas))
        
        return output
    
    def get_named_selections(self):     
        self.named_selections = {
            # "Core_channels": None,
            # "Cavity_channels": None,
            "Core_molding_surface": None,
            "Cavity_molding_surface": None,
            "Natural_convection_surfaces": None
        }
        
        for item in DataModel.Project.Model.NamedSelections.Children:
            if item.Name in self.named_selections.keys():
                self.named_selections[item.Name] = item
        
        individual_channel_circuits = [
            child for child in DataModel.Project.Model.NamedSelections.Children
            if child.Name[:16] == "Cooling_circuit_"
        ]
        for circuit in individual_channel_circuits:
            self.named_selections[circuit.Name] = circuit
        
        return self.named_selections
    
    def create_boundary_conditions(
            self, analysis, water_temperature = 22, 
            channel_convection = {1: 2.0, 2: 3.0}, core_surface_hf = 0,
            cavity_surface_hf = 0, room_temperature = 22
        ):
        self.create_channel_convection(
            analysis, water_temperature, channel_convection
        )
        self.create_molding_surface_heat_flow(
            analysis, core_surface_hf, cavity_surface_hf
        )
        self.create_natural_convection_bc(analysis, room_temperature)
   
    def create_channel_convection(
            self, analysis, water_temperature = 22, 
            channel_convection = {1: 2.0, 2: 3.0},
        ):
        for key, circuit in self.named_selections.items():
            # If the named selection corresponds to a core circuit:
            if key[:16] == "Cooling_circuit_":
                # Identify the convection value to be applied.
                convection_key = int(key[16:]) #-1
                convection_qtty = Quantity(
                    channel_convection[convection_key],
                    "W m^-1 m^-1 C^-1"
                )
                core_channel_bc= analysis.AddConvection()
                core_channel_bc = DataModel.GetObjectsByName('Convection')[0]
                core_channel_bc.Name = "Convection - channel " \
                                     + str(convection_key)
                
                core_channel_bc.FilmCoefficient.Output \
                    .SetDiscreteValue(0, convection_qtty)
                core_channel_bc.AmbientTemperature.Output \
                    .SetDiscreteValue(0, Quantity(water_temperature, "C"))
                core_channel_bc.Location = circuit
                pass
            else:
                pass
   
    def create_molding_surface_heat_flow(
            self, analysis, core_surface_hf = 0, cavity_surface_hf = 0
        ):
        core_m_surface = self.named_selections['Core_molding_surface']
        if core_m_surface != None:
            core_surface_bc = analysis.AddHeatFlow()
            core_surface_bc = DataModel.GetObjectsByName('Heat Flow')[0]
            core_surface_bc.Name = "Core Surface Heat flow"
            core_surface_bc.Magnitude.Output \
                .SetDiscreteValue(0, Quantity(core_surface_hf, "W"))
            core_surface_bc.Location = core_m_surface
        
        cavity_m_surface = self.named_selections['Cavity_molding_surface']
        if cavity_m_surface != None:
            cavity_surface_bc = analysis.AddHeatFlow()
            cavity_surface_bc = DataModel.GetObjectsByName('Heat Flow')[0]
            cavity_surface_bc.Name = "Cavity Surface Heat flow"
            cavity_surface_bc.Magnitude.Output \
                .SetDiscreteValue(0, Quantity(cavity_surface_hf, "W"))
            cavity_surface_bc.Location = cavity_m_surface
    
    def create_natural_convection_bc(self, analysis, room_temperature = 22):
        convection_qtty = Quantity(25.0, "W m^-1 m^-1 C^-1")
        
        convection_surface_selection = \
            self.named_selections['Natural_convection_surfaces']
        
        if convection_surface_selection != None:
            convection_bc= analysis.AddConvection()
            convection_bc = DataModel.GetObjectsByName('Convection')[0]
            convection_bc.Name = "Natural Convection"
            convection_bc.FilmCoefficient.Output \
                .SetDiscreteValue(0, convection_qtty)
            convection_bc.AmbientTemperature.Output \
                .SetDiscreteValue(0, Quantity(room_temperature, "C"))
            convection_bc.Location = convection_surface_selection
    
    def create_mesh(
            self, element_size, element_order = "Quadratic", 
            physics_pref = "NonlinearMechanical"
        ):
        elmt_order_options = {
            "Quadratic": ElementOrder.Quadratic,
            "Linear": ElementOrder.Linear,
            "Program Controlled": ElementOrder.ProgramControlled
        }
        physics_preference_options = {
          "NonlinearMechanical": MeshPhysicsPreferenceType.NonlinearMechanical,
          "Mechanical": MeshPhysicsPreferenceType.Mechanical,
          "Hydrodynamics": MeshPhysicsPreferenceType.Hydrodynamics,
          "Explicit": MeshPhysicsPreferenceType.Explicit,
          "Electromagnetics": MeshPhysicsPreferenceType.Electromagnetics,
          "Custom": MeshPhysicsPreferenceType.Custom,
          "CFD": MeshPhysicsPreferenceType.CFD
        }
        
        mesh_1 = DataModel.Project.Model.Mesh
        mesh_1.ElementSize = Quantity(element_size, "m")
        
        if element_order in elmt_order_options.keys():
            mesh_1.ElementOrder = elmt_order_options[element_order]
        else:
            raise Exception(
                "Unexpected value for 'element_order' variable found in the "
                "create_mesh method of class ThermalAnalysis. Note that this "
                "variable is case sensitive."
            )
        
        if physics_pref in physics_preference_options.keys():
            mesh_1.PhysicsPreference = physics_preference_options[physics_pref]
        else:
            raise Exception(
                "Unexpected value for 'physics_preference' variable found in "
                "the create_mesh method of class ThermalAnalysis. Note that "
                "this variable is case sensitive."
            )
        
        try:
            mesh_1.GenerateMesh()
        except:
            raise Exception(
                "It was not possible to generate the mesh requested. The "
                "program considered an element size of {} m, an element order "
                "set to {}, and the physics preference defined as {}." \
                    .format(element_size, element_order, physics_pref)
            )
    
    def save_result_plot(self, path):
        results = DataModel.GetObjectsByName('Solution')[0]
        view_manager = ExtAPI.Graphics.ModelViewManager
        
        views = {
            "ISO": ViewOrientationType.Iso,
            "Right": ViewOrientationType.Right,
            "Left": ViewOrientationType.Left,
            "Top": ViewOrientationType.Top,
            "Bottom": ViewOrientationType.Bottom,
            "Front": ViewOrientationType.Front,
            "Back": ViewOrientationType.Back
        }
        
        for key, value in views.items():
            ExtAPI.Graphics.Camera.SetSpecificViewOrientation(value)
            folder_path = path + "/Result view - " + str(key)
            
            for result in results.Children:
                if result.Name != "Solution Information":
                    view_manager.CaptureObjectImage(result, 'PNG', folder_path)


TA = ThermalAnalysis()
TA.prepare_analysis(
    water_temperature, channel_convection, core_surface_hf, cavity_surface_hf,
    room_temperature, element_size, element_order = "Quadratic",
    physics_pref = "NonlinearMechanical"
)
TA.run_thermal_analysis()
Outputs = TA.extract_results(PATH)
TA.save_result_plot(PATH)


""")

