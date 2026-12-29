"""The steps under "Start here". The map decides what each one opens, and a step with nothing to show is left out."""
import small

from permeable import demo, findings, model, page

M = model.load()
HTML = page.render(M, demo.build(M))


def _steps(m) -> list[dict]:
    return page.data(m)["guide"]


def test_the_example_gives_six_steps_and_opens_the_weakest_note_on_the_first_walk():
    steps = page.data(M, demo.build(M))["guide"]
    assert [s["t"] for s in steps] == [
        "Walk back from one number", "Open a note on the way down", "See the questions nobody has answered",
        "See what the walk found", "See where a first conversation could start", "See a session, typed by a script"]
    assert steps[5] == {"t": "See a session, typed by a script", "list": True, "unfold": page.SESSION, "look": "#l-session"}
    assert _steps(M)[5] == {"t": "See the whole map", "map": True, "look": "#stage"}      # the same map with no demo ends on the map
    assert steps[0]["walk"] == M.kpis[0] == "Net revenue retention"
    assert steps[1] == {"t": "Open a note on the way down", "note": "Van stock replenishment",
                        "from": "Net revenue retention", "look": "#drawer"}
    assert steps[3]["unfold"] == findings.KINDS["two_ways"][0]


def test_a_whole_map_has_no_step_for_open_questions_or_for_findings(tmp_path):
    steps = _steps(small.load(tmp_path))
    assert [s["t"] for s in steps] == ["Walk back from one number", "Open a note on the way down",
                                       "See where a first conversation could start", "See the whole map"]
    assert steps[1]["note"] == "Selling"            # nothing is weak here, so the first piece of work on the walk


def test_one_open_question_brings_its_step_and_one_finding_brings_its_own(tmp_path):
    asked = [s["t"] for s in _steps(small.load(tmp_path / "a", Team_A=small.without("Team A", "skills")))]
    assert "See the questions nobody has answered" in asked and "See what the walk found" not in asked
    off = small.NOTES["Sell-through"].replace("reported: 75.0", "reported: 60.0")
    found = {s["t"]: s for s in _steps(small.load(tmp_path / "b", Sell__through=off))}
    assert found["See what the walk found"]["unfold"] == findings.KINDS["no_match"][0]
    assert "See the questions nobody has answered" not in found


def test_a_map_with_no_number_has_no_steps(tmp_path):
    m = small.load(tmp_path, Sell__through=None, Share=None, Sell_more=None)
    assert not m.problems and _steps(m) == []


def test_every_step_points_at_a_part_of_the_page_and_names_notes_the_map_has():
    for step in _steps(M):
        assert f'id="{step["look"][1:]}"' in HTML or step["look"] in ("#l-found", "#l-steps", "#l-starts"), step
        assert all(step[key] in M.notes for key in ("walk", "note", "from") if key in step)
    for part in ("'l-found'", "'l-steps'", "'l-starts'", 'aria-label="Start here"', "Look here", "Next step"):
        assert part in HTML, part


def test_a_weak_note_under_other_numbers_is_not_the_one_the_first_walk_opens(tmp_path):
    fixing = ('type: work\ndone_by:\n  - "[[Team A]]"\nmeasured_by:\n  - "[[Calls]]"\nwritten_in: "[[Guide]]"\n'
              "rag: red\nstatus: Stuck.\nas_of: 2026-10-01\n" + small.OK)
    fixed = small.NOTES["Sold"].replace('"[[Selling]]"', '"[[Fixing]]"')
    rate = small.NOTES["Share"].replace('"[[Sold]]"', '"[[Fixed]]"')
    other = small.NOTES["Sell-through"].replace('"[[Share]]"', '"[[Rate]]"')
    m = small.load(tmp_path, Fixing=fixing, Fixed=fixed, Rate=rate, Other_one=other, Other_two=other)
    assert not m.problems, m.problems
    assert [f.node for f in findings.bottlenecks(m)] == ["Fixing"] and m.kpis[0] == "Sell-through"
    assert _steps(m)[1]["note"] == "Selling"         # Fixing is weak, and the first number does not rest on it
