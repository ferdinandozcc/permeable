# CLAUDE.md

Only what isn't obvious from the code. Each rule ends with the code or test that enforces it, and
`tests/test_house_rules.py` fails if one of those references disappears.

- Code works out every number the page, the briefs and the README tables show. A value is in a note or comes from arithmetic on notes. Never type one. `permeable/calc.py::evaluate` `tests/test_map.py::test_the_arithmetic_matches_a_hand_calculation` `tests/test_built.py::test_the_committed_files_are_what_the_code_builds`
- A missing answer stays missing. No code guesses an owner, a source, a measure or a state. `permeable/walk.py::opens` `tests/test_walk.py::test_removing_an_answer_opens_exactly_one_question`
- A confirmation is the team's to give. A coding agent never writes `confirmed_by` or `confirmed_on` into a note. `tools/guard.py::check` `tests/test_guard.py::test_a_confirmation_is_not_written_by_a_coding_agent`
- A session writes what a person types at a terminal, or a draft that person took by typing `accept` in full, and nothing else. A coding agent never runs `python -m permeable session` and never writes a dispute or a `drafted_from` line into a note. `permeable/__main__.py::session_` `tools/guard.py::check` `tests/test_own_map.py::test_the_session_command_refuses_to_run_without_a_person_at_a_terminal` `tests/test_session.py::test_nothing_typed_writes_no_answer` `tests/test_drafts.py::test_nothing_but_accept_in_full_writes_a_draft`
- A draft is refused by code or shown to a person, and no check proves one right. Only what is on the list may be drafted, and the module that checks drafts writes nothing. `permeable/drafts.py::check` `permeable/drafts.py::MAY` `tests/test_drafts.py::test_nothing_about_who_owns_who_decides_or_what_state_may_be_drafted` `tests/test_drafts.py::test_the_module_that_checks_drafts_writes_nothing_and_calls_nothing_outside`
- What a team said is never taken out of a note for how it was written. A dispute with a line missing or a day that cannot be read still stands. `permeable/model.py::argued` `tests/test_voice.py::test_an_objection_is_never_erased_by_a_mistake_in_how_it_was_written`
- What was written and could not be read is said as that, never as nothing written. `permeable/findings.py::unread` `tests/test_after_review_02.py::test_the_walk_says_written_and_not_read_where_it_used_to_say_nothing_was_written`
- A session with a real person leaves this repository a day and whole numbers and nothing else. Only the person who held it adds a line to `sessions.json`, and a coding agent never does. `permeable/real.py::problems` `tools/guard.py::PROTECTED` `tests/test_first_session.py::test_a_line_that_holds_anything_but_a_day_and_whole_numbers_is_refused`
- A map holds teams and roles, never a person or a figure about one person. `permeable/schema.py::FORBIDDEN` `tests/test_model.py::test_a_property_about_one_person_is_refused` `tests/test_map.py::test_the_map_names_no_person`
- The companies in `map/` and under `examples/` are fictional and say so. Every link is on its example host. No real company, person or system. `tests/test_map.py::test_the_map_is_fictional_and_says_so` `tests/test_second_example.py::test_the_second_example_is_read_whole_and_is_fictional_and_says_so`
- `docs/index.html`, the page of each example under `docs/`, every `Canvases/` folder, `FIRST_SESSION.md` and the built tables in the README are built by `python -m permeable build`, never edited by hand. `permeable/__main__.py::built` `tools/guard.py::BUILT` `tests/test_built.py::test_the_committed_files_are_what_the_code_builds`
- A rule that finds something has a test on both sides: it fires on the fault and stays quiet without it. `permeable/findings.py::RULES` `tests/test_findings.py::test_a_whole_map_gives_nothing_to_find`
- The same map always gives the same output. Nothing reads the clock: the day is the map's own `as_of`. `permeable/model.py::today` `tests/test_built.py::test_building_twice_gives_the_same_page`
- `permeable/` is standard library only, and no model is called. If a model is ever added to draft notes, what it drafts enters unconfirmed. `tests/test_house_rules.py::test_the_core_imports_only_the_standard_library`
- The page makes no request to another host. `tests/test_built.py::test_the_page_stands_alone`
- The prose uses no dashes as punctuation. `tests/test_house_rules.py::test_the_prose_uses_no_dashes_as_punctuation`

Done means `ruff check .`, `python -m pytest -q`, `python -m permeable check`, `python -m permeable --map examples/peldry check` and `python -m permeable build --check` pass. `.github/workflows/ci.yml`

`tools/guard.py` is wired as a Claude Code hook (`.claude/settings.json`). It refuses a confirmation or a dispute written by a coding
agent, a session run by one, a hand edit of a built file, and edits to these rules, before they run. It is a seatbelt, not a security boundary.
