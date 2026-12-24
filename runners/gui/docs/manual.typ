// User manual of the Islanding GUI (runners/gui). Compile with:  typst compile manual.typ
// The screenshots in img/ are taken by runners/gui/dev/take_manual_screenshots.py.

// ==================== Look ====================
// colours of runners/gui/theme.css: one accent (blue) with its soft tints, neutral greys
#let accent = rgb("#2563eb")
#let accent-ink = rgb("#2350bd")
#let accent-soft = rgb("#edf3fe")
#let accent-line = rgb("#cddbf8")
#let math-tint = rgb("#f6f9ff")
#let ink = rgb("#1b212c")
#let ink2 = rgb("#505a69")
#let ink3 = rgb("#808998")
#let hair = rgb("#e4e7ec")
#let well = rgb("#f8f9fb")

#set document(title: "Islanding GUI: User manual")
#set page(
  paper: "a4",
  margin: (x: 18mm, top: 24mm, bottom: 22mm),
  header: context {
    let page-number = here().page()
    if page-number > 2 {
      // the chapter the page starts in, or the one that starts at its top
      let chapters = query(heading.where(level: 1))
      let starting = chapters.filter(h => h.location().page() == page-number)
      let before = chapters.filter(h => h.location().page() < page-number)
      let at-top = starting.len() > 0 and starting.first().location().position().y < 45mm
      let title = if at-top or before.len() == 0 {
        if starting.len() > 0 { starting.first().body } else { [] }
      } else { before.last().body }
      set text(size: 8.5pt, fill: ink3)
      grid(columns: (1fr, auto), [Islanding GUI #h(4pt)·#h(4pt) User manual], title)
      v(-5pt)
      line(length: 100%, stroke: 0.5pt + hair)
    }
  },
  footer: context {
    if here().page() > 2 {
      set text(size: 8.5pt, fill: ink3)
      align(right, counter(page).display())
    }
  },
)
#set text(font: "Segoe UI", size: 10pt, fill: ink, lang: "en")
#set par(leading: 0.62em, spacing: 0.95em, justify: true)
#show math.equation: set text(font: "Cambria Math")
#show raw: set text(font: "Consolas", size: 9pt)
#show raw.where(block: true): it => block(fill: well, stroke: 0.5pt + hair, radius: 3pt, inset: (x: 10pt, y: 8pt), width: 100%, it)
#show link: set text(fill: accent-ink)
#show ref: set text(fill: accent-ink)
#show cite: set text(fill: accent-ink)
#set list(marker: text(fill: accent)[•], indent: 4pt)
#set enum(indent: 2pt, numbering: n => text(fill: accent-ink, weight: "semibold")[#n.])

#set heading(numbering: "1.1")
#show heading.where(level: 1): it => {
  set text(size: 20pt, weight: "semibold", fill: accent-ink)
  block(above: 30pt, below: 16pt, sticky: true)[
    #if it.numbering != none { text(fill: accent)[#counter(heading).display()] ; h(8pt) }
    #it.body
  ]
}
#show heading.where(level: 2): it => {
  set text(size: 13pt, weight: "semibold", fill: accent-ink)
  block(above: 18pt, below: 9pt, sticky: true, it)
}
#show heading.where(level: 3): it => {
  set text(size: 10.5pt, weight: "semibold", fill: ink)
  block(above: 14pt, below: 7pt, sticky: true, it)
}

#set table(
  stroke: (x, y) => (bottom: if y == 0 { 0.7pt + accent-line } else { 0.4pt + hair }),
  fill: (x, y) => if y == 0 { accent-soft } else if calc.even(y) { well } else { none },
  inset: (x: 6pt, y: 5pt),
  align: left + top,
)
#show table.cell.where(y: 0): set text(weight: "semibold", fill: accent-ink, size: 9pt)
#show table: set text(size: 9pt)
#show table: set par(leading: 0.5em, justify: false)

#set figure(gap: 8pt)
#show figure: set block(breakable: false, above: 14pt, below: 14pt)
#show figure.caption: it => {
  set text(size: 8.5pt, fill: ink2)
  set par(leading: 0.5em, justify: false)
  [#text(fill: accent-ink, weight: "semibold")[#it.supplement #context it.counter.display(it.numbering).] #it.body]
}
#set math.equation(numbering: "(1)", supplement: [equation])

// ==================== Building blocks ====================
// a screenshot at one scale for all (the GUI's text keeps one size), narrower than the
// text when the crop is small; `css` is the crop's width in CSS pixels (13 px text prints at about 6.3 pt)
#let px = 0.17mm
#let frame(body) = box(stroke: 0.6pt + hair, radius: 2pt, clip: true, body)
#let shot(name, css, caption, max: 174mm, scale: px) = figure(
  frame(image("img/" + name + ".png", width: calc.min(css * scale, max))),
  caption: caption,
)
// a table kept on one page
#let keep(body) = block(breakable: false, above: 12pt, below: 12pt, body)
#let mathbox(body) = block(fill: math-tint, stroke: 0.5pt + accent-line, radius: 4pt,
  inset: (x: 14pt, y: 10pt), width: 100%, breakable: false, above: 12pt, below: 12pt, body)
#let tip(body) = block(fill: accent-soft, stroke: (left: 2.5pt + accent), inset: (x: 11pt, y: 8pt),
  width: 100%, above: 12pt, below: 12pt, [#text(weight: "semibold", fill: accent-ink)[Tip.] #body])
#let note(body) = block(fill: well, stroke: (left: 2.5pt + ink3), inset: (x: 11pt, y: 8pt),
  width: 100%, above: 12pt, below: 12pt, [#text(weight: "semibold", fill: ink2)[Note.] #body])
// the amber of theme.css, which the GUI keeps for states that need the user's attention
#let warning(body) = block(fill: rgb("#fff8e8"), stroke: (left: 2.5pt + rgb("#d48a06")), inset: (x: 11pt, y: 8pt),
  width: 100%, above: 12pt, below: 12pt, [#text(weight: "semibold", fill: rgb("#875a00"))[Warning.] #body])
// a section title of the GUI, which the page shows in small capitals
#let cap(name) = text(weight: "semibold", size: 0.82em, tracking: 0.04em, upper(name))
#let marker(n) = box(circle(radius: 5.6pt, fill: accent, stroke: 1pt + white)[
  #set align(center + horizon)
  #text(fill: white, size: 7pt, weight: "bold")[#n]
])

// ==================== Cover ====================
#page(header: none, footer: none, margin: (x: 22mm, top: 30mm, bottom: 24mm))[
  #box(width: 16mm, height: 16mm, radius: 4mm, fill: accent)[
    #set align(center + horizon)
    #circle(radius: 4.2mm, stroke: 1.6mm + white)
  ]
  #v(16mm)
  #text(size: 34pt, weight: "semibold", fill: ink)[Islanding GUI]
  #v(2mm)
  #text(size: 17pt, fill: accent-ink)[User manual]
  #v(8mm)
  #block(width: 128mm)[
    #set text(size: 11pt, fill: ink2)
    #set par(leading: 0.7em)
    Prepare an island for a planned separation at a fixed boundary, simulate the opening of the
    lines with ANDES, and read the results, from one page in your web browser.
  ]
  #v(1fr)
  #line(length: 100%, stroke: 0.6pt + accent-line)
  #v(3mm)
  #grid(columns: (1fr, auto), text(size: 9pt, fill: ink3)[],
    text(size: 9pt, fill: ink3)[November 2026])
]

