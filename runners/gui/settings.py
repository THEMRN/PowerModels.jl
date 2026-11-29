"""
Run settings of the GUI, schema 3 (runners/gui/gui_plan.md, "Settings schema"): the defaults,
the conversion of older settings (`upgrade_settings`), the conversion between the form's values
and the settings in both directions, validation, and JSON files. Pure functions, no GUI. The
entries of the network modifications are described and checked by the tabs of the advanced
dialog (advanced/).
"""

import copy
import json
import re
from pathlib import Path

# ==================== Settings ====================
SCHEMA = 3                                      # schema 2 had the penalties in multiples of λ, schema 1 also kept groups and buses apart (upgrade_settings)
OBJECTIVES = ["opf", "flow", "flow_shed", "opf_shed"]
OPF_MODELS = ["AC", "DC"]
FLOW_MODELS = ["squared", "abs_sum", "combined"]
SIMULATORS = ["andes", "psse"]
BOUNDARY_KINDS = ["zone", "area", "bus_pairs"]
GROUP_KINDS = ["zone", "area"]                  # kinds a group of buses may be
NOMINAL_FREQUENCY = 60.0                        # Hz, frequency.jl's NOMINAL_FREQUENCY: the lowest nadir stays below it
REQUIREMENT_KEYS = ["max_rocof", "max_qss_deviation", "min_nadir_frequency", "indicator_threshold", "indicator_target"]
FORBIDDEN_TAG_CHARACTERS = '\\/:*?"<>|'         # not allowed in a Windows folder name
DEFAULT_PENALTY = 20                            # × β, islanding.jl's default_penalty: all other loads, and every load with uniform shedding
LEGACY_DEFAULT_PENALTY = 1e4                    # absolute: before schema 3, the penalty of the loads no row reached (others empty)

DEFAULT_SETTINGS = {
    "schema": SCHEMA,
    "case": "cases/psse/ACTIVSg500",
    "objective": "flow_shed",
    "opf_model": "AC",
    "flow_model": "squared",
    "lambda": 500,                              # weight of the boundary flow penalty
    "beta": 500,                                # unit of the load shedding penalties
    "boundary": {"kind": "zone", "name": "", "bus_pairs": []},
    "penalties": {"uniform": None, "rows": [], "others": DEFAULT_PENALTY},     # multiples of β; rows apply in order
    "frequency_security": False,
    "voltage_security": False,
    # security requirements, optional (missing means these); the defaults of frequency.jl and voltage.jl
    "max_rocof": 0.5,                           # Hz/s, largest initial rate of change of frequency (MAX_ROCOF)
    "max_qss_deviation": 0.3,                   # Hz, largest deviation of the settling frequency (MAX_QSS_DEVIATION)
    "min_nadir_frequency": 59.5,                # Hz, lowest nadir, the first UFLS stage (MIN_NADIR_FREQUENCY)
    "indicator_threshold": 0.4,                 # a bus above it is critical (INDICATOR_THRESHOLD)
    "indicator_target": 0.35,                   # a shed brings the worst bus here, below the threshold (INDICATOR_TARGET)
    "run_dynamic_sim": True,
    "simulator": "andes",
    "open_report": True,                        # the ANDES script opens its report in the browser when done
    "html_report": False,                       # the ANDES script writes its HTML report (the GUI shows the channels itself)
    "output_tag": "",
    "modifications": {},
}


def default_settings():
    """A fresh copy of the default settings."""
    return copy.deepcopy(DEFAULT_SETTINGS)


def upgrade_settings(settings):
    """
    A copy of settings in the current schema, for the same run. Schema 1 kept the penalties of
    zones or areas (`groups`) and of buses (`buses`) apart, a bus over its group; schema 2 keeps
    one list of rows where a later row counts over an earlier one. The groups first and then the
    buses give the same penalty to every load. Up to schema 2 the penalties were multiples of λ,
    which is β in schema 3, and all other loads could be left empty for LEGACY_DEFAULT_PENALTY.
    """
    settings = copy.deepcopy(settings)
    schema = settings.get("schema", 1)
    if schema == SCHEMA:
        return settings
    penalties = settings.get("penalties") or {}
    rows = []
    if schema == 1:
        for group in penalties.get("groups", []):
            rows.append({"kind": group.get("kind"), "name": group.get("name"), "except": False, "times_beta": group.get("times_lambda")})
        for bus, times_lambda in penalties.get("buses", {}).items():
            rows.append({"kind": "bus", "name": int(bus) if str(bus).isdigit() else bus, "except": False, "times_beta": times_lambda})
    else:
        for row in penalties.get("rows", []):
            rows.append({"kind": row.get("kind"), "name": row.get("name"), "except": bool(row.get("except")), "times_beta": row.get("times_lambda")})
    others = penalties.get("others")
    lam = settings.get("lambda")
    if others is None and penalties.get("uniform") is None and is_number(lam) and lam > 0:
        others = clean_number(round(LEGACY_DEFAULT_PENALTY / lam, 10))
    settings["beta"] = lam
    settings["penalties"] = {"uniform": penalties.get("uniform"), "rows": rows, "others": others}
    settings["schema"] = SCHEMA
    return settings


