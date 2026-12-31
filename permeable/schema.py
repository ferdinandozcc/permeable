"""What a map may hold: the kinds of note, what each may point at, and the questions each has to answer.

Nothing here is about one company. Change this file to change what the walk asks.
"""
from __future__ import annotations

from dataclasses import dataclass

# The walk, in the order a person would ask it. `step` on a question below points at one of these.
QUESTIONS = {
    1: "Where does this value come from?",
    2: "How is it calculated?",
    3: "Where do the figures in that calculation come from?",
    4: "Where does the data live?",
    5: "What work makes the figure bigger or smaller?",
    6: "How is that work measured?",
    7: "Who does it?",
    8: "What is the situation there today?",
}

# The layers of the picture, from the number at the surface down to the people.
BANDS = ["The number", "How it is counted", "What goes in", "What moves it", "How that is measured",
         "Where the data lives", "Who does the work"]

WORDS = {"objective": "Objective", "kpi": "Number", "calculation": "Calculation", "figure": "Figure", "work": "Work",
         "data": "Data", "team": "Team", "link": "Link"}
FOLDERS = {"objective": "Objectives", "kpi": "KPIs", "calculation": "Calculations", "figure": "Figures", "work": "Work",
           "data": "Data", "team": "Teams", "link": "Links"}
HOME_BAND = {"objective": 0, "kpi": 0, "calculation": 1, "figure": 2, "work": 3, "data": 5, "team": 6, "link": 6}

RAG = ("green", "amber", "red")
REACH = ("api", "sql", "export", "file")            # how a program could read the data
UPDATED = ("live", "nightly", "weekly", "by hand")
LINK_KINDS = ("dashboard", "document", "sheet", "code")

# key -> (kinds of note it may point at, may it point at several)
LINKS: dict[str, dict[str, tuple[tuple[str, ...], bool]]] = {
    "objective": {"owned_by": (("team",), False), "key_results": (("kpi",), True)},
    "kpi": {"owned_by": (("team",), False), "published_in": (("link",), False), "counted_by": (("calculation",), True),
            "decided_by": (("team",), False)},
    "calculation": {"inputs": (("figure", "kpi"), True), "used_by": (("team",), False), "done_in": (("link",), False)},
    "figure": {"kept_in": (("data",), False), "owned_by": (("team",), False), "moved_by": (("work",), True)},
    "work": {"done_by": (("team",), True), "measured_by": (("figure", "kpi"), True),
             "depends_on": (("work", "data"), True), "written_in": (("link",), False), "decided_by": (("team",), False)},
    "data": {"owned_by": (("team",), False)},
    "team": {},
    "link": {"owned_by": (("team",), False)},
}

# key -> what it holds: "text", "number", "date", "list", or the words it may be
FIELDS: dict[str, dict[str, object]] = {
    "objective": {},
    "kpi": {"unit": "text", "baseline": "number", "target": "number", "reported": "number", "as_of": "date",
            "better": ("up", "down"), "known_as": "list"},
    "calculation": {"expression": "text", "names": "list"},
    "figure": {"value": "number", "unit": "text", "as_of": "date"},
    "work": {"rag": RAG, "status": "text", "as_of": "date", "shows_after_days": "number", "costs": "text", "known_as": "list"},
    "data": {"system": "text", "location": "text", "access": "text", "reach": REACH, "updated": UPDATED, "rag": RAG,
             "status": "text", "known_as": "list"},
    "team": {"contact": "text", "channel": "text", "reports_to": "text", "skills": "list", "ai_tools": "list",
             "stack": "list", "rag": RAG, "status": "text", "as_of": "date", "known_as": "list"},
    "link": {"kind": LINK_KINDS, "url": "text"},
}
# Who said it. A confirmation and a dispute are the team's own words. `asked_on` is the day a note was put to the team,
# and `changed_on` the day its answers last changed, so a change made on or after the day of a confirmation shows.
COMMON = {"type": "text", "confirmed_by": "text", "confirmed_on": "date", "does_not_apply": "list",
          "disputed_by": "text", "disputed_on": "date", "dispute": "text", "dispute_about": "list",
          "asked_on": "date", "changed_on": "date", "said_in": "text", "drafted_from": "list"}
# `drafted_from` says which answers of a note were taken from a draft a person accepted, and from which document. It is
# written only by a session, and a confirmation or a dispute takes it out, because the team has then spoken.
DISPUTE = ("disputed_by", "disputed_on", "dispute")     # the three lines of a dispute. `dispute_about` may name properties
DISPUTE_SHOWN = 400                                     # how much of a dispute is repeated on the page and in a brief
STATED = ("work", "team", "data")          # the kinds of note that carry a state
REQUIRED = {"link": ("kind", "url"), "calculation": ("expression", "names"), "kpi": ("unit", "target", "better")}
# What a note of that kind cannot do without, as the question to ask when it is missing or could not be read.
NEEDS = {"kind": "What kind of link is it?", "url": "What is its address?", "unit": "What unit is this number in?",
         "target": "What is its target?", "better": "Is it better when it goes up or when it goes down?",
         "names": "Give a short name to each thing that goes in, in the same order.",
         "expression": "How is it worked out? Write it with those short names."}
