# iCOOLING flow and heat solver of the cooling circuits: flow split between the
# circuits (equal head loss, total flow shared), convection coefficient h of
# each circuit (per segment: Dittus-Boelter for Re >= 1e4, Gnielinski with the
# Petukhov friction factor for 2300 < Re < 1e4, Nu = 3.66 below, averaged by
# wetted area) and heat brought by the part.
from cmath import sqrt
import numpy as np
from scipy.optimize import minimize
import matplotlib.pyplot as plt
import math, os
from scipy.optimize import brentq

def calc_v(flowrate, d):
    return flowrate / (np.pi * np.power(d, 2) / 4)


def reynolds(rho, v, d, mu):
    return rho * v * d / mu


def friction_laminar(re):
    return 64 / re


def haaland_friction(e, d, re):
    f = np.power(1 / (-1.8 * np.log10(np.power(e / d / 3.7, 1.11) + 6.9 / abs(re))), 2)
    return f


def colebrook_friction(e, d, re):
    f0 = haaland_friction(e, d, re)


def niakzar_friction(e, d, re):
    A = -2 * np.log10(e / d / 3.7 + 4.5547 / np.power(re, 0.8784))
    B = -2 * np.log10(e / d / 3.7 + 2.51 * A / re)
    C = -2 * np.log10(e / d / 3.7 + 2.51 * B / re)
    f = np.square(1 / (A - np.square(B - A) / (C - 2 * B + A)))
    return f


def prandlt(cp, mu, k):
    return cp * mu / k


def nusselt(f, re, pr):
    return f / 8 * (re - 1000) * pr / (1 + 12.7 * np.sqrt(f / 8) * (np.power(pr, 0.6666666666666666) - 1))


def convection_coef(d, k, nu):
    return nu * k / d


def ntu(h, a, mflowrate, cp):
    return h * a / (mflowrate * cp)


def calc_angle(t1, t2):
    v1 = np.array(t1["end"]) - np.array(t1["start"])
    v2 = np.array(t2["end"]) - np.array(t2["start"])
    return np.degrees(np.arccos(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))))


