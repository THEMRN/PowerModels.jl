"""
ANDES dynamic simulation of a solved islanding case, the open-source counterpart of
psse_scripts/dynamic.py with the same command line and outputs:

    python dynamic.py <raw> <dyr> <excel> [--no-open] [--no-html]

`--no-open` writes the report without opening it in the browser (the GUI's "open when done" box).
`--no-html` writes no HTML report at all (the GUI's "HTML file" box unticked; the GUI shows the
channels itself); everything else is written as before.

Loads the case exported by PowerModels, solves the power flow, trips the lines listed in
line_outage.json at EVENT_TIME, runs to SIM_END_TIME and writes into the case folder the power
flow report (andes_res_*.xlsx), the channels (output_andes_*.csv.gz), voltage_stats.json, the
UFLS shed record (ufls_shed.json) and each bus's frequency extremes (frequency_stats.json), both
read by the GUI worker, the Plotly HTML report (unless --no-html) and the ANDES
log. An area study (run_info.json "group_kind") reports the UFLS shed by area, any other study by
zone.

Not modelled by ANDES (approximated when reading the dyr): GENSAL is approximated by GENROU and
SCRX by SEXS with default parameters. Generator frequency relays (FRQTPAT), UFLS relays (LDSHBL) and
the GGOV1 governor (which ANDES reads as a TGOV1) are our own ANDES models, in models/. ANDES's HYGOV is corrected to the PSS®E block diagram after
setup (correct_hygov), and so are four exciters (correct_esdc1a, correct_exac2, correct_esst4b,
correct_esac1a).
The generators divide the mechanical power by the speed as PSS®E does (correct_swing_equation).

Run `andes prepare` and then `python prepare_models.py` once after installing or upgrading ANDES;
they generate the model code.
"""

import csv
import gzip
import os
import sys
import json
import time
import logging
import datetime as dt
import webbrowser
from pathlib import Path

script_start = time.perf_counter()  # s, before the slow imports (pandas, andes) for the run time summary

import numpy as np
import pandas as pd
import andes

from report import (
    build_voltage_stats_json,
    write_voltage_stats_json,
    write_html_report,
    print_frequency_extremes,
    load_run_info,
)
from models import register_models, find_stale_models, add_frqtpat_relays, add_ldshbl_relays

# ==================== Settings ====================
EVENT_TIME = 5.0  # s, the outage lines trip
SIM_END_TIME = 25.0  # s
TIME_STEP = 1 / 120  # s, half a cycle as in PSS®E (the ANDES default of 1/30 s is too coarse for relays)
TIME_COL = "Time(s)"
NO_OPEN_FLAG = "--no-open"  # on the command line: write the report, do not open it in the browser
NO_HTML_FLAG = "--no-html"  # on the command line: write no HTML report (and so open none)
NOMINAL_FREQUENCY = 60.0  # Hz, the FREQ channels are deviations from it in pu (report.py's base_freq)


# Andes correction functions:
def correct_hygov(ss):
    """
    Put ANDES 2.0's HYGOV back on the PSS®E block diagram. It keeps gate and flow on the system
    base, which with S = Sn/Sb leaves three errors on the machine base: the integrator gain is 1/S
    instead of 1/(r Tr) (`tr` = r*Tr is computed but never used), Tw acts as Tw*S and Dt is S too
    large. Call after ss.setup(), when the parameters are on the system base. Recheck this when
    upgrading ANDES.
    """
    hygov = ss.HYGOV
    if hygov.n == 0:
        return
    machine_share = np.array(hygov.Sn.v, dtype=float) / ss.config.mva  # S
    hygov.gtpos.t_const = hygov.tr
    hygov.Tw.v[:] = hygov.Tw.vin / machine_share
    hygov.Dt.v[:] = hygov.Dt.vin
    print(f"-- HYGOV corrected on {hygov.n} units.")


def correct_esdc1a(ss):
    """
    Point ANDES 2.0's ESDC1A amplifier limiter at the model's own limits. ESDC1A replaces VRU and
    VRL after its limiter LA (and LA.lim inside it) took the old ones, so LA reads limits that are
    never computed and the dynamic initialization crashes. Call after ss.setup(). Recheck this
    when upgrading ANDES.
    """
    esdc1a = ss.ESDC1A
    if esdc1a.n == 0:
        return
    esdc1a.LA.upper = esdc1a.LA.lim.upper = esdc1a.VRU
    esdc1a.LA.lower = esdc1a.LA.lim.lower = esdc1a.VRL
    print(f"-- ESDC1A corrected on {esdc1a.n} units.")


