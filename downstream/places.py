"""Where a method is in its repository: the link to its line, at the commit that was loaded."""

import functools
import re
from urllib.parse import quote

from .mirrors import HOSTS, git

ADDRESS = re.compile(r"([\w.-]+)[/:]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$")
KINDS = ("class", "extension", "trait")
FILE_TREE = ".package/"
OPERATORS = {"+": "plus", "-": "minus", "=": "equals", "<": "less", ">": "more", "%": "percent", "&": "and", "|": "pipe", "*": "star",
             "/": "slash", "\\": "backslash", "~": "tilde", "?": "wat", ",": "comma", "@": "at"}


class Places:
    """The files of one repository at one commit, read from its mirror."""

    def __init__(self, mirrors, address, commit):
        self.address, self.commit = address, commit
        found = ADDRESS.search(address)
        good = found and found[1] in HOSTS and not any(name.startswith(".") for name in found.groups())
        self.names = found.groups() if good else None
        self.path = self.names and mirrors.path(*self.names)

    @property
    def web(self):
        return "https://" + "/".join(self.names) if self.names else ""

    @functools.cached_property
    def files(self):
        """Answer {the end of the path of each file: the path}.

        In Tonel the end is the package and the class. FileTree has a file for each method, so there the end is all that
        follows the folder of the repository: many classes have a method with the same name.
        """
        if not self.names or not self.commit or not self.path.exists():
            return {}
        names = git("-C", self.path, "ls-tree", "-r", "-z", "--name-only", self.commit, check=False).split("\0")
        return {ending(name): name for name in names if name.endswith((".st", ".json"))}

    @functools.lru_cache(maxsize=200)
    def text(self, path):
        return git("-C", self.path, "show", f"{self.commit}:{path}", check=False, binary=True).decode("utf-8", "replace")

    def find(self, package, owner, selector, line):
        """Answer the path and the line of a use. `line` counts in the source of the method. None when the file is not found."""
        base = owner.removesuffix(" class")
        for kind in KINDS:
            path = self.files.get((package, f"{base}.{kind}.st"))
            if path is None:
                continue
            text = self.text(path)
            if selector is None:
                start = re.search(r"^(Class|Trait|Extension) \{", text, re.M)
                return path, text.count("\n", 0, start.start()) + 1 if start else 1
            start = position(text, owner, selector)
            if start is not None:
                return path, text.count("\n", 0, start) + line
        return self.in_file_tree(package, base, owner != base, selector, line)

    def in_file_tree(self, package, base, class_side, selector, line):
        """FileTree has one file for each method. Its first line is the protocol."""
        rest = ("class" if class_side else "instance", file_of(selector)) if selector else ("properties.json",)
        for kind in KINDS:
            path = self.files.get((f"{package}.package", f"{base}.{kind}", *rest))
            if path:
                return path, line + 1 if selector else 1
        return None

    def link(self, package, owner, selector, line):
        found = self.find(package, owner, selector, line)
        if not found:
            return None
        path, number = found
        middle = "/-/blob/" if self.names[0] == "gitlab.com" else "/src/" if self.names[0] == "bitbucket.org" else "/blob/"
        return f"{self.web}{middle}{self.commit}/{quote(path)}#L{number}"


def ending(path):
    start = path.rfind("/", 0, path.find(FILE_TREE)) + 1 if FILE_TREE in path else None
    return tuple(path.split("/")[-2:] if start is None else path[start:].split("/"))


def file_of(selector):
    """Answer the name of the file of a method in FileTree: `at.put..st` for `at:put:`, and `^less.equals.st` for `<=`."""
    if all(character in OPERATORS for character in selector):
        return "^" + ".".join(OPERATORS[character] for character in selector) + ".st"
    return selector.replace(":", ".") + ".st"


def position(text, owner, selector):
    """Answer where the method begins in a Tonel file."""
    side = r"(?: class| classSide)" if owner.endswith(" class") else ""
    for found in re.finditer(rf"^{re.escape(owner.removesuffix(' class'))}{side} >> ([^\[]+?|\S+[^\[]*?) \[[ \r]*$", text, re.M):
        header = re.sub(r'"[^"]*"', "", found[1])
        keywords = re.findall(r"[A-Za-z_]\w*:", header)
        if ("".join(keywords) if keywords else header.split()[0]) == selector:
            return found.start()
    return None