// ==================== Contents ====================
#page(header: none)[
  #text(size: 20pt, weight: "semibold", fill: accent-ink)[Contents]
  #v(10pt)
  #show outline.entry.where(level: 1): it => {
    set text(weight: "semibold")
    block(above: 11pt, it)
  }
  #outline(title: none, depth: 2, indent: 1.4em)
]
#counter(page).update(1)

// ==================== 1 ====================
= What the GUI is for <ch-what>

The Islanding GUI is a page in your web browser for studies of intentional islanding at a fixed
boundary. You choose the lines to open, which form the boundary of the island. An optimizer then
prepares the operating point before the lines open. It changes the dispatch of the generators and,
where that is not enough, sheds some load in advance, so that the island can survive the
separation. ANDES then simulates the opening of the lines, with the under-frequency load shedding
(UFLS) relays and the generator protection of the case. The GUI shows the results as tables and
charts, keeps every run in a folder of its own, and puts runs side by side.

Behind the page, one Julia process solves the optimization with the solver Ipopt
@wachter2006ipopt, and a Python script runs ANDES. Julia stays open between runs, so only the first
run after Julia starts waits for Julia to compile. Everything runs on your own computer. The page
is served at #link("http://localhost:8080")[`http://localhost:8080`] and nothing leaves the machine.

This manual uses the small test case savnw throughout, with ANDES as the simulator. Every
screenshot comes from a real run of that case on the GUI as it is described here.

// ==================== 2 ====================
= Setting up <ch-setup>

The GUI runs on Windows. You need Git to download the project, Julia for the optimization, and
Python for the page and for ANDES. This chapter installs them, downloads the project, adds the
study cases, and prepares Julia and ANDES. Apart from the study cases, nothing needs editing.

== What you need

@tab-versions lists the versions this manual was made with. Use the same versions where you can.
ANDES and NiceGUI matter most. The project corrects a fault of ANDES 2.0 in its hydro governor
model and builds its two relay models for that version, and the page is built on NiceGUI 4.0.

#figure(
  table(
    columns: (auto, auto, 1fr),
    table.header([Program], [Version tested], [What it does here]),
    [Windows], [11], [The GUI and its launcher are made for Windows.],
    [Git], [2.48], [Downloads the project.],
    [Julia], [1.11.3], [Runs the optimization. The GUI starts it by the name `julia`.],
    [Ipopt (Julia package)], [1.7.4, 1.16.0], [Solves the optimization.],
    [Python], [3.14.2], [Runs the page and ANDES. Julia starts it by the name `python`.],
    [NiceGUI], [4.0.0], [Draws the page in the browser.],
    [ANDES], [2.0.0], [Simulates the opening of the lines.],
    [pandas, plotly, xlsxwriter, openpyxl], [3.0.1, 6.5.2, 3.2.9, 3.1.5], [Read the results and write the reports.],
  ),
  caption: [The versions used for this manual.],
) <tab-versions>

== Install Git, Julia and Python <sec-install>

Open a terminal. Windows Terminal with PowerShell, the default of Windows 11, works for every
command in this chapter. Install Git and Juliaup, the installer of Julia versions, with winget.

```
winget install --id Git.Git -e
winget install --id Julialang.Juliaup -e
```

Close the terminal and open a new one, so that it finds the new programs. Then install Julia 1.11
and make it the version that the name `julia` starts.

```
juliaup add 1.11
juliaup default 1.11
```

Install Python 3.14 with the installer from #link("https://www.python.org/downloads/windows/")[python.org].
On its first page, tick *Add python.exe to PATH*. Open a new terminal again and check that each
program starts by its name.

```
git --version
julia --version
python --version
```

The GUI starts Julia by the name `julia`, and Julia starts the simulation by the name `python`, so
both names must work in a new terminal. If you
have more than one Python, the name `python` must start Python 3.14.

== Get the project

The project is the `islanding` branch of a fork of PowerModels.jl on GitHub. The default branch,
`master`, is the original PowerModels.jl and has no GUI, so name the branch when you download.
Choose the folder that will hold the project, for example your Documents folder. In File Explorer,
right-click that folder and choose *Open in Terminal*. Then download the project and enter its
folder.

```
git clone -b islanding https://github.com/themrn/PowerModels.jl.git
cd PowerModels.jl
```

This makes the folder `PowerModels.jl`, the root of the repository, which holds `Project.toml`,
`src` and `runners`. To get a later version of the project, run `git pull` in it and then repeat
the Julia step below.

#note[Run every command from here on in a terminal opened in the root. The commands name their
files from it, and `--project=.` tells Julia to use the packages of the current folder. To open
such a terminal later, right-click `PowerModels.jl` in File Explorer and choose *Open in Terminal*.]

== Add the study cases <sec-cases>

The study cases are not on GitHub. Ask the owner of the project for a copy of the folder `cases`
and put it in the root, next to `runners`. Each case is a folder `cases/psse/<name>` with a `.raw`
file and, for the dynamic simulation, a `.dyr` file, for example `cases/psse/savnw/savnw.raw` and
`savnw.dyr`. The savnw case of this manual is not the PSS®E example as shipped. Its `.dyr` file
also holds the UFLS relays and the frequency protection of the generators, so use the project's
copy to see the results of this manual.

The presets of @sec-presets are not on GitHub either. Copy the folder `runners/gui/presets` with
the cases, or enter the settings of @sec-presets by hand.

== Install the Julia packages <sec-julia>

Start Julia with the packages of the project.

```
julia --project=.
```

At the `julia>` prompt, type `]`. The prompt changes to `(PowerModels) pkg>`. Install the packages
the project lists, and then the solver Ipopt, which the project uses but does not list.

```
instantiate
add Ipopt
```

Press Backspace to return to `julia>` and type `exit()` to leave. The first time, this downloads
and compiles for several minutes. `add Ipopt` writes
Ipopt into `Project.toml` in your copy, so Git shows that file as changed. Keep the change.

== Install the Python packages

Install the page library, ANDES at its tested version, and the packages of the reports.
`python -m pip` installs them into the Python that the name `python` starts, which is the one the
GUI and Julia use.

```
python -m pip install nicegui==4.0.0 andes==2.0.0 pandas plotly xlsxwriter openpyxl
```

== Prepare ANDES <sec-andes>

ANDES generates the code of its models once after it is installed. Let it do so, and then generate
the code of the project's two relay models, the UFLS relays and the frequency protection of the
generators. The first step leaves those two out, so the second one is needed. Repeat both steps
after every installation or upgrade of ANDES.

```
python -m andes prepare
python runners/andes_scripts/prepare_models.py
```

The form also offers PSS®E as the simulator. It needs a PSS®E licence, so this manual uses ANDES
only.

== Starting the GUI <sec-start>

Start the GUI with one of these two ways.

+ In a terminal opened in the root, run `python runners/gui/app.py`.
+ In the file explorer, double-click `runners/gui/start_gui.bat`. A window titled Islanding GUI
  opens. Keep it open while you use the GUI.

The page opens in your browser at `http://localhost:8080`. Two options change that. Add them after
`app.py` or after `start_gui.bat`.