def correct_exac2(ss):
    """
    Put ANDES 2.0's EXAC2 back on its block diagram at initialization. It moves its amplifier
    limiter LA to VAMAX and VAMIN but not the limiter inside it (LA.lim), and starts vref with KL
    where the diagram has KH, so the exciter does not start at steady state. Call after
    ss.setup(). Recheck this when upgrading ANDES.
    """
    exac2 = ss.EXAC2
    if exac2.n == 0:
        return
    exac2.LA.lim.upper = exac2.VAMAX
    exac2.LA.lim.lower = exac2.VAMIN

    # at steady state VR = VFE, so VHA = VFE/KB and VA = VFE/KB + KH*VFE (pu)
    def calc_exac2_vref(KA, KB, KL, VFE, v):  # arguments as ANDES calls it, KL unused
        return (VFE / KB + exac2.KH.v * VFE) / KA + v

    exac2.calls.ia["vref"] = calc_exac2_vref
    print(f"-- EXAC2 corrected on {exac2.n} units.")


def correct_esst4b(ss):
    """
    Hold ANDES 2.0's ESST4B rectifier supply VB at VBMAX at initialization, as its block diagram
    does. When the supply VE*FEX is above VBMAX, ANDES raises VBMAX after PI2 was started from the
    capped VB, so the two disagree and the exciter does not start at steady state. Call after
    ss.setup(). Recheck this when upgrading ANDES.
    """
    esst4b = ss.ESST4B
    if esst4b.n == 0:
        return
    esst4b.VB.lim.allow_adjust = False
    print(f"-- ESST4B corrected on {esst4b.n} units.")


def correct_esac1a(ss):
    """
    Put ANDES 2.0's ESAC1A back on the PSS®E block diagram (Model Library, 6.26). ANDES never
    subtracts the stabilizing feedback VF from the voltage error and never applies VRMAX and VRMIN
    to the regulator output VR. The Jacobian keeps ANDES's form, since VF changes little within one
    time step. Call after ss.setup(). Recheck this when upgrading ANDES.
    """
    esac1a = ss.ESAC1A
    if esac1a.n == 0:
        return
    calc_algebraic_equations = esac1a.calls.g  # as generated by ANDES
    calc_state_equations = esac1a.calls.f
    error_row = list(esac1a.algebs).index("vi")  # voltage error
    exciter_row = list(esac1a.states).index("INT_y")  # exciter voltage, driven by VR - VFE

    # subtract VF from the voltage error
    def calc_algebraic_with_feedback(*args):
        equations = list(calc_algebraic_equations(*args))
        equations[error_row] = equations[error_row] - esac1a.ue.v * esac1a.WF_y.v
        return tuple(equations)

    # hold VR within VRMIN and VRMAX, so VR - VFE within the same limits less VFE
    def calc_state_with_limits(*args):
        equations = list(calc_state_equations(*args))
        VFE = esac1a.VFE.v
        limited_row = np.clip(equations[exciter_row], esac1a.VRMIN.v - VFE, esac1a.VRMAX.v - VFE)
        equations[exciter_row] = esac1a.ue.v * limited_row
        return tuple(equations)

    esac1a.calls.g = calc_algebraic_with_feedback
    esac1a.calls.f = calc_state_with_limits
    print(f"-- ESAC1A corrected on {esac1a.n} units.")


def correct_swing_equation(ss):
    """
    Divide the mechanical power by the speed in every generator's swing equation, as PSS®E does
    (Program Application Guide, Volume II, eq. 15.2, with n the speed deviation in pu):

        2H dn/dt = (Pmech - D n) / (1 + n) - Telec

    ANDES 2.0 takes the governor's power as a torque and leaves the division out, which makes
    every frequency dip slightly too deep. The Jacobian keeps ANDES's form, since the difference is
    too small to matter to its Newton iterations. Call after ss.setup(). Recheck this when
    upgrading ANDES.
    """
    n_corrected = 0
    for gen_model in (ss.GENROU, ss.GENCLS):  # GENSAL is read as GENROU
        if gen_model.n == 0:
            continue
        gen_model.calls.f = divide_power_by_speed(gen_model, gen_model.calls.f)
        n_corrected += gen_model.n
    print(f"-- Swing equation corrected on {n_corrected} generators.")


def divide_power_by_speed(gen_model, calc_state_equations):
    """The generated state equations of a generator model, with the torque (Pmech - D n) / speed in the one of the speed."""
    speed_position = list(gen_model.states).index("omega")

    def calc_corrected_equations(*args):  # arguments as ANDES calls it
        equations = list(calc_state_equations(*args))
        in_service = gen_model.ue.v
        speed = np.where(in_service > 0, gen_model.omega.v, 1.0)  # pu, zero in ANDES for an offline generator
        power = gen_model.tm.v - gen_model.D.v * (speed - 1)  # pu on the system base
        equations[speed_position] = equations[speed_position] + in_service * (power / speed - power)
        return tuple(equations)

    return calc_corrected_equations


