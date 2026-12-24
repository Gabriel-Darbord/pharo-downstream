import http.server
import io
import os
import subprocess
import tempfile
import threading
import time
import unittest
import zipfile
from unittest import mock
from pathlib import Path
from types import SimpleNamespace

from downstream.builds import Builds, Image, series_of
from downstream.fetch import download_latest, read_json_url
from downstream.explain import LIKELY, Cause, Group
from downstream.mirrors import AGE, STAMP, Mirrors, git
from downstream.projects import Project, choose, read_projects
from downstream.report import markdown
from downstream.runner import Runner, version_line
from downstream.sandbox import Container, only_plain_files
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

    def made(self):
        """Three prepared images of 100 bytes, used 40, 20 and 0 days ago, and the load of a project, used 50 days ago."""
        for name, days in (("prepared/old", 40), ("prepared/middle", 20), ("prepared/new", 0), ("inventories/a/P", 50)):
            folder = self.store.folder(*name.split("/"))
            (folder / "file").write_bytes(b"x" * 100)
            then = time.time() - days * 24 * 3600
            os.utime(folder, (then, then))
        self.store.folder("downloads")

    def left(self):
        return sorted(path.name for _, _, path in self.store.made())

    def test_clean_by_age(self):
        self.made()
        self.assertEqual(self.store.clean(days=30), ((2, 200), (2, 200)))
        self.assertEqual(self.left(), ["middle", "new"])
        self.assertFalse((self.store.root / "inventories" / "a").exists())
        self.assertTrue((self.store.root / "downloads").exists())

    def test_clean_by_size(self):
        self.made()
        self.store.clean(size=250)
        self.assertEqual(self.left(), ["middle", "new"])
        self.store.clean(days=10, size=1000)
        self.assertEqual(self.left(), ["new"])
        self.store.clean(size=0)
        self.assertEqual(self.left(), [])

    def test_nothing_is_cleaned_during_a_run(self):
        self.made()
        with self.store.shared("mirrors"), self.assertRaisesRegex(Problem, "a run is active"):
            self.store.clean(days=0)
        self.assertEqual(len(self.left()), 4)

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
        self.assertEqual(mirrors.missing_in(text + text, mirrors.there()), [("github.com", "owner", "some.project")])

    def test_only_a_known_host_and_a_plain_name(self):
        text = "'/mirrors/example.org/owner/name' '/mirrors/github.com/../name' '/mirrors/github.com/owner/..'"
        self.assertEqual(Mirrors(self.store).missing_in(text, set()), [])


