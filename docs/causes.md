# How a cause is named

The tool compares the two images: classes, methods and variables that the change removed, renamed, added or wrote again. It then looks for the part of this difference that explains an error.

Each cause has one of four levels:

- **Confirmed**: the tool put that part of the old image back, loaded the project again, and the failure was gone. This needs `--confirm`.
- **Likely**: the error itself names what the change took away.
- **A guess**: the failure went through a method that the change touched. Nothing more is known.
- **Not known**: nothing in the change fits.

Only the first two are said without the word "guess" in the report.

## What makes a cause likely

| The error | The cause |
| --- | --- |
| a message is not understood, and the old image had a method for this receiver | the change removes or renames this method |
| a method of the project reads a name that nothing defines any more | the change removes this class, global or class variable |
| the same, and the name was a second name of a class, such as a deprecated alias | the change removes this name |
| a class of the project uses an instance variable that its superclass no longer has | the change removes this variable |
| the text of the error names a class or a method that is gone | the change removes or renames it |
| the change adds a method, the project already has one with the same name in a subclass, and the failure goes through it | the method of the project takes the place of the new one |

A class or a method counts as renamed when a new one has almost the same methods or the same source.

## When the error says too little

A test that expects 20 and gets 25 has a short stack. The tool then runs this test once more and watches every method that the change wrote again or added. The ones that the test runs are guesses.

`--confirm` turns a guess into knowledge, or removes it. A change can take away two things that the same method needs. The second one shows only when the first is back, so the tool goes on from there, for up to six steps. For a method of the project that takes the place of a new one, the tool puts back every method that began to send this message.

A test that fails only after others would pass alone in any case, and prove nothing. It is tried after the same others.

## Failures with the same cause

Failures are one group when they have the same likely cause. Without a likely cause, they are one group when the class of the error, its text without numbers, and the first method on the stack are the same. Groups that turn out to have the same cause become one.

With `--confirm`, the groups follow what was seen. The tool runs all the tests of the project with the cause put back. Every failure that is gone there belongs to this cause, whatever its error says. A failure that is still there gets a group of its own.

The tool looks for the cause of five groups of a project, those with a test first.

## The script

Every group has a script that shows one failure in a stock image. It loads the project with each dependency at the commit of the run, and runs one test:

```sh
pharo --headless Pharo.image st --save --quit Bloc-example.st   # loads the project
pharo --headless Pharo.image st --quit Bloc-example.st          # runs the test, ends with 0 or 1
```

Some tests fail only after others. The tool finds out how little is enough: the test alone, or the tests of its class. When neither is, the script shows the name that nothing defines any more, if there is one. Otherwise it runs all the tests of the project, in the order of the tool.

An error of a background process has a script too. When the load starts the process, the script only loads the project and waits. When a test starts it, the script runs the tests of this class and waits.

With `--confirm`, the tool runs the script in both stock images, and the report says whether it fails in one and passes in the other. In this check, the repositories come from the local mirrors. This needs one method more in the stock image, `IceGitFileRemote>>projectPath`, because Metacello asks a remote on disk for a name that only a remote on GitHub has. The script itself does not need it. There is no network in this check either: the host puts the files that the project would download in their place.

A script can ask for a repository that the run did not need: to register a dependency, Metacello reads the baselines of everything that the dependency names, also of what is not loaded then. The host clones what is missing, and the script runs again. When the project does not load with the script, the report says that the script was not checked. This is not the same as a script that shows nothing.

The script registers its dependencies and does not lock them. Metacello does not load a locked project that is not in the image yet. [pharo-metacello-pin](https://github.com/newapplesho/pharo-metacello-pin) locks, and therefore loads every project by itself, one after the other. Here, the groups that the baseline of the project asks for would be lost that way.
