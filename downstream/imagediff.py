"""The change itself: the difference between the catalogues of two images."""

import functools
import re
from difflib import SequenceMatcher

from .store import read_json, write_json

SIMILAR = 0.6
FORMAT = 3  # of the file that holds a change: another number makes it again


class Catalogue:
    """The classes and methods of an image, or of a project.

    `sent` has the names that the code of the image sends or holds as a symbol, and those of its tests. `packages` has the
    repository of each package of a project. `unloaded` has the lines about packages that are in the repository of the
    project and that the load left out, and `unread` what the image could not read.
    """

    def __init__(self, entries):
        self.classes, self.methods, self.globals, self.packages, self.sent = {}, {}, {}, {}, {}
        self.unloaded, self.unread = [], []
        for entry in entries:
            if entry.get("unloaded"):
                self.unloaded.append(entry)
                continue
            kind = entry["kind"]
            if kind == "class":
                self.classes[entry["name"]] = entry
            elif kind == "method":
                self.methods[entry["class"], entry["selector"]] = entry
                if "usesError" in entry:
                    self.unread.append(f"{entry['class']}>>#{entry['selector']}")
            elif kind == "unread":
                self.unread.append(entry["name"])
            elif kind == "package":
                self.packages[entry["name"]] = entry["repository"]
            elif kind == "sent":
                self.sent[entry["name"]] = set(entry["selectors"])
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

    def answered(self, name, selector):
        """Answer the class where an instance of `name` finds `selector`, or None. What a trait gives counts too.

        The answer is `False` when the superclasses are not all known, so that nothing can be said.
        """
        side = " class" if name.endswith(" class") else ""
        base, steps = name.removesuffix(" class"), 0
        while base:
            entry = self.classes.get(base)
            if entry is None or steps > 200:
                return False
            if (base + side, selector) in self.methods or selector in entry.get("classFromTraits" if side else "fromTraits", ()):
                return base + side
            base, steps = entry["superclass"], steps + 1
        return self.answered("Class", selector) if side else None

    @functools.cached_property
    def subclasses(self):
        """Answer {class: the names of its direct subclasses}."""
        found = {}
        for name, entry in self.classes.items():
            found.setdefault(entry["superclass"], []).append(name)
        return found

    def below(self, name):
        """Answer the names of all the subclasses of a class, on the same side."""
        side = " class" if name.endswith(" class") else ""
        found, left = [], [name.removesuffix(" class")]
        while left:
            children = self.subclasses.get(left.pop(), [])
            found += [child + side for child in children]
            left += children
        return found

    @functools.cached_property
    def implementors(self):
        """Answer {selector: the classes that have a method for it, from a trait or not}."""
        found = {}
        for owner, selector in self.methods:
            found.setdefault(selector, set()).add(owner)
        for name, entry in self.classes.items():
            for key, side in (("fromTraits", ""), ("classFromTraits", " class")):
                for selector in entry.get(key, ()):
                    found.setdefault(selector, set()).add(name + side)
        return found

    def find(self, name, selector):
        """Answer the method that an instance of `name` runs for `selector`."""
        for owner in self.lookup_path(name):
            if (owner, selector) in self.methods:
                return self.methods[owner, selector]
        return None

    def with_project(self, project):
        """Answer a catalogue that holds a project too. A package of Pharo that the project brings takes the place of Pharo's."""
        both, kept = Catalogue([]), self
        if project.packages.keys() & self.package_names:
            kept = self.without(project.packages)
        both.classes = {**kept.classes, **project.classes}
        both.methods = {**kept.methods, **project.methods}
        both.globals = self.globals
        both.packages = project.packages
        both.sent = self.sent
        return both

    def without(self, packages):
        """Answer a catalogue without some packages."""
        found = Catalogue([])
        found.classes = {name: entry for name, entry in self.classes.items() if entry["package"] not in packages}
        found.methods = {key: entry for key, entry in self.methods.items() if entry["package"] not in packages}
        found.globals, found.sent = self.globals, self.sent
        found.packages = {name: address for name, address in self.packages.items() if name not in packages}
        found.unloaded, found.unread = self.unloaded, self.unread
        return found

    def with_unloaded(self):
        """Answer the project as if its other packages were loaded too, and the names of these packages."""
        apart = Catalogue([{**entry, "unloaded": False} for entry in self.unloaded])
        both = Catalogue([])
        both.classes, both.methods = {**apart.classes, **self.classes}, {**apart.methods, **self.methods}
        both.packages = {**self.packages, **apart.packages}
        return both, set(apart.packages)

    def own(self, pharo):
        """Answer what a project really brings: a package that is the same in Pharo was not replaced."""
        same = set()
        for package in self.packages.keys() & pharo.package_names:
            mine, theirs = ({key: m["source"] for key, m in c.methods.items() if m["package"] == package} for c in (self, pharo))
            if mine == theirs:
                same.add(package)
        return self.without(same) if same else self

    @functools.cached_property
    def package_names(self):
        """Answer the packages of an image. One that only extends classes of others is known by its methods."""
        return {entry["package"] for entry in [*self.classes.values(), *self.methods.values()]}

    @functools.cached_property
    def names_sent(self):
        """Answer everything that can be the name of a message in this image, its tests included."""
        return set().union(*self.sent.values())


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


