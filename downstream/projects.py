"""The list of projects, as data in `projects/`."""

import re
from dataclasses import dataclass, field
from pathlib import Path

from .store import REPOSITORY, Problem, read_json

FOLDER = REPOSITORY / "projects"
ADDRESS = re.compile(r"(github|gitlab|bitbucket)://([^/]+)/([^/:]+)(?::([^/]*))?(?:/(.+))?")
HOST = {"github": "github.com", "gitlab": "gitlab.com", "bitbucket": "bitbucket.org"}


@dataclass
class Project:
    name: str
    repository: str
    baseline: str
    tests: list
    groups: list = field(default_factory=list)
    pharo: list = field(default_factory=list)
    needs: list = field(default_factory=list)
    settle: int = 3
    quick: bool = False
    kind: str = ""
    why: str = ""
    skip: list = field(default_factory=list)
    files: list = field(default_factory=list)
    commit: str = ""

    @property
    def parts(self):
        return ADDRESS.fullmatch(self.repository).groups()

    @property
    def address(self):
        scheme, owner, name, _, folder = self.parts
        return f"{scheme}://{owner}/{name}:{self.commit}" + (f"/{folder}" if folder else "")

    @property
    def web(self):
        scheme, owner, name, _, _ = self.parts
        return f"https://{HOST[scheme]}/{owner}/{name}"

    def load_request(self):
        return {"baseline": self.baseline, "repository": self.address, "groups": self.groups}

    def lock(self, mirrors, commit=None, refresh=False):
        """Choose the commit that every image loads."""
        scheme, owner, name, branch, _ = self.parts
        path = mirrors.ensure(HOST[scheme], owner, name)
        if refresh:
            mirrors.refresh(path)
        self.commit = mirrors.commit(path, commit or branch)
        return self

    def supports(self, series):
        return not self.pharo or str(series) in map(str, self.pharo)


def read_project(path):
    data = read_json(path)
    unknown = set(data) - set(Project.__dataclass_fields__)
    if unknown:
        raise Problem(f"{path} has unknown keys: {', '.join(sorted(unknown))}")
    project = Project(name=data.pop("name", path.stem), **data)
    if not ADDRESS.fullmatch(project.repository):
        raise Problem(f"{path}: {project.repository} is not an address such as github://owner/name:branch/src")
    return project


def read_projects(folder=FOLDER):
    return {p.name: p for p in (read_project(path) for path in sorted(Path(folder).glob("*.json")))}


def choose(names, everything=False, folder=FOLDER):
    """Answer the projects for `Bloc`, `Bloc@badee14273`, or the path of a project file; the quick ones for no name."""
    known = read_projects(folder)
    if everything and names:
        raise Problem("give projects or --all, not both")
    if not names:
        return [(project, None) for project in known.values() if everything or project.quick]
    by_name = {name.lower(): project for name, project in known.items()}
    chosen = []
    for name in names:
        wanted, _, commit = name.partition("@")
        if wanted.endswith(".json"):
            project = read_project(Path(wanted))
        elif wanted.lower() in by_name:
            project = by_name[wanted.lower()]
        else:
            raise Problem(f"there is no project {wanted}. The list has: {', '.join(known)}")
        chosen.append((project, commit or None))
    return chosen