class RenewTest(WithStore):
    """Mirrors of repositories on this disk: a project, a dependency that gets a tag after it was cloned, and another one."""

    def setUp(self):
        super().setUp()
        self.said = []
        self.mirrors = Mirrors(self.store, self.said.append)
        self.project = Project("P", "github://o/project:main/src", "P", [])
        for name in ("project", "dependency", "other"):
            origin = self.store.folder("origins") / name
            self.git("init", "--quiet", "--initial-branch=main", origin)
            self.commit(name)
            path = self.mirrors.path("github.com", "o", name)
            self.git("clone", "--quiet", "--mirror", origin, path)
            self.set_age(path, AGE + 60)
        self.mirrors.remember(self.project, [f"file:///mirrors/github.com/o/{name}.git" for name in ("project", "dependency")])
        pause = mock.patch("downstream.mirrors.PAUSE", 0)
        pause.start()
        self.addCleanup(pause.stop)

    @staticmethod
    def git(*arguments):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                        "-c", "tag.gpgsign=false", *map(str, arguments)], check=True)

    @staticmethod
    def set_age(path, seconds):
        (path / STAMP).touch()
        then = (path / STAMP).stat().st_mtime - seconds
        os.utime(path / STAMP, (then, then))

    def commit(self, name, tag=None):
        origin = self.store.folder("origins") / name
        self.git("-C", origin, "commit", "--quiet", "--allow-empty", "-m", "x")
        if tag:
            self.git("-C", origin, "tag", tag)

    def has(self, name, tag):
        try:
            return bool(self.mirrors.commit(self.mirrors.path("github.com", "o", name), tag))
        except Problem:
            return False

    def renew(self, *projects):
        self.mirrors.renew(self.mirrors.old(projects))

    def test_a_clone_is_new_and_a_mirror_without_a_date_is_old(self):
        path = self.mirrors.path("github.com", "o", "clone")
        self.mirrors.clone(self.store.folder("origins") / "other", path)
        self.assertFalse(self.mirrors.is_old(path))
        (path / STAMP).unlink()
        self.assertTrue(self.mirrors.is_old(path))

    def test_a_dependency_gets_what_is_new(self):
        self.commit("dependency", "v2")
        self.commit("other", "v2")
        self.assertFalse(self.has("dependency", "v2"))
        self.renew(self.project)
        self.assertTrue(self.has("dependency", "v2"))
        self.assertFalse(self.has("other", "v2"))

    def test_a_project_that_never_loaded_can_need_any(self):
        self.commit("other", "v2")
        self.renew(Project("Q", "github://o/q:main/src", "Q", []))
        self.assertTrue(self.has("other", "v2"))

    def test_a_young_mirror_is_left_alone(self):
        self.commit("dependency", "v2")
        self.set_age(self.mirrors.path("github.com", "o", "dependency"), 60)
        self.renew(self.project)
        self.assertFalse(self.has("dependency", "v2"))

    def test_nothing_moves_during_a_comparison(self):
        self.commit("dependency", "v2")
        with Mirrors(self.store).steady():
            self.renew(self.project)
        self.assertFalse(self.has("dependency", "v2"))
        self.assertIn("another comparison uses them", self.said[0])

    def test_a_repository_that_is_gone_stops_nothing(self):
        (self.store.folder("origins") / "project").rename(self.store.folder("origins") / "moved")
        self.commit("dependency", "v2")
        self.renew(self.project)
        self.assertTrue(self.has("dependency", "v2"))
        self.assertIn("o/project stays as it is", self.said[1])
        self.assertTrue(self.mirrors.is_old(self.mirrors.path("github.com", "o", "project")))
        self.assertEqual(self.mirrors.old([self.project]), [], "one command tries it once")

    def test_the_default_branch_is_followed(self):
        origin, path = self.store.folder("origins") / "project", self.mirrors.path("github.com", "o", "project")
        self.git("-C", origin, "branch", "--quiet", "-m", "main", "dev")
        self.commit("project")
        self.assertEqual(self.mirrors.renew([path]), {path})
        self.assertEqual(git("-C", path, "symbolic-ref", "HEAD"), "refs/heads/dev")
        self.assertEqual(self.mirrors.commit(path), git("-C", origin, "rev-parse", "dev"))

    def test_a_default_branch_that_is_another_one_with_the_same_commits(self):
        origin, path = self.store.folder("origins") / "project", self.mirrors.path("github.com", "o", "project")
        self.git("-C", origin, "branch", "dev")
        self.mirrors.refresh(path)
        self.assertFalse(self.mirrors.refresh(path))
        self.git("-C", origin, "checkout", "--quiet", "dev")
        self.assertTrue(self.mirrors.refresh(path))

    def test_it_says_which_mirrors_changed(self):
        self.commit("dependency", "v2")
        changed = self.mirrors.renew(self.mirrors.old([self.project]))
        self.assertEqual([path.stem for path in changed], ["dependency"])

    def test_what_two_loads_took_is_remembered(self):
        self.mirrors.remember(self.project, ["/mirrors/github.com/o/other.git"])
        self.assertEqual([p.stem for p in self.mirrors.old([self.project])], ["dependency", "other", "project"])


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


