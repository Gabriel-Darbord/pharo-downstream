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

The tool finds five of the eight. One of them was missed at first, and one was written down with the wrong builds.

| Case | Found | What the tool says, or why it says nothing |
| --- | --- | --- |
| MuTalk, `OCMessageNode>>#selector:` | yes | 13 tests. Confirmed: this method |
| MethodProxies, aliases such as `RBPragmaNode` | yes | 1 test and 5 names. Confirmed: the test needs all five names back |
| MCP, `OCProgramNode>>#formattedCodeIn:` | yes | 13 tests with 8 different errors. Confirmed: this method explains all of them |
| Seaside, `Context>>#tempNames` | yes, after a correction | 1 test. Likely, and not confirmed: with this method back the test still fails, probably because the same change also wrote `Context>>#tempNamed:` again |
| MCP, a repository whose folder is gone | yes, at other builds | 11 tests. A guess: `LGitRepository>>#open` was written again, which is right |
| MuTalk, new messages that `TestSuite` sends to its tests | no | the tests of this part of MuTalk already fail in the oldest build of Pharo 14 that still exists, for another reason. What fails on both sides is not news |
| CodeParadise, `Behavior>>#removeMethod:` | no | the only tests that remove a method skip themselves |
| OpenPonk, `Context>>#tempNames` | no | only a helper for a CI service sends it, and no test runs this helper |

- **Seaside** was missed at first. The project in the list did not load the development tests. It does now.
- **MCP, a repository whose folder is gone**: the project names build 160. Between 159 and 160 the tool found nothing new, because the tests already fail in 159. `bisect 150 159` then named build 159.
- **The last two** show the limit of the method: it sees what the tests of a project run, and nothing else.

Run them again with `python3 -m evaluation.breakages --confirm`, and with `--fixed` for the commits of the fixes.

## Planted cases

[`evaluation/planted.json`](../evaluation/planted.json) has fourteen small projects and one planted change that breaks most of them, each in its own way. All parts of the change are in the same image, so the tool must also tell them apart.

| Planted | What the report must say |
| --- | --- |
| a removed method | new error, likely cause: this method |
| a renamed class | new error, likely cause: the class and its new name |
| a changed answer | new failure, a guess: the method that was written again |
| an override that the project already has, and that takes the place of an added method | new error, likely cause: both methods |
| an override that the project already has, and that hides the change | nothing |
| a failure that existed before | nothing new; one failure on both sides |
| tests that fail at random | nothing new; the tests are put aside |
| a load error | new load error, likely cause: the removed method |
| an endless loop | new `timeout`, a guess: the method that was written again |
| an endless loop that stops the whole image | new `hang`, a guess: the method that was written again |
| a crash of the VM | new `crash`, a guess: the method that was written again |
| an error in a background process | new background error, likely cause: the removed method. All tests pass |
| a test resource that uses a removed method | new errors for both tests of the class, likely cause: the removed method |
| a test resource that is never available, before a class that the change breaks | one failure on both sides, and the new error of the second class |

Ten runs in a row gave the right answer for all fourteen. With `--confirm`, the tool also confirms each cause, and each script fails with the change and passes without it.

The first run of the tool on these cases found 7 of 12. The first run with `--confirm` found three more faults. All of them were in the tool, not in the cases, and were corrected before these runs. The two cases with a resource came later, after a review: the tool stopped at such a resource, or reported its tests as missing.

Run them with `python3 -m evaluation.planted --times 10`. Two of them also run in the CI.

## False alarms

The same build on both sides has no change in it, so everything that a report says is wrong.

- Build 757 of Pharo 13 on both sides, with the whole list, three times: nothing new, in 34 projects.
- OpenPonk, which does not support Pharo 13, with build 830 of Pharo 14 on both sides, three times: nothing new.

In these runs, a few facts changed from run to run and were put aside: one test of Toplo, one of OSSubprocess, and one background error of OpenPonk.

The commits of the fixes are the same check with a real change. For each breakage with a known fix, the fixed project shows nothing new. Two tests of MuTalk look for an endless recursion, run into the time limit on some runs, and are put aside.
