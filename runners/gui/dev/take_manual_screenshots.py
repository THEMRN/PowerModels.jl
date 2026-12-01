"""
Screenshots of the user manual (runners/gui/docs/manual.typ), taken from a GUI of its own with
Playwright in headless Chromium, so that they can be taken again when the GUI changes.

The script does every step the manual describes, in the manual's order, on the savnw case with
ANDES: the first study, a run with frequency and voltage security, the same run with another β,
a batch, the Compare, Network and History pages, Stop, Restart Julia and Quit. Its runs have
output tags that start with "manual", so their results folders (results/psse/savnw_flow_shed_manual*)
can be found and deleted afterwards. It ends by quitting that GUI.

Start a fresh GUI on a port of its own, never the one in use (8080), then run the script:

    python runners/gui/app.py --port 8090 --no-browser
    python runners/gui/dev/take_manual_screenshots.py --port 8090

It needs `pip install playwright` and `python -m playwright install chromium`. The GUI must have
no runs yet: the manual's run numbers and its empty form come from a fresh start. The first run
compiles Julia, so the whole script takes about ten minutes. It prints the centres of the parts
of the window tour as fractions of the image; the markers in manual.typ (`tour-markers`) are set
beside them by hand, so that they do not cover what they point at.
"""

import argparse
import re
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

# ==================== Settings ====================
VIEWPORT = {"width": 1440, "height": 900}       # CSS px
SCALE = 2                                       # device scale factor: sharp images in the PDF
OUT = Path(__file__).resolve().parents[1] / "docs" / "img"
CASE = "savnw"
FIRST_TAG = "manual"                            # the first study
SECURE_TAG = "manual_secure"                    # frequency and voltage security
SECURE_BETA_TAG = "manual_secure_b25"           # the same with another β
SECURE_BETA = 25
BATCH_TAG = "manual_batch"
BATCH_BETAS = "50, 100, 250"
STOP_TAG = "manual_stop"                        # the run that is stopped
HISTORY_FILTER = "manual"                       # the History filter that finds every run of this script
SECURE_PRESET = "savnw; island on top"
NETWORK_BUS = 3005                              # the bus of the dynamic response on the Compare page
RUN_TIMEOUT = 1800                              # s, a run (the first one compiles Julia)
SHOT_CSS_ID = "manual-shot-css"
STRIP_WIDTH = 1180                              # CSS px, the left part of the status strip: the run, its stages and "now"
LOG_HEIGHT = 330                                # CSS px, the top of the log dialog


# ==================== Finding things by their labels ====================
def field(scope, label):
    """The control right after the field label `label` (a select, a number, a toggle, a stack of them)."""
    xpath = (
        "xpath=.//div[contains(concat(' ', normalize-space(@class), ' '), ' field-label ')"
        f" and normalize-space()='{label}']/following-sibling::*[1]"
    )
    return scope.locator(xpath).first


def select_of(scope, label):
    return field(scope, label).locator("xpath=descendant-or-self::label[contains(@class,'q-field')]").first


def pick(page, select, option, exact=False):
    """Open a select and click the option that starts with `option` (or is `option`)."""
    select.click()
    pattern = re.compile("^\\s*" + re.escape(str(option)) + ("\\s*$" if exact else ""), re.I)
    item = page.locator(".q-menu .q-item").filter(has_text=pattern).first
    item.wait_for(state="visible", timeout=15000)
    item.click()
    page.wait_for_timeout(400)


def choose(page, scope, label, option, exact=False):
    pick(page, select_of(scope, label), option, exact)


def toggle(scope, label, option):
    field(scope, label).locator("button", has_text=option).first.click()


def type_into(scope, label, value):
    box = field(scope, label).locator("input, textarea").first
    box.fill(str(value))
    box.press("Tab")


def tick(page, text, on=True, scope=None):
    box = (scope or page).locator(".q-checkbox", has_text=text).first
    if (box.get_attribute("aria-checked") == "true") != on:
        box.click()
        page.wait_for_timeout(300)


