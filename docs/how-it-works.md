# How it works

## One run

The tool unpacks the image, loads the packages of `src/` in it, and keeps the result as the *prepared* image. A run works on a copy, in a folder of its own.

A run is two starts of the image. The first one loads the project, waits for its background processes, and saves. The second one runs the tests. "It loaded" is not enough: a project can load without an error and fail in the next start.

Tests run in the order of their names, one class after the other. One broken resource then costs only its own class: every test that needs it gets the error of the resource, and the next classes run. This order differs from the one of `pharo … test`, so the number of failures can differ too: when one broken test disturbs the ones after it, the order decides how many fail. [Protocol](protocol.md) has the details, and every way a run can end.

## The same on both sides

- **The VM** is the same for both images: the stable one of the newer Pharo of the two. `--vm` takes another one.
- **The project** is loaded at one commit in both.
- **The dependencies** come from local mirrors. A mirror does not move while two images are compared, so a branch is the same commit on both sides. The report has a list of commits that differ. This happens when a baseline asks for something else on another version of Pharo.

In a container, an image never talks to GitHub. Git rewrites the address of a repository to its mirror. When a load asks for a repository that has no mirror yet, the host clones it, and the load starts again. So the first run of a project is slow.

Before a comparison, the tool brings the mirrors that its projects load from up to date, when they are older than a day. It writes down which ones a project needs when the project loads. For a project that never loaded, it takes all mirrors. A project can also need an old mirror that nobody expected, and a load that fails can have an old mirror as its reason. The tool then brings these mirrors up to date when the other projects are done. If one of them changed, the project loads again. If not, the comparison goes on with the first runs. While another comparison runs, no mirror changes, and the tool says so. A mirror also stays as it is when its repository is gone or does not answer. The tool tries each mirror once in a comparison.

So a dependency is normally at most one day older than its repository, also when the project itself is loaded at an old commit. An old commit of a project can therefore fail because a dependency has moved on. It then fails on both sides, and is not news.

A mirror follows the default branch of its repository, also when the repository gives this role to another branch. A branch that a project file or a baseline names stays the one it names.

## Projects that Pharo contains

Pharo contains Spec, NewTools, Iceberg, Roassal and others. When a project asks for another version of one of them, **the version of the image stays**. Its version is a part of what is compared: a change to Pharo is often a new version of Spec. With the version that the project asks for, the tool would compare the old Spec with the old Spec.

For any other conflict, the version that is asked for last wins, as with `onConflictUseIncoming`.

There is a limit. The tool knows what Pharo contains from the registry of Metacello in the stock image. Some parts, such as Fuel or the first version of Spec 2, are not registered there under the name of their baseline. For these, the version that the project asks for is loaded.

## Comparing

A run becomes a set of facts: a test passes, a background process stops with this error, a name is undefined, the load gives this warning. A fact is **new** when it is good in every run without the change and bad in every run with it.

- What fails on both sides is not news. The table at the end of the report has the count.
- When something is new or repaired, both sides run again, five times in all, or as often as `--repeat` says. One of these runs loads the project again. When the project does not load on one side, there are no tests to compare, so each of the runs is only a load. A fact that is not the same in all runs of a side is put aside, with its counts.
- A test that exists only without the change is new too, as *missing*. When the tests of a class cannot even be made any more, the report has the error once, under a name such as `FooTest (suite)`. A failing test that exists only with the change is not: there is nothing to compare it with.
- A project without anything new costs one run on each side.

## Looking at the code

The run that loads a project also writes down its classes and methods, and what each method uses: messages, names, variables, symbols, pragmas. The image writes the same for all of Pharo once, for each of the two images. The host compares the two images of Pharo, and looks each use up in both. [What the projects still use](uses.md) has the rules.

This needs no extra start of an image. `--no-tests` does only this part: one load for each project, and no tests.

## What is kept

Downloads, mirrors, unpacked and prepared images stay in `~/.cache/pharo-downstream`, or in the folder that `DOWNSTREAM_HOME` or `--home` names. The tool downloads one thing at a time. You can delete this folder at any time, when no run is active.

Prepared images take the most room, and are quick to make again. So are the inventories, which say what the code of a project uses. `clean` deletes those that nothing used for some time, or the oldest ones until the rest is small enough:

```sh
python3 -m downstream clean            # not used for 30 days
python3 -m downstream clean --days 7
python3 -m downstream clean --size 5   # keep at most 5 GB of them
```

It keeps the downloads, the mirrors and the unpacked images, because the image of a pull request may not be there to download again. It does nothing while a comparison runs.

A download that stops in the middle is not kept, and begins again. When a server does not give a file, a list of builds or the image of a pull request any more, the tool takes what it downloaded the last time, and says so. This matters for pull requests, because Jenkins deletes old images.

Results go to `downstream-reports/`, one folder for each comparison: `report.md`, `report.json`, `scripts/`, and one file for each finished project. The same command in the same place goes on where the last one stopped, with the same commits. An image that you give as a file or an address is known by its contents: when they change, it is another comparison, in another folder. The tool asks an address for a newer file each time. To start again, delete the folder or give another one with `--out`.
