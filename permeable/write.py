"""Write an answer into a note, and nothing else. Every other line of the note stays as it was written.

Only the session and the `new` command write. Everything else in this package only reads.
"""
from __future__ import annotations

from pathlib import Path

from . import notes, schema
from .notes import Link

# Who said it goes last in a note, in this order, so a note reads the same whoever wrote it.
LAST = ("asked_on", "changed_on", "confirmed_by", "confirmed_on", "disputed_by", "disputed_on", "dispute")
NAMED = "Named "                 # how the text of a note starts while nobody has described it
STUB = NAMED + "in a session on {day}. Nobody has described it yet."
STARTED = NAMED + "when the map was started on {day}. Nobody has described it yet."


def _one(value: object, inside: bool = False) -> str:
    """One value as the reader in `notes.py` will read it back."""
    if isinstance(value, Link):
        return f'"[[{value.name}]]"'
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(int(value)) if float(value).is_integer() else str(value)
    text = " ".join(str(value).split())
    plain = (text and not notes.NUMBER.match(text) and text not in ("true", "false") and text[0] not in "\"'[#"
             and not (inside and ("," in text or text[-1] in "\"'")) and not notes.LINK.match(text))
    if plain:
        return text
    quote = "'" if '"' in text else '"'
    return quote + text.replace(quote, "") + quote


def lines(key: str, value: object) -> list[str]:
    """`key: value` as lines of a note. Links in a list go one to a line, as Obsidian writes them."""
    if isinstance(value, list):
        if value and all(isinstance(item, Link) for item in value):
            return [f"{key}:"] + [f"  - {_one(item)}" for item in value]
        return [f"{key}: [{', '.join(_one(item, inside=True) for item in value)}]"]
    return [f"{key}: {_one(value)}"]


def set_keys(path: Path, changes: dict[str, object]) -> None:
    """Set some properties of one note. A value of None takes the property out. No other line changes."""
    text = path.read_text(encoding="utf-8")
    rows = text.split("\n")
    if not rows or rows[0].strip() != "---":
        raise ValueError(f"{path.name} has no properties to write into")
    end = next(i for i in range(1, len(rows)) if rows[i].strip() == "---")
    head, rest = rows[1:end], rows[end:]
    for key, value in changes.items():
        new = [] if value is None else lines(key, value)
        start = next((i for i, row in enumerate(head) if notes.KEY.match(row) and notes.KEY.match(row).group(1) == key), None)
        if start is not None:
            stop = start + 1
            while stop < len(head) and head[stop][:1] in (" ", "\t"):
                stop += 1
            if value is None and not (stop - start > 1 or notes.KEY.match(head[start]).group(2).strip()):
                continue                                       # an empty line of a template stays for the next person
            head[start:stop] = new
        elif new:
            later = LAST[LAST.index(key) + 1:] if key in LAST else LAST
            at = next((i for i, row in enumerate(head) if notes.KEY.match(row) and notes.KEY.match(row).group(1) in later), len(head))
            head[at:at] = new
    path.write_text("\n".join([rows[0], *head, *rest]), encoding="utf-8")


def set_text(path: Path, text: str) -> None:
    """Put a description under the properties of a note that had only its first line. The properties do not change."""
    rows = path.read_text(encoding="utf-8").split("\n")
    end = next(i for i in range(1, len(rows)) if rows[i].strip() == "---")
    path.write_text("\n".join([*rows[:end + 1], " ".join(text.split()), ""]), encoding="utf-8")


def allowed(name: str) -> str | None:
    """Why this cannot be the name of a note, or None."""
    name = name.strip()
    if not name:
        return "a note needs a name"
    bad = sorted(set(name) & set('[]#^|\\/:*?"<>'))
    if bad:
        return f"a note's name cannot hold {' '.join(bad)}"
    return "a note's name cannot start with a dot" if name.startswith(".") else None


def stub(root: Path, kind: str, name: str, day: str, text: str = STUB) -> Path:
    """A new note of one kind with nothing answered, from the map's own template if it has one."""
    path = root / schema.FOLDERS[kind] / f"{name}.md"
    if path.exists():
        raise ValueError(f"{path.relative_to(root).as_posix()} is already there")
    template = root / "Templates" / f"{schema.WORDS[kind]}.md"
    head = [f"type: {kind}"]
    if template.is_file():
        rows = template.read_text(encoding="utf-8").split("\n")
        end = next((i for i in range(1, len(rows)) if rows[i].strip() == "---"), 1)
        head = rows[1:end] if rows[0].strip() == "---" else head
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(["---", *head, "---", text.format(day=day), ""]), encoding="utf-8")
    return path