def button(scope, name):
    return scope.get_by_role("button", name=re.compile("^\\s*" + re.escape(name) + "\\s*$")).first


def button_starting(scope, text):
    """A button whose text starts with `text`: "Advanced (1)", "Queue (2, paused)"."""
    return scope.get_by_role("button", name=re.compile(r"^\s*" + re.escape(text))).first


def dialog(page):
    """The white box of the dialog that is open."""
    return page.locator(".q-dialog .dialog").filter(visible=True).last


def results_tab(page, name):
    page.locator(".results-tabs .q-tab").filter(has_text=re.compile(f"^\\s*{name}\\s*$")).first.click()
    page.wait_for_timeout(800)


def page_tab(page, name):
    page.locator("header .q-tab").filter(has_text=name).first.click()
    page.wait_for_timeout(1000)


def runs_row(page, tag):
    return page.locator(".runs-row").filter(has=page.get_by_text(tag, exact=True)).first


# ==================== Waiting ====================
def wait_until(check, timeout, what, step=0.5):
    end = time.time() + timeout
    while time.time() < end:
        value = check()
        if value:
            return value
        time.sleep(step)
    raise TimeoutError(f"waited {timeout} s for {what}")


def case_hint(page):
    return field(page, "Case").locator(".hint").first.inner_text()


def wait_case(page, pattern, timeout=600):
    """Wait until the hint under the case matches `pattern`: Julia read the case."""
    return wait_until(lambda: re.search(pattern, case_hint(page)), timeout, f"the case hint {pattern}")


def strip_run(page):
    """(number, state) of the run the status strip shows; (0, "") before the first run."""
    label = page.locator(".strip .strip-run")
    if not label.count() or not label.first.is_visible():
        return 0, ""
    number = int(label.first.inner_text().split()[-1])
    row = page.locator(".strip .strip-row").first.inner_text()
    match = re.search(r"\b(running|finished|failed|stopped)\b", row)
    return number, match.group(1) if match else ""


def wait_run(page, number, timeout=RUN_TIMEOUT):
    """
    Wait until run `number` has ended, and return how (finished, failed, stopped). The strip shows
    the latest run only, so a later run on it means that this one ended ("ended").
    """
    def ended():
        shown, state = strip_run(page)
        if shown > number:
            return "ended"
        return state if shown == number and state in ("finished", "failed", "stopped") else ""
    return wait_until(ended, timeout, f"run {number} to end", step=1)


def wait_julia_ready(page, timeout=600):
    pill = page.locator("header .state.pill").first
    wait_until(lambda: "Julia ready" in pill.inner_text(), timeout, "Julia ready")


def wait_covers(page, timeout=120):
    """Wait until no cover says that a part of the page waits (a chart being read, a network being placed)."""
    wait_until(lambda: page.locator(".wait-cover").filter(visible=True).count() == 0, timeout, "the covers to go")


def start_run(page):
    """Click Run and return the new run's number."""
    number = strip_run(page)[0] + 1
    button(page, "Run").click()
    return number


# ==================== Screenshots ====================
def set_shot_css(page, hide_strip=True):
    """Hide what does not belong in a crop: the notifications, and the status strip unless it is the subject."""
    css = ".q-notifications { display: none !important; }"
    if hide_strip:
        css += " .strip, .strip-room { display: none !important; }"
    page.evaluate(
        """([id, css]) => {
            let style = document.getElementById(id);
            if (!style) { style = document.createElement('style'); style.id = id; document.head.appendChild(style); }
            style.textContent = css;
        }""",
        [SHOT_CSS_ID, css],
    )


def clear_shot_css(page):
    """Show the page as it is again: the strip reads as a run's state only while it is shown."""
    page.evaluate("id => document.getElementById(id)?.remove()", SHOT_CSS_ID)


