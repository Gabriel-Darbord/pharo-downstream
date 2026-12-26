# Evaluation

What the tool finds, what it misses, and why. The cases were written down before the tool ran on them. Everything here ran in containers on Linux x86-64, in December 2026.

## Two known breakages

| Project | Builds of Pharo 15 | Known cause | What the tool says |
| --- | --- | --- | --- |
| [Bloc](https://github.com/pharo-graphics/Bloc/issues/923) at `badee14273` | 170 → 171 | the class variable `EventLoopProcess` is removed | the same variable, and a method that goes with it: `OSSDL2Driver>>#setupEventLoop`, confirmed. 3 tests fail, and a method still reads the variable |
| [ChatPharo](https://github.com/pharo-llm/chatpharo/pull/452) at `eaf5fdd871` | 203 → 204 | `WorldMorph class>>#doOneCycle` is removed | the same method, confirmed. The error is in a background process: no test fails |

At the commits of the fixes, `f11de9470e` and `c2f217bfdd`, the same builds show nothing new.

Given builds 160 to 180, `bisect` names build 171 for Bloc, with the same cause.

Each script fails in the stock image with the change, and passes in the one without it.

The first report of Bloc counted 61 failing tests, on macOS and with `pharo … test`. Here, on Linux and with the tests in the order of the tool, few tests fail. The cause is the same. One of the three, `testAddElementWithTaskToSpace`, fails in most runs and not in all, so a report can also have it under "put aside".

In a used image (`--used`), `BlTaskTest>>#testPulseSpaceWithTask` passes, and fails only in a new one. The report says that the two differ, and not why.

## Breakages that others found

[`evaluation/known-breakages.json`](../evaluation/known-breakages.json) has eight more of 2026. They come from:

- issues and pull requests on GitHub that name Pharo 14 or Pharo 15 together with failing tests, a removed method, or "does not understand";
- commits on GitHub of 2026 with "fix" and the name of one of these versions, or "removed in Pharo";
- the history of Pharo, to find the change that caused each one and the builds around it.

A case is in the file when its fix or its issue is public, the cause is known, and both builds still exist. The two changes that broke Seaside and OpenPonk were made in 2025, and were reported or fixed in 2026. The two fixes of MCP come from its own author.

The tests of the projects find five of the eight. One of these was missed at first, and one was written down with the wrong builds. The search in the code finds the three others.

| Case | Found | What the tool says, or why it says nothing |
| --- | --- | --- |
| MuTalk, `OCMessageNode>>#selector:` | yes | 13 tests. Confirmed: this method |
| MethodProxies, aliases such as `RBPragmaNode` | yes | 1 test and 5 names. Confirmed: the test needs all five names back |
| MCP, `OCProgramNode>>#formattedCodeIn:` | yes | 13 tests with 8 different errors. Confirmed: this method explains all of them |
| Seaside, `Context>>#tempNames` | yes, after a correction | 1 test. Likely, and not confirmed: with this method back the test still fails, probably because the same change also wrote `Context>>#tempNamed:` again |
| MCP, a repository whose folder is gone | yes, at other builds | 11 tests. A guess: `LGitRepository>>#open` was written again, which is right |
| MuTalk, new messages that `TestSuite` sends to its tests | yes, in the code | Likely: `MTTestCaseReference` has the messages of `TestCase`, and lacks `prepareToRunOn:` and `cleanAfterRunOn:`. No test shows it: the tests of this part already fail in the oldest build of Pharo 14 that still exists, for another reason |
| CodeParadise, `Behavior>>#removeMethod:` | yes, in the code | Likely: the change adds this method, and the project has its own in `Class` and `Metaclass`, which takes its place. The only tests that remove a method skip themselves |
| OpenPonk, `Context>>#tempNames` | yes, in the code | Likely: `OPTestFailureExporter>>#printContext:` sends it to `aContext`. This is a helper for a CI service, and no test runs it |

- **Seaside** was missed at first. The project in the list did not load the development tests. It does now.
- **MCP, a repository whose folder is gone**: the project names build 160. Between 159 and 160 the tool found nothing new, because the tests already fail in 159. `bisect 150 159` then named build 159.
- **The last three** show the limit of tests: they see what they run, and nothing else. The first version of the tool only ran tests, and said nothing about these three. The code shows them, see [What the projects still use](uses.md).

Run them again with `python3 -m evaluation.breakages --confirm`, and with `--fixed` for the commits of the fixes.

## Planted cases

[`evaluation/planted.json`](../evaluation/planted.json) has fourteen small projects and one planted change that breaks most of them, each in its own way. All parts of the change are in the same image, so the tool must also tell them apart.

| Planted | What the report must say |
| --- | --- |
| a removed method | new error, likely cause: this method |
| a renamed class | new error, likely cause: the class and its new name |
| a changed answer | new failure, a guess: the method that was written again |
| an override that the project already has, and that takes the place of an added method | new error, likely cause: both methods |
| an override that the project already has, and that hides the change | no failure; in the code, likely: this override of a method that the change writes again |
| a failure that existed before | nothing new; one failure on both sides |
| tests that fail at random | nothing new; the tests are put aside |
| a load error | new load error, likely cause: the removed method |
| an endless loop | new `timeout`, a guess: the method that was written again |
| an endless loop that stops the whole image | new `hang`, a guess: the method that was written again |
| a crash of the VM | new `crash`, a guess: the method that was written again |
| an error in a background process | new background error, likely cause: the removed method. All tests pass |
| a test resource that uses a removed method | new errors for both tests of the class, likely cause: the removed method |
| a test resource that is never available, before a class that the change breaks | one failure on both sides, and the new error of the second class |

Two more planted projects have no tests. One uses each kind of thing that the change takes away once: a method, a class, a variable, a symbol, and so on. The other one has a twin of each use, which still works: the same name in another class, a method that moved to the superclass, a message inside a `respondsTo:` test, a branch for another version of Pharo. The report must name all uses of the first project, and none of the second.

Ten runs in a row gave the right answer for the fourteen projects with tests. With `--confirm`, the tool also confirms each cause, and each script fails with the change and passes without it.

The first run of the tool on these cases found 7 of 12. The first run with `--confirm` found three more faults. All of them were in the tool, not in the cases, and were corrected before these runs. The two cases with a resource came later, after a review: the tool stopped at such a resource, or reported its tests as missing.

Later versions of the tool gave the right answer for all sixteen on Pharo 13, 14 and 15, one run each.

Run them with `python3 -m evaluation.planted --times 10`. Some of them also run in the CI.

## Uses in the code, in real changes

[`evaluation/changes.json`](../evaluation/changes.json) has 43 changes to Pharo 15 of 2026: the 40 pairs of builds that take away the most classes and methods, and those of the known breakages. 25 projects of the list were loaded once, in a build that is older than all the changes. `python3 -m evaluation.uses` compares what the tool reports with a plain search of the same names in the Tonel files, at the same commits. This search does not use the tool.

| | Reported | Right | Wrong | Undecided |
| --- | --- | --- | --- | --- |
| Certain, first run | 207 | 205 | 2 | 0 |
| Likely, first run | 7 | 1 | 6 | 0 |
| Certain, now | 205 | 205 | 0 | 0 |
| Likely, now | 1 | 1 | 0 | 0 |

The first run is the fair number. The rules were then corrected with these eight wrong reports, so the last two lines only say that the corrections work and lose nothing here.

How each one was judged:

- 197 of the 206 come from one change, builds 257 → 260, which removes the old names of the classes of the compiler, such as `RBMethodNode`. For 187 of them, the projects were loaded in build 260, and Pharo itself then lists the same unknown names. It listed none that the tool had missed. The ten others are in packages that the load leaves out, and use names that are gone.
- The nine others were read by hand.

The eight wrong reports had three causes, which are rules now: a project that loads its own version of a package of Pharo, a class whose name only looks like one that stands for another, and a method named after the old version that it is for.

**What only the plain search finds**, 75 places: 34 are comments or variables of a class, 16 are variables of a method, and 5 are only possible for the tool. The 20 others were read by hand. None is a use of what is gone: `systemsettings` is a pragma that Pharo still looks for (10), `required:` is a part of a longer name (8), and `foo:` and `bar:` are two messages, or a text (2).

**What the projects did later**, for the 206 reports, at their newest commit:

| | |
| --- | --- |
| the method is the same | 182 |
| the method is gone | 8 |
| the method changed, and the name is gone from it | 6 |
| the method changed, and still has the name | 7 |
| it belongs to a dependency | 3 |

So the projects corrected 14 of them. Most of the others are old names of classes that are not corrected yet. A place that nobody corrects can still be right, so this table does not say more than that.

**What the limit loses.** The tool counted almost 60,000 possible uses in these changes, mostly of common names such as `=`, `name` or `first`. The ones with at most two other classes left that understand the message were read by hand, four names, and in each the right class still answers. For the others nobody can say. The planted projects and the known breakages lose nothing.

**The whole year at once.** Builds 30 → 337, with the same loads, have 13 reports that no single one of the 43 changes has. The rules were corrected once more on this run, for a class that stands for another one. What is left:

| | Right | Wrong | Undecided |
| --- | --- | --- | --- |
| Certain, 9 | 9 | 0 | 0 |
| Likely, 4 | 0 | 1 | 3 |

The nine are in a package of XMLParser that the load leaves out. The wrong one says that `SoilBehaviorDescription` stands for `Behavior`. The undecided ones are two copies of a method that Pharo wrote again, which may work as before, and a class of Toplo that stands for `CompletionEngine`, but may never meet the code that sends the new message.

So a certain report can be believed, and a likely one is something to look at.

**After a second review.** A reviewer read the rules, and found eleven faults that these changes did not show. For example, a comparison with `aRequest version` was taken for a test of the version of Pharo, and a use after it was missed. All of them are corrected, and tests show nearly all of them. The same runs were then made again. The 43 changes have the same 206 reports, and the whole year has the same 13 more. All of them have a link to their line now. In four large repositories that use FileTree, all 21,034 methods get the right link. Before, almost half of them had none.

**After a third review.** Three more faults were found and corrected, each with a test. A condition about a thing that was only made with the version, such as a file with the version in its name, was taken for a test of the version. A method that a class lost with its superclass was sometimes called removed. A message that a renamed class no longer understands was missed when the old name of the class stays. The same runs gave the same uses again.

The last two were also checked on all the classes of Pharo 14, from build 188 to 464 and from 464 to 830, with one made-up message for each method. All 893 methods that a class lost with its superclass or above it are reported. So are all 121 methods that a class in the place of an old one does not have. None of the 334 that it has is reported.

## False alarms

The same build on both sides has no change in it, so everything that a report says is wrong.

- Build 757 of Pharo 13 on both sides, with the whole list, three times: nothing new, in 34 projects.
- OpenPonk, which does not support Pharo 13, with build 830 of Pharo 14 on both sides, three times: nothing new.

These runs were made before the tool looked at the code. With the search in the code, one more run of each gave nothing new and no use. Build 337 of Pharo 15 on both sides, with the whole list, was also silent, in 26 projects.

In the first runs, a few facts changed from run to run and were put aside: one test of Toplo, one of OSSubprocess, and one background error of OpenPonk.

The commits of the fixes are the same check with a real change. For each breakage with a known fix, the fixed project has no new failure, and its own code has no use of what is gone. The report of OpenPonk still has one use, `TestExecutionEnvironment>>#setUpMockNameFor:inContextOf:`. It is right: this method belongs to Mocketry, which OpenPonk loads and which still sends `#tempNames`. Two tests of MuTalk look for an endless recursion, run into the time limit on some runs, and are put aside.

## Time

On a laptop where the containers run Linux x86-64 on another processor, with three images at the same time:

- **With tests**, the search in the code adds about a tenth: five small projects took 79 seconds without it and 86 with it, on average of two runs.
- **Without tests, the first time**: 10 minutes for the 26 projects of the list that support Pharo 15, all loaded again. Toplo alone took four minutes. With an empty folder of repositories, 25 projects took 11 minutes.
- **Without tests, for another change**: about one minute, when the loads are kept and `--load-in` names their image. Half of it goes into the preparation of a new image. When both images are there, about 15 seconds.
