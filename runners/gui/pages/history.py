"""
History page: the runs in results/psse, from the GUI and from the scripts, with filters, a table
sorted by any column, and the details of the run selected. Its report and its folder open from
there, and its settings go back into the Run form, with its results when the run kept them.

The rows come from `results_index.py`, which reads the per-run settings files (and the reports
of older runs) and draws nothing. The folder is read when the page is built, on Refresh, and
when a run of this session starts or ends. Nothing is deleted here: the user deletes folders by
hand.
"""

import copy
import re
from datetime import datetime

from nicegui import ui

import advanced
import results_index
import theme
from components.results_view import build_loaded_record, find_session_record, open_folder, open_report
from components.sortable_table import SortableTable
from settings import OBJECTIVES, format_bus_pairs

# ==================== Settings ====================
TITLE = "History"
NO_VALUE = results_index.NO_VALUE
COLUMNS = [
    {"key": "time", "label": "Time"},
    {"key": "case", "label": "Case"},
    {"key": "objective", "label": "Objective"},
    {"key": "tag", "label": "Tag", "wide": True},
    {"key": "boundary", "label": "Boundary", "wide": True},
    {"key": "lambda", "label": "λ", "numeric": True},
    {"key": "beta", "label": "β", "numeric": True},
    {"key": "penalties", "label": "Penalties", "wide": True},
    {"key": "shed", "label": "Shed (MW)", "numeric": True},
    {"key": "simulator", "label": "Simulation"},
    {"key": "security", "label": "Security"},
    {"key": "solver", "label": "Solver"},
    {"key": "status", "label": "Status"},
    {"key": "report", "label": "Report"},
]
SOLVER_LABELS = {  # solver status -> what the Solver column says; any other is shown in lower case
    "LOCALLY_SOLVED": "solved",
    "OPTIMAL": "solved",
    "ALMOST_LOCALLY_SOLVED": "almost solved",
    "ALMOST_OPTIMAL": "almost solved",
    "LOCALLY_INFEASIBLE": "infeasible",
    "INFEASIBLE": "infeasible",
    "ITERATION_LIMIT": "iteration limit",
}
SOLVED = ("LOCALLY_SOLVED", "OPTIMAL")
ALMOST_SOLVED = ("ALMOST_LOCALLY_SOLVED", "ALMOST_OPTIMAL")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
STATUS_CHOICES = {
    "": "Any status",
    "finished": "finished",
    "started": "incomplete",
    "running": "running",
    "older": "no settings",
}
TONES = {"started": "warn", "older": "muted"}
STATE_DOTS = {
    "finished": "finished",
    "started": "failed",
    "running": "running",
    "older": "stopped",
}  # colour of the status dot


# ==================== What the table and the details say ====================
def describe_solver(status):
    """(text, tone) of the Solver column: "solved"; "infeasible" in red; "–" for a run that did not get that far."""
    if not status:
        return NO_VALUE, ""
    text = SOLVER_LABELS.get(status, status.lower().replace("_", " "))
    if status in SOLVED:
        return text, ""
    if status in ALMOST_SOLVED:
        return text, "cell-warn"
    return text, "cell-bad"


def read_date(text):
    """A date typed as yyyy-mm-dd, or "" while it is not a whole day of the calendar (it is being typed)."""
    text = (text or "").strip()
    if not DATE.fullmatch(text):
        return ""
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return ""
    return text


def build_date_field(on_change):
    """A date typed as yyyy-mm-dd whatever the browser's language (a date input shows the system's form), or picked in a calendar from its icon."""
    field = ui.input(placeholder="yyyy-mm-dd", on_change=on_change).props('mask="####-##-##"').classes("field-date")
    with field:
        with ui.menu().props("no-parent-event").classes("date-menu") as menu:
            ui.date(on_change=menu.close).props("minimal flat").bind_value(field)
    with field.add_slot("append"):
        ui.icon(theme.ICONS["calendar"]).classes("date-icon").on("click", menu.open)
    return field


