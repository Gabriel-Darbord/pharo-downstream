"""The change itself: the difference between the catalogues of two images."""

import functools
import re
from difflib import SequenceMatcher

from .store import read_json, write_json

SIMILAR = 0.6


class Catalogue:
    """The classes and methods of an image, or of a project."""

    def __init__(self, entries):
        self.classes, self.methods, self.globals = {}, {}, {}
        for entry in entries:
            kind = entry["kind"]
            if kind == "class":
                self.classes[entry["name"]] = entry
            elif kind == "method":
                self.methods[entry["class"], entry["selector"]] = entry
            else:
                self.globals[entry["name"]] = entry

    @functools.cached_property
    def by_class(self):
        """Answer {class: [(class or class side, selector)]}."""
        found = {}
        for owner, selector in self.methods:
            found.setdefault(owner.removesuffix(" class"), []).append((owner, selector))
        return found

    def lookup_path(self, name):
        """Answer the classes where a message to an instance of `name` is looked up."""
        path = []
        meta = name.endswith(" class")
        base = name.removesuffix(" class")
        while base and base in self.classes and len(path) < 200:
            entry = self.classes[base]
            suffix = " class" if meta else ""
            path.append(base + suffix)
            path += [t + (" classTrait" if meta else "") for t in entry.get("traits", [])]
            base = entry["superclass"]
        if meta:
            path += self.lookup_path("Class")
        return path

    def find(self, name, selector):
        """Answer the method that an instance of `name` runs for `selector`."""
        for owner in self.lookup_path(name):
            if (owner, selector) in self.methods:
                return self.methods[owner, selector]
        return None

    def with_project(self, project):
        """Answer a catalogue that holds a project too."""
        both = Catalogue([])
        both.classes = {**self.classes, **project.classes}
        both.methods = {**self.methods, **project.methods}
        both.globals = self.globals
        return both


def similarity(a, b):
    if a == b:
        return 1.0
    matcher = SequenceMatcher(None, a, b, autojunk=False)
    return matcher.ratio() if matcher.real_quick_ratio() > SIMILAR else 0.0


def body(method):
    """The source without the names of the method and of its arguments."""
    text = method["source"]
    first, _, rest = text.partition("\n")
    return re.sub(r"\s+", " ", rest or first).strip()


def difference(a, b):
    """Answer what `b` has removed, added, renamed and written again."""
    removed_classes = sorted(a.classes.keys() - b.classes.keys())
    added_classes = sorted(b.classes.keys() - a.classes.keys())
    gone = {key: m for key, m in a.methods.items() if key not in b.methods}
    come = {key: m for key, m in b.methods.items() if key not in a.methods}
    changed = [{**b.methods[key], "before": m["source"]} for key, m in a.methods.items()
               if key in b.methods and b.methods[key]["source"] != m["source"]]
    variables = []
    for name in a.classes.keys() & b.classes.keys():
        for kind in ("classVariables", "slots", "classSlots"):
            before, after = set(a.classes[name][kind]), set(b.classes[name][kind])
            variables += [{"class": name, "kind": kind, "name": v, "change": "removed"} for v in before - after]
            variables += [{"class": name, "kind": kind, "name": v, "change": "added"} for v in after - before]
    supers = [{"class": n, "before": a.classes[n]["superclass"], "after": b.classes[n]["superclass"]}
              for n in a.classes.keys() & b.classes.keys() if a.classes[n]["superclass"] != b.classes[n]["superclass"]]
    return {
        "removedClasses": [{"name": n, "package": a.classes[n]["package"], "renamed": renamed_class(n, added_classes, a, b)}
                           for n in removed_classes],
        "addedClasses": added_classes,
        "removedMethods": [{**m, "renamed": renamed_method(m, come)} for m in gone.values()],
        "addedMethods": list(come.values()),
        "changedMethods": changed,
        "variables": sorted(variables, key=lambda v: (v["class"], v["name"])),
        "superclasses": sorted(supers, key=lambda s: s["class"]),
        "removedGlobals": {n: a.globals[n].get("alias") for n in sorted(a.globals.keys() - b.globals.keys() - b.classes.keys())},
    }


def renamed_class(name, added, a, b):
    """Answer the new class that has most of the selectors of the old one. A class of few methods must have its name too."""
    def selectors(catalogue, wanted):
        return {(c.endswith(" class"), s) for c, s in catalogue.by_class.get(wanted, ())}
    mine = selectors(a, name)
    best, best_score = None, SIMILAR
    for other in added:
        theirs = selectors(b, other)
        score = len(mine & theirs) / len(mine | theirs) if mine | theirs else 1
        if len(mine) < 4 and (similarity(name, other) < 0.7 or a.classes[name]["superclass"] != b.classes[other]["superclass"]):
            score = 0
        if score > best_score:
            best, best_score = other, score
    return best


def renamed_method(method, added):
    """Answer the new selector of the same class whose method has nearly the same body."""
    best, best_score = None, 0.8
    if len(body(method)) < 12:
        return None
    for (owner, selector), other in added.items():
        if owner == method["class"] and selector.count(":") == method["selector"].count(":"):
            score = similarity(body(method), body(other))
            if score > best_score:
                best, best_score = selector, score
    return best


class Change:
    """The difference, ready to be asked."""

    def __init__(self, data):
        self.data = data
        self.removed = {(m["class"], m["selector"]): m for m in data["removedMethods"]}
        self.added = {(m["class"], m["selector"]): m for m in data["addedMethods"]}
        self.changed = {(m["class"], m["selector"]): m for m in data["changedMethods"]}
        self.removed_classes = {c["name"]: c for c in data["removedClasses"]}
        self.removed_variables = [v for v in data["variables"] if v["change"] == "removed"]
        self.superclasses = {s["class"]: s for s in data["superclasses"]}

    @property
    def is_empty(self):
        return not any(self.data.values())

    def summary(self):
        return {"removed classes": len(self.removed_classes), "added classes": len(self.data["addedClasses"]),
                "removed methods": len(self.removed), "added methods": len(self.added), "changed methods": len(self.changed)}


def change_between(store, prepared_a, prepared_b, read):
    """Answer the change between two prepared images. It is computed once."""
    kept = store.folder("changes") / f"{prepared_a.folder.name}--{prepared_b.folder.name}.json"
    if not kept.exists():
        a, b = (Catalogue(read(p.folder / "catalogue.jsonl")) for p in (prepared_a, prepared_b))
        write_json(kept, difference(a, b))
    return Change(read_json(kept))
