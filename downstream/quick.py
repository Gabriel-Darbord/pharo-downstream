"""The quick look: load each project once, without the change, and look at what its code uses. No test runs."""

import time
from concurrent.futures import ThreadPoolExecutor

from .finder import Finder
from .imagediff import Catalogue, change_between
from .inventory import Inventories
from .runner import COMPLETED
from .store import Problem, claim, claimed, read_json_lines, write_json


class QuickLook:
    def __init__(self, runner, image_a, image_b, folder, load_in=None, jobs=2, log=print):
        self.runner = runner
        self.images = (image_a, image_b)
        self.load_in = load_in or image_a
        self.folder = folder
        self.jobs = jobs
        self.log = log
        self.inventories = Inventories(runner)

    @property
    def settings(self):
        return {"without": self.images[0].as_json(), "with": self.images[1].as_json(), "loadedIn": self.load_in.as_json(),
                "tests": False, "sandbox": self.runner.sandbox.kind}

    def run(self, chosen):
        """Look at every project, and answer the results in the same order."""
        claimed(self.folder, self.settings)
        mirrors = self.runner.mirrors
        mirrors.renew(mirrors.old([project for project, _ in chosen]))
        for project, commit in chosen:
            project.lock(mirrors, commit)
        claim(self.folder, self.settings, {project.name: project.commit for project, _ in chosen}, time.strftime("%Y-%m-%d %H:%M"))
        with mirrors.steady():
            prepared = [self.runner.prepare(image) for image in self.images]
            older = self.load_in.key != self.images[0].key and self.runner.prepare(self.load_in)
            change = change_between(self.runner.store, *prepared, read_json_lines)
            catalogues = [Catalogue(read_json_lines(p.folder / "catalogue.jsonl")) for p in prepared]
            loaded_in = Catalogue(read_json_lines(older.folder / "catalogue.jsonl")) if older else catalogues[0]
            self.finder = Finder(mirrors, change, catalogues, (loaded_in, catalogues[1]))
            pool = ThreadPoolExecutor(max(1, self.jobs))
            try:
                return list(pool.map(self.look, [project for project, _ in chosen]))
            except BaseException:
                self.runner.sandbox.stop_all()
                raise
            finally:
                pool.shutdown(cancel_futures=True)

    def removed_packages(self):
        """Answer the packages that Pharo no longer has."""
        return self.finder.change.data["removedPackages"]

    def look(self, project):
        began = time.time()
        result = {"project": project.name, "commit": project.commit, "web": project.web, "address": project.address}
        if not all(project.supports(image.series) for image in (*self.images, self.load_in)):
            result["skipped"] = f"does not support Pharo {self.images[1].series}"
        else:
            try:
                record, lines = self.inventories.load(self.load_in, project)
                if record["outcome"] == COMPLETED:
                    result["uses"] = self.finder.find(project, ((record, lines), None))
                else:
                    error = record.get("error", {}).get("text", "").split("\n")[0][:200]
                    result["skipped"] = f"does not load in {self.load_in.label} ({record['outcome']}): {error}"
            except Problem as problem:
                if self.runner.sandbox.stopping:
                    raise
                result["skipped"] = str(problem)
        result["seconds"] = round(time.time() - began)
        write_json(self.folder / "projects" / f"{project.name}.json", result)
        count = sum(len(thing["places"]) for thing in (result.get("uses") or {"gone": []})["gone"])
        self.log(f"{project.name}: {result.get('skipped') or (f'{count} uses' if count else 'nothing')} ({result['seconds']} s)")
        return result
