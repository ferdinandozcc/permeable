"""Read one note: the properties between the two --- lines, and the text under them.

A note is a Markdown file as Obsidian keeps it. Only the part of YAML that Obsidian's own property editor writes is
read here: `key: value`, `key: [a, b]`, and a key followed by lines that start with `- `. A link is `"[[Note name]]"`,
in quotes, which is how Obsidian writes a link in a property.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

LINK = re.compile(r"^\[\[([^\[\]|#]+)(?:#[^\[\]|]*)?(?:\|[^\[\]]*)?\]\]$")     # a heading or another name for the link is let go
NUMBER = re.compile(r"^-?\d+(\.\d+)?$")
KEY = re.compile(r"^([A-Za-z_]\w*):\s*(.*)$")
PART = re.compile(r"""\s*("[^"]*"|'(?:[^']|'')*'|[^,]+?)\s*(?:,|$)""")
ITEM = re.compile(r"^\s*-\s+(.*)$")


@dataclass(frozen=True)
class Link:
    """A property that points at another note."""
    name: str


@dataclass
class Note:
    name: str
    path: str                       # as written, relative to the map folder
    props: dict = field(default_factory=dict)
    body: str = ""
    errors: list[str] = field(default_factory=list)
    bad: dict[str, str] = field(default_factory=dict)       # a property that was written and cannot be read, and why

    @property
    def first(self) -> str:
        """The first paragraph of the text, on one line."""
        for block in self.body.split("\n\n"):
            block = " ".join(block.split())
            if block and not block.startswith("#"):
                return block
        return ""


def scalar(text: str):
    """One value as written. A quoted value stays text, except a quoted link."""
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        inner = text[1:-1].replace("''", "'") if text[0] == "'" else text[1:-1]      # inside single quotes, '' is one quote
        found = LINK.match(inner)
        return Link(found.group(1).strip()) if found else inner
    if LINK.match(text):
        raise ValueError(f"a link in a property needs quotes around it: \"{text}\"")
    if NUMBER.match(text):
        return float(text) if "." in text else int(text)
    if text in ("true", "false"):
        return text == "true"
    return text


def inline(text: str) -> list:
    """`[a, b, c]` as a list. A comma separates, except inside quotes."""
    inner = text[1:-1].strip()
    parts = PART.findall(inner) if inner else []
    if any(not part.strip() for part in parts):
        raise ValueError("a list has an empty entry")
    return [scalar(part) for part in parts]


def parse(text: str, name: str = "", path: str = "") -> Note:
    note = Note(name=name, path=path)
    lines = text.lstrip("\ufeff").splitlines()            # some editors put a mark before the first character
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines or lines[0].strip() != "---":
        note.errors.append("the note has no properties, it must start with a line of ---")
        note.body = text.strip()
        return note
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        note.errors.append("the properties are not closed with a second line of ---")
        return note
    current = None
    for number, line in enumerate(lines[1:end], start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key = None if line[0] in " \t" else KEY.match(line)
        item = ITEM.match(line)
        try:
            if key:
                current, rest = key.group(1), key.group(2).strip()
                if current in note.props:
                    note.bad.setdefault(current, f"line {number}: the property {current} is written twice")
                if not rest:
                    note.props[current] = None
                elif rest.startswith("[") and rest.endswith("]") and not rest.startswith("[["):
                    note.props[current] = inline(rest)
                else:
                    note.props[current] = scalar(rest)
            elif item and current and (note.props.get(current) is None or isinstance(note.props.get(current), list)):
                if note.props[current] is None:
                    note.props[current] = []
                note.props[current].append(scalar(item.group(1)))
            elif current and line[0] in " \t":                  # a line under a property that is not part of a list
                note.bad.setdefault(current, f"line {number}: cannot read \"{line.strip()}\"")
            else:
                note.errors.append(f"line {number}: cannot read \"{line.strip()}\"")
        except ValueError as problem:
            if current:                                         # the whole property is in doubt, not only this line
                note.bad.setdefault(current, f"line {number}: {problem}")
            else:
                note.errors.append(f"line {number}: {problem}")
    note.props = {k: v for k, v in note.props.items() if v is not None}   # a key with nothing after it is not an answer
    note.body = "\n".join(lines[end + 1:]).strip()
    return note


def read(path: Path, root: Path) -> Note:
    return parse(path.read_text(encoding="utf-8"), name=path.stem, path=path.relative_to(root).as_posix())
