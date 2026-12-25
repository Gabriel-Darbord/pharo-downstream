# How the two sides talk

A run has two parts. The program on the host starts an image, watches it and ends it. The packages in `src/` run in the image, load the project and run its tests. They share one folder. In a container, it is the only folder that the image can write to.

The host writes `request.json` and starts the image with `DsRun runFile: '…/request.json'`. The image writes `journal.jsonl`, one JSON object per line, and flushes every line. What happened before a crash or a hang is therefore on disk.

The image never decides what a result means. The host does, from the journal and from how the process ended.

## The request

| Key | Meaning |
| --- | --- |
| `journal` | where the image writes the journal |
| `load` | what to load: `baseline`, `repository`, `groups`, and `files` that the project would download |
| `inventory` | where the image writes the classes and methods that the load brought, see below |
| `probes` | parts of the old image to put back before the load, see [causes](causes.md) |
| `change` | a change to Pharo to load beside the project, see [used images](used-images.md) |
| `packages` | patterns of the packages whose tests run |
| `only`, `skip` | names of tests to run or to leave out |
| `timeLimit` | seconds for one test |
| `spies` | methods to watch while the tests run |
| `settle` | seconds that background processes get to fail, after the load and after the tests |
| `save` | whether the image saves itself at the end |

## The inventory

`inventory.jsonl` also has one JSON object per line. The image writes only what it reads in the code, and the host decides what that means.

| Line | What it has |
| --- | --- |
| a package | its name, and the repository and folder that it comes from |
| a class | its superclass, traits, variables and pools, and what its traits give it |
| a method | its source, and its uses: each one with its line |
| `unread` | a package or a file that the image could not read, and why |

A use is a message, a name, a variable, a symbol or a pragma. A message also names its receiver as far as the code shows it: `self`, `super`, an instance of a class, a class, the answer of another message, or a variable together with all that the method sends to it.

A use with `"unsure": true` is in a branch for one version of Pharo, and the image could not tell which version. The host then counts it as possible only.

A line with `"unloaded": true` is about a package that is in the repository of the project, and that the load left out.

The catalogue of Pharo itself has the same lines without the uses, and the names of all messages that its code sends.

## The journal

| Event | Written when |
| --- | --- |
| `started` | the image runs; it gives the version of Pharo and of the VM |
| `conflict` | two versions of a project are asked for; it says which one stays |
| `warning` | the load gives a warning, and goes on |
| `loaded` | the project is loaded; it gives the commit of every repository, and the names that nothing defines any more |
| `changed` | a change to Pharo is loaded beside the project |
| `tests` | the tests are chosen; it gives their number |
| `suite` | the resources of a test class start; it gives the tests of the class |
| `start`, `end` | a test starts or ends; `end` gives the result, the error and its stack |
| `suite-error` | the tests of a class cannot be made, or a resource that they need fails |
| `background` | a process that is not the main one stops with an error |
| `hit` | a watched method runs for the first time |
| `missing-package`, `probe-error` | the image cannot do what the request asks for |
| `stopped` | the main process has an error that nothing handles |
| `finished` | everything that was asked for is done |

## How a run can end

The exit code of `pharo … test` does not say whether tests failed, so it is not used. These are the names of what can happen:

| Name | Meaning |
| --- | --- |
| `completed` | the image did everything |
| `load-error`, `load-debugger` | the load stops with an error, or with a breakpoint |
| `load-hang` | the load says nothing for 15 minutes |
| `load-crash`, `load-exit` | the VM crashes, or the image quits, during the load |
| `stopped`, `exited`, `hang`, `crash` | the same after the load, but not in a test |
| `too-slow` | all tests together take more than 30 minutes |
| `too-many-restarts` | six tests ended the image |

A test ends as `passed`, `failure`, `error`, `skipped`, `timeout`, `hang`, `crash` or `exit`. The last three end the image too. The host then starts the image again for the tests that are left. When a resource ends the image, all the tests that need it get this result.

`timeout` means that SUnit could stop the test. `hang` means that it could not: the image did not answer any more, and the host ended it.
