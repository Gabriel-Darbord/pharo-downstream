"""One run: load one project in a new copy of an image, run its tests, and say what happened.

The image writes a journal and flushes every line. This side reads it while the image runs, ends an image that
hangs, and starts another one for the tests that are left. See docs/protocol.md.
"""

import hashlib
import os
import re
import shutil
import subprocess
import time
from dataclasses import replace

from .fetch import download
from .sandbox import PACKED, crash_summary
from .store import REPOSITORY, Problem, digest_of_files, read_json, read_json_lines, write_json

LOAD_LIMIT = 900
TEST_LIMIT = 30
GRACE = 45
RUN_LIMIT = 1800
SCRIPT_LIMIT = 1200
ONE_TEST_LIMIT = 300
RESTARTS = 5
MISSING_LIMIT = 80
IN_THE_IMAGE = ("BaselineOfDownstream", "Downstream-Runner")  # what a prepared image holds: another version makes it again
SUITE = " (suite)"  # after the name of a class: what fails is not one of its tests

# A script of a report runs in a stock image, but takes the repositories from the mirrors. Metacello then asks a remote on
# disk for something that only a remote on the network answers. This and `PLACED` are all that is added to the image.
MIRRORED = """IceGitFileRemote compile: 'projectPath
	^ ''/'' join: (((path pathString withoutSuffix: ''.git'') substrings: ''/'') last: 2)' classified: 'accessing'.
"""

# There is no network either, so a file that the project would download is put in its place, as `DsFilePlacer` does.
PLACED = """[ [ '{under}' asFileReference exists ] whileFalse: [ (Delay forMilliseconds: 200) wait ].
'{to}' asFileReference exists ifFalse: [
	'{to}' asFileReference parent ensureCreateDirectory.
	'{from}' asFileReference copyTo: '{to}' asFileReference ] ] forkAt: Processor lowIOPriority.
"""

# How a run ended. Every one but `completed` is a result of its own.
COMPLETED = "completed"
LOAD_ERROR = "load-error"
LOAD_DEBUGGER = "load-debugger"
LOAD_HANG = "load-hang"
LOAD_CRASH = "load-crash"
LOAD_EXIT = "load-exit"
EXITED = "exited"
STOPPED = "stopped"
TOO_SLOW = "too-slow"
TOO_MANY = "too-many-restarts"