#keep(table(
  columns: (auto, 1fr),
  [Option], [What it does],
  [`--port N`], [Serves the page on port N instead of 8080, for example to run a second GUI.],
  [`--no-browser`], [Starts the GUI without opening the page. Open the address yourself.],
))

If the port is already in use, the GUI is most likely running already, and the command only opens
its page.

At the top right, the Julia state first reads *Julia starting* and then *Julia ready*. The first
time, and after an update of the project, *Julia starting* can stay for a minute or more while Julia
compiles. The form reads the list of cases from Julia and fills itself. The first run after Julia starts is slower,
because Julia compiles as it goes. On a slower computer it can take a few minutes. The status strip says so while it
happens (@sec-strip).

== Quitting

#grid(
  columns: (1fr, auto), column-gutter: 14pt,
  [
Click *Quit* at the top right. A dialog asks you to confirm (@fig-quit) and says what stops with the
GUI, for example a run in progress or runs that wait in the queue. Click *Quit* in the dialog. Every
open page then reads "The Islanding GUI has stopped." and Julia stops with the app. Closing the
browser tab alone does not stop the GUI, and you can return to it at the same address. Closing the
window of `start_gui.bat`, or pressing Ctrl+C in it, also stops the GUI.
  ],
  [#shot("quit-dialog", 520, [The dialog of *Quit*.], max: 72mm) <fig-quit>],
)

// ==================== 3 ====================
= A tour of the window <ch-tour>

The window has one bar on top and four pages under it. @fig-tour shows the *Run* page after a
first run. The numbered parts are explained in the table under it.

#let tour-w = 174mm
#let tour-h = tour-w * 900 / 1440
#let tour-markers = (
  (1, 0.298, 0.024), (2, 0.782, 0.024), (3, 0.866, 0.024), (4, 0.946, 0.024),
  (5, 0.016, 0.090), (6, 0.286, 0.090), (7, 0.645, 0.090), (8, 0.972, 0.090),
  (9, 0.380, 0.330), (10, 0.392, 0.505), (11, 0.790, 0.944),
)
#figure(
  box(width: tour-w, height: tour-h, {
    frame(image("img/window-tour.png", width: tour-w))
    for (n, x, y) in tour-markers {
      place(top + left, dx: x * tour-w - 5.6pt, dy: y * tour-h - 5.6pt, marker(n))
    }
  }),
  caption: [The *Run* page after the first study of @ch-first.],
) <fig-tour>

#keep(table(
  columns: (auto, auto, 1fr),
  [No.], [Part], [What it does],
  [1], [Page tabs], [*Run* sets and starts runs and shows their results. *Network* draws the case as a graph. *Compare* puts runs side by side. *History* lists every run in the results folder.],
  [2], [Julia state], [Says what Julia does, for example *Julia ready*, *Julia busy · reading a case* or *Julia running · run 3*. A click shows what Julia printed outside the runs.],
  [3], [*Restart Julia*], [Stops Julia and starts a fresh one (@sec-stop).],
  [4], [*Quit*], [Stops the GUI and Julia.],
  [5], [*Settings*], [Folds and unfolds the settings sheet. Folded, the toolbar shows the settings on one line.],
  [6], [*Preset*], [Saved settings, with *Save as* and *Delete* beside them (@sec-presets).],
  [7], [*Advanced*, *Batch*, *Queue*], [Network modifications, a batch of runs, and the runs that wait (@sec-advanced to @sec-batch).],
  [8], [*Stop*, *Run*], [*Run* starts a run with the settings of the form. *Stop* stops the run in progress.],
  [9], [Settings sheet], [Four sections, #cap[Case and model], #cap[Boundary], #cap[Load shedding penalties] and #cap[Security and simulation] (@ch-run).],
  [10], [Results panel], [The results of one run in tabs (@ch-results). It is hidden until a run has results.],
  [11], [Status strip], [Fixed to the bottom of the window. Shows where the run is.],
))

The browser tab's title also follows the latest run, for example "✓ Run 3 finished", so you can
see a run end from another window.

== The status strip <sec-strip>

The strip shows the run in progress, or the latest run when none is in progress (@fig-strip). The
first line has the run's number, its state (*running*, *finished*, *failed* or *stopped*) and the
stages of a run in their order. *Load case*, *Prepare*, *Frequency limits*, *Solve*, *Reports*,
*Excel report*, *Export*, *Dynamic simulation* and *Summary*. A tick marks a stage that is done, a
blue ring with a clock the stage in progress, and a struck-out name a stage that this run skips
because of its settings. Hover over a stage to see how long it took.

The second line says what the run does now, for example Ipopt's iteration during *Solve*, or the
error of a run that failed. On the right are the time of the whole run, the number of warning lines
in the log when there are any (click it to read them), and *Full log*, which shows everything the
run printed.

#shot("status-strip-running", 1180, [The status strip during the first run after Julia started, which compiles as it goes. The left part of the strip is shown.]) <fig-strip>

// ==================== 4 ====================
= A first study <ch-first>

This chapter opens the boundary of zone SECOND of savnw, lets the optimizer prepare the island,
simulates the opening and reads the results. Zone SECOND has 7 buses, two generators and 1500 MW of
load. Start with the GUI open on the *Run* page.

== Set the run

+ In *Case*, choose *savnw*. The hint under it reads "4 zones, 3 areas, 8 loads, 6 generators".
+ Leave *Objective* at `flow_shed`, *OPF model* at *AC*, *Flow penalty* at `squared`, and *Flow
  weight λ* and *Shed weight β* at 500.
+ Under #cap[Boundary], click *Zone* in *Select by*, and choose *SECOND (7 buses, 1500 MW)* in
  *Zone*. The hint now says that the lines leaving the zone open and that results are grouped by
  zone.
+ Under #cap[Load shedding penalties], click *Add row*. Choose *Zone* in the first list, *SECOND* in
  the second list, and type 2 under *× β*. Leave *All other loads* at 20. Shedding load inside zone
  SECOND now costs ten times less than shedding it anywhere else.
+ Under #cap[Security and simulation], leave *Frequency security* and *Voltage security*
  unticked, *Dynamic simulation* ticked, and *ANDES* chosen. Type `manual` in *Output tag*. The tag
  becomes part of the results folder's name.
+ Click *Run* at the top right.