# a part's rectangle in page coordinates: its box, or (tight) the union of what it shows, its text,
# controls, tables and drawings, since a block can be far wider than what is in it
RECT_JS = """([element, tight]) => {
    const whole = ['TABLE', 'svg', 'CANVAS', 'IMG', 'BUTTON', 'INPUT', 'TEXTAREA'];
    const controls = ['q-field', 'q-checkbox', 'q-btn-group'];
    const rects = [];
    const add = r => { if (r.width > 0 && r.height > 0) rects.push(r); };
    const walk = node => {
        if (node.nodeType === 3) {
            if (!node.textContent.trim()) return;
            // a text cut with "..." shows only what fits in its element
            const range = document.createRange();
            range.selectNodeContents(node);
            const text = range.getBoundingClientRect(), box = node.parentElement.getBoundingClientRect();
            const left = Math.max(text.left, box.left), right = Math.min(text.right, box.right);
            add({left, right, top: text.top, bottom: text.bottom, width: right - left, height: text.bottom - text.top});
            return;
        }
        if (node.nodeType !== 1) return;
        const style = getComputedStyle(node);
        if (style.display === 'none' || style.visibility === 'hidden') return;
        if (whole.includes(node.tagName) || controls.some(name => node.classList.contains(name))) { add(node.getBoundingClientRect()); return; }
        for (const child of node.childNodes) walk(child);
    };
    if (tight) walk(element); else add(element.getBoundingClientRect());
    const left = Math.min(...rects.map(r => r.left)), top = Math.min(...rects.map(r => r.top));
    const right = Math.max(...rects.map(r => r.right)), bottom = Math.max(...rects.map(r => r.bottom));
    return {x: left + window.scrollX, y: top + window.scrollY, width: right - left, height: bottom - top};
}"""


def page_rect(locator, tight=False):
    return locator.evaluate("(element, tight) => (" + RECT_JS + ")([element, tight])", tight)


def shot(page, name, *locators, pad=None, tight=False, right_edge=None, width=None, height=None, hide_strip=True):
    """
    A crop of the page around `locators` (their union), saved as img/<name>.png; returns its width
    in CSS px. `tight` crops to what the parts show rather than to their boxes, with a margin.
    `right_edge`, a part whose right side ends the crop (what lies right of it is left out).
    `width` and `height` (CSS px) keep only the left or the top part of a crop that is wider or
    taller: the stages of the status strip, the top of a long log.
    """
    set_shot_css(page, hide_strip)
    page.mouse.move(VIEWPORT["width"] - 2, 2)       # no hover look on what was clicked last
    page.wait_for_timeout(300)
    pad = (10 if tight else 0) if pad is None else pad
    rects = [page_rect(locator, tight) for locator in locators]
    left = max(0, min(rect["x"] for rect in rects) - pad)
    top = max(0, min(rect["y"] for rect in rects) - pad)
    right = max(rect["x"] + rect["width"] for rect in rects) + pad
    if right_edge is not None:
        edge = page_rect(right_edge, tight)
        right = edge["x"] + edge["width"] + pad
    if width is not None:
        right = min(right, left + width)
    bottom = max(rect["y"] + rect["height"] for rect in rects) + pad
    if height is not None:
        bottom = min(bottom, top + height)
    clip = {"x": left, "y": top, "width": right - left, "height": bottom - top}
    page.screenshot(path=str(OUT / f"{name}.png"), clip=clip, full_page=True)
    clear_shot_css(page)
    print(f"  {name}.png  {round(clip['width'])} x {round(clip['height'])} CSS px")
    return clip["width"]


def shot_clip(page, name, clip):
    """A crop of the page at `clip` (page coordinates, CSS px), saved as img/<name>.png."""
    set_shot_css(page)
    page.mouse.move(VIEWPORT["width"] - 2, 2)
    page.wait_for_timeout(300)
    page.screenshot(path=str(OUT / f"{name}.png"), clip=clip, full_page=True)
    clear_shot_css(page)
    print(f"  {name}.png  {round(clip['width'])} x {round(clip['height'])} CSS px")


