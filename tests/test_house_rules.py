"""Every rule in CLAUDE.md names the code or test that enforces it. This fails if one disappears."""
import ast
import re

from permeable import brief, findings, model

M = model.load()
DASH = re.compile(r"[—–]|\s-\s")


def test_every_reference_in_claude_md_exists():
    text = (model.ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    refs = re.findall(r"`([\w/.]+\.py)::(\w+)`", text)
    assert len(refs) >= 15
    for path, name in refs:
        tree = ast.parse((model.ROOT / path).read_text(encoding="utf-8"))
        names = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        names |= {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
        assert name in names, f"{path}::{name} is named in CLAUDE.md and is gone"
    for path in re.findall(r"`(\.[\w/.-]+\.(?:yml|json))`", text):
        assert (model.ROOT / path).is_file(), path


def test_the_core_imports_only_the_standard_library():
    allowed = {"__future__", "argparse", "ast", "base64", "dataclasses", "datetime", "functools", "hashlib", "json", "operator",
               "pathlib", "re", "sys", "tempfile"}
    for path in (model.ROOT / "permeable").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                assert all(a.name.split(".")[0] in allowed for a in node.names), path
            if isinstance(node, ast.ImportFrom) and node.level == 0:
                assert (node.module or "").split(".")[0] in allowed, path


def test_done_means_what_ci_runs():
    rules = (model.ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    ci = (model.ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for command in ("ruff check .", "python -m pytest -q", "python -m permeable check", "python -m permeable build --check"):
        assert f"`{command}`" in rules and f"run: {command}" in ci, command


def _prose(text: str) -> list[str]:
    """The lines a person reads as sentences: no code, no tables, no list markers."""
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    lines = []
    for line in text.splitlines():
        line = re.sub(r"`[^`]*`", "", line).strip()
        if line and not line.startswith(("|", "<!--", "---", "#", "!")):
            lines.append(re.sub(r"^(-|\d+\.)\s+", "", line))
    return lines


def test_the_prose_uses_no_dashes_as_punctuation():
    texts = {"README.md": (model.ROOT / "README.md").read_text(encoding="utf-8")}
    for path in model.MAP.rglob("*.md"):
        texts[path.name] = path.read_text(encoding="utf-8").split("---", 2)[-1]
    html = (model.ROOT / "permeable" / "page.html").read_text(encoding="utf-8")
    script = re.search(r"<script>(.*)</script>", html, re.DOTALL).group(1)
    shown = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.DOTALL)
    texts["the page"] = "\n".join(re.findall(r">([^<>]+)<", shown))
    texts["the page's own sentences"] = "\n".join(s for s in re.findall(r"'((?:[^'\\]|\\.)*)'", script) if s.count(" ") >= 3)
    texts["findings"] = "\n".join(f.text for f in findings.every(M))
    texts["kinds"] = "\n".join(f"{title}\n{what}" for title, what in findings.KINDS.values())
    texts["briefs"] = "\n".join(brief.brief(M, name) for name in M.notes)
    for where, text in texts.items():
        for line in _prose(text):
            assert not DASH.search(line), f"{where}: {line}"


def test_no_function_is_written_twice_in_one_file():
    """A second definition silently replaces the first. A merge left one in `findings.py` once, and no check saw it."""
    for path in sorted((model.ROOT / "permeable").glob("*.py")):
        names = [node.name for node in ast.parse(path.read_text(encoding="utf-8")).body
                 if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
        twice = sorted({name for name in names if names.count(name) > 1})
        assert not twice, f"{path.name}: {', '.join(twice)}"


def test_the_readme_claims_no_link_to_another_repository_that_the_code_does_not_have():
    readme = (model.ROOT / "README.md").read_text(encoding="utf-8")
    assert "This one calls no model." in readme and "Neither repository is used by this code." in readme
    code = "\n".join(path.read_text(encoding="utf-8") for path in (model.ROOT / "permeable").glob("*.py"))
    for other in ("contact-deflection-pilot", "overruled", "ferdinandozcc/Agents"):
        assert other not in code, f"the code now names {other}, so the README sentence is out of date"


def _seen(text: str) -> str:
    """The README as a visitor sees it on GitHub before opening anything: what stands outside every folded part, and
    the label of each folded part that is not itself inside another, since a label shows before a click."""
    out, depth = [], 0
    for part in re.split(r"(<details>?|</details>)", text):
        if part.startswith("<details"):
            depth += 1
        elif part == "</details>":
            depth -= 1
        elif depth == 0:
            out.append(part)
        elif depth == 1:
            label = re.match(r"\s*<summary>(.*?)</summary>", part, re.DOTALL)
            out.append(" " + re.sub(r"<[^>]+>", "", label.group(1)) + " " if label else "")
    assert depth == 0, "a folded part is opened and not closed"
    return "".join(out)


def test_the_readme_a_visitor_sees_stays_short_and_the_rest_is_folded_not_gone():
    """A visitor gives this page under a minute. What they see without a click has a ceiling in words, so that it cannot
    grow back. The detail is folded and still there: every part a link points at keeps its heading."""
    readme = (model.ROOT / "README.md").read_text(encoding="utf-8")
    seen = _seen(readme)
    assert len(seen.split()) <= 1400, f"{len(seen.split())} words show before anything is opened. Fold the new part under The detail"
    for heading in ("## Who it is for", "## What it finds in the example", "## Start here", "## A fourth example, on what an agent may do and who approves it"):
        assert heading in seen, heading
    for heading in ("## Run it", "## Use it on your own company", "## Limits", "## Rules it is built by", "## A second example, on contacts for every order"):
        assert heading in readme and heading not in seen, heading
    assert "| Nobody decides | 3 |" in readme and "| Nobody decides | 3 |" not in seen, "the fourth example keeps its claim in view and folds its table"
    for label in re.findall(r"<details>\s*<summary>(.*?)</summary>", readme, re.DOTALL):
        assert len(re.sub(r"<[^>]+>", "", label).split()) >= 2, "every folded part says what it holds"
    assert readme.count("<details") == readme.count("<summary>") == readme.count("</details>")


def test_the_readme_says_what_exists_of_the_drafter_and_who_reviewed():
    """Three sentences that were wrong until 2 January 2027. Each is held where it stands, and the old ones are gone."""
    readme = (model.ROOT / "README.md").read_text(encoding="utf-8")
    assert "No drafter exists" not in readme and "None exists here" not in readme and "outside reviewers" not in readme
    cases = readme[readme.index("## Cases and a grader, before any drafter"):readme.index("## From a map to building")]
    assert "A first one is built, in `drafter/`" in cases and "It has not been measured against the bar." in cases and "### The drafter" in cases
    drafts = readme[readme.index("## Drafts, checked by code and taken by a person"):readme.index("## Cases and a grader, before any drafter")]
    assert "written out for it by hand. No model wrote them" in drafts
    limits = readme[readme.index("## Limits"):]
    assert "Three AI models from other vendors reviewed both" in limits