#grid(
  columns: (auto, auto), column-gutter: 8pt, align: bottom,
  [#shot("run-form-model", 702, [#cap[Case and model] and #cap[Boundary] for the first study.], max: 115mm) <fig-form-model>],
  [#shot("run-form-penalties", 351, [The penalty row of zone SECOND.], max: 57mm) <fig-form-penalties>],
)

If something keeps the settings from running, *Run* does nothing and a red list under the toolbar
says what to fix, for example "choose the zone the boundary encloses".

== Follow the run

The status strip at the bottom of the window shows the stage in progress (@fig-strip). *Frequency
limits* is struck out, because frequency security is off. In this study the solve took 17 s, because
it was the first run, and ANDES took 11 s. The results panel opens as soon as the optimization is
solved. The parts that come from the simulation follow when it ends.

== Read the results

The *Summary* tab gives the main numbers (@fig-summary). The optimization ended `LOCALLY_SOLVED`.
It shed 99.08 MW of the 3200 MW of load, and the net flow leaving zone SECOND is 71.76 MW. No UFLS
relay acted in the simulation, so the *UFLS shed* is 0.00 MW.

#shot("results-summary-1", 707, [The *Summary* tab of the first study, left half.]) <fig-summary>

#grid(
  columns: (1fr, auto), column-gutter: 14pt,
  [
    The *Load shedding* tab says where the shed went (@fig-shed-first). All 99.08 MW come from bus
    203, inside zone SECOND, where the penalty row made shedding cheap. Bus 203 keeps two thirds of
    its 300 MW.

    The other loads of the case are not touched. Their penalty, *All other loads* at 20 × β, is ten
    times higher, and the generators outside zone SECOND can cover their own load.
  ],
  [#shot("results-load-shedding", 338, [The preemptive shed by zone and by bus.]) <fig-shed-first>],
)

The *Dynamics* tab draws the simulated frequency. Choose *zone SECOND* in *Where* to see only the
buses of the island (@fig-dyn-first). The lines open at t = 5 s. The island's frequency dips
briefly and then rises to a peak of 60.38 Hz near t = 8 s, below the generator trip at 60.5 Hz, and
it settles slightly above 60 Hz. @ch-results explains every tab.

#shot("results-dynamics", 890, [The *Dynamics* tab, bus frequencies of zone SECOND. The dashed lines are the relay thresholds of the case.]) <fig-dyn-first>

== The runs of the session

Under the results, #cap[Runs in this session] lists every run since the GUI started, newest first
(@fig-runs). Each row ends with five buttons (@fig-actions). *Report* opens the HTML report of the
simulation when one was written, *Folder* opens the results folder, *Log* shows the run's log,
*Load* puts the run's settings back into the form and its results into the panel, and *Compare*
adds the run to the *Compare* page.

#shot("runs-table", 848, [#cap[Runs in this session] after the first study.]) <fig-runs>
#shot("runs-actions", 272, [The buttons at the end of each row.]) <fig-actions>

The results of this study are in the folder `results/psse/savnw_flow_shed_manual`. The folder name
is the case, the objective and the output tag. @ch-files lists what is in it.

// ==================== 5 ====================
= The Run page in detail <ch-run>

== The settings

@tab-settings lists every setting of the form. The defaults are those of a fresh start. Afterwards
the form starts with the settings of the latest run of the session. A setting that the chosen
objective does not use is dimmed but stays editable, so it is kept for another objective.

#figure(
  table(
    columns: (auto, 1fr, auto, auto),
    table.header([Setting], [What it does], [Default], [Unit]),
    table.cell(colspan: 4, fill: white)[#cap[Case and model]],
    [*Case*], [A folder under `cases/psse` with a `.raw` file, and a `.dyr` file for the dynamics. The refresh button reads the list again.], [ACTIVSg500], [],
    [*Objective*], [`opf`, `flow`, `flow_shed` or `opf_shed` (@sec-objective).], [`flow_shed`], [],
    [*OPF model*], [*AC* or *DC* power flow. Voltage security needs *AC*.], [AC], [],
    [*Flow penalty*], [`squared`, `abs_sum` or `combined` (@tab-flow).], [`squared`], [],
    [*Flow weight λ*], [Weight of the flow penalty. Positive.], [500], [none],
    [*Shed weight β*], [Unit of the load shedding penalties. Positive.], [500], [none],
    table.cell(colspan: 4, fill: white)[#cap[Boundary]],
    [*Select by*], [*Zone*, *Area* or *Bus pairs*. Zone and area show only when the case has at least two of them.], [Zone], [],
    [*Zone*, *Area*], [The group whose boundary lines open. Results are grouped the same way.], [none], [],
    [*Bus pairs*], [Pairs like `154-3008, 154-153`, separated by commas, semicolons or new lines. Every line between the two buses opens.], [none], [],
    table.cell(colspan: 4, fill: white)[#cap[Load shedding penalties]],
    [*uniform*], [One penalty for every load, in *Every load*, instead of the rows.], [off, 20], [× β],
    [Rows], [*Add row*, then *Zone* (or *Area*), *All but zone*, or *Bus*, its name, and the penalty.], [none], [× β],
    [*All other loads*], [The penalty of every load that no row reaches.], [20], [× β],
    table.cell(colspan: 4, fill: white)[#cap[Security and simulation]],
    [*Frequency security*], [Limits on each island's import (@sec-frequency). Needs a `.dyr` file.], [off], [],
    [*RoCoF ≤*], [Largest initial rate of change of frequency.], [0.5], [Hz/s],
    [*Δf ≤*], [Largest deviation of the settling frequency from 60 Hz.], [0.3], [Hz],
    [*nadir ≥*], [Lowest nadir, below 60 Hz. 59.5 Hz is the first UFLS stage.], [59.5], [Hz],
    [*Voltage security*], [The voltage check and its rounds (@sec-voltage). *AC* only.], [off], [],
    [*threshold*], [A bus whose indicator is above it is critical. Between 0 and 1.], [0.4], [none],
    [*shed target*], [Where a shed brings the worst bus. Above 0, below the threshold.], [0.35], [none],
    [*Dynamic simulation*], [Simulates the opening of the lines. Off when the case has no `.dyr` file.], [on], [],
    [*Simulator*], [*ANDES*, or *PSS®E*, which needs a licence.], [ANDES], [],
    [*HTML file*], [ANDES also writes its Plotly report. The *Dynamics* tab does not need it.], [off], [],
    [*open when done*], [Opens that report in the browser when the run ends. Only with *HTML file*.], [on], [],
    [*Output tag*], [Added to the results folder's name. Cannot contain `\ / : * ? " < > |`.], [empty], [],
  ),
  caption: [The settings of the *Run* form.],
) <tab-settings>

#note[Two runs with the same case, objective and tag write into the same folder. Each run keeps its
own settings record, results and channel file there, but the `.raw` file and a few records of the
folder are those of the latest run. Give runs you want to keep apart a tag of their own.]

== Objective and penalties <sec-objective>

The objective `flow_shed` asks the optimizer for a small flow across the boundary and for little
shed load. Let $cal(L)_t$ be the boundary lines, $cal(D)$ the loads, and $Delta P_d$ the load shed
at load $d$ before the event, between zero and the load $P_d$. The reactive load is shed in the same
proportion.

#mathbox[
  $ min quad lambda thin Phi_"flow" (cal(L)_t) + sum_(d in cal(D)) c_d thin Delta P_d,
    quad c_d = m_d thin beta, quad 0 <= Delta P_d <= P_d $ <eq-objective>
]

Here λ is the *Flow weight λ*, β the *Shed weight β*, and $m_d$ the number you type for load $d$
under *× β*. The *Flow penalty* chooses $Phi_"flow"$ from the three forms of @tab-flow. Flows are in
per unit on the case's system base. With a zone or area boundary, each flow is measured at its end
inside the zone or area, and with bus pairs at the end the case file names first.

#figure(
  table(
    columns: (auto, auto, 1fr),
    [*Flow penalty*], [$Phi_"flow"$], [Meaning],
    [`squared`], [$sum (P_(i j)^2 + Q_(i j)^2)$], [Every line's flow counts, so flows in opposite directions cannot cancel.],
    [`abs_sum`], [$abs(sum P_(i j)) + abs(sum Q_(i j))$], [The net exchange, as an absolute value. Opposite flows cancel.],
    [`combined`], [$abs(sum P_(i j)) + sum Q_(i j)^2$], [The net active exchange and every line's reactive flow.],
  ),
  caption: [The three flow penalties over the boundary lines $(i,j) in cal(L)_t$. With the *DC* model the $Q$ terms are left out.],
) <tab-flow>

The other objectives use parts of @eq-objective. `flow` minimizes $Phi_"flow"$ alone and sheds no
load. `opf_shed` minimizes the generation cost of the case plus the shed term, and has no λ. `opf`
is the plain optimal power flow, with neither.

=== Why only λ/β moves the solution

Divide @eq-objective by β. It becomes $(lambda \/ beta) Phi_"flow" + sum m_d Delta P_d$. Dividing an
objective by a positive number does not move its minimum, so with `flow_shed` the solution depends
only on the ratio λ/β and on the multiples $m_d$ you type. Doubling both λ and β gives the same run,
while halving β makes every shed half as expensive against the flow. With `opf_shed` there is no λ,
and β prices the shed against the generation cost, so its own size matters.

=== Penalty rows

Each row of #cap[Load shedding penalties] gives a penalty, in multiples of β, to the loads it
reaches. A *Zone* row reaches the loads of that zone, an *All but zone* row the loads outside it,
and a *Bus* row the loads at one bus. A study is by zone or by area, never both, so the rows offer
the kind of group of the boundary. With bus pairs they offer zones when the case has more than one
zone, and areas otherwise.

Rows apply from the top down. Where two rows reach the same load, the lower row counts. The arrows
beside a row move it up and down, and the cross removes it. *All other loads* is the penalty of
every load that no row reaches. For example, the rows *All but zone* SECOND at 50 and then *Bus* 203
at 1 make every load outside SECOND expensive and bus 203 cheap, and *All other loads* then covers
the other buses of SECOND. Tick *uniform* to give every load the one penalty in *Every load* and
ignore the rows.

#tip[A penalty well below λ/β makes a load cheap to shed, and one far above it protects the load.
With the defaults, λ/β is 1 and *All other loads* is 20.]

== Frequency security <sec-frequency>

When the boundary opens, each island loses the power its boundary lines carried. That scheduled
import $Delta P = sum_((i,j) in cal(L)_t) P_(i j)$, counted positive into the island, is the
imbalance the island has to absorb. With *Frequency security* ticked, the GUI first computes three
limits on $abs(Delta P)$ for every island, in the stage *Frequency limits*, and the optimization
then keeps each island's import within the smallest of them. All three hold in both directions,
because an island that exports can trip on over-frequency.

#mathbox[
  $ "RoCoF" quad & abs(Delta P) <= 2 thin M_"sys" (d f \/ d t)_max \
    "settling frequency" quad & abs(Delta P) <= (D + sum_i K_(G,i)) thin Delta f_(s s,max) \
    "nadir" quad & abs(Delta P) <= Delta P_max^"nadir" $ <eq-frequency>
]

$M_"sys"$ is the island's inertia constant H, in seconds on the system base, read from the `.dyr`
file. $K_(G,i) = 1 \/ R_i$ is the gain of generator $i$'s governor, with $R_i$ its droop, and $D$
is the load damping, which is zero in this version. Frequencies are in per unit of 60 Hz. The form
asks for $(d f \/ d t)_max$ in *RoCoF ≤* (Hz/s) and for $Delta f_(s s,max)$ in *Δf ≤* (Hz). The GUI
divides both by 60 Hz, and the *Frequency* tab shows the limits in MW.

The nadir limit comes from a model of the island's frequency response with one frequency for the
whole island and each generator's own governor, the model of Anderson and Mirheydar
@anderson1990low. $Delta P_max^"nadir"$ is the largest import whose predicted nadir stays at or
above *nadir ≥*, 59.5 Hz by default, the first UFLS stage. A larger import always gives a deeper
dip, so the GUI finds that value by search @zhang2020modeling. For an island that exports, the same
limit keeps the peak as far above 60 Hz, at 60.5 Hz by default.

== Voltage security <sec-voltage>

Voltage security checks how close each load bus of each island comes to voltage collapse once the
lines open, with the indicator of Tuan et al. @tuan1994emergency. It goes from zero at no load to
one at the point of collapse.

#warning[Voltage security is the latest feature added to the GUI and has not been tested at scale.
Check its results with care.]

#mathbox[
  $ B_j = abs(1 - (sum_(i in cal(G)) C_(j i) thin underline(V)_i) / underline(V)_j),
    quad [C] = -[B_(L L)]^(-1) [B_(L G)] $ <eq-indicator>
]

$B_j$ is the indicator of load bus $j$, $cal(G)$ the generator buses that hold their voltage,
$[B_(L L)]$ and $[B_(L G)]$ the parts of the island's susceptance matrix between load buses and from
load buses to generator buses, and $underline(V)$ the predicted bus voltages of the island. A
generator at its reactive power limit no longer holds its voltage, so its bus counts as a load bus.
A bus is critical when $B_j$ is above $B^"thr"$, the *threshold* in the form (0.4 by default). The
threshold has to be set for each system. Published values go from 0.35 to 0.5
@tuan1994emergency @babaei2021transiently.

The optimizer and the indicator take turns, in rounds. In each round the optimizer solves the
problem of @eq-objective. The GUI then works out each island's state if the lines opened at that
operating point, with a power flow of the island alone, and computes $B_j$ at every load bus. If no
bus is above the threshold, the run is verified and the rounds stop. Otherwise the GUI sizes a shed
at the bus with the largest indicator that still has load, piece by piece. Each piece aims to bring
that bus to the *shed target* (0.35 by default), but ends where a generator reaches or leaves its
reactive limit. The GUI then solves the island again and goes on until no bus is above the
threshold. It hands the shed back to the optimizer as the least the next round must shed there, and
the next round starts. The optimizer
may meet it there, or find another way. There are at most 10 rounds. Only the objectives that shed
load can take a shed back. With `opf` and `flow` the islands are only checked.

== Network modifications <sec-advanced>

*Advanced* opens the changes made to the network at the start of a run, before the boundary and
the penalties (@fig-advanced). They are in three tabs and are applied in this order.

#keep(table(
  columns: (auto, 1fr),
  [Tab], [What a row does],
  [*Load scaling*], [Multiplies the P and Q of every load of a zone or an area, or at a list of buses, by a *Factor*. A factor of 0.7 leaves 70 % of the load.],
  [*Loads*], [Sets the *P (MW)* and *Q (Mvar)* of one load. An empty field keeps the case's value, shown in grey.],
  [*Generators*], [Sets *Pmin (MW)* and *Pmax (MW)* of every generator of a zone, an area or a list of buses. An empty field keeps the case's value.],
))

Click *Apply* to keep the rows, *Cancel* to leave them as they were, or *Clear all* to remove every
row. The button then reads *Advanced (1)* with the number of rows, and the line
#cap[Network modifications] under the toolbar lists them. *Reset* on that line removes them all.
Choosing another case removes them too, because they name the loads and groups of the old case.

#shot("advanced-loads", 760, [The *Loads* tab of *Advanced* for the preset "savnw; island on top", which raises load 6 at bus 3005 to 400 MW.]) <fig-advanced>

== Presets <sec-presets>

A preset is a named set of settings with a short note. Choose one in *Preset* to fill the form
(@fig-presets). The note shows in the toolbar. While the form differs from the chosen preset,
"changed" shows beside it, and *Reload* puts the preset's settings back. *Save as* keeps the form's
settings under a name and a note (@fig-preset-save). *Delete* removes the chosen preset after a
question. Runs made with it keep their own settings. Presets are files in `runners/gui/presets`,
one per preset, so you can copy them to another computer.

#shot("presets", 909, [The preset "savnw; island on top" in the toolbar, with its note and its network modification.]) <fig-presets>
#shot("preset-save", 520, [*Save as* asks for a name and a note.]) <fig-preset-save>

The runs of the next sections use this preset with *Frequency security* and *Voltage security*
ticked and the output tag `manual_secure` (@fig-bus-pairs, @fig-security). The preset opens the lines around bus
3005 and between buses 3001 and 3002, so its boundary is a list of bus pairs. Without the preset
file, enter its settings by hand. Choose the case savnw, `flow_shed`, *AC* and `squared`, with λ
and β both 500. Set *Select by* to *Bus pairs* with the pairs `3001-3002`, `3005-3004`, `3005-3006`,
`3005-3008` and `3005-3007`, leave the penalty rows empty with *All other loads* at 20, and on the *Loads* tab of
*Advanced* set load 6 at bus 3005 to 400 MW.

#grid(
  columns: (auto, auto), column-gutter: 8pt, align: bottom,
  [#shot("run-form-bus-pairs", 351, [The boundary of the preset as bus pairs.], max: 62mm) <fig-bus-pairs>],
  [#shot("run-form-security", 351, [Both securities ticked, with their requirements.], max: 62mm) <fig-security>],
)

== The queue

Julia does one run at a time. While a run is in progress, *Run* reads *Add to queue* and puts the
form's settings in the queue, and *Queue* shows how many runs wait, for example *Queue (2)*. Click
*Queue* to see them (@fig-queue). The arrows move a run up or down, and the cross cancels it.
*Pause* holds the queue after the run in progress, *Resume* lets it go on, and *Clear queue* cancels
every run that waits. *Stop*, *Restart Julia* and a crash of Julia pause the queue, and the button
turns amber. A run that fails does not pause it.

#shot("queue-dialog", 980, [The queue with two runs of a batch waiting behind run 4.]) <fig-queue>

== Batch runs <sec-batch>

*Batch* opens the form's settings with a list of values for each setting that a sweep can vary
(@fig-batch). Tick several objectives, OPF models or flow penalties, and type lists of numbers for
λ, β and the penalties, like `1, 2.5, 4`, or ranges like `1:0.5:3` (first, step, last). With a zone
or area boundary the dialog also offers each target zone or area. Every combination is one run with
a tag of its own, which the list #cap[Runs] on the right shows before you add them. *paired* takes
the lists of the penalty rows together by position instead of in every combination. *Tag starts
with* sets the first part of every tag, and *add it to the Compare page* puts each run on the
*Compare* page when it finishes. Click *Add 3 runs to the queue* (the number follows the list).

#shot("batch-dialog", 1100, [A batch of three values of β, 50, 100 and 250, on the secure settings of @sec-presets.]) <fig-batch>

== Stop and Restart Julia <sec-stop>

*Stop* stops the run in progress. It ends Julia and the simulation and starts a fresh Julia, so the
next run compiles again, and it pauses the queue. The strip then shows the run *stopped*
(@fig-stopped). *Restart Julia* does the same without a run, for example when Julia does not
answer. The Julia state reads *Julia starting* until the fresh Julia is ready (@fig-restart).

#shot("status-strip-stopped", 1180, [A run stopped during *Excel report*. The left part of the strip is shown.]) <fig-stopped>
#shot("julia-restarting", 308, [The top right corner while Julia restarts.]) <fig-restart>

// ==================== 6 ====================
= Reading results <ch-results>

The results panel shows one run at a time. *Results of* lists the runs of the session and the runs
loaded from *History*. A new run takes the panel when it starts. *Clear* empties the panel. A tab
whose part the run does not have is left out. For example, *Frequency* shows only with frequency
security, and *Dynamics* only with the simulation.

== Summary

The *Summary* tab has four parts (@fig-summary, @fig-summary-2). #cap[Solution] gives the solver's
status, green for `LOCALLY_SOLVED` or `OPTIMAL` and red otherwise, the objective value and the
times. #cap[Load and boundary] gives the total load, the preemptive *Load shed*, the *UFLS shed* of
the simulation, and the net and absolute flows across the boundary. #cap[Security] says for each
island whether its import is within its limit, and whether the voltage was verified.
#cap[Output] names the results folder, with *Open report* and *Open folder*.

#shot("results-summary-2", 601, [#cap[Security] and #cap[Output] of the first study, where both checks were off.]) <fig-summary-2>

== Generation

Active and reactive generation by zone or area, against the limits, and the share of each limit in
use (@fig-generation). In the first study the generators of zone SECOND run at 98 % of their
maximum.

#shot("results-generation", 630, [The *Generation* tab of the first study.]) <fig-generation>

== Load shedding

The left side, "Before the event: optimization", is the preemptive shed by zone and by bus
(@fig-shed-first). Untick *only buses with shed* to list every load bus. The right side, "After the
event: UFLS relays", is the shed of the UFLS relays in the simulation, by zone and by bus, with the
number of relay stages that acted. When no relay acted it says so in one sentence, as in
@fig-ufls. The UFLS shed is in MW at 1 pu voltage, as the relays give it.

#shot("results-ufls", 351, [The right side of *Load shedding* when no relay acted.]) <fig-ufls>

== Boundary flows

Every boundary line with its P and Q, and above them the net flow and the sum of absolute flows
(@fig-flows). With a zone or area boundary each line is measured at its end inside the zone or area,
in the column *From*, and is positive leaving it. In the first study zone SECOND exports 71.76 MW
in all, although its lines carry 664.94 MW in both directions.

#shot("results-boundary-flows", 479, [The *Boundary flows* tab of the first study.]) <fig-flows>

#page(flipped: true)[
== Frequency

The tab has two tables. #cap[Limits on the import] gives for each island its size, its inertia H,
its governor gain K and load damping D on the system base, the three limits of @eq-frequency in MW,
the one that binds, and the scheduled import with the verdict (@fig-freq-limits). The import is
positive into the island, the opposite sign of the boundary flows. In the run `manual_secure`,
island 2 (4 buses around bus 3005) imports exactly its RoCoF limit of 50 MW, and island 1 exports
51.62 MW, well within its 228.58 MW.

#shot("results-frequency-limits", 1301, [#cap[Limits on the import] of the run `manual_secure`. The limit that binds is RoCoF for both islands.], max: 261mm, scale: 0.2mm) <fig-freq-limits>

The second table gives each island's frequency once the lines open (@fig-freq-nadir). For an island
that imports it is the nadir, for one that exports the peak. *Predicted* comes from the frequency
response model of @sec-frequency at the scheduled import. *Simulated* is the lowest, or highest,
frequency of the island's buses in the ANDES simulation, with the bus and the time. The simulation
also has local swings, the UFLS relays and the generator trips, so the two differ. Here island 2 is
predicted to dip to 59.646 Hz and the simulation gives 59.700 Hz at bus 3005.

#shot("results-frequency-nadir", 600, [The frequency of each island once the lines open, predicted and simulated.], scale: 0.2mm) <fig-freq-nadir>
]

== Voltage

The tab gives the outcome of the voltage check of @sec-voltage, the number of rounds, the worst
indicator of the last round, and the threshold and shed target of the run (@fig-voltage). *Details*
opens one block per round (@fig-voltage-details). Each block lists the islands with their slack bus
and worst indicator, the largest indicators with the bus voltage and load, the sheds that were
sized, and the generators at a reactive limit. An island without a generator to hold its voltage
loses its supply when the lines open, so it is counted as dead buses and not checked. An island
whose power flow does not solve gets a red line, and the round is not verified.

In the run `manual_secure`, round 1 found bus 3007 at 0.548, above the threshold, with the
generator at bus 3018 at its upper reactive limit. It sized a shed of 165.89 MW of the 200 MW at
bus 3007. In round 2 the optimizer met that shed, the worst indicator was 0.374, and the run was
verified.

#shot("results-voltage", 650, [The *Voltage* tab of the run `manual_secure`.]) <fig-voltage>
#shot("voltage-details", 1100, [*Details* of the voltage check, round 1 and the start of round 2.]) <fig-voltage-details>

== Dynamics

The *Dynamics* tab draws the curves of the simulation from its channel file (@fig-dyn-first). Choose
the quantity in *Quantity*, *Bus frequency*, *Bus voltage*, *Generator P*, *Generator Q*, *Load P* or
*Load Q*. With a zone or area boundary, *Where* shows *All buses*, the target or its outside. Type
bus numbers in *Buses* to draw only those. Otherwise the chart draws the buses of the side that move
most, and for voltage only those that leave 0.9 to 1.1 pu. Tick *all buses* to draw every bus of
the side. Drag across the chart to zoom the time, up or down to zoom the values,
or a box for both. A double-click shows the whole chart. The curve nearest the cursor is named
above the chart.

#grid(
  columns: (1fr, auto), column-gutter: 14pt,
  [
    Beside the chart, the statistics give the nadir and peak of the side with their bus and time,
    how many buses crossed the relay thresholds, and the buses furthest from 60 Hz
    (@fig-dyn-stats). For voltage they give the buses furthest outside 0.9 to 1.1 pu. A row under
    the mouse shows its bus's curve alone.

    In the first study the buses of zone SECOND peak at 60.377 Hz about 3 s after the lines open,
    and none of them crosses a relay threshold.
  ],
  [#shot("results-dynamics-stats", 497, [The statistics beside the frequency chart of the first study.]) <fig-dyn-stats>],
)

== Files

The *Files* tab lists the results folder and each file of the run, with *Open* for each one
(@fig-files). @ch-files says what each file holds.

#shot("results-files", 722, [The *Files* tab of the first study.]) <fig-files>

== The log

*Full log* on the status strip, or *Log* in the runs table, shows everything the run printed, from
Julia, Ipopt and ANDES (@fig-log). Type in the search field to keep only the lines that contain the
text, and click *Copy* to copy them.

#shot("log-dialog", 1100, [The top of the log of the first study, at the lines the ANDES script wrote.]) <fig-log>

// ==================== 7 ====================
#page(flipped: true)[
= The Network, Compare and History pages <ch-pages>

== Network

The *Network* page draws the network of a case as a graph without coordinates (@fig-network). The
buses of a zone or an area stand together in a circle, and a square is a bus with a generator. The
first network after Julia starts takes about 20 s to place.

#shot("network", 1408, [The *Network* page of savnw with the values of the first study. Buses are coloured by load shed and lines by active flow. Zone SECOND is selected and its four boundary lines are red.], max: 216mm) <fig-network>
]

