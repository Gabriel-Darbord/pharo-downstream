"""The first build that breaks something, found by halves.

Both ends are compared first, with repeats, so that a random failure is not looked for. Each build in the middle then
runs once. At the end the two builds around the breakage are compared as any other two images are, which confirms the
answer and names the cause from a small change.
"""

from .compare import ABSENT, BAD, GOOD, facts
from .runner import COMPLETED, SUITE
from .store import Problem, read_json, write_json


def first_bad(builds, state_of, log=lambda text: None):
    """Answer (last good, first bad) of a sorted list whose first build is good and whose last one is bad.

    `state_of(build)` answers GOOD, BAD, or None when the build cannot tell. Such a build is passed over, and stays
    between the two answers when nothing around it can tell either.
    """
    low, high = 0, len(builds) - 1
    silent = set()
    while True:
        middle = (low + high) / 2
        open_ = sorted((i for i in range(low + 1, high) if i not in silent), key=lambda i: (abs(i - middle), i))
        if not open_:
            return builds[low], builds[high]
        state = state_of(builds[open_[0]])
        log(f"build {builds[open_[0]]}: {state or 'cannot tell'}")
        if state == GOOD:
            low = open_[0]
        elif state == BAD:
            high = open_[0]
        else:
            silent.add(open_[0])


class Bisection:
    def __init__(self, runner, builds, numbers, series, project, folder, compare, log=print):
        """`compare(first, second, folder)` compares two builds for this project and answers the result."""
        self.runner = runner
        self.builds = builds
        self.numbers = numbers
        self.series = series
        self.project = project
        self.folder = folder
        self.compare = compare
        self.log = log

    def run(self, wanted=None):
        """Answer one entry for each build that breaks something: the builds around it, and their comparison."""
        first, last = self.numbers[0], self.numbers[-1]
        ends = self.compare(first, last, self.folder / "ends")
        if "skipped" in ends:
            raise Problem(f"{self.project.name}: {ends['skipped']}")
        new = [f for f in ends["new"] if not wanted or wanted.lower() in f["name"].lower()]
        if not new:
            return []
        places = {}
        for finding in new:
            place = first_bad(self.numbers, lambda build, f=finding: self.state(build, f))
            places.setdefault(place, []).append(finding)
        found = []
        for (good, bad), findings in sorted(places.items()):
            self.log(f"{self.project.name}: {len(findings)} new between build {good} and build {bad}")
            result = self.compare(good, bad, self.folder / f"{good}-{bad}")
            found.append({"good": good, "bad": bad, "between": [n for n in self.numbers if good < n < bad],
                          "commit": self.builds.listing(self.series)[bad][0], "findings": [f["name"] for f in findings],
                          "result": result})
        return found

    def state(self, build, finding):
        """What one run of the project in this build says about a finding."""
        kind, name = finding["kind"], finding["name"]
        record = self.record(build)
        found = facts(record).get((kind, name), (None,))[0]
        if found in (GOOD, BAD):
            return found
        if kind == "load":
            return GOOD
        if not record["load"] or (kind == "test" and record["outcome"] != COMPLETED):
            return None
        if kind == "test" and not name.endswith(SUITE):
            return BAD if finding["error"]["result"] == "missing" and found in (None, ABSENT) else None
        return GOOD

    def record(self, build):
        """Run the project once in a build. The record is kept, so a stopped search goes on where it was."""
        file = self.folder / "runs" / f"{build}.json"
        if not file.exists():
            image = self.builds.build(build, self.series)
            with self.runner.store.work_folder() as work:
                record, _ = self.runner.run(image, self.project, work)
            write_json(file, record)
            bad = sum(test["result"] not in ("passed", "skipped") for test in record["tests"].values())
            self.log(f"{self.project.name}: {image.label}: {record['outcome']}, {len(record['tests'])} tests, {bad} bad")
        return read_json(file)


def page(project, numbers, series, found):
    """The answer as Markdown."""
    lines = [f"# {project.name}: Pharo {series} builds {numbers[0]} to {numbers[-1]}", ""]
    if not found:
        return "\n".join([*lines, "**Nothing new** between the two ends.", ""])
    kept = [entry for entry in found if entry["result"].get("new") or "skipped" in entry["result"]]
    for entry in kept:
        between, result = entry["between"], entry["result"]
        names = [f["name"] for f in result["new"]] if "new" in result else entry["findings"]
        head = f"**Build {entry['bad']} is the first with {many(names)}.**" if not between else \
            f"**{many(names).capitalize()} came between build {entry['good']} and build {entry['bad']}.** " \
            f"The project cannot tell in {', '.join(map(str, between))}."
        lines += [head, "", f"- Commit of the build: https://github.com/pharo-project/pharo/commit/{entry['commit']}"]
        if "skipped" in result:
            lines.append(f"- Not compared alone: {result['skipped']}")
        for group in result.get("groups", []):
            lines.append(f"- Cause ({group['confidence']}): {group['cause']}")
        lines += [*listed(names), f"- Report: [{folder(entry)}/report.md]({folder(entry)}/report.md)", ""]
    named = {finding["name"] for entry in kept for finding in entry["result"].get("new", [])}
    rest = [entry for entry in found if entry not in kept and not set(entry["findings"]) <= named]
    if rest:
        lines += ["**Not found again.** These failures are new between the two ends. The search led to two builds that, compared "
                  "alone, show nothing new. Such a failure changes from run to run.", ""]
        for entry in rest:
            lines += [*listed([name for name in entry["findings"] if name not in named], f", builds {entry['good']} and {entry['bad']}")]
        lines.append("")
    return "\n".join(lines)


def folder(entry):
    return f"{entry['good']}-{entry['bad']}"


def listed(names, more=""):
    return [f"- `{name}`{more}" for name in names[:10]] + ([f"- and {len(names) - 10} more{more}"] if len(names) > 10 else [])


def many(findings):
    return f"{len(findings)} new failure{'' if len(findings) == 1 else 's'}"
