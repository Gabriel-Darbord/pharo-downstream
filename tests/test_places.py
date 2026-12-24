"""From a use to the report: the link to its line, one cause told once, the loads that are kept, and the page."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from downstream.finder import Finder, take_shown
from downstream.imagediff import Change, difference
from downstream.inventory import Inventories
from downstream.mirrors import Mirrors
from downstream.places import Places, position
from downstream.projects import Project
from downstream.quick import QuickLook
from downstream.report import markdown
from tests import test_parts
from tests.builders import catalogue, cls, method

FILES = {
    "src/Mine/Reader.class.st": """\"
I read
\"
Class {
\t#name : #Reader,
\t#superclass : #Object
}

{ #category : #reading }
Reader >> read [
\t^ context
\t\tnames
]

{ #category : #reading }
Reader >> read: aStream to: another [
\t^ aStream names
]

{ #category : #reading }
Reader >> + "a comment: here" other [
\t^ other
]

{ #category : #creation }
Reader class >> read [
\t^ self new names
]
""",
    "src/Mine/Context.extension.st": "Extension { #name : #Context }\n\n{ #category : #'*Mine' }\nContext >> twice [\n\t^ 2\n]\n",
    "old/Mine-Old.package/Reader.class/instance/at.put..st": "reading\nat: a put: b\n\t^ b names",
    "old/Mine-Old.package/Reader.class/class/make.st": "making\nmake\n\t^ self names",
    "old/Mine-Old.package/Reader.class/properties.json": "{}",
}


class WithMirror(test_parts.WithStore):
    """A mirror of a small repository."""

    def setUp(self):
        super().setUp()
        self.mirrors = Mirrors(self.store, lambda _: None)
        self.origin = self.store.folder("origin")
        for name, text in FILES.items():
            path = self.origin / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        test_parts.RenewTest.git("init", "--quiet", "--initial-branch=main", self.origin)
        test_parts.RenewTest.git("-C", self.origin, "add", ".")
        test_parts.RenewTest.git("-C", self.origin, "commit", "--quiet", "-m", "x")
        self.path = self.mirrors.path("github.com", "o", "p")
        test_parts.RenewTest.git("clone", "--quiet", "--mirror", self.origin, self.path)
        self.project = Project("P", "github://o/p:main/src", "P", [])
        self.project.commit = self.mirrors.commit(self.path)


class PlacesTest(WithMirror):

    def setUp(self):
        super().setUp()
        self.places = Places(self.mirrors, "https://github.com/o/p.git", self.project.commit)

    def assertAt(self, wanted, *use):
        path, line = self.places.find(*use)
        self.assertEqual((path, FILES[path].split("\n")[line - 1]), wanted)

    def test_a_tonel_file(self):
        reader = "src/Mine/Reader.class.st"
        self.assertAt((reader, "\t\tnames"), "Mine", "Reader", "read", 3)
        self.assertAt((reader, "\t^ aStream names"), "Mine", "Reader", "read:to:", 2)
        self.assertAt((reader, "\t^ other"), "Mine", "Reader", "+", 2)
        self.assertAt((reader, "\t^ self new names"), "Mine", "Reader class", "read", 2)
        self.assertAt((reader, "Class {"), "Mine", "Reader", None, 1)
        self.assertAt(("src/Mine/Context.extension.st", "Context >> twice ["), "Mine", "Context", "twice", 1)

    def test_a_file_tree(self):
        folder = "old/Mine-Old.package/Reader.class/"
        self.assertAt((folder + "instance/at.put..st", "\t^ b names"), "Mine-Old", "Reader", "at:put:", 2)
        self.assertAt((folder + "class/make.st", "\t^ self names"), "Mine-Old", "Reader class", "make", 2)

    def test_what_is_not_there(self):
        self.assertIsNone(self.places.find("Mine", "Reader", "write", 1))
        self.assertIsNone(self.places.find("Other", "Reader", "read", 1))
        self.assertIsNone(position("Reader >> reader [", "Reader", "read"))

    def test_a_header_with_a_blank_after_it(self):
        self.assertEqual(position("Reader >> read [ \n\t^ 1 ]", "Reader", "read"), 0)
        self.assertEqual(position("Reader >> read [\r\n\t^ 1 ]", "Reader", "read"), 0)

    def test_the_link(self):
        self.assertEqual(self.places.link("Mine", "Reader", "read", 3),
                         f"https://github.com/o/p/blob/{self.project.commit}/src/Mine/Reader.class.st#L12")
        self.assertIsNone(self.places.link("Mine", "Reader", "write", 3))

    def test_an_address_that_is_no_repository(self):
        for address in ("https://example.org/o/p", "https://github.com/../p", "file:///tmp/p", ""):
            places = Places(self.mirrors, address, self.project.commit)
            self.assertEqual((places.web, places.link("Mine", "Reader", "read", 1)), ("", None))


PHARO = [cls("Context", None), method("Context", "names")]
CODE = [{"kind": "package", "name": "Mine", "repository": "file:///mirrors/github.com/o/p.git"}, cls("Reader", package="Mine"),
        method("Reader", "read", package="Mine", receivers=[["instance", "Context"]],
               uses=[{"use": "send", "selector": "names", "receiver": 0, "line": 3}])]


def loaded(**more):
    return {"outcome": "completed", "load": {"commits": [{"url": "file:///mirrors/github.com/o/p.git", "commit": "", **more}]}}


class FinderTest(WithMirror):

    def find(self, *more, before=(), after=()):
        a, b = catalogue(*PHARO, *before), catalogue(PHARO[0], *after)
        return Finder(self.mirrors, Change(difference(a, b)), (a, b)).find(
            self.project, [(loaded(commit=self.project.commit), [*CODE, *more]), None])

    def test_a_use_and_its_place(self):
        found = self.find()
        [thing] = found["gone"]
        [place] = thing["places"]
        self.assertEqual((thing["change"], place["method"], place["repository"], place["loaded"]),
                         ("the change removes the method `Context>>#names`", "Reader>>#read", "https://github.com/o/p", True))
        self.assertTrue(place["link"].endswith("Reader.class.st#L12"))
        self.assertEqual((found["deprecated"], found["possible"], found["unread"]), ([], {"count": 0, "names": {}}, []))

    def test_what_could_not_be_read_is_told(self):
        found = self.find(method("Reader", "write", package="Mine", usesError="boom"))
        self.assertEqual(found["unread"], ["Reader>>#write"])

    def test_no_load_no_uses(self):
        a, b = catalogue(*PHARO), catalogue(PHARO[0])
        self.assertIsNone(Finder(self.mirrors, Change(difference(a, b)), (a, b)).find(self.project, [None, None]))

    def test_a_cause_that_a_failure_shows_is_told_once(self):
        def left(**group):
            uses = copy.deepcopy(found)
            group = {"cause": "", "confidence": "confirmed", "undeclared": [], **group}
            take_shown(uses, [group])
            return len(uses["gone"]), len(group["uses"])
        found = self.find()
        cause = "the change removes the method `Context>>#names`"
        self.assertEqual(left(cause=cause), (0, 1))
        self.assertEqual(left(cause=f"{cause} and the class `Old`"), (0, 1))
        self.assertEqual(left(cause=cause, confidence="guess"), (1, 0))
        self.assertEqual(left(cause="the change removes the method `Context>>#namesOf`"), (1, 0))
        self.assertEqual(left(undeclared=[{"name": "names"}]), (0, 1))


class LoadingRunner:
    """Writes the inventory of a project, and counts the loads."""

    def __init__(self, store, mirrors, catalogues=None, outcome="completed"):
        self.store, self.mirrors, self.outcome, self.catalogues = store, mirrors, outcome, catalogues
        self.version, self.loads = "v", 0
        self.sandbox = SimpleNamespace(kind="container", stopping=False, stop_all=lambda: None)

    def load(self, image, project, folder, save=True):
        self.loads += 1
        self.saved = save
        write_lines(folder / "inventory.jsonl", CODE)
        return {**loaded(commit=project.commit), "outcome": self.outcome, "error": {"text": "boom\nat"}}, None

    def prepare(self, image):
        folder = self.store.folder("images", image.key)
        write_lines(folder / "catalogue.jsonl", self.catalogues[image.key])
        return SimpleNamespace(series="15", folder=folder, key=image.key)


def write_lines(path, entries):
    path.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")


def image(key, series="15"):
    return SimpleNamespace(key=key, label=key, series=series, as_json=lambda: {"label": key, "commit": key * 10, "build": 1})


class InventoriesTest(WithMirror):

    def test_a_load_is_kept_until_a_repository_moves(self):
        runner = LoadingRunner(self.store, self.mirrors)
        kept = Inventories(runner)
        for _ in range(2):
            record, lines = kept.load(image("a"), self.project)
            self.assertEqual((record["outcome"], len(lines), runner.loads, runner.saved), ("completed", len(CODE), 1, False))
        kept.load(image("b"), self.project)
        self.assertEqual(runner.loads, 2)
        test_parts.RenewTest.git("-C", self.path, "tag", "v1")
        kept.load(image("a"), self.project)
        self.assertEqual(runner.loads, 3)

    def test_a_load_that_fails_is_not_kept(self):
        runner = LoadingRunner(self.store, self.mirrors, outcome="load-error")
        for loads in (1, 2):
            self.assertEqual((Inventories(runner).load(image("a"), self.project)[1], runner.loads), ([], loads))


class QuickLookTest(WithMirror):

    def look(self, outcome="completed", after=PHARO[:1]):
        runner = LoadingRunner(self.store, self.mirrors, {"a": PHARO, "b": after}, outcome)
        runner.mirrors.renew = lambda _: None
        self.said = []
        with tempfile.TemporaryDirectory() as folder:
            look = QuickLook(runner, image("a"), image("b"), Path(folder), log=self.said.append)
            [result] = look.run([(self.project, None)])
        return result, markdown({**look.settings, "projects": [result]})

    def test_a_use(self):
        result, page = self.look()
        self.assertEqual(len(result["uses"]["gone"]), 1)
        self.assertIn("**1 project of 1 uses code that the change removes or writes again.** No test ran.", page)
        self.assertIn("### [P](https://github.com/o/p)", page)
        self.assertIn("- Certain: [`Reader>>#read`](https://github.com/o/p/blob/", page)
        self.assertIn("sends `#names` to a `Context`", page)

    def test_no_use(self):
        _, page = self.look(after=PHARO)
        self.assertIn("**Nothing found.** The code of 1 project was looked at. No test ran.", page)
        self.assertNotIn("## Still used", page)

    def test_a_project_that_does_not_load(self):
        result, page = self.look(outcome="load-error")
        self.assertEqual(result["skipped"], "does not load in a (load-error): boom")
        self.assertIn("**Nothing was looked at.**", page)

    def test_a_project_for_another_version(self):
        self.project.pharo = ["13"]
        self.assertEqual(self.look()[0]["skipped"], "does not support Pharo 15")


if __name__ == "__main__":
    unittest.main()
