import argparse
import dataclasses
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from core import fsoc_spike as fs
from core import scorecard
from core import plugins
from reporting.performance_log import write_performance_log, trace

def _job(args):
    i, sc_kwargs, plugin_spec = args
    sc = fs.Scenario(**sc_kwargs)
    
    plugin = plugins.load(plugin_spec) if plugin_spec != "core" else "core"
    
    with plugins.using(plugin):
        # We need the full trace for the first start to write the performance log
        r_first = None
        if i == 0:
            fs.Acquisition.STUDY = False
            fs.Acquisition.ENABLED = True
            r_first = trace(sc)
            
        m = scorecard.measure(sc)
        
    return i, m, r_first

HELD_OUT = range(5000, 5100)   # scorecard.py's report seeds: never used for a bench run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plugin", default="core", help="Plugin to use")
    parser.add_argument("--scenario", type=int, required=True, help="Scenario index")
    parser.add_argument("--starts", type=int, required=True, help="Number of random starts")
    parser.add_argument("--out", type=str, required=True, help="Output directory")
    parser.add_argument("--seed-base", type=int, default=0,
                        help="First seed; seeds are seed-base to seed-base + starts - 1")
    args = parser.parse_args()
    seeds = range(args.seed_base, args.seed_base + args.starts)
    if any(s in HELD_OUT for s in seeds):
        parser.error(f"seeds {seeds.start} to {seeds.stop - 1} overlap the held-out seeds "
                     f"{HELD_OUT.start} to {HELD_OUT.stop - 1} (TASK-A21's report seeds); "
                     "choose another --seed-base")
    
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    
    all_scenarios = fs.scenarios()
    if args.scenario < len(all_scenarios):
        base_sc = all_scenarios[args.scenario]
    elif args.scenario == 12:
        base_sc = fs.annexure_default()
    else:
        raise ValueError(f"Invalid scenario index: {args.scenario}")
    
    jobs = []
    # A seed draws the start and every other random stream of its run
    for i, seed in enumerate(seeds):
        sc = dataclasses.replace(base_sc, initial_target_location="random", seed=seed)
        sc_kwargs = {f.name: getattr(sc, f.name) for f in dataclasses.fields(sc)}
        jobs.append((i, sc_kwargs, args.plugin))
        
    runs = []
    first_trace = None
    with ProcessPoolExecutor() as ex:
        for i, m, r_first in ex.map(_job, jobs):
            runs.append(m)
            if i == 0 and r_first is not None:
                first_trace = r_first

    summary = scorecard.summarize(runs)
    
    bench_result = {
        "plugin": args.plugin,
        **summary
    }
    
    with open(outdir / "bench.json", "w", encoding="utf-8") as f:
        json.dump(bench_result, f, indent=2)
        
    if first_trace:
        # write_performance_log needs a list of results
        write_performance_log([first_trace], outdir)
        
if __name__ == "__main__":
    main()
