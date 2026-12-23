"""Local mirrors of Git repositories.

An image never talks to GitHub. Git rewrites the address of a repository to the mirror on disk (`insteadOf`), so
Metacello and Iceberg load as they always do. Two things follow. Each repository is downloaded once. And because a
mirror does not move while two images are compared, both find every branch and tag at the same commit.
"""

import re
import subprocess
import time

from .store import Problem

HOSTS = ("github.com", "gitlab.com", "bitbucket.org")
MISSING = re.compile(r"/mirrors/([\w.-]+)/([\w.-]+)/([\w.-]+?)(?:\.git)?(?=['/\s\"]|$)")
PAUSE = 2
AGE = 24 * 3600


def git(*arguments, check=True, binary=False):
    environment = {"GIT_TERMINAL_PROMPT": "0", "PATH": "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin", "LC_ALL": "C"}
    done = subprocess.run(["git", *map(str, arguments)], capture_output=True, env=environment)
    if check and done.returncode:
        raise Problem(f"git {arguments[0]} fails: {done.stderr.decode("utf-8", "replace").strip()[-400:]}")
    return done.stdout if binary else done.stdout.decode("utf-8", "replace").strip()


class Mirrors:
    def __init__(self, store):
        self.store = store
        self.root = store.folder("mirrors")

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
        short = path.with_suffix("")
        if not short.exists():
            short.symlink_to(path.name)  # an address may end without .git
        time.sleep(PAUSE)

    def refresh(self, path):
        """Bring a mirror up to date when it is older than a day. Only before a comparison, never during one."""
        stamp = path / "downstream-refreshed"
        last = stamp.stat().st_mtime if stamp.exists() else path.stat().st_ctime
        if time.time() - last < AGE:
            return
        with self.store.lock("network"):
            git("-C", path, "fetch", "--quiet", "--prune", "origin")
            stamp.touch()
            time.sleep(PAUSE)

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

    def missing_in(self, text):
        """Answer the repositories that a load asked for and did not find, from its error.

        The text comes from the code of a project, so only a plain name on a known host counts.
        """
        found = []
        for host, owner, name in MISSING.findall(text):
            if host not in HOSTS or owner.startswith(".") or name.startswith("."):
                continue
            if (host, owner, name) not in found and not self.path(host, owner, name).exists():
                found.append((host, owner, name))
        return found
