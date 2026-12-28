# CLAUDE.md

Only what isn't obvious from the code. Each rule ends with the code or test that enforces it, and
`tests/test_house_rules.py` fails if one of those references disappears.

- Code works out every number the page, the briefs and the README tables show. A value is in a note or comes from arithmetic on notes. Never type one. `permeable/calc.py::evaluate` `tests/test_map.py::test_the_arithmetic_matches_a_hand_calculation` `tests/test_built.py::test_the_committed_files_are_what_the_code_builds`
- A missing answer stays missing. No code guesses an owner, a source, a measure or a state. `permeable/walk.py::opens` `tests/test_walk.py::test_removing_an_answer_opens_exactly_one_question`
- A confirmation is the team's to give. A coding agent never writes `confirmed_by` or `confirmed_on` into a note. `tools/guard.py::check` `tests/test_guard.py::test_a_confirmation_is_not_written_by_a_coding_agent`
- A map holds teams and roles, never a person or a figure about one person. `permeable/schema.py::FORBIDDEN` `tests/test_model.py::test_a_property_about_one_person_is_refused` `tests/test_map.py::test_the_map_names_no_person`
- The company in `map/` is fictional and says so. Every link is on its example host. No real company, person or system. `tests/test_map.py::test_the_map_is_fictional_and_says_so`
- `docs/index.html`, the canvases in `map/Canvases/` and the two tables in the README are built by `python -m permeable build`, never edited by hand. `permeable/__main__.py::built` `tools/guard.py::BUILT` `tests/test_built.py::test_the_committed_files_are_what_the_code_builds`
- A rule that finds something has a test on both sides: it fires on the fault and stays quiet without it. `permeable/findings.py::RULES` `tests/test_findings.py::test_a_whole_map_gives_nothing_to_find`
- The same map always gives the same output. Nothing reads the clock: the day is the map's own `as_of`. `permeable/model.py::today` `tests/test_built.py::test_building_twice_gives_the_same_page`
- `permeable/` is standard library only, and no model is called. If a model is ever added to draft notes, what it drafts enters unconfirmed. `tests/test_house_rules.py::test_the_core_imports_only_the_standard_library`
- The page makes no request to another host. `tests/test_built.py::test_the_page_stands_alone`
- The prose uses no dashes as punctuation. `tests/test_house_rules.py::test_the_prose_uses_no_dashes_as_punctuation`

Done means `ruff check .`, `python -m pytest -q`, `python -m permeable check` and `python -m permeable build --check` pass. `.github/workflows/ci.yml`

`tools/guard.py` is wired as a Claude Code hook (`.claude/settings.json`). It refuses a confirmation written by a coding
agent, a hand edit of a built file, and edits to these rules, before they run. It is a seatbelt, not a security boundary.
