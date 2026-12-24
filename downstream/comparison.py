"""One comparison: every project on both sides, with repeats, causes and scripts. It can stop and go on."""

import contextlib
import json
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from .compare import AT_LOAD, BAD, GOOD, class_of, compare, different_commits, facts
from .explain import CONFIRMED, GUESS, LIKELY, UNKNOWN, Cause, Explainer
from .finder import Finder, take_shown
from .imagediff import Catalogue, change_between
from .runner import COMPLETED, ONE_TEST_LIMIT, SCRIPT_LIMIT, SUITE
from .script import needs_tests, write_script
from .store import Problem, read_json, read_json_lines, write_json
from .used import PharoSources, packages_of

MANY_GROUPS = 5
MANY_SPIES = 3000
MANY_PROBES = 3
MANY_STEPS = 6
KEPT = ("name", "kind", "without", "with", "error")


class OldMirrors(Exception):
    """A project loaded from mirrors that must be brought up to date first. It holds them, and the first runs."""

    def __init__(self, mirrors, work, runs):
        super().__init__()
        self.mirrors = mirrors
        self.work = work
        self.runs = runs


class Comparison:
    def __init__(self, runner, image_a, image_b, folder, repeat=5, confirm=False, used=False, jobs=2, log=print):
        self.runner = runner
        self.store = runner.store
        self.images = (image_a, image_b)
        self.folder = folder
        self.repeat = repeat
        self.confirm = confirm
        self.used = used
        self.jobs = jobs
        self.log = log
        self.catalogue_lock = threading.Lock()
        self.refresh = False
        self.waiting = {}
        self.changed = set()

    @property
    def settings(self):
        """What must be the same for a stopped comparison to go on."""
        return {"without": self.images[0].as_json(), "with": self.images[1].as_json(), "repeat": self.repeat,
                "confirm": self.confirm, "used": self.used, "sandbox": self.runner.sandbox.kind}

    def open(self, chosen, refresh=True):
        """Lock the commits of the projects, or take those of the comparison that goes on."""
        file = self.folder / "comparison.json"
        old = read_json(file) if file.exists() else None
        if old and old["settings"] != self.settings:
            raise Problem(f"{self.folder} holds another comparison. Give another folder with --out, or delete it")
        commits = dict(old["commits"]) if old else {}
        projects = []
        self.refresh = refresh
        if refresh:
            mirrors = self.runner.mirrors
            mirrors.renew(mirrors.old([project for project, _ in chosen if not self.result_file(project).exists()]))
        for project, commit in chosen:
            known = commits.get(project.name)
            if commit and known and not known.startswith(commit):
                raise Problem(f"{self.folder} holds {project.name} at {known[:10]}. Give another folder with --out")
            project.lock(self.runner.mirrors, known or commit)
            commits[project.name] = project.commit
            projects.append(project)
        write_json(file, {"settings": self.settings, "commits": commits,
                          "started": old["started"] if old else time.strftime("%Y-%m-%d %H:%M")})
        return projects

    def run(self, projects):
        """Compare every project that has no result yet. Answer all the results, in the order of the projects."""
        mirrors = self.runner.mirrors
        try:
            with mirrors.steady():
                self.run_all(projects)
            if self.waiting:
                # Mirrors move only when no image loads, so these projects waited until the others were done.
                self.changed = mirrors.renew(sorted(set().union(*(found.mirrors for found, _ in self.waiting.values()))))
                self.refresh = False
                with mirrors.steady():
                    self.run_all(projects)
        finally:
            for _, folder in self.waiting.values():
                folder.close()
        return [read_json(self.result_file(p)) for p in projects if self.result_file(p).exists()]

    def run_all(self, projects):
        for image in self.images:
            self.runner.prepare(image)
        todo = [p for p in projects if not self.result_file(p).exists()]
        if len(todo) < len(projects):
            self.log(f"{len(projects) - len(todo)} of {len(projects)} projects are done already")
        pool = ThreadPoolExecutor(max(1, self.jobs))
        try:
            for project, future in [(p, pool.submit(self.compare_project, p)) for p in todo]:
                future.result()
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            self.runner.sandbox.stop_all()
            pool.shutdown()
            raise
        pool.shutdown()

    def result_file(self, project):
        return self.folder / "projects" / f"{project.name}.json"

    def compare_project(self, project):
        began = time.time()
        series = [image.series for image in self.images]
        result = {"project": project.name, "commit": project.commit, "web": project.web, "address": project.address}
        if not all(project.supports(s) for s in series):
            result["skipped"] = f"does not support Pharo {' and '.join(sorted(set(series)))}"
        else:
            try:
                found = self.compare_or_wait(project)
                if found is None:
                    return
                result.update(found)
            except Problem as problem:
                if self.runner.sandbox.stopping:
                    raise
                result["skipped"] = str(problem)
        result["seconds"] = round(time.time() - began)
        write_json(self.result_file(project), result)
        self.log(f"{project.name}: {one_line(result)} ({result['seconds']} s)")

    def compare_or_wait(self, project):
        """Answer the comparison, or None when the project must wait for its mirrors. It then keeps its folder."""
        old, folders = self.waiting.pop(project.name, (None, contextlib.ExitStack()))
        with folders:
            if old and not self.changed.intersection(old.mirrors):
                return self.compare_in(project, old.work, old.runs)
            work = folders.enter_context(self.store.work_folder())
            try:
                return self.compare_in(project, work)
            except OldMirrors as found:
                self.waiting[project.name] = found, folders.pop_all()
                self.log(f"{project.name}: waits, because it needs mirrors older than a day: {len(found.mirrors)}")

    # The runs

    def compare_in(self, project, work, first=None):
        """Compare in the folder `work`. `first` holds the first runs, when the project had to wait after them."""
        if not first:
            self.log(f"{project.name}: loading on both sides")
            first = self.together(lambda side: self.fresh(project, side, work), (0, 1))
            self.check_mirrors(project, work, first)
        records = [[first[0][0]], [first[1][0]]]
        loaded = [first[0][1], first[1][1]]
        verdict = compare(*records)
        if verdict["new"] or verdict["repaired"]:
            self.log(f"{project.name}: {len(verdict['new'])} new, {len(verdict['repaired'])} repaired; repeating")
            self.repeat_runs(project, work, records, loaded)
            verdict = compare(*records)
        first_a, first_b = records[0][0], records[1][0]
        result = {
            "counts": verdict["counts"],
            "vm": first_b.get("vm") or first_a.get("vm"),
            "pharo": [first_a.get("pharo"), first_b.get("pharo")],
            "dependencies": first_a["load"].get("commits", []),
            "differentDependencies": different_commits(first_a, first_b) if first_a["load"] and first_b["load"] else [],
            "conflicts": first_b["conflicts"] or first_a["conflicts"],
            "restarts": [sum(r["restarts"] for r in side) for side in records],
            **{kind: [strip(f) for f in verdict[kind]] for kind in ("new", "repaired", "unstable", "old")},
        }
        inventories = [image and read_json_lines(image.folder / "inventory.jsonl") for image in loaded]
        result["groups"] = self.explain(project, work, records, loaded, verdict["new"], inventories) if verdict["new"] else []
        result["uses"] = self.find_uses(project, (first_a, first_b), inventories)
        if result["uses"]:
            take_shown(result["uses"], result["groups"])
        if self.used and loaded[0]:
            try:
                result["used"] = self.compare_used(project, work, records, loaded)
            except Problem as problem:
                if self.runner.sandbox.stopping:
                    raise
                result["used"] = {"failed": str(problem)}
        return result

    def check_mirrors(self, project, work, first):
        """Stop when the project took a mirror that was not brought up to date, because nobody knew that it needs it.

        A load that fails does not say what it needs. An old mirror can be the reason, so then all of them count. The
        first runs are kept: when no mirror changes in the end, they are as good as new ones.
        """
        if self.refresh:
            old = self.runner.mirrors.old([project] if all(image for _, image in first) else None)
            if old:
                raise OldMirrors(old, work, first)

    def compare_used(self, project, work, records, loaded):
        """Load the change in the image that holds the project, and compare it with the new image that has both."""
        change = self.change_sources()
        self.log(f"{project.name}: loading the change in the used image")
        folder = work / "used"
        folder.mkdir()
        first, image = self.runner.update(loaded[0], project, records[0][0], change, folder)

        def test():
            record = {**first, "tests": {}, "background": list(first["background"]), "hits": []}
            return self.runner.test(image, project, record)

        used, fresh = [test() if image else first], records[1]
        found = compare(fresh, used)
        if image and (found["new"] or found["repaired"]):
            turns = range(1, self.repeat)
            used += self.together(lambda _: test(), turns)
            if loaded[1]:
                more = range(len(fresh), self.repeat)
                fresh = fresh + self.together(lambda _: self.again(project, 1, records[1][0], loaded[1]), more)
            found = compare(fresh, used)
        return {"outcome": used[0]["outcome"], "new": [strip(f) for f in found["new"]], "hidden": [strip(f) for f in found["repaired"]],
                "unstable": [strip(f) for f in found["unstable"]]}

    def change_sources(self):
        _, (_, after) = self.change()
        return PharoSources(self.store).change(*self.images, packages_of(after))

    @staticmethod
    def together(run, arguments):
        """Do the runs side by side. The sandbox limits how many images run at once."""
        if not arguments:
            return []
        with ThreadPoolExecutor(len(arguments)) as pool:
            return list(pool.map(run, arguments))

    def fresh(self, project, side, work, tests=True):
        """Load the project in a new image and run its tests. Answer the record, and the loaded image or None."""
        folder = work / f"{'ab'[side]}-{uuid.uuid4().hex[:8]}"
        folder.mkdir()
        if tests:
            return self.runner.run(self.images[side], project, folder)
        record, image = self.runner.load(self.images[side], project, folder)
        return {**record, "loadOnly": True}, image

    def again(self, project, side, first, loaded):
        """Run the tests once more in the image that is loaded already."""
        record = self.runner.new_record(self.images[side], project)
        record.update(load=first["load"], background=load_time(first["background"]), warnings=first["warnings"],
                      conflicts=first["conflicts"])
        return self.runner.test(loaded, project, record)

    def repeat_runs(self, project, work, records, loaded):
        """Run both sides again. One run loads the project anew, because a load can differ too.

        When the project does not load on a side, only the loads can be compared. Every run is then a load without tests.
        """
        turns = [(side, turn == 1) for turn in range(1, self.repeat) for side in (0, 1)]

        def run(turn):
            side, anew = turn
            if all(loaded) and not anew:
                return self.again(project, side, records[side][0], loaded[side])
            record, image = self.fresh(project, side, work, tests=all(loaded))
            if image:
                shutil.rmtree(image.folder, ignore_errors=True)
            return record

        first = (list(records[0]), list(records[1]))
        for (side, _), record in zip(turns, self.together(run, turns)):
            first[side].append(record)
        records[:] = first

    def find_uses(self, project, records, inventories):
        """Look at the code of the project for what the change took away. It runs nothing."""
        if not any(inventories):
            return None
        change, catalogues = self.change()
        return Finder(self.runner.mirrors, change, catalogues).find(
            project, [(record, lines) if lines else None for record, lines in zip(records, inventories)])

    # The causes

    def explain(self, project, work, records, loaded, findings, inventories=()):
        change, catalogues = self.change()
        inventory = Catalogue(next((lines for lines in reversed(inventories) if lines), []))
        for pharo in catalogues:
            inventory = inventory.without(inventory.packages.keys() & pharo.package_names)
        undeclared = next((r["load"]["undeclared"] for r in records[1] if r["load"]), [])
        explainer = Explainer(change, *catalogues, inventory, undeclared)
        groups = explainer.group(findings)
        done = []
        while len(done) < MANY_GROUPS:
            # A test can be run alone, so the groups that have one come first. They often explain the others.
            group = next((g for g in sorted(groups, key=lambda g: not g.tests) if g not in done), None)
            if group is None:
                break
            done.append(group)
            group.example = group.first
            if group.first["kind"] == "test":
                group.scope, group.only = self.narrow(project, group, records, loaded)
            elif needs_tests(group.first):
                group.only = None
            if group.cause.confidence in (GUESS, UNKNOWN) and loaded[1]:
                self.spy(project, group, explainer, loaded[1])
            if self.confirm:
                self.probe(project, work, group, explainer, groups)
            same = next((g for g in done[:-1] if g.cause.text == group.cause.text and self.same_cause(g, group)), None)
            if same:
                same.findings += group.findings
                groups.remove(group)
                done.remove(group)
        record = next((r for r in records[0] if r["load"]), records[0][0])
        for group in [g for g in done if g in groups]:
            self.add_script(project, record, group)
        groups.sort(key=lambda g: (-len(g.findings), g.first["name"]))
        return [self.group_json(group) for group in groups]

    @staticmethod
    def same_cause(one, other):
        """Whether two groups that name the same cause are one. Where it was tried, it must have worked for both."""
        return one.cause.confidence == other.cause.confidence != UNKNOWN and (
            one.cause.confidence == CONFIRMED or not one.tried and not other.tried)

    def add_script(self, project, record, group):
        labels = [image.label for image in self.images]
        group.script, text = write_script(project, record, group, labels, self.runner.test_limit)
        path = self.folder / "scripts" / group.script
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if self.confirm:
            one = group.first["kind"] == "test" and group.scope != "order"
            group.checked = self.check_script(project, path, ONE_TEST_LIMIT if one else SCRIPT_LIMIT)

    def group_json(self, group):
        return {"cause": group.cause.text, "confidence": group.cause.confidence,
                "otherCauses": [{"text": c.text, "confidence": c.confidence} for c in group.causes[1:6]],
                "count": len(group.findings), "example": strip(group.first), "tests": group.tests,
                "kinds": sorted({f["kind"] for f in group.findings}),
                "undeclared": [{"name": f["name"], "users": f["error"]["details"]["users"]}
                               for f in group.findings if f["kind"] == "undeclared"],
                "tried": group.tried,
                "script": group.script, "scope": group.scope, "scriptChecked": group.checked}

    def change(self):
        with self.catalogue_lock:
            if not hasattr(self, "_change"):
                prepared = [self.runner.prepare(image) for image in self.images]
                self._change = (change_between(self.store, *prepared, read_json_lines),
                                [Catalogue(read_json_lines(p.folder / "catalogue.jsonl")) for p in prepared])
            return self._change

    def narrow(self, project, group, records, loaded):
        """Find how little shows the failure: the test alone, the tests of its class, or only all of them in order.

        Answer the name of this scope, and the tests to run for it. None means all of them.
        """
        name = group.first["name"]
        if not all(loaded) or group.first["error"]["result"] == "missing":
            return "test", [name]
        siblings = [t for t in records[1][0]["tests"] if class_of(t) == class_of(name)]
        for scope, only in (("test", [name]), ("class", siblings)):
            def fails(side, only=only):
                record = self.runner.new_record(self.images[side], project)
                record["load"] = {"ms": 0}
                self.runner.test(loaded[side], project, record, only=only)
                return facts(record).get(("test", name), (None,))[0] == BAD
            if self.together(fails, (0, 1)) == [False, True]:
                return scope, only
        return "order", None

    def spy(self, project, group, explainer, loaded):
        """Run the failing test once more and see which of the methods that the change touches it goes through."""
        spies = explainer.spies()
        if group.first["kind"] != "test" or not 0 < len(spies) <= MANY_SPIES:
            return
        record = self.runner.new_record(self.images[1], project)
        record["load"] = {"ms": 0}
        self.runner.test(loaded, project, record, only=[group.first["name"]], spies=spies)
        group.causes += explainer.from_hits(record["hits"])
        group.causes += explainer.from_sends(group.first["error"])

    def probe(self, project, work, group, explainer, groups):
        """Put a part of the old image back, load again, and see whether the failure is gone.

        A change can take away two things that the same method needs. The second one shows only when the first one is
        back, so a new error with a likely cause of its own is followed.
        """
        for cause in [c for c in group.causes if c.probe][:MANY_PROBES]:
            causes = [cause]
            while len(causes) <= MANY_STEPS:
                folder = work / f"probe-{uuid.uuid4().hex[:8]}"
                folder.mkdir()
                probes = [part for c in causes for part in c.probe]
                record, image = self.runner.run(self.images[1], project, folder, probes=probes, only=group.only)
                state, error = state_in(record, group.first)
                valid = state is not None and not record["probeErrors"] and (record["outcome"] == COMPLETED or state == BAD)
                group.tried.append({"causes": [c.text for c in causes], "state": state, "error": error and error.get("text")})
                works = valid and state != BAD
                if works:
                    confirmed = Cause(together([c.text for c in causes]), CONFIRMED)
                    group.causes = [confirmed, *(c for c in group.causes if c is not cause)]
                    if group.only is not None:
                        record = self.again(project, 1, record, image)
                    self.share(record, group, explainer, groups)
                shutil.rmtree(folder, ignore_errors=True)
                if works:
                    return
                more = [c for c in explainer.causes(error or {}) if c.confidence == LIKELY and c.probe and c not in causes]
                if not valid or not more:
                    break
                causes.append(more[0])

    @staticmethod
    def share(record, group, explainer, groups):
        """Give the group every failure that its cause explains, and only those.

        `record` is a run of all the tests with the cause put back. A failure that is gone there belongs to the group.
        One of the group that is still there gets a group of its own.
        """
        if record["outcome"] != COMPLETED:
            return

        def gone(finding):
            return finding is group.first or state_in(record, finding)[0] == GOOD

        left = [f for f in group.findings if not gone(f)]
        group.findings = [f for f in group.findings if gone(f)]
        for other in [g for g in groups if g is not group and g.cause.confidence != CONFIRMED]:
            group.findings += [f for f in other.findings if gone(f)]
            other.findings = [f for f in other.findings if not gone(f)]
            if other.example not in other.findings:
                other.example = None
        groups[:] = [g for g in groups if g.findings] + explainer.group(left)

    def check_script(self, project, path, limit):
        """Run the script in both stock images. It must pass in the first and fail in the second.

        A script that cannot load the project says nothing about the failure: `loads` is then false.
        """
        (loaded_a, code_a), (loaded_b, code_b) = self.together(lambda image: self.runner.run_script(image, project, path, limit), self.images)
        loads = loaded_a and loaded_b
        return {"without": code_a, "with": code_b, "loads": loads, "shows": loads and code_a == 0 and code_b != 0}


