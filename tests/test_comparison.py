"""How a comparison confirms a cause, with a runner that starts no image."""

import contextlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from downstream.builds import Image
from downstream.compare import compare
from downstream.comparison import Comparison, default_folder
from downstream.explain import CONFIRMED, Explainer, LIKELY, UNKNOWN
from downstream.imagediff import Change, difference
from downstream.projects import Project
from downstream.store import Problem, Store
from tests.builders import catalogue, cls, error, method, record

FAILED = {**record(loaded=False, outcome="load-error", error=error("gone")), "conflicts": []}
CLASSES = [cls("Node"), cls("Account")]
OLD = [{"kind": "global", "name": n, "class": "Node class", "alias": "Node"} for n in ("OldA", "OldB")]
USED = [{"name": n, "users": ["Reader>>read"]} for n in ("OldA", "OldB")]


def undeclared(name):
    return error(f"Attempt to read undeclared variable {name}", "UndeclaredVariableRead", stack=["Reader>>read"])


class FakeRunner:
    """`behaves(names put back, tests or None)` answers the tests of a run with the change."""

    test_limit = 30

    def __init__(self, behaves):
        self.store = None
        self.behaves = behaves
        self.runs = []

    def new_record(self, image, project):
        return record({}, probeErrors=[], hits=[])

    def run(self, image, project, folder, probes=(), only=None):
        back = [p.get("name") or p["source"].split("\n")[0] for p in probes]
        made = self.new_record(image, project)
        made["load"]["undeclared"] = [v for v in USED if v["name"] not in back]
        return self.test(SimpleNamespace(back=back, folder=folder), project, made, only), SimpleNamespace(back=back, folder=folder)

    def test(self, image, project, made, only=None, spies=()):
        self.runs.append((image.back, only))
        tests = self.behaves(image.back, only)
        made["tests"] = {name: t if isinstance(t, dict) else {"result": t} for name, t in tests.items() if only is None or name in only}
        return made


class RepeatTest(unittest.TestCase):

    def test_a_load_that_fails_is_repeated_as_often_as_a_test(self):
        """The side that loads runs its tests once: what is compared is the load."""
        runs = []

        class Loads(FakeRunner):
            def load(self, image, project, folder):
                runs.append(image.label)
                return (record(), SimpleNamespace(folder=folder)) if image.label == "old" else (FAILED, None)

        with tempfile.TemporaryDirectory() as folder:
            images = [SimpleNamespace(label=label) for label in ("old", "new")]
            made = Comparison(Loads(None), *images, Path(folder), repeat=4, log=lambda _: None)
            records, loaded = [[record({"T>>#a": "passed"})], [FAILED]], [images[0], None]
            made.repeat_runs(None, Path(folder), records, loaded)
            found = compare(*records)
        self.assertEqual(sorted(runs), ["new"] * 3 + ["old"] * 3)
        self.assertEqual([(f["kind"], f["without"], f["with"]) for f in found["new"]], [("load", "0/4", "4/4")])
        self.assertEqual(found["unstable"], [])


class OldMirrorTest(unittest.TestCase):
    """A project whose load takes, or can have needed, a mirror that nobody brought up to date."""

    def run_with(self, loads, refresh=True, changed=("dependency",)):
        """Answer what happened, in order. `loads(up to date)` says whether the project loads."""
        said = []
        state = {"old": ["dependency"]}

        class Runs(FakeRunner):
            mirrors = SimpleNamespace(
                ensure=lambda *_: None, commit=lambda *_: "c", steady=contextlib.nullcontext,
                old=lambda projects=None: [] if projects and not said else state["old"],
                renew=lambda paths: paths and (said.append(f"renew {paths[0]}"), state.update(old=[]), set(changed))[-1])

            def prepare(self, image):
                pass

            def run(self, image, project, folder, **options):
                said.append(f"load {image.label}")
                good = loads(not state["old"])
                return (record({"T>>#a": "passed"}, restarts=0), image) if good else ({**FAILED, "restarts": 0}, None)

        with tempfile.TemporaryDirectory() as folder:
            runner = Runs(None)
            runner.store, runner.sandbox = Store(folder), SimpleNamespace(kind="container", stopping=False)
            images = [Image(label, label, Path(folder), "15") for label in ("a", "a")]
            made = Comparison(runner, *images, Path(folder) / "out", log=lambda _: None)
            [result] = made.run(made.open([(Project("P", "github://o/p:main", "P", []), None)], refresh=refresh))
            self.assertEqual(runner.store.abandoned() + list(runner.store.folder("work").iterdir()), [])
        return said, result["counts"]["with"]["outcome"]

    def test_it_is_compared_again_with_new_mirrors(self):
        both = ["load a", "load a"]
        self.assertEqual(self.run_with(lambda new: True), ([*both, "renew dependency", *both], "completed"))
        self.assertEqual(self.run_with(lambda new: new), ([*both, "renew dependency", *both], "completed"))
        self.assertEqual(self.run_with(lambda new: False), ([*both, "renew dependency", *both], "load-error"))

    def test_the_first_runs_count_when_no_mirror_changes(self):
        """Its repository is gone, the machine is offline, another comparison uses it, or it has nothing new."""
        for loads, outcome in ((True, "completed"), (False, "load-error")):
            self.assertEqual(self.run_with(lambda new: loads, changed=()), (["load a", "load a", "renew dependency"], outcome))

    def test_not_when_the_mirrors_must_stay(self):
        self.assertEqual(self.run_with(lambda new: new, refresh=False), (["load a", "load a"], "load-error"))


