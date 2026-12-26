"""The command line."""

import argparse
import os
import signal
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .bisect import Bisection, page
from .builds import Builds
from .comparison import Comparison, default_folder
from .mirrors import Mirrors
from .projects import choose
from .quick import QuickLook
from .report import gone, write_report
from .runner import COMPLETED, TEST_LIMIT, Runner
from .sandbox import make_sandbox
from .store import Problem, Store, write_json

DESCRIPTION = "Which public Pharo projects does a change to Pharo break?"
IMAGE = "a build number (`171`, `14-465`), a .image, a .zip, or an address"


def main(arguments=None):
    options = parser().parse_args(arguments)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        return options.action(options)
    except Problem as problem:
        print(f"downstream: {problem}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nstopped. Give the same command to go on", file=sys.stderr)
        return 130


def parser():
    top = argparse.ArgumentParser(prog="downstream", description=DESCRIPTION)
    commands = top.add_subparsers(required=True, metavar="command")

    compare = commands.add_parser("compare", help="compare two images", description="Compare two images.")
    compare.add_argument("without", help=f"the image without the change: {IMAGE}")
    compare.add_argument("with_", metavar="with", help="the image with the change")
    add_run_options(compare)
    add_used(compare)
    add_quick(compare)
    compare.set_defaults(action=compare_images)

    pull = commands.add_parser("pr", help="compare without and with a pull request of Pharo")
    pull.add_argument("number", type=int)
    add_run_options(pull)
    add_used(pull)
    add_quick(pull)
    pull.set_defaults(action=compare_pull_request)

    search = commands.add_parser("bisect", help="find the first build that breaks a project",
                                 description="Find the first build that breaks a project, by halves.")
    search.add_argument("first", help="the number of a build where it works, such as `160` or `14-450`")
    search.add_argument("last", help="the number of a later build where it does not")
    search.add_argument("project", help="`Bloc`, `Bloc@badee14273`, or a project file")
    search.add_argument("--test", metavar="TEXT", help="look only for the failures with this text in their name")
    add_settings(search)
    add_comparison_options(search)
    search.set_defaults(action=search_build)

    single = commands.add_parser("run", help="run projects in one image, and compare nothing",
                                 description="Load projects in one image and run their tests. It shows whether the list still works.")
    single.add_argument("image", help=IMAGE)
    add_choice(single)
    add_image_options(single)
    single.set_defaults(action=run_in_one_image)

    listing = commands.add_parser("projects", help="list the projects")
    listing.set_defaults(action=list_projects)

    clean = commands.add_parser("clean", help="delete old prepared images from the cache",
                                description="Delete prepared images and kept loads from the cache. The tool makes them again when it "
                                            "needs them. Downloads and mirrors stay.")
    clean.add_argument("--days", type=float, metavar="N", help="delete what was not used for this long (default: 30, without --size)")
    clean.add_argument("--size", type=float, metavar="GB", help="delete the oldest until the rest is not larger than this")
    clean.add_argument("--home", help="the folder of the cache (default: ~/.cache/pharo-downstream, or DOWNSTREAM_HOME)")
    clean.set_defaults(action=clean_cache)
    return top


def add_used(command):
    command.add_argument("--used", action="store_true",
                         help="also load the change in an image that holds the project already, and report what fails only there")


def add_quick(command):
    command.add_argument("--no-tests", action="store_true",
                         help="run no test: load each project once, and look at what its code uses that the change takes away")
    command.add_argument("--load-in", metavar="IMAGE",
                         help="with --no-tests: load the projects in this image, so that one set of loads serves many changes")


def add_choice(command):
    command.add_argument("projects", nargs="*", metavar="project",
                         help="`Bloc`, `Bloc@badee14273`, or a project file (default: the quick ones of the list)")
    command.add_argument("--all", action="store_true", help="all the projects of the list. This can take hours")
    add_settings(command)


