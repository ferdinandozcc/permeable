"""The commands. Run `python -m permeable` to see them."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from . import brief, canvas, findings, model, page, walk

DOCS = model.ROOT / "docs"
README = model.ROOT / "README.md"


def _load(path: str | None) -> model.Model:
    """A map to walk. One bad answer stops nothing: it is left out and its question is open again.

    Only the map note itself can stop a walk, because the day and the company come from it.
    """
    m = model.load(Path(path) if path else model.MAP)
    if m.fatal:
        print("\n".join(m.fatal), file=sys.stderr)
        print("The map note cannot be read, so nothing can be walked.", file=sys.stderr)
        raise SystemExit(1)
    if m.problems:
        many = f"{len(m.problems)} problems" if len(m.problems) != 1 else "1 problem"
        print(f"{many} in the notes. What could not be read is left out, and its question is open again. "
              f"Written answers left out: {len(m.unread)}. Whole notes left out: {len(m.dropped)}.", file=sys.stderr)
        for line in _left_out(m)[:5]:
            print(f"  {line}", file=sys.stderr)
        print("Run `python -m permeable check` to read them all.", file=sys.stderr)
    return m


def _left_out(m: model.Model) -> list[str]:
    """Each whole note and each written answer the map left out, with the reason."""
    return ([f"{path}: left out whole, because {m.gone.get(name, 'it could not be read')}" for name, path in sorted(m.dropped.items())]
            + [f"{name}: {why}" for (name, _), why in sorted(m.unread.items())])


def _note(m: model.Model, name: str) -> str:
    """The note a person meant, whatever case they typed it in."""
    by_lower = {n.lower(): n for n in m.notes}
    if name.lower() not in by_lower:
        close = sorted(n for n in m.notes if name.lower() in n.lower())
        hint = f" Did you mean {', '.join(close[:4])}?" if close else ""
        raise SystemExit(f"No note is called {name}.{hint}")
    return by_lower[name.lower()]


def check(args: argparse.Namespace) -> int:
    m = model.load(Path(args.map) if args.map else model.MAP)
    for problem in m.problems:
        print(problem)
    kinds = ", ".join(f"{len(m.of(k))} {k}" for k in ("objective", "kpi", "calculation", "figure", "work", "data", "team", "link"))
    print(f"{len(m.notes)} notes ({kinds}). {len(m.problems)} problems.")
    return 1 if m.problems else 0


def walk_(args: argparse.Namespace) -> int:
    m = _load(args.map)
    names = [_note(m, args.number)] if args.number else m.kpis
    print("\n\n".join(walk.text(m, name) for name in names) or "This map has no number to walk back from yet.")
    return 0


def next_(args: argparse.Namespace) -> int:
    m = _load(args.map)
    for person, questions in walk.next_steps(m):
        print(f"{person.text}  ({len(questions)})")
        for question in questions:
            print(f"    {question.node}. {question.question}")
            if question.unread:
                print(f"        an answer was written and could not be read: {question.unread}")
    asked = {(q.node, key) for q in walk.opens(m) for key in q.keys}
    other = [f"{name}: {why}" for (name, key), why in sorted(m.unread.items()) if (name, key) not in asked]
    other = [f"{path}: left out whole, because {m.gone.get(name, 'it could not be read')}"
             for name, path in sorted(m.dropped.items())] + other
    if other:
        print(f"Written, left out, and not a question of the walk  ({len(other)})")
        for line in other:
            print(f"    {line}")
    return 0


def found(args: argparse.Namespace) -> int:
    m = _load(args.map)
    every = findings.every(m)
    for kind, (title, what) in findings.KINDS.items():
        mine = [f for f in every if f.kind == kind]
        print(f"{title}  ({len(mine)})\n  {what}")
        for finding in mine:
            print(f"    {finding.node}. {finding.text}" if kind == "open" else f"    {finding.text}")
        print()
    aside = m.set_aside()
    if aside:
        print(f"Closed as not applying  ({len(aside)})\n  Someone said the question does not apply. Nothing checks that.")
        for name, key in aside:
            print(f"    {name}. {key}" + ("" if m.confirmed(name) else "  (note not confirmed)"))
    return 0


def start(args: argparse.Namespace) -> int:
    m = _load(args.map)
    for item in findings.starts(m):
        print(f"{'map ready    ' if item.clear else 'map not ready'}  {item.work}  ({len(item.kpis)} of {len(m.kpis)} numbers rest on it)")
        for blocker in item.blockers:
            print(f"                 {blocker}")
    print("\nThis checks the map. It permits nothing. No map shows")
    for line in findings.NOT_CHECKED:
        print(f"    {line}")
    return 0


def brief_(args: argparse.Namespace) -> int:
    m = _load(args.map)
    print(brief.brief(m, _note(m, args.note)), end="")
    return 0


# ---- what the code builds and keeps in the repository ---------------------------------------------------------------

def summary(m: model.Model) -> str:
    """The table in the README. Every figure in it is counted here."""
    every = findings.every(m)
    count = {kind: sum(1 for f in every if f.kind == kind) for kind in findings.KINDS}
    lines = [f"A map of {len(m.notes)} notes about {m.about['company']}, a fictional company, as of {m.about['as_of']}.", "",
             "| What the walk found | How many |", "|---|---|"]
    lines += [f"| {findings.KINDS[kind][0]} | {count[kind]} |" for kind in findings.KINDS]
    firsts = [next((f.text for f in every if f.kind == kind), None) for kind in ("two_ways", "no_match", "bottleneck")]
    firsts = [text for text in firsts if text]
    if firsts:
        many = {1: "One", 2: "Two", 3: "Three"}[len(firsts)]
        lines += ["", f"{many} of them, in the words the code gives them.", "", *[f"- {text}" for text in firsts]]
    aside = m.set_aside()
    if aside:
        loose = len([name for name, _ in aside if not m.confirmed(name)])
        lines += ["", (f"{len(aside)} more question{'s were' if len(aside) != 1 else ' was'} closed as not applying, "
                       f"{loose} of them on a note no team has confirmed.")]
    clear, work = len([s for s in findings.starts(m) if s.clear]), len(m.of("work"))
    said = (f"For {clear} of the {work} pieces of work the map holds what a first conversation with the team needs. "
            f"For the other {work - clear} it does not, each with its reasons. This checks the map and permits nothing.")
    return "\n".join([*lines, "", said])


def built(m: model.Model) -> dict[Path, str]:
    """Every file the code writes, with what it should hold."""
    files = {DOCS / "index.html": page.render(m), DOCS / ".nojekyll": ""}
    for kpi in m.kpis:
        files[m.root / "Canvases" / f"{kpi}.canvas"] = canvas.text(m, kpi)
    readme = README.read_text(encoding="utf-8") if README.exists() else ""
    walks = [walk.text(m, kpi) for kpi in m.kpis] or ["This map has no number to walk back from yet."]
    shortest = min(walks, key=lambda text: len(text.splitlines()))
    blocks = {"found": summary(m), "walk": "```\n" + shortest + "\n```"}
    for name, text in blocks.items():
        pattern = re.compile(rf"(<!-- {name}:start -->\n)(?:.*?\n)?(<!-- {name}:end -->)", re.DOTALL)
        if readme and not pattern.search(readme):
            raise SystemExit(f"README.md has lost its <!-- {name}:start --> and <!-- {name}:end --> lines, "
                             "so the table built from the map has nowhere to go.")
        readme = pattern.sub(lambda found, text=text: found.group(1) + text + "\n" + found.group(2), readme)
    if readme:
        files[README] = readme
    return files


def build(args: argparse.Namespace) -> int:
    m = _load(None)
    if m.problems:                       # what this repository publishes is built from a map with nothing wrong in it
        print("The map in this repository has problems, so nothing is built from it.", file=sys.stderr)
        return 1
    if m.about.get("fictional") is not True:       # what this repository publishes is an invented company and says so
        print("The map in this repository does not say the company is fictional, so nothing is built from it.", file=sys.stderr)
        return 1
    stale = []
    for path, text in built(m).items():
        have = path.read_text(encoding="utf-8") if path.exists() else None
        if have != text:
            stale.append(path.relative_to(model.ROOT).as_posix())
            if not args.check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
    extra = [p for p in (m.root / "Canvases").glob("*.canvas") if p.stem not in m.kpis]
    for path in extra:
        stale.append(path.relative_to(model.ROOT).as_posix())
        if not args.check:
            path.unlink()
    if args.check and stale:
        print("Not what the code builds today: " + ", ".join(stale) + ". Run `python -m permeable build`.")
        return 1
    gone = [p.relative_to(model.ROOT).as_posix() for p in extra]
    made = [s for s in stale if s not in gone]
    print("Up to date." if not stale else " ".join(
        ([f"Built {', '.join(made)}."] if made else []) +
        ([f"Removed {', '.join(gone)}, no number in the map has that name. The Canvases folder belongs to the build."] if gone else [])))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="permeable", description="Start at a number and walk back to the data, the work "
                                     "and the team behind it.")
    parser.add_argument("--map", help="the folder of notes to read (the map in this repository if not given)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="read every note and say what is wrong with it").set_defaults(run=check)
    one = sub.add_parser("walk", help="walk back from one number, or from every number")
    one.add_argument("number", nargs="?")
    one.set_defaults(run=walk_)
    sub.add_parser("next", help="the questions nobody has answered, under the person who can answer them").set_defaults(run=next_)
    sub.add_parser("found", help="everything the walk found, by kind").set_defaults(run=found)
    sub.add_parser("start", help="where the map shows nothing in the way of building, and where it does").set_defaults(run=start)
    two = sub.add_parser("brief", help="what to read before talking to the team behind one note")
    two.add_argument("note")
    two.set_defaults(run=brief_)
    three = sub.add_parser("build", help="write the page, the canvases and the tables in the README")
    three.add_argument("--check", action="store_true", help="change nothing, and fail if a built file is out of date")
    three.set_defaults(run=build)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
