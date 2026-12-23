"""Where an image runs: in a container, or directly on this machine.

The code of a project is not trusted. In a container it sees no folder of the user, has no network, and cannot gain
rights. Directly on the machine it can do everything the user can.
"""

import os
import platform
import re
import shutil
import stat
import subprocess
import threading
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .fetch import download
from .mirrors import HOSTS
from .store import REPOSITORY, Problem, digest_of_files

VM_URL = "https://files.pharo.org/get-files/{series}0/pharo-vm-{system}-stable.zip"
SYSTEMS = {("Darwin", "arm64"): "Darwin-arm64", ("Darwin", "x86_64"): "Darwin-x86_64", ("Linux", "x86_64"): "Linux-x86_64"}


PACKED = "loaded.tar"


def git_config(mirrors):
    """The settings that send every address of a known host to the mirrors."""
    lines = []
    for host in HOSTS:
        lines.append(f'[url "file://{mirrors}/{host}/"]')
        lines += [f"\tinsteadOf = https://{host}/", f"\tinsteadOf = git@{host}:", f"\tinsteadOf = git://{host}/"]
    return "\n".join([*lines, "[safe]", "\tdirectory = *", ""])


@dataclass(eq=False)
class Started:
    """A process that runs an image. `Sandbox.stop` ends it, and `Sandbox.finish` says how it ended."""

    process: subprocess.Popen
    name: str = ""
    extra: dict = field(default_factory=dict)


class Sandbox:
    """The common part. A subclass knows how to start an image, and where the image sees a folder of this machine."""

    kind = ""
    system = ""

    def __init__(self, store, series, vm=None, slots=1):
        self.store = store
        self.series = series
        self.vm = Path(vm).expanduser().resolve() if vm else self.fetch_vm()
        self.running = set()
        self.slots = threading.BoundedSemaphore(slots)
        self.stopping = False

    def fetch_vm(self):
        """One VM for both images: the stable one of the newest Pharo that is compared."""
        url = VM_URL.format(series=self.series, system=self.system)
        archive = download(self.store, url, self.store.folder("downloads") / f"vm-{self.series}-{self.system}.zip")
        folder = self.store.folder("vms") / f"{self.series}-{self.system}"
        with self.store.lock(f"vm-{folder.name}"):
            if not folder.exists():
                with self.store.new_folder(folder) as building:
                    subprocess.run(["unzip", "-q", archive, "-d", building], check=True) if shutil.which("unzip") \
                        else unzip(archive, building)
        return folder

    def sweep(self):
        """Delete what a killed run left behind."""
        for folder in self.store.abandoned():
            self.sweep_run(folder)
            shutil.rmtree(folder, ignore_errors=True)

    def sweep_run(self, folder):
        pass

    def start(self, *arguments, **options):
        """Run a copy of an image as soon as one of the slots is free."""
        self.slots.acquire()
        try:
            if self.stopping:
                raise Problem("stopped")
            started = self.launch(*arguments, **options)
        except BaseException:
            self.slots.release()
            raise
        self.running.add(started)
        return started

    def finish(self, started):
        """Answer the exit code, and whether the memory limit ended the run. Free what the run used."""
        try:
            return self.close(started)
        finally:
            self.running.discard(started)
            self.slots.release()

    def stop_all(self):
        """End what this sandbox started, and nothing else."""
        self.stopping = True
        for started in list(self.running):
            self.stop(started)

    def executable(self):
        names = [p for p in self.vm.rglob("*") if p.is_file() and p.name in ("pharo", "Pharo")]
        names = [p for p in names if "MacOS" in p.parts or p.parent == self.vm] or names
        if not names:
            raise Problem(f"{self.vm} holds no Pharo VM")
        return names[0]