def read_raw_block(raw_file, block_name):
    """
    Records of one data block of a PSSE RAW file ("LOAD", "BRANCH", "TRANSFORMER", ...), one list
    of string fields per file line, with quotes stripped. The block is found by the
    "BEGIN <name> DATA" / "END OF <name> DATA" comments that PowerModels and PSS®E write.
    """
    records = []
    inside_block = False
    with open(raw_file, "r") as f:
        for line in f:
            if f"END OF {block_name} DATA" in line:
                break
            if inside_block:
                fields = line.split("/")[0].split(",")
                records.append([field.strip().strip("'").strip() for field in fields])
            if f"BEGIN {block_name} DATA" in line:
                inside_block = True
    return records


def read_group_names(raw_file, group_kind):
    """
    Names of the case's areas or zones (`group_kind` "area" or "zone") by number, from the RAW
    AREA or ZONE records (ANDES keeps the area names but no zones).
    """
    block_name, name_field = ("AREA", 4) if group_kind == "area" else ("ZONE", 1)
    names = {}
    for record in read_raw_block(raw_file, block_name):
        if len(record) <= name_field or not record[0].isdigit():
            continue
        names[int(record[0])] = record[name_field]
    return names


def calc_ufls_by_group(shed_events, group_by_bus, group_names):
    """
    UFLS shed per zone or area (the study's group): name, number of events, MW and Mvar, sorted by
    group number. A group without a record is named by its number.
    """
    totals = {}
    for event in shed_events:
        group = group_by_bus.get(int(event["bus"]), 0)
        total = totals.setdefault(group, {"events": 0, "MW": 0.0, "Mvar": 0.0})
        total["events"] += 1
        total["MW"] += event["MW"]
        total["Mvar"] += event["Mvar"]

    rows = []
    for group in sorted(totals):
        row = {"name": group_names.get(group, str(group))}
        row.update(totals[group])
        rows.append(row)
    return rows


def write_ufls_shed_json(output_dir, shed_events, load_mw_by_pq, n_relays, end_time, stopped_early):
    """
    Write ufls_shed.json for the GUI worker: the number of UFLS relays (LDSHBL), the time the
    simulation reached (s), whether it stopped early, and one entry per relay stage that acted
    (time in s, bus, load id, stage, % of the initial load, the load's P at the power flow in MW
    from `load_mw_by_pq` (ANDES PQ idx -> MW), MW and Mvar at 1 pu voltage, the bus voltage in pu
    and frequency in Hz when it acted).
    """
    events = []
    for event in shed_events:
        events.append(
            {
                "time": float(event["time"]),
                "bus": int(event["bus"]),
                "load_id": str(event["load_id"]),
                "stage": int(event["stage"]),
                "percent": float(event["percent"]),
                "load_mw": float(load_mw_by_pq[event["load"]]),
                "MW": float(event["MW"]),
                "Mvar": float(event["Mvar"]),
                "voltage": float(event["voltage"]),
                "frequency": float(event["frequency"]),
            }
        )
    record = {
        "relays": int(n_relays),
        "end_time": float(end_time),
        "stopped_early": bool(stopped_early),
        "events": events,
    }
    with open(output_dir / "ufls_shed.json", "w") as file:
        json.dump(record, file, indent=2)


def write_frequency_stats_json(output_dir, frequency_deviation, end_time, stopped_early):
    """
    Write frequency_stats.json for the GUI worker, which takes each island's nadir (or peak) from
    it: every bus's lowest and highest frequency (Hz) from the moment the lines trip, and when they
    came (s), from the bus frequency channels (`frequency_deviation`, pu, one column per bus, the
    report's FREQ channels), with the time the lines tripped, the time the simulation reached and
    whether it stopped early. Before the trip a case not quite at steady state can swing too, and
    that is not the islanding's nadir.
    """
    after_trip = frequency_deviation[frequency_deviation.index > EVENT_TIME]  # the sample at EVENT_TIME is pre-trip
    buses = {}
    for bus in after_trip.columns:
        frequency = (NOMINAL_FREQUENCY * (1.0 + after_trip[bus])).dropna()
        if frequency.empty:
            continue
        buses[str(int(bus))] = {
            "min_hz": float(frequency.min()),
            "min_time": float(frequency.idxmin()),
            "max_hz": float(frequency.max()),
            "max_time": float(frequency.idxmax()),
        }
    record = {
        "event_time": float(EVENT_TIME),
        "end_time": float(end_time),
        "stopped_early": bool(stopped_early),
        "buses": buses,
    }
    with open(output_dir / "frequency_stats.json", "w") as file:
        json.dump(record, file, indent=2)


