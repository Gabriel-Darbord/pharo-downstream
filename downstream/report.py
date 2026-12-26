"""The report: one Markdown page that a person reads in two minutes, and the same data as JSON."""

from .store import write_json

SHOWN_TESTS = 5
SHOWN_PLACES = 6
SHOWN_UNSTABLE = 10
SHOWN_PACKAGES = 10


def write_report(folder, comparison, results):
    """Write `report.md` and `report.json`. Answer the path of the page."""
    data = {**comparison.settings, "vm": next((r["vm"] for r in results if r.get("vm")), None), "removedPackages": comparison.removed_packages(), "projects": results}
    write_json(folder / "report.json", data)
    page = folder / "report.md"
    page.write_text(markdown(data), encoding="utf-8")
    return page


def markdown(data):
    results = data["projects"]
    if data.get("tests") is False:
        return quick_markdown(data, results)
    broken = [r for r in results if r.get("new")]
    blocks = [title(data), headline(results, broken)]
    if broken:
        blocks.append("## Broken")
        for result in broken:
            blocks += project_section(result, data)
    blocks += uses_section(results, "gone", "## Still used", STILL_USED)
    blocks += unread_section(results)
    repaired = [r for r in results if r.get("repaired")]
    if repaired:
        blocks += ["## Repaired", "\n".join(repaired_line(r) for r in repaired)]
    used = [r for r in results if r.get("used", {}).get("new") or r.get("used", {}).get("hidden")]
    if data.get("used"):
        failed = [f"- {r['project']}: {r['used']['failed']}" for r in results if "failed" in r.get("used", {})]
        same = not used and any("outcome" in r.get("used", {}) for r in results)
        blocks += ["## In a used image", USED + ("\n\nNothing differs from a new image." if same else ""), *map(used_text, used)]
        blocks += ["Not compared:\n\n" + "\n".join(failed)] if failed else []
    unstable = [r for r in results if r.get("unstable")]
    if unstable:
        blocks += ["## Put aside", "These change from run to run. The counts say how often each one failed.", unstable_table(unstable)]
    skipped = [r for r in results if "skipped" in r]
    if skipped:
        blocks += ["## Not compared", "\n".join(f"- {r['project']}: {r['skipped']}" for r in skipped)]
    blocks += uses_section(results, "deprecated", "## Now deprecated", "The change deprecates these. They still work.")
    blocks += ["## All projects", table(results, data)]
    blocks.append(details(data))
    return "\n\n".join(blocks) + "\n"


def quick_markdown(data, results):
    """The page of a look at the code alone."""
    seen = [r for r in results if "skipped" not in r]
    using = [r for r in seen if gone(r)]
    if not seen:
        said = "**Nothing was looked at.** The reasons are below."
    elif using:
        said = (f"**{plural(len(using), 'project')} of {len(seen)} {'uses' if len(using) == 1 else 'use'} code that the change "
                "removes or writes again.** No test ran.")
    else:
        said = f"**Nothing found.** The code of {plural(len(seen), 'project')} was looked at. No test ran."
    blocks = [title(data), said]
    blocks += uses_section(results, "gone", "## Still used", STILL_USED.replace("No failure above shows it. ", ""))
    blocks += unread_section(results)
    skipped = [r for r in results if "skipped" in r]
    if skipped:
        blocks += ["## Not looked at", "\n".join(f"- {r['project']}: {r['skipped']}" for r in skipped)]
    blocks += uses_section(results, "deprecated", "## Now deprecated", "The change deprecates these. They still work.")
    lines = ["| Project | Commit | Still used | Only possible |", "| --- | --- | --- | --- |"]
    lines += [f"| {r['project']} | `{r['commit'][:10]}` | {sum(len(thing['places']) for thing in gone(r)) or ''} "
              f"| {r['uses']['possible']['count'] or ''} |" for r in seen if r.get("uses")]
    blocks += ["## All projects", "\n".join(lines)]
    lines = ["## How this was made", "", *sides(data), f"- The projects were loaded once, in {data['loadedIn']['label']}. No test ran"]
    return "\n\n".join([*blocks, "\n".join(lines + changes(data))]) + "\n"