class Container(Sandbox):
    kind = "container"
    system = "Linux-x86_64"

    def __init__(self, store, series, vm=None, slots=1, memory="4g"):
        super().__init__(store, series, vm, slots)
        self.memory = memory
        self.image = self.build()

    @staticmethod
    def available():
        if not shutil.which("docker"):
            return False
        return subprocess.run(["docker", "info"], capture_output=True).returncode == 0

    def build(self):
        folder = REPOSITORY / "container"
        name = f"pharo-downstream:{digest_of_files(folder)}"
        with self.store.lock("container"):
            if subprocess.run(["docker", "image", "inspect", name], capture_output=True).returncode:
                done = subprocess.run(["docker", "build", "--quiet", "--platform", "linux/amd64", "-t", name, folder],
                                      capture_output=True, text=True)
                if done.returncode:
                    raise Problem(f"the container does not build: {done.stderr[-800:]}")
        return name

    def launch(self, image, work, arguments, output, keep="", display=False, network=False):
        """Run a copy of the image. `work` is the only folder that it can write to.

        `keep` names a file of `work` that gets the folder of the image at the end, as a tar archive. `display`
        starts a virtual screen, for a project that opens windows. The image itself stays headless.
        """
        name = f"downstream-{uuid.uuid4().hex[:12]}"
        (work / "gitconfig").write_text(git_config("/mirrors"))
        screen = "Xvfb :7 -screen 0 1280x1024x24 -nolisten tcp >/dev/null 2>&1 & export DISPLAY=:7; sleep 1; "
        script = ((screen if display else "") +
                  "mkdir -p /tmp/home /tmp/image && cp /work/gitconfig /tmp/home/.gitconfig && cd /tmp/image && "
                  f"{{ if [ -f /image/{PACKED} ]; then tar xf /image/{PACKED}; else cp -R /image/. . && chmod -R u+w .; fi; }} && "
                  '{ ulimit -c 0; "$@"; code=$?; [ -f crash.dmp ] && cp crash.dmp /work/; '
                  + (f"tar cf /work/{keep} .; " if keep else "") + "exit $code; }")
        relative = self.executable().relative_to(self.vm)
        command = ["docker", "run", "--name", name, "--platform", "linux/amd64", "--init",
                   "--network", "bridge" if network else "none", "--memory", self.memory, "--pids-limit", "1024",
                   "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                   "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp/home",
                   "-v", f"{image.folder}:/image:ro", "-v", f"{self.vm}:/vm:ro",
                   "-v", f"{self.store.folder('mirrors')}:/mirrors:ro", "-v", f"{REPOSITORY / 'src'}:/runner:ro",
                   "-v", f"{work}:/work", self.image, "bash", "-c", script, "run",
                   f"/vm/{relative}", "--headless", image.file_name, *arguments]
        (work / "container").write_text(name)
        process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   start_new_session=True)
        return Started(process, name, {"work": work})

    def sweep_run(self, folder):
        """The image can write to this folder too, so only a name that this tool gives is believed."""
        only_plain_files(folder)
        for file in folder.glob("**/container"):
            name = file.read_text(errors="replace")
            if re.fullmatch(r"downstream-[0-9a-f]{12}", name):
                subprocess.run(["docker", "rm", "-f", name], capture_output=True)

    def stop(self, started):
        subprocess.run(["docker", "kill", started.name], capture_output=True)
        started.process.wait()

    def close(self, started):
        code = started.process.wait()
        state = subprocess.run(["docker", "inspect", "-f", "{{.State.OOMKilled}}", started.name],
                               capture_output=True, text=True).stdout.strip()
        subprocess.run(["docker", "rm", "-f", started.name], capture_output=True)
        only_plain_files(started.extra["work"])
        return code, state == "true"

    def path(self, work, name):
        return f"/work/{name}"

    runner = "/runner"


class Native(Sandbox):
    kind = "no container"

    def __init__(self, store, series, vm=None, slots=1, **_):
        machine = {"AMD64": "x86_64", "aarch64": "arm64"}.get(platform.machine(), platform.machine())
        self.system = SYSTEMS.get((platform.system(), machine))
        if not self.system and not vm:
            raise Problem(f"there is no stable VM for {platform.system()} {machine}. Use a container, or give --vm")
        super().__init__(store, series, vm, slots)

    def launch(self, image, work, arguments, output, keep="", display=False, network=False):
        home = work / "home"
        home.mkdir(exist_ok=True)
        (home / ".gitconfig").write_text(git_config(self.store.folder("mirrors")))
        copy = work / "image"
        if (image.folder / PACKED).exists():
            copy.mkdir()
            subprocess.run(["tar", "xf", image.folder / PACKED, "-C", copy], check=True)
        else:
            shutil.copytree(image.folder, copy)
        environment = {"HOME": str(home), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "TMPDIR": str(home)}
        process = subprocess.Popen([self.executable(), "--headless", image.file_name, *arguments], cwd=copy,
                                   env=environment, stdout=output, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   start_new_session=True)
        return Started(process, "", {"copy": copy, "work": work, "keep": keep})

    def stop(self, started):
        started.process.kill()
        started.process.wait()

    def close(self, started):
        code = started.process.wait()
        dump = started.extra["copy"] / "crash.dmp"
        if dump.exists():
            shutil.copy(dump, started.extra["work"] / "crash.dmp")
        if started.extra["keep"]:
            subprocess.run(["tar", "cf", started.extra["work"] / started.extra["keep"], "-C", started.extra["copy"], "."])
        return code, False

    def path(self, work, name):
        return str(work / name)

    @property
    def runner(self):
        return str(REPOSITORY / "src")


def unzip(archive, folder):
    """`zipfile` forgets which files can be run and which are links."""
    with zipfile.ZipFile(archive) as contents:
        for entry in contents.infolist():
            path = Path(contents.extract(entry, folder))
            mode = entry.external_attr >> 16
            if mode & 0o170000 == 0o120000:
                target = path.read_text()
                path.unlink()
                path.symlink_to(target)
            elif mode and not entry.is_dir():
                path.chmod(mode & 0o777)


def only_plain_files(folder):
    """Delete the links and the pipes of a folder that an image wrote to.

    A link could name any file of this machine, and what the tool reads there would end in a report.
    """
    for root, folders, files in os.walk(folder):
        for name in [*folders, *files]:
            path = Path(root, name)
            mode = path.lstat().st_mode
            if not stat.S_ISDIR(mode) and not stat.S_ISREG(mode):
                path.unlink()


def make_sandbox(store, series, kind="auto", **options):
    if kind == "native":
        return Native(store, series, **options)
    if Container.available():
        return Container(store, series, **options)
    if kind == "container":
        raise Problem("Docker does not answer. Start it, or accept the risk with --sandbox native")
    raise Problem("Docker does not answer. A project's code would run with all your rights: "
                  "start Docker, or accept that with --sandbox native")


def crash_summary(work):
    """Answer the reason and the Smalltalk stack that the VM wrote when it crashed."""
    dump = work / "crash.dmp"
    if not dump.exists():
        return None
    text = dump.read_text(errors="replace")
    reason = next((l.strip() for l in text.splitlines() if re.search(r"fault|signal|abort|assert|memory", l, re.I)), "crash")
    frames = re.findall(r"^\s*0x[0-9a-f]+ [MIl]? ?(\S.*?>\S+)", text, re.M)[:20]
    return {"reason": reason[:200], "frames": frames}
