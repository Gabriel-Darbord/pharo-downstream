"""Look at many changes of Pharo with the code of the projects alone, and compare with a search that does not know the tool.

    python3 -m evaluation.uses                   # all of changes.json
    python3 -m evaluation.uses 170-171 257-260   # only these changes

The projects are taken at a day before all these changes, and loaded once. So their authors can have answered since.
For each change, a search in plain text looks for the names that no file of Pharo has any more in the files of the
projects. It knows no receiver, and nothing about a name that Pharo still has elsewhere. The result says where the two
differ and why, as far as the text shows it, and what the projects did later with each place that the tool reports.
A person judges the rest: `docs/evaluation.md` holds that.
"""

import argparse
import io
import re
import subprocess
import sys
import tarfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from downstream.builds import Builds
from downstream.cli import add_image_options, log, make_runner
from downstream.mirrors import git
from downstream.projects import HOST, choose
from downstream.quick import QuickLook
from downstream.report import write_report
from downstream.store import Problem, Store, read_json, write_json

CHANGES = Path(__file__).with_name("changes.json")
PHARO = "https://github.com/pharo-project/pharo.git"
HEADER = re.compile(r"^(\w+(?: class| classSide)?) >> (.+?) \[[ \r]*$", re.M)
HEADERS = r"^[A-Za-z_0-9]+( class| classSide)? >> .* \[ *$"
NAMED = re.compile(r"#name : [#']?:?'?(\w+)")


def selector_of(header):
    header = re.sub(r'"[^"]*"', "", header)
    keywords = re.findall(r"[A-Za-z_]\w*:(?!=)", header)
    return "".join(keywords) if keywords else (header.split() or ["?"])[0]


# What Pharo no longer has, from its files

class History:
    """The files of Pharo at the commits of its builds."""

    def __init__(self, store, since, branch):
        self.path = store.folder("pharo-history")
        if not (self.path / "HEAD").exists():
            log("fetching the history of Pharo")
            git("clone", "--quiet", "--bare", f"--shallow-since={since}", "--single-branch", "--branch", branch, PHARO, self.path)

    def removed(self, a, b):
        """Answer the names of the methods and the classes that `b` lacks, and that no other file of `b` defines."""
        found = {"-": set(), "+": set()}
        for line in git("-C", self.path, "diff", "-U0", "--no-renames", a, b, "--", "src", ":!*/package.st").split("\n"):
            if line[:1] in found:
                header, name = HEADER.match(line[1:]), NAMED.search(line)
                if header:
                    found[line[0]].add(selector_of(header[2]))
                elif name:
                    found[line[0]].add(name[1])
        lines = git("-C", self.path, "grep", "-hE", HEADERS, b, "--", "src").split("\n")
        there = {selector_of(line.split(" >> ", 1)[1].rstrip()[:-1]) for line in lines if " >> " in line}
        files = git("-C", self.path, "ls-tree", "-r", "--name-only", b, "src").split("\n")
        there |= {path.rsplit("/", 1)[1].split(".")[0] for path in files if path.endswith((".class.st", ".trait.st"))}
        return found["-"] - there


# What the projects have in their files

class Files:
    """The methods in the Tonel files of a project at one commit."""

    def __init__(self, path, commit):
        self.methods, self.names, self.packages, self.own = {}, {}, {}, set()
        self.variables = set()
        done = subprocess.run(["git", "-C", str(path), "archive", "--format=tar", commit], capture_output=True, check=True)
        with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
            for member in archive:
                if member.isfile() and member.name.endswith(".st"):
                    self.read(member.name, archive.extractfile(member).read().decode("utf-8", "replace"))

    def read(self, name, text):
        headers = list(HEADER.finditer(text))
        found = NAMED.search(text)
        if not found:
            return
        if ".extension." not in name:
            self.own.add(found[1])
        head = text[:headers[0].start()] if headers else text
        definition = head[found.start():]
        self.variables |= set(re.findall(r"\w+", " ".join(re.findall(r"#(?:instVars|classVars|classInstVars) : \[(.*?)\]", definition, re.S))))
        self.add(found[1], None, head, name)
        for header, following in zip(headers, [*headers[1:], None]):
            body = text[header.start():following.start() if following else len(text)]
            owner, selector = header[1].replace(" classSide", " class"), selector_of(header[2])
            self.own.add(selector)
            self.add(owner, selector, re.sub(r"\n\{ #category[^\n]*\s*$", "", body), name)

    def add(self, owner, selector, text, path):
        method = f"{owner}>>#{selector}" if selector else owner
        self.methods[method] = text
        self.packages[method] = path.split("/")[-2]
        code = text.split("\n", 1)[-1] if selector else text
        code = re.sub(r"""(\$.)|"[^"]*"|'(?:[^']*)'""", lambda found: " " if selector else found[0], code)
        self.names[method] = set(re.findall(r"[A-Za-z_]\w*:?(?!=)|[A-Za-z_]\w*", code))

    def using(self, names):
        """Answer {(method, name)} for the names that a method holds, and that the project does not define itself."""
        wanted = [(name, re.findall(r"\w+:", name) or [name]) for name in names - self.own]
        return {(method, name) for method, there in self.names.items() for name, parts in wanted if all(part in there for part in parts)}


    def reason(self, method, name, possible, packages):
        """Answer why the tool does not report a name that the search finds, as far as the text shows it."""
        text = self.methods[method]
        if self.packages[method] not in packages:
            return "a package for another version, or that no load gives"
        if ">>#" not in method:
            definition = text[NAMED.search(text).start():]
            return "not explained" if name in re.findall(r"\w+", definition) and name not in self.variables else "a comment or a variable of a class"
        if name in possible:
            return "only possible for the tool"
        code = re.sub(r"""(\$.)|"[^"]*"|'(?:[^']*)'""", " ", text)
        local = re.findall(r"\w+", " ".join(re.findall(r"\|([\w\s]*)\|", code)) + " ".join(re.findall(r":\s*(\w+)", code)))
        if ":" not in name and (name in self.variables or name in local or re.search(rf"\b{name}\b", code.split("\n")[0].split(" >> ")[1])):
            return "a variable"
        return "not explained"