class AddressTest(WithStore):
    """A server on this machine, whose files can change."""

    def setUp(self):
        super().setUp()
        self.files, self.sent, self.said = {}, [], []
        self.cut = 0
        pause = mock.patch("downstream.fetch.PAUSE", 0)
        pause.start()
        self.addCleanup(pause.stop)
        test = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path not in test.files:
                    return self.send_error(404)
                contents, tag = test.files[self.path]
                same = tag and self.headers["If-None-Match"] == tag
                self.send_response(304 if same else 200)
                if tag:
                    self.send_header("ETag", tag)
                if not same:
                    self.send_header("Content-Length", str(len(contents)))
                self.end_headers()
                if not same:
                    test.sent.append(self.path)
                    test.cut -= 1
                    self.wfile.write(contents[:len(contents) // 2] if test.cut >= 0 else contents)

            def log_message(self, *_):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.address = f"http://127.0.0.1:{server.server_port}"

    @staticmethod
    def archive(text):
        made = io.BytesIO()
        with zipfile.ZipFile(made, "w") as contents:
            contents.writestr("Pharo.image", text)
            contents.writestr("pharo.version", "150")
        return made.getvalue()

    def image(self, path):
        image = Builds(self.store, log=self.said.append).resolve(self.address + path)
        return image, (image.folder / "Pharo.image").read_text()

    def test_two_addresses_with_one_file_name(self):
        self.files = {"/a/new.zip": (self.archive("a"), '"1"'), "/b/new.zip": (self.archive("b"), '"1"')}
        (first, a), (second, b) = self.image("/a/new.zip"), self.image("/b/new.zip")
        self.assertEqual((a, b), ("a", "b"))
        self.assertNotEqual(first.key, second.key)
        self.assertEqual(first.label, "new")

    def test_a_file_that_changes(self):
        self.files = {"/new.zip": (self.archive("a"), '"1"')}
        first, _ = self.image("/new.zip")
        self.assertEqual(self.image("/new.zip")[0], first)
        self.assertEqual(self.sent, ["/new.zip"])
        self.files = {"/new.zip": (self.archive("b"), '"2"')}
        second, text = self.image("/new.zip")
        self.assertEqual(text, "b")
        self.assertNotEqual(first.as_json(), second.as_json())

    def test_a_server_that_gives_no_version_sends_the_file_again(self):
        self.files = {"/new": (b"a", None)}
        target = self.store.root / "new"
        download_latest(self.store, self.address + "/new", target)
        self.files = {"/new": (b"b", None)}
        self.assertEqual(download_latest(self.store, self.address + "/new", target).read_text(), "b")


    def test_a_file_that_is_cut_is_asked_again(self):
        self.files = {"/new.zip": (self.archive("a"), '"1"')}
        self.cut = 2
        self.assertEqual(self.image("/new.zip")[1], "a")
        self.assertEqual(len(self.sent), 3)

    def test_a_file_that_stays_cut_is_not_kept(self):
        self.files = {"/new.zip": (self.archive("a"), '"1"')}
        self.cut = 3
        with self.assertRaisesRegex(Problem, "only .* bytes came"):
            self.image("/new.zip")
        self.assertEqual([p for p in self.store.folder("downloads").rglob("*") if p.is_file()], [])
        self.assertEqual(self.image("/new.zip")[1], "a")

    def test_a_cut_file_of_an_earlier_version_is_replaced(self):
        """It kept such a file, with the version that the server gave for the whole one."""
        self.files = {"/new.zip": (self.archive("a"), '"1"')}
        self.image("/new.zip")
        [kept] = self.store.folder("downloads").rglob("new.zip")
        kept.write_bytes(self.archive("a")[:50])
        self.assertEqual(self.image("/new.zip")[1], "a")
        self.assertEqual(len(self.sent), 2)

    def test_a_cut_build_is_asked_again(self):
        name = "Pharo15.0-SNAPSHOT.build.170.sha.59c7b44.arch.64bit.zip"
        self.files = {"/image/150/": (f'<a href="{name}">'.encode(), None), f"/image/150/{name}": (self.archive("a"), None)}
        with mock.patch("downstream.builds.FILES", self.address):
            builds = Builds(self.store)
            builds.listing()
            self.cut = 3
            with self.assertRaisesRegex(Problem, "bytes came"):
                builds.build(170)
            self.assertEqual((builds.build(170).folder / "Pharo.image").read_text(), "a")

    def test_a_page_in_place_of_an_image(self):
        self.files = {"/new.zip": (b"<h1>Log in</h1>", None)}
        with self.assertRaisesRegex(Problem, "not the file that is needed"):
            self.image("/new.zip")
        self.files = {"/new.zip": (self.archive("a"), None)}
        first, _ = self.image("/new.zip")
        self.files = {"/new.zip": (b"<h1>Log in</h1>", None)}
        self.assertEqual(self.image("/new.zip")[0], first)

    def test_an_address_that_is_gone_gives_the_file_of_last_time(self):
        self.files = {"/new.zip": (self.archive("a"), '"1"')}
        first, _ = self.image("/new.zip")
        self.files = {}
        self.assertEqual(self.image("/new.zip")[0], first)
        self.assertRegex(self.said[0], "answers 404. Taking the file that was downloaded on ")
        with self.assertRaisesRegex(Problem, "404"):
            self.image("/other.zip")

    def test_a_server_that_does_not_answer(self):
        self.files = {"/new.zip": (self.archive("a"), '"1"')}
        first, _ = self.image("/new.zip")
        with mock.patch("downstream.fetch.OPENER.open", side_effect=ConnectionRefusedError("refused")):
            self.assertEqual(self.image("/new.zip")[0], first)
        self.assertIn("refused", self.said[0])

    def test_a_file_that_is_no_zip(self):
        path = self.store.root / "x.zip"
        path.write_bytes(self.archive("a")[:50])
        with self.assertRaisesRegex(Problem, "not a zip file"):
            Builds(self.store).resolve(path)


class LastTimeTest(WithStore):
    """Going on when files.pharo.org, GitHub or Jenkins gives nothing any more."""

    def setUp(self):
        super().setUp()
        self.said = []
        self.builds = Builds(self.store, log=self.said.append)

    def test_the_list_of_builds(self):
        page = b'<a href="Pharo15.0-SNAPSHOT.build.170.sha.59c7b44.arch.64bit.zip">'
        with mock.patch("downstream.builds.LISTING_AGE", -1):
            with mock.patch("downstream.builds.read_url", return_value=b"<h1>Busy</h1>"), self.assertRaisesRegex(Problem, "no build"):
                self.builds.listing()
            for answer in ({"return_value": page}, {"side_effect": Problem("gone")}, {"return_value": b"<h1>Busy</h1>"}):
                with mock.patch("downstream.builds.read_url", **answer):
                    self.assertEqual(list(self.builds.listing()), [170])
        self.assertEqual(len(self.said), 2)

    def test_the_images_of_a_pull_request(self):
        images = tuple(Image(key, key, self.store.folder("images", key), "15", merged=merged) for key, merged in (("a", ()), ("b", ("c", "d"))))
        with mock.patch.object(self.builds, "find_pull_request", return_value=images):
            self.assertEqual(self.builds.pull_request(7), images)
        with mock.patch.object(self.builds, "find_pull_request", side_effect=Problem("Jenkins keeps no image")):
            self.assertEqual(self.builds.pull_request(7), images)
            self.assertIn("Jenkins keeps no image", self.said[0])
            images[1].folder.rmdir()
            for number in (7, 8):
                with self.assertRaisesRegex(Problem, "Jenkins keeps no image"):
                    self.builds.pull_request(number)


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

    def test_a_project_file_that_cannot_be_read(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "x.json"
            with self.assertRaisesRegex(Problem, "cannot read the project file .*x.json: No such file"):
                choose([str(file)])
            for text, said in (("{", "not valid JSON"), ("\xff", "not valid JSON"), ("[]", "must be a JSON object"),
                               ('{"tests": []}', "lacks repository, baseline"), ('{"colour": 1}', "unknown keys: colour"),
                               ('{"repository": 1, "baseline": "X", "tests": []}', "1 is not an address")):
                file.write_bytes(text.encode("latin-1"))
                with self.subTest(text), self.assertRaisesRegex(Problem, said):
                    choose([str(file)])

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

    def test_a_resource_that_fails_is_an_error_of_the_tests_that_need_it(self):
        failed = {"event": "suite-error", "test": "A", "class": "TestFailure", "text": "no server", "stack": []}
        _, _, made = self.read([{"event": "suite", "tests": ["A>>#a", "A>>#b"]}, dict(failed), {"event": "suite", "tests": ["B>>#a"]},
                                {"event": "start", "test": "B>>#a"}, {"event": "end", "test": "B>>#a", "result": "passed"},
                                {**failed, "test": "B"}, {"event": "finished"}])
        self.assertEqual({name: t["result"] for name, t in made["tests"].items()},
                         {"A>>#a": "error", "A>>#b": "error", "B>>#a": "passed", "B (suite)": "error"})
        self.assertEqual(made["tests"]["A>>#b"]["text"], "no server")

    def test_a_resource_that_ends_the_image(self):
        """The tests that need it are not run again, so the classes after it get their turn."""
        _, ended_by, made = self.read([{"event": "suite", "tests": ["A>>#a", "A>>#b"]}], hang=True, code=137)
        self.assertEqual((ended_by, {t["result"] for t in made["tests"].values()}, len(made["tests"])), ("A>>#a", {"hang"}, 2))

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


class FakeSandbox:
    """`prints(step)` answers what an image prints, and the code it ends with."""

    def __init__(self, prints):
        self.prints = prints
        self.started = []

    def start(self, image, work, arguments, output, keep="", display=False):
        self.started.append({"files": sorted(p.name for p in work.iterdir()), "added": (work / "added.st").read_text()})
        text, code = self.prints(len(self.started))
        output.write(text.encode())
        if keep and not code:
            (work / keep).write_text("")
        return SimpleNamespace(process=SimpleNamespace(wait=lambda limit: None), code=code)

    def finish(self, started):
        return started.code, False

    def path(self, work, name):
        return f"/work/{name}"


class RunScriptTest(WithStore):

    MISSING = "failed to resolve path '/mirrors/github.com/o/more': No such file"

    def run_script(self, prints, files=()):
        self.sandbox = FakeSandbox(prints)
        self.asked = []
        mirrors = Mirrors(self.store, lambda _: None)

        def clone(url, path):
            self.asked.append(url)
            if "gone" in url:
                raise Problem("git clone fails")
            path.mkdir(parents=True)
        mirrors.clone = clone
        runner = Runner(self.store, self.sandbox, mirrors, log=lambda _: None)
        script = self.store.root / "x.st"
        script.write_text("pharo --headless Pharo.image st --save --quit x.st")
        image = Image("15-171", "new", self.store.root, "15", file="Pharo.image")
        return runner.run_script(image, Project("P", "github://o/p:main", "P", [], files=list(files)), script)

    def test_a_repository_that_only_the_script_needs_is_fetched(self):
        answer = self.run_script(lambda step: {1: (self.MISSING, 1), 2: ("", 0), 3: ("failed", 1)}[step])
        self.assertEqual(answer, (True, 1))
        self.assertEqual(self.asked, ["https://github.com/o/more.git"])
        self.assertEqual((self.store.root / "x-15-171.txt").read_text(), "failed")

    def test_a_repository_that_another_run_fetches_meanwhile(self):
        """It was not there for this one, so this one must start again too."""
        def prints(step):
            if step == 1:
                (self.store.root / "mirrors/github.com/o/more.git").mkdir(parents=True)
            return {1: (self.MISSING, 1), 2: ("", 0), 3: ("", 0)}[step]
        self.assertEqual(self.run_script(prints), (True, 0))
        self.assertEqual(self.asked, [])

    def test_a_script_that_cannot_load(self):
        self.assertEqual(self.run_script(lambda _: ("an error", 1)), (False, 1))
        self.assertEqual(self.run_script(lambda _: (self.MISSING.replace("more", "gone"), 1)), (False, 1))

    def test_a_file_that_the_project_would_download_is_put_in_its_place(self):
        """The image has no network, so the host gives it the file."""
        file = {"url": "https://x/font.ttf", "under": "clone/fonts", "to": "clone/fonts/font.ttf"}

        def download(store, url, target):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("font")
            return target
        with mock.patch("downstream.runner.download", download):
            self.assertEqual(self.run_script(lambda _: ("", 0), [file]), (True, 0))
        for step in self.sandbox.started:
            [name] = [n for n in step["files"] if n.endswith("font.ttf")]
            self.assertIn(f"'/work/{name}' asFileReference copyTo: 'clone/fonts/font.ttf' asFileReference", step["added"])


class ContainerTest(WithStore):

    def test_no_image_gets_a_network(self):
        vm = self.store.folder("vm")
        (vm / "pharo").write_text("")
        with mock.patch.object(Container, "build", return_value="c"), mock.patch("downstream.sandbox.subprocess.Popen") as started:
            container = Container(self.store, "15", vm=vm)
            with self.store.work_folder() as work:
                container.launch(Image("k", "l", self.store.root, "15", file="Pharo.image"), work, ["st"], None, keep="x", display=True)
        command = started.call_args[0][0]
        self.assertEqual(command[command.index("--network") + 1], "none")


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

    def test_script_of_an_inherited_test(self):
        _, text = self.write({"kind": "test", "name": "FooTest(BarTest)>>#testBar", "error": error()})
        self.assertIn("(Smalltalk globals at: #FooTest) buildSuite", text)
        self.assertIn("printString = 'FooTest(BarTest)>>#testBar'", text)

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
        for checked, said in (({"without": 0, "with": 1, "loads": True, "shows": True}, "which fails in a stock image with the change"),
                              ({"without": 1, "with": 1, "loads": False, "shows": False}, "was **not** checked: the project does not load"),
                              ({"without": 1, "with": 1, "loads": True, "shows": False}, "fails in a stock image without the change too"),
                              ({"without": 0, "with": 0, "loads": True, "shows": False}, "does **not** show it")):
            with self.subTest(said):
                self.assertIn(said, markdown(self.data(new=[found], groups=[{**group, "scriptChecked": checked}])))

    def test_a_project_that_was_not_compared_is_named(self):
        data = self.data()
        data["projects"][0] = {"project": "Bloc", "skipped": "does not support Pharo 15"}
        self.assertIn("- Bloc: does not support Pharo 15", markdown(data))


if __name__ == "__main__":
    unittest.main()