class FlowSolver:

    def __init__(self, circuits, total_flowrate, rho=997, mu=0.001, g=9.81, e=5e-05):
        self.circuits = circuits
        self.total_flowrate = total_flowrate
        self.rho = rho
        self.mu = mu
        self.g = g
        self.e = e
        self.flowrates = None
        self.frictions = None
        self.reynolds = None

    def head_loss(self, line, flowrate, g_axis='x'):
        if g_axis == "z":
            g_axis_ind = 2
        else:
            if g_axis == "y":
                g_axis_ind = 1
            else:
                if g_axis == "x":
                    g_axis_ind = 0
        total_loss = 0
        for i in range(len(line)):
            d = line[i]["diameter"]
            if line[i]["baffle"] == True:
                d = d / math.sqrt(2)
            L = np.linalg.norm(np.array(line[i]["end"]) - np.array(line[i]["start"]))
            v = calc_v(flowrate, d)
            re = reynolds(self.rho, v, d, self.mu)
            f = haaland_friction(self.e, d, re)
            loss_minor = self.minor_loss(line, i)
            loss_major = f * (L / d)
            flow_loss = np.power(v, 2) / (2 * self.g) * (loss_major + loss_minor)
            # closed circuit driven by a pump: no height term
            total_loss += flow_loss
        else:
            return total_loss

    def minor_loss(self, t, i):
        # Loss coefficient at the entry of segment i: 0.5 at the circuit inlet, otherwise a bend term
        # interpolated on the angle between segments i - 1 and i, plus a
        # contraction or expansion term, plus 1.0 at the outlet.
        if i == 0:
            loss_minor = 0.5
            return loss_minor
        try:
            t1 = t[i - 1]
            t2 = t[i]
            angle = calc_angle(t1, t2)
            x = np.array([0, 5, 10, 15, 22.5, 30, 45, 60, 90, 180])
            y = np.array([0, 0.0056, 0.0222, 0.0498, 0.1113, 0.1956, 0.4275, 0.6086, 0.7303, 2.77])
            for j in range(9):
                if angle >= x[j] and angle <= x[j + 1]:
                    loss_minor = (y[j + 1] - y[j]) / (x[j + 1] - x[j]) * (angle - x[j]) + y[j]
            if t1["diameter"] > t2["diameter"]:
                loss_minor += 0.42 * (1 - t2["diameter"] ** 2 / t1["diameter"] ** 2)
            elif t1["diameter"] < t2["diameter"]:
                loss_minor += (1 - t1["diameter"] ** 2 / t2["diameter"] ** 2) ** 2
            if i == len(t) - 1:
                loss_minor += 1.0
            return loss_minor
        except:
            # a failure (for example a zero length segment, whose angle is
            # NaN) gives a zero loss
            return 0

    def calc_error(self, head_losses):
        mean_headloss = sum(head_losses) / len(head_losses)
        hl = np.array([None] * len(head_losses))
        for i in range(len(head_losses)):
            hl[i] = np.square(mean_headloss - head_losses[i])
        else:
            hl_MSE = np.sum(hl)
            return hl_MSE

    def calc_pressure(self, head_loss):
        return head_loss * self.rho * self.g

    def balance_flow(self, flowrates):
        circuit_num = len(self.circuits)
        loss = [None] * circuit_num
        j = 0
        for i in self.circuits.keys():
            loss[j] = self.head_loss(self.circuits[i], flowrates[j])
            j += 1
        else:
            err = self.calc_error(loss)
            return err

    def balance_circuits(self):
        self.balance_circuits_equal_head()

    def balance_circuits_equal_head(self):
        """Flow split with the same head loss in every circuit.

        For a common head loss H each circuit's flow q_i(H) is found with
        brentq (head loss grows with the flow); H is then found so that the
        flows add up to the total.
        """
        lines = list(self.circuits.values())
        total = self.total_flowrate

        q_low, q_high = total * 1e-9, total * 1.0001

        def flow_for_head(line, head):
            # Clamp when the head is outside what this circuit can take.
            if self.head_loss(line, q_low) >= head:
                return q_low
            if self.head_loss(line, q_high) <= head:
                return q_high
            return brentq(lambda q: self.head_loss(line, q) - head, q_low, q_high,
                          xtol=total * 1e-12)

        def excess(head):
            return sum(flow_for_head(line, head) for line in lines) - total

        if len(lines) == 1:
            self.flowrates = [total]
            return
        h_low = min(self.head_loss(line, q_low) for line in lines)
        h_high = max(self.head_loss(line, q_high) for line in lines)
        head = brentq(excess, h_low, h_high, xtol=h_high * 1e-12)
        self.flowrates = [flow_for_head(line, head) for line in lines]

    def cooling_heating_power(self, melt_temp, eject_temp, plastic_specific_heat, water_specific_heat, mass, cooling_time):
        # nominal cooling power per line: m * cp * 1 K
        Cooling_power = [x * water_specific_heat * 1 * self.rho for x in self.flowrates]
        Heating_power = mass * plastic_specific_heat * (melt_temp - eject_temp) / cooling_time
        print("Nominal cooling power of each line is", Cooling_power)
        total_cooling_power = np.sum(Cooling_power)
        print("Total nominal cooling power is", total_cooling_power, "while total actual heating power is", Heating_power)
        return (
         Heating_power, total_cooling_power, Cooling_power)

    def export_flowdata(self):
        vel = []
        reynlds = []
        frictn = []
        head_loss = []
        pressure = []
        Length = []
        i = 0
        for j in self.circuits.keys():
            line = self.circuits[j]
            vt = []
            ret = []
            ft = []
            L = 0
            hl = self.head_loss(self.circuits[j], self.flowrates[i])
            head_loss.append(hl)
            pressure.append(self.calc_pressure(hl))
            for i1 in range(len(line)):
                d = line[i1]["diameter"]
                if line[i1]["baffle"] == True:
                    d = d / math.sqrt(2)
                v = calc_v(self.flowrates[i], d)
                re = reynolds(self.rho, v, d, self.mu)
                f = haaland_friction(self.e, d, re)
                vt.append(v)
                ret.append(re)
                ft.append(f)
                L += np.linalg.norm(np.array(line[i1]["end"]) - np.array(line[i1]["start"]))
            else:
                Length.append(L)
                vel.append(vt)
                reynlds.append(ret)
                frictn.append(ft)
                i += 1

        else:
            return (
             vel, reynlds, frictn, head_loss, pressure, Length)

    def graphical_report(self, path, name):
        circuits = self.circuits
        print("Flowrate (l/min) each line is", [x * 60000 for x in self.flowrates])
        v, re, f, hl, p, L = self.export_flowdata()
        print("pressure in circuits is", p)
        print("Length of the cooling circuits is", L)
        fig = plt.figure()
        ax = fig.add_subplot(111, projection="3d")
        i1 = 0
        for i in self.circuits.keys():
            for j in range(len(self.circuits[i])):
                if re[i1][j] >= 10000:
                    c = "g"
                else:
                    if re[i1][j] < 10000 and re[i1][j] > 2000:
                        c = "y"
                    else:
                        c = "r"
                ax.plot([circuits[i][j]["start"][0], circuits[i][j]["end"][0]], [circuits[i][j]["start"][1], circuits[i][j]["end"][1]], zs=[circuits[i][j]["start"][2], circuits[i][j]["end"][2]], color=c)
            else:
                i1 += 1

        else:
            my_file = name + ".png"
            plt.savefig(os.path.join(path, my_file))


