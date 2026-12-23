# What the code of a project can do

Loading a project runs its code: its baseline, the initialization of its classes, its tests. A project of the list, or one of its dependencies, can change at any time. Treat this code as you treat any program from the internet.

## In a container

This is the default, and needs Docker. An image runs with:

- no network;
- no folder of yours, except one that is made for the run and deleted afterwards;
- the stock image, the VM, the mirrors of the repositories and the `src/` of this tool, all read-only;
- your user number, no capabilities, and no way to gain rights;
- limits for memory and for the number of processes.

The host downloads the repositories, and the files that a project of the list is known to download. This is also so for the scripts that `--confirm` runs. An image never gets a token, and the tool asks for none.

What the image writes is data that somebody else controls. The host deletes every link and pipe in the folder of a run before it reads anything there. It clones a repository that an image asks for only from github.com, gitlab.com and bitbucket.org, and only by a plain `owner/name`. A report shows text of the projects, such as the text of an error.

A container shares the kernel of its host. It is a good wall and not a perfect one. For projects that you do not trust at all, use a virtual machine.

## Without a container

`--sandbox native` runs the images directly on your machine. The code of every project can then do everything that you can do: read your files and your keys, delete them, and use the network. The tool gives the image another home folder, so that nothing is changed there by accident. This does not stop a program that wants to do harm.

The tool never chooses this by itself. Without Docker, it stops and says so.