def describe_penalty_row(row):
    """Where a penalty row applies, in words: "zone SPARTANB", "all but zone SPARTANB", "bus 205"."""
    where = f"{row.get('kind')} {row.get('name')}"
    return f"all but {where}" if row.get("except") else where


# ==================== Bus pairs ====================
def parse_bus_pairs(text):
    """
    Bus pairs of a text like "154-3008, 154-153" (pairs separated by commas, semicolons or new
    lines) as [[154, 3008], [154, 153]]. Raises ValueError with a readable message.
    """
    pairs = []
    for item in re.split(r"[,;\n]", text or ""):
        item = item.strip()
        if not item:
            continue
        match = re.fullmatch(r"(\d+)\s*-\s*(\d+)", item)
        if match is None:
            raise ValueError(f'bus pairs: "{item}" is not two bus numbers joined by "-", like 154-3008')
        from_bus, to_bus = int(match.group(1)), int(match.group(2))
        if from_bus == to_bus:
            raise ValueError(f'bus pairs: "{item}" names the same bus twice')
        pairs.append([from_bus, to_bus])
    return pairs


def format_bus_pairs(pairs):
    """Bus pairs as the text parse_bus_pairs reads: "154-3008, 154-153"."""
    return ", ".join(f"{int(pair[0])}-{int(pair[1])}" for pair in pairs)


# ==================== Form values <-> settings ====================
def clean_number(value):
    """A form number for the settings: None stays None, a whole number becomes an int."""
    if value is None or isinstance(value, bool):
        return None
    number = float(value)
    return int(number) if number.is_integer() else number


def clean_modifications(modifications):
    """A copy of the network modifications without the kinds that have no entry, so that {} means none."""
    return {key: copy.deepcopy(entries) for key, entries in (modifications or {}).items() if entries}


def format_value(value):
    """A number as a description shows it ("0.7", "400"); "?" for what is not a number."""
    return f"{value:g}" if is_number(value) else "?"


def build_settings(form):
    """
    The settings (schema 3) for the form's values, with the problems found while reading them
    (malformed bus pairs, penalty rows left half filled). `form` holds: case, objective,
    opf_model, flow_model, lambda, beta, boundary_kind, boundary_name, bus_pairs_text, uniform (bool),
    uniform_value, penalty_rows ([{kind: "zone" | "area" | "bus", name, except, times_beta}], in
    the form's order, which is the order they apply in), others,
    frequency_security, voltage_security, the requirements (REQUIREMENT_KEYS), run_dynamic_sim,
    simulator, open_report, html_report, output_tag, and modifications (as in the settings: the
    advanced dialog keeps them in that shape).

    With uniform shedding the penalty rows and `others` are left out, because the run ignores them.
    """
    problems = []

    # boundary
    boundary_kind = form["boundary_kind"]
    boundary = {"kind": boundary_kind, "name": "", "bus_pairs": []}
    if boundary_kind == "bus_pairs":
        try:
            boundary["bus_pairs"] = parse_bus_pairs(form["bus_pairs_text"])
        except ValueError as error:
            problems.append(str(error))
    else:
        boundary["name"] = str(form["boundary_name"] or "").strip()

    # load shedding penalties
    penalties = {"uniform": None, "rows": [], "others": None}
    if form["uniform"]:
        penalties["uniform"] = clean_number(form["uniform_value"])
        if penalties["uniform"] is None:
            problems.append("uniform shedding needs a penalty value")
    else:
        for number, row in enumerate(form["penalty_rows"], start=1):
            name = row.get("name")
            times_beta = clean_number(row.get("times_beta"))
            if name in (None, "") or times_beta is None:
                problems.append(f"penalty row {number} needs a {row['kind']} and a value")
                continue
            is_bus = row["kind"] == "bus"
            penalties["rows"].append({
                "kind": row["kind"],
                "name": int(name) if is_bus else str(name),
                "except": bool(row.get("except")) and not is_bus,
                "times_beta": times_beta,
            })
        penalties["others"] = clean_number(form["others"])
        if penalties["others"] is None:
            problems.append("all other loads need a penalty value")

    settings = {
        "schema": SCHEMA,
        "case": form["case"] or "",
        "objective": form["objective"],
        "opf_model": form["opf_model"],
        "flow_model": form["flow_model"],
        "lambda": clean_number(form["lambda"]),
        "beta": clean_number(form["beta"]),
        "boundary": boundary,
        "penalties": penalties,
        "frequency_security": bool(form["frequency_security"]),
        "voltage_security": bool(form["voltage_security"]),
        "max_rocof": clean_number(form["max_rocof"]),
        "max_qss_deviation": clean_number(form["max_qss_deviation"]),
        "min_nadir_frequency": clean_number(form["min_nadir_frequency"]),
        "indicator_threshold": clean_number(form["indicator_threshold"]),
        "indicator_target": clean_number(form["indicator_target"]),
        "run_dynamic_sim": bool(form["run_dynamic_sim"]),
        "simulator": form["simulator"],
        "open_report": bool(form["open_report"]),
        "html_report": bool(form["html_report"]),
        "output_tag": str(form["output_tag"] or "").strip(),
        "modifications": clean_modifications(form.get("modifications")),
    }
    return settings, problems