def write_channel_file(path, df):
    """
    Write the channels to a gzipped CSV with 6 significant digits, a missing value left empty: the
    text of df.to_csv(path, index=False, float_format="%.6g"), in about a quarter of its time. A
    whole row is formatted at once (ACTIVSg500 has 4.5 million values), at gzip's normal level.
    """
    row_format = ",".join(["%.6g"] * df.shape[1]) + os.linesep
    with gzip.open(path, "wt", encoding="utf-8", newline="", compresslevel=6) as file:
        csv.writer(file, lineterminator=os.linesep).writerow(df.columns)
        for values in df.to_numpy():
            row = row_format % tuple(values.tolist())
            if np.isnan(values).any():
                row = row.replace("nan", "")
            file.write(row)


def find_dead_island_buses(ss, tripped_lines):
    """
    Buses of the islands left without an in-service generator once `tripped_lines` open,
    found by a depth-first search over the lines still in service. Sorted bus numbers.
    """
    neighbours = {bus: [] for bus in ss.Bus.idx.v}
    for line_idx, bus1, bus2, status in zip(ss.Line.idx.v, ss.Line.bus1.v, ss.Line.bus2.v, ss.Line.u.v):
        if status == 0 or line_idx in tripped_lines:
            continue
        neighbours[bus1].append(bus2)
        neighbours[bus2].append(bus1)

    generator_buses = set()
    for gen_model in (ss.PV, ss.Slack):
        for bus, status in zip(gen_model.bus.v, gen_model.u.v):
            if status == 1:
                generator_buses.add(bus)

    dead_buses = []
    unvisited = set(ss.Bus.idx.v)
    while unvisited:
        # collect the island around one unvisited bus
        first_bus = unvisited.pop()
        island = [first_bus]
        to_visit = [first_bus]
        while to_visit:
            for neighbour in neighbours[to_visit.pop()]:
                if neighbour in unvisited:
                    unvisited.remove(neighbour)
                    island.append(neighbour)
                    to_visit.append(neighbour)
        if not generator_buses.intersection(island):
            dead_buses.extend(island)
    return sorted(dead_buses)


def calc_bus_mismatches(ss):
    """Complex power mismatch at each bus (MVA) for the present ANDES voltages, keyed by bus number."""
    p_mismatch = ss.dae.g[ss.Bus.a.a]
    q_mismatch = ss.dae.g[ss.Bus.v.a]
    mismatch = np.hypot(p_mismatch, q_mismatch) * ss.config.mva
    return dict(zip(ss.Bus.idx.v, mismatch))


print("-- Starting ANDES dynamic simulation script...")
print(f"-- Python version: {sys.version.split()[0]}  executable: {sys.executable}  ANDES: {andes.__version__}")

# case file paths, then the flags (the dyr path may be an empty argument: no dynamic data)
file_arguments = [argument for argument in sys.argv[1:] if argument not in (NO_OPEN_FLAG, NO_HTML_FLAG)]
write_html = NO_HTML_FLAG not in sys.argv[1:]
open_report = write_html and NO_OPEN_FLAG not in sys.argv[1:]
try:
    raw_file_pth = file_arguments[0]
    dyr_file_pth = file_arguments[1]
    excel_file_pth = file_arguments[2]
    output_dir = Path(raw_file_pth).parent
except IndexError:
    print("-- Files not provided via command line.")
    sys.exit(1)

print("-- file paths:")
print("Raw file path:\r", raw_file_pth)
print("Dyr file path:\r", dyr_file_pth)
print("Excel file path:\r", excel_file_pth)
print("Output directory:\r", output_dir)
now = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
run_dynamics = dyr_file_pth != ""

# ANDES messages go to the log file, warnings also to the console
log_file = f"log_{now}.txt"
print(f"-- ANDES log: {output_dir / log_file}")
andes.config_logger(stream_level=logging.WARNING, log_path=str(output_dir), log_file=log_file, file_level=logging.INFO)

# ==================== Load the case ====================
# setup=False: every device, including the trip events and frequency measurements,
# has to be added before ANDES sets the system up.
# autogen_stale=False: never regenerate model code here (it spawns processes), see `andes prepare`
# and prepare_models.py
print("-- Loading case...")
load_start = time.perf_counter()
register_models()  # our models (FRQTPAT, LDSHBL, GGOV1), before ANDES creates the system
ss = andes.load(
    raw_file_pth,
    addfile=dyr_file_pth if run_dynamics else None,
    setup=False,
    no_output=True,
    default_config=True,
    autogen_stale=False,
)
base_mva = ss.config.mva
load_time = time.perf_counter() - load_start  # s