def title(data):
    return f"# {data['without']['label']} → {data['with']['label']}"


def headline(results, broken):
    compared = [r for r in results if "skipped" not in r]
    if not compared:
        return "**Nothing was compared.** The reasons are below."
    using = [r for r in compared if gone(r)]
    if not broken:
        nothing = "No new failure" if using else "Nothing new"
        return f"**{nothing}.** {plural(len(compared), 'project')} compared." + still_use(using, "")
    causes = sum(len(r["groups"]) for r in broken)
    return (f"**{plural(len(broken), 'project')} of {len(compared)} "
            f"{'has' if len(broken) == 1 else 'have'} new failures**, with {plural(causes, 'cause')}." + still_use(using, " also"))


def gone(result):
    return (result.get("uses") or {}).get("gone", [])


def still_use(using, also):
    if not using:
        return ""
    return (f" **{plural(len(using), 'project')}{also} {'uses' if len(using) == 1 else 'use'} code that the change removes or writes again**, "
            "where no test shows it.")


STILL_USED = ("The code of these projects, or of what they load, still uses something that the change removes or writes again. "
              "No failure above shows it. `Certain`: the code says what the receiver is, or nothing has the name any more. "
              "`Likely`: the names in the code say so.")


def uses_section(results, kind, title, text):
    """The uses, by repository: one that several projects load is told once."""
    found = {}
    for result in results:
        for thing in (result.get("uses") or {}).get(kind, []):
            for place in thing["places"]:
                own = place["repository"].lower() == result["web"].lower()
                things, projects = found.setdefault(place["repository"].lower(), ({}, []))
                if result["project"] not in projects:
                    projects.append(result["project"])
                _, places = things.setdefault(thing["change"], (thing, {}))
                places.setdefault((place["method"], place["line"], place["how"]), place)
                found[place["repository"].lower()] = things, projects
                place["own"] = own
    blocks = []
    for things, projects in found.values():
        first = next(iter(next(iter(things.values()))[1].values()))
        blocks.append(repository_title(first, projects))
        blocks += [thing_text(thing, list(places.values())) for thing, places in things.values()]
    return [title, text, *blocks] if blocks else []


def unread_section(results):
    """What the image could not read. A use in there is missed, so the page must say it."""
    lines = []
    for result in results:
        names = (result.get("uses") or {}).get("unread", [])
        if names:
            more = f" and {len(names) - SHOWN_PLACES} more" if len(names) > SHOWN_PLACES else ""
            lines.append(f"- {result['project']}: " + ", ".join(f"`{cell(name)}`" for name in names[:SHOWN_PLACES]) + more)
    return ["## Not read", "The code of these could not be read, so a use in it is missed.", "\n".join(lines)] if lines else []


def repository_title(place, projects):
    web = place["repository"]
    if place["own"]:
        return f"### [{projects[0]}]({web})"
    name = f"[{'/'.join(web.split('/')[-2:])}]({web})" if web else "A repository that is not known"
    more = f" and {len(projects) - SHOWN_TESTS} more" if len(projects) > SHOWN_TESTS else ""
    return f"### {name}, which {', '.join(projects[:SHOWN_TESTS])}{more} {'loads' if len(projects) == 1 else 'load'}"


def thing_text(thing, places):
    text = thing["change"]
    lines = [f"**{text[0].upper()}{text[1:]}.**" + (f" In its place: {thing['instead']}." if thing["instead"] else ""), ""]
    lines += [f"- {place_text(place)}" for place in places[:SHOWN_PLACES]]
    if len(places) > SHOWN_PLACES:
        lines.append(f"- and {len(places) - SHOWN_PLACES} more in `report.json`")
    return "\n".join(lines)


