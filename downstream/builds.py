"""Images: the builds of files.pharo.org, the image of a pull request, or a file."""

import hashlib
import re
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from zipfile import ZipFile, is_zipfile

from .fetch import download, download_latest, read_json_url, read_url
from .store import Problem, digest_of_files, read_json, write_json

FILES = "https://files.pharo.org"
JENKINS = "https://ci.inria.fr/pharo-ci-jenkins2/job/Test%20pending%20pull%20request%20and%20branch%20Pipeline/job"
BUILD_FILE = re.compile(r'href="(Pharo[\d.]+-SNAPSHOT\.build\.(\d+)\.sha\.([0-9a-f]+)\.arch\.64bit\.zip)"')
BUILD_NAME = re.compile(r"(?:(\d\d)(?:\.0)?-)?(\d{1,4}|latest)")
MERGED = re.compile(r"Obtained Jenkinsfile from ([0-9a-f]{40})\+([0-9a-f]{40}) ")
LOG_HEAD = 20_000
LISTING_AGE = 6 * 3600


@dataclass(frozen=True)
class Image:
    """An unpacked image. `key` names it in the store, `label` in a report. The key of a file comes from its contents.

    `merged` has the two commits that Jenkins merged for the image of a pull request: its last one, and the base. The
    merge itself is on no server.
    """

    key: str
    label: str
    folder: Path
    series: str
    commit: str = ""
    build: int = 0
    url: str = ""
    file: str = ""
    merged: tuple = ()

    @property
    def file_name(self):
        """The image inside `folder`. A folder that holds a loaded image packed as one file says it in `file`."""
        return self.file or next(self.folder.glob("*.image")).name

    def as_json(self):
        return {"key": self.key, "label": self.label, "pharo": self.series, "commit": self.commit, "build": self.build, "url": self.url}