stale_models = find_stale_models(ss)
if stale_models:
    print(f"-- Generated code of {stale_models} is missing or out of date, run `python prepare_models.py`.")
    sys.exit(1)

# ANDES reads neither the circuit ids nor the line-end shunts (GI, BI, GJ, BJ) of the RAW, and
# PowerModels writes the line charging into those shunts, so both are taken from the file here.
# ANDES creates one Line per branch record, then one per two-winding transformer, in file order.
branch_records = read_raw_block(raw_file_pth, "BRANCH")
transformer_records = read_raw_block(raw_file_pth, "TRANSFORMER")[::4]  # 4 lines per two-winding transformer
line_bus_pairs = [(int(r[0]), int(r[1])) for r in branch_records + transformer_records]
line_circuits = [r[2] for r in branch_records] + [r[3] for r in transformer_records]
if line_bus_pairs != list(zip(ss.Line.bus1.v, ss.Line.bus2.v)):
    print("-- ANDES lines don't match the RAW branch and transformer records (three-winding transformers?)")
    sys.exit(1)

for i, record in enumerate(branch_records):
    ss.Line.g1.v[i] = float(record[9])  # GI, pu on system base
    ss.Line.b1.v[i] = float(record[10])  # BI
    ss.Line.g2.v[i] = float(record[11])  # GJ
    ss.Line.b2.v[i] = float(record[12])  # BJ

load_ids = [r[1] for r in read_raw_block(raw_file_pth, "LOAD")]  # in the order of ANDES PQ loads

# the study's kind of group from the Julia runner: an area study reports by area, otherwise by zone
group_kind = load_run_info(output_dir).get("group_kind", "zone")
group_names = read_group_names(raw_file_pth, group_kind)
bus_groups = ss.Bus.area.v if group_kind == "area" else ss.Bus.zone.v
group_by_bus = {int(bus): int(group) for bus, group in zip(ss.Bus.idx.v, bus_groups)}

# generator reactive limits in the power flow, as PSS®E
ss.PV.config.pv2pq = 1

# load conversion for the dynamic simulation, as in the PSS®E script:
# P 100 % constant current, Q 100 % constant admittance
ss.PQ.config.p2p = 0.0
ss.PQ.config.p2i = 1.0
ss.PQ.config.p2z = 0.0
ss.PQ.config.q2q = 0.0
ss.PQ.config.q2i = 0.0
ss.PQ.config.q2z = 1.0

if run_dynamics:
    # bus frequency measurement at every bus (FREQ channels)
    busfreq_by_bus = {}
    for bus in ss.Bus.idx.v:
        busfreq_by_bus[bus] = ss.add("BusFreq", {"bus": bus})

    # generator frequency relays from the dyr FRQTPAT records
    n_relays = add_frqtpat_relays(ss, busfreq_by_bus)
    print(f"-- {n_relays} generator frequency relays (FRQTPAT) added")

    # UFLS relays from the dyr LDSHBL records, one per load
    n_relays = add_ldshbl_relays(ss, busfreq_by_bus, load_ids)
    print(f"-- {n_relays} UFLS relays (LDSHBL) added")

    # reading the line outages from the file, each one becomes a trip event at EVENT_TIME
    tripped_lines = []
    outage_file = output_dir / "line_outage.json"
    if outage_file.exists():
        print(f"-- Reading line outage file: {outage_file}")
        with open(outage_file, "r") as f:
            outages = json.load(f)

        line_by_circuit = {}
        for line_idx, (bus1, bus2), circuit in zip(ss.Line.idx.v, line_bus_pairs, line_circuits):
            line_by_circuit[(frozenset((bus1, bus2)), circuit)] = line_idx

        for o in outages:
            circuit_key = (frozenset((int(o["from"]), int(o["to"]))), str(o["id"]).strip())
            if circuit_key not in line_by_circuit:
                print(f"-- No line found for outage entry {o}")
                continue
            ss.add("Toggle", {"model": "Line", "dev": line_by_circuit[circuit_key], "t": EVENT_TIME})
            tripped_lines.append(line_by_circuit[circuit_key])
        print(f"-- {len(tripped_lines)} of {len(outages)} branches will trip at t={EVENT_TIME}s")
    else:
        print(f"-- No line outage file found at {outage_file}, skipping branch trips.")

    # islands left without generation are de-energized with the trip, as PSS®E does
    # (ANDES can't solve an island with no generator; it holds isolated buses at their last voltage)
    dead_buses = find_dead_island_buses(ss, tripped_lines)
    for bus in dead_buses:
        ss.add("Toggle", {"model": "Bus", "dev": bus, "t": EVENT_TIME})
    if dead_buses:
        print(f"-- {len(dead_buses)} buses left without generation are de-energized at t={EVENT_TIME}s: {dead_buses}")