#grid(
  columns: (1fr, 57mm), column-gutter: 14pt,
  [
In the toolbar, *Case* chooses the case and *Group by* chooses zones or areas. *Buses*, *Lines* and
*Circles* colour the buses, the lines and the circles by what the case holds or by what a run found,
for example voltage, load, generation, capacity, flow or load shed. *Values of* chooses *the case as
read* or a run of this session on the same case. *Fit* shows the whole network, and the *?* gives
the mouse controls. The wheel zooms, a drag moves, and a double click shows the whole network.

On the right, #cap[Selection] selects a zone or an area, buses or lines, by clicking them in the
drawing or by choosing or typing them. With *Buses* or *Lines* chosen at its top, Shift and drag
selects the buses or lines in a box, and Ctrl with Shift removes them. With *Zone* or *Area*, the
box selects nothing. The facts under it give the selection's load, generation, shed and boundary, and the
boundary lines are drawn red and dashed. *Use as target* gives the Run form that boundary, and
*Set penalty* gives it a penalty row for the selection in multiples of β. Both switch to the *Run*
page. A right click on a line or a bus adds its bus pair or its number under #cap[Picked], ready to
copy into the form with *Copy*.
  ],
  [#shot("network-side", 295, [The side panel with zone SECOND selected.]) <fig-network-side>],
)