def later(use, then, now):
    """Answer what the project did with the method of a use since. `then` and `now` are its files."""
    method, name = use
    if method not in now.methods:
        return "gone"
    if method in then.methods and now.methods[method] == then.methods[method]:
        return "the same"
    parts = re.findall(r"\w+:", name) or [name]
    return "changed, and has the name" if all(part in now.names[method] for part in parts) else "changed, without the name"


def main():
    parser = argparse.ArgumentParser(description="Compare the reported uses with a search in plain text.")
    parser.add_argument("changes", nargs="*", help="pairs of builds such as `170-171` (default: all of `changes.json`)")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--out", type=Path, default=Path("downstream-reports") / "uses")
    add_image_options(parser)
    options = parser.parse_args()
    known = read_json(CHANGES)
    pairs = [pair for pair in known["changes"] if not options.changes or "-".join(map(str, pair)) in options.changes]
    store = Store(options.home)
    builds = Builds(store, known["pharo"], log)
    runner = make_runner(options, known["pharo"])
    history = History(store, known["since"], known["branch"])
    load_in, chosen = builds.build(known["loadedIn"]), choose(known["projects"])
    look = None
    then, now = {}, {}
    for project, commit in chosen:
        scheme, owner, name, branch, _ = project.parts
        path = runner.mirrors.ensure(HOST[scheme], owner, name)
        then[project.name] = Files(path, commit)
        now[project.name] = Files(path, runner.mirrors.commit(path, branch))
    images = {number: builds.build(number) for number in sorted({n for pair in pairs for n in pair})}
    with runner.mirrors.steady(), ThreadPoolExecutor(max(1, options.jobs)) as pool:
        list(pool.map(runner.prepare, images.values()))
    totals, reasons, packages, began, rows = Counter(), Counter(), {}, time.time(), []
    for first, last in pairs:
        folder = options.out.resolve() / f"{first}-{last}"
        look = QuickLook(runner, images[first], images[last], folder, load_in, jobs=options.jobs, log=lambda _: None)
        results = look.run(chosen)
        write_report(folder, look, results)
        names = history.removed(images[first].commit, images[last].commit)
        print(f"\n== {first} -> {last}: {len(names)} names that Pharo has no more", flush=True)
        for (project, _), result in zip(chosen, results):
            if "skipped" in result:
                print(f"  {result['project']}: {result['skipped']}")
                continue
            if project.name not in packages:
                lines = look.inventories.load(load_in, project)[1]
                packages[project.name] = {line["name"] for line in lines if line["kind"] == "package"}
            files = then[result["project"]]
            reported = {}
            for thing in result["uses"]["gone"]:
                for place in thing["places"]:
                    own = place["repository"].lower() == result["web"].lower()
                    reported.setdefault((place["method"], thing["subject"]), (place, thing, own))
            searched = files.using(names)
            for use, (place, thing, own) in sorted(reported.items()):
                since = later(use, files, now[result["project"]]) if own else "in a dependency"
                rows.append({"change": [first, last], "project": result["project"], "use": use, "certainty": place["certainty"],
                             "says": thing["change"], "how": place["how"], "in text": use in searched, "since": since,
                             "link": place["link"]})
                totals[place["certainty"], since] += 1
                print(f"  {result['project']} {place['certainty']}{'' if use in searched else ', not in the search'}: {use[0]} "
                      f"{place['how']}. {thing['change']}. Since: {since}")
            for method, name in sorted(searched - reported.keys()):
                why = files.reason(method, name, result["uses"]["possible"]["names"], packages[result["project"]])
                rows.append({"change": [first, last], "project": result["project"], "use": [method, name], "certainty": None,
                             "why": why, "since": later((method, name), files, now[result["project"]])})
                reasons[why] += 1
                if why == "not explained":
                    print(f"  {result['project']} only in the search: {method} has {name}")
    write_json(options.out.resolve() / "uses.json", rows)
    print(f"\n{len(pairs)} changes, {len(chosen)} projects, {time.time() - began:.0f} s after the loads and the images")
    for (certainty, since), count in sorted(totals.items()):
        print(f"  {count:4} {certainty}, {since}")
    print("only in the search:")
    for why, count in reasons.most_common():
        print(f"  {count:4} {why}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Problem as problem:
        sys.exit(f"uses: {problem}")
