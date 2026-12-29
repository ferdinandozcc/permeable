"""A small made-up map with every question answered, for the tests to break one piece at a time."""
from __future__ import annotations

from pathlib import Path

from permeable import model

OK = "confirmed_by: Team A lead\nconfirmed_on: 2026-10-01\n"
NOTES = {
    "About": "type: map\ncompany: Testco\nfictional: true\nas_of: 2026-10-05\nstale_after_days: 45\n",
    "Team A": ("type: team\ncontact: Team A lead\nchannel: \"#team-a\"\nreports_to: Chief of Tests\nskills: [selling]\n"
               "ai_tools: [chat assistant]\nstack: [ledger]\nrag: green\nstatus: Fine.\nas_of: 2026-10-01\n" + OK),
    "Report": "type: link\nkind: document\nurl: https://testco.example/report\n",
    "Guide": "type: link\nkind: document\nurl: https://testco.example/guide\n",
    "Ledger": ("type: data\nsystem: the ledger\nlocation: sales table\naccess: Ask Team A.\nreach: sql\nupdated: nightly\n"
               "owned_by: \"[[Team A]]\"\nrag: green\n" + OK),
    "Sold": ("type: figure\nvalue: 30\nunit: units\nas_of: 2026-09-30\nkept_in: \"[[Ledger]]\"\nowned_by: \"[[Team A]]\"\n"
             "moved_by:\n  - \"[[Selling]]\"\n" + OK),
    "Made": ("type: figure\nvalue: 40\nunit: units\nas_of: 2026-09-30\nkept_in: \"[[Ledger]]\"\nowned_by: \"[[Team A]]\"\n"
             "does_not_apply: [moved_by]\n" + OK),
    "Calls": "type: figure\nvalue: 12\nunit: calls\nas_of: 2026-09-30\nkept_in: \"[[Ledger]]\"\nowned_by: \"[[Team A]]\"\n" + OK,
    "Selling": ("type: work\ndone_by:\n  - \"[[Team A]]\"\nmeasured_by:\n  - \"[[Calls]]\"\nwritten_in: \"[[Guide]]\"\n"
                "shows_after_days: 7\ncosts: A call a day.\nrag: green\nstatus: On plan.\nas_of: 2026-10-01\n" + OK),
    "Share": ("type: calculation\nexpression: sold / made * 100\nnames: [sold, made]\ninputs:\n  - \"[[Sold]]\"\n  - \"[[Made]]\"\n"
              "used_by: \"[[Team A]]\"\ndone_in: \"[[Report]]\"\n" + OK),
    "Sell-through": ("type: kpi\nunit: \"%\"\nbetter: up\nbaseline: 50.0\ntarget: 90.0\nreported: 75.0\nas_of: 2026-09-30\n"
                     "owned_by: \"[[Team A]]\"\ndecided_by: \"[[Team A]]\"\npublished_in: \"[[Report]]\"\ncounted_by:\n  - \"[[Share]]\"\n" + OK),
    "Sell more": "type: objective\nowned_by: \"[[Team A]]\"\nkey_results:\n  - \"[[Sell-through]]\"\n",
}


def write(root: Path, notes: dict[str, str]) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name, props in notes.items():
        (root / f"{name}.md").write_text(f"---\n{props}---\nA note for the tests.\n", encoding="utf-8")
    return root


def load(root: Path, **changes: str | None) -> model.Model:
    """The small map with some notes replaced (or dropped, with None). Keys use _ for a space."""
    notes = dict(NOTES)
    for name, props in changes.items():
        name = name.replace("__", "-").replace("_", " ")
        if props is None:
            notes.pop(name)
        else:
            notes[name] = props
    return model.load(write(root, notes))


def without(name: str, *keys: str) -> str:
    """One note's properties with some of them taken out, list items included."""
    out, skip = [], False
    for line in NOTES[name].splitlines():
        if line.startswith("  - "):
            if not skip:
                out.append(line)
            continue
        skip = line.split(":")[0] in keys
        if not skip:
            out.append(line)
    return "\n".join(out) + "\n"


def swap(name: str, old: str, new: str) -> str:
    assert old in NOTES[name], (name, old)
    return NOTES[name].replace(old, new)
