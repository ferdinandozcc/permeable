"""A session with a real team leaves this repository nothing but counts.

The map of a real company is kept in a folder outside this repository, and so is the record each session keeps there.
`counts` reads those records and prints, for each session, its day and how many questions were answered, left open,
confirmed and so on. A line is a day and whole numbers. The person who held the session pastes the lines into
sessions.json, and the section of the README is built from that file. A line that holds anything else stops the build.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import schema
from .model import day

TITLES = {"Answered": "answered", "Answered in part": "answered_in_part", "Left open": "left_open",
          "Closed as not applying": "closed", "Notes added": "notes_added", "Confirmed": "confirmed", "Disputed": "disputed",
          "Read back and left": "read_back_and_left", "Not reached in the read back": "not_reached",
          "Drafts shown": "drafts_shown", "Drafts accepted": "drafts_accepted", "Drafts refused by code": "drafts_refused",
          "Drafts taken back": "drafts_taken_back"}
KEYS = tuple(TITLES.values())
EMPTY = ("No session has been held with a real person yet. This section stays empty until one has been. When it has, it "
         "will show the day and counts and nothing else, because the map of a real company and the record of a session "
         "are kept outside this repository.")


def tally(text: str) -> dict | None:
    """The day and the counts of one session, from the record the session wrote. Nothing else is taken from it."""
    head = re.match(r"# Session with .* on (\d{4}-\d{2}-\d{2})\n", text)
    if not head:
        return None
    out: dict = {"on": head.group(1), **dict.fromkeys(KEYS, 0)}
    for title, count in re.findall(r"^## (.+?) \((\d+)\)$", text, re.MULTILINE):
        if title in TITLES:
            out[TITLES[title]] = int(count)
    return out


def counts(root: Path) -> list[dict]:
    """One line for each record under Sessions/ of a map, oldest first."""
    found = [tally(path.read_text(encoding="utf-8")) for path in sorted((root / "Sessions").glob("*.md"))]
    return sorted((line for line in found if line), key=lambda line: line["on"])


def asked(line: dict) -> int:
    return line["answered"] + line["answered_in_part"] + line["left_open"] + line["closed"]


def problems(lines: object) -> list[str]:
    """Why sessions.json cannot be published. A line may hold a day and whole numbers under the known names, and nothing else."""
    if not isinstance(lines, list):
        return ["sessions.json must be a list of lines"]
    out = []
    for index, line in enumerate(lines, 1):
        if not isinstance(line, dict) or set(line) != {"on", *KEYS}:
            out.append(f"line {index} must hold exactly these and nothing else: on, {', '.join(KEYS)}")
            continue
        try:
            day(str(line["on"]))
            fine = isinstance(line["on"], str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", line["on"]) is not None
        except ValueError:
            fine = False
        if not fine:
            out.append(f"line {index}: on must be a day written as 2027-01-12")
        out += [f"line {index}: {key} must be a whole number, zero or more" for key in KEYS
                if isinstance(line[key], bool) or not isinstance(line[key], int) or line[key] < 0]
    return out


def read(path: Path) -> list[dict]:
    lines = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
    wrong = problems(lines)
    if wrong:
        raise SystemExit("sessions.json cannot be published.\n" + "\n".join(wrong))
    return sorted(lines, key=lambda line: line["on"])


def section(lines: list[dict]) -> str:
    """The README's section on sessions with real people. Empty, and saying so, until a line exists."""
    if not lines:
        return EMPTY
    rows = ["| Day | Questions asked | Answered | Left open | Notes confirmed | Notes disputed |", "|---|---|---|---|---|---|"]
    rows += [f"| {x['on']} | {asked(x)} | {x['answered'] + x['answered_in_part']} | {x['left_open']} | {x['confirmed']} | {x['disputed']} |"
             for x in lines]
    return "\n".join(rows) + ("\n\nCounts only. `python -m permeable counts` printed them from the records of the sessions, and the "
                              "person who held the sessions pasted them here. No name, company or figure from that map is in this "
                              "repository.")


LAYERS = (("kpi", "The number"), ("calculation", "How it is counted"), ("figure", "Each figure that goes in"),
          ("data", "Where each figure is kept"), ("work", "The work that moves a figure"), ("team", "The team that does the work"))