def load_time(errors):
    return [e for e in errors if e["during"] in AT_LOAD]


def together(texts):
    """One sentence for several parts of the change, such as `the change removes A and removes B`."""
    texts = texts[:1] + [text.removeprefix("the change ") for text in texts[1:]]
    return " and ".join(texts) if len(texts) < 3 else "; ".join(texts)


def state_in(record, finding):
    """Answer the state of a finding in one more run, and its error. What is not listed in a finished run is good."""
    kind = finding["kind"]
    state, error = facts(record).get((kind, finding["name"]), (None, None))
    if state is None and record["load"] and (kind != "test" or finding["name"].endswith(SUITE)):
        state = GOOD
    return state, error


def strip(finding, frames=12):
    """A finding as it is written down: with the top of the stack only."""
    kept = {k: v for k, v in finding.items() if k in KEPT}
    if kept.get("error"):
        kept["error"] = {**kept["error"], "stack": (kept["error"].get("stack") or [])[:frames]}
    return json.loads(json.dumps(kept))


def one_line(result):
    if "skipped" in result:
        return f"skipped: {result['skipped']}"
    counts = result["counts"]["with"]
    parts = [f"{counts['tests']} tests" if counts["tests"] else counts["outcome"]]
    parts += [f"{len(result[k])} {k}" for k in ("new", "repaired", "unstable") if result[k]]
    parts += said_uses(result)
    return ", ".join(parts if len(parts) > 1 else [*parts, "nothing new"])


def said_uses(result):
    count = sum(len(thing["places"]) for thing in (result.get("uses") or {"gone": []})["gone"])
    return [f"{count} uses of what is gone or changed"] if count else []


def default_folder(image_a, image_b):
    """Name both images. Two files can have one name, so the name of a file has a part of its key too."""
    names = [f"{image.series}-{image.build}" if image.build else f"{image.label}-{image.key[-8:]}" for image in (image_a, image_b)]
    return "--".join("".join(c if c.isalnum() or c in ".-" else "-" for c in name) for name in names)

