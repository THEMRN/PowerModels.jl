# Shared islanding pipeline: settings embedding, solve, reports, voltage
# prediction, and PSSE export. Used by islanding.jl (single run) and
# batch_islanding.jl (multiple runs in one session).

# define objectives and power model modes
if !@isdefined(ObjectiveType)
    const ObjectiveType = Dict(
        "pf" => "opf",
        "opf" => "opf",
        "flow" => "flow",
        "opf_flow" => "opf_flow",
        "opf_shed" => "opf_shed",
        "flow_shed" => "flow_shed",
        "opf_flow_shed" => "opf_flow_shed",
    )
end
if !@isdefined(PowerModelType)
    const PowerModelType = Dict(
        "DC" => DCPPowerModel,
        "AC" => ACPPowerModel,
    )
end
const IPOPT_REPORT_SECONDS = 0.5    # s, shortest time between two reports of Ipopt's iterations through `activity`

# Ipopt's iterations ----------------------------------------------------------
"""
A `before_solve` for `solve_custom_opf` that makes Ipopt report its iterations through
`report(detail)`: the first iteration of each solve at once, then at most every
IPOPT_REPORT_SECONDS, as "solving with Ipopt, iteration 37, constraint violation 3.2e-5"
(Ipopt's largest constraint violation, unscaled).
"""
function build_ipopt_reporter(report)
    last_report = Ref(-Inf)
    function report_iteration(alg_mod, iter_count, obj_value, inf_pr, inf_du, mu, d_norm, regularization_size, alpha_du, alpha_pr, ls_trials)
        try
            if iter_count == 0 || time() - last_report[] >= IPOPT_REPORT_SECONDS
                last_report[] = time()
                report("solving with Ipopt, iteration $iter_count, constraint violation $(round(inf_pr, sigdigits=2))")
            end
        catch err
            println("Ipopt's iteration report failed: ", sprint(showerror, err))     # the solve goes on
        end
        return true     # false would stop Ipopt
    end
    return model -> MOI.set(model, Ipopt.CallbackFunction(), report_iteration)
end

