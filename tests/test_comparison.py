"""How a comparison confirms a cause, with a runner that starts no image."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from downstream.comparison import Comparison
from downstream.explain import CONFIRMED, Explainer, LIKELY, UNKNOWN
from downstream.imagediff import Change, difference
from tests.builders import catalogue, cls, error, method, record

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
