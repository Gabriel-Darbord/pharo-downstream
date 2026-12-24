"""Run the tool on the planted projects, and compare what it says with `planted.json`.

    python3 -m evaluation.planted --times 10

It makes two images from one stock image: the first holds the planted library, which stands for Pharo, and the second
the same library after the planted change. The planted projects come from a Git repository that it makes in the store,
so they load as every other project does.
"""

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

from downstream.builds import Builds, Image
from downstream.cli import add_image_options, log, make_runner
from downstream.comparison import Comparison
from downstream.projects import Project
from downstream.quick import QuickLook
from downstream.report import write_report
from downstream.sandbox import PACKED
from downstream.store import REPOSITORY, Problem, Store, digest_of_files, read_json

CASES = Path(__file__).with_name("planted.json")
OWNER = "downstream-planted"
LOAD = ("Metacello new baseline: 'Planted'; repository: 'tonel://{runner}'; load: #( 'Library' 'Change' ). "
        # Without this, the image would say that it contains the planted projects, and would not load them from their repository.
        "(Metacello registrations detect: [ :each | each projectName = 'Planted' ]) unregisterProject. "
        "{change}Smalltalk snapshot: true andQuit: true")


def planted_image(runner, base, name, change):
    """Answer the stock image with the planted library, changed or not."""
    key = f"planted-{name}-{base.key}-{digest_of_files(REPOSITORY / 'src')}-{runner.sandbox.system}"
    folder = runner.store.folder("prepared") / key
    with runner.store.lock(key):
        if not folder.exists():
            with runner.store.work_folder() as work, runner.store.new_folder(folder) as building:
                code, _ = runner.evaluate(base, work, LOAD.format(runner=runner.sandbox.runner, change=change), 600)
                if code or not (work / PACKED).exists():
                    raise Problem(f"the planted library does not load: {(work / 'output.txt').read_text()[-2000:]}")
                shutil.move(work / PACKED, building / PACKED)
    return Image(key, f"{base.label}, {name} the planted change", folder, base.series, file=base.file_name)


def planted_repository(runner):
    """Commit the planted projects to a repository in the store, under an address that does not exist."""
    name = f"planted-{digest_of_files(REPOSITORY / 'src')}"
    path = runner.mirrors.path("github.com", OWNER, name)
    with runner.store.lock("planted-repository"):
        if not path.exists():
            with runner.store.new_folder(path) as building:
                source = building / "tree" / "src"
                source.mkdir(parents=True)
                for package in [REPOSITORY / "src" / ".properties", *(REPOSITORY / "src").glob("*Planted*")]:
                    (shutil.copytree if package.is_dir() else shutil.copy)(package, source / package.name)
                git = ["git", "-C", building, "-c", "user.name=planted", "-c", "user.email=planted@example.invalid"]
                for step in (["init", "--quiet", "--bare", "."],
                             ["--work-tree", building / "tree", "add", "--force", "."],
                             ["--work-tree", building / "tree", "commit", "--quiet", "-m", "Planted projects"]):
                    subprocess.run([*git, *step], check=True)
                shutil.rmtree(building / "tree")
            path.with_suffix("").symlink_to(path.name)
    return f"github://{OWNER}/{name}/src"


def verdict(case, result, confirm=False):
    """Answer what is wrong with a result, as a list of sentences. An empty list is a pass.

    With `confirm`, the tool tried each cause, so it must have confirmed it, and seen the script work.
    """
    if "skipped" in result:
        return [f"was not compared: {result['skipped']}"]
    wrong = []
    found = [[f["kind"], f["name"], f["error"]["result"]] for f in result["new"]]
    for kind, name, ending in case["new"]:
        if not any(k == kind and name in n.replace(" ", "") and e == ending for k, n, e in found):
            wrong.append(f"{kind} {name} ({ending}) is not reported as new")
    if len(found) != len(case["new"]):
        wrong.append(f"{len(found)} new instead of {len(case['new'])}: {found}")
    if result["repaired"]:
        wrong.append(f"repaired: {[f['name'] for f in result['repaired']]}")
    for kind, name, _ in case.get("old", []):
        if not any(f["kind"] == kind and f["name"] == name for f in result["old"]):
            wrong.append(f"{kind} {name} is not reported as bad on both sides")
    if result["unstable"] and not case.get("unstable"):
        wrong.append(f"put aside: {[f['name'] for f in result['unstable']]}")
    if case.get("cause"):
        if len(result["groups"]) != 1:
            wrong.append(f"{len(result['groups'])} causes instead of one")
        for group in result["groups"][:1]:
            if confirm and not (group["scriptChecked"] or {}).get("shows"):
                wrong.append(f"the script does not show it: {group['scriptChecked']}")
            confidence = "confirmed" if confirm else case["confidence"]
            if not group["cause"].startswith(case["cause"]) or group["confidence"] != confidence:
                wrong.append(f"the cause is: {group['confidence']}, {group['cause']}")
    return wrong


