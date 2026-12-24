# Downstream

[![Pharo](https://img.shields.io/badge/Pharo-13--15-%23aac9ff.svg)](https://github.com/pharo-project/pharo)
[![CI](https://github.com/Gabriel-Darbord/pharo-downstream/actions/workflows/ci.yml/badge.svg?branch=main&event=push)](https://github.com/Gabriel-Darbord/pharo-downstream/actions/workflows/ci.yml?query=branch%3Amain+event%3Apush)

Downstream says which public Pharo projects a change to Pharo breaks, and which ones still use what it removes. It is for the author or the reviewer of the change.

It takes two images, one without the change and one with it. It loads the same projects at the same commits in both, runs their tests, and reports only what is new: the project, the test, the error, the likely cause, and a short script that shows the failure in a stock image. It also looks for uses of what the change removes or renames in code that no test runs. The idea comes from [Crater](https://github.com/rust-lang/crater), which does this for Rust.

## Use it

You need Python 3.12 or newer, Git, and Docker. There is nothing to install in an image: the tool downloads the images and loads its own code in copies of them.

```sh
git clone https://github.com/Gabriel-Darbord/pharo-downstream
cd pharo-downstream
python3 -m downstream compare 203 204 ChatPharo@eaf5fdd871 --confirm
```

`203` and `204` are the numbers of two [builds of Pharo 15](https://files.pharo.org/image/150/). `ChatPharo` is a project of the list, here at the commit before its authors adapted it. The answer is:

> **Pharo 15 build 203 → Pharo 15 build 204**
>
> **1 project of 1 has new failures**, with 1 cause.
>
> **[ChatPharo](https://github.com/pharo-llm/chatpharo/tree/eaf5fdd871f9e81202450d46eddf9523a1e7085e)**
>
> **The change removes the method `WorldMorph class>>#doOneCycle`. Confirmed: with that put back, the failure is gone.**
>
> - a background process stops with an error
> - Error: `MessageNotUnderstood Message not understood: WorldMorph class >> #doOneCycle`
> - Stack: `Symbol>>handleDoesNotUnderstand:to:` ← `Object>>doesNotUnderstand:` ← `BaselineOfAIChatPharo class>>showFirstLaunchSetupIfNeeded` ← `ChatPharoPharoInferReadinessPresenter class>>openIfNeededThen:`
> - Failed runs: 0/5 without the change, 5/5 with it
> - Script: `scripts/ChatPharo-MessageNotUnderstood….st`, which fails in a stock image with the change and passes in one without it

Here, no test fails: the error is in a process that the load starts. A tool that looks only at the tests, or at the exit code, would miss it.

## Commands

```sh
python3 -m downstream compare 170 171              # two builds, a few quick projects
python3 -m downstream compare 14-464 14-465 --all  # two builds of Pharo 14, the whole list
python3 -m downstream compare old.image new.image Bloc Seaside
python3 -m downstream pr 20660                     # a pull request of Pharo
python3 -m downstream compare 170 171 --all --no-tests   # only look at the code: minutes, not hours
python3 -m downstream bisect 160 180 Bloc@badee14273
python3 -m downstream projects                     # the list
python3 -m downstream clean                        # delete old prepared images
```

- Without a project, the tool takes the quick ones of the list. `--all` takes all of them, and can take hours.
- `--jobs 6` runs six images at the same time.
- `--no-tests` loads each project once and looks at [what it still uses](docs/uses.md). No test runs.
- `--confirm` puts the old code back to check a cause, and runs each script in stock images.
- `--used` also loads the change in an image that already holds the project.
- The same command goes on where it was stopped.

Each comparison writes `report.md`, `report.json` and `scripts/` to a folder of `downstream-reports/`. The exit code is 0 when nothing is new, 1 when something fails or uses what is gone, and 2 when the tool could not work.

## What is at risk

**Loading a project runs its code.** By default, every image runs in a container without a network and without any folder of yours. The tool gives no token to an image. A container is not a perfect wall.

With `--sandbox native` there is no container: the code of every project can then read, change and send everything that you can. The tool never chooses this by itself. [Safety](docs/safety.md) has the details.

## What it does not cover

- A method that is still there and now does something else shows only when a test of a project runs it.
- Pharo has no types. A message that something else still understands is only *possibly* a use of what is gone. The report counts these uses and does not show them, so it can miss one. [What the projects still use](docs/uses.md) has the rules.
- It says nothing about private projects, or about public ones that are not on the list. You can [describe your own project](docs/projects.md) in a small file.
- The images run on Linux x86-64. A failure that needs macOS or Windows does not show.
- A test that needs the network, or a real screen, fails on both sides and is not news.
- The cause is a guess when the report says so.
- Pharo contains projects such as Spec. They are compared at the version of each image, not at the one that a project asks for.

The report speaks about a change. It does not say how good a project is.

## Documentation

- [How it works](docs/how-it-works.md): one run, what is the same on both sides, how two runs are compared, what is kept on disk
- [What the projects still use](docs/uses.md): how the tool finds uses that no test runs, and how sure it is
- [Causes](docs/causes.md): how a cause is named, and what the scripts do
- [The projects](docs/projects.md): the list, how it was chosen, what is left out and why
- [Used images](docs/used-images.md): what shows only in an image that is not new
- [Safety](docs/safety.md): what the code of a project can do
- [Evaluation](docs/evaluation.md): known breakages, planted cases, and false alarms
- [Protocol](docs/protocol.md): how the host and an image talk, and every way a run can end
- [Related work](docs/related-work.md)

## Development

```sh
python3 -m unittest                  # the tests of the host side
python3 -m evaluation.planted        # small planted projects, in containers
python3 -m evaluation.uses           # what real projects use of real changes
```

The code that runs in an image is in `src/`. Load it with its tests from a clone:

```smalltalk
Metacello new
	baseline: 'Downstream';
	repository: 'tonel://path/to/pharo-downstream/src';
	load
```

The license is [MIT](LICENSE).
