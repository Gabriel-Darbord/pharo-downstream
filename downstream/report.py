"""The report: one Markdown page that a person reads in two minutes, and the same data as JSON."""

from .store import write_json

SHOWN_TESTS = 5
SHOWN_UNSTABLE = 10


def write_report(folder, comparison, results):
    """Write `report.md` and `report.json`. Answer the path of the page."""
    data = {**comparison.settings, "vm": next((r["vm"] for r in results if r.get("vm")), None), "projects": results}
    write_json(folder / "report.json", data)
    page = folder / "report.md"
    page.write_text(markdown(data), encoding="utf-8")
    return page


def markdown(data):
    results = data["projects"]
    broken = [r for r in results if r.get("new")]
    blocks = [title(data), headline(results, broken)]
    if broken:
        blocks.append("## Broken")
        for result in broken:
            blocks += project_section(result, data)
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
    blocks += ["## All projects", table(results, data)]
    blocks.append(details(data))
    return "\n\n".join(blocks) + "\n"


def title(data):
    return f"# {data['without']['label']} → {data['with']['label']}"


def headline(results, broken):
    compared = [r for r in results if "skipped" not in r]
    if not compared:
        return "**Nothing was compared.** The reasons are below."
    if not broken:
        return f"**Nothing new.** {plural(len(compared), 'project')} compared."
    causes = sum(len(r["groups"]) for r in broken)
    return (f"**{plural(len(broken), 'project')} of {len(compared)} "
            f"{'has' if len(broken) == 1 else 'have'} new failures**, with {plural(causes, 'cause')}.")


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
    if group["script"]:
        lines.append(f"- Script: [{group['script']}](scripts/{group['script']}){script_note(group)}")
    return "\n".join(lines)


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
    lines = ["| Project | Commit | Tests | New | Repaired | Bad on both sides | Put aside |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in results:
        if "skipped" in r:
            continue
        tests = r["counts"]["with"]["tests"] or r["counts"]["without"]["tests"]
        lines.append(f"| {r['project']} | `{r['commit'][:10]}` | {tests} | {len(r['new']) or ''} | {len(r['repaired']) or ''} "
                     f"| {len(r['old']) or ''} | {len(r['unstable']) or ''} |")
    return "\n".join(lines)


def details(data):
    lines = ["## How this was made", ""]
    for side, name in (("without", "Without the change"), ("with", "With the change")):
        image = data[side]
        lines.append(f"- {name}: {image['label']}" + (f", commit `{image['commit']}`" if image["commit"] else ""))
    lines.append(f"- VM on both sides: {data['vm'] or 'unknown'}")
    lines.append(f"- Images ran in: {'a container without network' if data['sandbox'] == 'container' else 'no container'}")
    lines.append(f"- Every new failure was run {data['repeat']} times on each side")
    commits = [data[s]["commit"] for s in ("without", "with")]
    if all(commits) and commits[0] != commits[1]:
        lines.append(f"- The change: https://github.com/pharo-project/pharo/compare/{commits[0]}...{commits[1]}")
    return "\n".join(lines)


def plural(count, noun):
    return f"{count} {noun}{'' if count == 1 else 's'}"
