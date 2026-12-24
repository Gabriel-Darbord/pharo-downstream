"""Where a method is in its repository: the link to its line, at the commit that was loaded."""

import functools
import re

from .mirrors import HOSTS, git

ADDRESS = re.compile(r"([\w.-]+)[/:]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$")
KINDS = ("class", "extension", "trait")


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
        """Answer {the last two parts of the path of each Tonel or FileTree file: the path}."""
        if not self.names or not self.commit or not self.path.exists():
            return {}
        names = git("-C", self.path, "ls-tree", "-r", "-z", "--name-only", self.commit, check=False).split("\0")
        return {tuple(name.split("/")[-2:]): name for name in names if name.endswith((".st", ".json"))}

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
        for kind in KINDS[:2]:
            wanted = f"{package}.package/{base}.{kind}/" + (f"{'class' if class_side else 'instance'}/{selector.replace(':', '.')}.st"
                                                            if selector else "properties.json")
            path = next((p for p in self.files.values() if p.endswith(wanted)), None)
            if path:
                return path, line + 1 if selector else 1
        return None

    def link(self, package, owner, selector, line):
        found = self.find(package, owner, selector, line)
        if not found:
            return None
        path, number = found
        middle = "/-/blob/" if self.names[0] == "gitlab.com" else "/src/" if self.names[0] == "bitbucket.org" else "/blob/"
        return f"{self.web}{middle}{self.commit}/{path.replace(' ', '%20')}#L{number}"


def position(text, owner, selector):
    """Answer where the method begins in a Tonel file."""
    side = r"(?: class| classSide)" if owner.endswith(" class") else ""
    for found in re.finditer(rf"^{re.escape(owner.removesuffix(' class'))}{side} >> ([^\[]+?|\S+[^\[]*?) \[[ \r]*$", text, re.M):
        header = re.sub(r'"[^"]*"', "", found[1])
        keywords = re.findall(r"[A-Za-z_]\w*:", header)
        if ("".join(keywords) if keywords else header.split()[0]) == selector:
            return found.start()
    return None
