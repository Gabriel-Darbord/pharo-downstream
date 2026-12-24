"""Run the tool on breakages that somebody else reported or fixed, and list what it says about each.

    python3 -m evaluation.breakages              # all of known-breakages.json, at the commit before the fix
    python3 -m evaluation.breakages --fixed      # the same at the fix: nothing is expected

A person compares the answer with the known cause: `docs/evaluation.md` holds that comparison.
"""

import argparse
import sys
from pathlib import Path

from downstream.builds import Builds
from downstream.cli import add_comparison_options, add_settings, log, make_runner
from downstream.comparison import Comparison
from downstream.projects import choose
from downstream.report import write_report
from downstream.store import Problem, Store, read_json

KNOWN = Path(__file__).with_name("known-breakages.json")


def main():
    parser = argparse.ArgumentParser(description="Run the tool on known breakages.")
    parser.add_argument("cases", nargs="*", help="ids of `known-breakages.json` (default: all)")
    parser.add_argument("--fixed", action="store_true", help="load each project at its fix instead")
    add_settings(parser)
    add_comparison_options(parser)
    options = parser.parse_args()
    known = read_json(KNOWN)
    cases = [c for c in known["given"] + known["found"] if not options.cases or c["id"] in options.cases]
    out = (options.out or Path("downstream-reports") / ("fixes" if options.fixed else "breakages")).resolve()
    builds = Builds(Store(options.home), options.pharo)
    runners = {}
    for case in cases:
        commit = case["fixed"] if options.fixed else case["commit"]
        if not commit:
            continue
        series = case["pharo"]
        images = [builds.build(case[side], series) for side in ("without", "with")]
        runner = runners.setdefault(series, None) or make_runner(options, series)
        runners[series] = runner
        folder = out / case["id"]
        folder.mkdir(parents=True, exist_ok=True)
        [(project, _)] = choose([case["project"]])
        project.pharo = []
        comparison = Comparison(runner, *images, folder, repeat=options.repeat, confirm=options.confirm, jobs=options.jobs, log=log)
        [result] = comparison.run(comparison.open([(project, commit)]))
        write_report(folder, comparison, [result])
        print(f"\n{case['id']}: {case['project']}@{commit}, Pharo {series} builds {case['without']} and {case['with']}")
        print(f"  known: {case['cause']}")
        if "skipped" in result:
            print(f"  not compared: {result['skipped']}")
            continue
        counts = result["counts"]["with"]
        print(f"  {counts['tests']} tests ({counts['outcome']}), {len(result['new'])} new, {len(result['repaired'])} repaired, "
              f"{len(result['unstable'])} put aside")
        for group in result["groups"]:
            print(f"  {len(group['tests'])} tests, {group['confidence']}: {group['cause']}")
            print(f"    {group['example']['name']}: {(group['example']['error'].get('text') or '')[:150]}", flush=True)
        for thing in (result["uses"] or {"gone": []})["gone"]:
            for place in thing["places"]:
                print(f"  still used, {place['certainty']}: {place['method']} {place['how']}. {thing['change']}", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Problem as problem:
        sys.exit(f"breakages: {problem}")