# Jacobian voltage prediction -------------------------------------------------
function predict_voltage_change_from_opened_lines(network_data, result, target_lines)
    #Only buses connected to opened lines get nonzero dP/dQ.
    #For each opened line, the endpoint bus injection change is that endpoint's solved line flow.
    #Then predicted dV = S_pv*dP + S_qv*dQ for every bus in the system.
    solved_data = deepcopy(network_data)
    PowerModels.update_data!(solved_data, result["solution"])
    base_mva = Float64(solved_data["baseMVA"])

    # Build the voltage sensitivity matrices around the solved operating point.
    basic = make_basic_network(solved_data)
    buses = sort(collect(values(basic["bus"])), by=bus -> bus["index"])
    n = length(buses)
    bus_ids = [parse(Int, string(get(bus, "source_id", ["", bus["bus_i"]])[2])) for bus in buses]
    bus_to_idx = Dict(bus => idx for (idx, bus) in enumerate(bus_ids))

    J = Matrix(calc_basic_jacobian_matrix(basic))
    H = J[1:n, 1:n]              # dP/dtheta
    N = J[1:n, (n+1):2n]           # dP/dV
    M = J[(n+1):2n, 1:n]           # dQ/dtheta
    L = J[(n+1):2n, (n+1):2n]        # dQ/dV
    K = L - M * (H \ N)
    S_pv = -(K \ (M / H))        # dV/dP after eliminating angle changes
    S_qv = inv(K)                # dV/dQ after eliminating angle changes

    # model: Opening a line removes the endpoint flows that were connected
    # to each endpoint bus. Only buses touched by opened lines get nonzero dP/dQ.
    delta_p = zeros(n)
    delta_q = zeros(n)
    opened_buses = Set{Int}()
    opened_line_count = Dict{Int,Int}()

    for line in target_lines
        branch = solved_data["branch"][string(line)]
        flow = result["solution"]["branch"][string(line)]
        f_bus = Int(branch["f_bus"])
        t_bus = Int(branch["t_bus"])

        for (bus, p_key, q_key) in ((f_bus, "pf", "qf"), (t_bus, "pt", "qt"))
            idx = get(bus_to_idx, bus, nothing)
            idx === nothing && continue
            delta_p[idx] += Float64(get(flow, p_key, 0.0))
            delta_q[idx] += Float64(get(flow, q_key, 0.0))
            push!(opened_buses, bus)
            opened_line_count[bus] = get(opened_line_count, bus, 0) + 1
        end
    end

    # Propagate the endpoint injection changes to voltage changes at all buses.
    delta_v_from_p = S_pv * delta_p
    delta_v_from_q = S_qv * delta_q
    delta_v = delta_v_from_p + delta_v_from_q

    rows = [
        Dict(
            :bus => bus_ids[i],
            :vm0 => Float64(buses[i]["vm"]),
            :delta_p => delta_p[i],
            :delta_q => delta_q[i],
            :delta_v_from_p => delta_v_from_p[i],
            :delta_v_from_q => delta_v_from_q[i],
            :delta_v => delta_v[i],
            :predicted_vm => Float64(buses[i]["vm"]) + delta_v[i],
            :is_opened_endpoint => bus_ids[i] in opened_buses,
            :opened_line_count => get(opened_line_count, bus_ids[i], 0),
        )
        for i in 1:n
    ]

    endpoint_rows = filter(row -> row[:is_opened_endpoint], rows)
    worst = rows[argmax(abs.([row[:delta_v] for row in rows]))]
    min_vm = rows[argmin([row[:predicted_vm] for row in rows])]
    max_vm = rows[argmax([row[:predicted_vm] for row in rows])]

    println("---------------------------")
    println("Voltage prediction from opened-line endpoint injection changes")
    println("Opened line ids: ", join(target_lines, ", "))
    println(
        "Total endpoint injection change: dP=$(round(sum(delta_p) * base_mva, digits=3)) MW, " *
            "dQ=$(round(sum(delta_q) * base_mva, digits=3)) MVar",
    )
    println(
        "Predicted voltage range: min=$(round(min_vm[:predicted_vm], digits=5)) pu at bus $(min_vm[:bus]), " *
            "max=$(round(max_vm[:predicted_vm], digits=5)) pu at bus $(max_vm[:bus])",
    )
    println(
        "Worst |dV|: bus $(worst[:bus]), dV=$(round(worst[:delta_v], digits=5)) pu " *
            "(from P=$(round(worst[:delta_v_from_p], digits=5)), from Q=$(round(worst[:delta_v_from_q], digits=5)))",
    )

    println("Opened endpoint buses:")
    println(@sprintf("%-8s %-8s %-12s %-12s %-12s %-12s", "Bus", "Lines", "dP MW", "dQ MVar", "dV", "Vm pred"))
    for row in sort(endpoint_rows, by=row -> abs(row[:delta_p]) + abs(row[:delta_q]), rev=true)[1:min(20, length(endpoint_rows))]
        println(@sprintf(
            "%-8d %-8d %-12.3f %-12.3f %-12.5f %-12.5f",
            row[:bus],
            row[:opened_line_count],
            row[:delta_p] * base_mva,
            row[:delta_q] * base_mva,
            row[:delta_v],
            row[:predicted_vm],
        ))
    end

    println("Largest predicted voltage changes anywhere in the system:")
    println(@sprintf("%-8s %-12s %-12s %-12s %-12s", "Bus", "Vm0", "dV", "Vm pred", "Endpoint?"))
    for row in sort(rows, by=row -> abs(row[:delta_v]), rev=true)[1:min(10, length(rows))]
        println(@sprintf(
            "%-8d %-12.5f %-12.5f %-12.5f %-12s",
            row[:bus],
            row[:vm0],
            row[:delta_v],
            row[:predicted_vm],
            row[:is_opened_endpoint] ? "yes" : "no",
        ))
    end
    println("---------------------------")

    return Dict(:rows => rows, :endpoint_rows => endpoint_rows, :delta_p => delta_p, :delta_q => delta_q, :delta_v => delta_v)
end

# Per-run settings file -------------------------------------------------------
"Bus pair and circuit id of a branch, from its RAW `source_id` (branch or transformer record)."
function calc_branch_source(branch)
    source = branch["source_id"]
    circuit_index = source[1] == "branch" ? 4 : 5
    return (from=source[2], to=source[3], ckt=source[circuit_index])
