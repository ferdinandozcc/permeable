"""Write an answer into a note, and nothing else. Every other line of the note stays as it was written.

Only the session and the `new` command write. Everything else in this package only reads.
"""
from __future__ import annotations

from pathlib import Path

from . import notes, schema
from .notes import Link

# Who said it goes last in a note, in this order, so a note reads the same whoever wrote it.
LAST = ("drafted_from", "asked_on", "changed_on", "confirmed_by", "confirmed_on", "disputed_by", "disputed_on", "dispute", "dispute_about", "said_in")
NAMED = "Named "                 # how the text of a note starts while nobody has described it
STUB = NAMED + "in a session on {day}. Nobody has described it yet."
STARTED = NAMED + "when the map was started on {day}. Nobody has described it yet."


SIGNS = "-?:,[]{}#&*!|>'\"%@`"         # a value that starts with one of these means something else in YAML, so it is quoted


def _one(value: object, inside: bool = False) -> str:
    """One value as the reader in `notes.py` and Obsidian's own reader will both read it back. No character is dropped."""
    if isinstance(value, Link):
        return f'"[[{value.name}]]"'
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(int(value)) if float(value).is_integer() else str(value)
    text = " ".join(str(value).split())
    plain = (text and not notes.NUMBER.match(text) and text not in ("true", "false") and text[0] not in SIGNS
             and " #" not in text and ": " not in text and not text.endswith(":")
             and not (inside and any(sign in text for sign in ",[]\"'")) and not notes.LINK.match(text))
    if plain:
        return text
    return f'"{text}"' if '"' not in text and "''" not in text else "'" + text.replace("'", "''") + "'"


def lines(key: str, value: object) -> list[str]:
    """`key: value` as lines of a note. Links in a list go one to a line, as Obsidian writes them."""
    if isinstance(value, list):
        if value and all(isinstance(item, Link) for item in value):
            return [f"{key}:"] + [f"  - {_one(item)}" for item in value]
        return [f"{key}: [{', '.join(_one(item, inside=True) for item in value)}]"]
    return [f"{key}: {_one(value)}"]


def _rows(path: Path) -> tuple[list[str], int, str]:
    """The lines of a note, where its properties end, and how its lines end, so they are written back the same way."""
    text = path.read_bytes().decode("utf-8")                  # as bytes, since reading as text would turn every line end into one kind
    end_of_line = "\r\n" if "\r\n" in text else "\n"
    rows = text.split(end_of_line)
    close = next((i for i in range(1, len(rows)) if rows[i].strip() == "---"), None)
    if not rows or rows[0].lstrip("\ufeff").strip() != "---" or close is None:
        raise ValueError(f"{path.name} has no properties to write into")
    return rows, close, end_of_line


def _put(path: Path, text: str) -> None:
    """Write the whole note or leave it as it was. A half-written note is worse than an unanswered question."""
    spare = path.with_name(path.name + ".writing")
    try:
        spare.write_bytes(text.encode("utf-8"))
        spare.replace(path)
    finally:
        spare.unlink(missing_ok=True)


def set_keys(path: Path, changes: dict[str, object]) -> None:
    """Set some properties of one note. A value of None takes the property out. No other line changes."""
    rows, end, end_of_line = _rows(path)
    head, rest = rows[1:end], rows[end:]
    written = [found.group(1) for found in map(notes.KEY.match, head) if found]
    twice = sorted({key for key in changes if written.count(key) > 1})
    if twice:
        raise ValueError(f"{path.name} has {twice[0]} written twice, so it is not clear which line to change")
    for key, value in changes.items():
        new = [] if value is None else lines(key, value)
        start = next((i for i, row in enumerate(head) if notes.KEY.match(row) and notes.KEY.match(row).group(1) == key), None)
        if start is not None:
            stop = start + 1
            while stop < len(head) and notes.ITEM.match(head[stop]) and head[stop][:1] in (" ", "\t"):
                stop += 1                                      # the lines of its list, and no comment or blank line after them
            if value is None and not (stop - start > 1 or notes.KEY.match(head[start]).group(2).strip()):
                continue                                       # an empty line of a template stays for the next person
            head[start:stop] = new
        elif new:
            later = LAST[LAST.index(key) + 1:] if key in LAST else LAST
            at = next((i for i, row in enumerate(head) if notes.KEY.match(row) and notes.KEY.match(row).group(1) in later), len(head))
            head[at:at] = new
    _put(path, end_of_line.join([rows[0], *head, *rest]))


def set_text(path: Path, text: str) -> None:
    """Put a description in place of the first paragraph under the properties. Everything after it stays."""
    rows, end, end_of_line = _rows(path)
    body = rows[end + 1:]
    start = next((i for i, row in enumerate(body) if row.strip()), len(body))
    stop = next((i for i in range(start, len(body)) if not body[i].strip()), len(body))
    body[start:stop] = [" ".join(text.split())]
    _put(path, end_of_line.join([*rows[:end + 1], *body]) + ("" if body[-1:] == [""] else end_of_line))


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
    if allowed(name):
        raise ValueError(allowed(name))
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
