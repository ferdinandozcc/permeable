"""The commands. Run `python -m permeable` to see them."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from . import brief, canvas, demo, drafts, find, findings, model, owners, page, real, schema, session, walk, write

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
    for kind, (title, what) in findings.kinds(m).items():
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
        print(f"{'a team to talk to ' if item.clear else 'nobody to talk to '}  {item.work}  ({len(item.kpis)} of {len(m.kpis)} numbers rest on it)")
        for title, lines in (("", item.stops), ("for the agenda", item.agenda), ("before anyone builds", item.before)):
            if title and lines:
                print(f"      {title}")
            for line in lines:
                print(f"          {line}")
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
    shown = findings.kinds(m)
    count = {kind: sum(1 for f in every if f.kind == kind) for kind in shown}
    lines = [f"A map of {len(m.notes)} notes about {m.about['company']}, a fictional company, as of {m.about['as_of']}.", "",
             "| What the walk found | How many |", "|---|---|"]
    lines += [f"| {shown[kind][0]} | {count[kind]} |" for kind in shown]
    firsts = [next((f.text for f in every if f.kind == kind), None) for kind in ("two_ways", "no_match", "bottleneck")]
    firsts = [text for text in [findings.decided(m), *firsts] if text]
    if firsts:
        many = dict(enumerate(("One", "Two", "Three", "Four"), 1)).get(len(firsts), str(len(firsts)))
        lines += ["", f"{many} of them, in the words the code gives them.", "", *[f"- {text}" for text in firsts]]
    aside = m.set_aside()
    if aside:
        loose = len([name for name, _ in aside if not m.confirmed(name)])
        lines += ["", (f"{len(aside)} more question{'s were' if len(aside) != 1 else ' was'} closed as not applying, "
                       f"{loose} of them on a note no team has confirmed.")]
    checks, work = findings.starts(m), len(m.of("work"))
    clear, bare = [s for s in checks if s.clear], [s for s in checks if s.clear and not s.agenda and not s.before]
    said = (f"For {len(clear)} of the {work} pieces of work the map names a team and a way to reach it, and a first conversation "
            f"needs no more than that. For {len(bare)} of those {len(clear)} it shows nothing to settle and nothing in the way of building.")
    if work - len(clear):
        said += f" For the other {work - len(clear)}, nobody can be reached yet."
    said += " This checks the map and permits nothing."
    return "\n".join([*lines, "", said])


def examples() -> dict[str, model.Model]:
    """Every other example this repository publishes: a folder under examples/ that holds a map. The first one is map/."""
    home = model.ROOT / "examples"
    folders = sorted(p for p in home.iterdir() if (p / "About this map.md").is_file()) if home.is_dir() else []
    return {folder.name: model.load(folder) for folder in folders}


def _offer(first: model.Model, others: dict[str, model.Model], here: str) -> list[dict]:
    """What each example's page shows of the others: the company, a few words on it, and where its page is from here."""
    if not others:
        return []
    up = "../" if here else ""
    listed = [{"company": first.about["company"], "short": first.about.get("short", ""), "href": up or "./", "here": not here}]
    listed += [{"company": m.about["company"], "short": m.about.get("short", ""), "href": f"{up}{slug}/", "here": slug == here}
               for slug, m in others.items()]
    return listed


def built(m: model.Model) -> dict[Path, str]:
    """Every file the code writes, with what it should hold."""
    others = examples() if m.root == model.MAP else {}
    files = {DOCS / "index.html": page.render(m, demo.build(m), _offer(m, others, "")), DOCS / ".nojekyll": ""}
    for kpi in m.kpis:
        files[m.root / "Canvases" / f"{kpi}.canvas"] = canvas.text(m, kpi)
    readme = README.read_text(encoding="utf-8") if README.exists() else ""
    walks = [walk.text(m, kpi) for kpi in m.kpis] or ["This map has no number to walk back from yet."]
    shortest = min(walks, key=lambda text: len(text.splitlines()))
    blocks = {"found": summary(m), "walk": "```\n" + shortest + "\n```"}
    if m.root == model.MAP:              # what the repository says about sessions with real people, and the page to hold one with
        blocks["sessions"] = real.section(real.read(model.ROOT / "sessions.json"))
        files[model.ROOT / "FIRST_SESSION.md"] = real.guide()
    for slug, other in others.items():
        files[DOCS / slug / "index.html"] = page.render(other, demo.other(other), _offer(m, others, slug), at=slug)
        for kpi in other.kpis:
            files[other.root / "Canvases" / f"{kpi}.canvas"] = canvas.text(other, kpi)
        blocks[f"found-{slug}"] = summary(other)
        papers = model.ROOT / "examples" / f"{slug}-documents"
        if (other.root / "Drafts").is_dir() and papers.is_dir():
            blocks[f"drafts-{slug}"] = "```\n" + drafts.text(other, drafts.every(other, papers)) + "\n```"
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
    others = examples()
    for slug, other in others.items():             # the same two conditions hold for every other example
        if other.problems or other.fatal:
            print(f"The map in examples/{slug} has problems, so nothing is built.", file=sys.stderr)
            return 1
        if other.about.get("fictional") is not True:
            print(f"The map in examples/{slug} does not say the company is fictional, so nothing is built.", file=sys.stderr)
            return 1
    stale = []
    for path, text in built(m).items():
        have = path.read_text(encoding="utf-8") if path.exists() else None
        if have != text:
            stale.append(path.relative_to(model.ROOT).as_posix())
            if not args.check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
    extra = [p for each in (m, *others.values()) for p in (each.root / "Canvases").glob("*.canvas") if p.stem not in each.kpis]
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