ss.setup()
correct_hygov(ss)
correct_esdc1a(ss)
correct_exac2(ss)
correct_esst4b(ss)
correct_esac1a(ss)
correct_swing_equation(ss)

# ==================== Power flow ====================
# check mismatch for all buses before solving power flow (at the RAW voltages)
print("-- Checking initial bus mismatches...")
ss.PFlow.init()
ss.PFlow.fg_update()
initial_mismatches = calc_bus_mismatches(ss)
large_mismatches = []
for b, m in initial_mismatches.items():
    if abs(m) > 1.0:
        large_mismatches.append(b)
        print(f"Warning: Bus {b} has high initial mismatch of {m:.2f} MW")
if len(large_mismatches) == 0:
    print("-- No large initial mismatches found.")

# solve the power flow (Newton-Raphson)
print("-- Solving power flow...")
if not ss.PFlow.run():
    print("-- Power flow did not converge, see the ANDES log.")
    sys.exit(1)
print(f"-- Power flow solved successfully in {ss.PFlow.niter} iterations.")
solved_mismatches = calc_bus_mismatches(ss)

# build excel report (bus, gen, load, branch); device powers are the ANDES equation values (.e)
print("-- Building solved power flow report...")
bus_report_df = pd.DataFrame(
    {
        "number": ss.Bus.idx.v,
        "volt (pu)": ss.Bus.v.v,
        "angle (d)": np.degrees(ss.Bus.a.v),
        "mismatch (MW)": [solved_mismatches[b] for b in ss.Bus.idx.v],
        "initial mismatch (MW)": [initial_mismatches[b] for b in ss.Bus.idx.v],
    }
)

# in-service machines only, as PSS®E lists them; their ids are kept for the channels because the
# dynamic simulation switches off the static generators that the machine models replace
gen_rows = []
in_service_gen_ids = {}  # machine id by ANDES static generator (PV or Slack) idx
for gen_model in (ss.PV, ss.Slack):
    for i in range(gen_model.n):
        if gen_model.u.v[i] == 0:
            continue
        in_service_gen_ids[gen_model.idx.v[i]] = gen_model.subidx.v[i]
        gen_rows.append(
            {
                "bus": gen_model.bus.v[i],
                "id": str(gen_model.subidx.v[i]),
                "PGEN": gen_model.p.v[i] * base_mva,
                "QGEN": gen_model.q.v[i] * base_mva,
            }
        )
gen_report_df = pd.DataFrame(gen_rows).sort_values("bus")

load_rows = []
load_bus_numbers = set()
for i in range(ss.PQ.n):
    p_nom = ss.PQ.p0.v[i] * base_mva
    p_act = ss.PQ.a.e[i] * base_mva
    if abs(p_act) > 1e-9 or abs(p_nom) > 1e-9:
        load_bus_numbers.add(int(ss.PQ.bus.v[i]))
    served = (p_act / p_nom) * 100.0 if p_nom != 0 else 0.0
    load_rows.append(
        {
            "bus": ss.PQ.bus.v[i],
            "id": load_ids[i],
            "MW nom": p_nom,
            "MW": p_act,
            "Mvar nom": ss.PQ.q0.v[i] * base_mva,
            "Mvar": ss.PQ.v.e[i] * base_mva,
            "% served": served,
        }
    )
load_report_df = pd.DataFrame(load_rows)

# flows into the line at each end, so from + to = loss
branch_report_df = pd.DataFrame(
    {
        "from": ss.Line.bus1.v,
        "to": ss.Line.bus2.v,
        "circuit": line_circuits,
        "MW from": ss.Line.a1.e * base_mva,
        "MW to": ss.Line.a2.e * base_mva,
        "MW loss": (ss.Line.a1.e + ss.Line.a2.e) * base_mva,
        "Mvar from": ss.Line.v1.e * base_mva,
        "Mvar to": ss.Line.v2.e * base_mva,
        "Mvar loss": (ss.Line.v1.e + ss.Line.v2.e) * base_mva,
    }
)

