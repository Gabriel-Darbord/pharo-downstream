"""A script that shows a failure in a stock image: load the project as it was, run one test, and end with 0 or 1."""

import re

from .compare import AT_LOAD
from .explain import CONFIRMED, LIKELY

HEAD = '''"{title}
{sides}

{commands}

It ends with 0 when the failure is not there, and with another code when it is.{notes}"

'''
ONCE = "	pharo --headless Pharo.image st --quit {file}"
TWICE = """The first command loads the project and saves the image. The second one runs the tests, as a CI does.

	pharo --headless Pharo.image st --save --quit {file}
	pharo --headless Pharo.image st --quit {file}"""
REGISTER = '''Metacello new
	baseline: '{name}';
	repository: '{repository}';
	register.
'''
LOAD = '''Metacello new
	baseline: '{baseline}';
	repository: '{repository}';
	onConflict: [ :ex :loaded :incoming | ex useLoaded ];
	onUpgrade: [ :ex :loaded :incoming | ex useLoaded ];
	onDowngrade: [ :ex :loaded :incoming | ex useLoaded ];
	load{groups}.
'''
RUN = '''(Smalltalk globals includesKey: #DownstreamLoaded) ifFalse: [
{load}Smalltalk globals at: #DownstreamLoaded put: true ] ifTrue: [
	| tests result |
	tests := {select}.
	TestCase defaultTimeLimitSecs: {limit}.
	result := (TestSuite new addTests: tests; yourself) run.
	Stdio stdout << result printString; lf.
	(tests notEmpty and: [ result hasPassed ]) ifTrue: [ Smalltalk exitSuccess ].
	"Once more, to show the error."
	result errors asArray , result failures asArray do: [ :each |
		[ each runCase ] on: Error, TestFailure do: [ :ex |
			Stdio stdout << each printString << ': ' << ex description; lf.
			(ex signalerContext stackOfSize: 20) do: [ :context | Stdio stdout << '    ' << context printString; lf ].
			ex return ] ].
	Smalltalk exitFailure ]
'''
ALL = """(((#( {packages} ) flatCollect: [ :pattern |
		(self class packageOrganizer packages select: [ :each | pattern match: each name asString ])
			flatCollect: [ :each | each definedClasses ] ]) asSet asArray
		select: [ :each | each isTestCase and: [ each isAbstract not ] ])
		sort: [ :a :b | a name < b name ]) flatCollect: [ :each | each buildSuite tests ]"""
ORDER = '''(Smalltalk globals includesKey: #DownstreamLoaded) ifFalse: [
{load}Smalltalk globals at: #DownstreamLoaded put: true ] ifTrue: [
	| tests result |
	"The test fails only after other tests, so all of them run, class by class."
	tests := {select}.
	TestCase defaultTimeLimitSecs: {limit}.
	result := (TestSuite new addTests: tests; yourself) run.
	Stdio stdout << result printString; lf.
	((result errors asArray , result failures asArray) anySatisfy: [ :each | each printString = '{name}' ])
		ifFalse: [ Smalltalk exitSuccess ].
	Stdio stdout << 'It failed: {name}'; lf.
	Smalltalk exitFailure ]
'''
DURING = '''(Smalltalk globals includesKey: #DownstreamLoaded) ifFalse: [
{load}Smalltalk globals at: #DownstreamLoaded put: true ] ifTrue: [
	| tests |
	tests := {select}.
	TestCase defaultTimeLimitSecs: {limit}.
	(TestSuite new addTests: tests; yourself) run.
	"A process that the tests start fails now: the image writes the error and ends with 1."
	(Delay forSeconds: {settle}) wait.
	Smalltalk exitSuccess ]
'''
UNDECLARED = '''{load}((Smalltalk globals at: #Undeclared) includesKey: #{name})
	ifFalse: [ Smalltalk exitSuccess ].
Stdio stdout << 'The project reads {name}, which nothing defines'; lf.
Smalltalk exitFailure
'''
WAIT = '''{load}"A process that the load started fails now: the image writes the error and ends with 1."
(Delay forSeconds: {settle}) wait.
Smalltalk exitSuccess
'''
WARNING = '''[ {load}Smalltalk exitSuccess ]
	on: Warning
	do: [ :ex |
		(ex isKindOf: Deprecation) ifTrue: [ ex resume ].
		Stdio stdout << ex messageText; lf.
		Smalltalk exitFailure ]
'''