== Compare

The *Compare* page puts runs side by side. Add runs with *Compare* in the runs table of the *Run*
page or with *Add to compare* in *History*. A batch adds its runs as they finish when *add it to the
Compare page* is ticked. Only a run with its final results can be compared, which means a run of
the GUI that finished. The cross above a column removes that run, and *Clear* removes them all.

*Side by side* has one column per run. It first lists the settings in which the runs differ, then
the solution, the load shedding, the boundary flows, the frequency of each island, the voltage,
and the shed by zone or area (@fig-side, @fig-side-security, which leave out the boundary flows). The two runs here differ only in β.
With β at 25 the shed costs a twentieth of the default, and the optimizer sheds 566.99 MW instead of
165.89 MW.

#figure(frame(image("img/compare-side.png", width: 144mm)), caption: [*Side by side*, the runs `manual_secure` (β 500) and `manual_secure_b25` (β 25), from the settings that differ to the load shedding.]) <fig-side>
#shot("compare-side-security", 900, [*Side by side*, the frequency and voltage rows of the same two runs.], max: 144mm) <fig-side-security>

*Trade-off* puts each run as one point, its preemptive shed against the margin it kept, in two
charts, because the two margins have different units (@fig-tradeoff-f, @fig-tradeoff-v). A point is
acceptable only above the limit line, in both charts. The frequency margin is how far an island's
nadir stays above its limit, the *nadir ≥* of @sec-frequency, or its peak below it. *Frequency from
the* chooses the *dynamic simulation* or the *SFR model*, the prediction of @sec-frequency. The
voltage margin is the threshold minus the worst indicator of @eq-indicator, in the predicted island
state, so it is the optimization's own check and not a result of the simulation.