def plain(source):
    """A source without its comments and its layout, so that only what it does is compared."""
    # One pattern takes a character, a string or a comment, whichever begins first: a quote inside another says nothing.
    literals = []

    def take(found):
        if not found[1]:
            return " "
        literals.append(found[1])
        return "\0"

    kept = re.sub(r"""(\$.|'[^']*')|"[^"]*"|\s+""", take, source, flags=re.S)
    kept = re.sub(r"\s*([\[\]();.^{}|]|\s)\s*", r"\1", kept).strip(" .")
    return re.sub("\0", lambda _: literals.pop(0), kept)


def replacement(method, change_side):
    """Answer what the image itself says to use in place of a method that it removes, or an empty text."""
    if change_side:
        return change_side
    rule = re.search(r"transformWith:\s*'((?:[^']|'')*)'\s*->\s*'((?:[^']|'')*)'", method["source"])
    if rule:
        return "`" + re.sub(r"`[.@{]*", "", rule[2]).replace("''", "'").strip() + "`"
    said = re.search(r"deprecated:\s*'((?:[^']|'')*)'", method["source"])
    if said:
        return "Pharo says: \"" + said[1].replace("''", "'").strip().rstrip(".").replace("`", "'") + "\""
    return f"`#{method['renamed']}`" if method.get("renamed") else ""


def other_side(owner):
    return owner.removesuffix(" class") if owner.endswith(" class") else owner + " class"


def is_deprecated(source):
    return bool(re.search(r"\bself\s+deprecated:|\bdeprecated\b.*\btransformWith:", plain(source)))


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
        for kind in ("classVariables", "slots", "classSlots", "pools"):
            before, after = set(a.classes[name].get(kind, ())), set(b.classes[name].get(kind, ()))
            variables += [{"class": name, "kind": kind, "name": v, "change": "removed"} for v in before - after]
            variables += [{"class": name, "kind": kind, "name": v, "change": "added"} for v in after - before]
    supers = [{"class": n, "before": a.classes[n]["superclass"], "after": b.classes[n]["superclass"]}
              for n in a.classes.keys() & b.classes.keys() if a.classes[n]["superclass"] != b.classes[n]["superclass"]]
    removed = []
    for (owner, selector), method in gone.items():
        method = {**method, "renamed": renamed_method(method, come), "stillAnswers": b.answered(owner, selector) or None}
        side = other_side(owner)
        moved = f"`{side}>>#{selector}`: it is on the other side of the class now" if (side, selector) in come else ""
        removed.append({**method, "instead": replacement(method, moved)})
    return {
        "removedClasses": [{"name": n, "package": a.classes[n]["package"], "renamed": renamed_class(n, added_classes, a, b),
                            "isTrait": a.classes[n].get("isTrait", False)} for n in removed_classes],
        "addedClasses": added_classes,
        "removedMethods": removed,
        "addedMethods": list(come.values()),
        "changedMethods": changed,
        "variables": sorted(variables, key=lambda v: (v["class"], v["name"])),
        "superclasses": sorted(supers, key=lambda s: s["class"]),
        "removedGlobals": {n: a.globals[n].get("alias") for n in sorted(a.globals.keys() - b.globals.keys() - b.classes.keys())},
        "removedPackages": sorted(a.package_names - b.package_names),
        "noLongerSent": sorted(a.sent.get("code", set()) - b.names_sent),
        "newlySent": newly_sent(come, changed, a),
        "noLongerFromTraits": no_longer_from_traits(a, b),
        "deprecatedMethods": [{"class": m["class"], "selector": m["selector"], "instead": replacement(m, "")} for m in changed
                              if is_deprecated(m["source"]) and not is_deprecated(m["before"])],
    }


