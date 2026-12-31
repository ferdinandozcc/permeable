"""What the example's page shows that a map standing still cannot: a sheet, a session, a team's word and a bad answer.

Everything here runs on a copy of the map that is thrown away. Nothing is written into the map itself. The session is
typed by a script and every line it typed is marked. The script stops at the read back, because a confirmation is a
team's to give and no script stands in for a team.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from . import findings, model, schema, session, walk
from .model import Model

# What the first screen of the example says about itself, before anything else on the page.
LIMITS = ("What this demo has not done. It shows one invented company on one day. No person has held a session with a "
          "real team, so the session further down was typed by a script and stops before any confirmation.")

# What the first screen of any other example says about itself. It gets no scripted session, so the page says why.
OTHER = ("What this example has not done. It shows one invented company on one day, written as one person would leave a map "
         "after asking {asked}. {confirmed} "
         "No person has held a session with a real team. The first example shows a session a script typed.")
WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")

# The script for the example. These lines are about Ombrel, the fictional company in `map/`, and about nothing else.
# A note or a team the map no longer has is skipped, so a change to the map never breaks the build.
TEAM = "Sales"
TYPED = (("Enterprise renewals", "What is the situation there today?", ("orange", "amber")),
         ("Enterprise renewals", "In one sentence, why", ("Two large renewals slipped by a quarter.",)),
         ("Sales", "Which AI tools may this team use?", ("chat assistant",)))
# One line of one note changed the way a person in a hurry would type it. `{old}` is what the note held.
MISTAKES = (("On-site repairs", "rag", "orange", "A state that is not one of the three words."),
            ("Expansion MRR", "value", "about {old}", "A number with a word in front of it."),
            ("Churned MRR in the ledger", "kept_in", '"[[Billing leger]]"', "The name of a note with one letter missing."))
STANDINGS = (("proposed", "Written down, and no team has confirmed it",
              "Drawn as a ring. It makes no possible bottleneck and it does not count as in good order."),
             ("confirmed", "Confirmed by its team",
              "Drawn as a dot. The walk takes the state as the team's word."),
             ("disputed", "Disputed by its team",
              "The team's own words go wherever the note goes. A red it disputes stays a possible bottleneck."))


SKIP = ("Sessions", "Canvases", ".obsidian")        # what a copy leaves behind: old records, built canvases, a vault's settings


def _copy(m: Model, folder: str) -> Path:
    """A copy of the map's notes in a folder the caller removes afterwards."""
    root = Path(folder) / "map"
    for path in sorted(m.root.rglob("*.md")):
        inside = path.relative_to(m.root)
        if inside.parts[0] not in SKIP:
            (root / inside).parent.mkdir(parents=True, exist_ok=True)
            (root / inside).write_bytes(path.read_bytes())
    return root


def sheet(m: Model, team: str) -> dict:
    """The sheet for one team, as `sheet --team` prints it."""
    return {"team": team, "text": session.sheet(m, team)}


def replay(m: Model, team: str, typed: tuple = TYPED) -> dict:
    """A session with one team on a copy of the map, typed by a script. Each line says whether the script typed in it."""
    left = {(node, part): list(answers) for node, part, answers in typed if node in m.notes}
    lines: list[dict] = []
    at = [""]                                                   # the question on the screen when the script is asked

    def say(text: str) -> None:
        if text.lstrip("\n").split("  (")[0] in m.notes:        # a block that opens with the name of a note
            at[0] = text
        elif text.strip():
            at[0] += "\n" + text
        lines.extend({"t": line} for line in text.split("\n"))

    def ask(prompt: str) -> str:
        if "Confirmed by" in prompt:
            answer = session.STOP                               # the script never types a role, so nothing is confirmed
        elif "once more" in prompt:
            answer = session.NO
        else:
            node = at[0].lstrip("\n").split("  (")[0]
            answer = next((queue.pop(0) for (name, part), queue in left.items()
                           if name == node and queue and (part in at[0] or part in prompt)), "")
        if prompt.startswith("\n"):
            lines.append({"t": ""})
        lines.append({"t": prompt.lstrip("\n"), "typed": answer})
        return answer

    with tempfile.TemporaryDirectory() as folder:
        root = _copy(m, folder)
        rec = session.run(root, team, None, ask, say)
        kept = (root / rec.path).read_text(encoding="utf-8")
        after = findings.counts(model.load(root))
    while lines and not lines[0]["t"]:
        lines.pop(0)
    before = findings.counts(m)
    moved = [{"title": findings.KINDS[kind][0], "before": before[kind], "after": after[kind]}
             for kind in findings.KINDS if before[kind] != after[kind]]
    return {"team": team, "lines": lines, "record": kept, "path": rec.path, "moved": moved,
            "answered": len(rec.answered), "left": len(rec.left)}


