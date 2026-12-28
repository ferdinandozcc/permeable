"""One number's walk as an Obsidian canvas: a file in the JSON Canvas format with the notes as cards.

Format: https://jsoncanvas.org/spec/1.0/ . The file sits inside the map, so each card opens its note.
"""
from __future__ import annotations

import hashlib
import json

from . import schema, walk
from .model import Model

W, H, STEP_X, STEP_Y = 320, 150, 360, 300
GAP_COLOUR, HEAD_COLOUR = "3", "5"       # the format's own presets: 3 is yellow, 5 is cyan


def _id(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def canvas(m: Model, kpi: str) -> dict:
    ladder = walk.ladder(m, kpi)
    nodes, edges = [], []
    rows = [[n for n in band if index > 0 or n == kpi] for index, band in enumerate(ladder.bands)]
    left = -round(max(len(row) for row in rows) / 2 * STEP_X) - 380
    for index, row in enumerate(rows):
        if not row:
            continue
        y = index * STEP_Y
        nodes.append({"id": _id(f"band {index}"), "type": "text", "text": f"## {schema.BANDS[index]}",
                      "x": left, "y": y + 40, "width": 300, "height": 70, "color": HEAD_COLOUR})
        for column, name in enumerate(row):
            x = round((column - (len(row) - 1) / 2) * STEP_X - W / 2)
            card = {"id": _id(name), "x": x, "y": y, "width": W, "height": H}
            if name in ladder.stubs:
                question = ladder.stubs[name]
                card |= {"type": "text", "text": f"**?** {question.question}\n\n{walk.whom(m, question.node).text}.",
                         "color": GAP_COLOUR}
            else:
                note = m.notes[ladder.refs.get(name, name)]
                card |= {"type": "file", "file": note.path}
            nodes.append(card)
    for a, b, how in ladder.edges:
        edge = {"id": _id(f"{a}>{b}>{how}"), "fromNode": _id(a), "toNode": _id(b)}
        if how == "dep":
            edge |= {"label": "depends on", "fromSide": "right", "toSide": "left"}
        else:
            edge |= {"fromSide": "bottom", "toSide": "top"}
        edges.append(edge)
    return {"nodes": nodes, "edges": edges}


def text(m: Model, kpi: str) -> str:
    return json.dumps(canvas(m, kpi), indent=1, ensure_ascii=False) + "\n"
