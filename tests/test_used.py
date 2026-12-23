import unittest
from types import SimpleNamespace
from unittest import mock

from downstream.mirrors import git
from downstream.store import read_json
from downstream.used import PharoSources
from tests.test_parts import WithStore


class PharoSourcesTest(WithStore):

    def setUp(self):
        super().setUp()
        self.pharo = self.store.folder("work") / "pharo"
        self.git("init", "--quiet", "--initial-branch=main")
        self.start = self.commit(Kernel="one", Gone="one", Fuel="one")
        self.sources = PharoSources(self.store)
        self.enterContext(mock.patch("downstream.used.PHARO", f"file://{self.pharo}"))

    def git(self, *arguments):
        self.pharo.mkdir(exist_ok=True)
        return git("-C", self.pharo, "-c", "user.name=t", "-c", "user.email=t@example.org", *arguments)

    def commit(self, **packages):
        for name, text in packages.items():
            file = self.pharo / "src" / name / "A.class.st"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text) if text else file.unlink()
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", "x")
        return self.git("rev-parse", "HEAD").strip()

    def change(self, with_change, *merged):
        self.enterContext(mock.patch.object(PharoSources, "known", lambda _, name, *rest: self.start if "..." in name else name))
        images = SimpleNamespace(commit=self.start, merged=()), SimpleNamespace(commit=with_change, merged=merged)
        folder = self.sources.change(*images, {"Kernel", "Fuel"})
        return folder, read_json(folder / "change.json")

    def test_only_the_packages_that_differ(self):
        folder, change = self.change(self.commit(Kernel="two", Gone=None, Elsewhere="new"))
        self.assertEqual(change, {"load": ["Kernel"], "unload": ["Gone"]})
        self.assertEqual((folder / "src" / "Kernel" / "A.class.st").read_text(), "two")

    def test_a_pull_request_is_merged_again(self):
        base = self.commit(Fuel="two")
        self.git("checkout", "--quiet", "-b", "change", self.start)
        head = self.commit(Kernel="two")
        folder, change = self.change("unknown", head, base)
        self.assertEqual(change["load"], ["Fuel", "Kernel"])
        self.assertEqual((folder / "src" / "Fuel" / "A.class.st").read_text(), "two")


if __name__ == "__main__":
    unittest.main()
