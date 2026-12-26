"""Who still uses what a change takes away, from the code alone. Nothing runs here.

An image writes down what each method of a project uses. This side looks each use up in both images, and keeps those that
the old image answers and the new one does not. A use has a certainty:

- `certain`: the code itself says what the receiver is, or nothing in the new image has the name;
- `likely`: the name of a variable, or the messages that it gets, say what the receiver is;
- `possible`: something else still answers the message, and the receiver can be that. This is counted and not reported.

See docs/uses.md.
"""

import functools
import re

from .imagediff import Catalogue, plain, similarity

CERTAIN, LIKELY, POSSIBLE, DEPRECATED = "certain", "likely", "possible", "deprecated"
CREATION = ("new", "new:", "basicNew", "basicNew:")
SAME = ("yourself", "copy", "deepCopy", "shallowCopy", "veryDeepCopy")
ROOTS = ("Object", "ProtoObject")
OTHERS = re.compile(r"Squeak|GemStone|VisualWorks|VASmalltalk|Cuis|Dolphin")
OLDER = re.compile(r"(?:[Uu]pTo|[Uu]ntil|[Bb]efore)(Pharo)?(\d+)")
BASELINE = re.compile(r"(BaselineOf|ConfigurationOf)[A-Z]")
A_COPY = 0.8
SHARED = 3
SENDING = re.compile(r"perform|collect:|select:|reject:|detect:|sort|do:|send:|selector:|Satisfy:|groupedBy:|inject:|sum:|max:|min:"
                     r"|count:|action|value|callback|when", re.I)


def kept_names(change, after):
    """Answer {the old name of a class: the class that it stands for now}, for the names that the change keeps."""
    aliases = {name: after.globals.get(name, {}).get("alias") for name in change.removed_classes if name not in after.classes}
    return {name: alias for name, alias in aliases.items() if alias in after.classes}


def add_name(catalogue, name, other):
    """Add a class that has nothing of its own, so that all that is asked about this name is looked up in the other class."""
    if name not in catalogue.classes and other in catalogue.classes:
        entry = catalogue.classes[other]
        catalogue.classes[name] = {**entry, "name": name, "superclass": other, "traits": [], "pools": [], "slots": [], "classSlots": [],
                                   "classVariables": [], "fromTraits": [], "classFromTraits": []}


def adapted(project, before, after, change):
    """Answer the catalogue of a project as it would be with the change, when it was loaded only without it.

    A class loses what a trait of Pharo gave it and no longer has.
    """
    kept = kept_names(change, after)
    both = before.with_project(project)
    found = Catalogue([])
    found.classes, found.methods = dict(project.classes), project.methods
    found.packages, found.sent = project.packages, project.sent
    for name, entry in project.classes.items():
        used, left = [], list(entry.get("traits", ()))
        while left:
            trait = left.pop()
            if trait in both.classes and trait not in used:
                used.append(trait)
                left += both.classes[trait].get("traits", ())
        gone = {(owner.endswith(" class"), selector) for owner, selector in change.removed
                if owner.removesuffix(" class") in used and not after.answered(now(owner, kept), selector)}
        if gone:
            found.classes[name] = {**entry, "fromTraits": [s for s in entry.get("fromTraits", ()) if (False, s) not in gone],
                                   "classFromTraits": [s for s in entry.get("classFromTraits", ()) if (True, s) not in gone]}
    return found


def now(name, kept):
    """Answer the name that a class, or its class side, has with the change."""
    base = name.removesuffix(" class")
    return kept.get(base, base) + name[len(base):]