class Builds:
    def __init__(self, store, series="15", log=print):
        self.store = store
        self.log = log
        self.series = str(series).split(".")[0]

    def listing(self, series=None):
        """Answer the builds of one version of Pharo as {number: (commit, address)}, oldest first."""
        series = series or self.series
        url = f"{FILES}/image/{series}0/"
        cached = self.store.folder("listings") / f"{series}.html"
        if not cached.exists() or time.time() - cached.stat().st_mtime > LISTING_AGE:
            try:
                page = read_url(self.store, url)
                if not BUILD_FILE.search(page.decode(errors="replace")):
                    raise Problem(f"{url} lists no build")
                cached.write_bytes(page)
            except Problem as problem:
                if not cached.exists():
                    raise
                self.log(f"{problem}. Taking the list of last time")
        found = {int(n): (sha, url + name) for name, n, sha in BUILD_FILE.findall(cached.read_text(errors="replace"))}
        return dict(sorted(found.items()))

    def between(self, first, last, series=None):
        return [n for n in self.listing(series) if first <= n <= last]

    def number(self, name):
        """Answer the version of Pharo and the number for `170`, `14-464` or `13-latest`."""
        build = BUILD_NAME.fullmatch(str(name))
        if not build:
            raise Problem(f"{name} is not the number of a build")
        series = build[1] or self.series
        return series, max(self.listing(series)) if build[2] == "latest" else int(build[2])

    def resolve(self, name):
        """Answer the image for a build (`170`, `14-464`, `13-latest`), a `.image`, a `.zip`, or an address."""
        name = str(name)
        if BUILD_NAME.fullmatch(name):
            series, number = self.number(name)
            return self.build(number, series)
        if re.match(r"https?://", name):
            return self.from_address(name)
        path = Path(name).expanduser()
        if not path.exists():
            raise Problem(f"{name} is neither a build number, an address nor a file")
        if path.suffix == ".zip":
            return self.from_zip(path)
        return self.from_folder(path if path.is_dir() else path.parent)

    def build(self, number, series=None):
        series = series or self.series
        listing = self.listing(series)
        if number not in listing:
            near = ", ".join(map(str, sorted(listing, key=lambda n: abs(n - number))[:4]))
            raise Problem(f"Pharo {series} has no build {number}. The nearest ones are {near}")
        commit, url = listing[number]
        archive = download(self.store, url, self.store.folder("downloads") / url.rsplit("/", 1)[1], is_zipfile)
        folder = self.unpack(archive, f"{series}-{number}")
        return Image(f"{series}-{number}", f"Pharo {series} build {number}", folder, series, commit, number, url)

    def from_address(self, url):
        """Two addresses can end in one name, and the file of an address can change."""
        name = url.split("?")[0].rstrip("/").rsplit("/", 1)[1]
        folder = self.store.folder("downloads", "addresses", hashlib.sha256(url.encode()).hexdigest()[:16])
        return self.from_zip(download_latest(self.store, url, folder / name, is_zipfile, self.log), url)

    def from_zip(self, archive, url=""):
        if not is_zipfile(archive):
            raise Problem(f"{archive} is not a zip file, or not all of it")
        match = re.search(r"-64bit-([0-9a-f]{7,})\.zip$|sha\.([0-9a-f]+)\.", archive.name)
        with open(archive, "rb") as contents:
            digest = hashlib.file_digest(contents, "sha256").hexdigest()[:12]
        folder = self.unpack(archive, f"file-{digest}")
        return Image(folder.name, archive.stem, folder, series_of(folder), (match and (match[1] or match[2])) or "", 0, url)

    def from_folder(self, folder):
        images = list(folder.glob("*.image"))
        if len(images) != 1:
            raise Problem(f"{folder} holds {len(images)} images. Give a folder with one")
        return Image(f"folder-{digest_of_files(folder)}", images[0].stem, folder.resolve(), series_of(folder))

    def unpack(self, archive, key):
        target = self.store.folder("images") / key
        with self.store.lock(f"image-{key}"):
            if not target.exists():
                with self.store.new_folder(target) as building, ZipFile(archive) as contents:
                    contents.extractall(building)
        return target

    def pull_request(self, number):
        """Answer the images without and with a pull request of Pharo.

        Jenkins deletes old images. A comparison can go on without them, with the images of the last time.
        """
        file = self.store.folder("listings") / f"PR-{number}.json"
        try:
            images = self.find_pull_request(number)
        except Problem as problem:
            kept = [Image(**{**known, "folder": Path(known["folder"]), "merged": tuple(known["merged"])})
                    for known in (read_json(file) if file.exists() else [])]
            if not kept or not all(image.folder.exists() for image in kept):
                raise
            self.log(f"{problem}. Taking the images of last time")
            return tuple(kept)
        write_json(file, [{**asdict(image), "folder": str(image.folder)} for image in images])
        return images

    def find_pull_request(self, number):
        """Ask GitHub and Jenkins for the two images.

        A merged one has the build of its merge commit and the build before it. For an open one, Jenkins keeps an
        image for a while. The image without the change is the build of the commit that Jenkins merged it into.
        """
        data = read_json_url(self.store, f"https://api.github.com/repos/pharo-project/pharo/pulls/{number}")
        series = re.sub(r"\D.*", "", data["base"]["ref"].removeprefix("Pharo"))
        if not series:
            raise Problem(f"pull request {number} is for the branch {data['base']['ref']}, which has no builds")
        listing = self.listing(series)
        if data["merged"]:
            merged = data["merge_commit_sha"]
            numbers = [n for n, (sha, _) in listing.items() if merged.startswith(sha)]
            if not numbers:
                raise Problem(f"no build of Pharo {series} is the merge commit {merged[:10]} of pull request {number}. "
                              "Give the two build numbers around it")
            before = [n for n in listing if n < numbers[0] and listing[n][0] != listing[numbers[0]][0]]
            return self.build(before[-1], series), self.build(numbers[0], series)
        return self.open_pull_request(number, series, listing, data["base"]["sha"])

    def open_pull_request(self, number, series, listing, base):
        job = f"{JENKINS}/PR-{number}"
        try:
            answer = read_json_url(self.store, f"{job}/api/json?tree=builds[number,artifacts[relativePath,fileName]]")
        except Problem as problem:
            raise Problem(f"Jenkins gives no build of pull request {number}: {problem}") from problem
        for build in answer.get("builds", []):
            for artifact in build["artifacts"]:
                if re.fullmatch(rf"Pharo{series}\.0-PR-64bit-[0-9a-f]+\.zip", artifact["fileName"]):
                    url = f"{job}/{build['number']}/artifact/{artifact['relativePath']}"
                    name = f"PR-{number}-{build['number']}-{artifact['fileName']}"
                    archive = download(self.store, url, self.store.folder("downloads") / name, is_zipfile)
                    log = read_url(self.store, f"{job}/{build['number']}/consoleText", LOG_HEAD).decode(errors="replace")
                    merged = MERGED.search(log)
                    with_change = replace(self.from_zip(archive, url), label=f"pull request {number}", merged=merged.groups() if merged else ())
                    return self.base_of(merged[2] if merged else base, series, listing), with_change
        raise Problem(f"Jenkins keeps no image of pull request {number} any more. Give two images instead")

    def base_of(self, base, series, listing):
        """Answer the build of the commit `base`. Not every commit has one, so the newest build stands in for it."""
        for number, (sha, _) in listing.items():
            if base.startswith(sha):
                return self.build(number, series)
        return self.build(max(listing), series)


def series_of(folder):
    """Answer the version of Pharo, such as `15`, that the file beside the image says."""
    version = folder / "pharo.version"
    if version.exists():
        digits = re.match(r"\d+", version.read_text().strip())
        if digits:
            return digits[0][:2]
    for path in folder.iterdir():
        named = re.match(r"Pharo(\d\d)", path.name)
        if named:
            return named[1]
    raise Problem(f"nothing in {folder} says which version of Pharo it is: add a file `pharo.version` with `15.0`")