def place_text(place):
    where = f"`{cell(place['method'])}`"
    where = f"[{where}]({place['link']})" if place["link"] else f"{where} in `{cell(place['package'])}`"
    apart = "" if place["loaded"] else f". The load leaves its package `{cell(place['package'])}` out"
    certainty = "" if place["certainty"] == "deprecated" else f"{place['certainty'].capitalize()}: "
    return f"{certainty}{where} {place['how']}{apart}"


def project_section(result, data):
    blocks = [f"### [{result['project']}]({result['web']}/tree/{result['commit']})"]
    for group in result["groups"]:
        blocks.append(group_text(group, data))
    return blocks


def group_text(group, data):
    example = group["example"]
    lines = [f"**{sentence(group)}**", ""]
    lines.append(f"- {what(group)}")
    error = example["error"]
    text = " ".join(filter(None, [error.get("class"), (error.get("text") or "").split("\n")[0][:200]]))
    if text:
        lines.append(f"- Error: `{text.replace('`', chr(39))}`")
    frames = [frame["method"] for frame in error.get("stack") or []][:4]
    if frames and example["kind"] != "undeclared":
        lines.append(f"- Stack: {' ← '.join(f'`{f}`' for f in frames)}")
    lines.append(f"- Failed runs: {example['without']} without the change, {example['with']} with it")
    if group["confidence"] in ("guess", "unknown") and group["otherCauses"]:
        lines.append("- Other guesses: " + "; ".join(c["text"] for c in group["otherCauses"][:3]))
    if group.get("uses"):
        more = f" and {len(group['uses']) - SHOWN_PLACES} more" if len(group["uses"]) > SHOWN_PLACES else ""
        lines.append("- Used in: " + ", ".join(used_in(place) for place in group["uses"][:SHOWN_PLACES]) + more)
    if group["script"]:
        lines.append(f"- Script: [{group['script']}](scripts/{group['script']}){script_note(group)}")
    return "\n".join(lines)


def used_in(place):
    name = f"`{cell(place['method'])}`"
    return f"[{name}]({place['link']})" if place["link"] else name


def script_note(group):
    checked = group["scriptChecked"]
    if checked and checked["shows"]:
        return ", which fails in a stock image with the change and passes in one without it"
    if checked and not checked["loads"]:
        return ", which was **not** checked: the project does not load with it in a stock image"
    if checked and checked["without"] != 0:
        return ", which fails in a stock image without the change too"
    if checked:
        return ", which does **not** show it in a stock image"
    return ""


def sentence(group):
    text = group["cause"][0].upper() + group["cause"][1:]
    return {"confirmed": f"{text}. Confirmed: with that put back, the failure is gone.",
            "likely": f"Likely cause: {group['cause']}.",
            "guess": f"A guess: {group['cause']}.",
            "unknown": "The cause is not known."}[group["confidence"]]


USED = "The change was also loaded in an image that held the project already, and compared with a new image that has both."


def used_text(result):
    lines = [f"### {result['project']}"]
    for title, findings in (("Fails only in the used image", result["used"]["new"]), ("Fails only in a new image", result["used"]["hidden"])):
        if findings:
            lines += ["", f"{title}: {len(findings)}", ""]
            for finding in findings[:SHOWN_TESTS]:
                error = finding["error"]
                text = (error.get("text") or error["result"]).split("\n")[0][:200].replace("`", "'")
                lines.append(f"- `{cell(finding['name'])}`: `{text}` ({finding['without']} in the new image, {finding['with']} in the used one)")
            if len(findings) > SHOWN_TESTS:
                lines.append(f"- and {len(findings) - SHOWN_TESTS} more in `report.json`")
    return "\n".join(lines)


KINDS = {"load": "the project does not load ({result})", "run": "the image ends while the tests run ({result})",
         "background": "a background process stops with an error", "warning": "the load gives a new warning",
         "undeclared": "`{name}` is read and no longer defined, by {users}", "package": "no package matches `{name}`"}


