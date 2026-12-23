"""Why something is new: the likely cause of a failure, and the failures that share it.

A cause has a confidence. `likely`: the error itself names what the change took away. `guess`: the change touched a
method that the failure went through, and nothing more is known. `confirmed`: with that part of the old image put back,
the failure is gone. See docs/causes.md.
"""

import re
from dataclasses import dataclass, field

from .compare import normal, top_frame

CONFIRMED, LIKELY, GUESS, UNKNOWN = "confirmed", "likely", "guess", "unknown"


@dataclass
class Cause:
    text: str
    confidence: str
    probe: list = None  # the parts of the old image to put back, to see whether the failure is gone
    subject: str = ""


@dataclass(eq=False)
class Group:
    """Failures with the same cause."""

    findings: list
    causes: list = field(default_factory=list)
    scope: str = "test"
    only: list = field(default_factory=list)
    example: dict = None
    script: str = None
    checked: dict = None
    tried: list = field(default_factory=list)

    @property
    def cause(self):
        return self.causes[0] if self.causes else Cause("no part of the change that the error or its stack names", UNKNOWN)

    @property
    def first(self):
        """The failure to show: a test when there is one, because a test can be run alone."""
        return self.example or min(self.findings, key=lambda f: (f["kind"] != "test", f["error"]["result"] in ("hang", "crash"), f["name"]))

    @property
    def tests(self):
        return [f["name"] for f in self.findings if f["kind"] == "test"]