class Uses:
    """The uses of one project. `before` and `after` are the catalogues of both images.

    `loaded` are the catalogues of the project from its load without the change and with it. One of them can be None.
    `only` has the packages to look at, when these are not all.
    """

    def __init__(self, change, before, after, loaded, only=None):
        self.change = change
        self.only = only
        without, with_change = loaded
        self.first = without or with_change
        self.project = with_change or adapted(without, before, after, change)
        self.old, self.new = before, after
        self.before, self.after = before.with_project(self.first), after.with_project(self.project)
        self.kept = kept_names(change, self.after)
        for old, new in self.kept.items():  # a load in one of the images says one name, and a load in the other one the other name
            add_name(self.after, old, new)
            add_name(self.before, new, old)
        self.found = []
        self.guesses = {}
        self.unsure = False  # whether the use that is looked at is in a branch that perhaps never runs in these images

    def all(self):
        """Answer what the project uses and no longer finds, the certain ones first. `guesses` then has the counts of the rest."""
        self.definitions()
        for method in filter(self.is_looked_at, self.project.methods.values()):
            for use in method.get("uses", ()):
                self.unsure = use.get("unsure", False)
                getattr(self, use["use"])(method, use)
        self.unsure = False
        self.in_the_place_of_pharo()
        self.standing_for()
        unique = {}
        for use in self.found:
            unique.setdefault((use["class"], use["selector"], use["line"], use["gone"]), use)
        return sorted(unique.values(), key=lambda u: (u["certainty"] != CERTAIN, u["change"], u["class"], u["selector"] or "", u["line"]))

    def is_looked_at(self, entry):
        return (self.only is None or entry["package"] in self.only) and not self.is_for_another_image(entry)

    def is_for_another_image(self, entry):
        """Whether the name of a method says that it is for another Smalltalk or an older Pharo.

        A number is a version when `Pharo` is before it, as in `namesUpToPharo12`, or in a baseline, as in `postLoadUpTo12`.
        """
        name = entry.get("selector") or ""
        if OTHERS.search(name):
            return True
        last = OLDER.search(name)
        is_version = last and (last[1] or BASELINE.match(entry["class"]))
        return bool(is_version and self.change.pharo and int(last[2]) < self.change.pharo)

    def add(self, certainty, kind, method, line, gone, subject, how, instead="", removed=None):
        """Write down one use. `gone` names what the change took away, and `how` says what the method does with it."""
        if certainty == POSSIBLE or self.unsure:
            self.guesses[subject] = self.guesses.get(subject, 0) + 1
            return
        self.found.append({"certainty": certainty, "kind": kind, "gone": gone, "subject": subject, "instead": instead or "", "how": how,
                           "class": method["class"], "selector": method.get("selector"), "line": line, "package": method["package"],
                           "change": removed or f"the change removes {gone}"})

    # Classes that are gone

    def is_there(self, name, catalogue):
        return name in catalogue.classes or name in catalogue.globals

    def class_is_gone(self, name):
        """Whether the change took a class away. Its name can still be there, as another name of the class in its place."""
        return bool(name) and name in self.change.removed_classes and (not self.is_there(name, self.after) or name in self.kept)

    def add_class(self, certainty, kind, method, line, name, how):
        gone = self.change.removed_classes[name]
        what = f"the {'trait' if gone.get('isTrait') else 'class'} `{name}`"
        if name in self.kept:
            self.add(DEPRECATED, kind, method, line, what, name, how, f"`{self.kept[name]}`",
                     f"{self.replaced(name)}, and keeps the old name for now")
            return
        renamed = gone.get("renamed")
        said = f"the change renames {what} to `{renamed}`" if renamed else None
        self.add(certainty, kind, method, line, what, name, how, f"`{renamed}`" if renamed else "", said)

    def replaced(self, name):
        """Say what the change did to a class whose old name stays."""
        kept, what = self.kept[name], f"the {'trait' if self.change.removed_classes[name].get('isTrait') else 'class'} `{name}`"
        return f"the change puts `{kept}` in the place of {what}" if kept in self.old.classes else f"the change renames {what} to `{kept}`"

    def definitions(self):
        """A class or an extension of the project that needs a class that is gone. With the change, it can be missing."""
        for entry in filter(self.is_looked_at, self.first.classes.values()):
            whole = {"class": entry["name"], "selector": None, "package": entry["package"]}
            if self.class_is_gone(entry["superclass"]):
                self.add_class(CERTAIN, "subclass", whole, 1, entry["superclass"], "is a subclass of it")
            for trait in entry.get("traits", ()):
                if self.class_is_gone(trait):
                    self.add_class(CERTAIN, "trait", whole, 1, trait, "uses it")
            for pool in entry.get("pools", ()):
                if self.class_is_gone(pool):
                    self.add_class(CERTAIN, "pool", whole, 1, pool, "takes variables from it")
        for (owner, _), method in self.first.methods.items():
            name = owner.removesuffix(" class")
            if self.is_looked_at(method) and self.class_is_gone(name) and name not in self.first.classes:
                self.add_class(CERTAIN, "extension", method, 1, name, "extends it")

    # What a method names

    def name(self, method, use):
        name = use["name"]
        if self.class_is_gone(name):
            self.add_class(CERTAIN, "class", method, use["line"], name, "names it")
        elif self.is_there(name, self.after):
            return
        elif name in self.change.data["removedGlobals"]:
            alias = self.change.data["removedGlobals"][name]
            said = f"the change removes the name `{name}`, which was another name of the class `{alias}`" if alias else None
            self.add(CERTAIN, "global", method, use["line"], f"the {'name' if alias else 'global'} `{name}`", name, "names it",
                     f"`{alias}`" if alias else "", said)
        else:
            self.lost_variable(method, use["line"], name)

    def variable(self, method, use):
        if use["class"] in self.old.classes:
            self.lost_variable(method, use["line"], use["name"])

    def lost_variable(self, method, line, name):
        """A variable that the class of the method had from a class of Pharo. It can have moved up, and is then still there."""
        owner = method["class"].removesuffix(" class")
        old, new = (self.variables_of(owner, c, method["class"] != owner) for c in (self.before, self.after))
        if name in old and name not in new:
            where, kind = old[name]
            what, said = f"the {kind} `{name}` of `{where}`", None
            if name in self.variables_of(where, self.new, method["class"] != owner):
                said = self.lost_with_superclass(owner, where, what)
                if not said:
                    return
            self.add(CERTAIN, "variable", method, line, what, name, "uses it", removed=said)

    @functools.lru_cache(maxsize=None)
    def variables_of(self, owner, catalogue, class_side):
        """Answer {variable: (the class that has it, what it is)} for the methods of a class."""
        found, steps = {}, 0
        while owner in catalogue.classes and steps < 200:
            entry = catalogue.classes[owner]
            for name in entry["classSlots" if class_side else "slots"]:
                found.setdefault(name, (owner, "instance variable"))
            for name in entry["classVariables"]:
                found.setdefault(name, (owner, "class variable"))
            for pool in entry.get("pools", ()):
                for name in catalogue.classes.get(pool, {}).get("classVariables", ()):
                    found.setdefault(name, (pool, "class variable"))
            owner, steps = entry["superclass"], steps + 1
        return found

    # The messages that a method sends

    @functools.cached_property
    def lost(self):
        """Answer {selector: the classes of Pharo that understood it and do not now}."""
        found = {}
        for (owner, selector), method in self.change.removed.items():
            if not method["stillAnswers"]:
                found.setdefault(selector, []).append(owner)
        for owner, selector in self.change.data["noLongerFromTraits"]:
            found.setdefault(selector, []).append(owner)
        return found

    def send(self, method, use):
        selector = use["selector"]
        receiver = self.as_written(method, method["receivers"][use["receiver"]])
        known, certainty = self.class_of(receiver, method["class"])
        named = self.class_named(receiver[1]) if receiver[0] == "variable" else None
        if known:
            self.send_to_known(method, use, selector, known, certainty, receiver)
        elif named and self.before.answered(named, selector) and (selector in self.lost or self.is_lost(named, selector)):
            self.send_to_named(method, use, selector, named, receiver)
        elif selector in self.lost:
            self.send_to_unknown(method, use, selector, receiver)
        elif selector in self.newly_deprecated and not self.is_ours(selector):
            self.send_deprecated(method, use, selector)

    def as_written(self, method, receiver):
        """A receiver with the class that the code names. An image with the change says the new class for the old name."""
        if receiver[0] == "answer":
            return ["answer", self.as_written(method, receiver[1]), receiver[2]]
        if receiver[0] not in ("instance", "class") or receiver[1] not in self.kept.values():
            return receiver
        names = {use["name"] for use in method["uses"] if use["use"] == "name"}
        old = next((name for name, new in self.kept.items() if new == receiver[1] and name in names and new not in names), None)
        return [receiver[0], old or receiver[1]]

    def send_to_known(self, method, use, selector, known, certainty, receiver):
        own = self.is_own(receiver, known[0], method["class"])
        if own:
            known = self.users(known[0])
        lost = [name for name in known if self.is_lost(name, selector)]
        if not lost or len(lost) < len(known) and not own:
            return
        if own and any(self.after.answered(sub, selector) for name in lost for sub in self.below(name)):
            return
        how = {"self": f"sends `#{selector}` to itself", "super": f"sends `#{selector}` to super"}.get(
            receiver[0], f"sends `#{selector}` to {self.article(lost[0])}")
        self.add_send(certainty, method, use["line"], selector, self.before.answered(lost[0], selector), how, name=lost[0])

    @staticmethod
    def is_own(receiver, known, owner):
        """Whether a receiver is of the class of the method itself, as `self` and `self new` are. It can be of a subclass."""
        while receiver[0] == "answer":
            receiver = receiver[1]
        return receiver[0] in ("self", "super") and known.removesuffix(" class") == owner.removesuffix(" class")

    @staticmethod
    def article(name):
        if name.endswith(" class"):
            return f"the class `{name.removesuffix(' class')}`"
        return f"{'an' if name[0] in 'AEIOU' else 'a'} `{name}`"

    def below(self, name):
        """Answer the subclasses of a class with the change, under its old and its new name."""
        return self.after.below(now(name, self.kept))

    def is_lost(self, name, selector):
        return self.lost_by(name, selector)

    @functools.lru_cache(maxsize=None)
    def lost_by(self, name, selector):
        if not self.before.answered(name, selector) or self.after.answered(name, selector) is not None:
            return False
        return self.after.answered(name, "doesNotUnderstand:") in (None, *ROOTS)

    def users(self, name):
        """`self` in a trait is an instance of the classes that use it."""
        side = " class" if name.endswith(" class") else ""
        base = name.removesuffix(" class")
        if not self.after.classes.get(base, {}).get("isTrait"):
            return [name]
        return [user + side for user in self.users_of_traits.get(base, ())]

    @functools.cached_property
    def users_of_traits(self):
        found = {}
        for name, entry in self.after.classes.items():
            for trait in entry.get("traits", ()) if not entry.get("isTrait") else ():
                found.setdefault(trait, []).append(name)
        return found

    def add_send(self, certainty, method, line, selector, owner, how, kind="send", name=None):
        """`owner` is the class where the old image found the method. What the project itself lost is no news of Pharo.

        `name` is the class of the receiver, when it is known. The method can still be there, and this class be elsewhere.
        """
        given = self.before.find(owner, selector) if owner.removesuffix(" class") in self.first.classes else None
        if given and (given["class"], selector) in self.change.removed:
            owner = given["class"]  # a trait of Pharo gave it to a class of the project
        gone = self.change.removed.get((owner, selector))
        if gone is None and (owner, selector) in self.first.methods:
            return
        if name and self.new.answered(owner, selector):
            said = self.lost_with_superclass(name, owner, f"the method `{owner}>>#{selector}`")
            if said:
                self.add(certainty, kind, method, line, f"the method `{owner}>>#{selector}`", selector, how, removed=said)
            return
        name = f"`{owner}>>#{selector}`"
        renamed = gone and gone.get("renamed")
        said = f"the change renames the method {name} to `#{renamed}`" if renamed else f"the change removes the method {name}"
        self.add(certainty, kind, method, line, f"the method {name}", selector, how, gone and gone["instead"], said)

    def lost_with_superclass(self, name, owner, what):
        """Answer how a class lost what is still in `owner`: the change gives it, or a class above it, another superclass or class in its place."""
        base, end = name.removesuffix(" class"), owner.removesuffix(" class")
        while base != end and base in self.before.classes:
            if base in self.kept:
                return f"{self.replaced(base)}, and `{self.kept[base]}` does not have {what}"
            moved = self.change.superclasses.get(base)
            if moved:
                return f"the change makes `{base}` a subclass of `{moved['after'] or 'nil'}`, not of `{moved['before'] or 'nil'}`, so it loses {what}"
            base = self.before.classes[base]["superclass"]
        return None

    def send_to_named(self, method, use, selector, named, receiver):
        """The name of the variable says the class of the receiver. It can be of a subclass."""
        if self.is_lost(named, selector) and not any(self.after.answered(sub, selector) for sub in self.below(named)):
            self.add_send(LIKELY, method, use["line"], selector, self.before.answered(named, selector), f"sends `#{selector}` to `{receiver[1]}`",
                          name=named)

    def send_to_unknown(self, method, use, selector, receiver):
        """Nothing says what the receiver is, so ask who can be: the classes that understand all that it is sent."""
        how = f"sends `#{selector}`" + (f" to `{receiver[1]}`" if receiver[0] == "variable" else "")
        owner = self.lost[selector][0]
        if self.is_unknown_now(selector):
            self.add_send(CERTAIN if self.is_only_pharos(selector) else LIKELY, method, use["line"], selector, owner, how)
            return
        messages = [selector, *(receiver[2] if receiver[0] == "variable" else ())]
        can_be = self.understanding(messages, self.before)
        if can_be and not self.understanding(messages, self.after):
            lost = next((o for o in self.lost[selector] if o in can_be or set(self.before.below(o)) & can_be), owner)
            self.add_send(LIKELY, method, use["line"], selector, lost, how)
        else:
            self.add_send(POSSIBLE, method, use["line"], selector, owner, how)

    def is_unknown_now(self, selector):
        return not self.after.implementors.get(selector)

    def is_only_pharos(self, selector):
        """Whether all that understood a message is code of Pharo that is now gone, not of tests."""
        return bool(self.before.implementors.get(selector))

    def understanding(self, messages, catalogue):
        """Answer the classes that understand all the messages. One that everything understands, or nothing did, says nothing."""
        left = None
        for selector in sorted(messages, key=lambda s: len(catalogue.implementors.get(s, ()))):
            owners = catalogue.implementors.get(selector, ())
            if any(o.removesuffix(" class") in (*ROOTS, "Class", "Behavior") for o in owners):
                continue
            if not self.before.implementors.get(selector):
                continue
            able = self.who_understands(selector, catalogue is self.before)
            left = able if left is None else left & able
        return left or set()

    @functools.lru_cache(maxsize=4000)
    def who_understands(self, selector, is_before):
        catalogue = self.before if is_before else self.after
        found = set()
        for owner in catalogue.implementors.get(selector, ()):
            found.add(owner)
            found.update(catalogue.below(owner))
        return found

    @functools.lru_cache(maxsize=None)
    def class_named(self, variable):
        """Answer the class that the name of a variable says, such as `Context` for `aContext`, `oldContext` and `context`."""
        name = re.sub(r"^(an?|the|my|some)(?=[A-Z])", "", variable).rstrip("0123456789")
        words = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z0-9]+", name)
        for start in range(len(words)):
            wanted = "".join(word[0].upper() + word[1:] for word in words[start:])
            if len(wanted) > 3 and wanted in self.before.classes:
                return wanted
        return None

    # What a receiver is

    def class_of(self, receiver, owner, depth=0):
        """Answer the classes of a receiver, and how sure that is. No class means that nothing says what it is."""
        kind = receiver[0]
        if kind == "self":
            return [owner], CERTAIN
        if kind == "super":
            return self.above(owner), CERTAIN
        if kind == "instance":
            return [receiver[1]], CERTAIN
        if kind == "class":
            return [receiver[1] + " class"], CERTAIN
        if kind == "answer" and depth < 6:
            known, certainty = self.class_of(receiver[1], owner, depth + 1)
            if len(known) == 1:
                found, certainty = self.answer_of(known[0], receiver[2], certainty)
                if receiver[1][0] == "super" and found and found[0].removesuffix(" class") == known[0].removesuffix(" class"):
                    # `super new` looks for its method above. What it answers is of the class of the method.
                    return [found[0].replace(known[0].removesuffix(" class"), owner.removesuffix(" class"), 1)], certainty
                return found, certainty
        return [], POSSIBLE

    def above(self, owner):
        side = " class" if owner.endswith(" class") else ""
        entry = self.after.classes.get(now(owner, self.kept).removesuffix(" class"))
        if entry is None or entry.get("isTrait"):
            return []
        if entry["superclass"]:
            return [entry["superclass"] + side]
        return ["Class"] if side else []

    def answer_of(self, name, selector, certainty):
        """Answer the class of what a message answers, where its method says so."""
        if selector in SAME:
            return [name], certainty
        method = self.before.find(name, selector)
        if name.endswith(" class"):
            base = name.removesuffix(" class")
            if selector in CREATION:
                plainly = method is None or method["class"] in ("Behavior", "Class") or re.search(r"\b(super|self) (basicN|n)ew\b", method["source"])
                return ([base], certainty) if plainly and base in self.before.classes else ([], POSSIBLE)
            if method and re.match(r"\s*instance.creation", method["protocol"]) and method["class"] == name:
                return [base], LIKELY
            return [], POSSIBLE
        if selector == "class":
            return [name + " class"], certainty
        if method and answers_itself(method["source"]) and method["class"] not in ROOTS:
            return [name], LIKELY
        wanted = selector.removeprefix("as")
        if selector != wanted and wanted in self.before.classes and method:
            return [wanted], LIKELY
        return [], POSSIBLE

    # Names of messages

    def symbol(self, method, use):
        """A symbol can be the name of a message. What it is given to says so, or that it has a colon."""
        selector = use["symbol"]
        if selector not in self.lost or use["to"].startswith("perform:"):
            return
        sends = bool(SENDING.search(use["to"]))
        certainty = LIKELY if self.is_unknown_now(selector) and (sends or ":" in selector) else POSSIBLE
        self.add_send(certainty, method, use["line"], selector, self.lost[selector][0], f"has the name `#{selector}`", "symbol")

    def pragma(self, method, use):
        selector = use["selector"]
        if self.is_no_longer_sent(selector):
            self.add(LIKELY, "pragma", method, use["line"], f"the pragma `<{selector}>`", selector, "has this pragma, and nothing looks for it any more",
                     removed=f"the change removes the code that looks for the pragma `<{selector}>`")

    def is_no_longer_sent(self, selector):
        return selector in self.no_longer_sent and selector not in self.sent_by_project

    @functools.cached_property
    def no_longer_sent(self):
        return set(self.change.data["noLongerSent"])

    @functools.cached_property
    def sent_by_project(self):
        found = set()
        for method in self.project.methods.values():
            for use in method.get("uses", ()):
                found.add(use.get("symbol") or use["use"] == "send" and use["selector"])
        return found

    # Deprecated methods

    @functools.cached_property
    def newly_deprecated(self):
        return {selector for _, selector in self.change.deprecated}

    def is_ours(self, selector):
        return any(owner.removesuffix(" class") in self.project.classes for owner in self.after.implementors.get(selector, ()))

    def send_deprecated(self, method, use, selector):
        """Only a message that nothing but the deprecated method understands."""
        owners = self.after.implementors.get(selector, set())
        deprecated = {owner for owner, s in self.change.deprecated if s == selector}
        if owners and owners <= deprecated:
            owner = sorted(owners)[0]
            self.add(DEPRECATED, "send", method, use["line"], f"the method `{owner}>>#{selector}`", selector, f"sends `#{selector}`",
                     self.change.deprecated[owner, selector]["instead"], f"the change deprecates the method `{owner}>>#{selector}`")

    # What the project changes in Pharo

    def in_the_place_of_pharo(self):
        for (owner, selector), method in self.project.methods.items():
            base = owner.removesuffix(" class")
            if not self.is_looked_at(method):
                continue
            if base in self.old.classes and base in self.new.classes and base not in self.project.classes:
                self.extension(owner, selector, method)
            elif base in self.project.classes and not self.project.classes[base].get("isTrait"):
                self.override(owner, selector, method)

    def extension(self, owner, selector, method):
        """An extension that Pharo now has too, or that takes the place of a method that the change wrote again.

        A whole package of Pharo that the project loads in a version of its own is no extension.
        """
        if method["package"] in self.new.package_names:
            return
        above = self.new.answered(owner, selector)
        new = above and self.new.methods.get((above, selector))
        if not new or plain(new["source"]) == plain(method["source"]) or calls_super(method, selector):
            return
        name = f"the method `{above}>>#{selector}`"
        rewritten = self.change.changed.get((above, selector))
        if (above, selector) in self.change.added and not self.old.answered(owner, selector):
            self.add(LIKELY, "same name", method, 1, name, selector, "takes the place of the new method",
                     removed=f"the change adds {name}, and the project has a method with this name")
        elif rewritten and is_rewritten(rewritten):
            self.add(LIKELY, "replacement", method, 1, name, selector, "takes its place, so the new code does not run",
                     removed=f"the change writes {name} again")

    def override(self, owner, selector, method):
        above = next(iter(self.above(owner)), None)
        if not above:
            return
        was = self.old.answered(above, selector) if above in self.old.classes or above.endswith(" class") else self.before.answered(above, selector)
        if not was or (was, selector) not in self.old.methods:
            return
        is_now, is_there = self.after.answered(above, selector), self.new.answered(was, selector)
        rewritten = self.change.changed.get((was, selector))
        if self.is_no_longer_sent(selector) and not (is_now and was in ROOTS):
            self.add(LIKELY, "hook", method, 1, f"the method `{was}>>#{selector}`", selector, "overrides it, and nothing sends it any more",
                     removed=f"the change removes the method `{was}>>#{selector}`" if is_now is None and not is_there
                     else f"the change removes all that sends `#{selector}`")
        elif is_now == was and rewritten and is_rewritten(rewritten) and not calls_super(method, selector):
            mine, old, new = (plain(text) for text in (method["source"], rewritten["before"], rewritten["source"]))
            if len(old) > 60 and similarity(mine, old) > max(A_COPY, similarity(mine, new)):
                self.add(LIKELY, "copy", method, 1, f"the method `{was}>>#{selector}`", selector, "overrides it with a copy of its old code",
                         removed=f"the change writes the method `{was}>>#{selector}` again")

    # A class that stands for one of Pharo

    def standing_for(self):
        """A class that is used in the place of one of Pharo, and lacks a message that the change begins to send to it.

        Two classes share some messages by chance all the time. So the name must say so too, as in `MyTestCaseProxy`, and the
        project must use the class that begins to send the message: otherwise nothing gives it such an object.
        """
        begun = self.change.data["newlySent"]
        if not begun:
            return
        for name, entry in self.project.classes.items():
            mine = {s for o, s in self.project.by_class.get(name, ()) if o == name}
            if entry.get("isTrait") or len(mine) < SHARED or not self.is_looked_at(entry):
                continue
            for selector, senders in begun.items():
                if self.after.answered(name, selector) is not None or self.after.answered(name, "doesNotUnderstand:") not in (None, *ROOTS):
                    continue
                for owner, methods in senders.items():
                    sender = next((f"{c}>>#{s}" for c, s in methods if c.removesuffix(" class") in self.named_by_project), None)
                    if sender and owner != name and re.search(rf"{owner}(?![a-z])", name) and self.shares(mine, owner):
                        self.add(LIKELY, "stands for", {"class": name, "selector": None, "package": entry["package"]}, 1,
                                 f"the method `{owner}>>#{selector}`", selector, f"has the messages of `{owner}`, and not this one",
                                 removed=f"the change adds the method `{owner}>>#{selector}`, and `{sender}` begins to send it")
                        break

    @functools.cached_property
    def named_by_project(self):
        """Answer the classes that the project names in its code or builds its own classes on."""
        named = {use["name"] for method in self.project.methods.values() for use in method.get("uses", ()) if use["use"] == "name"}
        return named | {entry["superclass"] for entry in self.project.classes.values()}

    def shares(self, mine, owner):
        """Whether a class has enough of the messages of another one. What every object understands does not count."""
        return sum(bool(self.new.answered(owner, s)) and not self.new.answered("Object", s) for s in mine) >= SHARED


def uses_of(change, before, after, loaded):
    """Answer the uses of a project and of the packages that its load left out, and how often a use is only possible."""
    main = Uses(change, before, after, loaded)
    found, guesses = main.all(), main.guesses
    if any(side and side.unloaded for side in loaded):
        whole = [side and side.with_unloaded() for side in loaded]
        rest = Uses(change, before, after, [w and w[0] for w in whole], set().union(*(w[1] for w in whole if w)))
        found += [{**use, "unloaded": True} for use in rest.all()]
        for subject, count in rest.guesses.items():
            guesses[subject] = guesses.get(subject, 0) + count
    return found, guesses


def is_rewritten(changed):
    return plain(changed["before"]) != plain(changed["source"])


def calls_super(method, selector):
    return any(use["use"] == "send" and use["selector"] == selector and method["receivers"][use["receiver"]] == ["super"]
               for use in method.get("uses", ()))


def answers_itself(source):
    """Whether a method answers its receiver: it has no `^`, or only `^ self`."""
    answers = re.findall(r"\^ ?([^\].]*)", plain(source))
    return bool(plain(source).strip()) and all(a.strip() == "self" for a in answers)
