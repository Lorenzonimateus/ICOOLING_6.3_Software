# iCOOLING thermal model: inputs of the thermal window, cooling circuits read
# from the IGES drawings (through SpaceClaim), flow split between the circuits,
# convection coefficient of each circuit and heat brought by the part.
# codigo/pyansys/run_thermal.py uses its methods without the window.
#
# Physics:
# - coordinates and diameters in metres; a circle diameter from its radius;
# - a curved channel keeps its middle point (one segment per spline piece);
# - concentric circles reduced in the node table itself;
# - the heat of the part split in half between core and cavity;
# - one flow solve for all circuits: equal head loss, total flow shared, no
#   height term (closed circuit driven by a pump);
# - h per segment with its own diameter, Pr from the fluid properties
#   (Dittus-Boelter, Gnielinski, laminar), averaged by wetted area.
# A SpaceClaim error file stops the run; coordinates passed to IronPython are
# plain floats.
"""
Created on Tue Mar  8 14:26:40 2022

@author: Nelson Mateus Lorenzoni (STAR Institute)
"""
import threading
from copy import deepcopy
import subprocess, determine_dittus_boelter as h, tkinter as tk
from tkinter import filedialog, scrolledtext, messagebox
import os, numpy as np, pandas as pd, ast, json, time
from pathlib import Path
import configs

# longest wait for the Ansys output files (one hour)
RESULTS_TIMEOUT_S = 3600.0


def _append_row(frame, row):
    """Return frame with row (dict) appended; stands in for DataFrame.append."""
    new = pd.DataFrame([row], columns=frame.columns, dtype=object)
    if len(frame) == 0:
        return new
    return pd.concat([frame, new], ignore_index=True)


