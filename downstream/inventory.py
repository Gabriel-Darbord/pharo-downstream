"""What the projects use, without their tests: each project is loaded in one image, and what its methods use is kept.

One load serves many changes, because what a project uses does not depend on the change. It is made again when a
repository that it took has moved.
"""

import hashlib
import json
import os
import shutil

from .mirrors import HOSTS, git
from .places import ADDRESS
from .runner import COMPLETED
from .store import read_json, read_json_lines, write_json


class Inventories:
    def __init__(self, runner):
        self.runner = runner
        self.store = runner.store

    def folder(self, image, project):
        asked = json.dumps([project.load_request(), project.commit, project.files], sort_keys=True)
        name = f"{project.name}-{hashlib.sha256(asked.encode()).hexdigest()[:12]}"
        return self.store.folder("inventories", f"{image.key}-{self.runner.version}") / name

    def load(self, image, project):
        """Answer the record of the load, and what the image wrote down about the project."""
        folder = self.folder(image, project)
        if folder.exists() and not self.is_good(folder):
            shutil.rmtree(folder)
        if not folder.exists():
            with self.store.work_folder() as work:
                record, _ = self.runner.load(image, project, work, save=False)
                if record["outcome"] != COMPLETED:
                    return record, []
                with self.store.new_folder(folder) as building:
                    shutil.copy(work / "inventory.jsonl", building)
                    write_json(building / "record.json", {**record, "refs": self.refs(record)})
        os.utime(folder)  # `clean` deletes what was not used for long
        return read_json(folder / "record.json"), read_json_lines(folder / "inventory.jsonl")

    def is_good(self, folder):
        record = read_json(folder / "record.json")
        return record["refs"] == self.refs(record)

    def refs(self, record):
        """Answer a short name for the branches and tags of each repository that the load took."""
        mirrors, found = self.runner.mirrors, {}
        for address in [c["url"] for c in record["load"].get("commits", [])]:
            names = ADDRESS.search(address)
            if not names or names[1] not in HOSTS:
                continue
            path = mirrors.path(*names.groups())
            refs = git("-C", path, "for-each-ref", "refs/heads", "refs/tags", check=False)
            found["/".join(names.groups())] = hashlib.sha256(refs.encode()).hexdigest()[:12]
        return found
