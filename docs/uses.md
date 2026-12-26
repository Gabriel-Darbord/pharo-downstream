# What the projects still use

Tests show what they run. A method that no test runs can still use something that a change takes away. So the tool also looks at the code: for each thing that the change removes, renames or writes again, the report says which projects use it, and where. Nothing runs for this. It needs only that a project loads.

A report says, for example:

> **Still used**
>
> **[OpenPonk](https://github.com/OpenPonk/OpenPonk)**
>
> **The change removes the method `Context>>#tempNames`.**
>
> - Likely: `OPTestFailureExporter>>#printContext:` sends `#tempNames` to `aContext`. The load leaves its package `OpenPonk-Tools` out

The name of the method is a link to its line, at the commit that was loaded.

## What counts

What a change takes away:

- methods, classes, traits, class variables, instance variables, pools, globals, and second names of a class;
- a method of a trait that a class no longer has;
- a method or an instance variable that a class of Pharo had from its superclass, when the change gives this class another superclass;
- a method or an instance variable of a class with a new name, when the new class does not have it. This counts also when the old name of the class stays;
- a method that moved to the other side of its class;
- a pragma that no code of Pharo looks for any more.

A method that moved to a superclass, or that a trait gives now, is still there. Nothing is said about it.

A package that is gone has a line at the end of the report, under "How this was made". What its classes and methods leave behind is told with each use.

How a project can use it:

- a message to an object, to `self` or to `super`;
- the name of a message as a symbol, when it is given to something that sends it, such as `perform:` or `collect:`;
- the name of a class, a global or a variable;
- a subclass, an extension, or a class that takes a trait or a pool;
- a method that overrides one that nothing sends any more, so that it does not run any more.

What a project changes in Pharo can also hide the change, or break with it:

- an extension of the project has the name of a method that the change adds or writes again. The code of the project runs in its place;
- a class of the project overrides a method with a copy of its old code, and the change writes the method again;
- a class of the project stands for one of Pharo, such as `MTTestCaseReference` for `TestCase`, and Pharo begins to send it a message that it does not understand. The name of the class must say it too, and both must share at least three messages. The project must also use the class of Pharo that begins to send the message: MuTalk gives its objects to a `TestSuite`.

When Pharo itself says what to use now, the report says it too. The tool takes this from the deprecation that the method had, from a method or a class with almost the same source, and from the other side of the class.

What the change only **deprecates** still works. It has its own part of the report, and is not a breakage. A class with a new name is there too, when Pharo keeps the old name for some time: `RBPatternParser` still stands for `OCPatternParser`. The old name works only for what the new class has. A message that the new class does not understand is a breakage.

## Certain, likely, or not said

Pharo has no types. The tool knows a receiver only when the code shows it.

| Level | When |
| --- | --- |
| **Certain** | the code says what the receiver is: `self`, `super`, a class, a literal, or a new object of a class. Or nothing has the name any more: no class of Pharo and none of the project |
| **Likely** | the name of the variable says what it holds, such as `aContext`. Or only one of the classes that are left could understand all the messages that this variable gets, and that class lost one of them. Symbols, overrides, copies and classes that stand for another one are never more than likely |
| Possible | some other class still understands the message, and the receiver can be one of those. Or the message is in a branch for one version of Pharo, and the code does not show which one. The report does not show these. `report.json` has their number and the most frequent names |

Most of the possible ones are wrong. A change that removes `value` from one class would otherwise point at every block of every project.

`self`, and what `self new` answers in a class method, can be an object of a subclass. So the tool says nothing when a subclass has the method itself.

## What is left out

- **What already failed.** The tool compares the two images. A name that is unknown in both is no news.
- **What asks first.** A message that a test such as `respondsTo:` asks for is there for another version. So is a class that the code looks for in the environment, as in `Smalltalk at: #Name ifAbsent: [ … ]`. A key of another dictionary asks for nothing.
- **A branch for another version of Pharo.** A condition counts when it compares the version itself: `SystemVersion`, or `Smalltalk version`. It can do this through a local variable that is assigned once. The tool compares the version of the image, and leaves out the branch that does not run. It runs no code of the project for this. When the version is compared with something that only the running program knows, such as an argument, both branches stay, and their uses are only possible.
  - A condition can have several parts, with `and:` or `or:`. The branch is left out when the part about the version is enough to decide. Otherwise its uses are reported.
  - A condition about something that was only made with the version is no such condition. A file can have the version in its name, and `file exists` does not ask for the version. The uses in its branch are reported.
  - The version of something else, such as a file or a request, is no version of Pharo.
- **Packages for another version.** The tool also reads the packages that are in the repository of the project and that its baseline does not load. It leaves out those that are named after another version of Pharo or another Smalltalk, or that the baseline loads only there.
- **Methods for another version**, when their name says it, such as `namesInSqueak` or `namesUpToPharo12`. In a baseline a number alone is enough, as in `postLoadUpTo12`. Elsewhere it is not: `testUpTo3` says nothing about Pharo.
- **A package that the image already had.** A project can load a package of Pharo in the same version. It is compared with the image that the project was loaded in, so it does not count as code of the project.
- **A package of Pharo that the project loads in a version of its own.** What this package uses counts. That it takes the place of a newer one does not.
- **What the project defines itself.**
- **A cause that a failure already shows.** The report tells it once, with the failure, and lists the places there under "Used in".

## What it cannot see

- A use that is only possible, as above.
- A name that the code makes while it runs, such as `('temp', 'Names') asSymbol`.
- A method that is still there and that does something else now. Only the tests can show that.
- A method that has the same name and is now found in a superclass, with another meaning.
- The code of the dependencies that the load leaves out.
- A method that could not be read. The report names it under "Not read".

A place in the report can also be code that nothing ever calls. The tool cannot know that.

## Without tests

`--no-tests` looks only at the code:

```sh
python3 -m downstream compare 14-188 14-189 --all --no-tests
python3 -m downstream pr 20660 --all --no-tests
```

Each project is loaded once, in the image without the change, and no test runs. The whole list then takes minutes in place of hours. The report needs a folder of its own: with `--out`, a folder that holds another comparison is refused. What a load wrote down is kept until one of its repositories moves, so the same image is faster the next time.

`--load-in IMAGE` loads the projects in another image. One set of loads then serves many changes:

```sh
python3 -m downstream compare 15-257 15-260 --all --no-tests --load-in 15-170
```

Take an image that is older than all the changes. What the load of a project does with the change itself, such as an error, is not seen.

## The exit code

A use that is certain or likely counts as a breakage: the exit code is 1, as for a new failure. A deprecated or a possible use does not count.
