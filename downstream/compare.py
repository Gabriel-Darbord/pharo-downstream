"""What is new with the change: the comparison of the records of both sides.

A record becomes a set of facts, such as "this test passes" or "a background process stopped with this error". Only a
fact that is good in every run without the change, and bad in every run with it, is new. A fact that differs between
two runs of the same side is unstable, whatever the other side says.
"""

import re
from collections import Counter

from .runner import COMPLETED, SUITE

GOOD, BAD, SKIPPED, ABSENT = "good", "bad", "skipped", "absent"
AT_LOAD = ("load", "after the load")
PRESENCE = ("background", "undeclared", "warning", "package")


def normal(text):
    """An error text without what differs from one run to the next: numbers, addresses and hashes."""
    text = re.sub(r"0x[0-9a-fA-F]+|\b[0-9a-f]{12,40}\b", "#", text or "")
    return re.sub(r"\d+", "#", text)[:300]


def top_frame(error):
    """The first frame that is not part of how an exception is signalled."""
    for frame in error.get("stack") or []:
        if not re.match(r"(Exception|Error|Object>>(error|halt|doesNotUnderstand)|UndeclaredVariable|TestAsserter)", frame["method"]):
            return frame["method"]
    return ""


def signature(error):
    return " | ".join([error.get("class", ""), normal(error.get("text")), top_frame(error)])


def class_of(test):
    """Answer the class of `FooTest>>#testBar`, of the inherited `FooTest(BarTest)>>#testBar`, and of `FooTest (suite)`."""
    return re.match(r"\w*", test)[0] or test


def facts(record):
    """Answer {key: (state, error)} for one record. A key is a pair such as ("test", "FooTest>>#testBar").

    A record with `loadOnly` says nothing about how the tests end, because they did not run.
    """
    outcome = record["outcome"]
    found = {}
    if not record["load"]:
        return {("load", record["project"]): (BAD, {**record.get("error", {}), "result": outcome})}
    found["load", record["project"]] = (GOOD, None)
    ended = {**record.get("error", {}), "result": outcome}
    if not record.get("loadOnly"):
        found["run", record["project"]] = (GOOD, None) if outcome == COMPLETED else (BAD, ended)
    for name, test in record["tests"].items():
        state = {"passed": GOOD, "skipped": SKIPPED}.get(test["result"], BAD)
        found["test", name] = (state, test if state == BAD else None)
    for error in record["background"]:
        found["background", signature(error)] = (BAD, {**error, "result": "background"})
    for error in record["warnings"]:
        found["warning", signature(error)] = (BAD, {**error, "result": "warning"})
    for variable in record["load"].get("undeclared", []):
        users = variable["users"]
        text = f"{variable['name']} is no longer defined"
        found["undeclared", variable["name"]] = (BAD, {
            "class": "", "text": text, "result": "undeclared", "details": {"users": users},
            "stack": [{"method": user, "receiver": "", "package": ""} for user in users]})
    for package in record["missingPackages"]:
        found["package", package["package"]] = (BAD, {"class": "", "text": "no package matches", "result": "missing", "stack": []})
    return found


class Side:
    """All the runs of one project on one side."""

    def __init__(self, records):
        self.facts = [facts(record) for record in records]
        self.loaded = [bool(record["load"]) for record in records]
        self.completed = [found.get(("run", record["project"]), (None,))[0] == GOOD for found, record in zip(self.facts, records)]

    def states(self, key):
        """Answer the state of one fact in every run that could tell it."""
        kind, name = key
        states = []
        for found, loaded, completed in zip(self.facts, self.loaded, self.completed):
            if key in found:
                states.append(found[key][0])
            elif kind == "load":
                states.append(GOOD)
            elif loaded and kind in PRESENCE:
                states.append(GOOD)
            elif completed and kind == "test":
                started = name.endswith(SUITE) and any(k == "test" and class_of(n) == class_of(name) for k, n in found)
                states.append(GOOD if started else ABSENT)
        return states

    def error(self, key):
        return next((found[key][1] for found in self.facts if key in found and found[key][1]), None)

    def keys(self):
        return {key for found in self.facts for key in found}


def compare(records_a, records_b):
    """Answer what is new, repaired, unstable and bad on both sides, with how often it happened."""
    a, b = Side(records_a), Side(records_b)
    result = {"new": [], "repaired": [], "unstable": [], "old": [], "counts": counts(records_a, records_b)}
    for key in sorted(a.keys() | b.keys()):
        states_a, states_b = a.states(key), b.states(key)
        if not states_a or not states_b:
            continue
        verdict = judge(key[0], states_a, states_b)
        if verdict is None:
            continue
        error = b.error(key) or (a.error(key) if verdict != "new" else None)
        if verdict == "new" and error is None:
            error = {"result": "missing", "class": "", "text": "the test does not exist with the change", "stack": []}
        result[verdict].append({"kind": key[0], "name": key[1], "error": error,
                                "without": tally(states_a), "with": tally(states_b)})
    # A class whose suite cannot be made has no tests any more. The error of the suite says why, so it stands for them.
    broken = {class_of(f["name"]) for f in result["new"] if f["name"].endswith(SUITE)}
    result["new"] = [f for f in result["new"] if f["error"]["result"] != "missing" or class_of(f["name"]) not in broken]
    return result


def judge(kind, states_a, states_b):
    set_a, set_b = set(states_a), set(states_b)
    if set_a == set_b == {BAD}:
        return "old"
    if BAD not in set_a | set_b:
        gone = set_a == {GOOD} and set_b == {ABSENT}
        return "new" if gone else None
    if set_a == {GOOD} and set_b == {BAD}:
        return "new"
    if set_a == {BAD} and set_b == {GOOD}:
        return "repaired"
    if len(set_a) > 1 or len(set_b) > 1:
        return "unstable"
    return None  # a failure on one side that the other side skips or does not have


def tally(states):
    """Such as `0/5`: how many of the runs were bad."""
    return f"{sum(s in (BAD, ABSENT) for s in states)}/{len(states)}"


def counts(records_a, records_b):
    def of(records):
        record = records[0]
        numbers = Counter(test["result"] for test in record["tests"].values())
        return {"outcome": record["outcome"], "tests": sum(numbers.values()), **numbers}
    return {"without": of(records_a), "with": of(records_b), "runs": [len(records_a), len(records_b)]}


def different_commits(record_a, record_b):
    """Answer the dependencies that the two sides did not load at the same commit."""
    a, b = ({c["name"]: c["commit"] for c in r["load"].get("commits", [])} for r in (record_a, record_b))
    return [{"name": n, "without": a.get(n), "with": b.get(n)} for n in sorted(a.keys() | b.keys()) if a.get(n) != b.get(n)]