class ScriptCheckTest(unittest.TestCase):

    def check(self, without, with_change):
        """Each side answers whether the project loads, and the exit code."""
        runner = SimpleNamespace(store=None, run_script=lambda image, *_: {"old": without, "new": with_change}[image])
        return Comparison(runner, "old", "new", Path()).check_script(None, None, 1)

    def test_it_shows_the_failure(self):
        self.assertTrue(self.check((True, 0), (True, 1))["shows"])
        self.assertTrue(self.check((True, 0), (True, None))["shows"])
        self.assertFalse(self.check((True, 0), (True, 0))["shows"])

    def test_a_script_that_does_not_load_shows_nothing(self):
        for sides in (((False, 1), (False, 1)), ((True, 0), (False, 1))):
            checked = self.check(*sides)
            self.assertEqual((checked["loads"], checked["shows"]), (False, False))


class OpenTest(unittest.TestCase):

    def test_a_changed_image_is_another_comparison(self):
        def images(key):
            return [Image("15-170", "Pharo 15 build 170", Path(), "15", build=170), Image(key, "new", Path(), "15")]
        runner = SimpleNamespace(store=None, sandbox=SimpleNamespace(kind="container"), mirrors=None)
        old, changed = images("folder-aaaaaaaaaaaa"), images("folder-bbbbbbbbbbbb")
        with tempfile.TemporaryDirectory() as folder:
            Comparison(runner, *old, Path(folder)).open([], refresh=False)
            Comparison(runner, *old, Path(folder)).open([], refresh=False)
            with self.assertRaisesRegex(Problem, "holds another comparison"):
                Comparison(runner, *changed, Path(folder)).open([], refresh=False)
        self.assertEqual(default_folder(*old), "15-170--new-aaaaaaaa")
        self.assertEqual(default_folder(*changed), "15-170--new-bbbbbbbb")


class ProbeTest(unittest.TestCase):

    def explain(self, behaves, scope="test", confirm=True):
        """Explain what fails when nothing is put back."""
        a = catalogue(*CLASSES, *OLD, method("Account", "total"), method("Account", "size"))
        b = catalogue(*CLASSES)
        undeclared_now = USED if any("undeclared" in (t.get("text") or "") for t in behaves([], None).values() if isinstance(t, dict)) else []
        findings = [{"kind": "test", "name": n, "error": t, "without": "0/5", "with": "5/5"}
                    for n, t in behaves([], None).items() if isinstance(t, dict)]
        findings += [{"kind": "undeclared", "name": v["name"], "without": "0/5", "with": "5/5",
                      "error": error("x", stack=v["users"], users=v["users"])} for v in undeclared_now]
        self.runner = FakeRunner(behaves)
        image = SimpleNamespace(label="an image")
        with tempfile.TemporaryDirectory() as folder:
            made = Comparison(self.runner, image, image, Path(folder), confirm=confirm)
            explainer = Explainer(Change(difference(a, b)), a, b, catalogue(), undeclared_now)
            only = {"test": lambda g: [g.first["name"]], "order": lambda g: None}[scope]
            loaded = SimpleNamespace(back=[], folder=Path(folder))
            records = ([record({}, undeclared=[])], [record({}, undeclared=undeclared_now)])
            with mock.patch.multiple(
                    made, change=lambda: (None, (a, b)), narrow=lambda p, group, r, l: (scope, only(group)),
                    spy=lambda *_: None, check_script=lambda *_: None), \
                    mock.patch("downstream.comparison.Explainer", lambda *_: explainer), \
                    mock.patch("downstream.comparison.write_script", lambda *_: ("a.st", "")):
                return made.explain(SimpleNamespace(name="P"), Path(folder), records, [None, loaded], findings)

    def test_a_test_that_needs_two_names_back_and_the_names(self):
        def behaves(back, only):
            missing = [n for n in ("OldA", "OldB") if n not in back]
            return {"T>>#testRead": undeclared(missing[0]) if missing else "passed"}
        [group] = self.explain(behaves)
        self.assertEqual((group["confidence"], group["count"]), (CONFIRMED, 3))
        self.assertIn("`OldA`", group["cause"])
        self.assertIn("`OldB`", group["cause"])

    def test_a_test_that_fails_only_after_others_is_tried_after_them(self):
        def behaves(back, only):
            return {"T>>#testFirst": "passed", "T>>#testRead": undeclared("OldA") if only is None else "passed"}
        groups = self.explain(behaves, scope="order")
        self.assertEqual(groups[0]["confidence"], LIKELY)
        self.assertEqual({only for _, only in self.runner.runs}, {None})

    def test_other_errors_of_the_same_cause_join_it(self):
        def behaves(back, only):
            gone = error("", "MessageNotUnderstood", selector="total", receiver="Account")
            return {"T>>#testA": "passed" if "total" in back else gone,
                    "T>>#testB": "passed" if "total" in back else error("expected 3 but was 4"),
                    "T>>#testC": error("something else")}
        joined, other = self.explain(behaves)
        self.assertEqual((joined["confidence"], joined["tests"]), (CONFIRMED, ["T>>#testA", "T>>#testB"]))
        self.assertEqual((other["confidence"], other["tests"]), (UNKNOWN, ["T>>#testC"]))

    def test_a_failure_that_stays_leaves_the_group(self):
        def behaves(back, only):
            gone = error("", "MessageNotUnderstood", selector="total", receiver="Account")
            return {"T>>#testA": "passed" if "total" in back else gone, "T>>#testB": gone}
        groups = self.explain(behaves)
        self.assertEqual([(g["confidence"], g["tests"]) for g in groups],
                         [(CONFIRMED, ["T>>#testA"]), (LIKELY, ["T>>#testB"])])


if __name__ == "__main__":
    unittest.main()