end

"Write the per-run settings record (`settings_<timestamp>.json`) as indented JSON."
function write_run_record(path::AbstractString, record)
    open(path, "w") do io
        JSON3.pretty(io, record; allow_inf=true)
        println(io)
    end
end

"""
Name of the newest `<prefix>*<suffix>` file in `output_path` modified at or after `since` (Unix
time), or `nothing`: the simulation script's report (`dynamic_channels_*.html`) or channels
(`output_andes_*.csv.gz`), whose names carry the script's own timestamp.
"""
function find_new_file(output_path::AbstractString, since::Real, prefix::AbstractString, suffix::AbstractString)
    newest_file = nothing
    newest_time = since
    for file in readdir(output_path)
        startswith(file, prefix) && endswith(file, suffix) || continue
        modified = mtime(joinpath(output_path, file))
        modified >= newest_time || continue
        newest_file = file
        newest_time = modified
    end
    return newest_file
end

"""
    run_islanding(network_data; kwargs...)

Run the full islanding pipeline on `network_data` (which is mutated: settings
are embedded and, when `run_dynamic_sim=true`, the solution is written back into it).
Load shedding penalties are expected to already be applied to the network via
`add_load_shedding_penalty!` before calling this function. `beta` is their unit (by default
`lambda`), `default_penalty` the absolute penalty of the loads `load_shedding_penalties` does not
name; both are only recorded, and the report gives the penalties as multiples of `beta`.

`output_tag` optionally suffixes the results folder so multiple runs with the
same case/objective don't overwrite each other.

`frequency_security=true` limits each island's scheduled import by its RoCoF,
quasi-steady-state and nadir bounds (see frequency.jl); it needs the case .dyr. The
requirements are `max_rocof` (Hz/s), `max_qss_deviation` (Hz) and `min_nadir_frequency` (Hz),
by default the settings of frequency.jl.

`voltage_security=true` wraps the solve in the loop between the optimizer and the
voltage collapse indicator of each island (see voltage.jl); it needs the AC model. A bus is
critical above `indicator_threshold`, and a shed is sized to bring the worst bus to
`indicator_target`, below it; by default the settings of voltage.jl.

`simulator` picks the dynamic simulation run after the export: "psse"
(psse_scripts/dynamic.py) or "andes" (andes_scripts/dynamic.py). `open_report=false`
passes `--no-open` to the script, so the ANDES report is written but not opened in the
browser; the PSS®E script ignores it and always opens its report. `html_report=false` passes
`--no-html` to the ANDES script, which then writes no HTML report (the GUI shows the channels
itself); the PSS®E script never gets it and always writes its report.

`target_zone` or `target_area` names the group the boundary encloses; `selected_buses`
are its buses (flows are reported into them). An area goes to run_info as
"target_area", which the Python report does not show as a zone. The console reports group
generation and load shedding by the same kind; with neither (bus pairs), by the kind the case
uses (`find_group_kind`).

Every run writes `settings_<timestamp>.json` into its results folder: the settings with
`"status": "started"` before the solve, rewritten at the end with `"finished"`, the file
names (the Excel report shares the timestamp), a short summary and the durations. A run
that throws keeps `"started"`. `run_settings` (the GUI's settings, or `nothing`) is stored
in it as `gui_settings`.

`progress`, when given, is called with the name of each stage as it starts:
"frequency_limits", "solve", "reports", "excel", "export", "dynamic_sim".
`activity`, when given, is called with a note on what the solve stage is doing, as each of its
steps starts: building the optimization model, Ipopt's iterations (`build_ipopt_reporter`), and
the parts of each voltage round ("voltage round 2: checking the islands' voltage").
`on_solved`, when given, is called as `on_solved(result, solve_seconds)` once the solve and its
console reports are done, before the Excel report and the dynamic simulation (the GUI shows the
results from there).

Returns the solve `result`.
"""
function run_islanding(network_data;
    case_name::AbstractString,
    case_files,
    objective::AbstractString,
    lambda::Real,
    beta::Real=lambda,
    opf_model::AbstractString,
    flow_model::AbstractString,
    target_lines,
    run_dynamic_sim::Bool,
    uniform_shedding::Bool=false,
    uniform_penalty::Real=0.0,
    default_penalty=nothing,
    load_shedding_penalties=Dict(),
    target_zone=nothing,
    target_area=nothing,
    selected_buses=nothing,
    output_tag=nothing,
    frequency_security::Bool=false,
    voltage_security::Bool=false,
    max_rocof::Real=MAX_ROCOF,
    max_qss_deviation::Real=MAX_QSS_DEVIATION,
    min_nadir_frequency::Real=MIN_NADIR_FREQUENCY,
    indicator_threshold::Real=INDICATOR_THRESHOLD,
    indicator_target::Real=INDICATOR_TARGET,
    simulator::AbstractString="psse",
    open_report::Bool=true,
    html_report::Bool=true,
    progress=nothing,
    activity=nothing,
    on_solved=nothing,
    run_settings=nothing,
)
    simulator in ("psse", "andes") || error("unknown simulator \"$simulator\", use \"psse\" or \"andes\"")
    voltage_security && opf_model != "AC" && error("voltage_security needs the AC model (bus voltages and reactive power)")
    voltage_security && indicator_target >= indicator_threshold && error("indicator_target ($indicator_target) must be below indicator_threshold ($indicator_threshold)")
    target_zone !== nothing && target_area !== nothing && error("give target_zone or target_area, not both: a study is by zone or by area")
    report_stage(stage) = progress === nothing || progress(stage)

    # notes inside a stage, "<step>: <detail>"; Ipopt's iterations continue the latest step
    current_step = Ref("")
    function report_activity(step, detail)
        activity === nothing && return
        current_step[] = step
        activity(isempty(step) ? detail : "$step: $detail")
    end
    before_solve = activity === nothing ? nothing : build_ipopt_reporter(detail -> report_activity(current_step[], detail))

    # results folder and the per-run settings file
    run_started = time()
    timestamp = get_timestamp()                 # shared by the settings file and the Excel report
    output_path = "results/psse/$(case_name)_$(objective)"
    if output_tag !== nothing && !isempty(string(output_tag))
        output_path *= "_$(output_tag)"
    end
    mkpath(output_path)
    target_line_records = []
    for line in target_lines
        source = calc_branch_source(network_data["branch"][string(line)])
        push!(target_line_records, (id=line, from=source.from, to=source.to, ckt=source.ckt))
    end
    settings_file = "$output_path/settings_$(timestamp).json"
    run_record = (
        status="started",
        started=Dates.format(now(), "yyyy-mm-ddTHH:MM:SS"),
        finished=nothing,
        case_name=case_name,
        case_files=(raw=case_files.raw, dyr=case_files.dyr),
        objective=objective,
        lambda=lambda,
        beta=beta,
        opf_model=opf_model,
        flow_model=flow_model,
        target_lines=target_line_records,
        target_zone=target_zone,
        target_area=target_area,
        load_shedding_penalties=load_shedding_penalties,
        uniform_shedding=uniform_shedding,
        uniform_penalty=uniform_penalty,
        default_penalty=default_penalty,
        frequency_security=frequency_security,
        voltage_security=voltage_security,
        max_rocof=max_rocof,
        max_qss_deviation=max_qss_deviation,
        min_nadir_frequency=min_nadir_frequency,
        indicator_threshold=indicator_threshold,
        indicator_target=indicator_target,
        run_dynamic_sim=run_dynamic_sim,
        simulator=simulator,
        open_report=open_report,
        html_report=html_report,
        output_tag=output_tag,
        gui_settings=run_settings,
        files=nothing,
        summary=nothing,
        seconds=nothing,
    )
    write_run_record(settings_file, run_record)

    # embed additional configurations in the network data
    network_data["objective"] = ObjectiveType[objective]
    network_data["target_ids"] = target_lines
    network_data["opf_model"] = opf_model
    network_data["p_model"] = flow_model
    if selected_buses !== nothing
        network_data["target_zone_buses"] = selected_buses
    end
    power_model = PowerModelType[opf_model]
    network_data["lambda"] = lambda

    # security requirements, read by frequency.jl and voltage.jl (always embedded, so none is left from an earlier run)
    network_data["max_rocof"] = max_rocof
    network_data["max_qss_deviation"] = max_qss_deviation
    network_data["min_nadir_frequency"] = min_nadir_frequency
    network_data["indicator_threshold"] = indicator_threshold
    network_data["indicator_target"] = indicator_target

    # frequency limits on each island's import, computed offline once per island
    if frequency_security
        report_stage("frequency_limits")
        case_files.dyr === nothing && error("frequency_security needs the case .dyr file (inertia and governor droop)")
        add_frequency_security!(network_data, target_lines, case_files.dyr)
    end

    # solve the power flow
    report_stage("solve")
    solve_started = time()
    optimizer = optimizer_with_attributes(Ipopt.Optimizer, "print_level" => 4)
    if voltage_security
        # re-solved until the voltage indicator of every island clears its threshold
        result = PowerModels.solve_voltage_secure_opf(network_data, power_model, optimizer, target_lines; activity=report_activity, before_solve=before_solve)
    else
        report_activity("", "building the optimization model")
        result = PowerModels.solve_custom_opf(network_data, power_model, optimizer; before_solve=before_solve)
    end
    solve_seconds = time() - solve_started
    report_stage("reports")
    println("---------------------------")
    println("Power Flow Solved")
    println("objective:", result["objective"])

    # log flow results and load shedding status, by area for an area study and by zone otherwise
    group_kind = find_group_kind(network_data, target_zone, target_area)
    print_generation_status(network_data, result; group_kind=group_kind)
    if occursin("shed", objective)
        print_load_shedding_status(result, network_data; group_kind=group_kind)
    end
    if target_zone !== nothing
        print_branch_flows(result, network_data, target_lines, false, target_zone)
    elseif target_area !== nothing
        print_branch_flows(result, network_data, target_lines, false, selected_buses)
    else
        print_branch_flows(result, network_data, target_lines)
    end
    if frequency_security
        print_frequency_security(network_data, result)
    end
    println("---------------------------")
    on_solved === nothing || on_solved(result, solve_seconds)

    # write run information for the python report header
    report_stage("excel")
    run_info = Dict{String,Any}(
        "objective" => objective,
        "flow_model" => flow_model,
        "group_kind" => group_kind,             # the report groups by zone or area, as the console does
        "uniform_shedding" => uniform_shedding,
        "frequency_security" => frequency_security,
        "voltage_security" => voltage_security,
    )
    worst_indicator = voltage_security ? result["voltage_security"]["worst_indicator"] : nothing
    if worst_indicator !== nothing
        # distance between the indicator threshold and the worst bus indicator, positive when verified;
        # none when the last optimization did not solve, since its islands were not checked
        run_info["voltage_margin"] = round(indicator_threshold - worst_indicator, digits=4)
    end
    if target_zone !== nothing
        run_info["target_zone"] = target_zone
    end
    if target_area !== nothing
        run_info["target_area"] = target_area
    end
    # penalties as multiples of beta
    if uniform_shedding
        run_info["uniform_penalty_rel"] = beta != 0 ? uniform_penalty / beta : uniform_penalty
    elseif !isempty(load_shedding_penalties) && beta != 0
        ratios = sort(unique(round.(collect(values(load_shedding_penalties)) ./ beta, digits=4)))
        run_info["shed_penalty_rel"] = length(ratios) == 1 ? ratios[1] : ratios
        if selected_buses !== nothing
            penalized_buses = Set(parse(Int, k) for k in keys(load_shedding_penalties))
            zone_buses = Set(selected_buses)
            if issubset(penalized_buses, zone_buses)
                run_info["shed_penalty_scope"] = "inside $group_kind"
            elseif isempty(intersect(penalized_buses, zone_buses))
                run_info["shed_penalty_scope"] = "outside $group_kind"
            else
                run_info["shed_penalty_scope"] = "mixed"
            end
        end
    end
    if occursin("shed", objective)
        sol_loads = get(get(result, "solution", Dict()), "load", Dict())
        preemptive_shed = sum(
            (load["pd"] - get(sol_loads[i], "pd", load["pd"] * sol_loads[i]["status"])
             for (i, load) in network_data["load"]
             if haskey(sol_loads, i) && haskey(sol_loads[i], "status") && sol_loads[i]["status"] < 1.0);
            init=0.0,
        )
        run_info["preemptive_shed_mw"] = round(preemptive_shed * Float64(network_data["baseMVA"]), digits=2)
    end
    open("$output_path/run_info.json", "w") do io
        JSON3.write(io, run_info)
    end
    # generate excel report
    excel_file = "$output_path/pm_res_$(objective)_$(timestamp).xlsx"
    create_excel_report(result, network_data, excel_file, powerworld=true, group_kind=group_kind)
    println("Excel file created successfully!")

    # voltage_prediction = predict_voltage_change_from_opened_lines(network_data, result, target_lines)

    # dynamic simulation -------------------------------------------------------------
    raw_file = nothing
    report_file = nothing
    channels_file = nothing
    simulation_seconds = nothing
    if run_dynamic_sim
        report_stage("export")
        # generate psse raw file
        PowerModels.update_data!(network_data, result["solution"])
        pti_network_data = prepare_for_pti_export(network_data)
        raw_file = "$(output_path)/$(case_name)_$(objective).raw"
        PowerModels.export_pti(raw_file, pti_network_data)
        println("Raw file created successfully!")

        # generate line outage file
        line_outage_file = "$(output_path)/line_outage.json"
        outages = Vector{Dict{String,Any}}()
        for br_id in target_lines
            source = calc_branch_source(network_data["branch"][string(br_id)])
            push!(outages, Dict(
                "from" => source.from,
                "to" => source.to,
                "id" => source.ckt,
            ))
        end
        open(line_outage_file, "w") do io
            JSON3.write(io, outages)
        end
        println("Line outage file created successfully!")

        # copy dyr file if available
        if case_files.dyr !== nothing
            dest = joinpath(output_path, "$(case_name)_$(objective).dyr")
            cp(case_files.dyr, dest, force=true)
            println("Dyr file copied successfully!")
            dyr_file = dest
        else
            println("No dyr file found, skipping dynamic simulation.")
            dyr_file = ""
        end

        # call python dynamic simulation script
        report_stage("dynamic_sim")
        println("Running $simulator simulation script...")
        python_script = joinpath(@__DIR__, "$(simulator)_scripts", "dynamic.py")
        simulation_command = `python $python_script $raw_file $dyr_file $excel_file`
        open_report || (simulation_command = `$simulation_command --no-open`)     # the report is written, not opened
        if !html_report && simulator == "andes"
            simulation_command = `$simulation_command --no-html`                 # no report at all
        end
        simulation_seconds = @elapsed run(simulation_command)
        println("$simulator simulation script finished in $(round(simulation_seconds, digits=1)) s")
        report_file = find_new_file(output_path, run_started, "dynamic_channels_", ".html")
        if simulator == "andes"
            channels_file = find_new_file(output_path, run_started, "output_andes_", ".csv.gz")
        end
    end

    # the outcome of the run, in its settings file (voltage: main results only, not the per-round details)
    voltage_summary = nothing
    if haskey(result, "voltage_security")
        voltage = result["voltage_security"]
        voltage_summary = (verified=voltage["verified"], rounds=voltage["rounds"], worst_indicator=voltage["worst_indicator"])
    end
    files = (
        excel=basename(excel_file),
        raw=(raw_file === nothing ? nothing : basename(raw_file)),
        report=report_file,
        channels=channels_file,
    )
    summary = (
        termination_status=string(result["termination_status"]),
        objective=result["objective"],
        preemptive_shed_mw=get(run_info, "preemptive_shed_mw", nothing),
        voltage_security=voltage_summary,
    )
    seconds = (
        solve=round(solve_seconds, digits=2),
        dynamic_sim=(simulation_seconds === nothing ? nothing : round(simulation_seconds, digits=2)),
        total=round(time() - run_started, digits=2),
    )
    finished_record = merge(run_record, (
        status="finished",
        finished=Dates.format(now(), "yyyy-mm-ddTHH:MM:SS"),
        files=files,
        summary=summary,
        seconds=seconds,
    ))
    write_run_record(settings_file, finished_record)

    return result
end
