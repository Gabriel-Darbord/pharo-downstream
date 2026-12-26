"""Local mirrors of Git repositories.

An image never talks to GitHub. Git rewrites the address of a repository to the mirror on disk (`insteadOf`), so
Metacello and Iceberg load as they always do. Two things follow. Each repository is cloned once. And because a mirror
does not move while two images are compared, both find every branch and tag at the same commit. Before a comparison,
the mirrors that its projects load from are brought up to date, the ones of their dependencies too.
"""

import hashlib
import re
import subprocess
import time

from .store import Problem, read_json, write_json

HOSTS = ("github.com", "gitlab.com", "bitbucket.org")
MIRROR = re.compile(r"/mirrors/([\w.-]+)/([\w.-]+)/([\w.-]+?)(?:\.git)?(?=['/\s\"]|$)")
PAUSE = 2
AGE = 24 * 3600
STAMP = "downstream-refreshed"


def git(*arguments, check=True, binary=False):
    environment = {"GIT_TERMINAL_PROMPT": "0", "PATH": "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin", "LC_ALL": "C"}
    done = subprocess.run(["git", *map(str, arguments)], capture_output=True, env=environment)
    if check and done.returncode:
        raise Problem(f"git {arguments[0]} fails: {done.stderr.decode("utf-8", "replace").strip()[-400:]}")
    return done.stdout if binary else done.stdout.decode("utf-8", "replace").strip()


class Mirrors:
    def __init__(self, store, log=print):
        self.store = store
        self.log = log
        self.root = store.folder("mirrors")
        self.tried = set()

    def path(self, host, owner, name):
        return self.root / host / owner / f"{name}.git"

    def ensure(self, host, owner, name):
        """Answer the mirror, and clone it when it is not there."""
        path = self.path(host, owner, name)
        if not path.exists():
            with self.store.lock("network"):
                if not path.exists():
                    self.clone(f"https://{host}/{owner}/{name}.git", path)
        return path

    def clone(self, url, path):
        with self.store.new_folder(path) as building:
            git("clone", "--quiet", "--mirror", url, building)
            (building / STAMP).touch()
        short = path.with_suffix("")
        if not short.exists():
            short.symlink_to(path.name)  # an address may end without .git
        time.sleep(PAUSE)

    def steady(self):
        """No mirror moves while this is held. Every run that compares something holds it, also in another process."""
        return self.store.shared("mirrors")

    def renew(self, paths):
        """Bring mirrors up to date, and answer those that changed. Only before a comparison, never during one.

        Each mirror is tried once. One whose repository is gone stays old, and is good as it is from then on.
        """
        changed = set()
        if not paths:
            return changed
        self.tried.update(paths)
        with self.store.alone("mirrors") as alone:
            if not alone:
                self.log("the mirrors stay as they are, because another comparison uses them")
                return changed
            self.log(f"mirrors to bring up to date: {len(paths)}")
            for path in paths:
                try:
                    if self.refresh(path):
                        changed.add(path)
                except Problem as problem:
                    self.log(f"{path.parent.name}/{path.stem} stays as it is: {str(problem).splitlines()[0]}")
        return changed

    def old(self, projects=None):
        """Answer the mirrors older than a day: the ones that these projects took in an earlier load, or all of them.

        A project that never loaded can need any. The mirrors that this command tried to renew do not count.
        """
        found = self.there()
        if projects is not None and all(self.memory(project).exists() for project in projects):
            found &= {self.path(*names) for project in projects for names in read_json(self.memory(project))}
        return sorted(path for path in found - self.tried if self.is_old(path))

    def memory(self, project):
        name = hashlib.sha256(f"{project.repository} {project.baseline}".encode()).hexdigest()[:16]
        return self.store.folder("needed") / f"{name}.json"

    def remember(self, project, addresses):
        """Write down the repositories that a load took. Two versions of Pharo can need different ones."""
        file = self.memory(project)
        with self.store.lock("needed"):
            known = {tuple(names) for names in read_json(file)} if file.exists() else set()
            found = known | set(self.named_in(" ".join(addresses)))
            if found != known:
                write_json(file, sorted(found))

    def is_old(self, path):
        stamp = path / STAMP
        last = stamp.stat().st_mtime if stamp.exists() else 0
        return time.time() - last >= AGE and bool(git("-C", path, "config", "remote.origin.url", check=False))

    def refresh(self, path):
        """Fetch, and answer whether a branch, a tag or the choice of the default branch is not the same as before."""
        def names():
            return git("-C", path, "for-each-ref", "refs/heads", "refs/tags"), git("-C", path, "symbolic-ref", "HEAD", check=False)

        with self.store.lock("network"):
            before = names()
            git("-C", path, "fetch", "--quiet", "--prune", "origin")
            self.follow_default_branch(path)
            (path / STAMP).touch()
            time.sleep(PAUSE)
            return names() != before

    @staticmethod
    def follow_default_branch(path):
        """A fetch leaves the HEAD of a mirror as it was cloned. The repository can have another default branch since."""
        said = re.match(r"ref: (refs/heads/\S+)\tHEAD$", git("-C", path, "ls-remote", "--symref", "origin", "HEAD"), re.M)
        if said:
            git("-C", path, "symbolic-ref", "HEAD", said[1])

    def commit(self, path, name=None):
        """Answer the full commit for a branch, a tag or a short commit; for None, of the default branch."""
        wanted = name or "HEAD"
        found = git("-C", path, "rev-parse", "--verify", "--quiet", f"{wanted}^{{commit}}", check=False)
        if not found and re.fullmatch(r"[0-9a-f]{40}", wanted):
            with self.store.lock("network"):
                git("-C", path, "fetch", "--quiet", "origin", f"{wanted}:refs/downstream/{wanted}")
            found = git("-C", path, "rev-parse", "--verify", "--quiet", f"{wanted}^{{commit}}", check=False)
        if not found:
            raise Problem(f"{path.parent.name}/{path.stem} has no commit {wanted}")
        return found

    def named_in(self, text):
        """Answer the repositories whose mirrors a text names.

        The text comes from the code of a project, so only a plain name on a known host counts.
        """
        found = []
        for names in MIRROR.findall(text):
            host, owner, name = names
            if host in HOSTS and not owner.startswith(".") and not name.startswith(".") and names not in found:
                found.append(names)
        return found

    def there(self):
        return set(self.root.glob("*/*/*.git"))

    def missing_in(self, text, before):
        """Answer the repositories that a load asked for and did not find, from its error.

        `before` are the mirrors that were there when it started. The load of the other side can have fetched one since.
        """
        return [names for names in self.named_in(text) if self.path(*names) not in before]
