import unittest

from downstream.compare import compare, different_commits, normal, signature
from tests.builders import error, record

T = "FooTest>>#testBar"


def verdicts(a, b):
    result = compare(a, b)
    return {kind: [f["name"] for f in result[kind]] for kind in ("new", "repaired", "unstable", "old") if result[kind]}


class CompareTest(unittest.TestCase):

    def test_good_before_and_bad_after_is_new(self):
        self.assertEqual(verdicts([record({T: "passed"})], [record({T: error()})]), {"new": [T]})

    def test_bad_on_both_sides_is_not_new(self):
        self.assertEqual(verdicts([record({T: error()})], [record({T: error()})]), {"old": [T]})

    def test_repaired(self):
        self.assertEqual(verdicts([record({T: error()})], [record({T: "passed"})]), {"repaired": [T]})

    def test_one_other_run_makes_it_unstable(self):
        good, bad = record({T: "passed"}), record({T: error()})
        self.assertEqual(verdicts([good, good, good], [bad, bad, good]), {"unstable": [T]})
        self.assertEqual(verdicts([good, bad], [bad, bad]), {"unstable": [T]})

    def test_counts_of_an_unstable_test(self):
        good, bad = record({T: "passed"}), record({T: error()})
        found = compare([good, good, good], [bad, bad, good])["unstable"][0]
        self.assertEqual((found["without"], found["with"]), ("0/3", "2/3"))

    def test_a_test_that_is_gone_is_new(self):
        found = compare([record({T: "passed"})], [record({})])["new"][0]
        self.assertEqual((found["name"], found["error"]["result"]), (T, "missing"))

    def test_a_new_test_that_fails_is_not_compared(self):
        self.assertEqual(verdicts([record({})], [record({T: error()})]), {})

    def test_skipped_on_one_side_says_nothing(self):
        self.assertEqual(verdicts([record({T: "skipped"})], [record({T: error()})]), {})

    def test_a_suite_that_cannot_be_made_stands_for_its_tests(self):
        """Its tests are gone on one side, and the class has no error of its own on the other."""
        suite = error("Account did not understand #total")
        found = compare([record({T: "passed", "FooTest(BarTest)>>#testBaz": "passed", "OtherTest>>#testA": "passed"})],
                        [record({"FooTest (suite)": suite})])["new"]
        self.assertEqual([(f["name"], f["error"]["result"]) for f in found], [("FooTest (suite)", "error"), ("OtherTest>>#testA", "missing")])
        self.assertEqual(found[0]["error"]["text"], "Account did not understand #total")

    def test_a_suite_that_fails_after_its_tests_is_new(self):
        self.assertEqual(verdicts([record({T: "passed"})], [record({T: "passed", "FooTest (suite)": error()})]), {"new": ["FooTest (suite)"]})

    def test_a_load_without_tests_says_nothing_about_them(self):
        failed = record(loaded=False, outcome="load-error", error=error("gone"))
        only_loaded = record(loadOnly=True)
        found = compare([record({T: error()}), only_loaded, only_loaded], [failed] * 3)
        self.assertEqual([(f["kind"], f["without"], f["with"]) for f in found["new"]], [("load", "0/3", "3/3")])
        self.assertEqual(found["unstable"], [])

    def test_load_error(self):
        failed = record(loaded=False, outcome="load-error", error=error("gone"))
        found = compare([record({T: "passed"})], [failed])
        self.assertEqual([(f["kind"], f["error"]["result"]) for f in found["new"]], [("load", "load-error")])

    def test_a_run_that_ends_early_loses_no_tests(self):
        """What did not run because the image ended is not a missing test."""
        ended = record({}, outcome="exited", error=error("exit"))
        found = compare([record({T: "passed"})], [ended])
        self.assertEqual([f["kind"] for f in found["new"]], ["run"])

    def test_background_error(self):
        bad = record({T: "passed"}, background=[{**error("Message not understood: Foo >> #bar"), "during": "between tests"}])
        self.assertEqual([f["kind"] for f in compare([record({T: "passed"})], [bad])["new"]], ["background"])

    def test_undeclared_variable(self):
        bad = record({}, undeclared=[{"name": "Gone", "users": ["Foo>>bar"]}])
        self.assertEqual(verdicts([record({})], [bad]), {"new": ["Gone"]})

    def test_the_same_error_with_other_numbers_is_the_same(self):
        self.assertEqual(normal("process 17 at 0x7f12"), normal("process 9 at 0x88"))
        self.assertEqual(signature(error("port 80", stack=["Error>>signal", "Foo>>bar"])),
                         signature(error("port 81", stack=["Foo>>bar"])))

    def test_different_commits(self):
        def side(commit):
            made = record()
            made["load"]["commits"] = [{"name": "A", "commit": commit}, {"name": "B", "commit": "1"}]
            return made
        self.assertEqual(different_commits(side("1"), side("2")), [{"name": "A", "without": "1", "with": "2"}])