def newly_sent(come, changed, a):
    """Answer {selector: {a class that has a method for it now: a method that begins to send it}}.

    Only names that no class had before. A message to `self` or `super` asks nothing of another object, and one to an
    object that the method makes itself reaches no other class.
    """
    texts, found = {}, {}
    for owner, selector in come:
        first = selector.split(":")[0]
        if a.implementors.get(selector) or not first.isidentifier():
            continue
        word = re.compile(rf"(?<![\w:]){first}{':' if ':' in selector else '(?![:0-9A-Za-z_])'}")
        named = re.compile(rf"\b{owner.removesuffix(' class')}\b")
        for method in changed:
            if first not in method["source"]:
                continue
            key = (method["class"], method["selector"])
            if key not in texts:
                texts[key] = code_of(method["before"]), code_of(method["source"])
            before, after = texts[key]
            if word.search(after) and not word.search(before) and not to_self(after, word) and not named.search(after):
                found.setdefault(selector, {})[owner] = f"{method['class']}>>#{method['selector']}"
                break
    return found


def code_of(source):
    """A plain source without its strings and symbols, so that each name in it is used and not only said."""
    return re.sub(r"\$.|'[^']*'|#[\w:]+", " ", plain(source))


def to_self(text, word):
    """Whether every send of a message in a plain source is to `self` or `super`."""
    return all(re.search(r"\b(self|super) $", text[:found.start()]) for found in word.finditer(text))


def no_longer_from_traits(a, b):
    """The methods that a class had from a trait and has no more, while the trait can be there still."""
    found = []
    for name in a.classes.keys() & b.classes.keys():
        for key, side in (("fromTraits", ""), ("classFromTraits", " class")):
            for selector in set(a.classes[name].get(key, ())) - set(b.classes[name].get(key, ())):
                if not b.answered(name + side, selector):
                    found.append([name + side, selector])
    return sorted(found)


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

    def __init__(self, data, pharo=None):
        self.data = data
        self.pharo = pharo  # the version, such as 14
        self.removed = {(m["class"], m["selector"]): m for m in data["removedMethods"]}
        self.added = {(m["class"], m["selector"]): m for m in data["addedMethods"]}
        self.changed = {(m["class"], m["selector"]): m for m in data["changedMethods"]}
        self.removed_classes = {c["name"]: c for c in data["removedClasses"]}
        self.removed_variables = [v for v in data["variables"] if v["change"] == "removed"]
        self.superclasses = {s["class"]: s for s in data["superclasses"]}
        self.deprecated = {(m["class"], m["selector"]): m for m in data["deprecatedMethods"]}

    @property
    def is_empty(self):
        return not any(self.data.values())

    def summary(self):
        return {"removed classes": len(self.removed_classes), "added classes": len(self.data["addedClasses"]),
                "removed methods": len(self.removed), "added methods": len(self.added), "changed methods": len(self.changed)}


def change_between(store, prepared_a, prepared_b, read):
    """Answer the change between two prepared images. It is computed once."""
    kept = store.folder("changes") / f"{prepared_a.folder.name}--{prepared_b.folder.name}-{FORMAT}.json"
    if not kept.exists():
        a, b = (Catalogue(read(p.folder / "catalogue.jsonl")) for p in (prepared_a, prepared_b))
        write_json(kept, difference(a, b))
    return Change(read_json(kept), int(prepared_b.series))
