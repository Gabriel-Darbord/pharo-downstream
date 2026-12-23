"""The folder where the tool keeps what it downloaded and what it computed."""

import contextlib
import fcntl
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent


class Problem(Exception):
    """Something the user can correct. The command line prints it without a traceback."""


class Store:
    def __init__(self, root=None):
        root = root or os.environ.get("DOWNSTREAM_HOME") or Path.home() / ".cache" / "pharo-downstream"
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def folder(self, *names):
        path = self.root.joinpath(*names)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @contextlib.contextmanager
    def lock(self, name):
        """One process or thread at a time, for example for everything that is downloaded."""
        with open(self.folder("locks") / name, "w") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield

    @contextlib.contextmanager
    def shared(self, name):
        """Hold a lock that others can share. It waits for the one who holds it `alone`."""
        with open(self.folder("locks") / name, "w") as handle:
            fcntl.flock(handle, fcntl.LOCK_SH)
            yield

    @contextlib.contextmanager
    def alone(self, name):
        """Take a lock that nobody shares now, and do not wait for it. Answer whether it was free."""
        with open(self.folder("locks") / name, "w") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                free = True
            except BlockingIOError:
                free = False
            yield free

    @contextlib.contextmanager
    def new_folder(self, target):
        """Fill a folder under another name and rename it when it is complete."""
        target.parent.mkdir(parents=True, exist_ok=True)
        building = Path(tempfile.mkdtemp(prefix=".new-", dir=target.parent))
        try:
            yield building
            building.rename(target)
        finally:
            shutil.rmtree(building, ignore_errors=True)

    @contextlib.contextmanager
    def work_folder(self):
        """A folder for one run, deleted afterwards. It stays locked while it is in use."""
        path = Path(tempfile.mkdtemp(prefix="run-", dir=self.folder("work")))
        handle = os.open(path, os.O_RDONLY)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield path
        finally:
            shutil.rmtree(path, ignore_errors=True)
            os.close(handle)

    def abandoned(self):
        """Answer the folders of runs that were killed: nobody holds their lock."""
        found = []
        for path in self.folder("work").glob("run-*"):
            try:
                handle = os.open(path, os.O_RDONLY)
            except OSError:
                continue
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                found.append(path)
            except BlockingIOError:
                pass
            finally:
                os.close(handle)
        return found


def digest_of_files(folder):
    """A short name for the contents of a folder."""
    digest = hashlib.sha256()
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        digest.update(str(path.relative_to(folder)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def write_json(path, value):
    """Write a file in one step, so that a stopped run leaves no half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    partial.write_text(json.dumps(value, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    partial.replace(path)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_json_lines(path):
    """Read a journal. The last line can be cut short when the image crashed."""
    values = []
    if not Path(path).exists():
        return values
    with open(path, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            try:
                values.append(json.loads(line))
            except ValueError:
                pass
    return values
