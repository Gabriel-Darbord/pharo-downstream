"""Which uses are found, and which of their twins stay silent. Each twin differs in one thing that makes the code good."""

import unittest

from downstream.imagediff import Change, difference, plain
from downstream.uses import CERTAIN, DEPRECATED, LIKELY, uses_of
from tests.builders import catalogue, cls, method

PHARO = [cls("Object", None), cls("Behavior"), cls("Class", "Behavior"), cls("Context"), cls("Block"), cls("Bag"), cls("Dictionary"),
         method("Object", "yourself"), method("Behavior", "new", "new\n\t^ self basicNew"), method("Block", "names")]


def using(owner, selector, *uses, receivers=(), source=None, **more):
    """A method of a project. Each use is written as the image writes it."""
    return method(owner, selector, source, package="Mine", uses=[{"line": 2, **use} for use in uses], receivers=list(receivers), **more)


def sending(selector, *receiver, owner="Mine", source=None):
    return using(owner, "run", {"use": "send", "selector": selector, "receiver": 0}, receivers=[list(receiver)], source=source)


def mine(name="Mine", superclass="Object", **more):
    return cls(name, superclass, package="Mine", **more)


def look(before, after, *project, pharo=PHARO, loaded_with=False, version=15):
    a, b = catalogue(*pharo, *before), catalogue(*pharo, *after)
    own = catalogue(mine(), *project)
    own.classes.pop("Object")
    found, guesses = uses_of(Change(difference(a, b), version), a, b, (None, own) if loaded_with else (own, None))
    return found, guesses