def window_shot(page, name, hide_strip=False):
    set_shot_css(page, hide_strip)
    page.mouse.move(VIEWPORT["width"] - 2, 300)
    page.wait_for_timeout(300)
    page.screenshot(path=str(OUT / f"{name}.png"))
    clear_shot_css(page)
    print(f"  {name}.png  window")


def print_markers(page, markers):
    """Where each part of the tour is, as fractions of the window: for the numbered markers in manual.typ."""
    print("  tour markers (number, x, y as fractions of the window):")
    for number, locator in markers:
        box = locator.bounding_box()
        x = (box["x"] + box["width"] / 2) / VIEWPORT["width"]
        y = (box["y"] + box["height"] / 2) / VIEWPORT["height"]
        print(f"    ({number}, {x:.3f}, {y:.3f}),")


# ==================== The steps of the manual ====================
def first_study(page):
    """Chapter "A first study": savnw, zone SECOND, a cheap shed inside it, the ANDES simulation."""
    print("first study")
    wait_julia_ready(page)
    wait_case(page, r"loads")
    choose(page, page, "Case", CASE, exact=True)
    wait_case(page, r"8 loads")
    toggle(page, "Select by", "Zone")
    page.wait_for_timeout(400)
    choose(page, page, "Zone", "SECOND")
    button(page, "Add row").click()
    page.wait_for_timeout(500)
    row = page.locator(".penalty-row").filter(has=page.locator("label.q-select")).last
    pick(page, row.locator("label.q-select").nth(0), "Zone", exact=True)
    row = page.locator(".penalty-row").filter(has=page.locator("label.q-select")).last
    pick(page, row.locator("label.q-select").nth(1), "SECOND")
    row = page.locator(".penalty-row").filter(has=page.locator("label.q-select")).last
    row.locator("input").last.fill("2")
    row.locator("input").last.press("Tab")
    type_into(page, "Output tag", FIRST_TAG)
    page.wait_for_timeout(500)

    sections = page.locator(".sheet").first.locator(":scope > .section")
    shot(page, "run-form-model", sections.nth(0), sections.nth(1))
    shot(page, "run-form-penalties", sections.nth(2))

    number = start_run(page)
    note = page.locator(".strip .strip-now").first

    def hint_or_end():
        if "compiles" in note.inner_text():
            return "hint"
        shown, state = strip_run(page)
        return "ended" if shown == number and state in ("finished", "failed", "stopped") else ""

    if wait_until(hint_or_end, RUN_TIMEOUT, "the first-run hint") == "hint":
        shot(page, "status-strip-running", page.locator(".strip").first, width=STRIP_WIDTH, hide_strip=False)
    else:
        print("  the run ended before the first-run hint showed: no status-strip-running.png")
    print("  run", number, wait_run(page, number))
    page.wait_for_timeout(1500)
    first_study_shots(page)


