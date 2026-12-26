"""Records and catalogues for the tests, as an image writes them."""

from downstream.imagediff import Catalogue


def error(text="", cls="Error", stack=(), result="error", **details):
    return {"result": result, "class": cls, "text": text, "details": details,
            "stack": [{"method": m, "receiver": "", "package": ""} for m in stack]}


def record(tests=None, outcome="completed", loaded=True, **more):
    tests = {name: {"result": t} if isinstance(t, str) else t for name, t in (tests or {}).items()}
    load = {"commits": [], "projects": [], "undeclared": more.pop("undeclared", [])} if loaded else {}
    return {"project": "P", "outcome": outcome, "load": load, "tests": tests, "background": [], "warnings": [],
            "missingPackages": [], "conflicts": [], **more}


def cls(name, superclass="Object", package="Kernel", **more):
    return {"kind": "class", "name": name, "superclass": superclass, "package": package, "traits": [], "slots": [],
            "classSlots": [], "classVariables": [], **more}


def method(owner, selector, source=None, protocol="accessing", package="Kernel", **more):
    return {"kind": "method", "class": owner, "selector": selector, "protocol": protocol, "package": package,
            "source": source or f"{selector}\n\t^ self", **more}


def catalogue(*entries):
    return Catalogue([cls("Object", ""), *entries])
