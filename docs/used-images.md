# Used images

A stock image is built from nothing. Many people do not work in a new image: they load a change of Pharo in the image that they use. Some problems show only there. An object of the old shape is still alive, a class variable has its old value, a registration names a class that is gone.

```sh
python3 -m downstream compare 170 171 Bloc@badee14273 --used
```

With `--used`, each project is run a third time:

1. the project is loaded in the image without the change, and the image is saved;
2. the packages of Pharo that differ between the two commits are loaded in that image, as Iceberg does when you change the branch;
3. the tests run in a fresh start of this image.

The result is compared with the new image that has the change and the project. The report has two lists: what fails only in the used image, and what fails only in the new one. The second list matters too: a method that was compiled before the change can go on working in a used image and break in a new one.

## Limits

- Both images must be builds, or images of a pull request: the tool takes the changed packages from the sources of Pharo at their commits.
- Only packages load. What the build of an image does by hand, outside the packages, is missing in the used image. Such a difference shows as a failure that a real user would not have.
- An image that somebody used for months holds more than a project. This check covers what one load of a project leaves behind.