class Runner:
    def __init__(self, store, sandbox, mirrors, test_limit=TEST_LIMIT, load_limit=LOAD_LIMIT, run_limit=RUN_LIMIT, log=print):
        self.store = store
        self.sandbox = sandbox
        self.mirrors = mirrors
        self.test_limit = test_limit
        self.load_limit = load_limit
        self.run_limit = run_limit
        self.log = log
        self.version = digest_of_files(REPOSITORY / "src", IN_THE_IMAGE)

    # Images

    def prepare(self, image):
        """Answer a copy of the image that holds the runner, with the catalogue of the image beside it."""
        key = f"{image.key}-{self.version}-{self.sandbox.system}"
        folder = self.store.folder("prepared") / key
        with self.store.lock(f"prepare-{key}"):
            if not folder.exists():
                self.log(f"preparing {image.label}")
                with self.store.work_folder() as work, self.store.new_folder(folder) as building:
                    catalogue = self.sandbox.path(work, "catalogue.jsonl")
                    code = (f"Metacello new baseline: 'Downstream'; repository: 'tonel://{self.sandbox.runner}'; "
                            "load: #('Core'). (Smalltalk classNamed: 'DsCatalogue') writeFile: "
                            f"'{catalogue}'. Smalltalk snapshot: true andQuit: true")
                    self.evaluate(image, work, code, 600)
                    if not (work / "catalogue.jsonl").exists():
                        raise Problem(f"the runner does not load in {image.label}: {tail(work / 'output.txt')}")
                    for name in (PACKED, "catalogue.jsonl"):
                        shutil.move(work / name, building / name)
            os.utime(folder)  # `clean` deletes what was not used for long
        return replace(image, folder=folder, file=image.file_name)

    def evaluate(self, image, work, code, limit):
        with open(work / "output.txt", "wb") as output:
            started = self.sandbox.start(image, work, ["eval", code], output, keep=PACKED)
            try:
                started.process.wait(limit)
            except subprocess.TimeoutExpired:
                self.sandbox.stop(started)
            return self.sandbox.finish(started)

    # Runs

    def new_record(self, image, project):
        return {"project": project.name, "commit": project.commit, "image": image.as_json(), "outcome": COMPLETED,
                "sandbox": self.sandbox.kind, "load": {}, "tests": {}, "background": [], "warnings": [], "conflicts": [],
                "probeErrors": [], "missingPackages": [], "hits": [], "restarts": 0, "seconds": 0}

    def load(self, image, project, folder, probes=(), save=True):
        """Load `project` in `image`. Answer the record, and the loaded image in `folder`, or None when it did not load.

        Without `save`, only what the image wrote down about the project is kept.
        """
        prepared = self.prepare(image)
        for _ in range(MISSING_LIMIT):
            record = self.new_record(image, project)
            request = {"load": project.load_request(), "settle": project.settle if save else 0, "probes": list(probes), "save": save}
            outcome, _, missing = self.start(prepared, project, record, request, folder)
            if not missing:
                break
            for host, owner, name in missing:
                self.log(f"{project.name}: fetching {owner}/{name}")
                self.mirrors.ensure(host, owner, name)
        else:
            raise Problem(f"{project.name} asks for more than {MISSING_LIMIT} repositories")
        record["outcome"] = outcome
        if outcome == COMPLETED:
            self.mirrors.remember(project, [c["url"] for c in record["load"]["commits"]])
        loaded = replace(prepared, folder=folder) if outcome == COMPLETED else None
        return record, loaded

    def test(self, loaded, project, record, only=None, spies=()):
        """Run the tests of a loaded project. Add them to the record. A test that ends the image is not run again."""
        skip = list(project.skip)
        while True:
            request = {"packages": project.tests, "settle": project.settle, "timeLimit": self.test_limit, "skip": skip,
                       "spies": list(spies)}
            if only is not None:
                request["only"] = list(only)
            outcome, ended_by, _ = self.start(loaded, project, record, request)
            if ended_by is None or record["restarts"] == RESTARTS:
                record["outcome"] = TOO_MANY if ended_by else outcome
                return record
            skip = [*project.skip, *record["tests"]]
            record["restarts"] += 1

    def update(self, loaded, project, first, change, folder):
        """Load a change to Pharo in an image that holds the project. Answer the record, and the image or None.

        `first` is the record of the load of the project, and `change` a folder that `PharoSources` made.
        """
        record = self.new_record(loaded, project)
        names = read_json(change / "change.json")
        outcome, _, _ = self.start(loaded, project, record, {"change": names, "settle": project.settle, "save": True}, folder, change)
        changed = record.pop("changed", None)
        if outcome != COMPLETED or not changed:
            record["outcome"], record["load"] = outcome, {}
            return record, None
        record["load"] = {**first["load"], "undeclared": first["load"]["undeclared"] + changed["undeclared"]}
        return record, replace(loaded, folder=folder)

    def run(self, image, project, folder, probes=(), **options):
        record, loaded = self.load(image, project, folder, probes)
        if loaded:
            self.test(loaded, project, record, **options)
        return record, loaded

    def start(self, image, project, record, request, folder=None, change=None):
        """Start the image once. Answer how it ended, the test that ended it, and the repositories that it misses.

        With `folder`, what it saves at the end goes there: the image, and what it wrote down about the project.
        """
        began = time.time()
        with self.store.work_folder() as work:
            request["journal"] = self.sandbox.path(work, "journal.jsonl")
            if change:
                shutil.copytree(change / "src", work / "change")
                request["change"]["folder"] = self.sandbox.path(work, "change")
            if "load" in request:
                request["inventory"] = self.sandbox.path(work, "inventory.jsonl")
                request["load"]["files"] = [self.file_for(work, f) for f in project.files]
            write_json(work / "request.json", request)
            with open(work / "output.txt", "wb") as output:
                code = f"DsRun runFile: '{self.sandbox.path(work, 'request.json')}'"
                before = self.mirrors.there()
                started = self.sandbox.start(image, work, ["eval", code], output, keep=PACKED if request.get("save") else "",
                                             display="display" in project.needs)
                stop = self.watch(started, work / "journal.jsonl", self.load_limit if folder else self.test_limit + GRACE)
                code, no_memory = self.sandbox.finish(started)
            if self.sandbox.stopping:
                raise Problem("stopped")
            events = read_json_lines(work / "journal.jsonl")
            end = {"hang": stop == "hang", "slow": stop == TOO_SLOW, "code": code, "memory": no_memory, "crash": crash_summary(work),
                   "output": tail(work / "output.txt", 20000)}
            missing = []
            if "load" in request and not any(e["event"] == "loaded" for e in events):
                text = " ".join(e.get("text", "") for e in events if e["event"] in ("stopped", "warning"))
                missing = self.mirrors.missing_in(text + end["output"], before)
            outcome, ended_by = self.read(events, end, record)
            if folder and outcome == COMPLETED:
                for name in (PACKED, "inventory.jsonl"):
                    if (work / name).exists():
                        shutil.move(work / name, folder / name)
        record["seconds"] = round(record["seconds"] + time.time() - began, 1)
        return outcome, ended_by, missing

    def run_script(self, image, project, path, limit=SCRIPT_LIMIT):
        """Run a script of a report as a reader would. Answer whether the project loaded, and the exit code; None for a hang.

        A script registers its dependencies, and Metacello then reads baselines that the run did not need. So a script can
        miss a repository too. `limit` is the seconds that the last step can take.
        """
        for _ in range(MISSING_LIMIT):
            before = self.mirrors.there()
            loaded, code, output = self.try_script(image, project, path, limit)
            missing = self.mirrors.missing_in(output, before) if code else []
            if not missing:
                break
            for host, owner, name in missing:
                self.log(f"{project.name}: fetching {owner}/{name} for {path.name}")
                try:
                    self.mirrors.ensure(host, owner, name)
                except Problem as problem:
                    self.log(f"{project.name}: {problem}")
                    return loaded, code
        return loaded, code

    def try_script(self, image, project, path, limit):
        with self.store.work_folder() as work:
            shutil.copy(path, work / "script.st")
            added = MIRRORED + "".join(PLACED.format(**self.file_for(work, f)) for f in project.files)
            (work / "added.st").write_text(added, encoding="utf-8")
            files = [self.sandbox.path(work, "added.st"), self.sandbox.path(work, "script.st")]
            loaded = True
            if "--save" in path.read_text(encoding="utf-8"):
                code = self.script_step(image, project, work, ["st", "--save", "--quit", *files], keep=PACKED)
                loaded = code == 0 and (work / PACKED).exists()
                if loaded:
                    (work / "loaded").mkdir()
                    shutil.move(work / PACKED, work / "loaded" / PACKED)
            if loaded:
                stock = replace(image, folder=work / "loaded", file=image.file_name) if (work / "loaded").exists() else image
                code = self.script_step(stock, project, work, ["st", "--quit", *files], limit=limit)
            shutil.copy(work / "output.txt", path.with_name(f"{path.stem}-{image.key}.txt"))
            return loaded, code, tail(work / "output.txt", 20000)

    def script_step(self, image, project, work, arguments, keep="", limit=SCRIPT_LIMIT):
        with open(work / "output.txt", "ab") as output:
            started = self.sandbox.start(image, work, arguments, output, keep=keep, display="display" in project.needs)
            hang = False
            try:
                started.process.wait(limit)
            except subprocess.TimeoutExpired:
                self.sandbox.stop(started)
                hang = True
            code, _ = self.sandbox.finish(started)
        return None if hang else code

    def file_for(self, work, file):
        """Put a file that the project would download into the folder of the run."""
        name = hashlib.sha256(file["url"].encode()).hexdigest()[:12] + "-" + file["url"].rsplit("/", 1)[1]
        kept = download(self.store, file["url"], self.store.folder("downloads") / "files" / name)
        shutil.copy(kept, work / name)
        return {"from": self.sandbox.path(work, name), "under": file["under"], "to": file["to"]}

    def watch(self, started, journal, limit):
        """Wait for the image. End it when it says nothing for longer than `limit` seconds, or runs for too long in all.

        Answer `hang`, `too-slow`, or None when it ended by itself.
        """
        began = time.time()
        size, since = 0, began
        while started.process.poll() is None:
            time.sleep(0.2)
            now = journal.stat().st_size if journal.exists() else 0
            if now != size:
                size, since = now, time.time()
            ends = "hang" if time.time() - since > limit else TOO_SLOW if time.time() - began > self.run_limit else None
            if ends:
                self.sandbox.stop(started)
                return ends
        return None

    def read(self, events, end, record):
        """Add the events of one image to the record. Answer how it ended, and the test that ended it, if one did."""
        running = None
        starting = []  # the tests of a class whose resources start
        finished = stopped = None
        loading = not record["load"]
        for event in events:
            kind = event.pop("event")
            if kind == "started":
                record["vm"], record["pharo"] = version_line(event["vm"]), event["pharo"]
            elif kind == "loaded":
                record["load"] = event
            elif kind == "changed":
                record["changed"] = event
            elif kind == "suite":
                starting = event["tests"]
            elif kind == "start":
                running, starting = event["test"], []
            elif kind == "end":
                running = None
                record["tests"][event.pop("test")] = event
            elif kind == "suite-error":
                name = event.pop("test") + SUITE
                for test in starting or [name]:
                    record["tests"][test] = {**event, "result": "error"}
                starting = []
            elif kind == "stopped":
                stopped = event
            elif kind == "finished":
                finished = True
            elif kind == "hit":
                record["hits"].append(event["method"])
            elif kind == "tests":
                record.setdefault("count", event["count"])
            elif kind in LISTS:
                record[LISTS[kind]].append(event)
        if finished and (end["code"] == 0 or not loading):
            return COMPLETED, None
        if end["slow"] and not loading:
            record["error"] = {"class": "", "text": f"the tests take longer than {self.run_limit} seconds", "stack": []}
            return TOO_SLOW, None
        ended = [running] if running else starting
        if ended and not stopped:
            result = "hang" if end["hang"] else "crash" if crashed(end) else "exit"
            for test in ended:
                record["tests"][test] = {"result": result, "class": "", "text": reason(end), "stack": frames(end)}
            return COMPLETED, ended[0]
        return self.ended(end, stopped, loading, record), None

    def ended(self, end, stopped, loading, record):
        """Name a run that ended outside a test."""
        if stopped:
            record["error"] = stopped
            if not loading:
                return STOPPED
            return LOAD_DEBUGGER if stopped["class"] in ("Halt", "HaltOnce", "Break") else LOAD_ERROR
        said = None if crashed(end) or end["hang"] or end["slow"] else printed_error(end["output"])
        record["error"] = said or {"class": "", "text": reason(end), "stack": frames(end)}
        if end["hang"] or end["slow"]:
            return LOAD_HANG if loading else "hang"
        if crashed(end):
            return LOAD_CRASH if loading else "crash"
        return LOAD_EXIT if loading else EXITED