def add_settings(command):
    command.add_argument("--jobs", type=int, default=2, help="images that run at the same time (default: %(default)s)")
    command.add_argument("--out", type=Path, metavar="FOLDER", help="where the results go (default: downstream-reports/…)")


def add_run_options(command):
    add_choice(command)
    add_comparison_options(command)


def add_comparison_options(command):
    command.add_argument("--repeat", type=int, default=5, metavar="N",
                         help="runs on each side of a project with something new (default: %(default)s)")
    command.add_argument("--confirm", action="store_true",
                         help="put old code back to confirm a cause, and run each script in stock images. Takes longer")
    add_image_options(command)


def add_image_options(command):
    command.add_argument("--pharo", default="15", metavar="VERSION", help="the version that a bare build number means (default: %(default)s)")
    command.add_argument("--vm", help="the folder of another VM, for both sides")
    command.add_argument("--sandbox", choices=("auto", "container", "native"), default="auto",
                         help="`native` runs the code of the projects on this machine with all your rights")
    command.add_argument("--memory", default="4g", help="what one container may use (default: %(default)s)")
    command.add_argument("--test-limit", type=int, default=TEST_LIMIT, metavar="SECONDS", help="time for one test (default: %(default)s)")
    command.add_argument("--home", help="where downloads are kept (default: ~/.cache/pharo-downstream, or DOWNSTREAM_HOME)")


def compare_images(options):
    builds = Builds(Store(options.home), options.pharo, log)
    return run_comparison(options, builds.resolve(options.without), builds.resolve(options.with_))


def compare_pull_request(options):
    builds = Builds(Store(options.home), options.pharo, log)
    return run_comparison(options, *builds.pull_request(options.number))


def run_comparison(options, without, with_change):
    if options.no_tests:
        return look_quickly(options, without, with_change)
    if options.load_in:
        raise Problem("--load-in needs --no-tests")
    comparison, projects = make_comparison(options, without, with_change)
    return report_on(comparison, comparison.run(projects))


def look_quickly(options, without, with_change):
    if options.used or options.confirm:
        raise Problem("--no-tests runs no test, so it does not go with --used or --confirm")
    builds = Builds(Store(options.home), options.pharo, log)
    load_in = builds.resolve(options.load_in) if options.load_in else None
    runner = make_runner(options, max(without.series, with_change.series))
    folder = (options.out or Path("downstream-reports") / f"{default_folder(without, with_change)}-uses").resolve()
    look = QuickLook(runner, without, with_change, folder, load_in, jobs=options.jobs, log=log)
    return report_on(look, look.run(choose(options.projects, options.all)))


def report_on(comparison, results):
    """Write the report, print the part that says what was found, and answer the exit code."""
    page = write_report(comparison.folder, comparison, results)
    print(page.read_text(encoding="utf-8").split("\n## All projects")[0].strip())
    near = os.path.relpath(page)
    print(f"\nreport: {page if near.startswith('..') else near}")
    if any(r.get("new") or r.get("used", {}).get("new") or gone(r) for r in results):
        return 1
    return 2 if all("skipped" in r for r in results) else 0


