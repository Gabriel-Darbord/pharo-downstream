# Changelog

## Unreleased

- Compare two images of Pharo: load the same projects at the same commits in both, run their tests, and report only what is new.
- Take the images as build numbers, as files, as addresses, or from a pull request of Pharo.
- Name every way a run can end: a load error, a debugger, a hang, a crash of the VM, an image that quits.
- Repeat what is new on both sides, and put aside what changes from run to run.
- Group the failures with the same cause, name the likely cause, and say when it is a guess. `--confirm` puts the old code back to check it.
- Write a script for each cause that shows the failure in a stock image.
- Find the first build that breaks a project.
- Load the change in an image that already holds the project, with `--used`.
- Run the images in containers without a network.
- A list of 35 projects.