def build_table_row(row):
    """A row of the table for a row of results_index: texts to show, and values to sort by."""
    solver, solver_tone = describe_solver(row["solver"])
    return {
        "id": row["id"],
        "tone": TONES.get(row["status"], ""),
        "tones": {"solver": solver_tone},
        "time": row["time_text"],
        "case": row["case"] or NO_VALUE,
        "objective": row["objective"] or NO_VALUE,
        "tag": row["tag"] or NO_VALUE,
        "boundary": row["boundary"],
        "lambda": results_index.format_number(row["lambda"]),
        "beta": results_index.format_number(row["beta"]),
        "penalties": row["penalties"],
        "shed": results_index.format_number(row["shed_mw"]),
        "simulator": row["simulator"],
        "security": row["security"].replace("frequency", "freq").replace("voltage", "volt"),
        "solver": solver,
        "status": results_index.STATUS_LABELS[row["status"]],
        "report": "report" if row["report"] else NO_VALUE,
        "sort": {"time": row["time"], "lambda": row["lambda"], "beta": row["beta"], "shed": row["shed_mw"]},
    }


def describe_seconds(seconds):
    """ "solve 19.1 s, simulation 52.0 s, total 80.3 s" from a record's `seconds`."""
    if not seconds:
        return NO_VALUE
    parts = []
    for key, name in (("solve", "solve"), ("dynamic_sim", "simulation"), ("total", "total")):
        if seconds.get(key) is not None:
            parts.append(f"{name} {seconds[key]:.1f} s")
    return ", ".join(parts) or NO_VALUE


def describe_result(summary):
    """The facts of a record's summary: [(name, text)]."""
    if not summary:
        return [("Result", "none: the run did not finish")]
    facts = [
        ("Solver", summary.get("termination_status") or NO_VALUE),
        ("Objective value", NO_VALUE if summary.get("objective") is None else str(summary["objective"])),
        ("Load shed", f"{results_index.format_number(summary.get('preemptive_shed_mw'))} MW"),
    ]
    voltage = summary.get("voltage_security")
    if voltage:
        verified = "verified" if voltage.get("verified") else "not verified"
        worst = voltage.get("worst_indicator")
        if worst is None:       # the last optimization did not solve, so its islands were not checked
            facts.append(("Voltage", f"{verified} in {voltage.get('rounds')} rounds: the optimization did not solve"))
        else:
            facts.append(("Voltage", f"{verified} in {voltage.get('rounds')} rounds, worst indicator {worst:.3f}"))
    return facts