def first_study_shots(page):
    """The window tour and the results of the first study, which is on show."""
    page.evaluate("window.scrollTo(0, 0)")
    window_shot(page, "window-tour")
    header = page.locator("header").first
    toolbar = page.locator(".panel").first.locator(".toolbar").first
    print_markers(page, [
        (1, header.locator(".q-tabs").first),
        (2, header.locator(".state.pill").first),
        (3, button(header, "Restart Julia")),
        (4, button(header, "Quit")),
        (5, toolbar.locator(".btn-fold").first),
        (6, select_of(toolbar, "Preset")),
        (7, button_starting(toolbar, "Advanced")),
        (8, button(toolbar, "Run")),
        (9, page.locator(".sheet").first),
        (10, page.locator(".results-tabs").first),
        (11, page.locator(".strip").first),
    ])

    results = page.locator(".panel").filter(has=page.locator(".results-tabs")).first
    summary = results.locator(".q-tab-panel").filter(visible=True).first.locator(".section")
    shot(page, "results-summary-1", results.locator(".toolbar").first, results.locator(".results-tabs").first,
         summary.nth(0), summary.nth(1), tight=True)
    shot(page, "results-summary-2", summary.nth(2), summary.nth(3), tight=True)
    for name, tab in (("results-generation", "Generation"), ("results-boundary-flows", "Boundary flows"),
                      ("results-files", "Files")):
        results_tab(page, tab)
        shot(page, name, visible_tab_body(results), tight=True)
    results_tab(page, "Load shedding")
    sides = visible_tab_body(results).locator(".shed-side")
    shot(page, "results-load-shedding", sides.nth(0), tight=True)
    shot(page, "results-ufls", sides.nth(1), tight=True)

    results_tab(page, "Dynamics")
    wait_covers(page)
    page.wait_for_timeout(1500)
    where = field(results, "Where")
    if where.count() and where.is_visible():
        where.locator("button", has_text="zone SECOND").first.click()
        page.wait_for_timeout(500)
        wait_covers(page)
        page.wait_for_timeout(1500)
    body = visible_tab_body(results)
    shot(page, "results-dynamics", body.locator(".dyn-controls").first, body.locator(".dyn-chart").first, tight=True,
         right_edge=body.locator(".dyn-chart").first)
    shot(page, "results-dynamics-stats", body.locator(".dyn-stats").first, tight=True)

    # the runs table without its buttons, which have a crop of their own
    runs_panel = page.locator(".panel").filter(has_text="Runs in this session").first
    first_row = runs_row(page, FIRST_TAG)
    shot(page, "runs-table", runs_panel.locator(".toolbar").first, runs_panel.locator(".runs-head").first,
         first_row, tight=True, right_edge=first_row.locator(".num").last)
    shot(page, "runs-actions", first_row.locator(".runs-actions").first, tight=True)
    button(first_row, "Log").click()
    page.wait_for_timeout(1000)
    shot(page, "log-dialog", dialog(page), height=LOG_HEIGHT)
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)


def visible_tab_body(results):
    """The body of the results tab on show."""
    return results.locator(".q-tab-panel").filter(visible=True).first.locator(".tab-body").first