def uses_verdict(case, result):
    """Answer what is wrong with the uses that a result has, as a list of sentences.

    All the planted projects are in one repository, so only the packages of the case itself count.
    """
    if "skipped" in result:
        return [f"was not looked at: {result['skipped']}"]
    found = [[place["certainty"], place["method"], thing["change"]] for kind in ("gone", "deprecated") for thing in result["uses"][kind]
             for place in thing["places"] if place["package"].startswith(f"Planted-{case['project']}")]
    if not all(place["link"] for thing in result["uses"]["gone"] for place in thing["places"]):
        found.append(["a use has no link"])
    return ([f"missed: {use}" for use in case.get("uses", []) if use not in found]
            + [f"too much: {use}" for use in found if use not in case.get("uses", [])])


def main():
    parser = argparse.ArgumentParser(description="Run the tool on the planted projects.")
    parser.add_argument("cases", nargs="*", help="names of planted projects (default: all)")
    parser.add_argument("--image", default="14-latest", help="the stock image to plant in (default: %(default)s)")
    parser.add_argument("--times", type=int, default=1, help="how often (default: %(default)s)")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("downstream-reports") / "planted")
    add_image_options(parser)
    parser.set_defaults(test_limit=5)
    options = parser.parse_args()

    known = read_json(CASES)
    cases, looks = ([c for c in known[kind] if not options.cases or c["project"] in options.cases] for kind in ("cases", "looks"))
    base = Builds(Store(options.home), options.pharo).resolve(options.image)
    runner = make_runner(options, base.series)
    images = [planted_image(runner, base, "without", ""), planted_image(runner, base, "with", "(Smalltalk at: #PlantedChange) new apply. ")]
    address = planted_repository(runner)
    bad = 0
    for turn in range(1, options.times + 1):
        folder = options.out.resolve() / f"{turn:02}"
        shutil.rmtree(folder, ignore_errors=True)

        def projects(some):
            return [(Project(name=c["project"], repository=address, baseline="Planted", tests=[f"Planted-{c['project']}"],
                             groups=[f"Planted-{c['project']}"], settle=1), None) for c in some]

        judged = []
        if cases:
            comparison = Comparison(runner, *images, folder, repeat=options.repeat, confirm=options.confirm,
                                    jobs=options.jobs, log=log)
            results = comparison.run(comparison.open(projects(cases), refresh=False))
            write_report(folder, comparison, results)
            judged += [(case, verdict(case, result, options.confirm) + uses_verdict(case, result)) for case, result in zip(cases, results)]
        if looks:
            look = QuickLook(runner, *images, folder / "looks", jobs=options.jobs, log=log)
            results = look.run(projects(looks))
            write_report(folder / "looks", look, results)
            judged += [(case, uses_verdict(case, result)) for case, result in zip(looks, results)]
        for case, wrong in judged:
            bad += bool(wrong)
            print(f"{turn:3} {'WRONG' if wrong else 'right'} {case['project']}: {case['case']}", *wrong, sep="\n      ", flush=True)
    print(f"{options.times * len(cases + looks) - bad} right, {bad} wrong, {time.strftime('%Y-%m-%d %H:%M')}")
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Problem as problem:
        sys.exit(f"planted: {problem}")