def form_values(settings):
    """
    The form's values for settings (of any schema, upgraded first): the inverse of build_settings.
    A penalty the settings leave empty (the uniform one while it is off, all other loads with
    uniform shedding) shows DEFAULT_PENALTY.
    """
    settings = upgrade_settings(settings)
    boundary = settings["boundary"]
    penalties = settings["penalties"]
    penalty_rows = []
    for row in penalties.get("rows", []):
        is_bus = row["kind"] == "bus"
        penalty_rows.append({
            "kind": row["kind"],
            "name": int(row["name"]) if is_bus else row["name"],
            "except": bool(row.get("except")) and not is_bus,
            "times_beta": row["times_beta"],
        })

    values = {
        "case": settings["case"],
        "objective": settings["objective"],
        "opf_model": settings["opf_model"],
        "flow_model": settings["flow_model"],
        "lambda": settings["lambda"],
        "beta": settings["beta"],
        "boundary_kind": boundary["kind"],
        "boundary_name": boundary.get("name", ""),
        "bus_pairs_text": format_bus_pairs(boundary.get("bus_pairs", [])),
        "uniform": penalties.get("uniform") is not None,
        "uniform_value": find_penalty(penalties, "uniform"),
        "penalty_rows": penalty_rows,
        "others": find_penalty(penalties, "others"),
        "frequency_security": settings["frequency_security"],
        "voltage_security": settings["voltage_security"],
        "run_dynamic_sim": settings["run_dynamic_sim"],
        "simulator": settings["simulator"],
        "open_report": settings.get("open_report", True),       # settings from before the box opened the report
        "html_report": settings.get("html_report", False),      # settings from before the box come in unticked
        "output_tag": settings.get("output_tag", ""),
        "modifications": clean_modifications(settings.get("modifications")),
    }
    for key in REQUIREMENT_KEYS:
        values[key] = settings.get(key, DEFAULT_SETTINGS[key])     # settings from before the requirements, at the defaults
    return values


def find_penalty(penalties, key):
    """The uniform penalty or that of all other loads ("uniform", "others"), × β; DEFAULT_PENALTY when the settings leave it empty."""
    value = penalties.get(key)
    return DEFAULT_PENALTY if value is None else value


# ==================== Validation ====================
def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def describe_missing_target(kind):
    """
    The problem of a zone or area boundary without its zone or area. The batch dialog names the
    targets itself, so the Run page leaves this one problem out when it opens the dialog.
    """
    return f"choose the {kind} the boundary encloses"


