import unittest

from downstream.explain import GUESS, LIKELY, UNKNOWN, Explainer
from downstream.imagediff import Change, difference
from tests.builders import catalogue, cls, error, method


def explainer(before, after, project=(), undeclared=()):
    a, b = catalogue(*before), catalogue(*after)
    own = catalogue(*project)
    return Explainer(Change(difference(a, b)), a, b, own, undeclared)


def finding(name, failure, kind="test"):
    return {"kind": kind, "name": name, "error": failure}


class DifferenceTest(unittest.TestCase):

    def test_renamed_class(self):
        methods = ("add:", "size", "entries", "isEmpty")
        a = catalogue(cls("Ledger"), *(method("Ledger", m) for m in methods))
        b = catalogue(cls("Book"), *(method("Book", m) for m in methods))
        self.assertEqual(difference(a, b)["removedClasses"][0]["renamed"], "Book")

    def test_renamed_method(self):
        source = "\n\t^ self entries collect: [ :each | each amount ]"
        a = catalogue(cls("Ledger"), method("Ledger", "amounts", "amounts" + source))
        b = catalogue(cls("Ledger"), method("Ledger", "values", "values" + source))
        self.assertEqual(difference(a, b)["removedMethods"][0]["renamed"], "values")

    def test_changed_method_keeps_both_sources(self):
        a = catalogue(cls("Rate"), method("Rate", "percent", "percent ^ 20"))
        b = catalogue(cls("Rate"), method("Rate", "percent", "percent ^ 25"))
        changed = difference(a, b)["changedMethods"][0]
        self.assertEqual((changed["before"], changed["source"]), ("percent ^ 20", "percent ^ 25"))

    def test_no_difference(self):
        a = catalogue(cls("Rate"), method("Rate", "percent"))
        self.assertTrue(Change(difference(a, a)).is_empty)


class ExplainerTest(unittest.TestCase):

    def cause(self, explained, failure):
        causes = explained.causes(failure)
        return (causes[0].confidence, causes[0].text) if causes else None

    def test_removed_method_of_a_superclass(self):
        classes = [cls("Account"), cls("Savings", "Account")]
        explained = explainer([*classes, method("Account", "total")], classes)
        failure = error("Message not understood: Savings >> #total", "MessageNotUnderstood", selector="total", receiver="Savings")
        self.assertEqual(self.cause(explained, failure), (LIKELY, "the change removes the method `Account>>#total`"))

    def test_a_message_that_was_never_understood_is_not_the_change(self):
        explained = explainer([cls("Account"), cls("Other"), method("Other", "total")], [cls("Account"), cls("Other")])
        failure = error("", "MessageNotUnderstood", selector="total", receiver="Account")
        self.assertIsNone(self.cause(explained, failure))

    def test_removed_class_variable(self):
        users = [{"name": "Loop", "users": ["Driver>>ensureLoop"]}]
        explained = explainer([cls("Driver", classVariables=["Loop"])], [cls("Driver")], undeclared=users)
        failure = error("Attempt to read undeclared variable Loop", stack=["Driver>>ensureLoop"])
        confidence, text = self.cause(explained, failure)
        self.assertEqual((confidence, text), (LIKELY, "the change removes the class variable `Loop` of `Driver`"))
        self.assertEqual(explained.causes(failure)[0].probe, [{"kind": "classVariable", "class": "Driver", "name": "Loop"}])

    def test_removed_alias(self):
        used = [{"name": n, "users": ["Reader>>read"]} for n in ("OldNode", "OldPragma")]
        old = [{"kind": "global", "name": n, "class": f"{c} class", "alias": c} for n, c in (("OldNode", "Node"), ("OldPragma", "Pragma"))]
        classes = [cls("Node"), cls("Pragma")]
        explained = explainer([*classes, *old], classes, undeclared=used)
        failure = error("Attempt to read undeclared variable OldPragma", stack=["Reader>>read"])
        self.assertEqual([c.text for c in explained.causes(failure)],
                         ["the change removes the name `OldPragma`, which was another name of the class `Pragma`"])
        self.assertEqual(explained.causes(failure)[0].probe, [{"kind": "alias", "name": "OldPragma", "target": "Pragma"}])

    def test_added_method_that_the_project_overrides(self):
        before = [cls("Document"), method("Document", "printed", "printed ^ self title")]
        after = [cls("Document"), method("Document", "printed", "printed ^ self summary"), method("Document", "summary")]
        explained = explainer(before, after, [cls("Letter", "Document"), method("Letter", "summary")])
        failure = error("", stack=["String>>,", "Document>>printed", "LetterTest>>testPrinted"])
        confidence, text = self.cause(explained, failure)
        self.assertEqual(confidence, LIKELY)
        self.assertIn("`Letter>>#summary`, which now takes its place", text)
        self.assertEqual(explained.causes(failure)[0].probe,
                         [{"kind": "method", "class": "Document", "protocol": "accessing", "source": "printed ^ self title"},
                          {"kind": "without", "class": "Document", "selector": "summary"}])

    def test_a_rewritten_method_on_the_stack_is_a_guess(self):
        explained = explainer([cls("Rate"), method("Rate", "percent", "percent ^ 20")],
                              [cls("Rate"), method("Rate", "percent", "percent ^ 25")])
        self.assertEqual(self.cause(explained, error("", stack=["Rate>>percent"])),
                         (GUESS, "the change rewrites `Rate>>#percent`, which is on the stack of the error"))

    def test_the_same_cause_is_one_group(self):
        classes = [cls("Account")]
        explained = explainer([*classes, method("Account", "total")], classes)
        failures = [finding(f"T>>#test{n}", error(str(n), "MessageNotUnderstood", stack=[f"T>>test{n}"],
                                                  selector="total", receiver="Account")) for n in range(60)]
        groups = explained.group([*failures, finding("T>>#testOther", error("something else"))])
        self.assertEqual([len(g.findings) for g in groups], [60, 1])
        self.assertEqual(groups[1].cause.confidence, UNKNOWN)

    def test_the_example_is_a_test_that_can_be_run(self):
        explained = explainer([], [])
        gone = finding("Loop", error("x"), "undeclared")
        test = finding("T>>#testLoop", error("x"))
        self.assertEqual(explained.group([gone, test])[0].first, test)
