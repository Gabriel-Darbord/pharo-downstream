"""The change as something to load in an image that is already in use.

A stock image with the change was built from nothing, so it never shows what an old image keeps: objects made by the
old code, registrations, values of class variables. For that, the changed packages are read from the sources of Pharo
and loaded in an image that holds the project already, as a developer does who changes the branch.
"""

import io
import re
import tarfile

from .fetch import read_json_url
from .mirrors import git
from .store import Problem, read_json, write_json

PHARO = "https://github.com/pharo-project/pharo"
API = "https://api.github.com/repos/pharo-project/pharo"


class PharoSources:
    """The sources of Pharo at the commits that are compared, and nothing of the history."""

    def __init__(self, store):
        self.store = store
        self.path = store.folder("pharo-sources")

    def git(self, *arguments):
        return git("-C", self.path, *arguments)

    def commit(self, name):
        """Answer the full commit for the short one in the name of a build, and fetch its files."""
        return self.fetch(self.known(name, f"commits/{name}", lambda data: data["sha"]))

    def merge(self, head, base):
        """Merge a pull request as Jenkins did, and answer the tree. Only the files of three commits are needed."""
        start = self.known(f"{base}...{head}", f"compare/{base}...{head}", lambda data: data["merge_base_commit"]["sha"])
        return self.git("merge-tree", "--write-tree", f"--merge-base={self.fetch(start)}", self.fetch(base), self.fetch(head)).strip()

    def known(self, name, address, choose):
        """Ask GitHub for a commit, once."""
        known = self.store.folder("listings") / "commits.json"
        with self.store.lock("pharo-commits"):
            commits = read_json(known) if known.exists() else {}
            if name not in commits:
                commits[name] = choose(read_json_url(self.store, f"{API}/{address}"))
                write_json(known, commits)
        return commits[name]

    def fetch(self, full):
        with self.store.lock("network"):
            if not (self.path / "HEAD").exists():
                self.git("init", "--quiet", "--bare")
            if not git("-C", self.path, "cat-file", "-t", full, check=False):
                self.git("fetch", "--quiet", "--depth", "1", PHARO, f"{full}:refs/downstream/{full}")
        return full

    def change(self, without, with_change, packages):
        """Answer the folder with the packages that the change touches, and a file `change.json` that names them.

        `packages` are those of the image with the change. The sources hold others too, which no image loads.
        """
        if not without.commit or not with_change.commit:
            raise Problem("a used image needs the commits of both images, so give two builds or a pull request")
        first = self.commit(without.commit)
        second = self.merge(*with_change.merged) if with_change.merged else self.commit(with_change.commit)
        target = self.store.folder("changes") / f"{first[:12]}-{second[:12]}-sources"
        with self.store.lock("pharo-change"):
            if not target.exists():
                names = self.git("diff", "--name-only", first, second, "--", "src").splitlines()
                touched = sorted({n.split("/")[1] for n in names if n.count("/") > 1})
                there = set(self.git("ls-tree", "--name-only", f"{second}:src").splitlines())
                load = [p for p in touched if p in there and p in packages]
                unload = [p for p in touched if p not in there]
                with self.store.new_folder(target) as building:
                    if load:
                        archive = git("-C", self.path, "archive", second, *(f"src/{p}" for p in load), binary=True)
                        with tarfile.open(fileobj=io.BytesIO(archive)) as files:
                            files.extractall(building, filter="data")
                    write_json(building / "change.json", {"load": load, "unload": unload})
        return target


def packages_of(catalogue):
    """Answer the packages of an image. One that only extends classes of others is known by its protocols."""
    found = {entry["package"] for entry in catalogue.classes.values()}
    for method in catalogue.methods.values():
        if method["protocol"].startswith("*"):
            found.add(re.sub(r"^\*", "", method["protocol"]))
    return found