def security_runs(page):
    """Chapter "The Run page": a preset, frequency and voltage security, and the same run with another β."""
    print("security runs")
    choose(page, page, "Preset", SECURE_PRESET)
    page.wait_for_timeout(2500)
    toolbar = page.locator(".panel").first.locator(".toolbar").first
    shot(page, "presets", toolbar.locator(".btn-fold").first, select_of(toolbar, "Preset"), button(toolbar, "Delete"),
         toolbar.locator(".toolbar-text").first, page.locator(".modifications .eyebrow").first,
         page.locator(".modifications-text").first, tight=True)
    tick(page, "Frequency security", True)
    tick(page, "Voltage security", True)
    tick(page, "Dynamic simulation", True)
    type_into(page, "Output tag", SECURE_TAG)
    page.wait_for_timeout(500)
    sections = page.locator(".sheet").first.locator(":scope > .section")
    shot(page, "run-form-security", sections.nth(3))
    shot(page, "run-form-bus-pairs", sections.nth(1))

    button_starting(page, "Advanced").click()
    page.wait_for_timeout(1000)
    shot(page, "advanced-loads", dialog(page))
    button(dialog(page), "Cancel").click()
    page.wait_for_timeout(500)

    number = start_run(page)
    print("  run", number, wait_run(page, number))
    page.wait_for_timeout(1500)
    results = page.locator(".panel").filter(has=page.locator(".results-tabs")).first
    results_tab(page, "Frequency")
    # the tables with their titles; the long notes under them are in the manual's text
    blocks = visible_tab_body(results).locator(".table-block")
    shot(page, "results-frequency-limits", blocks.nth(0).locator(".eyebrow").first,
         blocks.nth(0).locator(".hint").first, blocks.nth(0).locator("table").first, tight=True)
    shot(page, "results-frequency-nadir", blocks.nth(1).locator(".eyebrow").first,
         blocks.nth(1).locator("table").first, tight=True)
    results_tab(page, "Voltage")
    shot(page, "results-voltage", visible_tab_body(results), tight=True)
    button(results, "Details").click()
    page.wait_for_timeout(1200)
    shot(page, "voltage-details", dialog(page))
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    results_tab(page, "Summary")

    type_into(page, "Shed weight β", SECURE_BETA)
    type_into(page, "Output tag", SECURE_BETA_TAG)
    number = start_run(page)
    print("  run", number, wait_run(page, number))
    page.wait_for_timeout(1000)
    for tag in (SECURE_TAG, SECURE_BETA_TAG):
        button(runs_row(page, tag), "Compare").click()
        page.wait_for_timeout(600)

    # the two runs side by side, before the batch adds its own: down to the load shedding, then the rows
    # of frequency and voltage
    page_tab(page, "Compare")
    page.wait_for_timeout(1500)
    panel = page.locator(".panel").filter(has_text="Side by side").first
    grid = page_rect(panel.locator(".compare-grid").first, tight=True)
    tabs = page_rect(panel.locator(".results-tabs").first, tight=True)

    def section_top(title):
        section = panel.locator(".compare-section").filter(has_text=re.compile(f"^{title}"))
        return page_rect(section.first)["y"] if section.count() else grid["y"] + grid["height"]

    flows_top, frequency_top, shed_top = section_top("Boundary flows"), section_top("Frequency"), section_top("Preemptive shed by")
    left, right = min(grid["x"], tabs["x"]) - 10, grid["x"] + grid["width"] + 10
    # from the run headers (the note above them is as wide as the page), and each part from its own first row
    shot_clip(page, "compare-side", {"x": left, "y": grid["y"] - 10, "width": right - left, "height": flows_top - grid["y"]})
    shot_clip(page, "compare-side-security", {"x": left, "y": frequency_top - 2, "width": right - left, "height": shed_top - frequency_top + 1})
    page_tab(page, "Run")


def presets_and_batch(page):
    """Save as (cancelled, so nothing is written), then a batch of three β and the queue it fills."""
    print("presets and batch")
    button(page, "Save as").click()
    page.wait_for_timeout(800)
    box = dialog(page)
    type_into(box, "Name", "savnw; island on top, secure")
    type_into(box, "Note", "Frequency and voltage security on.")
    page.wait_for_timeout(400)
    shot(page, "preset-save", box)
    button(box, "Cancel").click()
    page.wait_for_timeout(500)

    button(page, "Batch").click()
    page.wait_for_timeout(1500)
    box = dialog(page)
    type_into(box, "Shed weight β", BATCH_BETAS)
    type_into(box, "Tag starts with", BATCH_TAG)
    page.wait_for_timeout(800)
    shot(page, "batch-dialog", box)
    first = strip_run(page)[0] + 1
    box.get_by_role("button", name=re.compile(r"^\s*Add \d+ runs? to the queue\s*$")).click()
    page.wait_for_timeout(2500)
    button_starting(page, "Queue").click()
    page.wait_for_timeout(1000)
    shot(page, "queue-dialog", dialog(page))
    button(dialog(page), "Close").click()
    page.wait_for_timeout(500)
    for number in range(first, first + 3):
        print("  run", number, wait_run(page, number))


def compare_page(page):
    """The trade-off of the runs with security (the two runs and the batch) and their dynamic response."""
    print("compare")
    page_tab(page, "Compare")
    page.wait_for_timeout(1500)
    panel = page.locator(".panel").filter(has_text="Side by side").first
    panel.locator(".q-tab").filter(has_text="Trade-off").first.click()
    page.wait_for_timeout(3000)
    charts = panel.locator(".tradeoff-chart")
    shot(page, "compare-tradeoff-frequency", charts.nth(0), tight=True)
    shot(page, "compare-tradeoff-voltage", charts.nth(1), tight=True)
    bus = panel.locator("input[placeholder='bus number']").first
    bus.fill(str(NETWORK_BUS))
    bus.press("Tab")
    page.wait_for_timeout(1500)
    wait_covers(page)
    page.wait_for_timeout(2500)
    shot(page, "compare-dynamic", panel.locator(".curves-section").first, tight=True)