report_path = output_dir / Path(excel_file_pth).name.replace("pm_", "andes_", 1)
print(f"-- Writing report to: {report_path}")
try:
    with pd.ExcelWriter(report_path, engine="xlsxwriter") as writer:
        bus_report_df.to_excel(writer, sheet_name="bus", index=False)
        gen_report_df.to_excel(writer, sheet_name="gen", index=False)
        load_report_df.to_excel(writer, sheet_name="load", index=False)
        branch_report_df.to_excel(writer, sheet_name="branch", index=False)
    print("-- Report written.")
except Exception as e:
    print(f"-- Failed to write report: {e}")

# ------------------------------------------------------------------
if not run_dynamics:
    print("-- No dynamic data file provided, skipping dynamic simulation.")
    sys.exit(0)

# ==================== Dynamic simulation ====================
print("-- Initializing dynamic simulation...")
ss.TDS.config.tf = SIM_END_TIME
ss.TDS.config.tstep = TIME_STEP
ss.TDS.config.criteria = 0  # keep running after a loss of synchronism, as PSS®E does
ss.TDS.config.no_tqdm = 1
simulation_start = time.perf_counter()
ss.TDS.init()
if not ss.TDS.test_ok:
    print("-- Warning: dynamic initialization is not at steady state, see the ANDES log.")
ss.dae.store()  # keep the initial point (t=0) in the channels

# converted load constants before the UFLS relays reduce them, for the PLOD/QLOD channels
initial_load_current = ss.PQ.Ipeq.v.copy()  # pu, P = Ipeq * V
initial_load_admittance = ss.PQ.Xeq.v.copy()  # pu, Q = Xeq * V^2

print(f"-- Running dynamic simulation to t={SIM_END_TIME}s (lines trip at t={EVENT_TIME}s)...")
ss.TDS.run()
simulation_time = time.perf_counter() - simulation_start  # s, initialization and run
if ss.TDS.busted:
    print("-- Warning: dynamic simulation stopped early, see the ANDES log.")

print(f"-- Generator trips by frequency relays (FRQTPAT): {len(ss.FRQTPAT.trips)}")
for trip in ss.FRQTPAT.trips:
    print(
        f"   t={round(trip['time'], 3)}s  relay {trip['relay']}  {trip['machine']} at bus {trip['bus']}  "
        f"f={round(trip['frequency'], 3)} Hz  {round(trip['MW'], 1)} MW"
    )

shed_events = ss.LDSHBL.shed_events
ufls_total_p_mw = sum(event["MW"] for event in shed_events)
ufls_total_q_mvar = sum(event["Mvar"] for event in shed_events)
print(
    f"-- Load shed by UFLS relays (LDSHBL): {len(shed_events)} events, "
    f"P={round(ufls_total_p_mw, 2)} MW, Q={round(ufls_total_q_mvar, 2)} Mvar"
)
for event in shed_events:
    group = group_by_bus.get(int(event["bus"]), 0)
    group_name = group_names.get(group, str(group))
    print(
        f"   t={round(event['time'], 3)}s  bus {event['bus']} ({group_name}) load {event['load_id']} stage {event['stage']}  "
        f"{round(event['percent'], 2)} %  {round(event['MW'], 2)} MW  {round(event['Mvar'], 2)} Mvar  "
        f"V={round(event['voltage'], 3)} pu  f={round(event['frequency'], 3)} Hz"
    )

# UFLS shed by the study's group (area or zone)
ufls_by_group = calc_ufls_by_group(shed_events, group_by_bus, group_names)
if ufls_by_group:
    print(f"-- UFLS load shed by {group_kind}:")
    for group in ufls_by_group:
        print(
            f"   {group['name']}: {group['events']} events  "
            f"P={round(group['MW'], 2)} MW  Q={round(group['Mvar'], 2)} Mvar"
        )
if ss.LDSHBL.n == 0:
    ufls_total_p_mw = None  # no UFLS relays in the dyr, nothing to report
load_mw_by_pq = dict(zip(ss.PQ.idx.v, ss.PQ.p0.v * base_mva))  # MW, each load's P at the power flow
write_ufls_shed_json(output_dir, shed_events, load_mw_by_pq, ss.LDSHBL.n, ss.dae.t, ss.TDS.busted)

# build the channel DataFrame with PSS®E channel names and units:
# FREQ in pu deviation from 60 Hz, VOLT in pu, POWR/VARS/PLOD/QLOD in pu on the system base
print("-- Reading channel data...")
output_start = time.perf_counter()
bus_names = {}  # e.g. "[NUC-A 21.600]"
for bus, name, base_kv in zip(ss.Bus.idx.v, ss.Bus.name.v, ss.Bus.Vn.v):
    bus_names[bus] = f"[{name} {base_kv:.3f}]"