#shot("compare-tradeoff-frequency", 689, [The frequency margin of each island against the preemptive shed, for the two runs and the batch of three. A hollow point is a run whose simulation stopped early.]) <fig-tradeoff-f>

#note[The frequency margin of an island that imports looks at its nadir only. In the run with β at
25, the frequency of island 2 rose after the trip until the simulation stopped early, so its margin
of 0.58 Hz is not a settled result. Check a hollow point in its *Dynamics* tab before you trust
it.]

#shot("compare-tradeoff-voltage", 689, [The predicted voltage margin against the preemptive shed. Run 6 (β 250) has the same shed and margin as run 2 and sits under it.]) <fig-tradeoff-v>

#page(flipped: true)[
Under the charts, #cap[Dynamic response] draws one curve per run on one chart, for at most eight
runs of one case with a simulation (@fig-dynamic). With *Quantity* choose frequency or voltage. With
a shared target zone or area, *Where* draws at each moment the lowest bus of the target or of its
outside, so the lowest point of each curve is that run's simulated nadir. For a side that exports in
that run, the curve follows the highest bus instead. Without a shared target, type one bus number
in *Bus*. The runs here have bus pairs as their boundary, so the chart shows bus 3005.

  #shot("compare-dynamic", 1398, [#cap[Dynamic response], the frequency of bus 3005 in the five runs with a simulation. Run 3 (β 25) drifts before the trip and runs away after it, until its simulation stops.], max: 261mm) <fig-dynamic>
]