class HeatSolver:

    def __init__(self, circuits, flowrates, frictions, reynolds, mold_temp, water_temp, rho=997, cp=4180.0, k=0.598, mu=0.001):
        self.circuits = circuits
        self.flowrates = flowrates
        self.frictions = frictions
        self.reynolds = reynolds
        self.convections = None
        self.mold_temp = mold_temp
        self.water_temp = water_temp
        self.rho = rho
        self.cp = cp
        self.k = k
        self.mu = mu
        self.pr = prandlt(self.cp, self.mu, self.k)
        self.max_ntu = 0.05
        self.nusselt_laminar_const_heat = 4.36
        self.nusselt_laminar_const_temp = 3.66

    def get_convection(self):
        """h per circuit from every segment.

        Each segment uses its own diameter (d / sqrt(2) in a baffle, as in
        head_loss); Pr from cp, mu and k; Nu from Dittus-Boelter above
        Re = 1e4, Gnielinski (Petukhov friction factor) between 2300 and 1e4,
        and 3.66 below 2300. The circuit value is the average weighted by the
        wetted area pi d L, since Ansys applies one h to all its faces.
        """
        convection = {}
        self.segment_data = {}
        pr = prandlt(self.cp, self.mu, self.k)
        for i, j in enumerate(self.circuits.keys()):
            q = self.flowrates[i]
            num, den = 0.0, 0.0
            rows = []
            for seg in self.circuits[j]:
                d = seg["diameter"] / math.sqrt(2) if seg["baffle"] else seg["diameter"]
                length = float(np.linalg.norm(np.array(seg["end"]) - np.array(seg["start"])))
                v = calc_v(q, d)
                re = reynolds(self.rho, v, d, self.mu)
                if re >= 1e4:
                    nu = 0.023 * re ** 0.8 * pr ** 0.4
                elif re > 2300:
                    f = (0.790 * math.log(re) - 1.64) ** -2
                    nu = nusselt(f, re, pr)
                else:
                    nu = self.nusselt_laminar_const_temp
                h = nu * self.k / d
                area = math.pi * d * length
                num += h * area
                den += area
                rows.append({"d_m": d, "L_m": length, "v_m_s": v, "Re": re, "Nu": nu, "h": h})
            convection[j] = num / den if den > 0 else 0.0
            self.segment_data[j] = rows
        return convection



def flow_and_heat_solver(circuits, total_flowrate, mold_temp, water_temp, melt_temp, eject_temp, cp_plastic, cp_fluid, mass, cooling_time, rho_fluid, case_path, plot_file_name):
    """ Flow and Heat Solver function

    Determines the convection coefficient and NTU variable of the circuits.

    Inputs:
    -------
    - circuits (dict): dictionary with the interpreted and processed cooling
    circuit information.
    - total_flowrate (float): value of the total flowrate in the mold.
    - mold_temp (float): temperature of the mold.
    - water_temp (float): temperature of the water at input.
    - melt_temp (float): injection temperature of the plastic.
    - eject_temp (float): ejection temperature.
    - cp_plastic (float): specific heat of the plastic injected.
    - cp_fluid (float): specific heat of the cooling fluid.
    - mass (float): mass of the plastic part.
    - cooling_time (float): cooling time to be considered.
    - case_path (str): path to the current working directory.
    - plot_file_name (str): name of the file with the plot.

    Outputs:
    --------
    - convection_coef (dict): dictionary with the convection coefficients
    determined at each segment of each individual cooling circuit channel.
    - ntu (dict): dictionary with the ntu value determined at each segment
    of each segment of each individual cooling circuit channel.
    """
    # coordinates and diameters from millimetres to metres
    for circuit in circuits.values():
        for segment in circuit:
            segment["start"] = np.array(segment["start"]) / 1000.0
            segment["end"] = np.array(segment["end"]) / 1000.0
            segment["diameter"] = segment["diameter"] / 1000.0
    fs = FlowSolver(circuits, total_flowrate, rho_fluid)
    fs.balance_circuits()
    v, re, f, hl, p, L = fs.export_flowdata()
    fs.graphical_report(case_path, plot_file_name)
    Heating_power, total_cooling_power, Cooling_power = fs.cooling_heating_power(melt_temp, eject_temp, cp_plastic, cp_fluid, mass, cooling_time)
    # the fluid density and specific heat of the inputs
    hs = HeatSolver(circuits, fs.flowrates, f, re, mold_temp, water_temp, rho=rho_fluid, cp=cp_fluid)
    convection_coef = hs.get_convection()
    print("convection_coefficients are", convection_coef)
    flowrates_dict = {}
    Cooling_power_dict = {}
    pressure_dict = {}
    Length_dict = {}
    Reynolds_dict = {}
    j = 0
    for i in circuits.keys():
        flowrates_dict[i] = [x * 60000 for x in fs.flowrates][j]
        Cooling_power_dict[i] = Cooling_power[j]
        pressure_dict[i] = p[j]
        Length_dict[i] = L[j]
        Reynolds_dict[i] = re[j]
        j = j + 1
    return (
     convection_coef, Heating_power, flowrates_dict, total_cooling_power, Cooling_power_dict, pressure_dict, Length_dict, Reynolds_dict)


def circuit_temperature(inlet_temperature, area_ansys, flux_ansys, flowrates, rho_fluid, water_specific_heat):
    outlet_temperature = {}
    DT = {}
    for i in area_ansys.keys():
        DT[i] = area_ansys[i] * flux_ansys[i] / (flowrates[i] / 60000.0 * rho_fluid * water_specific_heat)
        outlet_temperature[i] = inlet_temperature + DT[i]
    else:
        return outlet_temperature
