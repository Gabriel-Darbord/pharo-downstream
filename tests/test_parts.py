import os
import tempfile
import unittest
from unittest import mock
from pathlib import Path
from types import SimpleNamespace

from downstream.builds import Builds, series_of
from downstream.fetch import read_json_url
from downstream.explain import LIKELY, Cause, Group
from downstream.mirrors import Mirrors
from downstream.projects import Project, choose, read_projects
from downstream.report import markdown
from downstream.runner import Runner, version_line
from downstream.sandbox import only_plain_files
from downstream.script import pinned, write_script
from downstream.store import Problem, Store, read_json_lines
from tests.builders import error, record


class WithStore(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(folder.name)


class StoreTest(WithStore):

    def test_a_folder_that_is_not_complete_does_not_appear(self):
        target = self.store.folder("images") / "x"
        with self.assertRaises(ValueError), self.store.new_folder(target):
            raise ValueError
        self.assertEqual(list(target.parent.iterdir()), [])

    def test_only_a_folder_that_nobody_uses_is_abandoned(self):
        left = self.store.folder("work") / "run-left"
        left.mkdir()
        with self.store.work_folder() as used:
            self.assertEqual(self.store.abandoned(), [left])
            self.assertTrue(used.exists())
        self.assertFalse(used.exists())

    def test_the_last_line_of_a_journal_can_be_cut(self):
        path = self.store.folder("work") / "journal"
        path.write_text('{"event": "start"}\n{"event": "en')
        self.assertEqual(read_json_lines(path), [{"event": "start"}])


    def test_an_image_cannot_make_the_tool_read_another_file(self):
        secret = self.store.root / "secret"
        secret.write_text("secret")
        with self.store.work_folder() as work:
            (work / "loaded").mkdir()
            (work / "output.txt").write_text("said")
            (work / "journal.jsonl").symlink_to(secret)
            (work / "loaded" / "all").symlink_to(self.store.root)
            os.mkfifo(work / "crash.dmp")
            only_plain_files(work)
            self.assertEqual(sorted(p.name for p in work.rglob("*")), ["loaded", "output.txt"])
        self.assertEqual(secret.read_text(), "secret")


class MirrorsTest(WithStore):

    def test_missing_repository_is_read_from_the_error(self):
        mirrors = Mirrors(self.store)
        text = "failed to resolve path '/mirrors/github.com/owner/some.project': No such file"
        self.assertEqual(mirrors.missing_in(text + text), [("github.com", "owner", "some.project")])

    def test_only_a_known_host_and_a_plain_name(self):
        text = "'/mirrors/example.org/owner/name' '/mirrors/github.com/../name' '/mirrors/github.com/owner/..'"
        self.assertEqual(Mirrors(self.store).missing_in(text), [])


class BuildsTest(WithStore):

    def setUp(self):
        super().setUp()
        names = [f"Pharo15.0-SNAPSHOT.build.{n}.sha.{sha}.arch.64bit.zip" for n, sha in ((170, "59c7b44"), (171, "c042054"), (173, "aaaaaaa"))]
        (self.store.folder("listings") / "15.html").write_text("".join(f'<a href="{n}">' for n in names))
        self.builds = Builds(self.store)

    def test_listing(self):
        self.assertEqual(list(self.builds.listing()), [170, 171, 173])
        self.assertEqual(self.builds.listing()[171][0], "c042054")

    def test_a_build_that_is_missing_says_the_nearest(self):
        with self.assertRaisesRegex(Problem, "no build 172. The nearest ones are 171, 173"):
            self.builds.resolve("172")

    def test_version_of_a_folder(self):
        folder = self.store.folder("images", "x")
        (folder / "pharo.version").write_text("150")
        self.assertEqual(series_of(folder), "15")


class FetchTest(WithStore):

    def test_a_busy_server_is_asked_again(self):
        with mock.patch("downstream.fetch.read_url", side_effect=["<h1>Serveur occup\xe9</h1>".encode("latin-1"), b'{"a": 1}']):
            self.assertEqual(read_json_url(self.store, "https://x", pause=0), {"a": 1})

    def test_a_server_that_stays_busy_is_a_problem(self):
        with mock.patch("downstream.fetch.read_url", return_value=b"<h1>Busy</h1>"), self.assertRaisesRegex(Problem, "busy"):
            read_json_url(self.store, "https://x", pause=0)


class ProjectsTest(unittest.TestCase):

    def test_the_list_reads(self):
        projects = read_projects()
        self.assertGreaterEqual(len(projects), 30)
        for project in projects.values():
            with self.subTest(project.name):
                self.assertTrue(project.tests and project.kind and project.why and project.pharo)

    def test_address_at_a_commit(self):
        project = Project("X", "github://owner/name:main/src", "X", [], commit="abc")
        self.assertEqual(project.address, "github://owner/name:abc/src")

    def test_no_name_is_the_quick_ones(self):
        self.assertTrue(5 <= len(choose([])) <= 12)
        self.assertEqual(len(choose([], everything=True)), len(read_projects()))
        with self.assertRaises(Problem):
            choose(["Bloc"], everything=True)

    def test_choice_with_a_commit(self):
        self.assertEqual([(p.name, c) for p, c in choose(["bloc@badee14273", "Toplo"])], [("Bloc", "badee14273"), ("Toplo", None)])
        with self.assertRaisesRegex(Problem, "there is no project Blok"):
            choose(["Blok"])


class ReadJournalTest(unittest.TestCase):
    """How a run ended, from what the image wrote and how its process ended."""

    def read(self, events, loading=False, **end):
        made = {**record(), "load": {} if loading else {"ms": 1}, "hits": []}
        end = {"hang": False, "slow": False, "code": 0, "memory": False, "crash": None, "output": "", **end}
        outcome, ended_by = Runner.read(SimpleNamespace(run_limit=9, ended=lambda *a: Runner.ended(None, *a)), events, end, made)
        return outcome, ended_by, made

    def test_completed(self):
        outcome, ended_by, made = self.read([{"event": "start", "test": "A"}, {"event": "end", "test": "A", "result": "passed"},
                                             {"event": "finished"}])
        self.assertEqual((outcome, ended_by, made["tests"]), ("completed", None, {"A": {"result": "passed"}}))

    def test_the_test_that_ended_the_image(self):
        for name, end in (("hang", {"hang": True, "code": 137}), ("crash", {"code": 139}), ("exit", {"code": 1}),
                          ("crash", {"code": 137, "memory": True})):
            with self.subTest(name):
                outcome, ended_by, made = self.read([{"event": "start", "test": "A"}], **end)
                self.assertEqual((ended_by, made["tests"]["A"]["result"]), ("A", name))

    def test_a_run_that_takes_too_long(self):
        outcome, ended_by, made = self.read([{"event": "start", "test": "A"}], slow=True, code=137)
        self.assertEqual((outcome, ended_by, made["tests"]), ("too-slow", None, {}))

    def test_load(self):
        stopped = {"event": "stopped", "class": "Error", "text": "gone", "stack": []}
        cases = [("load-error", [dict(stopped)], {"code": 1}), ("load-debugger", [{**stopped, "class": "Halt"}], {"code": 1}),
                 ("load-hang", [], {"hang": True}), ("load-crash", [], {"code": 139}), ("load-exit", [], {"code": 0})]
        for name, events, end in cases:
            with self.subTest(name):
                self.assertEqual(self.read(events, loading=True, **end)[0], name)

    def test_a_loaded_project_whose_image_then_ends(self):
        self.assertEqual(self.read([], code=0)[0], "exited")

    def test_the_error_that_an_image_prints(self):
        output = ("before\n\x1b[31mInstance of Menu class did not understand #open:\n\x1b[0mByteSymbol(Symbol)>>handle:to:\n"
                  "Menu class(Object)>>doesNotUnderstand: 'open:'\n[ ] in World>>start\n")
        outcome, _, made = self.read([], code=1, output=output)
        self.assertEqual((outcome, made["error"]["details"]), ("exited", {"receiver": "Menu class", "selector": "open:"}))
        self.assertEqual([f["method"] for f in made["error"]["stack"]], ["Symbol>>handle:to:", "Object>>doesNotUnderstand:", "World>>start"])

    def test_version_line(self):
        self.assertEqual(version_line("CoInterpreter\nv12 - Commit: abc - Date: x"), "v12 - Commit: abc - Date: x")
        self.assertEqual(version_line("something"), "something")


class ScriptTest(unittest.TestCase):

    project = Project("Bloc", "github://pharo-graphics/Bloc:master/src", "Bloc", ["Bloc*"], groups=["Core"], commit="badee14273")

    def write(self, *findings, scope="test"):
        made = record()
        made["load"]["commits"] = [{"name": "A", "url": "file:///mirrors/github.com/o/a.git", "commit": "f" * 40}]
        made["load"]["projects"] = [{"name": "A", "repository": "github://o/a:v1/src"}, {"name": "Bloc", "repository": "x"}]
        return write_script(self.project, made, Group(list(findings), [Cause("the change removes `it's`", LIKELY)], scope=scope), ["old", "new"])

    def test_script_of_a_test(self):
        file, text = self.write({"kind": "test", "name": "FooTest>>#testBar", "error": error()})
        self.assertEqual(file, "Bloc-FooTest-testBar.st")
        self.assertIn(f"github://o/a:{'f' * 40}/src", text)
        self.assertIn("github://pharo-graphics/Bloc:badee14273/src", text)
        self.assertIn("printString = 'FooTest>>#testBar'", text)
        self.assertIn("load: #( 'Core' )", text)

    def test_a_test_that_fails_only_after_others(self):
        test = {"kind": "test", "name": "FooTest>>#testBar", "error": error()}
        _, text = self.write(test, scope="order")
        self.assertIn("#( 'Bloc*' )", text)
        self.assertIn("printString = 'FooTest>>#testBar'", text)
        file, text = self.write(test, {"kind": "undeclared", "name": "Gone", "error": error()}, scope="order")
        self.assertEqual(file, "Bloc-Gone.st")
        self.assertIn("includesKey: #Gone", text)

    def test_script_of_an_error_in_a_process(self):
        def failed(during):
            return {"kind": "background", "name": "x", "error": {**error(), "during": during}}
        self.assertNotIn("TestSuite", self.write(failed("after the load"))[1])
        self.assertIn("#FooTest) buildSuite tests.", self.write(failed("FooTest>>#testBar"))[1])
        self.assertIn("#( 'Bloc*' )", self.write(failed("after the tests"))[1])

    def test_script_of_a_load(self):
        _, text = self.write({"kind": "load", "name": "Bloc", "error": error(result="load-error")})
        self.assertNotIn("--save", text)

    def test_an_address_that_is_not_known_is_left_out(self):
        self.assertIsNone(pinned("http://smalltalkhub.com/x", {}))
        self.assertIsNone(pinned("github://o/b:main", {}))


class ReportTest(unittest.TestCase):

    def data(self, **result):
        image = {"label": "Pharo 15 build 170", "pharo": "15", "commit": "a", "build": 170, "url": ""}
        project = {"project": "Bloc", "commit": "badee14273", "web": "https://github.com/pharo-graphics/Bloc", "new": [], "repaired": [],
                   "unstable": [], "old": [], "groups": [], "counts": {"with": {"tests": 3}, "without": {"tests": 3}}, **result}
        return {"without": image, "with": {**image, "label": "Pharo 15 build 171", "commit": "b"}, "repeat": 5, "confirm": False,
                "sandbox": "container", "vm": "v12", "projects": [project]}

    def test_nothing_new(self):
        page = markdown(self.data())
        self.assertIn("**Nothing new.** 1 project compared.", page)
        self.assertNotIn("## Broken", page)

    def test_a_guess_is_called_a_guess(self):
        found = {"kind": "test", "name": "T>>#testA", "without": "0/5", "with": "5/5", "error": error("boom", stack=["A>>b"])}
        group = {"cause": "the change rewrites `A>>#b`", "confidence": "guess", "otherCauses": [], "count": 1, "example": found,
                 "tests": ["T>>#testA"], "kinds": ["test"], "undeclared": [], "tried": [], "script": "x.st", "scope": "test",
                 "scriptChecked": None}
        page = markdown(self.data(new=[found], groups=[group]))
        self.assertIn("**A guess: the change rewrites `A>>#b`.**", page)
        self.assertIn("0/5 without the change, 5/5 with it", page)

    def test_a_project_that_was_not_compared_is_named(self):
        data = self.data()
        data["projects"][0] = {"project": "Bloc", "skipped": "does not support Pharo 15"}
        self.assertIn("- Bloc: does not support Pharo 15", markdown(data))


if __name__ == "__main__":
    unittest.main()