class ThermalGUI(tk.Toplevel):
    __doc__ = " Thermal GUI class\n    \n    Creates a Graphic User Interface that collects the inputs required to\n    perform the thermal analysis of the problem.\n    \n    Methods:\n    --------\n    - create_main_window(): creates the main GUI window and defines the\n      position of its items.\n    - interpret_circuit_files(): reads the cooling circuit information and\n      builds a database mapping the relevant information.\n    - thermal_analysis(): manages the simulation process, reads the outputs,\n      and plots the relevant results.\n    - read_circuit_info(): reads the .igs file with the cooling circuit\n      information and stores the relevant data in a class attribute dictionary.\n    - click_funct(): defines the functions to be executed when the button of \n      the main window is clicked. Currently, it reads the inputs, cooling \n      circuit file, and returns the sorted coordinates of each channels \n      segments.\n    - channel_report_text(): creates a brief summary of the data read from the\n      cooling circuit .igs file.\n    - sort_circuit(): interprets the line segments extracted from the cooling\n      circuit .igs file and sorts them in a sequential order.\n    \n    Auxiliary methods:\n    ------------------\n    - get_thermal_results(): reads the Ansys output files created.\n    - print_thermal_results(): prints the relevant results from the thermal\n      analysis.\n    - submit_thermal_analysis(): submits the thermal analysis to Ansys.\n    - determine_convection_coefficient(): determines the convection coefficient\n      of each cooling circuit.\n    - validate_input(): executes a checkup on the data introduced by the user.\n      Confirms that the files referenced exist at the expected location, tries\n      to identify potentially incorrect or physically impossible information.\n    - circuit_mapping(): extracts the information from the cooling circuit IGES\n      files.\n    - renumber_channels(sorted_channels): renumbers the dictionary keys of the\n      input variable.\n    - introduce_baffles(channel_lines, channel_baffles): adds the cooling \n      circuit baffles to the circuit information.\n    - identify_core_and_cavity_channels(): identifies which cooling circuits\n      belong to the core and cavity parts.\n    - iron_python_array_converter(): converts the array information into a\n      format suitable with iron python.\n    - send_file_to_spaceclaim(circuitfile, zone): establishes the communication\n      between python and spaceclaim.\n    - dict_comparison(dict_1, dict_2): checks if two dictionaries are equal or\n      not.\n    - new_dict_entry(dict_1, dict_of_dicts): checks if a dictionary is a new\n      entry in a dictionary of dictionaries or not.\n    - read_circuit_info_from_spaceclaim(): reads the circuit file information\n      using spaceclaim.\n    - get_file_info(zone): reads the cooling circuit information extracted from\n      spaceclaim.\n    - extract_file_info(circles, splines, lines, i, j, zone): iterates over the\n      information extracted from the IGES file and stores it.\n    - find_index(node): finds the key to a dictionary attribute 'node_index' of\n      class 'ThermalGUI', matching the coordinates of a given input node.\n    - previous_entry_check(node): confirms if a given node coordinate matches a\n      previous entry or not.\n    - node_coordinate_recorder(segment, i, zone): Checks if the coordinates of \n      a segment were already added to a node record and indicates the segments \n      connected to each node.\n    - circle_coordinate_recorder(circle, j, zone): Checks if the coordinates of\n      a circle centre were already added to a node record and indicates the\n      segments connected to each node.\n    - get_iges_color_number(item): Identifies the color used to paint a given\n      IGES item.\n    - channel_report_text(): reports a summary message regarding the cooling\n      circuit information interpreted from the IGES files.\n    - validate_circuit_info(): reviews the information extracted from the\n      cooling circuit IGES file.\n    - sort_multiple_circuits(channel_segments): sorts multiple cooling circuit\n      files.\n    - sort_circuit(channel_segments): sorts a single cooling circuit.\n    - connect_segments(sorted_segments, i, segment, remaining_segments, key):\n      connects two segments from a cooling circuit line.\n    - invert_segment(segment): inverts one segment of a cooling circuit.\n    - find_initial_channel_diameters(): identifies the initial diamter of a \n      cooling circuit channel.\n    - find_baffles(): finds the baffles in the cooling circuit.\n    - delete_small_segments(): deletes line segments with negligible length.\n    - propagate_diameters(): identifies the cooling channel diameter of\n      intermediate line segments.\n    - orient_channel(): Identifies the start and end point of a cooling circuit\n      channel.\n    - get_list_index(dict_list, target_dict): finds the index defining the \n      position of a target dictionary in a list of dictionaries.\n    "

    def __init__(self, parent, controller):
        super().__init__(master=parent)
        self.win_size = "800x900"
        self.title_str = "Thermal analysis inputs"
        self.title(self.title_str)
        self.geometry(self.win_size)
        self.minsize(450, 450)
        self.circuit_file_interpreted = False
        self.determined_convection_coefficient = False
        self.create_main_window()

    def get_default_values(self):
        warning_message = ""
        if os.path.exists("configurations.json") == True:
            with open("configurations.json") as f:
                default_file = f.read()
            default = json.loads(default_file)
            ref_water_temp = default["thermal_fluid_temperature"]
            ref_flowrate = default["thermal_flowrate"]
            ref_inj_temp = default["thermal_injection_temperature"]
            ref_ejec_temp = default["thermal_ejection_temperature"]
            ref_cp_plastic = default["thermal_cp_plastic"]
            ref_cp_fluid = default["thermal_cp_fluid"]
            ref_fluid_density = default["thermal_fluid_density"]
            ref_cooldown = default["thermal_cooling_time"]
            ref_mass = default["thermal_mass_plastic_part"]
            ref_room_temp = default["thermal_room_temperature"]
            ref_mold_temp = default["thermal_mold_temperature"]
            ref_mesh = default["thermal_mesh"]
            ref_node_radius = default["thermal_node_search_radius"]
            ref_core_file = default["thermal_core_file"]
            ref_cav_file = default["thermal_cavity_file"]
            ref_mold_file = default["thermal_mold_file"]
            ref_wd = default["thermal_working_directory"]
            ref_mdb = default["material_database"]
            ref_exe = default["spaceclaim_executable"]
        else:
            ref_water_temp = 20.0
            ref_flowrate = 0.001
            ref_inj_temp = 100.0
            ref_ejec_temp = 40.0
            ref_cp_plastic = 1.0
            ref_cp_fluid = 1.0
            ref_fluid_density = 1000.0
            ref_cooldown = 20.0
            ref_mass = 15.0
            ref_room_temp = 22.0
            ref_mold_temp = 22.0
            ref_mesh = 0.1
            ref_node_radius = 0.003
            ref_core_file = "core_circuit_file.igs"
            ref_cav_file = "cavity_circuit_file.igs"
            ref_mold_file = "mold_file.stp"
            ref_wd = ""
            ref_mdb = "material_database.xtml"
            ref_exe = "C:/Program Files/ANSYS Inc/v221/scdm"
            default = {
             'material_database': ref_mdb, 
             'spaceclaim_executable': ref_exe, 
             'thermal_fluid_temperature': ref_water_temp, 
             'thermal_flowrate': ref_flowrate, 
             'thermal_injection_temperature': ref_inj_temp, 
             'thermal_ejection_temperature': ref_ejec_temp, 
             'thermal_cp_plastic': ref_cp_plastic, 
             'thermal_cp_fluid': ref_cp_fluid, 
             'thermal_fluid_density': ref_fluid_density, 
             'thermal_cooling_time': ref_cooldown, 
             'thermal_mass_plastic_part': ref_mass, 
             'thermal_room_temperature': ref_room_temp, 
             'thermal_mold_temperature': ref_mold_temp, 
             'thermal_mesh': ref_mesh, 
             'thermal_node_search_radius': ref_node_radius, 
             'thermal_core_file': ref_core_file, 
             'thermal_cavity_file': ref_cav_file, 
             'thermal_mold_file': ref_mold_file, 
             'thermal_working_directory': ref_wd}
            save_data = "{\n"
            for key, value in default.items():
                if type(value) == str:
                    save_data += '\t"' + str(key) + '": "' + str(value) + '",\n'
                else:
                    save_data += '\t"' + str(key) + '": ' + str(value) + ",\n"
            save_data = save_data[:-2] + "\n}"
            try:
                with open("configurations.json", "w+") as f:
                    default_file = f.write(save_data)
            except:
                warning_message = "Warning: The program could not create the default configurations file."
        return (ref_water_temp, ref_flowrate, ref_inj_temp, ref_ejec_temp,
         ref_cp_plastic, ref_cp_fluid, ref_fluid_density,
         ref_cooldown, ref_mass, ref_room_temp,
         ref_mold_temp, ref_mesh, ref_node_radius, ref_core_file,
         ref_cav_file, ref_mold_file, ref_wd, ref_mdb, ref_exe,
         warning_message)

    def create_main_window(self):
        """ Create main window method
        
        Creates the labels, input boxex, and buttons of the main window.
        It also defines the location of each item, and the default values of
        each input.
        """
        ref_water_temp, ref_flowrate, ref_inj_temp, ref_ejec_temp, ref_cp_plastic, ref_cp_fluid, ref_fluid_density, ref_cooldown, ref_mass, ref_room_temp, ref_mold_temp, ref_mesh, ref_node_radius, ref_core_file, ref_cav_file, ref_mold_file, ref_wd, ref_mdb, ref_exe, warning_message = self.get_default_values()
        self.textbox_width = 50
        columns = []
        for i in range(2):
            frame = tk.Frame(self, borderwidth=1, relief="raised",
              background="bisque")
            columns.append(frame)
        else:
            min_sizes = [
             300, 150]
            j = 0
            for column, f in enumerate(columns):
                f.grid(row=0, column=column, sticky="nsew")
                self.grid_columnconfigure(column,
                  weight=1, uniform="column", minsize=(min_sizes[j]))
                j += 1
            else:
                rows = []
                for i in range(23):
                    frame = tk.Frame(self, borderwidth=1, relief="raised",
                      background="bisque")
                    rows.append(frame)
                else:
                    self.grid_rowconfigure(0, weight=1)
                    for row, f in enumerate(rows):
                        f.grid(row=0, column=column, sticky="nsew")
                        self.grid_rowconfigure(row,
                          weight=1, minsize=20)
                    else:
                        self.grid_rowconfigure(0, weight=0, minsize=0)
                        i = 1
                        self.waterinput_label = tk.Label(self,
                          text="Cooling fluid input temperature [C]:")
                        self.waterinput_label.grid(column=0, row=i)
                        self.water_in_temp = tk.DoubleVar(self, value=ref_water_temp)
                        self.water_in_temp_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.water_in_temp))
                        self.water_in_temp_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.flowrate_label = tk.Label(self,
                          text="Total fluid flowrate [L/min]:")
                        self.flowrate_label.grid(column=0, row=i)
                        self.flowrate = tk.DoubleVar(self, value=ref_flowrate)
                        self.flowrate_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.flowrate))
                        self.flowrate_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.injection_temp_label = tk.Label(self,
                          text="Plastic injection temperature [C]:")
                        self.injection_temp_label.grid(column=0, row=i)
                        self.injection_temp = tk.DoubleVar(self, value=ref_inj_temp)
                        self.injection_temp_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.injection_temp))
                        self.injection_temp_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.ejection_temp_label = tk.Label(self,
                          text="Part ejection temperature [C]:")
                        self.ejection_temp_label.grid(column=0, row=i)
                        self.ejection_temp = tk.DoubleVar(self, value=ref_ejec_temp)
                        self.ejection_temp_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.ejection_temp))
                        self.ejection_temp_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.cp_plastic_label = tk.Label(self,
                          text="Plastic specific heat at constant pressure [J/kg.K]:")
                        self.cp_plastic_label.grid(column=0, row=i)
                        self.cp_plastic = tk.DoubleVar(self, value=ref_cp_plastic)
                        self.cp_plastic_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.cp_plastic))
                        self.cp_plastic_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.cp_fluid_label = tk.Label(self,
                          text="Cooling fluid specific heat at constant pressure [J/kg.K]:")
                        self.cp_fluid_label.grid(column=0, row=i)
                        self.cp_fluid = tk.DoubleVar(self, value=ref_cp_fluid)
                        self.cp_fluid_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.cp_fluid))
                        self.cp_fluid_entry.grid(column=1, row=i, columnspan=1, sticky="NEWS")
                        i += 1
                        self.rho_fluid_label = tk.Label(self,
                          text="Density of the cooling fluid [kg/m�]:")
                        self.rho_fluid_label.grid(column=0, row=i)
                        self.rho_fluid = tk.DoubleVar(self, value=ref_fluid_density)
                        self.rho_fluid_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.rho_fluid))
                        self.rho_fluid_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.cooldown_label = tk.Label(self,
                          text="Initial cooling time [s]:")
                        self.cooldown_label.grid(column=0, row=i)
                        self.cooldown = tk.DoubleVar(self, value=ref_cooldown)
                        self.cooldown_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.cooldown))
                        self.cooldown_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.mass_label = tk.Label(self,
                          text="Mass of the plastic part [kg]:")
                        self.mass_label.grid(column=0, row=i)
                        self.mass = tk.DoubleVar(self, value=ref_mass)
                        self.mass_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.mass))
                        self.mass_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.room_temp_label = tk.Label(self,
                          text="Room temperature [C]:")
                        self.room_temp_label.grid(column=0, row=i)
                        self.room_temp = tk.DoubleVar(self, value=ref_room_temp)
                        self.room_temp_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.room_temp))
                        self.room_temp_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.mold_temp_label = tk.Label(self,
                          text="Mold temperature [C]:")
                        self.mold_temp_label.grid(column=0, row=i)
                        self.mold_temp = tk.DoubleVar(self, value=ref_mold_temp)
                        self.mold_temp_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.mold_temp))
                        self.mold_temp_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.mesh_label = tk.Label(self,
                          text="Thermal analysis mesh size [m]:")
                        self.mesh_label.grid(column=0, row=i)
                        self.mesh = tk.DoubleVar(self, value=ref_mesh)
                        self.mesh_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.mesh))
                        self.mesh_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.atol_label = tk.Label(self,
                          text="Node search radius:")
                        self.atol_label.grid(column=0, row=i)
                        self.atol = tk.DoubleVar(self, value=ref_node_radius)
                        self.atol_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.atol))
                        self.atol_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.core_circuitfile_label = tk.Label(self,
                          text="Core cooling circuit file:")
                        self.core_circuitfile_label.grid(column=0, row=i)
                        self.core_circuitfile = tk.StringVar(self,
                          value=ref_core_file)
                        self.core_circuitfile_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.core_circuitfile))
                        self.core_circuitfile_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.cavity_circuitfile_label = tk.Label(self,
                          text="Cavity cooling circuit file:")
                        self.cavity_circuitfile_label.grid(column=0, row=i)
                        self.cavity_circuitfile = tk.StringVar(self,
                          value=ref_cav_file)
                        self.cavity_circuitfile_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.cavity_circuitfile))
                        self.cavity_circuitfile_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.mold_file_label = tk.Label(self,
                          text="Mold file:")
                        self.mold_file_label.grid(column=0, row=i)
                        self.mold_file = tk.StringVar(self, value=ref_mold_file)
                        self.mold_file_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.mold_file))
                        self.mold_file_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.case_path_label = tk.Label(self,
                          text="Working directory:")
                        self.case_path_label.grid(column=0, row=i)
                        self.case_path = tk.StringVar(self, value=ref_wd)
                        self.case_path_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.case_path))
                        self.case_path_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.material_path_label = tk.Label(self,
                          text="Material database file:")
                        self.material_path_label.grid(column=0, row=i)
                        self.material_path = tk.StringVar(self, value=ref_mdb)
                        self.material_path_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.material_path))
                        self.material_path_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.spaceclaim_path_label = tk.Label(self,
                          text="Folder location of spaceclaim.exe:")
                        self.spaceclaim_path_label.grid(column=0, row=i)
                        self.spaceclaim_path = tk.StringVar(self, value=ref_exe)
                        self.spaceclaim_path_entry = tk.Entry(self,
                          width=(self.textbox_width), textvariable=(self.spaceclaim_path))
                        self.spaceclaim_path_entry.grid(column=1, row=i, columnspan=1,
                          sticky="NEWS")
                        i += 1
                        self.text = scrolledtext.ScrolledText(self, width=97, height=27)
                        self.text.grid(column=0, row=i, columnspan=2, sticky="NSEW")
                        self.grid_rowconfigure(i, minsize=5)
                        i += 1
                        btn1 = tk.Button(self, text="Interpret circuit file", command=(self.interpret_circuit_files_t),
                          width=25)
                        btn1.grid(column=0, row=i, columnspan=1, rowspan=1, sticky="SEW")
                        btn3 = tk.Button(self, text="Submit thermal analysis", command=(self.thermal_analysis),
                          width=25)
                        btn3.grid(column=1, row=i, columnspan=1, rowspan=1, sticky="SEW")
                        if warning_message != "":
                            print(warning_message)
                            self.text.insert(tk.END, warning_message)
                            self.text.insert(tk.END, "\n\n")

    def interpret_circuit_files_t(self):
        tht = threading.Thread(target=(self.interpret_circuit_files))
        tht.daemon = True
        tht.start()

    def interpret_circuit_files(self):
        """ Interpret circuit files method
        
        Checks the user inputs, sorts and builds a cooling circuit information
        map.
        """
        self.validate_input()
        self.circuit_mapping()
        sorted_segments_str = self.channel_report_text()
        self.text.insert(tk.END, "Completed execution!\n\n")
        self.text.insert(tk.END, sorted_segments_str)
        self.text.insert(tk.END, "\n\n")
        self.circuit_file_interpreted = True
        print("Completed execution!\n\n")

    def thermal_analysis(self):
        tht = threading.Thread(target=(self.thermal_analysis_t))
        tht.daemon = True
        tht.start()

    def thermal_analysis_t(self):
        """ Thermal analysis method
        
        Manages the simulation process, submitting the analysis to Ansys,
        waiting for its result, and then printing the relevant outputs to the
        user.
        """
        self.submit_thermal_analysis()
        self.get_thermal_results()
        self.print_thermal_results()

    def get_thermal_results(self):
        """ Get Thermal Results method
        
        Searches for the Ansys output files and extracts their information
        (cooling circuit areas, and thermal heatflux).
        """
        path = self.case_path
        ansys_output_file = os.path.join(path, "ansys_outputs.txt")
        ansys_area_file = os.path.join(path, "ansys_areas.txt")
        # waits for both files; stops when Ansys has exited without them, or
        # after RESULTS_TIMEOUT_S
        started = time.time()
        while os.path.isfile(ansys_output_file) == False or os.path.isfile(ansys_area_file) == False:
            task = getattr(self, "task", None) or {}
            process = task.get("process") if isinstance(task, dict) else None
            if process is not None and process.poll() is not None:
                time.sleep(2.0)  # the extension may still be closing the files
                if not (os.path.isfile(ansys_output_file) and os.path.isfile(ansys_area_file)):
                    raise RuntimeError("Ansys exited without writing the thermal results "
                                       "(see solve_status.txt in {})".format(path))
            if time.time() - started > RESULTS_TIMEOUT_S:
                raise TimeoutError("No thermal results after {:.0f} s in {}".format(
                    RESULTS_TIMEOUT_S, path))
            time.sleep(0.5)

        # the files hold str(dict), read with ast.literal_eval
        with open(ansys_area_file) as f:
            data = f.read()
        self.channel_areas = ast.literal_eval(data)
        os.remove(ansys_area_file)
        with open(ansys_output_file) as f:
            data = f.read()
        self.ansys_outputs = ast.literal_eval(data)
        os.remove(ansys_output_file)
        self.channel_heatflow = {}
        for key, value in self.ansys_outputs.items():
            # empty results stay None; heat flows are THF_Cooling_circuit_<n>
            if value is None:
                continue
            self.ansys_outputs[key] = float(value.split()[0])
            if key[:20] == "THF_Cooling_circuit_":
                self.channel_heatflow[int(key[20:])] = float(value.split()[0])
            elif key[:25] == "THF_Core_cooling_circuit_":
                k = int(key[25:])
                self.channel_heatflow[k] = float(value.split()[0])
            elif key[:27] == "THF_Cavity_cooling_circuit_":
                k = int(key[27:])
                self.channel_heatflow[k] = float(value.split()[0])

    def print_thermal_results(self):
        """ Print thermal results method
        
        Determines the temperature at the outlet of each circuit and prints the
        output.
        """
        import determine_dittus_boelter as h
        outlet_temperature = h.circuit_temperature(self.water_in_temp, self.channel_areas, self.channel_heatflow, self.circuit_flowrates, self.rho_fluid, self.cp_fluid)
        result_info = "For each circuit, the fluid temperature at the outlet is: \n"
        for key, value in outlet_temperature.items():
            add = " - Circuit {}: {} C \n".format(key, value)
            result_info += add
        else:
            self.text.insert(tk.END, result_info)
            self.text.insert(tk.END, "\n\n")

    def submit_thermal_analysis(self):
        """Submit Thermal Analysis method
        
        Confirms the availability of the inputs necessary to perform a 
        thermal analysis in ANSYS, establishes the connection with ANSYS, and
        submits the analysis to be performed.
        """
        if self.determined_convection_coefficient == False:
            self.determine_convection_coefficient()
        mold_name = "TESTE_MOLD"
        create_folders(self.case_path)
        interface = self
        mode = 1
        self.task = configs.TASKMGR.create_clean_thermal(mold_name, self.mold_file, self.case_path, self.material_path, self.iron_python_sorted_channels, self.water_in_temp, self.avg_conv_coefficient, self.core_surface_hf, self.cavity_surface_hf, self.room_temp, self.mesh, interface, mode)
        script = "start_ext.wbjn"
        anst = threading.Thread(target=(self.start_ansys),
          args=(
         os.path.join(self.case_path, script),))
        anst.daemon = True
        anst.start()

    def start_ansys(self, scriptfile, filepath=None):
        """if filepath is given, the comand to open the .wbpj file is added"""
        if filepath is not None:
            pycmd = '# encoding: utf-8\n# 2021 R1\nSetScriptVersion(Version="21.1.216")\nOpen(FilePath="{}")\nExtensions.LoadExtension(Id="a9cb0180-27cb-45dc-b7f7-c2b7354c3612",Format="Binary")'.format(filepath)
        else:
            pycmd = '# encoding: utf-8\n# 2021 R1\nSetScriptVersion(Version="21.1.216")\nExtensions.LoadExtension(Id="a9cb0180-27cb-45dc-b7f7-c2b7354c3612",Format="Binary")'
        with open(scriptfile, "w") as f:
            f.write(pycmd)
        cmd = "C:\\Program Files\\ANSYS Inc\\v252\\Framework\\bin\\Win64\\RunWB2.exe"
        process = subprocess.Popen([cmd, "-I", "-R", scriptfile])
        with threading.Lock():
            self.task["process"] = process
            self.task["pid"] = process.pid
        return

    def determine_convection_coefficient(self):
        """ Determine convection coefficient method
        
        Determines the convection coefficient and the NTU variable for each
        cooling circuit channel segment.
        
        Then, returns the average value found in each cooling channel.
        """
        if self.circuit_file_interpreted == False:
            self.interpret_circuit_files()
        # One flow solve for all circuits with the total flow rate; the heat of
        # the part is split in half between core and cavity.
        all_channels = dict(self.core_channels)
        all_channels.update(self.cavity_channels)
        solved = h.flow_and_heat_solver(all_channels, self.flowrate, self.mold_temp, self.water_in_temp, self.injection_temp, self.ejection_temp, self.cp_plastic, self.cp_fluid, self.mass, self.cooldown, self.rho_fluid, self.case_path, "All_circuits_plot")
        self.solver_outputs = solved
        convection, heating_power, flowrates = solved[0], solved[1], solved[2]
        self.core_surface_hf = heating_power / 2.0
        self.cavity_surface_hf = heating_power / 2.0
        self.avg_conv_coefficient = {k: float(v) for k, v in convection.items()}
        self.circuit_flowrates = {k: float(v) for k, v in flowrates.items()}
        self.determined_convection_coefficient = True

    def validate_input(self):
        """ Validate input method

        Confirms the correct introduction of inputs in the main window.
        The validation occurs in three phases:
        - Confirms the use of the correct variable type;
        - Confirms that each parameter is physically possible;
        - Confirms the existance of the files referenced.

        Additionally, this method will print warning messages when the user
        inputs questionable values (such as negative water input temperatures).
        """
        # The flow rate entered in L/min is stored in m3/s.
        exception_message_1 = "Invalid thermal analysis inputs. Please note that, except the path and file names, all inputs should be introduced in numeric form.\n\n"
        try:
            self.water_in_temp = float(self.water_in_temp_entry.get())
            self.flowrate = float(self.flowrate_entry.get()) / 60000.0
            self.injection_temp = float(self.injection_temp_entry.get())
            self.ejection_temp = float(self.ejection_temp_entry.get())
            self.cp_plastic = float(self.cp_plastic_entry.get())
            self.cp_fluid = float(self.cp_fluid_entry.get())
            self.rho_fluid = float(self.rho_fluid_entry.get())
            self.core_circuitfile = self.core_circuitfile_entry.get()
            self.cavity_circuitfile = self.cavity_circuitfile_entry.get()
            self.cooldown = float(self.cooldown_entry.get())
            self.mass = float(self.mass_entry.get())
            self.room_temp = float(self.room_temp_entry.get())
            self.spaceclaim_path = self.spaceclaim_path_entry.get()
            self.atol = float(self.atol_entry.get())
            self.mold_temp = float(self.mold_temp_entry.get())
            self.material_path = self.material_path_entry.get()
            self.mold_file = self.mold_file_entry.get()
            self.mesh = float(self.mesh_entry.get())
            self.case_path = self.case_path_entry.get()
        except:
            self.text.insert(tk.END, exception_message_1)
            self.text.insert(tk.END, "\n\n")
            raise Exception(exception_message_1)

        exception_message_2 = "Invalid thermal analysis inputs. Please consider that: \n- The water flowrate, specific heats, initial cooling time,   fluid density, injection temperature, and mesh size should   not be lower or equal to 0. \n- The mass of the plastic part and node search radius should   not be a negative number. \n- The temperatures specified should not be lower than the   absolute temperature in Celsius (-273.15C).\n- Cooling circuit, mold, and material library files must be   identified with a full path or exist in a path relative to   the current working directory.\n- Folders must be defined with a full path location.\n"
        if (self.flowrate <= 0 or self.cp_plastic <= 0 or self.cp_fluid <= 0
                or self.rho_fluid <= 0 or self.cooldown <= 0 or self.mass < 0
                or self.water_in_temp <= -273.15 or self.injection_temp <= -273.15
                or self.ejection_temp <= -273.15 or self.room_temp <= -273.15
                or self.mold_temp <= -273.15 or self.atol < 0 or self.mesh <= 0):
            self.text.insert(tk.END, exception_message_2)
            self.text.insert(tk.END, "\n\n")
            raise Exception(exception_message_2)

        raise_folder_error = False
        missing_folders = ""
        exception_message_3 = "The following folder(s) could not found at the expected directory: {}\nNote: Please, introduce only the folder path.\n\n"
        if os.path.exists(self.spaceclaim_path) == False:
            raise_folder_error = True
            if self.spaceclaim_path == "":
                self.spaceclaim_path = "Spaceclaim.exe folder location"
            missing_folders += "\n - " + self.spaceclaim_path
        if os.path.exists(self.case_path) == False:
            raise_folder_error = True
            if self.case_path == "":
                self.case_path = "Working directory"
            missing_folders += "\n - " + self.case_path
        if raise_folder_error == True:
            exception_message_3 = exception_message_3.format(missing_folders)
            self.text.insert(tk.END, exception_message_3)
            self.text.insert(tk.END, "\n\n")
            raise Exception(exception_message_3)

        missing_files = ""
        raise_file_error = False
        exception_message_4 = "The following file(s) could not be found at the expected directory: {}"
        if self.core_circuitfile == "":
            raise_file_error = True
            self.core_circuitfile = "Core cooling circuit file"
            missing_files += "\n - " + self.core_circuitfile
        else:
            if os.path.isabs(self.core_circuitfile) == False:
                self.core_circuitfile = os.path.join(self.case_path, self.core_circuitfile)
            if os.path.exists(self.core_circuitfile) == False:
                raise_file_error = True
                if self.core_circuitfile == "":
                    self.core_circuitfile = "Core cooling circuit file"
                missing_files += "\n - " + self.core_circuitfile
        if self.cavity_circuitfile == "":
            raise_file_error = True
            self.cavity_circuitfile = "Cavity cooling circuit file"
            missing_files += "\n - " + self.cavity_circuitfile
        else:
            if os.path.isabs(self.cavity_circuitfile) == False:
                self.cavity_circuitfile = os.path.join(self.case_path, self.cavity_circuitfile)
            if os.path.exists(self.cavity_circuitfile) == False:
                raise_file_error = True
                if self.cavity_circuitfile == "":
                    self.cavity_circuitfile = "Cavity cooling circuit file"
                missing_files += "\n - " + self.cavity_circuitfile
        if self.mold_file == "":
            raise_file_error = True
            self.mold_file = "Mold file"
            missing_files += "\n - " + self.mold_file
        else:
            if os.path.isabs(self.mold_file) == False:
                self.mold_file = os.path.join(self.case_path, self.mold_file)
            if os.path.exists(self.mold_file) == False:
                raise_file_error = True
                if self.mold_file == "":
                    self.mold_file = "Mold file"
                missing_files += "\n - " + self.mold_file
        # The material database file is not checked here.
        if raise_file_error == True:
            exception_message_4 = exception_message_4.format(missing_files)
            self.text.insert(tk.END, exception_message_4)
            self.text.insert(tk.END, "\n\n")
            raise Exception(exception_message_4)

        warning_message = "WARNING - potentially incorrect input \nThe user has specified at least one of the following potentially incorrect requirements: \n- water input temperature lower or equal to 0C. \n- water input temperature larger than 100C. \n- injection temperature lower or equal to 0C. \n- ejection temperature lower or equal to 0C. \n- part or mold temperature lower or equal to 0C. \n- part mass equal to 0 kg. \nThe program will accept this value and continue its execution.If these inputs do not correspond to the intended values, please cancel the current operation and restart the program.\n\n"
        if (self.water_in_temp <= 0 or self.water_in_temp >= 100
                or self.injection_temp <= 0 or self.ejection_temp <= 0
                or self.mold_temp <= 0 or self.mass == 0):
            self.text.insert(tk.END, warning_message)
            self.text.insert(tk.END, "\n\n")
            print(warning_message)
        validation_message = "The user inputs have been validated.\n\n"
        self.text.insert(tk.END, validation_message)
        self.text.insert(tk.END, "\n\n")
        print(validation_message)

    def circuit_mapping(self):
        """ Circuit mapping method
        
        Extracts the information from the cooling circuit files, validates the
        information obtained, and builds three variables storing the sequence
        of segments for each circuit, their diameter, and location.
        """
        info_message = "Reading the cooling circuit files.\n\n"
        self.text.insert(tk.END, info_message)
        self.text.insert(tk.END, "\n\n")
        self.send_file_to_spaceclaim(self.core_circuitfile, "core")
        self.send_file_to_spaceclaim(self.cavity_circuitfile, "cavity")
        self.read_circuit_info_from_spaceclaim()
        self.validate_circuit_info()
        info_message = "Sorting the cooling circuits information. \n\n"
        self.text.insert(tk.END, info_message)
        self.text.insert(tk.END, "\n\n")
        n_channels = self.find_initial_channel_diameters()
        self.find_baffles()
        self.channel_baffles = {}
        self.channel_lines = {}
        for key, value in self.channel_segments.items():
            if type(value) != list:
                self.channel_lines[key] = value
            else:
                self.channel_baffles[key] = value
        else:
            self.channel_lines = self.sort_multiple_circuits(self.channel_lines)
            self.delete_small_segments()
            self.sorted_channels = self.introduce_baffles(self.channel_lines, self.channel_baffles)
            self.sorted_channels = self.renumber_channels(self.sorted_channels)
            if n_channels != len(self.sorted_channels):
                warning_message = "WARNING: potential error in the cooling circuit IGES file. The program expected {} cooling circuit channel(s), which are identified by a blue circle in the IGES file. However, after sorting the line segments, the program found {} cooling circuit channels. This difference may be caused by the use of a wrong color code when identifying the cooling fluid inputs or due to an incorrect connection of the lines in the IGES file. Although the program will continue working, the user is advised to review the cooling circuit IGES file.\n\n".format(n_channels, len(self.sorted_channels))
                print(warning_message)
                self.text.insert(tk.END, warning_message)
                self.text.insert(tk.END, "\n\n")
            self.propagate_diameters()
            self.orient_channels()
            self.iron_python_sorted_channels = self.iron_python_array_converter()
            self.core_channels, self.cavity_channels = self.identify_core_and_cavity_channels()

    def renumber_channels(self, sorted_channels):
        """ Renumber channels method
        
        Edits the dictionary keys, numbering the circuits from 1, to improve 
        the circuit readability.
        
        Input:
        ------
        - sorted_channels (dict): dictionary whose keys are going to be
          updated.
          
        Output:
        -------
        - renumbered_channels (dict): dictionary with the updated keys.
        """
        i = 0
        renumbered_channels = {}
        for item in sorted_channels.values():
            i += 1
            renumbered_channels[i] = item
        else:
            return renumbered_channels

    def introduce_baffles(self, channel_lines, channel_baffles):
        """ Introduce baffles method
        
        Iterates over a dictionary with the sorted channel lines and introduces
        the baffles at the corresponding connection points.
        
        Input:
        ------
        - channel_lines (dict): dictionary with the entities of the 
          "channel_segments" class attribute whose parameter "baffle" is set to
          false.
        - channel_baffles (dict): dictionary with the entities of the 
          "channel_segments" class attribute whose parameter "baffle" is set to
          true.
        
        Output:
        -------
        - channel_lines(dict): dictionary with the complete cooling circuit
          information (with lines and baffles connected).
        """
        iter_channel_baffles = deepcopy(channel_baffles)
        iter_channel_lines = deepcopy(channel_lines)
        for baffle_key, baffle in iter_channel_baffles.items():
            for line_key, circuit in iter_channel_lines.items():
                for segment in circuit:
                    if np.isclose((segment["end"]),
                      (baffle[0]["start"]),
                      rtol=0,
                      atol=(self.atol)).all():
                        i = self.get_list_index(channel_lines[line_key], segment)
                        channel_lines[line_key] = channel_lines[line_key][:i + 1] + baffle + channel_lines[line_key][i + 1:]
                        if baffle_key in channel_baffles.keys():
                            del channel_baffles[baffle_key]
        if len(channel_baffles) > 0:
            i = max(channel_lines.keys()) + 1
            for key, item in channel_baffles.items():
                channel_lines[i] = item
                i += 1
        return channel_lines

    def get_list_index(self, dict_list, target_dict):
        """ Get list index method
        
        Finds the index of a target dictionary in a list of dictionaries.
        
        Inputs:
        -------
        - dict_list (list): list of dictionaries where the target dictionary
          should be.
        - target_dict (dict): dictionary to be searched for.
        
        Output:
        -------
        - index (int): index defining the position of target_dict in dict_list.
        """
        for index, value in enumerate(dict_list):
            if self.dict_comparison(value, target_dict):
                return index
        else:
            raise Exception("Method 'get_list_index' could not find the target dictionary.")

    def identify_core_and_cavity_channels(self):
        """ Identify core and cavity channels method
        
        Separates the sorted_channels class attribute into two equivalent 
        variables, for the core and cavity cooling circuit channels, 
        respectively.
        """
        core_channels = {}
        cavity_channels = {}
        for key, circuit in self.sorted_channels.items():
            if circuit[0]["zone"] == "core":
                core_channels[key] = circuit
            elif circuit[0]["zone"] == "cavity":
                cavity_channels[key] = circuit
            else:
                raise Exception("Unexpected zone definition found in 'identify_core_and_cavity_channels' method of class 'ThermalGUI'.")
        else:
            return (core_channels, cavity_channels)

    def iron_python_array_converter(self):
        """ Iron Python array converted method
        
        Converts the numpy arrays in the sorted_channels attribute to tuples.
        This procedure is required as Spaceclaim uses Iron Python, and it does
        not have the numpy module available.
        """
        iron_python_channels = deepcopy(self.sorted_channels)
        for key, channel in iron_python_channels.items():
            for segment in channel:
                # plain floats, so that str() gives numbers IronPython can read
                segment["start"] = tuple(float(c) for c in segment["start"])
                segment["end"] = tuple(float(c) for c in segment["end"])
                if segment["diameter"] is not None:
                    segment["diameter"] = float(segment["diameter"])
        return iron_python_channels

    def send_file_to_spaceclaim(self, circuitfile, zone):
        """ Send file to spaceclaim method
        
        Communicates with spaceclaim, providing the instructions to open the
        specified IGS file, read it, and save a file with its relevant
        information.
        
        Inputs:
        -------
        - circuitfile (str): path to the circuit file to be interpreter in
          spaceclaim.
        - zone (str): string with either defining if the circuitfile belongs to
          the core or cavity part ("core" or "cavity").
        """
        if os.path.isabs(circuitfile) == False:
            input_file_path = os.path.join(self.case_path, circuitfile)
        else:
            if os.path.isabs(circuitfile) == True:
                input_file_path = circuitfile
            else:
                exception_message = "Unexpected path definition in 'send_file_to_spaceclaim' method of class 'ThermalGUI'.\n\n"
                self.text.insert(tk.END, exception_message)
                self.text.insert(tk.END, "\n\n")
                raise Exception(exception_message)
        output = zone + "_output.txt"
        output_file_path = os.path.join(self.case_path, output)
        error_file_path = os.path.join(self.case_path, "error_file.txt")
        temp_file_path = os.path.join(self.case_path, "temp_file.py")
        spaceclaim_path = os.path.join(self.spaceclaim_path, "spaceclaim.exe")
        import template_read_IGES_in_spaceclaim as template_file
        data = template_file.data
        content = "input_file_path = r'" + input_file_path + "'\n" + "output_file_path = r'" + output_file_path + "'\n" + "error_file_path = r'" + error_file_path + "'\n" + "zone = r'" + zone + "'\n" + data
        file = open(temp_file_path, "w+")
        file.write(content)
        file.close()
        info = '""{}"/RunScript="{}" /Splash=False /Welcome=False /ExitAfterScript=True"'.format(spaceclaim_path, temp_file_path)
        os.system(info)
        # waits until either the output or the error file exists
        while os.path.isfile(output_file_path) == False and os.path.isfile(error_file_path) == False:
            time.sleep(0.5)
        if os.path.isfile(error_file_path):
            os.remove(temp_file_path)
            with open(error_file_path, "r") as f:
                error_lines = f.readlines()
            error_message = ""
            for line in error_lines:
                error_message += str(line) + "\n"
            os.remove(error_file_path)
            self.text.insert(tk.END, error_message)
            self.text.insert(tk.END, "\n\n")
            # stop here with SpaceClaim's message
            raise Exception(error_message)
        elif os.path.isfile(output_file_path):
            os.remove(temp_file_path)
        else:
            exception_message = "An unexpected interaction occurred with Spaceclaim when reading the cooling circuit IGES file."
            self.text.insert(tk.END, exception_message)
            self.text.insert(tk.END, "\n\n")
            raise Exception(exception_message)

    def dict_comparison(self, dict_1, dict_2):
        """ Dictionary comparison method
        
        Compares two dictionaries. Returns True if they are equal.
        
        Inputs:
        -------
        - dict_1, dict_2 (dict): dictionaries to be compared.
        
        Output:
        -------
        - equal (bool): indicates if they are equal (True) or equal
          (False).
        """
        equal = False
        try:
            cond_1 = dict_1.keys() == dict_2.keys()
        except:
            return equal
        if cond_1:
            tests = []
            for key, item in dict_1.items():
                if type(item) == np.ndarray:
                    tests.append((item == dict_2[key]).all())
                else:
                    tests.append(all([item == dict_2[key]]))
            equal = all(tests)
        return equal

    def new_dict_entry(self, dict_1, dict_of_dicts):
        """ New dictionary entry method
        
        Checks if a dictionary (dict_1) is a new entry on a pre-existing 
        dictionary of dictionaries (dict_of_dicts).
        
        Inputs:
        -------
        - dict_1 (dict): dictionaries to be compared.
        - dict_of_dicts (dict): dictionary of dictionaries, where dict_1 should
          be searched for.
        
        Output:
        -------
        - new_entry (bool): indicates if dict_1 is a new entry (True) or not
          (False).
        """
        if len(dict_of_dicts) == 0:
            new_entry = True
            return new_entry
        if len(dict_of_dicts) == 1:
            entry = list(dict_of_dicts.values())[0]
            new_entry = not self.dict_comparison(dict_1, entry)
            return new_entry
        entry_check = list(set([self.dict_comparison(dict_1, entry) for entry in dict_of_dicts.values()]))
        if len(entry_check) == 1:
            if entry_check[0] == True:
                new_entry = False
            elif entry_check[0] == False:
                new_entry = True
            else:
                exception_message = "Unexpected value found in 'new_dict_entry' method of class 'ThermalGUI'.\n\n"
                self.text.insert(tk.END, exception_message)
                self.text.insert(tk.END, "\n\n")
                raise Exception(exception_message)
        elif len(entry_check) > 1:
            new_entry = False
            return new_entry
        else:
            exception_message = "Unexpected length found in 'new_dict_entry' method of class 'ThermalGUI'.\n\n"
            self.text.insert(tk.END, exception_message)
            self.text.insert(tk.END, "\n\n")
            raise Exception(exception_message)
        return new_entry

    def read_circuit_info_from_python(self):
        """ Read circuit information method (from python)
        
        ------------------------ NOT UPDATED ---------------------------------
        This function does not consider any updates to the auxiliary functions
        included. It also does not work given the limitations of the pyiges
        module.
        ----------------------------------------------------------------------
        
        Reads the circuit file (.igs format) and extracts the information 
        describing the start, intermediate, and end coordinates of the each
        tube.
        
        For each tube, the information is stored as a dict of dictionaries.
        Each dictionary contains four keywords ('start', 'end', 'diameter',
        and 'baffle') referring to the relevant coordinates of each segment of
        the tube, their diameter, and if they represent a baffle.
        
        The information of each tube is stored in a dictionary.
        The global structure can be described as follows:
            dict_of_tubes{tube_1, tube_2, ..., tube_n}, where
            tube_x = [segment_1, segment_2, ..., segment_n], where
            segment_x = {
                'start': start_coords, 'end': end_coords,
                'diameter': diameter, 'baffle': False
            }
        The start_coordinates/end_coords are arrays, and the diameter a float.
        
        Outputs:
        --------
        - circuit_info (dict): dictionary with the information of each tube,
        following the structure described above.
        """
        iges = pyiges.read(self.circuitfile)
        self.node_index = {}
        self.channel_segments = {}
        self.channel_circles = {}
        self.channel_nodes = pd.DataFrame(columns=[
         'coords', 'channels', 'diameter', 'color', 'baffle'])
        i = 0
        j = 0
        for item in iges:
            if item.d["entity_type_number"] == 110:
                temp_dict = {'start':(np.round)(item.coordinates[0], 3),  'end':(np.round)(item.coordinates[1], 3), 
                 'diameter':None, 
                 'baffle':False}
                new_entry = self.new_dict_entry(temp_dict, self.channel_segments)
                if new_entry == True:
                    i += 1
                    self.channel_segments[i] = temp_dict
                    self.node_coordinate_recorder(self.channel_segments[i], i)
            elif item.d["entity_type_number"] == 126:
                for k in range(0, len(item.control_points) - 1):
                    temp_dict = {'start':(np.round)(np.array(item.control_points[k]), 3), 
                     'end':(np.round)(np.array(item.control_points[k + 1]), 3), 
                     'diameter':None, 
                     'baffle':False}
                    new_entry = self.new_dict_entry(temp_dict, self.channel_segments)
                    if new_entry == True:
                        i += 1
                        self.channel_segments[i] = temp_dict
                        self.node_coordinate_recorder(self.channel_segments[i], i)

            elif item.d["entity_type_number"] == 100:
                if item.x1 == item.x2:
                    if item.y1 == item.y2:
                        transform = item.transform
                        coords = [transform.t1, transform.t2, transform.t3]
                        radius = ((item.x - item.x1) ** 2 + (item.y - item.y1) ** 2) ** 0.5
                        diameter = np.round(2.0 * radius, 3)
                        temp_dict = {'centre':(np.round)(np.array(coords), 3), 
                         'diameter':diameter, 
                         'color':(self.get_iges_color_number)(item)}
                        new_entry = self.new_dict_entry(temp_dict, self.channel_circles)
                        if new_entry == True:
                            j += 1
                            self.channel_circles[j] = temp_dict
                            self.circle_coordinate_recorder(self.channel_circles[j], j)

    def read_circuit_info_from_spaceclaim(self):
        """ Read circuit information method (from spaceclaim)
        
        Reads the circuit file (.txt format) and extracts the information 
        describing the start, intermediate, and end coordinates of the each
        tube.
        
        For each tube, the information is stored as a dict of dictionaries.
        Each dictionary contains four keywords ('start', 'end', 'diameter',
        and 'baffle') referring to the relevant coordinates of each segment of
        the tube, their diameter, and if they represent a baffle.
        
        The information of each tube is stored in a dictionary.
        The global structure can be described as follows:
            dict_of_tubes = {tube_1, tube_2, ..., tube_n}, where
            tube_x = [segment_1, segment_2, ..., segment_n], where
            segment_x = {
                'start': start_coords, 'end': end_coords,
                'diameter': diameter, 'baffle': False, 'zone': zone
            }
        The start_coordinates/end_coords are arrays, and the diameter a float.
        """
        i = 0
        j = 0
        self.channel_segments = {}
        self.channel_circles = {}
        self.node_index = {}
        self.channel_nodes = pd.DataFrame(columns=[
         'coords', 'channels', 'diameter', 'color', 'baffle', 
         'zone'])
        zone = "core"
        circles, splines, lines = self.get_file_info(zone)
        i, j = self.extract_file_info(circles, splines, lines, i, j, zone)
        zone = "cavity"
        circles, splines, lines = self.get_file_info(zone)
        i, j = self.extract_file_info(circles, splines, lines, i, j, zone)

    def get_file_info(self, zone):
        """ Get file info method
        
        Opens the core or cavity output text file, and retrieves the 'circles', 
        'splines', and 'lines' variables.
        
        Inputs:
        -------
        - zone (str): string with either defining if the circuitfile belongs to
          the core or cavity part ("core" or "cavity").
        
        Output:
        -------
        - circles, splines, lines (lists): lists with the information regarding
          the circles, splines, and lines found in the IGES file.
        """
        file_name = zone + "_output.txt"
        file_path = os.path.join(self.case_path, file_name)
        with open(file_path) as f:
            file_lines = f.readlines()
        circles = ast.literal_eval(file_lines[0])
        splines = ast.literal_eval(file_lines[1])
        lines = ast.literal_eval(file_lines[2])
        return (
         circles, splines, lines)

    def extract_file_info(self, circles, splines, lines, i, j, zone):
        """ Extract file info method
        
        Iterates over the entities found in the circles, splines, and lines 
        found in the IGES file, and records them in the input dictionaries.
        
        This method also checks if there are duplicate entities, in which case,
        they are not considered.
        
        Inputs:
        -------
        - circles, splines, lines (lists): lists with the information regarding
          the circles, splines, and lines found in the IGES file.
        - i, j (int): counters identifying the number of lines and circles,
          respectively.
        - zone (str): string with either defining if the circuitfile belongs to
          the core or cavity part ("core" or "cavity").
        
        Outputs:
        --------
        - i, j (int): counters identifying the number of lines and circles,
          respectively.
        """
        # lines, splines and circles in turn; the file is removed at the end
        for line in lines:
            temp_dict = {'start':(np.round)(line["start"], 3),  'end':(np.round)(line["end"], 3),
             'diameter':None,
             'baffle':False,
             'zone':zone}
            new_entry = self.new_dict_entry(temp_dict, self.channel_segments)
            if new_entry == True:
                i += 1
                self.channel_segments[i] = temp_dict
                self.node_coordinate_recorder(self.channel_segments[i], i, zone)
        # a spline is stored as start [p0, p1] and end [p1, p2]
        for spline in splines:
            # one segment per stored piece (start[k] -> end[k]), so the middle
            # point of a curved channel is kept
            pieces = [(spline["start"][k], spline["end"][k]) for k in range(len(spline["start"]))]
            for piece_start, piece_end in pieces:
                temp_dict = {'start':(np.round)(piece_start, 3),  'end':(np.round)(piece_end, 3),
                 'diameter':None,
                 'baffle':False,
                 'zone':zone}
                new_entry = self.new_dict_entry(temp_dict, self.channel_segments)
                if new_entry == True:
                    i += 1
                    self.channel_segments[i] = temp_dict
                    self.node_coordinate_recorder(self.channel_segments[i], i, zone)
        for circle in circles:
            j += 1
            # the diameter measured from the circle radius
            diameter = circle.get("true_diameter", circle["diameter"])
            temp_dict = {'centre':(np.round)(circle["centre"], 3),
             'diameter':(np.round)(diameter, 3),
             'color':circle["color"],
             'zone':zone}
            new_entry = self.new_dict_entry(temp_dict, self.channel_circles)
            if new_entry == True:
                self.channel_circles[j] = temp_dict
                self.circle_coordinate_recorder(self.channel_circles[j], j, zone)
        file_name = zone + "_output.txt"
        file_path = os.path.join(self.case_path, file_name)
        os.remove(file_path)
        return (
         i, j)

    def find_index(self, node):
        """ Find index method
        
        Finds the key to a dictionary attribute 'node_index' of class 
        'ThermalGUI', matching the coordinates of a given input node.
        
        Input:
        ------
        - node (np.array): vector with the node coordinates
        
        Output:
        -------
        - key (int): key to the dictionary 'node_index', defined as an 
          attribute of the class 'ThermalGUI'.
        """
        # raises only after checking every node
        for key, value in self.node_index.items():
            if (value == node).all():
                return key
        exception_message = "The 'find_index' method could not find a node with coordinates {} in the 'node_index' attribute of class 'ThermalGUI'.\n\n".format(node)
        self.text.insert(tk.END, exception_message)
        self.text.insert(tk.END, "\n\n")
        raise Exception(exception_message)

    def previous_entry_check(self, node):
        """ Previous entry check method
        
        Confirms if a given node coordinate matches a previous entry or not.
        
        Input:
        ------
        - node (np.array): vector with the node coordinates
        
        Output:
        -------
        - bool (bool): True if the node coordinate matches a previous entry.
          Otherwise returns False.
        """
        if any(((node == x).all() for x in self.node_index.values())) == True:
            return True
        if any(((node == x).all() for x in self.node_index.values())) == False:
            return False
        exception_message = "Unexpected behaviour found in 'previous_entry_check' method of class 'ThermalGUI'.\n\n"
        self.text.insert(tk.END, exception_message)
        self.text.insert(tk.END, "\n\n")
        raise Exception(exception_message)

    def node_coordinate_recorder(self, segment, i, zone):
        """ Node coordinate recorder method
        
        Checks if the coordinates of a segment were already added to a node
        record and indicates the segments connected to each node.
        
        The data is stored in the class attribute 'channel_nodes'.
        
        Input:
        ------
        - segment (dict): dictionary with the start, end, and diameter of
          a cooling channel segment.
        - i (int): key of the 'channel_segments' class attribute.
        - zone (str): string with either defining if the circuitfile belongs to
          the core or cavity part ("core" or "cavity").
        """
        for node in (
         segment["start"], segment["end"]):
            old_entry = self.previous_entry_check(node)
            if old_entry == False:
                self.channel_nodes = _append_row(self.channel_nodes, {'coords':node,
                 'channels':[i],  'diameter':[],  'color':[],  'baffle':False,
                 'zone':zone})
                index = len(self.channel_nodes) - 1
                self.node_index[index] = node
            elif old_entry == True:
                index = self.find_index(node)
                self.channel_nodes.loc[index]["channels"].append(i)
            else:
                exception_message = "Unexpected value for 'old_entry' found in nested method 'coordinate_recorder' of method 'read_circuit_info' in class 'GUI'."
                self.text.insert(tk.END, exception_message)
                self.text.insert(tk.END, "\n\n")
                raise Exception(exception_message)

    def circle_coordinate_recorder(self, circle, j, zone):
        """ Coordinate recorder method
        
        Checks if the coordinates of a circle centre were already added to a 
        node record and indicates the segments connected to each node.
        
        The data is stored in the class attribute 'channel_nodes'.
        
        Input:
        ------
        - circle (dict): dictionary with the centre coordinates, diameter, and 
          color of a circle used to describe the cooling channel segments.
        - j (int): key of the 'channel_circles' class attribute.
        - zone (str): string with either defining if the circuitfile belongs to
          the core or cavity part ("core" or "cavity").
        """
        node = circle["centre"]
        diameter = circle["diameter"]
        color = circle["color"]
        old_entry = self.previous_entry_check(node)
        if old_entry == False:
            # circles on line ends never take this branch: lines are recorded first
            self.channel_nodes = _append_row(self.channel_nodes, {'coords':node,
             'channels':[],  'diameter':[circle],  'color':[
              color],
             'baffle':False,  'zone':zone})
            index = len(self.channel_nodes) - 1
            self.node_index[index] = node
        else:
            if old_entry == True:
                index = self.find_index(node)
                self.channel_nodes.loc[index]["diameter"].append(diameter)
                self.channel_nodes.loc[index]["color"].append(color)
            else:
                exception_message = "Unexpected value for 'old_entry' found in nested method 'coordinate_recorder' of method 'read_circuit_info' in class 'GUI'.\n\n"
                self.text.insert(tk.END, exception_message)
                self.text.insert(tk.END, "\n\n")
                raise Exception(exception_message)

    def get_iges_color_number(self, item):
        """ Get IGES color number method
        
        Identifies the color used to paint a given IGES item.
        
        Returns the name of the color (str), or 'None' if the item is not 
        painted.
        
        Input:
        ------
        - item (IGES item): IGES item to be evaluated.

        Output:
        -------
        - color (str): name of the color. Returns None if the item is not 
          painted.

        """
        color_number = {
         0: None,
         1: 'Black',
         2: 'Red',
         3: 'Green',
         4: 'Blue',
         5: 'Yellow',
         6: 'Magenta',
         7: 'Cyan',
         8: 'White'}
        color_id = item.d["color_number"]
        if color_id in color_number.keys():
            return color_number[color_id]
        exception_message = "Unexpected IGES color ID found in 'get_iges_color_number' method of class 'ThermalGUI' when evaluating an IGES item with entity type number {}.\n\n".format(item.d["entity_type_number"])
        self.text.insert(tk.END, exception_message)
        self.text.insert(tk.END, "\n\n")
        raise Exception(exception_message)

    def channel_report_text(self):
        """ Channel report text method
        
        Returns a string with a simple message regarding the number of channels
        found in the .igs file and the coordinates of each segment.
        
        Output:
        -------
        - sorted_segments_str (str): summary report of the channels found.
        """
        sorted_segments_str = "The program has found {} cooling channel(s) in the following circuit files:\n - {} \n - {}.\n\n".format(len(self.sorted_channels), self.core_circuitfile, self.cavity_circuitfile)
        for j, channel in self.sorted_channels.items():
            zone = channel[0]["zone"]
            sorted_segments_str += "The segment coordinates of {} channel {} are: \n".format(zone, j)
            i = 1
            for item in self.sorted_channels[j]:
                if type(item["diameter"]) == type(None):
                    d_info = "None"
                else:
                    d_info = item["diameter"]
                add = "{}: {}, {}, diameter: {} , baffle: {}\n".format(i, item["start"], item["end"], d_info, item["baffle"])
                sorted_segments_str += add
                i += 1
            else:
                sorted_segments_str += "\n"

        else:
            return sorted_segments_str

    def validate_circuit_info(self):
        """ Validate circuit info method
        
        Reviews the information extracted from the cooling circuit IGES file.
        If multiple concentric circles are found, it assumes the smallest
        diameter. If multiple concentric circles with different colors are
        found, raises an exception, as this represents an unexpected case.
        """
        for index, row in self.channel_nodes.iterrows():
            if len(row["diameter"]) >= 2:
                row["diameter"] = [
                 min(row["diameter"])]
            row["color"] = list(set(row["color"]))
            # the reduced values go into the table itself (row is a copy)
            self.channel_nodes.at[index, "diameter"] = row["diameter"]
            self.channel_nodes.at[index, "color"] = row["color"]
            if len(row["color"]) >= 2:
                exception_message = "ERROR - Unexpected IGES entity convention.\nThe program found concentric circles with different color codes. Please correct this situation in the cooling circuit IGES file before running the program again.\n\n"
                self.text.insert(tk.END, exception_message)
                self.text.insert(tk.END, "\n\n")
                raise Exception(exception_message)

    def sort_multiple_circuits(self, channel_segments):
        """ Sort multiple circuits method
        
        Applies the 'sort_circuit' method multiple times, allowing the 
        organization of tube segments considering that they may belong to 
        multiple cooling channels.
        
        Inputs:
        -------
        - channel_segments (dict): dictionary of dictionaries with the 
          information of the segments of a given tube.

        Outputs:
        --------
        - new_channel_segments (dict): dictionary with the list of segments 
          that belong to each cooling circuit. The segments are sorted so that 
          the end of one segment is coincident with the start coordinates of 
          the next segment.
        """
        new_channel_segments = {}
        removed_segments = True
        for key, value in channel_segments.items():
            if type(value) == list:
                new_channel_segments[key] = value
            elif type(value) != list:
                new_channel_segments[key] = [
                 value]
            else:
                exception_message = "Unexpected Channel_segment type found in 'sort_multiple_circuits' method of class 'ThermalGUI'.\n\n"
                self.text.insert(tk.END, exception_message)
                self.text.insert(tk.END, "\n\n")
                raise Exception(exception_message)
        else:
            while removed_segments:
                initial_number = len(new_channel_segments)
                new_channel_segments = self.sort_circuit(new_channel_segments)
                removed_segments = initial_number - len(new_channel_segments)

            return new_channel_segments

    def sort_circuit(self, channel_segments):
        """ Sort circuit method
        
        The sort circuit method organizes the segments of a given tube, 
        returning a sorted list. The end coordinates of a given segment is
        coincident with the starting coordinates of the following segment, and
        vice-versa. 
        
        If necessary, the code will rotate the segment, replacing the start and
        end coordinates of a segment.

        Inputs:
        -------
        - channel_segments (dict): dictionary of lists with the 
          information of the segments of a given tube.

        Outputs:
        --------
        - sorted_segments (list): list with the dictionaries of each segment of
          a tube. The segments are sorted so that the end of one segment is
          coincident with the start coordinates of the next segment.
        """
        i = 1
        available_segments = deepcopy(channel_segments)
        removed_segments = True
        sorted_segments = {}
        sorted_segments[list(available_segments.keys())[0]] = list(available_segments.values())[0]
        del available_segments[list(available_segments.keys())[0]]
        while len(available_segments) != 0:
            if removed_segments == 0:
                i += 1
                removed_segments = True
                sorted_segments[i] = list(available_segments.values())[0]
                del available_segments[list(available_segments.keys())[0]]
            else:
                if removed_segments != 0:
                    remaining_segments = deepcopy(available_segments)
                    initial_number = len(remaining_segments)
                    for key in available_segments.keys():
                        segment = available_segments[key]
                        sorted_segments, remaining_segments = self.connect_segments(sorted_segments, i, segment, remaining_segments, key)

                else:
                    exception_message = "Unexpected value found for 'removed_segments' variable in 'sort_circuit' method of class 'GUI'.\n\n"
                    self.text.insert(tk.END, exception_message)
                    self.text.insert(tk.END, "\n\n")
                    raise Exception(exception_message)
            removed_segments = initial_number - len(remaining_segments)
            available_segments = remaining_segments

        return sorted_segments

    def connect_segments(self, sorted_segments, i, segment, remaining_segments, key):
        """ Connect segments method
        
        Checks if a new segment (variable 'segment') can be connected to 
        a previously existing sequence (variable 'sorted_segments').
        
        If they can be connected, adds the segment to the sequence and removes
        it from the dictionary with the remaining segments (variable 
        'remaining_segments'). Otherwise, returns the input variables 
        unchanged.
        
        Inputs:
        -------
        - sorted_segments (dict): dict with the lists of previously connected 
          segments.
        - i (int): current index of the sequence of sorted segments.
        - segment (list): list with the new segment (or sequence of sorted 
          segments to be evaluated).
        - remaining_segments (dict): dictionary with the remaining unsorted
          segments.
        - key (int): key to the dictionary with the remaining segments.
        """
        if np.isclose((sorted_segments[i][-1]["end"]),
          (segment[0]["start"]),
          rtol=0,
          atol=(self.atol)).all():
            sorted_segments[i] += segment
            del remaining_segments[key]
        elif np.isclose((sorted_segments[i][-1]["end"]),
          (segment[-1]["end"]),
          rtol=0,
          atol=(self.atol)).all():
            del remaining_segments[key]
            segment = self.invert_segment(segment)
            sorted_segments[i] += segment
        elif np.isclose((sorted_segments[i][0]["start"]),
          (segment[0]["start"]),
          rtol=0,
          atol=(self.atol)).all():
            del remaining_segments[key]
            segment = self.invert_segment(segment)
            sorted_segments[i] = segment + sorted_segments[i]
        elif np.isclose((sorted_segments[i][0]["start"]),
          (segment[-1]["end"]),
          rtol=0,
          atol=(self.atol)).all():
            del remaining_segments[key]
            sorted_segments[i] = segment + sorted_segments[i]
        return (
         sorted_segments, remaining_segments)

    def invert_segment(self, segment):
        """ Invert segment method
        
        Inverts the order of a list of segments, then replaces the start and
        end coordinates of each line accordingly.
        
        Input:
        ------
        - segment (list): list of dictionaries with the start, end and diameter
          of a segment line.
         
        Output:
        -------
        - segment (list): inverted list.
        """
        segment.reverse()
        for item in segment:
            item_s = item["start"]
            item_e = item["end"]
            item["start"] = item_e
            item["end"] = item_s
        else:
            return segment

    def find_initial_channel_diameters(self):
        """ Find Initial Channel Diameters method
        
        Iterates over each node and determines if it corresponds to the 
        beginning of a cooling circuit segment.
        
        The beginning of the circuit is identified by a node that is coincident
        with the centre of a blue circle and is connected to only one segment.
        
        If so, records the index of the corresponding segment in a list and
        updates the diameter value.
        
        The function will count the number of starting points, to be used
        as a parameter of quality control of the cooling circuit IGES file.
        
        Output:
        -------
        - start_channels (int): expected number of cooling circuits to be found
          in the cooling circuit IGES file.
        """
        start_channels = []
        self.start_coordinates = []
        for i, row in self.channel_nodes.iterrows():
            if row["color"] == ["Blue"]:
                if len(row["channels"]) == 1:
                    channel_index = row["channels"][0]
                    diameter = row["diameter"][0]
                    self.channel_segments[channel_index]["diameter"] = diameter
                    start_channels.append(row["channels"][0])
                    self.start_coordinates.append(row["coords"])
        number_channels = len(start_channels)
        if number_channels == 0:
            exception_message = "The program did not find any channel start points. Please review the cooling circuit IGES file.\n\n"
            self.text.insert(tk.END, exception_message)
            self.text.insert(tk.END, "\n\n")
            raise Exception(exception_message)
        return number_channels

    def find_baffles(self):
        """ Find baffles method
        
        Identifies the cooling circuit baffles based on the 'channel_nodes'
        attribute of class 'ThermalGUI'.
        
        It is assumed that the baffles are located in nodes connected to a 
        single line segment and whose coordinates are coincident with the
        centre of a black colored circle.
        
        For each baffle found, edits the corresponding entry in the 
        'channel_segments' class attribute, transforming it into a list with
        the forward and backwards flow path travelled by the cooling fluid.
        """
        # row["baffle"] = True below edits an iterrows copy: channel_nodes is
        # not changed
        n_baffles = 0
        edited_segments = []
        for i, row in self.channel_nodes.iterrows():
            if not (row["color"] == ["Black"] and len(row["channels"]) == 1
                    and row["channels"] not in edited_segments):
                continue
            channel_index = row["channels"][0]
            diameter = row["diameter"][0]
            self.channel_segments[channel_index]["diameter"] = diameter
            self.channel_segments[channel_index]["baffle"] = True
            row["baffle"] = True
            segment = [
             deepcopy(self.channel_segments[channel_index])]
            if (segment[0]["end"] != row["coords"]).any():
                segment = self.invert_segment(segment)
            return_segment = deepcopy(segment)
            return_segment = self.invert_segment(return_segment)
            self.channel_segments[channel_index] = segment + return_segment
            baffle_continues = True
            start_coords = return_segment[0]["end"]
            current_index = channel_index
            connection_segments = []
            while baffle_continues == True:
                node_id = self.find_index(start_coords)
                channels = self.channel_nodes.iloc[node_id]["channels"]
                next_channel = [index for index in channels if index != channel_index]
                if len(next_channel) > 1 or len(next_channel) == 0 or [
                 channel_index] == next_channel:
                    baffle_continues = False
                elif len(next_channel) == 1:
                    if next_channel[0] in connection_segments:
                        baffle_continues = False
                    elif next_channel[0] not in connection_segments:
                        connection_segments += next_channel
                        current_index = next_channel[0]
                        next_segment = self.channel_segments[current_index]
                        if type(next_segment) == list:
                            points = [next_segment[0]["start"],
                             next_segment[-1]["end"]]
                            start_coords = [value for value in points if type(value) == np.ndarray if (value != start_coords).any()][0]
                        elif type(next_segment) == dict:
                            start_coords = [value for value in next_segment.values() if type(value) == np.ndarray if (value != start_coords).any()][0]
                        else:
                            exception_message = "Unexpected variable type found for the  attribute 'channel_segments' of method 'find_baffles' of class 'ThermalGUI'.\n\n"
                            self.text.insert(tk.END, exception_message)
                            self.text.insert(tk.END, "\n\n")
                            raise Exception(exception_message)
                    else:
                        exception_message = "Unexpected intersection between 'next_channel' and 'connection_segments' variable of method 'find_baffles' of class 'ThermalGUI'.\n\n"
                        self.text.insert(tk.END, exception_message)
                        self.text.insert(tk.END, "\n\n")
                        raise Exception(exception_message)
                else:
                    exception_message = "Unexpected value found for the 'next_channel' variable of method 'find_baffles' in class 'ThermalGUI'.\n\n"
                    self.text.insert(tk.END, exception_message)
                    self.text.insert(tk.END, "\n\n")
                    raise Exception(exception_message)

            if len(connection_segments) > 0:
                connection_channel = {}
                for connection in connection_segments:
                    if len(connection_channel) == 0:
                        connection_channel[1] = [deepcopy(self.channel_segments[connection])]
                        del self.channel_segments[connection]
                        edited_segments.append([connection])
                    elif len(connection_channel) != 0:
                        segment = [deepcopy(self.channel_segments[connection])]
                        connection_channel, _ = self.connect_segments(connection_channel, 1, segment, {1: segment}, 1)
                        del self.channel_segments[connection]
                        edited_segments.append([connection])
                    else:
                        exception_message = "Unexpected length of the 'connection_segments' variable in the 'find_baffles' method of class 'ThermalGUI'.\n\n"
                        self.text.insert(tk.END, exception_message)
                        self.text.insert(tk.END, "\n\n")
                        raise Exception(exception_message)

                connection_point = self.channel_segments[channel_index][0]["start"]
                cond_1 = (connection_channel[1][-1]["end"] == connection_point).all()
                cond_2 = (connection_channel[1][-1]["start"] == connection_point).all()
                if cond_1:
                    self.channel_segments[channel_index] = connection_channel[1] + self.channel_segments[channel_index] + connection_channel[1]
                elif cond_2:
                    segment = self.invert_segment([deepcopy(item) for item in connection_channel[1]])
                    self.channel_segments[channel_index] = segment + self.channel_segments[channel_index] + segment
                else:
                    exception_message = "Unexpected error. The connection channel does not match the baffle.\n\n"
                    self.text.insert(tk.END, exception_message)
                    self.text.insert(tk.END, "\n\n")
                    raise Exception(exception_message)
            n_baffles += 1

        for key, value in self.channel_segments.items():
            if type(value) == list:
                diameter = set([item["diameter"] for item in value if item["diameter"] != None])
                if len(diameter) != 1:
                    exception_message = "Unexpected case found. The diameter of a baffle has been defined multiple times, with different values. Please correct this situation in the cooling circuit IGES file before running the program again.\n\n"
                    self.text.insert(tk.END, exception_message)
                    self.text.insert(tk.END, "\n\n")
                    raise Exception(exception_message)
                elif len(diameter) == 1:
                    diameter = list(diameter)[0]
                    for item in value:
                        item["diameter"] = diameter
                        item["baffle"] = True
                else:
                    exception_message = "Found an unexpected length for the variable diameter in the method 'find_baffles' of class 'ThermalGUI'.\n\n"
                    self.text.insert(tk.END, exception_message)
                    self.text.insert(tk.END, "\n\n")
                    raise Exception(exception_message)

        if n_baffles == 0:
            info_message = "The program did not find any baffles in the cooling circuit.\n\n"
            self.text.insert(tk.END, info_message)
            self.text.insert(tk.END, "\n\n")
        elif n_baffles > 0:
            info_message = "The program found {} baffle(s) in the cooling circuit.\n\n".format(n_baffles)
            self.text.insert(tk.END, info_message)
            self.text.insert(tk.END, "\n\n")
        else:
            exception_message = "Unexpected value found for the variable 'n_baffles' in the 'find_baffles' method of class 'ThermalGUI'.\n\n"
            self.text.insert(tk.END, exception_message)
            self.text.insert(tk.END, "\n\n")
            raise Exception(exception_message)

    def delete_small_segments(self):
        """ Delete small segments method
        
        Deletes unconnected segments whose lengths are smaller than the node
        search radius.
        """
        dict_iterator = deepcopy(self.channel_lines)
        for key, item in dict_iterator.items():
            if len(item) == 1:
                start = item[0]["start"]
                end = item[0]["end"]
                dist = np.linalg.norm(end - start)
                if dist <= self.atol:
                    del self.channel_lines[key]

    def propagate_diameters(self):
        """ Propagate diameters method
        
        Iterates over each sorted cooling circuit channel and applies the 
        diameter information available to each segment.
        
        Raises exceptions if there are more than 1 initial diameter values or
        no initial diameter value specified.
        """
        error_message_1 = "Error in the cooling circuit IGES file. There is at least one circuit channel with no initial diameter definition.\n\n"
        error_message_2 = "Error in the cooling circuit IGES file. There is at least one circuit channel with ambiguous initial diameter definition. This may be caused by the existance of circles on both the beginning and end of a cooling circuit channel.\n\n"
        for sequence_list in self.sorted_channels.values():
            possible_val = [
             sequence_list[0]["diameter"], sequence_list[-1]["diameter"]]
            ref_diameter = list(set([val for val in possible_val if val != None]))
            if len(ref_diameter) == 0:
                self.text.insert(tk.END, error_message_1)
                self.text.insert(tk.END, "\n\n")
                raise Exception(error_message_1)
            elif len(ref_diameter) > 1:
                self.text.insert(tk.END, error_message_2)
                self.text.insert(tk.END, "\n\n")
                raise Exception(error_message_2)
            elif len(ref_diameter) == 1 and ref_diameter[0] != None:
                for segment in sequence_list:
                    if segment["baffle"] == False and segment["diameter"] == None:
                        segment["diameter"] = ref_diameter[0]
                    elif segment["baffle"] == False and segment["diameter"] != None:
                        ref_diameter = [
                         segment["diameter"]]

            else:
                exception_message = "Unexpected error in the 'propagate_diameters' method of class 'ThermalGUI'.\n\n"
                self.text.insert(tk.END, exception_message)
                self.text.insert(tk.END, "\n\n")
                raise Exception(exception_message)

    def orient_channels(self):
        """ Orient channels method
        
        Identifies the start and end point of a cooling circuit channel.
        """
        for channel in self.sorted_channels.values():
            start = channel[0]["start"]
            end = channel[-1]["end"]
            cond_1 = any([(start == x).all() for x in self.start_coordinates])
            cond_2 = any([(end == x).all() for x in self.start_coordinates])
            if cond_1:
                pass
            elif cond_2:
                channel = self.invert_segment(channel)
            else:
                exception_message = "It was not possible to identify the start and end points of at least one cooling circuit channel. Please review the cooling circuit IGES file.\n\n"
                self.text.insert(tk.END, exception_message)
                self.text.insert(tk.END, "\n\n")
                raise Exception(exception_message)

    def log(self, string):
        self.text.insert(tk.END, "\n")
        self.text.insert(tk.END, string)
        self.text.see("end")


def create_folders(path):
    """ Create folders function
    
    Creates the separate folders to store the thermal analysis output. This
    function is part of the GUI script because spaceclaim is not compatible
    with the "os" library required to perform these operations.
    
    Input:
    ------
    - path (str): path to the location where the output folder should be
      created.
    """
    views = {'ISO':[],  'Right':[],  'Left':[],  'Top':[],  'Bottom':[],  'Front':[],  'Back':[]}
    for key, value in views.items():
        folder_path = path + "\\Result view - " + str(key)
        if not os.path.exists(folder_path):
            os.mkdir(folder_path)
