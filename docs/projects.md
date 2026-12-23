# The projects

Each file in `projects/` describes one project. The list says nothing about the quality of a project. It says what the project uses.

```json
{
 "repository": "github://pharo-graphics/Bloc/src",
 "baseline": "Bloc",
 "tests": ["Bloc*"],
 "pharo": [13, 14, 15],
 "needs": ["display"],
 "kind": "user interface",
 "why": "A graphics library with its own windows, fonts and event loops. It reaches deep into Pharo."
}
```

| Key | Meaning |
| --- | --- |
| `repository` | the address that Metacello takes. Without a branch, it is the default branch |
| `baseline`, `groups` | what to load. Without groups, the default of the baseline |
| `tests` | patterns of the packages whose tests run |
| `pharo` | the versions of Pharo where it loads. It is left out in others |
| `needs` | what a plain image lacks. `display` starts a virtual screen. Other words are for the reader: the container has these libraries |
| `files` | files that the project downloads by itself: the address, and where they go. The host downloads them |
| `settle` | seconds that background processes get to fail, 3 when it is not given |
| `quick` | whether it runs when no project is named |
| `skip` | names of tests that never run |
| `kind`, `why` | what the project is, and why it is on the list |

You can give the path of such a file in place of a name, so your own project does not have to be on the list:

```sh
python3 -m downstream compare 170 171 my-project.json
```

## How they were chosen

The aim was about thirty projects that use different parts of Pharo, and not the thirty best known. A project is on the list when:

- it is public, and has a baseline and tests;
- it loads and runs its tests in at least one of Pharo 13, 14 and 15, without an account and without a service;
- it uses something that the others do not: the compiler, contexts, traits, widgets, sockets, files, native libraries, code generation, or a large tree of dependencies.

Tests that need the network fail in the container, on both sides. Such a test is never news.

## What is left out, and why

| Project | Reason |
| --- | --- |
| Cryptography | it does not load in Pharo 13 to 15: `X509Certificate` is not defined |
| Magritte | its baseline reads `RPackageOrganizer`, which was gone before Pharo 13 |
| TaskIt | it loads, but 170 of its 172 tests fail in Pharo 13 |
| ViennaTalk | its load downloads files from the network by itself |
| Parts of Seaside: Parasol and Security | Parasol needs the driver of a browser, and Security needs Cryptography. The other tests of Seaside are on the list |
| PharoJS with its bridge | these tests need Node or a browser. The translator is on the list |
| Drivers of databases such as PostgreSQL and MongoDB | they need a server. Voyage is on the list with its memory back end |
| Projects that call a paid service | they need an account |

SmaCC has only Pharo 13: its baseline asks for itself without a branch, and newer versions of Metacello cannot resolve that when the project is loaded at a commit. Loading at a commit is what this tool does.