def network_page(page):
    """The network of savnw with the shed of the first study, and zone SECOND selected."""
    print("network")
    page_tab(page, "Network")
    wait_covers(page, 300)
    page.wait_for_timeout(2000)
    panel = page.locator(".network-panel").first
    choose(page, panel, "Values of", "run 1 ")
    page.wait_for_timeout(1500)
    choose(page, panel, "Buses", "Load shed")
    choose(page, panel, "Lines", "Flow P")
    side = panel.locator(".network-selection").first
    pick(page, side.locator("label.q-select").first, "SECOND")
    page.wait_for_timeout(1500)
    shot(page, "network", panel)
    shot(page, "network-side", panel.locator(".network-side").first, tight=True)


def history_page(page):
    """The runs of this manual in History, one of them selected, and Load into Run."""
    print("history")
    page_tab(page, "History")
    page.wait_for_timeout(2000)
    panel = page.locator(".panel").filter(has_text="Runs in results/psse").first
    filter_box = panel.locator("input[placeholder='folder or tag']").first
    filter_box.fill(HISTORY_FILTER)
    filter_box.press("Enter")
    page.wait_for_timeout(1500)
    panel.locator("tbody tr").filter(has=page.get_by_text(SECURE_TAG, exact=True)).first.click()
    page.wait_for_timeout(1500)
    shot(page, "history", panel)
    shot(page, "history-details", panel.locator(".history-side").first)
    button(panel, "Load into Run").click()
    page.wait_for_timeout(3000)


def stop_and_quit(page):
    """Stop a run, Restart Julia, and Quit (which stops this GUI)."""
    print("stop, restart, quit")
    page_tab(page, "Run")
    type_into(page, "Output tag", STOP_TAG)
    number = start_run(page)
    wait_until(lambda: strip_run(page)[0] == number and "Solve" in page.locator(".strip").first.inner_text(), 120, "the run to start")
    page.wait_for_timeout(2000)
    button(page, "Stop").click()
    print("  run", number, wait_run(page, number, 120))
    page.wait_for_timeout(1000)
    shot(page, "status-strip-stopped", page.locator(".strip").first, width=STRIP_WIDTH, hide_strip=False)
    wait_julia_ready(page)
    button(page.locator("header").first, "Restart Julia").click()
    page.wait_for_timeout(1500)
    shot(page, "julia-restarting", page.locator("header .header-end").first, pad=4, hide_strip=False)
    wait_julia_ready(page)
    button(page.locator("header").first, "Quit").click()
    page.wait_for_timeout(800)
    shot(page, "quit-dialog", dialog(page))
    button(dialog(page), "Quit").click()
    page.wait_for_selector(".quit-note", timeout=30000)
    page.wait_for_timeout(5000)     # the app stops Julia while the page stays open
    print("  the page says:", page.locator(".quit-note").first.inner_text().splitlines()[0])


STEPS = [first_study, security_runs, presets_and_batch, compare_page, network_page, history_page, stop_and_quit]


def main():
    parser = argparse.ArgumentParser(description="Take the screenshots of the GUI's user manual.")
    parser.add_argument("--port", type=int, default=8090, help="port of the GUI started for this (default 8090)")
    parser.add_argument("--only", default="", help="comma-separated step names to run, for a retry (default: all)")
    arguments = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    steps = [step for step in STEPS if not arguments.only or step.__name__ in arguments.only.split(",")]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=SCALE)
        page.goto(f"http://localhost:{arguments.port}")
        page.wait_for_selector(".sheet")
        for step in steps:
            step(page)
        browser.close()


if __name__ == "__main__":
    main()