#page(flipped: true)[
== History

The *History* page lists every run in `results/psse`, from the GUI and from the scripts
(@fig-history). The filters at the top narrow the list by folder or tag, case, objective, zone or
area, simulation, status and date, and *Only with a report* keeps the runs with an HTML report.
Click a column title to sort by it. *Refresh* reads the folder again.

#shot("history", 1408, [*History* filtered on `manual`, with the run `manual_secure` selected. The list also holds test runs of this manual.], max: 222mm) <fig-history>
]

#grid(
  columns: (1fr, 60mm), column-gutter: 14pt,
  [
Click a run to see its details on the right (@fig-history-details). *Load into Run*, a double-click
or Enter puts its settings in the Run form and, for a GUI run that finished, its results in the
results panel. *Add to compare* puts it on the *Compare* page. *Open report* and *Open folder* open
its files. History deletes nothing. To remove a run, delete its folder in the file explorer.
  ],
  [#shot("history-details", 310, [The details of the selected run.]) <fig-history-details>],
)

// ==================== 8 ====================
= The files of a run <ch-files>

Each run writes into `results/psse/<case>_<objective>_<tag>`, without the last part when the tag
is empty. A timestamp in a name is the run's start, or for the ANDES files the start of the
simulation.

#table(
  columns: (auto, 1fr, auto),
  table.header([File], [What it holds], [Who reads it]),
  [`settings_<time>.json`], [Every setting of the run, its status, file names, a short summary and durations.], [*History*],
  [`result_<time>.json`], [The results the GUI shows, kept when a GUI run finishes.], [*History*, *Compare*],
  [`pm_res_<objective>_<time>.xlsx`], [Steady-state report of the solution, by bus, generator, load and line.], [You, ANDES script],
  [`<case>_<objective>.raw`], [The solved case, with the preemptive shed, for the simulation.], [ANDES],
  [`<case>_<objective>.dyr`], [The dynamic data, copied from the case folder.], [ANDES],
  [`line_outage.json`], [The boundary lines to trip.], [ANDES],
  [`run_info.json`], [Run information for the header of the HTML report.], [ANDES script],
  [`andes_res_<objective>_<time>.xlsx`], [The power flow ANDES solved before the simulation.], [You],
  [`output_andes_<time>.csv.gz`], [The channels of the simulation, frequency, voltage, P and Q.], [*Dynamics*, *Compare*],
  [`ufls_shed.json`], [Each UFLS relay stage that acted.], [GUI (*Load shedding*)],
  [`frequency_stats.json`], [Each bus's lowest and highest frequency after the trip.], [GUI (*Frequency*)],
  [`voltage_stats.json`], [Voltage statistics of the latest simulation of the folder. The *Dynamics* tab computes its own.], [You],
  [`log_<time>.txt`], [The log of ANDES.], [You],
  [`dynamic_channels_<time>.html`], [The Plotly report, only with *HTML file*.], [Browser],
)

The `.raw`, `.dyr`, `line_outage.json`, `run_info.json` and the three statistics files belong to the
folder and hold the latest run's. The files with a timestamp stay for every run.

// ==================== 9 ====================
= Troubleshooting <ch-trouble>

#table(
  columns: (1fr, 1fr, 1fr),
  table.header([What you see], [Why it happens], [What to do]),
  [*Julia crashed* at the start, and the tooltip of the state says "could not start julia".], [The name `julia` does not start Julia in a terminal.], [Install Julia as in @sec-install and start the GUI from a new terminal.],
  [*Julia crashed* at the start, and a click on the state shows "Package Ipopt not found".], [Ipopt was not added to the project.], [Do the Julia step of @sec-julia in the root.],
  [*Case* is empty and says "Directory does not exist: cases/psse/ACTIVSg500".], [The root has no folder `cases/psse`.], [Add the study cases (@sec-cases) and click the refresh button beside *Case*.],
  [A run fails in the simulation with "Generated code of … is missing or out of date".], [The relay models of the project have no ANDES code yet, or ANDES was upgraded.], [Do both steps of @sec-andes.],
  [The form is greyed and the hint under *Case* says "reading savnw…" or "waiting for run 3 to end…".], [Julia answers one question at a time, and a run keeps it busy.], [Wait. The form fills itself when Julia answers.],
  [The first run is slow and the strip says "first run: Julia compiles as it goes".], [Julia compiles the first time it runs each part.], [Wait. Later runs are faster until Julia restarts.],
  [*Run* is grey with "Julia is not running: Restart Julia first".], [Julia stopped or crashed. The state reads *Julia stopped* or *Julia crashed*.], [Click *Restart Julia*. Click the state to read what Julia printed.],
  [A red list under the toolbar, for example "choose the zone the boundary encloses".], [Something keeps the settings from running.], [Fix each line. The list goes on the next click on *Run*.],
  [*Voltage security* cannot be ticked.], [The *DC* model has no bus voltages.], [Choose *AC*.],
  ["No .dyr file in the case folder: no dynamic simulation and no frequency security."], [The case folder has only a `.raw` file.], [Add the case's `.dyr` file to its folder.],
  [*Status* is red, for example `LOCALLY_INFEASIBLE`.], [The optimization found no operating point that meets every limit.], [Allow more shedding with lower penalties, loosen the requirements, or check the boundary.],
  [Voltage "not verified" and a red line "the power flow did not solve in …".], [The island's own power flow did not converge, so that island was not checked.], [Treat the run as unchecked for that island. Try another boundary or look at the case near that island.],
  [A hollow point on the frequency chart, or "The simulation stopped early".], [ANDES stopped before the end, often when the frequency ran away.], [Look at the *Dynamics* tab of that run and do not trust its margin.],
  [*Compare* is grey in the runs table.], [Only a GUI run that finished keeps its results.], [Run it again from the GUI, or load it from *History*.],
  [*History* says a run "is from before runs kept a settings file".], [The folder has a report but no settings record.], [Its settings cannot be loaded. Read its report instead.],
  ["Port 8080 is already in use" in the terminal.], [The GUI is already running, or another program uses the port.], [Use the page that opened, or start with `--port 8090`.],
  [The page reads "The Islanding GUI has stopped."], [*Quit* was clicked in this or another tab.], [Start the GUI again (@sec-start).],
)

// ==================== 10 ====================
#bibliography("refs.bib", style: "ieee", title: "References")