class Explainer:
    def __init__(self, change, before, after, project, undeclared=()):
        """`before` and `after` are the catalogues of both images, `project` the one of the project."""
        self.change = change
        self.before = before.with_project(project)
        self.after = after.with_project(project)
        self.pharo_after = after
        self.project = project
        self.undeclared = {v["name"]: v["users"] for v in undeclared}

    def group(self, findings):
        """Put the failures with the same cause together, the largest group first."""
        groups = {}
        for finding in findings:
            causes = self.causes(finding["error"])
            named = causes and causes[0].confidence == LIKELY
            key = causes[0].text if named else self.shape(finding["error"])
            groups.setdefault(key, Group([], causes)).findings.append(finding)
        return sorted(groups.values(), key=lambda g: (-len(g.findings), g.first["name"]))

    def shape(self, error):
        details = error.get("details") or {}
        return (error["result"], error.get("class", ""), details.get("selector") or normal(error.get("text")), top_frame(error))

    def causes(self, error):
        """Answer what can explain an error, the best first."""
        found = [*self.names_gone(error), *self.message_gone(error), *self.variable_gone(error), *self.named_in_text(error),
                 *self.overridden(error), *self.on_stack(error)]
        unique = {}
        for cause in found:
            unique.setdefault(cause.text, cause)
        return sorted(unique.values(), key=lambda c: c.confidence != LIKELY)

    # What the error names

    def names_gone(self, error):
        """A class, a class variable or a global that the project reads, and that is gone."""
        frames = {frame["method"] for frame in error.get("stack") or []}
        text = error.get("text") or ""
        in_text = [name for name in self.undeclared if re.search(rf"\b{re.escape(name)}\b", text)]
        for name in in_text or [name for name, users in self.undeclared.items() if frames & set(users)]:
            yield self.gone(name, self.undeclared[name])

    def gone(self, name, users=()):
        owner = {user.split(">>")[0].removesuffix(" class") for user in users}
        for variable in self.change.removed_variables:
            if variable["name"] == name and (not owner or self.reaches(owner, variable["class"])):
                kind = {"classVariables": "class variable", "slots": "instance variable"}.get(variable["kind"], "variable")
                probe = [{"kind": "classVariable", "class": variable["class"], "name": name}]
                return Cause(f"the change removes the {kind} `{name}` of `{variable['class']}`", LIKELY,
                             probe if kind == "class variable" else None, name)
        if name in self.change.removed_classes:
            return self.class_gone(name)
        if name in self.change.data["removedGlobals"]:
            alias = self.change.data["removedGlobals"][name]
            if alias:
                return Cause(f"the change removes the name `{name}`, which was another name of the class `{alias}`", LIKELY,
                             [{"kind": "alias", "name": name, "target": alias}], name)
            return Cause(f"the change removes the global `{name}`", LIKELY, None, name)
        return Cause(f"`{name}` is not defined with the change, and what defined it is not known", GUESS, None, name)

    def reaches(self, owners, wanted):
        return any(wanted in self.before.lookup_path(owner) for owner in owners)

    def class_gone(self, name):
        renamed = self.change.removed_classes[name].get("renamed")
        if renamed:
            return Cause(f"the change renames the class `{name}` to `{renamed}`", LIKELY,
                         [{"kind": "alias", "name": name, "target": renamed}], name)
        return Cause(f"the change removes the class `{name}`", LIKELY, None, name)

    def message_gone(self, error):
        """A message that is not understood, and that was understood before."""
        details = error.get("details") or {}
        selector, receiver = details.get("selector"), details.get("receiver")
        if not selector:
            return
        for owner in self.before.lookup_path(receiver):
            method = self.change.removed.get((owner, selector))
            if method:
                yield self.method_gone(method)
                return
            if (owner, selector) in self.after.methods:
                return

    def method_gone(self, method):
        name = f"{method['class']}>>#{method['selector']}"
        probe = [{"kind": "method", "class": method["class"], "protocol": method["protocol"], "source": method["source"]}]
        if method.get("renamed"):
            text = f"the change renames the method `{name}` to `#{method['renamed']}`"
        else:
            text = f"the change removes the method `{name}`"
        return Cause(text, LIKELY, probe, method["selector"])

    def variable_gone(self, error):
        """An error of a class whose superclass lost an instance variable that the project uses."""
        for frame in (error.get("stack") or [])[:15]:
            owner = frame["method"].split(">>")[0]
            if owner not in self.project.classes:
                continue
            path = self.before.lookup_path(owner)
            for variable in self.change.removed_variables:
                if variable["kind"] == "slots" and variable["class"] in path:
                    source = self.source_of(frame["method"])
                    if re.search(rf"\b{re.escape(variable['name'])}\b", source):
                        yield Cause(f"the change removes the instance variable `{variable['name']}` of `{variable['class']}`",
                                    LIKELY, None, variable["name"])

    def named_in_text(self, error):
        """A class or a method that the text of the error names, such as `key #Foo not found`."""
        words = set(re.findall(r"[A-Za-z_][\w:]*", error.get("text") or ""))
        for name in sorted(words & self.change.removed_classes.keys()):
            yield self.class_gone(name)
        if (error.get("details") or {}).get("selector"):
            return
        for (owner, selector), method in self.change.removed.items():
            if selector in words and (len(selector) > 10 or ":" in selector) and owner.removesuffix(" class") in words:
                yield self.method_gone(method)

    # What the stack goes through

    def overridden(self, error):
        """A method of the project that now takes the place of one that the change adds."""
        frames = {frame["method"] for frame in error.get("stack") or []}
        for (owner, selector), method in self.project.methods.items():
            new = self.shadowed(owner, selector)
            if new and (f"{owner}>>{selector}" in frames or f"{new['class']}>>{selector}" in frames
                        or self.sent_by_the_change(selector, frames)):
                yield Cause(f"the change adds `{new['class']}>>#{selector}`, and the project already has "
                            f"`{owner}>>#{selector}`, which now takes its place", LIKELY,
                            self.unsent(selector) + [{"kind": "without", "class": new["class"], "selector": selector}], selector)

    def sent_by_the_change(self, selector, frames):
        """Whether a method on the stack, new or written again, sends the selector. The error can come after that send."""
        for name in frames:
            owner, _, running = name.partition(">>")
            method = self.change.changed.get((owner, running)) or self.change.added.get((owner, running))
            if method and running != selector and starts_to_send(method, selector):
                return True
        return False

    def unsent(self, selector):
        """The old source of the methods that the change made send the selector.

        To take the new method away is not enough: these would still reach the method of the project.
        """
        return [old_source(method) for method in self.change.changed.values() if starts_to_send(method, selector)]

    def shadowed(self, owner, selector):
        for above in self.pharo_after.lookup_path(owner) or self.after.lookup_path(owner):
            if (above, selector) in self.change.added:
                return self.change.added[above, selector]
        return None

    def on_stack(self, error):
        """A method on the stack that the change wrote again, added or removed."""
        for frame in error.get("stack") or []:
            owner, _, selector = frame["method"].partition(">>")
            yield from self.touched(owner, selector, "is on the stack of the error")

    def touched(self, owner, selector, how):
        method = self.change.changed.get((owner, selector))
        if method:
            yield Cause(f"the change rewrites `{owner}>>#{selector}`, which {how}", GUESS,
                        [old_source(method)], selector)
        elif (owner, selector) in self.change.added:
            yield Cause(f"the change adds `{owner}>>#{selector}`, which {how}", GUESS,
                        [{"kind": "without", "class": owner, "selector": selector}], selector)

    def from_hits(self, hits):
        """What a spied run of the failing test went through, when the stack says nothing."""
        for hit in hits:
            owner, _, selector = hit.partition(">>")
            yield from self.touched(owner, selector, "the failing test runs")

    def from_sends(self, error):
        """The removed or rewritten methods that the failing methods of the project send."""
        for frame in (error.get("stack") or [])[:20]:
            source = self.source_of(frame["method"])
            for (owner, selector), method in self.change.removed.items():
                if len(selector) > 6 and re.search(rf"(?<!\w){re.escape(selector.split(':')[0])}\b", source):
                    cause = self.method_gone(method)
                    cause.confidence = GUESS
                    yield cause

    def source_of(self, name):
        owner, _, selector = name.partition(">>")
        method = self.project.methods.get((owner, selector))
        return method["source"] if method else ""

    def spies(self):
        """The methods to watch in a run with the change: those that it wrote again or added."""
        return [{"class": owner, "selector": selector} for owner, selector in [*self.change.changed, *self.change.added]
                if not owner.endswith("Test")]


def starts_to_send(method, selector):
    """Whether a method of the change sends a selector that its old source did not send."""
    word = re.compile(rf"(?<![\w:#]){re.escape(selector.split(':')[0])}\b")
    return bool(word.search(method["source"])) and not word.search(method.get("before", ""))


def old_source(method):
    return {"kind": "method", "class": method["class"], "protocol": method["protocol"], "source": method["before"]}
