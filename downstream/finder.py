"""The uses of one project as a report shows them: what is gone, the places that still use it, and the links to these places."""

import re

from .imagediff import Catalogue
from .places import Places
from .uses import DEPRECATED, uses_of

SHOWN_NAMES = 20


class Finder:
    """Look at one change for many projects.

    `loaded_in` has the catalogues of the images that the projects were loaded in, when these are not the compared ones.
    """

    def __init__(self, mirrors, change, catalogues, loaded_in=None):
        self.mirrors = mirrors
        self.change = change
        self.catalogues = catalogues
        self.loaded_in = loaded_in or catalogues

    def find(self, project, loads):
        """Answer the uses of a project. `loads` has the record and the inventory of the load on each side, or None."""
        read = [load and Catalogue(load[1]).own(pharo) for load, pharo in zip(loads, self.loaded_in)]
        if not any(read):
            return None
        found, guesses = uses_of(self.change, *self.catalogues, read)
        record = next(load[0] for load in reversed(loads) if load)
        catalogue = next(c for c in reversed(read) if c)
        where = Repositories(self.mirrors, project, record, catalogue)
        said = {}
        for use in found:
            kind = "deprecated" if use["certainty"] == DEPRECATED else "gone"
            thing = said.setdefault((kind, use["change"]), {"kind": kind, **{k: use[k] for k in ("change", "subject", "instead")}, "places": []})
            thing["places"].append(where.place(use))
        names = sorted(guesses.items(), key=lambda pair: (-pair[1], pair[0]))
        return {
            "gone": [without_kind(t) for t in said.values() if t["kind"] == "gone"],
            "deprecated": [without_kind(t) for t in said.values() if t["kind"] == "deprecated"],
            "possible": {"count": sum(guesses.values()), "names": dict(names[:SHOWN_NAMES])},
            "unread": sorted({name for c in read if c for name in c.unread}),
        }


def without_kind(thing):
    return {key: value for key, value in thing.items() if key != "kind"}


class Repositories:
    """The repositories that a load took. A package that the image cannot place has no link."""

    def __init__(self, mirrors, project, record, catalogue):
        self.mirrors = mirrors
        self.project = project
        self.commits = {c["url"]: c["commit"] for c in record["load"].get("commits", []) if re.fullmatch(r"[0-9a-f]{40}", c["commit"])}
        self.packages = catalogue.packages
        self.places = {}

    def of(self, package):
        """Answer the places of the repository of a package. The one of the project has the packages that it did not load."""
        address = self.packages.get(package) or self.project.web
        if address not in self.places:
            commit = self.project.commit if address == self.project.web else self.commits.get(address, "")
            self.places[address] = Places(self.mirrors, address, commit)
        return self.places[address]

    def place(self, use):
        where = self.of(use["package"])
        method = f"{use['class']}>>#{use['selector']}" if use["selector"] else use["class"]
        return {"method": method, "line": use["line"], "how": use["how"], "certainty": use["certainty"], "package": use["package"],
                "repository": where.web, "link": where.link(use["package"], use["class"], use["selector"], use["line"]),
                "loaded": not use.get("unloaded", False)}


def take_shown(uses, groups):
    """Give each group of failures the uses with the same cause, and take them out of the others. One cause is told once."""
    for group in groups:
        names = {variable["name"] for variable in group["undeclared"]}
        mine = [thing for thing in uses["gone"] if thing["subject"] in names or is_named(thing["change"], group)]
        group["uses"] = [place for thing in mine for place in thing["places"]]
        uses["gone"] = [thing for thing in uses["gone"] if thing not in mine]


def is_named(change, group):
    """Whether a likely or confirmed cause names this part of the change. A cause can have several parts."""
    if group["confidence"] not in ("likely", "confirmed"):
        return False
    return bool(re.search(re.escape(change.removeprefix("the change ")) + r"(?=$|;| and |, )", group["cause"]))