def standings(m: Model) -> list[dict]:
    """One note of the map for each way a note can stand with its team, the one most numbers rest on."""
    on, found = walk.rests(m), []
    listed = {f.node: f.text for f in findings.bottlenecks(m) + findings.proposed_states(m)}
    for key, title, what in STANDINGS:
        fits = [name for name in m.of("work") + m.of("data") if m.get(name, "rag")
                and (m.standing(name) == key if key != "proposed" else m.standing(name) in ("unconfirmed", "asked", "changed"))]
        if not fits:
            continue
        name = min(fits, key=lambda n: (-len(on[n]), n))
        found.append({"key": key, "title": title, "what": what, "note": name, "word": schema.WORDS[m.kind(name)],
                      "rag": m.get(name, "rag"), "ring": m.proposed(name), "said": m.said(name), "found": listed.get(name, "")})
    return found


def mistakes(m: Model, edits: tuple = MISTAKES) -> dict | None:
    """The same map with a few lines typed badly, and what the walk says about each. The map itself is not touched."""
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        root = _copy(m, folder)
        for name, key, typed, how in edits:
            if name not in m.notes:
                continue
            path = root / m.notes[name].path
            text = path.read_text(encoding="utf-8").split("\n")
            index = next((i for i, line in enumerate(text) if line.startswith(f"{key}: ")), None)
            if index is None:
                continue
            was = text[index]
            text[index] = f"{key}: " + typed.replace("{old}", was[len(key) + 2:])
            path.write_text("\n".join(text), encoding="utf-8")
            rows.append({"note": name, "path": m.notes[name].path, "was": was, "typed": text[index], "how": how})
        if not rows:
            return None
        broken = model.load(root)
        found, before = findings.every(broken), set(findings.every(m))
    for row in rows:
        mine = [f for f in found if f.node == row["note"]]
        row["says"] = next((f.text for f in mine if f.kind == "unread"), "")
        row["asks"] = next((f.text for f in mine if f.kind == "open" and "could not be read" in f.text), "")
    had, has = findings.counts(m), findings.counts(broken)
    moved = [{"title": findings.KINDS[kind][0], "before": had[kind], "after": has[kind]}
             for kind in findings.KINDS if had[kind] != has[kind]]
    knock = [f.text for f in found if f not in before and f.kind == "no_match"]
    return {"rows": rows, "moved": moved, "knock": knock, "notes": len(broken.notes), "dropped": len(broken.dropped)}


def build(m: Model) -> dict:
    """Everything the example's page adds to the page of any other map."""
    out: dict = {"limits": LIMITS, "stand": standings(m), "broken": mistakes(m)}
    if TEAM in m.of("team"):
        out["sheet"] = sheet(m, TEAM)
        out["session"] = replay(m, TEAM)
    return out


def _count(n: int, thing: str) -> str:
    return f"{WORDS[n] if n < len(WORDS) else n} {thing}{'' if n == 1 else 's'}"


def other(m: Model) -> dict:
    """What the page of any other example adds: what it has not done, and nothing typed by a script. How many notes a
    team has confirmed, and how many teams, is counted from the map, so the sentence cannot say more than the notes do."""
    notes = [name for name in sorted(m.notes) if m.confirmed(name)]
    teams = len({m.get(name, "confirmed_by") for name in notes})
    if not notes:
        said = {"asked": "nobody", "confirmed": "No team has confirmed anything in it, and no state here is a team's own word."}
    else:
        who = _count(teams, "invented team")
        said = {"asked": _count(teams, "team"),
                "confirmed": f"{who[0].upper()}{who[1:]} {'has' if teams == 1 else 'have'} confirmed {_count(len(notes), 'note')}, "
                             "and every other state here is a proposal."}
    return {"limits": OTHER.format(**said), "stand": [], "broken": None}