class UsesTest(unittest.TestCase):

    def assertFound(self, certainty, change, found):
        self.assertEqual([(u["certainty"], u["change"]) for u in found[0]], [(certainty, change)])

    def assertSilent(self, found):
        self.assertEqual(found[0], [])

    # Messages

    gone = [method("Context", "names")]
    names_gone = "the change removes the method `Context>>#names`"

    def test_a_receiver_that_the_code_names(self):
        self.assertFound(CERTAIN, self.names_gone, look(self.gone, [], sending("names", "instance", "Context")))
        self.assertSilent(look(self.gone, [], sending("names", "instance", "Block")))

    def test_what_new_answers(self):
        self.assertFound(CERTAIN, self.names_gone, look(self.gone, [], sending("names", "answer", ["class", "Context"], "new")))
        self.assertSilent(look(self.gone, [], sending("names", "answer", ["class", "Block"], "new")))

    def test_the_name_of_a_variable(self):
        for name in ("aContext", "context", "testContext", "oldContext2"):
            self.assertFound(LIKELY, self.names_gone, look(self.gone, [], sending("names", "variable", name, ["names"])))
        found, guesses = look(self.gone, [], sending("names", "variable", "thing", ["names"]))
        self.assertEqual((found, guesses), ([], {"names": 1}))
        self.assertSilent(look(self.gone, [], sending("names", "variable", "aBlock", ["names"])))

    def test_the_messages_of_a_variable(self):
        both = [method("Context", "sender")]
        sent = sending("names", "variable", "thing", ["names", "sender"])
        self.assertFound(LIKELY, self.names_gone, look([*both, *self.gone], both, sent))
        self.assertSilent(look([*both, *self.gone], [*both, method("Block", "sender")], sent))

    def test_a_message_that_nothing_has_any_more(self):
        self.assertFound(CERTAIN, "the change removes the method `Context>>#frames`",
                         look([method("Context", "frames")], [], sending("frames", "unknown")))
        self.assertSilent(look([], [], sending("frames", "unknown")))

    def test_what_self_new_answers_can_be_of_a_subclass(self):
        for receiver in (["answer", ["self"], "new"], ["answer", ["super"], "new"], ["answer", ["answer", ["self"], "new"], "yourself"]):
            code = [mine("Low", "Context"), sending("names", *receiver, owner="Low class"), mine("Sub", "Low")]
            self.assertFound(CERTAIN, self.names_gone, look(self.gone, [], *code))
            self.assertSilent(look(self.gone, [], *code, method("Sub", "names", package="Mine")))
            self.assertSilent(look(self.gone, [], *code, method("Low", "names", package="Mine")))

    def test_a_branch_that_perhaps_never_runs(self):
        code = sending("names", "instance", "Context")
        code["uses"][0]["unsure"] = True
        self.assertEqual(look(self.gone, [], code), ([], {"names": 1}))

    def test_a_class_with_another_superclass(self):
        a, b = ([cls("Model", slots=["size"]), method("Model", "names"), cls("Settings", superclass)] for superclass in ("Model", "Object"))
        moved = "the change makes `Settings` a subclass of `Object`, not of `Model`, so it loses the"
        self.assertFound(CERTAIN, f"{moved} method `Model>>#names`", look(a, b, sending("names", "instance", "Settings")))
        self.assertFound(CERTAIN, f"{moved} method `Model>>#names`",
                         look(a, b, mine("Sub", "Settings"), sending("names", "self", owner="Sub")))
        self.assertFound(CERTAIN, f"{moved} instance variable `size` of `Model`",
                         look(a, b, mine("Sub", "Settings"), using("Sub", "run", {"use": "variable", "name": "size", "class": "Model"})))
        self.assertSilent(look(a, b, sending("names", "instance", "Model")))
        self.assertSilent(look(a, [*b, method("Settings", "names")], sending("names", "instance", "Settings")))

    def test_a_variable_named_after_a_class_with_another_superclass(self):
        """The method is still in the old superclass, so it is not removed. Another class can have lost one with the same name."""
        a, b = ([cls("Model"), method("Model", "names"), cls("Settings", superclass)] for superclass in ("Model", "Object"))
        moved = "the change makes `Settings` a subclass of `Object`, not of `Model`, so it loses the method `Model>>#names`"
        code = sending("names", "variable", "aSettings", ["names"])
        for more in ([], self.gone):
            self.assertFound(LIKELY, moved, look([*a, *more], b, code))
            self.assertSilent(look([*a, *more], [*b, method("Settings", "names")], code))
            self.assertSilent(look([*a, *more], b, code, mine("Sub", "Settings"), method("Sub", "names", package="Mine")))
            self.assertSilent(look([*a, *more], b, sending("names", "variable", "aModel", ["names"])))

    def test_a_method_that_moved_up(self):
        self.assertSilent(look(self.gone, [method("Object", "names")], sending("names", "instance", "Context")))

    def test_a_method_that_a_trait_gives_now(self):
        pharo = [entry for entry in PHARO if entry.get("name") != "Context"]
        a = [*pharo, cls("Context"), *self.gone]
        b = [*pharo, cls("Context", traits=["TNames"], fromTraits=["names"]), cls("TNames", None, isTrait=True), method("TNames", "names")]
        self.assertSilent(look(a, b, sending("names", "instance", "Context"), pharo=[]))

    def test_the_side_of_the_class_changed(self):
        found = look([method("Context", "limit")], [method("Context class", "limit")], sending("limit", "instance", "Context"))
        self.assertFound(CERTAIN, "the change removes the method `Context>>#limit`", found)
        self.assertIn("`Context class>>#limit`", found[0][0]["instead"])

    def test_self(self):
        lost = [method("Object", "twice")]
        self.assertFound(CERTAIN, "the change removes the method `Object>>#twice`", look(lost, [], sending("twice", "self")))
        self.assertSilent(look(lost, [], sending("twice", "self"), method("Mine", "twice", package="Mine")))
        self.assertSilent(look(lost, [], sending("twice", "self"), mine("Sub", "Mine"), method("Sub", "twice", package="Mine")))

    def test_super(self):
        lost = [method("Object", "twice")]
        self.assertFound(CERTAIN, "the change removes the method `Object>>#twice`",
                         look(lost, [], sending("twice", "super"), method("Mine", "twice", package="Mine")))
        self.assertSilent(look(lost, lost, sending("twice", "super")))

    def test_an_object_that_answers_everything(self):
        self.assertSilent(look([method("Object", "twice")], [], sending("twice", "self"), method("Mine", "doesNotUnderstand:", package="Mine")))

    def test_a_method_named_after_another_image(self):
        """Only `Pharo`, or a baseline, says that a number is a version of Pharo."""
        for owner, name, found in (("Mine", "namesUpToPharo12", 0), ("Mine", "inSqueak", 0), ("Mine", "testUpTo3", 1), ("Mine", "upToPharo16", 1),
                                   ("BaselineOfMine", "postLoadUpTo12", 0), ("BaselineOfMine", "postLoadUpTo16", 1), ("Mine", "upToTen", 1)):
            code = {**sending("names", "instance", "Context"), "class": owner, "selector": name}
            self.assertEqual(len(look(self.gone, [], mine("BaselineOfMine"), code)[0]), found, name)

    def test_a_replacement_that_pharo_names(self):
        old = method("Context", "names", "names\n\tself deprecated: 'Use #allNames' transformWith: '`@r names' -> '`@r allNames'.\n\t^ 1")
        [use], _ = look([old], [], sending("names", "instance", "Context"))
        self.assertEqual(use["instead"], "`r allNames`")

    def test_a_method_that_the_project_has_itself(self):
        self.assertSilent(look(self.gone, [], sending("names", "instance", "Context"), method("Context", "names", package="Mine")))

    def test_deprecated(self):
        old, new = method("Context", "frames", "frames\n\t^ 1"), method("Context", "frames", "frames\n\tself deprecated: 'Gone soon'.\n\t^ 1")
        self.assertFound(DEPRECATED, "the change deprecates the method `Context>>#frames`", look([old], [new], sending("frames", "unknown")))
        self.assertSilent(look([new], [new], sending("frames", "unknown")))

    # Symbols and pragmas

    def test_a_symbol_that_names_a_message(self):
        lost = [method("Context", "frames"), method("Context", "frame:")]
        for symbol, to in (("frames", "collect:"), ("frame:", "")):
            self.assertEqual(len(look(lost, [], using("Mine", "run", {"use": "symbol", "symbol": symbol, "to": to}))[0]), 1)
        self.assertSilent(look(lost, [], using("Mine", "run", {"use": "symbol", "symbol": "frames", "to": "at:"})))

    def test_a_pragma_that_nothing_looks_for(self):
        sent, code = {"kind": "sent", "name": "code", "selectors": ["menu:"]}, using("Mine", "run", {"use": "pragma", "selector": "menu:"})
        self.assertEqual([u["kind"] for u in look([sent], [], code)[0]], ["pragma"])
        self.assertSilent(look([sent], [sent], code))
        self.assertSilent(look([], [], code))

    # Names

    def test_a_class(self):
        named = using("Mine", "run", {"use": "name", "name": "Old"})
        self.assertFound(CERTAIN, "the change removes the class `Old`", look([cls("Old")], [], named))
        self.assertSilent(look([cls("Old")], [{"kind": "global", "name": "Old", "class": "Bag"}], named))
        self.assertSilent(look([], [], named))

    def test_a_class_whose_old_name_stays(self):
        """The change renames it, and the old name still works."""
        said = "the change renames the class `Old` to `New`, and keeps the old name for now"
        after = [cls("New"), {"kind": "global", "name": "Old", "class": "New class", "alias": "New"}]
        for code in (using("Mine", "run", {"use": "name", "name": "Old"}), mine("Sub", "Old"), method("Old", "mine", package="Mine")):
            found = look([cls("Old")], after, code)
            self.assertFound(DEPRECATED, said, found)
            self.assertEqual(found[0][0]["instead"], "`New`")
            self.assertSilent(look(after, after, code))
            self.assertFound(DEPRECATED, "the change puts `New` in the place of the class `Old`, and keeps the old name for now",
                             look([cls("Old"), cls("New")], after, code))

    # The new class in the place of an old one, whose name stays

    renamed = [cls("Newer"), {"kind": "global", "name": "Older", "class": "Newer class", "alias": "Newer"}]

    def lost(self, found):
        return [(u["certainty"], u["change"]) for u in found[0] if u["certainty"] != DEPRECATED]

    def test_a_message_that_the_new_class_does_not_have(self):
        gone = "the change removes the method `Older>>#log`"
        for already in ([], [cls("Newer")]):
            a = [cls("Older"), method("Older", "log"), *already]
            for code, certainty in (([sending("log", "instance", "Older")], CERTAIN),
                                    ([sending("log", "answer", ["class", "Older"], "new")], CERTAIN),
                                    ([sending("log", "variable", "anOlder", ["log"])], LIKELY),
                                    ([mine("Sub", "Older"), sending("log", "self", owner="Sub")], CERTAIN),
                                    ([mine("Sub", "Older"), sending("log", "super", owner="Sub")], CERTAIN),
                                    ([sending("log", "self", owner="Older")], CERTAIN)):
                self.assertEqual(self.lost(look(a, [*self.renamed, method("Block", "log")], *code)), [(certainty, gone)], code)
                self.assertEqual(self.lost(look(a, [*self.renamed, method("Newer", "log")], *code)), [], code)
            below = [cls("Low", "Newer"), method("Low", "log")]
            self.assertEqual(self.lost(look(a, [*self.renamed, *below], sending("log", "variable", "anOlder", ["log"]))), [])

    def test_a_load_with_the_change_says_the_new_class(self):
        code = sending("log", "answer", ["class", "Newer"], "new")
        code["uses"].append({"use": "name", "name": "Older", "line": 2})
        for already in ([], [cls("Newer")]):
            a = [cls("Older"), method("Older", "log"), *already]
            self.assertEqual(self.lost(look(a, [*self.renamed, method("Block", "log")], code, loaded_with=True)),
                             [(CERTAIN, "the change removes the method `Older>>#log`")])
            self.assertEqual(self.lost(look(a, [*self.renamed, method("Newer", "log")], code, loaded_with=True)), [])

    def test_what_the_new_class_does_not_inherit(self):
        a = [cls("Model", slots=["size"]), method("Model", "names"), cls("Older", "Model")]
        said = "the change renames the class `Older` to `Newer`, and `Newer` does not have the"
        used = using("Sub", "run", {"use": "variable", "name": "size", "class": "Model"})
        model = [cls("Model", slots=["size"]), method("Model", "names")]
        below = [cls("Newer", "Model"), self.renamed[1]]
        for code, what in (([sending("names", "instance", "Older")], "method `Model>>#names`"),
                           ([mine("Sub", "Older"), used], "instance variable `size` of `Model`")):
            self.assertEqual(self.lost(look(a, [*model, *self.renamed], *code)), [(CERTAIN, f"{said} {what}")])
            self.assertEqual(self.lost(look(a, [*model, *below], *code)), [])

    def test_the_variables_of_the_new_class(self):
        a, renamed = [cls("Older", slots=["size"])], self.renamed[1]
        code = [mine("Sub", "Older"), using("Sub", "run", {"use": "variable", "name": "size", "class": "Older"})]
        self.assertEqual(self.lost(look(a, [cls("Newer"), renamed], *code)),
                         [(CERTAIN, "the change removes the instance variable `size` of `Older`")])
        self.assertEqual(self.lost(look(a, [cls("Newer", slots=["size"]), renamed], *code)), [])

    def test_the_methods_of_the_new_trait(self):
        a = [cls("TOld", None, isTrait=True), method("TOld", "log")]
        b = [cls("TNew", None, isTrait=True), {"kind": "global", "name": "TOld", "class": "TNew class", "alias": "TNew"}]
        code = [mine("User", traits=["TOld"], fromTraits=["log"]), sending("log", "instance", "User")]
        self.assertEqual(self.lost(look(a, b, *code)), [(CERTAIN, "the change removes the method `TOld>>#log`")])
        self.assertEqual(self.lost(look(a, [*b, method("TNew", "log")], *code)), [])

    def test_an_extension_of_a_class_whose_old_name_stays(self):
        code = [method("Older", "mine", package="Mine"), sending("mine", "answer", ["class", "Older"], "new")]
        self.assertEqual(self.lost(look([cls("Older")], self.renamed, *code)), [])

    def test_a_second_name_of_a_class(self):
        [use], _ = look([{"kind": "global", "name": "Old", "class": "Bag class", "alias": "Bag"}], [],
                        using("Mine", "run", {"use": "name", "name": "Old"}))
        self.assertEqual((use["certainty"], use["instead"]), (CERTAIN, "`Bag`"))

    def test_a_class_that_the_project_has_itself(self):
        self.assertSilent(look([cls("Old")], [], using("Mine", "run", {"use": "name", "name": "Old"}), mine("Old")))

    def test_a_class_variable(self):
        a, b = [cls("Pool", classVariables=["Size", "Rest"])], [cls("Pool", classVariables=["Rest"])]
        found = look(a, b, mine("Sub", "Pool"), using("Sub", "run", {"use": "variable", "name": "Size", "class": "Pool"}))
        self.assertFound(CERTAIN, "the change removes the class variable `Size` of `Pool`", found)
        self.assertSilent(look(a, b, mine("Sub", "Pool"), using("Sub", "run", {"use": "variable", "name": "Rest", "class": "Pool"})))
        found = look(a, b, mine("Sub", "Pool"), using("Sub", "run", {"use": "name", "name": "Size"}), loaded_with=True)
        self.assertFound(CERTAIN, "the change removes the class variable `Size` of `Pool`", found)

    def test_an_instance_variable_that_moved_up(self):
        a = [cls("Top"), cls("Low", "Top", slots=["size"])]
        code = [mine("Sub", "Low"), using("Sub", "run", {"use": "variable", "name": "size", "class": "Low"})]
        self.assertSilent(look(a, [cls("Top", slots=["size"]), cls("Low", "Top")], *code))
        self.assertFound(CERTAIN, "the change removes the instance variable `size` of `Low`", look(a, [cls("Top"), cls("Low", "Top")], *code))

    # Definitions

    def test_what_is_built_on_a_class(self):
        for code, kind in ((mine("Sub", "Old"), "subclass"), (method("Old", "mine", package="Mine"), "extension"),
                           (mine("User", pools=["Old"]), "pool"), (mine("User", traits=["Old"]), "trait")):
            found = look([cls("Old")], [], code)
            self.assertEqual([(u["certainty"], u["kind"]) for u in found[0]], [(CERTAIN, kind)])
            self.assertSilent(look([cls("Old")], [cls("Old")], code))

    # What the project changes in Pharo

    old_code, new_code = method("Behavior", "remove:", "remove: a\n\tself drop: a"), method("Behavior", "remove:", "remove: a\n\t^ self take: a")

    def test_an_extension_in_the_place_of_a_method(self):
        code = method("Class", "remove:", "remove: a\n\tself other: a", package="Mine")
        self.assertFound(LIKELY, "the change writes the method `Behavior>>#remove:` again", look([self.old_code], [self.new_code], code))
        self.assertFound(LIKELY, "the change adds the method `Behavior>>#remove:`, and the project has a method with this name",
                         look([], [self.new_code], code))
        again = method("Behavior", "remove:", "remove: a\n\t\"A comment\"\n\tself   drop: a")
        self.assertSilent(look([self.old_code], [again], code))
        self.assertSilent(look([self.old_code], [self.new_code], sending("remove:", "super", owner="Class")
                               | {"selector": "remove:", "source": "remove: a\n\tsuper remove: a"}))

    def test_an_extension_that_is_the_new_method(self):
        self.assertSilent(look([], [self.new_code], method("Behavior", "remove:", self.new_code["source"], package="Mine")))

    def test_an_override_that_nothing_calls(self):
        sent, hook = {"kind": "sent", "name": "code", "selectors": ["opened"]}, method("Object", "opened")
        code = method("Mine", "opened", package="Mine")
        self.assertFound(LIKELY, "the change removes the method `Object>>#opened`", look([sent, hook], [], code))
        self.assertSilent(look([sent, hook], [sent], code))
        self.assertSilent(look([sent, hook], [hook], code))
        lower = [cls("Low"), method("Low", "opened")]
        self.assertFound(LIKELY, "the change removes all that sends `#opened`",
                         look([sent, *lower], lower, mine("Sub", "Low"), method("Sub", "opened", package="Mine")))
        self.assertSilent(look([sent, hook], [], code, using("Mine", "run", {"use": "send", "selector": "opened", "receiver": 0},
                                                             receivers=[["variable", "all", ["opened"]]])))

    def test_a_class_that_stands_for_one_of_pharo(self):
        shared = [method("TestCase", s) for s in ("setUp", "tearDown", "runCase")]
        a = [cls("TestCase"), cls("TestSuite"), *shared, method("TestSuite", "run:", "run: all\n\tall do: [ :each | each runCase ]")]
        b = [cls("TestCase"), cls("TestSuite"), *shared, method("TestCase", "prepare"),
             method("TestSuite", "run:", "run: all\n\tall do: [ :each | each prepare; runCase ]")]
        own = [method("TestCaseProxy", s, package="Mine") for s in ("setUp", "tearDown", "runCase")]
        self.assertSilent(look(a, b, mine("TestCaseProxy"), *own))
        own.append(using("Mine", "suite", {"use": "name", "name": "TestSuite"}))
        self.assertFound(LIKELY, "the change adds the method `TestCase>>#prepare`, and `TestSuite>>#run:` begins to send it",
                         look(a, b, mine("TestCaseProxy"), *own))
        self.assertSilent(look(a, b, mine("TestCaseProxy"), *own, method("TestCaseProxy", "prepare", package="Mine")))
        self.assertSilent(look(a, b, mine("TestCaseProxy"), own[0]))

    def test_a_message_that_reaches_no_other_class(self):
        shared = [method("Loader", s) for s in ("setUp", "tearDown", "load")]
        own = [method("LoaderProxy", s, package="Mine") for s in ("setUp", "tearDown", "load")]
        own.append(using("Mine", "command", {"use": "name", "name": "Command"}))
        a = [cls("Loader"), *shared, method("Command", "run:", "run: all\n\t^ all")]
        for code in ("| one |\n\tone := Loader new.\n\tone prepare", "self prepare", "'to prepare' -> #prepare", "all prepare: 1"):
            b = [cls("Loader"), *shared, method("Loader", "prepare"), method("Command", "run:", f"run: all\n\t{code}")]
            self.assertSilent(look(a, b, mine("LoaderProxy"), *own))

    def test_a_package_of_pharo_that_the_project_loads_itself(self):
        """The package is one of Pharo in another version, so its methods are no extensions."""
        old, new = ({**code, "package": "Kernel-Drop"} for code in (self.old_code, self.new_code))
        self.assertSilent(look([old], [new], {**old, "source": "remove: a\n\tself other: a"}))

    # Where it is

    def test_a_package_that_the_load_leaves_out(self):
        code = {**sending("names", "variable", "aContext", ["names"]), "package": "Mine-CI", "unloaded": True}
        [use], _ = look(self.gone, [], {"kind": "package", "name": "Mine-CI", "repository": "", "unloaded": True}, code)
        self.assertTrue(use["unloaded"])

    def test_the_same_image_on_both_sides(self):
        code = [sending("names", "variable", "aContext", ["names"]), mine("Sub", "Old"), using("Mine", "b", {"use": "name", "name": "Gone"})]
        self.assertEqual(look(self.gone, self.gone, *code), ([], {}))


class PlainTest(unittest.TestCase):

    def test_layout_and_comments_do_not_count(self):
        self.assertEqual(plain('a\n\t"it\'s"\n\t^ self\n\t\tb: 1 .'), plain("a ^ self b: 1"))
        self.assertNotEqual(plain("a ^ 'x  y'"), plain("a ^ 'x y'"))
        self.assertEqual(plain("a ^ $\" , 'b'  "), "a^$\" , 'b'")


if __name__ == "__main__":
    unittest.main()