def validate(settings):
    """
    Readable problems with settings (schema 3); empty when they can be sent to the worker.
    Of the network modifications only the shape is checked here: their entries belong to the tabs
    of the advanced dialog, which check them against the case (`find_problems` in advanced/).
    """
    problems = []
    if settings.get("schema") != SCHEMA:
        problems.append(f"the settings are of schema {settings.get('schema')}, not {SCHEMA}: read them with upgrade_settings")
    if not settings.get("case"):
        problems.append("choose a case")
    if settings.get("objective") not in OBJECTIVES:
        problems.append(f"the objective must be one of {', '.join(OBJECTIVES)}")
    if settings.get("opf_model") not in OPF_MODELS:
        problems.append("the OPF model must be AC or DC")
    if settings.get("flow_model") not in FLOW_MODELS:
        problems.append(f"the flow model must be one of {', '.join(FLOW_MODELS)}")
    if settings.get("simulator") not in SIMULATORS:
        problems.append(f"the simulator must be one of {', '.join(SIMULATORS)}")
    if not is_number(settings.get("lambda")) or settings["lambda"] <= 0:
        problems.append("λ must be a positive number")
    if not is_number(settings.get("beta")) or settings["beta"] <= 0:
        problems.append("β must be a positive number")
    if settings.get("voltage_security") and settings.get("opf_model") != "AC":
        problems.append("voltage security needs the AC model")
    if not isinstance(settings.get("html_report", False), bool):
        problems.append("html_report must be true or false")
    problems.extend(find_requirement_problems(settings))

    # boundary
    boundary = settings.get("boundary", {})
    boundary_kind = boundary.get("kind")
    if boundary_kind not in BOUNDARY_KINDS:
        problems.append("the boundary must be a zone, an area or bus pairs")
    elif boundary_kind == "bus_pairs":
        if not boundary.get("bus_pairs"):
            problems.append("the boundary needs at least one bus pair, like 154-3008")
    elif not str(boundary.get("name", "")).strip():
        problems.append(describe_missing_target(boundary_kind))

    # load shedding penalties (multiples of β): rows in order, a later row over an earlier one
    # where they reach the same load; two rows for the same zone, area or bus are allowed
    penalties = settings.get("penalties", {})
    uniform = penalties.get("uniform")
    if uniform is not None and (not is_number(uniform) or uniform < 0):
        problems.append("the uniform penalty must be zero or more")
    others = penalties.get("others")
    if uniform is None and (not is_number(others) or others < 0):
        problems.append("the penalty of all other loads must be zero or more")
    group_kinds = set()
    for row in penalties.get("rows", []):
        kind = row.get("kind")
        name = str(row.get("name", "")).strip()
        if kind == "bus":
            if not name.isdigit():
                problems.append(f'"{name}" is not a bus number')
            if row.get("except"):
                problems.append(f"bus {name}: a penalty row for all but one bus is not possible, only for all but a zone or an area")
        elif kind in GROUP_KINDS:
            if not name:
                problems.append(f"a penalty row needs {'an' if kind == 'area' else 'a'} {kind}")
                continue
            group_kinds.add(kind)
            if boundary_kind in GROUP_KINDS and kind != boundary_kind:
                problems.append(f"penalty on {describe_penalty_row(row)}: this study is by {boundary_kind}, so use {boundary_kind}s or buses")
        else:
            problems.append("a penalty row is for a zone, an area or a bus")
            continue
        if not is_number(row.get("times_beta")) or row["times_beta"] < 0:
            problems.append(f"the penalty of {describe_penalty_row(row)} must be zero or more")
    if len(group_kinds) > 1:
        problems.append("penalty rows must name zones only or areas only")

    # network modifications: a list of entries per kind
    modifications = settings.get("modifications", {})
    if not isinstance(modifications, dict) or not all(isinstance(entries, list) for entries in modifications.values()):
        problems.append("the network modifications must be lists of entries, one list per kind")

    # output tag: suffix of the results folder
    output_tag = settings.get("output_tag", "")
    if not isinstance(output_tag, str):
        problems.append("the output tag must be text")
    elif any(character in FORBIDDEN_TAG_CHARACTERS for character in output_tag):
        problems.append(f"the output tag cannot contain any of {FORBIDDEN_TAG_CHARACTERS}")
    return problems


def find_requirement_problems(settings):
    """
    Readable problems with the security requirements, each checked only while its security is
    on (the form hides it otherwise); a requirement missing from the settings is at its default.
    """
    problems = []

    def find(key):
        return settings.get(key, DEFAULT_SETTINGS[key])

    if settings.get("frequency_security"):
        if not is_number(find("max_rocof")) or find("max_rocof") <= 0:
            problems.append("the largest RoCoF must be a positive number")
        if not is_number(find("max_qss_deviation")) or find("max_qss_deviation") <= 0:
            problems.append("the largest settling deviation must be a positive number")
        if not is_number(find("min_nadir_frequency")) or not 0 < find("min_nadir_frequency") < NOMINAL_FREQUENCY:
            problems.append(f"the lowest nadir must be a frequency below {NOMINAL_FREQUENCY:g} Hz")
    if settings.get("voltage_security"):
        threshold = find("indicator_threshold")
        target = find("indicator_target")
        if not is_number(threshold) or not 0 < threshold < 1:
            problems.append("the indicator threshold must be between 0 and 1")
        elif not is_number(target) or not 0 < target < threshold:
            problems.append("the shed target must be above 0 and below the indicator threshold")
    return problems


# ==================== JSON files ====================
def save_settings(path, settings):
    """Write settings to a JSON file."""
    Path(path).write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def load_settings(path):
    """Settings read from a JSON file, in the current schema."""
    return upgrade_settings(json.loads(Path(path).read_text(encoding="utf-8")))