# ---- a map of your own ----------------------------------------------------------------------------------------------

def new(args: argparse.Namespace) -> int:
    """An empty map: the folders, the templates, the map note and a note for each number named."""
    root = Path(args.folder)
    inside = model.ROOT in root.resolve().parents or root.resolve() == model.ROOT
    if inside and not args.fictional:
        print("That folder is inside the permeable repository, which is public. A map of a real company is kept "
              "somewhere else. For an invented company, say --fictional.", file=sys.stderr)
        return 1
    if root.exists() and any(root.iterdir()):
        print(f"{root} is not empty, so nothing was written.", file=sys.stderr)
        return 1
    if model._check_value("date", args.as_of):
        print("--as-of is the day the map describes, written as 2026-09-30, and it has to be a day that exists.", file=sys.stderr)
        return 1
    bad = next((f"{name}: {write.allowed(name)}" for name in args.number if write.allowed(name)), None)
    if bad or len({n.lower() for n in args.number}) != len(args.number):
        print(bad or "A number is named twice.", file=sys.stderr)
        return 1
    for folder in (*schema.FOLDERS.values(), "Templates"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    for template in sorted((model.MAP / "Templates").glob("*.md")):
        (root / "Templates" / template.name).write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
    about = root / "About this map.md"
    about.write_text("---\ntype: map\n---\n" + f"A map of {args.company}, started on {args.as_of}.\n", encoding="utf-8")
    write.set_keys(about, {"company": args.company, "fictional": bool(args.fictional), "as_of": args.as_of,
                           "stale_after_days": 45, **({"purpose": args.purpose} if args.purpose else {})})
    for name in args.number:
        write.stub(root, "kpi", name, args.as_of, write.STARTED)
    # What a team said in a session is kept out of any repository the folder ends up in, unless someone decides otherwise.
    (root / ".gitignore").write_text("Sessions/\nDrafts/\n", encoding="utf-8")
    print(f"A map of {args.company} in {root}, with {len(args.number)} number{'' if len(args.number) == 1 else 's'} and nothing answered yet.\n"
          f"Next: python -m permeable --map {root} session --on {args.as_of}")
    return 0


def find_(args: argparse.Namespace) -> int:
    folder = Path(args.documents)
    if not folder.is_dir():
        print(f"{folder} is not a folder.", file=sys.stderr)
        return 2
    m = _load(args.map)
    print(find.text(m, find.find(m, folder)))
    return 0


def drafts_(args: argparse.Namespace) -> int:
    folder = Path(args.documents)
    if not folder.is_dir():
        print(f"{folder} is not a folder.", file=sys.stderr)
        return 2
    m = _load(args.map)
    print(drafts.text(m, drafts.every(m, folder)))
    return 0


def draft_(args: argparse.Namespace) -> int:
    """Write one draft out by hand. It is checked like any other, and it can be refused."""
    if not args.map:
        print("A draft is written for a map of your own. Say which with --map.", file=sys.stderr)
        return 2
    m = _load(args.map)
    try:
        kind = m.kind(_note(m, args.note))
        known = args.key in schema.LINKS.get(kind, {}) or args.key in schema.FIELDS.get(kind, {})
        shape = drafts.shape(kind, args.key) if known else "text"
        value: object = args.value
        if shape == "number":
            value = float(args.value) if "." in args.value else int(args.value)
        elif shape in ("list", "links"):
            value = [part.strip() for part in args.value.split(",") if part.strip()]
        made = drafts.make(m, Path(args.documents), _note(m, args.note), args.key, value, args.document, args.quote)
    except ValueError as why:
        print(f"No draft was written. {str(why)[:1].upper() + str(why)[1:]}.", file=sys.stderr)
        return 1
    path = m.root / "Drafts" / f"{made['draft_id']}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(drafts.text_of(made), encoding="utf-8")
    print(f"Written to {path}. `drafts` says whether code has anything against it. Nothing in the map changed.")
    return 0


def counts(args: argparse.Namespace) -> int:
    if not args.map:
        print("`counts` is for a map of your own. Say which with --map.", file=sys.stderr)
        return 2
    root = Path(args.map)
    lines = real.counts(root)
    if not lines:
        print(f"No session is on record under {root / 'Sessions'}.", file=sys.stderr)
        return 1
    for line in lines:
        print(json.dumps(line, sort_keys=True))
    return 0


def owners_(args: argparse.Namespace) -> int:
    root = Path(args.map) if args.map else model.MAP
    try:
        sys.stdout.write(owners.text(owners.export(model.load(root), root.resolve().name)))
    except owners.Refused as problem:
        print(f"Nothing exported. {problem}.", file=sys.stderr)
        return 1
    return 0


def _ask(prompt: str) -> str:
    try:
        return input(prompt)
    except EOFError:
        return session.STOP


def session_(args: argparse.Namespace) -> int:
    if not args.map:
        print("A session is held on a map of your own. Say which with --map.", file=sys.stderr)
        return 1
    if sys.stdin is None or not sys.stdin.isatty():
        print("A session is held by a person at a terminal, with the team in the room. Nothing was written.", file=sys.stderr)
        return 1
    try:
        session.run(Path(args.map), args.team, args.on, _ask, print, Path(args.documents) if args.documents else None)
    except session.Stop as why:
        print(why, file=sys.stderr)
        return 1
    return 0


def sheet(args: argparse.Namespace) -> int:
    m = _load(args.map)
    try:
        print(session.sheet(m, args.team, _note(m, args.number) if args.number else None), end="")
    except session.Stop as why:
        print(why, file=sys.stderr)
        return 1
    return 0


def page_(args: argparse.Namespace) -> int:
    """The page and the canvases of a map of your own. The example's are built by `build`."""
    if not args.map:
        print("`page` is for a map of your own. Say which with --map. The example's page is built by `build`.", file=sys.stderr)
        return 1
    m = _load(args.map)
    out = Path(args.out) if args.out else m.root.resolve().parent / (m.root.resolve().name + ".html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page.render(m), encoding="utf-8")
    for kpi in m.kpis:
        path = m.root / "Canvases" / f"{kpi}.canvas"
        path.parent.mkdir(exist_ok=True)
        path.write_text(canvas.text(m, kpi), encoding="utf-8")
    print(f"Wrote {out} and {len(m.kpis)} canvases in {m.root / 'Canvases'}.")
    old = sorted(p.name for p in (m.root / "Canvases").glob("*.canvas") if p.stem not in m.kpis)
    if old:
        print(f"Left as they were, since no number is named after them now: {', '.join(old)}. Delete them if they are not yours.")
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
    four = sub.add_parser("new", help="start an empty map of your own in a new folder")
    four.add_argument("folder")
    four.add_argument("--company", required=True)
    four.add_argument("--as-of", required=True, help="the day the map describes, written as 2026-09-30")
    four.add_argument("--purpose", help="one sentence on what the map is for")
    four.add_argument("--number", action="append", default=[], help="a number you report, once for each")
    four.add_argument("--fictional", action="store_true", help="the company is invented")
    four.set_defaults(run=new)
    five = sub.add_parser("session", help="ask a team its open questions, write what it says and take its confirmation")
    five.add_argument("--team", help="the team in the room (every open question if not given, and nothing is confirmed)")
    five.add_argument("--on", help="the day of the session, written as 2026-09-30 (the day the map describes if not given)")
    five.add_argument("--documents", help="the folder the drafts under Drafts/ were made from. With it, the drafts code has "
                                          "nothing against are shown first, one at a time")
    five.set_defaults(run=session_)
    six = sub.add_parser("sheet", help="what to ask one team and what to read back to it, to take into the room")
    six.add_argument("--team", required=True)
    six.add_argument("--number", help="only what is on this number's walk")
    six.set_defaults(run=sheet)
    look = sub.add_parser("find", help="sentences in a folder of documents that may answer an open question. It proposes nothing")
    look.add_argument("--in", dest="documents", required=True, help="the folder of documents, kept outside the map")
    look.set_defaults(run=find_)
    made = sub.add_parser("drafts", help="every draft under Drafts/ of a map, and what code has against each. It writes nothing")
    made.add_argument("--in", dest="documents", required=True, help="the folder of documents the drafts were made from")
    made.set_defaults(run=drafts_)
    hand = sub.add_parser("draft", help="write one draft out by hand, from a sentence of a document")
    hand.add_argument("--in", dest="documents", required=True, help="the folder of documents, kept outside the map")
    hand.add_argument("--note", required=True)
    hand.add_argument("--key", required=True, help="the property the draft answers, like written_in")
    hand.add_argument("--value", required=True, help="the answer. Several names or words go with commas between them")
    hand.add_argument("--document", required=True, help="the file in that folder the sentence is in")
    hand.add_argument("--quote", required=True, help="the whole sentence, exactly as the document has it")
    hand.set_defaults(run=draft_)
    sub.add_parser("owners", help="who owns and who decides, as one document another program can read. It writes nothing").set_defaults(run=owners_)
    sub.add_parser("counts", help="the day and the counts of each session on record, and nothing else from the map").set_defaults(run=counts)
    seven = sub.add_parser("page", help="write the page and the canvases of a map of your own")
    seven.add_argument("--out", help="where to write the page (next to the map folder if not given)")
    seven.set_defaults(run=page_)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
