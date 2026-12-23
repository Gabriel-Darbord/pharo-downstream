"""Downloads, one at a time and never twice."""

import http.client
import http.cookiejar
import json
import shutil
import time
import urllib.error
import urllib.request

from .store import Problem, read_json, write_json

AGENT = "pharo-downstream"
PAUSE = 5
BUSY_PAUSE = 30
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


class Cut(OSError):
    """The server stopped before the end of a file."""


def request(url, read, headers=(), tries=3):
    """Open an address and answer what `read` makes of it. A transfer that stops in the middle begins again.

    Answer None when `headers` ask for a newer version and there is none.
    """
    for attempt in range(tries):
        time.sleep(PAUSE * attempt)
        try:
            with OPENER.open(urllib.request.Request(url, headers={"User-Agent": AGENT, **dict(headers)}), timeout=60) as answer:
                return read(answer)
        except urllib.error.HTTPError as error:
            error.close()
            if error.code == 304:
                return None
            if error.code in (403, 404, 410):
                raise Problem(f"{url} answers {error.code}") from error
            last = error
        except (OSError, http.client.HTTPException) as error:
            last = error
    raise Problem(f"cannot read {url}: {last}")


def read_url(store, url, most=None):
    with store.lock("network"):
        return request(url, lambda answer: answer.read(most))


def read_json_url(store, url, tries=3, pause=BUSY_PAUSE):
    """Read JSON. A busy Jenkins answers a page that asks to come back after 30 seconds, so that is what this does."""
    for attempt in range(tries):
        if attempt:
            time.sleep(pause)
        try:
            return json.loads(read_url(store, url))
        except ValueError:
            pass
    raise Problem(f"{url} does not answer with data. The server may be busy, so try again later")


def anything(_):
    return True


def download(store, url, target, whole=anything):
    """Answer the file, from the network only when it is not there yet. `whole` says whether a file is a good one."""
    with store.lock("network"):
        if not (target.exists() and whole(target)):
            request(url, lambda answer: save(answer, url, target, whole))
    return target


def save(answer, url, target, whole):
    """Write what the server sends beside the file, and take its place only when it is complete."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".partial")
    try:
        with open(partial, "wb") as out:
            shutil.copyfileobj(answer, out)
        size, expected = partial.stat().st_size, answer.headers["Content-Length"]
        if expected and size != int(expected):
            raise Cut(f"only {size} of {expected} bytes came")
        if not whole(partial):
            raise Problem(f"what {url} gives is not the file that is needed, or not all of it")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)


VERSION = {"ETag": "If-None-Match", "Last-Modified": "If-Modified-Since"}


def download_latest(store, url, target, whole=anything, log=print):
    """Answer the file as the address has it now. The server is asked each time, and sends only a file that changed.

    When the address gives nothing any more, the file of the last time is still good.
    """
    known = target.with_name(target.name + ".version.json")

    def read(answer):
        save(answer, url, target, whole)
        write_json(known, {ask: answer.headers[name] for name, ask in VERSION.items() if answer.headers[name]})

    with store.lock("network"):
        kept = target.exists() and whole(target)
        try:
            request(url, read, headers=read_json(known) if kept and known.exists() else {})
        except Problem as problem:
            if not kept:
                raise
            day = time.strftime("%Y-%m-%d %H:%M", time.localtime(target.stat().st_mtime))
            log(f"{problem}. Taking the file that was downloaded on {day}")
    return target