ABOUT = {"type": "text", "company": "text", "fictional": "flag", "as_of": "date", "stale_after_days": "number"}
# `objectives` is the order to show them in, when the alphabet is not it. `purpose` is what the map is for, in a sentence.
# `short` is a few words on what the company does, for a page that offers more than one example.
# `asks_who_decides` is for a map whose company wants it written down who decides about each piece of work. With it the
# walk asks that of every piece of work. Without it nobody is asked, and a piece of work may still say who decides.
ABOUT_OPTIONAL = {"objectives": "links", "purpose": "text", "short": "text", "asks_who_decides": "flag"}

# A map describes teams and roles. A key that would hold one person's name or a figure about one person is refused.
FORBIDDEN = ("person", "people", "employee", "assignee", "individual", "email", "phone", "manager_name", "name",
             "headcount_by_person", "performance", "rating", "score")


@dataclass(frozen=True)
class Ask:
    """A question a kind of note has to answer. With no answer it is an open question on the walk."""
    keys: tuple[str, ...]
    step: int
    question: str
    band: int | None = None      # where the missing answer would sit in the picture, if it would be a note
    inputs_only: bool = False    # asked only of a figure that goes into a calculation


ASKS: dict[str, tuple[Ask, ...]] = {
    "objective": (Ask(("key_results",), 1, "Which numbers show this objective is met?"),
                  Ask(("owned_by",), 7, "Who answers for this objective?")),
    "kpi": (Ask(("published_in",), 1, "Where is this value published?"),
            Ask(("counted_by",), 2, "How is it counted?", band=1),
            Ask(("owned_by",), 7, "Who answers for this number?"),
            Ask(("decided_by",), 7, "Who can change how this number is counted, or its target?")),
    "calculation": (Ask(("inputs",), 3, "Which figures go into this calculation?", band=2),
                    Ask(("done_in",), 2, "Where is this calculation actually done?"),
                    Ask(("used_by",), 7, "Which team counts it this way?")),
    "figure": (Ask(("kept_in",), 4, "Where does this data live?", band=5),
               Ask(("owned_by",), 7, "Who owns this figure?"),
               Ask(("moved_by",), 5, "What work makes this figure bigger or smaller?", band=3, inputs_only=True)),
    "work": (Ask(("done_by",), 7, "Who does this work?", band=6),
             Ask(("measured_by",), 6, "How is this work measured?", band=4),
             Ask(("written_in",), 5, "Where is this work written down?"),
             Ask(("shows_after_days",), 5, "How long until a change in this work shows in the figures it moves?"),
             Ask(("rag", "status"), 8, "What is the situation there today?")),
    "data": (Ask(("owned_by",), 7, "Who owns this data?", band=6),
             Ask(("access",), 4, "How does someone get access to it?"),
             Ask(("updated",), 4, "How often is it updated?")),
    "team": (Ask(("contact", "channel"), 7, "Who is the contact and where do you reach them?"),
             Ask(("ai_tools",), 8, "Which AI tools may this team use?"),
             Ask(("skills",), 8, "What skills does this team have?"),
             Ask(("stack",), 8, "What does this team work with?")),
    "link": (),
}

# Asked of a kind of note only in a map that says so in its map note, by the flag named here.
ASKS_IF: dict[str, tuple[tuple[str, Ask], ...]] = {
    "work": (("asks_who_decides", Ask(("decided_by",), 7, "Who decides about this work?")),),
}


def asks(kind: str, about: dict | None = None, every: bool = False) -> tuple[Ask, ...]:
    """The questions asked of a kind of note in a map with this map note. `every` adds the ones any map could ask."""
    more = tuple(ask for flag, ask in ASKS_IF.get(kind, ()) if every or (about or {}).get(flag) is True)
    return ASKS.get(kind, ()) + more


# How each link reads in a sentence, going down the walk.
READS = {"key_results": "is shown by", "owned_by": "is owned by", "published_in": "is published in",
         "counted_by": "is counted by", "inputs": "reads", "used_by": "is used by", "done_in": "is done in",
         "kept_in": "is kept in", "moved_by": "is moved by", "done_by": "is done by", "measured_by": "is measured by",
         "depends_on": "depends on", "written_in": "is written in", "decided_by": "is decided by"}


def keys(kind: str) -> set[str]:
    return set(LINKS[kind]) | set(FIELDS[kind]) | set(COMMON)