def quoted(text):
    return text.replace("'", "''")


def shown(group):
    """A test that fails only after others shows little. A name that nothing defines any more shows each time."""
    if group.scope == "order":
        return next((f for f in group.findings if f["kind"] == "undeclared"), group.first)
    return group.first


def selection(finding, scope):
    """The tests that the script runs: one, or all of its class when it fails only after others."""
    name = finding["name"].removesuffix(" (suite)")
    test_class = name.split(">>")[0]
    if scope == "test" and ">>" in name:
        return f"(Smalltalk globals at: #{test_class}) buildSuite tests select: [ :each | each printString = '{quoted(name)}' ]"
    return f"(Smalltalk globals at: #{test_class}) buildSuite tests"


def needs_tests(finding):
    """Whether a finding shows only when tests run: a test, the end of a run, or a process that a test starts."""
    kind = finding["kind"]
    return kind in ("test", "run") or kind == "background" and finding["error"].get("during") not in AT_LOAD


def write_script(project, record, group, labels, limit=30):
    """Answer the text of the script and the name of its file."""
    finding = shown(group)
    file = f"{project.name}-{slug(finding['name'])}.st"
    load = load_text(project, record)
    kind = finding["kind"]
    all_tests = ALL.format(packages=" ".join(f"'{quoted(p)}'" for p in project.tests))
    settle = max(5, project.settle)
    if kind == "test" and group.scope == "order":
        body = ORDER.format(load=load, limit=limit, name=quoted(finding["name"]), select=all_tests)
    elif kind == "test":
        body = RUN.format(load=load, select=selection(finding, group.scope), limit=limit)
    elif needs_tests(finding):
        during = finding["error"].get("during") or ""
        select = selection({"name": during}, "class") if ">>#" in during else all_tests
        body = DURING.format(load=load, limit=limit, select=select, settle=settle)
    elif kind == "undeclared":
        body = UNDECLARED.format(load=load, name=finding["name"])
    elif kind == "warning":
        body = WARNING.format(load=load)
    else:
        body = WAIT.format(load=load, settle=settle)
    notes = ""
    if project.needs:
        notes = f"\nThe project needs: {', '.join(project.needs)}."
    cause = group.cause
    title = f"{project.name}: {cause.text}{'' if cause.confidence in (LIKELY, CONFIRMED) else ' (a guess)'}."
    head = HEAD.format(title=title.replace('"', "'"), file=file, notes=notes, commands=(TWICE if needs_tests(finding) else ONCE).format(file=file),
                       sides=f"It fails in {labels[1]} and passes in {labels[0]}.")
    return file, head + body


def load_text(project, record):
    """Load the project, with every dependency at the commit of the run.

    `lock` would not do: Metacello skips a locked project that is not loaded yet. A project that is only registered is
    loaded with the groups that the baseline asks for, and `useLoaded` keeps its commit.
    """
    commits = {c["url"].rsplit("/mirrors/", 1)[-1].removesuffix(".git"): c["commit"] for c in record["load"].get("commits", [])}
    pins = []
    for dependency in record["load"].get("projects", []):
        address = pinned(dependency["repository"], commits)
        if address and dependency["name"] != project.baseline:
            pins.append(REGISTER.format(name=dependency["name"], repository=address))
    groups = f": #( {' '.join(repr(g) for g in project.groups)} )" if project.groups else ""
    return "".join(pins) + LOAD.format(baseline=project.baseline, repository=project.address, groups=groups)


def pinned(repository, commits):
    """Answer `github://owner/name:commit/folder` for the address that a baseline gave."""
    from .projects import ADDRESS, HOST
    match = ADDRESS.fullmatch(repository)
    if not match:
        return None
    scheme, owner, name, _, folder = match.groups()
    commit = commits.get(f"{HOST[scheme]}/{owner}/{name}")
    return f"{scheme}://{owner}/{name}:{commit}" + (f"/{folder}" if folder else "") if commit else None


def slug(name):
    name = re.sub(r"[^\w>#: ]+", "-", name.split("(")[0]).replace(">>#", "-")
    return "".join(c if c.isalnum() else "-" for c in name)[:70].strip("-")