def describe_settings_row(row):
    """The facts of a run with a settings file: [(name, text)], and notes as sentences."""
    record = row["record"]
    gui_settings = record.get("gui_settings")
    facts = [
        ("Started", format_iso(record.get("started"))),
        ("Finished", format_iso(record.get("finished")) if record.get("finished") else "never"),
        ("Took", describe_seconds(record.get("seconds"))),
        ("Folder", row["folder"]),
        ("Case", row["case_path"] or row["case"]),
        ("Objective", f"{record.get('objective')}, {record.get('opf_model')}, flow penalty {record.get('flow_model')}"),
    ]
    boundary = row["boundary"]
    target_lines = record.get("target_lines") or []
    if gui_settings and gui_settings["boundary"]["kind"] == "bus_pairs":
        boundary = format_bus_pairs(gui_settings["boundary"]["bus_pairs"])
    elif not gui_settings and not any(record.get(f"target_{kind}") for kind in ("zone", "area")):
        boundary = format_bus_pairs(results_index.find_bus_pairs(target_lines))
    facts.append(("Boundary", f"{boundary} ({len(target_lines)} branches)"))
    facts.append(("λ", results_index.format_number(record.get("lambda"))))
    facts.append(("β", results_index.format_number(results_index.find_record_beta(record))))
    facts.append(("Penalties", row["penalties"]))
    if gui_settings:
        modifications = advanced.describe(gui_settings.get("modifications") or {})
        facts.append(("Modifications", "; ".join(modifications) if modifications else "none"))
    else:
        facts.append(("Modifications", "not recorded"))
    facts.append(("Security", row["security"]))
    facts.append(("Simulation", row["simulator"]))
    facts.extend(describe_result(record.get("summary")))
    files = record.get("files") or {}
    names = [row["file"]] + [files[key] for key in ("excel", "report") if files.get(key)]
    if row["result"]:
        names.append(row["result"])
    facts.append(("Files", "\n".join(names)))

    notes = []
    if row["status"] == "started":
        notes.append("This run never finished: it failed, was stopped, or is running outside this GUI.")
    elif row["status"] == "running":
        notes.append("This run is running now in this GUI.")
    if gui_settings and row["result"]:
        notes.append(
            "Started from the GUI: Load into Run gives the form these settings as they were, and shows the run's results."
        )
    elif gui_settings:
        notes.append(
            "Started from the GUI: Load into Run gives the form these settings as they were. The run kept no results "
            "to show."
        )
    else:
        notes.append(
            "Started from a script (islanding.jl or batch_islanding.jl): Load into Run fills the form with what "
            "the run recorded. Changes the script made to the network, such as load scaling, are not recorded."
        )
    if files.get("raw"):
        notes.append(f"The RAW file {files['raw']} is the folder's, and a later run of this folder writes over it.")
    return facts, notes


def describe_report_row(row):
    """The facts of an older run (a report without a settings file): [(name, text)], and notes."""
    facts = [
        ("Report written", row["time_text"]),
        ("Folder", row["folder"]),
        ("Case", row["case"] or NO_VALUE),
        ("Objective", row["objective"] or NO_VALUE),
        ("Tag", row["tag"] or NO_VALUE),
        ("Simulation", row["simulator"]),
        ("Files", row["file"]),
    ]
    notes = [
        "This run is from before runs kept a settings file, so its settings are not known and it cannot be loaded into the Run form."
    ]
    info = row["run_info"]
    if info:
        facts.extend(
            [
                ("Boundary", row["boundary"]),
                ("Penalties", row["penalties"]),
                ("Load shed", f"{results_index.format_number(row['shed_mw'])} MW"),
                ("Flow penalty", info.get("flow_model") or NO_VALUE),
                ("Security", row["security"]),
            ]
        )
        notes.append(
            "Boundary, penalties, shed and security come from the folder's run_info.json, which this run wrote "
            "(it was the folder's last run)."
        )
    return facts, notes


def format_iso(iso):
    """ "2026-11-21 02:15:52" from an ISO time."""
    return iso.replace("T", " ") if iso else NO_VALUE


