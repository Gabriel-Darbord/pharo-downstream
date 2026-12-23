"""Downloads, one at a time and never twice."""

import http.cookiejar
import json
import shutil
import time
import urllib.error
import urllib.request

from .store import Problem

AGENT = "pharo-downstream"
BUSY_PAUSE = 30
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def open_url(url, tries=3):
    for attempt in range(tries):
        try:
            return OPENER.open(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=60)
        except urllib.error.HTTPError as error:
            if error.code in (403, 404, 410):
                raise Problem(f"{url} answers {error.code}") from error
            last = error
        except OSError as error:
            last = error
        time.sleep(5 * (attempt + 1))
    raise Problem(f"cannot read {url}: {last}")


def read_url(store, url, most=-1):
    with store.lock("network"), open_url(url) as answer:
        return answer.read(most)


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


def download(store, url, target):
    """Answer the file, from the network only when it is not there yet."""
    if target.exists():
        return target
    with store.lock("network"):
        if target.exists():
            return target
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".partial")
        with open_url(url) as answer, open(partial, "wb") as out:
            shutil.copyfileobj(answer, out)
        partial.rename(target)
    return target