def what(group):
    tests = group["tests"]
    others = [k for k in group["kinds"] if k != "test"]
    parts = []
    if tests:
        shown = ", ".join(f"`{t}`" for t in tests[:SHOWN_TESTS])
        more = f" and {len(tests) - SHOWN_TESTS} more" if len(tests) > SHOWN_TESTS else ""
        parts.append(f"{plural(len(tests), 'test')}: {shown}{more}")
    example = group["example"]
    for kind in others:
        if kind == "undeclared":
            parts += [KINDS[kind].format(name=u["name"], users=", ".join(f"`{m}`" for m in u["users"][:3])) for u in group["undeclared"]]
        else:
            parts.append(KINDS[kind].format(result=example["error"]["result"], name=example["name"]))
    return "; ".join(parts)


def repaired_line(result):
    names = [f["name"] for f in result["repaired"]]
    shown = ", ".join(f"`{n}`" for n in names[:SHOWN_TESTS])
    return f"- {result['project']}: {shown}" + (f" and {len(names) - SHOWN_TESTS} more" if len(names) > SHOWN_TESTS else "")


def unstable_table(results):
    rows = [(r["project"], f["name"], f["without"], f["with"]) for r in results for f in r["unstable"]]
    lines = ["| Project | What | Failed without | Failed with |", "| --- | --- | --- | --- |"]
    lines += [f"| {p} | `{cell(n)}` | {a} | {b} |" for p, n, a, b in rows[:SHOWN_UNSTABLE]]
    if len(rows) > SHOWN_UNSTABLE:
        lines.append(f"| … | {len(rows) - SHOWN_UNSTABLE} more in `report.json` | | |")
    return "\n".join(lines)


def cell(text):
    return text.replace("|", "\\|").replace("`", "'").replace("\n", " ")[:120]


def table(results, data):
    lines = ["| Project | Commit | Tests | New | Repaired | Bad on both sides | Put aside | Still used |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in results:
        if "skipped" in r:
            continue
        tests = r["counts"]["with"]["tests"] or r["counts"]["without"]["tests"]
        lines.append(f"| {r['project']} | `{r['commit'][:10]}` | {tests} | {len(r['new']) or ''} | {len(r['repaired']) or ''} "
                     f"| {len(r['old']) or ''} | {len(r['unstable']) or ''} "
                     f"| {sum(len(thing['places']) for thing in gone(r)) or ''} |")
    return "\n".join(lines)


def details(data):
    lines = ["## How this was made", "", *sides(data)]
    lines.append(f"- VM on both sides: {data['vm'] or 'unknown'}")
    lines.append(f"- Images ran in: {'a container without network' if data['sandbox'] == 'container' else 'no container'}")
    lines.append(f"- Every new failure was run {data['repeat']} times on each side")
    return "\n".join(lines + changes(data))


def sides(data):
    lines = []
    for side, name in (("without", "Without the change"), ("with", "With the change")):
        image = data[side]
        lines.append(f"- {name}: {image['label']}" + (f", commit `{image['commit']}`" if image["commit"] else ""))
    return lines


def changes(data):
    commits, lines = [data[s]["commit"] for s in ("without", "with")], []
    if all(commits) and commits[0] != commits[1]:
        lines.append(f"- The change: https://github.com/pharo-project/pharo/compare/{commits[0]}...{commits[1]}")
    names = data.get("removedPackages")
    if names:
        more = f" and {len(names) - SHOWN_PACKAGES} more in `report.json`" if len(names) > SHOWN_PACKAGES else ""
        lines.append(f"- The change removes {plural(len(names), 'package')}: {', '.join(f'`{cell(n)}`' for n in names[:SHOWN_PACKAGES])}{more}")
    return lines


def plural(count, noun):
    return f"{count} {noun}{'' if count == 1 else 's'}"