def guide() -> str:
    """FIRST_SESSION.md. The questions come from the schema, so the page cannot drift from what the session asks."""
    out = ["# A first session with one real person, on one number", "",
           "Built by `python -m permeable build`. Do not edit by hand. The questions below are read from the code that asks them.", "",
           ("No session has been held with a real team as this is written. This page is how to hold the first one. "
            "Nobody has timed one, so the time given is a guess."), "",
           "## What to bring", "",
           "- One number the person answers for or works on, with the value last reported and where it was reported.",
           "- A laptop with this repository and a terminal. The session runs at a terminal and nowhere else.",
           "- A folder outside this repository for the map. A real company's map never goes in a public repository, and `new` refuses to start one here.",
           "- The person's agreement on what leaves the room. Only counts do. See the last part of this page.", "",
           "## How long", "",
           "Plan 45 minutes for one number. Stop when the time is up. A question nobody could answer is a result and not a failure.", "",
           "## Before the person arrives", "",
           "```", 'python -m permeable new ../first-map --company "The company" --as-of 2027-01-12 --number "The number"', "```", "",
           "Use the real day. `new` leaves one empty note for the number and nothing else.", "",
           "## If they share documents beforehand", "",
           "Put them in a folder outside the map, each with a line `Date: 2027-01-05` at its top. Once the map has a few notes, this shows the sentences that name a note and its open question together. It proposes no answer and writes nothing.", "",
           "```", "python -m permeable --map ../first-map find --in ../their-documents", "```", "",
           "## In the room", "",
           "1. Ask and type. With no team named, the session asks every open question and confirms nothing. Type what the person says, in their words. Press Enter on a question they cannot answer, and it stays open.", "",
           "   ```", "   python -m permeable --map ../first-map session --on 2027-01-12", "   ```", "",
           "2. Read back. Run it again with the person's team named. The session reads each note of that team back, and the person confirms it with their role or disputes it in their own words. You never type a confirmation for them.", "",
           "   ```", '   python -m permeable --map ../first-map session --team "Their team" --on 2027-01-12', "   ```", "",
           "3. Show them the walk and the questions left open, each under the role that can answer it.", "",
           "   ```", "   python -m permeable --map ../first-map walk", "   python -m permeable --map ../first-map next", "   ```", "",
           "## The questions, in order", "",
           "The session asks what is nearest the number first. These are all of them, by layer."]
    for kind, title in LAYERS:
        need = [schema.NEEDS[key] for key in schema.REQUIRED.get(kind, ())]
        asks = [ask.question for ask in schema.ASKS[kind]]
        out += ["", f"**{title}**", "", *[f"- {question}" for question in [*need, *asks]]]
    out += ["", "A piece of work, a data source and a team also carry a state, which is green, amber or red, with one sentence on why.", "",
            "## What gets written down", "",
            "- In the map folder, one note for each thing named, with the answers as typed.",
            "- In `Sessions/` of that folder, a record of the session with what was answered, left open, confirmed and disputed. It holds the person's words, so it stays in that folder.",
            "- Nothing in this repository.", "",
            "## What leaves the room", "",
            "Counts and a day. This prints one line for each session, with no name, no company and no figure from the map.", "",
            "```", "python -m permeable --map ../first-map counts", "```", "",
            "Paste the line into `sessions.json` in this repository, inside the square brackets. The section \"First real session\" of the README is built from that file, and the build refuses a line that holds anything but a day and whole numbers.", "",
            "## What can stop a first session, as the code stands", "",
            "- **There is no sheet to print beforehand.** `sheet` needs a team that is already in the map, and a new map has none. This page is the sheet for a first session.",
            "- **A new map opens with a warning.** `new` leaves the number without its unit, its target and its direction, so every command says 3 things in the notes could not be read until those three are answered. They are the first questions the session asks.",
            "- **There is no way back.** An answer is written when Enter is pressed. To change one, open the note in an editor after the session.",
            "- **One person types.** The session is a loop of questions at a terminal, and a room can tire of it. Keep to one number.",
            "- **The read back needs the team to exist.** The team is added during the first run, when the person names who does the work. Until then the second command has nobody to read back to.",
            "- **Nothing reads a filled sheet.** Notes taken on paper are typed in by hand afterwards."]
    return "\n".join(out) + "\n"
