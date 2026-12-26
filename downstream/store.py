"""The folder where the tool keeps what it downloaded and what it computed."""

import contextlib
import fcntl
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

MADE = ("prepared", "inventories")  # what the tool can make again without the network
REPOSITORY = Path(__file__).resolve().parent.parent
CLAIM = "comparison.json"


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

    def made(self):
        """Answer the prepared images and the kept loads as (last use, size, path), the oldest first."""
        entries = []
        for path in [*self.folder("prepared").iterdir(), *self.folder("inventories").glob("*/*")]:
            if path.is_dir():
                size = sum(file.stat().st_size for file in path.rglob("*") if file.is_file())
                entries.append((path.stat().st_mtime, size, path))
        return sorted(entries)

    def clean(self, days=None, size=None):
        """Delete what nobody used for some days, and then the oldest until the rest is not larger than `size` bytes.

        Answer what was deleted, and what is left, each as (count, bytes). Nothing is deleted while a run is active.
        """
        with self.alone("mirrors") as alone:
            if not alone:
                raise Problem("a run is active, and it can need what is in the cache. Try again when it has ended")
            entries = self.made()
            left, gone = sum(entry[1] for entry in entries), []
            for used, taken, path in entries:
                if days is not None and time.time() - used > days * 24 * 3600 or size is not None and left > size:
                    shutil.rmtree(path)
                    gone.append(taken)
                    left -= taken
            for folder in self.folder("inventories").iterdir():
                if folder.is_dir() and not any(folder.iterdir()):
                    folder.rmdir()
        return (len(gone), sum(gone)), (len(entries) - len(gone), left)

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


def claim(folder, settings, commits, started):
    """Write down what a folder of reports is for, with the commits of its projects."""
    write_json(folder / CLAIM, {"settings": settings, "commits": commits, "started": started})


def claimed(folder, settings):
    """Answer what was written down about a folder, or None. A folder that is for something else stays as it is."""
    file = folder / CLAIM
    found = read_json(file) if file.exists() else None
    if found and found["settings"] != settings:
        raise Problem(f"{folder} holds another comparison. Give another folder with --out, or delete it")
    return found


def digest_of_files(folder, only=("",)):
    """A short name for the contents of a folder, or of some folders in it."""
    digest = hashlib.sha256()
    for path in sorted(p for name in only for p in (folder / name).rglob("*") if p.is_file()):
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