# ==================== The page ====================
class HistoryPage:
    """The History page of one browser tab: the runs, the filters, the selected run."""

    def __init__(self, ctx, client_state):
        self.ctx = ctx
        self.client_state = (
            client_state  # of this browser tab: the Run form, the functions that load it and show a page
        )
        self.rows = []  # every run, from results_index
        self.shown = []  # the runs that pass the filters
        self.selected = None  # id of the selected run
        self.shown_details = None  # the run whose details are on show, as it was then
        self.read_at = ""  # clock time the folders were last read
        self.running = set()  # (number, stages reached) of this session's runs that are running
        self.outdated = False  # a run changed since the folders were read, while another page was shown
        self.load_request = 0  # counts Load into Run clicks: a newer one replaces one still waiting for Julia

    # -------------------- layout --------------------
    def build(self):
        with theme.panel().classes("history-panel"):
            with theme.toolbar():
                theme.eyebrow("Runs in results/psse")
                self.count = theme.toolbar_text()
                with self.count:
                    self.count_tooltip = ui.tooltip()  # the settings files that could not be read, and why
                theme.button("Refresh", icon="refresh", kind="ghost", on_click=self.refresh, busy=True).tooltip(
                    "Read the results folders again"
                )
            with ui.element("div").classes("history-filters"):
                self.text = ui.input(placeholder="folder or tag", on_change=self._filter).classes("field-text")
                self.case = ui.select({"": "All cases"}, value="", on_change=self._filter).classes("field-choice")
                self.objective = ui.select({"": "All objectives"}, value="", on_change=self._filter).classes(
                    "field-choice"
                )
                self.group = ui.select(
                    {"": "Any zone or area"}, value="", with_input=True, on_change=self._filter
                ).classes("field-group")
                self.simulator = ui.select({"": "Any simulation"}, value="", on_change=self._filter).classes(
                    "field-choice"
                )
                self.status = ui.select(dict(STATUS_CHOICES), value="", on_change=self._filter).classes("field-choice")
                theme.label("From")
                self.date_from = build_date_field(self._filter)
                theme.label("to")
                self.date_to = build_date_field(self._filter)
                self.with_report = ui.checkbox("Only with a report", on_change=self._filter)
                theme.button("Clear", kind="ghost", on_click=self._clear_filters).tooltip("Show every run")
            with ui.element("div").classes("history-body"):
                self.table = SortableTable(
                    COLUMNS,
                    order={"key": "time", "descending": True},
                    empty="No run passes these filters.",
                    on_select=self._select,
                    on_open=self._open_run,
                )
                with ui.element("div").classes("history-side"):
                    # no ring: it shows the Run page at once, whose form says what it waits for
                    self.load_button = theme.button("Load into Run", kind="primary", on_click=self._load_into_run)
                    self.load_button.tooltip("Or double-click the run, or press Enter")
                    self.compare_button = theme.button("Add to compare", kind="soft", on_click=self._add_to_compare)
                    with self.compare_button:
                        self.compare_tooltip = ui.tooltip()  # why this run cannot be compared, when it cannot
                    with theme.line():
                        self.report_button = theme.button("Open report", kind="ghost", on_click=self._open_report)
                        self.folder_button = theme.button("Open folder", kind="ghost", on_click=self._open_folder)
                    theme.eyebrow("Run")  # with a line above it, under the buttons
                    self.details = ui.element("div").classes("history-details")
        self.refresh()

    # -------------------- reading the folders --------------------
    def refresh(self):
        """Read results/psse again, keeping the filters and the selection."""
        self.rows, unreadable = results_index.scan_results(self.ctx.repo_root)
        self.read_at = datetime.now().strftime("%H:%M:%S")
        self.outdated = False
        running = self.ctx.runs.find_running()
        if running is not None:
            folder = results_index.calc_folder_name(running["settings"])
            since = datetime.fromtimestamp(running["started_at"]).isoformat(timespec="seconds")
            results_index.mark_running(self.rows, folder, since)
        self.unreadable = unreadable
        self._offer_choices()
        self._filter()

    def runs_changed(self):
        """
        A run of this session started, reached a stage or ended: read the folders again, so it
        shows as it is (its settings file is written when it starts to solve). Other changes, such
        as a new log line, do not read them. Reading them holds up the whole app for a moment, so
        while another page is shown they are read once, when this one is shown again (`page_shown`).
        """
        running = {
            (record["number"], len(record["stages"]))
            for record in self.ctx.runs.records
            if record["status"] == "running"
        }
        if running == self.running:
            return
        self.running = running
        if self.client_state["is_page_shown"](TITLE):
            self.refresh()
        else:
            self.outdated = True

    def page_shown(self, event):
        """A page of this browser tab was brought forward: when it is this one, show the runs as they are now."""
        if event.value == TITLE and self.outdated:
            self.refresh()

    def _offer_choices(self):
        """What the filters offer: the cases, objectives, zones and areas, and simulations the runs have."""

        def offer(select, first, values):
            options = dict(first)
            options.update({value: value for value in values})
            select.set_options(options, value=select.value if select.value in options else "")

        offer(self.case, {"": "All cases"}, results_index.find_choices(self.rows, "case"))
        objectives = [objective for objective in OBJECTIVES if any(row["objective"] == objective for row in self.rows)]
        offer(self.objective, {"": "All objectives"}, objectives)
        offer(self.group, {"": "Any zone or area"}, results_index.find_group_choices(self.rows))
        offer(self.simulator, {"": "Any simulation"}, results_index.find_choices(self.rows, "simulator"))

    # -------------------- filters --------------------
    def _filter(self, _event=None):
        self.shown = results_index.filter_rows(
            self.rows,
            text=self.text.value,
            case=self.case.value,
            objective=self.objective.value,
            group=self.group.value,
            simulator=self.simulator.value,
            date_from=read_date(self.date_from.value),
            date_to=read_date(self.date_to.value),
            status=self.status.value,
            with_report=self.with_report.value,
        )
        if self.selected not in {row["id"] for row in self.shown}:
            self.selected = None
        text = (
            f"{len(self.rows)} runs"
            if len(self.shown) == len(self.rows)
            else f"{len(self.shown)} of {len(self.rows)} runs"
        )
        if self.unreadable:
            unreadable = len(self.unreadable)
            text += f"; {unreadable} settings file{'s' if unreadable > 1 else ''} could not be read"
        self.count.text = f"{text} · read at {self.read_at}"
        self.count_tooltip.text = "; ".join(f"{name}: {reason}" for name, reason in self.unreadable)
        self.count_tooltip.set_visibility(bool(self.unreadable))
        self.table.show([build_table_row(row) for row in self.shown], self.selected)
        self._show_details()

    def _clear_filters(self):
        for field in (self.text, self.date_from, self.date_to):
            field.set_value("")
        for select in (self.case, self.objective, self.group, self.simulator, self.status):
            select.set_value("")
        self.with_report.set_value(False)
        self._filter()

    # -------------------- the selected run --------------------
    def _find_selected(self):
        for row in self.shown:
            if row["id"] == self.selected:
                return row
        return None

    def _select(self, row_id):
        self.selected = row_id
        self._show_details()

    def _show_details(self):
        row = self._find_selected()
        if row == self.shown_details and row is not None:
            return  # the folders were read again and this run did not change: no flicker
        self.shown_details = row
        self.details.clear()
        with self.details:
            if row is None:
                theme.hint(
                    "Click a run in the table to see its settings and results. The arrow keys move up and down, "
                    "and a double-click or Enter loads the run into Run."
                )
            else:
                facts, notes = describe_settings_row(row) if row["kind"] == "settings" else describe_report_row(row)
                with theme.facts():
                    theme.fact_label("Status")
                    theme.State(STATE_DOTS[row["status"]], results_index.STATUS_LABELS[row["status"]])
                    for name, text in facts:
                        theme.fact(name, text)
                for note in notes:
                    theme.hint(note)
        self.report_button.set_enabled(row is not None and bool(row["report"]))
        self.folder_button.set_enabled(row is not None)
        self.load_button.set_enabled(row is not None and row["kind"] == "settings")
        refusal = self._find_compare_refusal(row)
        self.compare_button.set_enabled(not refusal)
        self.compare_tooltip.text = refusal
        self.compare_tooltip.set_visibility(bool(refusal))

    # -------------------- actions --------------------
    def _open_report(self):
        row = self._find_selected()
        if row is not None and row["report"]:
            open_report({"output_path": row["path"], "report": row["report"]})

    def _open_folder(self):
        row = self._find_selected()
        if row is not None:
            open_folder({"output_path": row["path"]})

    def _find_result(self, row, run_settings):
        """
        The run whose results go into the Run page's results panel with the row's settings: this
        session's own run when it ran here, otherwise the results the run kept in its folder; and
        "", or a sentence saying why there are none.
        """
        session_record = find_session_record(self.ctx.runs.records, row["folder"], row["file"])
        if session_record is not None:
            return session_record, ""
        summary, missing = results_index.read_result(row)
        if summary is None:
            return None, missing
        return build_loaded_record(row["id"], copy.deepcopy(run_settings), summary, row["time_text"]), ""

    def _find_compare_refusal(self, row):
        """Why the selected run cannot go to the Compare page, for the button's tooltip, or "" when it can: it needs the results a GUI run keeps."""
        if row is None:
            return "Select a run first"
        if row["kind"] != "settings":
            return "This run is from before runs kept a settings file, so it has no results to compare"
        if find_session_record(self.ctx.runs.records, row["folder"], row["file"]) is not None or row["result"]:
            return ""
        _summary, missing = results_index.read_result(row)       # no results file: the sentence saying why
        return missing

    def _add_to_compare(self):
        """Put the selected run on the Compare page: this session's own run when it ran here, otherwise the results it kept."""
        row = self._find_selected()
        if row is None or row["kind"] != "settings":
            return
        record, missing = self._find_result(row, row["record"].get("gui_settings"))
        if record is None:
            ui.notify(missing, position="top")
            return
        refusal = self.ctx.compare.add(record)
        count = len(self.ctx.compare.records)
        added = f"The run of {row['time_text']} ({row['folder']}) is on the Compare page, with {count} run{'s' if count > 1 else ''} there now."
        ui.notify(refusal or added, position="top")

    async def _open_run(self, row_id):
        """A run double-clicked, or Enter on the selected one: load it into Run, as the Load into Run button does."""
        self._select(row_id)
        row = self._find_selected()
        if row is None:
            return
        if row["kind"] != "settings":
            ui.notify("This run is from before runs kept a settings file, so it cannot be loaded into Run.", position="top")
            return
        await self._load_into_run()

    async def _load_into_run(self):
        """Put the selected run's settings into the Run form of this browser tab, show its results, and show the Run page."""
        row = self._find_selected()
        if row is None or row["kind"] != "settings":
            return
        form = self.client_state.get("run_form")
        if form is None or not form.cases_loaded:
            ui.notify("The Run form is not ready yet: Julia has not given the case list.", position="top")
            return
        case = row["case_path"]
        if case not in (self.ctx.state.get("cases") or []):
            ui.notify(
                f"The case {case or row['case']} is not in cases/psse, so this run cannot be loaded.",
                position="top",
                type="warning",
            )
            return
        record = row["record"]
        notes = []
        self.load_request += 1
        request = self.load_request
        # the Run page first: its form says what it waits for while Julia reads the case
        self.client_state["show_page"]("Run")
        if row["from_gui"]:
            run_settings = copy.deepcopy(record["gui_settings"])
        else:
            case_info, error = await form.find_case_info(case)
            if request != self.load_request:  # another run was loaded meanwhile
                return
            if error:
                ui.notify(
                    f"The settings were not loaded, because the case could not be read: {error}",
                    position="top",
                    type="warning",
                )
                return
            load_buses = {load["bus"] for load in case_info.get("loads", []) if load["status"] != 0}
            run_settings, notes = results_index.build_settings_from_record(record, case, load_buses)
        result, missing = self._find_result(
            row, run_settings
        )  # after the check above: the results of the run clicked last
        message = f"The settings of the run of {row['time_text']} ({row['folder']}) are in the form."
        notes = [message] + notes + ([missing] if missing else [])
        await self.client_state["load_settings"](run_settings, " ".join(notes), result)


def build(ctx):
    """The History page of one browser tab."""
    page = HistoryPage(ctx, ctx.client_state())
    page.build()
    page.client_state["on_page_shown"](page.page_shown)
    remove = ctx.runs.on_change(page.runs_changed)
    ui.context.client.on_delete(remove)
