import unittest

from downstream.bisect import Bisection, first_bad, page
from downstream.compare import BAD, GOOD
from downstream.projects import Project
from tests.builders import error, record


class FirstBadTest(unittest.TestCase):

    def search(self, builds, breaks, silent=()):
        asked = []

        def state(build):
            asked.append(build)
            return None if build in silent else BAD if build >= breaks else GOOD
        return first_bad(builds, state), asked

    def test_every_place(self):
        builds = [n for n in range(160, 181) if n not in (163, 172)]
        for breaks in builds[1:]:
            with self.subTest(breaks):
                (good, bad), asked = self.search(builds, breaks)
                self.assertEqual((builds.index(good) + 1, bad), (builds.index(bad), breaks))
                self.assertLessEqual(len(asked), 5)

    def test_two_builds_need_no_run(self):
        self.assertEqual(self.search([1, 2], 2), ((1, 2), []))

    def test_a_build_that_cannot_tell_is_passed_over(self):
        self.assertEqual(self.search(range(1, 10), 7, silent=(5, 4))[0], (6, 7))
        self.assertEqual(self.search(range(1, 10), 6, silent=(5, 4))[0], (3, 6))


class StateTest(unittest.TestCase):

    def state(self, made, kind="test", result="error"):
        search = Bisection(None, None, [1, 2], "15", None, None, None)
        search.record = lambda build: made
        return search.state(1, {"kind": kind, "name": {"load": "P", "test": "T>>#testA"}.get(kind, "Gone"), "error": error(result=result)})

    def test_states(self):
        failed = record(loaded=False, outcome="load-error", error=error("x"))
        self.assertEqual(self.state(record({"T>>#testA": "passed"})), GOOD)
        self.assertEqual(self.state(record({"T>>#testA": error()})), BAD)
        self.assertIsNone(self.state(record({"T>>#testA": "skipped"})))
        self.assertIsNone(self.state(failed))
        self.assertIsNone(self.state(record({}, outcome="crash", error=error("x"))))
        self.assertEqual(self.state(record({}), result="missing"), BAD)
        self.assertEqual(self.state(failed, "load"), BAD)
        self.assertEqual(self.state(record({}), "load"), GOOD)
        self.assertEqual(self.state(record({}), "undeclared"), GOOD)

    def test_page(self):
        project = Project("Bloc", "github://o/b/src", "Bloc", [])
        group = {"confidence": "likely", "cause": "the change removes `x`"}
        found = [{"good": 170, "bad": 171, "between": [], "commit": "c04", "findings": ["T>>#testA"],
                  "result": {"new": [{"name": "T>>#testA"}, {"name": "T>>#testB"}], "groups": [group]}},
                 {"good": 171, "bad": 172, "between": [], "commit": "c05", "findings": ["T>>#testB"], "result": {"new": []}}]
        text = page(project, [160, 170, 171, 180], "15", found)
        self.assertIn("**Build 171 is the first with 2 new failures.**", text)
        self.assertNotIn("172", text)
        self.assertNotIn("Not found again", text)
        self.assertIn("Cause (likely): the change removes `x`", text)
        self.assertIn("Nothing new", page(project, [160, 180], "15", []))

    def test_what_is_not_found_again_comes_last(self):
        project = Project("Bloc", "github://o/b/src", "Bloc", [])
        found = [{"good": 171, "bad": 172, "between": [], "commit": "c05", "findings": ["T>>#testB"], "result": {"new": []}}]
        text = page(project, [160, 171, 172, 180], "15", found)
        self.assertNotIn("is the first with", text)
        self.assertIn("**Not found again.**", text)
        self.assertIn("- `T>>#testB`, builds 171 and 172", text)


if __name__ == "__main__":
    unittest.main()