LISTS = {"background": "background", "warning": "warnings", "conflict": "conflicts", "probe-error": "probeErrors",
         "missing-package": "missingPackages"}


def version_line(text):
    """The VM answers several lines. One of them has its version, its commit and its date."""
    return next((line.strip() for line in text.splitlines() if "Commit:" in line), text.split("\n")[0])


def printed_error(output):
    """Read the error that an image without the journal prints before it quits, such as one of its start.

    The image prints it in red, with the stack below the text. A frame such as `Sub(Super)>>foo` runs `Super>>foo`.
    """
    printed = re.findall(r"\x1b\[31m(.*?)\x1b\[0m(.*?)(?=\x1b|\Z)", output, re.S)
    if not printed:
        return None
    text, below = printed[-1][0].strip(), printed[-1][1]
    frames = [f"{sup or cls}>>{selector}" for cls, sup, selector in
              re.findall(r"^(?:\[ \] in )*([\w ]+?)(?:\(([\w ]+)\))?>>([\w:]+|[^\w\s]+)", below, re.M)]
    error = {"class": "", "text": text[:2000], "details": {}, "stack": [{"method": f, "receiver": "", "package": ""} for f in frames[:60]]}
    unknown = re.match(r"Instance of ([\w ]+?) did not understand #(\S+)", text)
    if unknown:
        error.update({"class": "MessageNotUnderstood", "details": {"receiver": unknown[1], "selector": unknown[2]}})
    return error


def crashed(end):
    return bool(end["crash"] or end["memory"] or end["code"] >= 128 or end["code"] < 0)


def reason(end):
    if end["hang"] or end["slow"]:
        return "nothing happened any more"
    if end["memory"]:
        return "the image used all the memory that it may use"
    if end["crash"]:
        return end["crash"]["reason"]
    return f"the image ended with code {end['code']}. {end['output'][-300:]}"


def frames(end):
    return [{"method": f, "receiver": "", "package": ""} for f in (end["crash"] or {}).get("frames", [])]


def tail(path, size=4000):
    if not path.exists():
        return ""
    return path.read_bytes()[-size:].decode("utf-8", "replace")
