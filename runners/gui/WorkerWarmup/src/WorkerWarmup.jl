# Compiled code for the GUI worker, kept on disk between Julia sessions.
#
# Julia compiles a function the first time it is called, which made the first run of a fresh
# worker take about 40 s. This package runs a small example of a run while it is precompiled, so
# the code of PowerModels, JuMP, Ipopt and XLSX that a run needs is compiled once and kept.
#
# worker.jl loads it at its start and uses nothing from it. Julia precompiles it again (about a
# minute) at the first start after a change in src/, frequency.jl, voltage.jl or a runner file.
# The runner files compile again in each session, since worker.jl includes them itself.

module WorkerWarmup

using PowerModels
using Ipopt
using JuMP
using JSON3
using XLSX
using LinearAlgebra
using PrecompileTools

const RUNNERS_DIR = normpath(joinpath(@__DIR__, "..", "..", ".."))
include(joinpath(RUNNERS_DIR, "excel_generator.jl"))
include(joinpath(RUNNERS_DIR, "utils.jl"))
include(joinpath(RUNNERS_DIR, "islanding_core.jl"))


# ==================== Settings ====================
const EXAMPLE_RAW = normpath(joinpath(RUNNERS_DIR, "..", "test", "data", "pti", "case73.raw"))   # 73 buses in 3 areas, in git (cases/ is not)
const EXAMPLE_AREA = 1                  # number of the area that is islanded
const EXAMPLE_LAMBDA = 500              # also beta
const EXAMPLE_PENALTY = 20 * EXAMPLE_LAMBDA
# typical machine and governor data after "bus 'MODEL' id", only to have something to read
const EXAMPLE_GENROU = "6.5 0.06 0.2 0.05 4.0 0.0 1.8 1.75 0.6 0.8 0.3 0.15 0.09 0.38 /"
const EXAMPLE_TGOV1 = "0.05 0.5 1.0 0.0 1.5 5.0 0.0 /"


# ==================== Example run ====================
"Write a .dyr with a GENROU and a TGOV1 for every generator, which frequency security reads."
function write_example_dyr(dyr_file, network_data)
    open(dyr_file, "w") do io
        for (_, gen) in network_data["gen"]
            bus = gen["gen_bus"]
            machine_id = strip(string(gen["source_id"][3]))
            println(io, "$bus 'GENROU' $machine_id $EXAMPLE_GENROU")
            println(io, "$bus 'TGOV1' $machine_id $EXAMPLE_TGOV1")
        end
    end
end

"""
The steps of a run without its dynamic simulation, in `folder`: flow_shed with the AC model,
first without and then with frequency and voltage security, and the export of the solved case.
"""
function run_example(folder)
    PowerModels.silence()
    network_data = PowerModels.parse_file(EXAMPLE_RAW, import_all=true)
    dyr_file = joinpath(folder, "example.dyr")
    write_example_dyr(dyr_file, network_data)

    area_buses = Int[]
    for (_, bus) in network_data["bus"]
        bus["area"] == EXAMPLE_AREA && push!(area_buses, bus["bus_i"])
    end
    target_lines = Int[]
    for (id, branch) in network_data["branch"]
        (branch["f_bus"] in area_buses) != (branch["t_bus"] in area_buses) && push!(target_lines, parse(Int, id))
    end
    penalties = Dict{String,Float64}(string(bus) => EXAMPLE_PENALTY for bus in area_buses)
    add_load_shedding_penalty!(network_data; default_penalty=EXAMPLE_PENALTY, uniform=false, penalties=penalties)
    settings = JSON3.read("""{"case": "example", "lambda": 500, "boundary": {"kind": "area", "bus_pairs": []}}""", Dict{String,Any})    # as a job's settings are read

    for security in (false, true)
        run_data = deepcopy(network_data)
        result = run_islanding(
            run_data;
            case_name="example",
            case_files=(raw=EXAMPLE_RAW, dyr=dyr_file),
            objective="flow_shed",
            lambda=EXAMPLE_LAMBDA,
            opf_model="AC",
            flow_model="squared",
            target_lines=target_lines,
            run_dynamic_sim=false,
            default_penalty=EXAMPLE_PENALTY,
            load_shedding_penalties=penalties,
            selected_buses=area_buses,
            frequency_security=security,
            voltage_security=security,
            simulator="andes",
            progress=stage -> nothing,
            activity=text -> nothing,
            run_settings=settings,
        )
        PowerModels.update_data!(run_data, result["solution"])
        PowerModels.export_pti("example.raw", prepare_for_pti_export(run_data))
    end
end


# ==================== Precompilation ====================
# run_islanding writes its results under the current folder, so the example runs in a temporary one
@setup_workload begin
    mktempdir() do folder
        @compile_workload begin
            try
                cd(folder) do
                    redirect_stdout(() -> run_example(folder), devnull)
                end
            catch err
                # the worker works without it, its first run is only slower
                println(stderr, "Warning: the example run of WorkerWarmup failed, so the first run will be slow: ", sprint(showerror, err))
            end
        end
    end
end

end