bus_voltage = ss.TDS.get_timeseries(ss.Bus.v)  # pu, one column per bus
frequency_deviation = ss.TDS.get_timeseries(ss.BusFreq.f) - 1.0  # pu, one column per BusFreq device
frequency_deviation.columns = ss.BusFreq.bus.v  # one BusFreq per bus

# de-energized buses read zero after the trip, as in PSS®E (the sample at EVENT_TIME is pre-trip)
after_trip = bus_voltage.index > EVENT_TIME
bus_voltage.loc[after_trip, dead_buses] = 0.0
frequency_deviation.loc[after_trip, dead_buses] = 0.0
write_frequency_stats_json(output_dir, frequency_deviation, ss.dae.t, ss.TDS.busted)

channels = {TIME_COL: bus_voltage.index.to_numpy()}

for gen_model in (ss.GENROU, ss.GENCLS):  # GENSAL is read as GENROU
    if gen_model.n == 0:
        continue
    electrical_power = ss.TDS.get_timeseries(gen_model.Pe)
    reactive_power = ss.TDS.get_timeseries(gen_model.Qe)
    for gen_idx, bus, static_gen in zip(gen_model.idx.v, gen_model.bus.v, gen_model.gen.v):
        if static_gen not in in_service_gen_ids:
            continue  # channels for in-service machines only, as in PSS®E
        gen_id = in_service_gen_ids[static_gen]
        channels[f"POWR {bus}{bus_names[bus]}{gen_id}"] = electrical_power[gen_idx].to_numpy()
        channels[f"VARS {bus}{bus_names[bus]}{gen_id}"] = reactive_power[gen_idx].to_numpy()

for bus in ss.Bus.idx.v:
    channels[f"FREQ {bus} {bus_names[bus]}"] = frequency_deviation[bus].to_numpy()
for bus in ss.Bus.idx.v:
    channels[f"VOLT {bus} {bus_names[bus]}"] = bus_voltage[bus].to_numpy()

# load power from the converted load model: P = Ipeq * V (constant current), Q = Xeq * V^2 (constant admittance),
# times the fraction of the initial load the UFLS relays left in service
channel_times = bus_voltage.index.to_numpy()  # s
for i in range(ss.PQ.n):
    if ss.PQ.u.v[i] == 0:
        continue
    bus = ss.PQ.bus.v[i]
    voltage = bus_voltage[bus].to_numpy()
    served = ss.LDSHBL.calc_served_fraction(ss.PQ.idx.v[i], channel_times)
    channels[f"PLOD {bus}{bus_names[bus]}{load_ids[i]}"] = initial_load_current[i] * served * voltage
    channels[f"QLOD {bus}{bus_names[bus]}{load_ids[i]}"] = initial_load_admittance[i] * served * voltage**2

df = pd.DataFrame(channels)

output_file = output_dir / f"output_andes_{now}.csv.gz"
print(f"-- output file: {output_file}")
write_channel_file(output_file, df)

# ==================== Stability metrics and report ====================
voltage_stats = build_voltage_stats_json(df, TIME_COL, load_bus_numbers, EVENT_TIME, SIM_END_TIME)
write_voltage_stats_json(output_dir, voltage_stats)

if write_html:
    print("-- Plotting dynamic simulation channels...")
    plots_path = write_html_report(
        df,
        output_dir,
        now,
        voltage_stats["wtvsi"],
        ss.config.mva,
        ufls_total_p_mw=ufls_total_p_mw,
        simulator="ANDES",
        ufls_by_group=ufls_by_group,
    )
output_time = time.perf_counter() - output_start  # s, channels, CSV, voltage stats and HTML report
if not write_html:
    print(f"-- HTML report not written ({NO_HTML_FLAG}): the channels are in {output_file}")
elif open_report:
    webbrowser.open(plots_path.resolve().as_uri())
    print(f"-- Interactive Plotly page opened: {plots_path}")
else:
    print(f"-- Interactive Plotly page written (not opened, {NO_OPEN_FLAG}): {plots_path}")

print_frequency_extremes(df)

# ==================== Run time ====================
total_time = time.perf_counter() - script_start  # s
other_time = total_time - load_time - simulation_time - output_time  # s, mostly the imports (~2.5 s)
print("---------------------------")
print(f"-- Run time: {round(total_time, 1)} s in total, of which")
print(f"   loading the case:            {round(load_time, 1)} s")
print(f"   dynamic simulation:          {round(simulation_time, 1)} s ({ss.dae.kcount} time steps)")
print(f"   channels, CSV and report:    {round(output_time, 1)} s")
print(f"   other (imports, power flow): {round(other_time, 1)} s")
sys.exit(0)