def search_build(options):
    builds = Builds(Store(options.home), options.pharo, log)
    (series, first), (other, last) = (builds.number(name) for name in (options.first, options.last))
    if series != other:
        raise Problem("both builds must be of one version of Pharo")
    numbers = builds.between(first, last, series)
    if len(numbers) < 2:
        raise Problem(f"Pharo {series} has no two builds from {first} to {last}")
    folder = (options.out or Path("downstream-reports") / f"bisect-{Path(options.project).stem}-{series}-{first}-{last}").resolve()
    runner = make_runner(options, series)
    [(project, commit)] = choose([options.project])

    def compare(good, bad, out, refresh=False):
        comparison = Comparison(runner, builds.build(good, series), builds.build(bad, series), out, repeat=options.repeat,
                                confirm=options.confirm and out.name != "ends", jobs=options.jobs, log=log)
        out.mkdir(parents=True, exist_ok=True)
        results = comparison.run(comparison.open([(project, commit)], refresh))
        write_report(out, comparison, results)
        return results[0]

    # The ends bring the mirrors up to date. After that, every build must find the same ones.
    compare(numbers[0], numbers[-1], folder / "ends", refresh=True)
    with runner.mirrors.steady():
        found = Bisection(runner, builds, numbers, series, project, folder, compare, log).run(options.test)
    text = page(project, numbers, series, found)
    (folder / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return 1 if found else 0


def run_in_one_image(options):
    image = Builds(Store(options.home), options.pharo, log).resolve(options.image)
    runner = make_runner(options, image.series)
    folder = options.out or Path("downstream-reports") / f"run-{image.key}"
    chosen = choose(options.projects, options.all)
    runner.mirrors.renew(runner.mirrors.old([project for project, _ in chosen]))
    bad = 0

    def run(choice):
        project, commit = choice
        try:
            project.lock(runner.mirrors, commit)
            with runner.store.work_folder() as work:
                record, _ = runner.run(image, project, work)
        except Problem as problem:
            log(f"{project.name}: {problem}")
            return False
        write_json(folder / f"{project.name}.json", record)
        numbers = Counter(test["result"] for test in record["tests"].values())
        said = ", ".join(f"{n} {result}" for result, n in numbers.most_common()) or record.get("error", {}).get("text", "")[:300]
        log(f"{project.name}: {record['outcome']}, {said} ({record['seconds']:.0f} s)")
        return record["outcome"] == COMPLETED

    with runner.mirrors.steady(), ThreadPoolExecutor(max(1, options.jobs)) as pool:
        try:
            bad = sum(not good for good in pool.map(run, chosen))
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            runner.sandbox.stop_all()
            raise
    return 1 if bad else 0


def make_comparison(options, without, with_change):
    if options.repeat < 2:
        raise Problem("--repeat must be 2 or more: one run cannot tell a new failure from a random one")
    runner = make_runner(options, max(without.series, with_change.series))
    chosen = choose(options.projects, options.all)
    folder = options.out or Path("downstream-reports") / default_folder(without, with_change)
    folder.mkdir(parents=True, exist_ok=True)
    comparison = Comparison(runner, without, with_change, folder.resolve(), repeat=options.repeat,
                            confirm=options.confirm, used=options.used, jobs=options.jobs, log=log)
    return comparison, comparison.open(chosen)


def make_runner(options, series):
    store = Store(options.home)
    sandbox = make_sandbox(store, series, options.sandbox, vm=options.vm, slots=max(1, options.jobs), memory=options.memory)
    sandbox.sweep()
    if sandbox.kind != "container":
        log("no container: the code of the projects runs on this machine with all your rights")
    return Runner(store, sandbox, Mirrors(store, log), test_limit=options.test_limit, log=log)


def list_projects(options):
    for project, _ in choose([], everything=True):
        versions = ", ".join(map(str, project.pharo)) or "all"
        print(f"{project.name:16} {'quick' if project.quick else '':6} {project.kind:22} Pharo {versions:12} {project.web}")
    return 0


def clean_cache(options):
    if min(options.days or 0, options.size or 0) < 0:
        raise Problem("--days and --size cannot be less than 0")
    days = 30 if options.days is None and options.size is None else options.days
    size = None if options.size is None else options.size * 1e9
    (count, taken), (kept, left) = Store(options.home).clean(days, size)
    print(f"deleted {count} folders, {taken / 1e9:.1f} GB. {kept} are left, {left / 1e9:.1f} GB")
    return 0


PRINTING = threading.Lock()


def log(text):
    with PRINTING:
        print(f"{time.strftime('%H:%M:%S')} {text}", file=sys.stderr, flush=True)
