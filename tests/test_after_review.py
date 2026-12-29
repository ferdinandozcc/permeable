"""What the first outside review found and the code now does. Each test has its other side next to it."""
from __future__ import annotations

import pytest
import small

from permeable import __main__ as cli
from permeable import calc, findings, model, notes, page, walk
from permeable.notes import Link


def test_two_values_half_a_decimal_apart_are_one_number_and_a_whole_decimal_apart_are_two():
    assert calc.agrees(74.64, 74.66) and calc.agrees(78.0, 78.05) and calc.agrees(0.25, 0.3)
    assert not calc.agrees(74.6, 74.7) and not calc.agrees(78.0, 78.06)


def test_a_plus_sign_in_front_of_a_name_is_arithmetic_and_a_call_is_not():
    assert calc.evaluate("+a - -b", {"a": 2, "b": 3}) == 5
    with pytest.raises(ValueError):
        calc.evaluate("abs(a)", {"a": 2})


def test_a_comma_inside_quotes_does_not_split_a_list():
    assert notes.inline('[selling, "pricing, renewals", 3]') == ["selling", "pricing, renewals", 3]
    assert notes.inline("[a, b]") == ["a", "b"] and notes.inline("[]") == []


def test_a_link_with_another_name_or_a_heading_is_still_a_link():
    assert notes.scalar('"[[Team A|the A team]]"') == Link("Team A")
    assert notes.scalar('"[[Team A#Contact]]"') == Link("Team A")
    assert notes.scalar('"Team A"') == "Team A"


def test_a_templates_folder_inside_another_folder_is_not_read_as_notes(tmp_path):
    root = small.write(tmp_path, small.NOTES)
    (root / "Teams" / "Templates").mkdir(parents=True)
    (root / "Teams" / "Templates" / "Team.md").write_text("---\ntype: team\n---\n", encoding="utf-8")
    (root / "Teams" / "Team B.md").write_text("---\ntype: team\n---\n", encoding="utf-8")
    m = model.load(root)
    assert "Team" not in m.notes and "Team B" in m.notes


def test_a_confirmation_dated_after_the_map_is_refused_and_one_on_the_day_is_not(tmp_path):
    late = small.NOTES["Ledger"].replace("confirmed_on: 2026-10-01", "confirmed_on: 2026-10-06")
    assert any("after the day the map describes" in p for p in small.load(tmp_path / "a", Ledger=late).problems)
    on_the_day = small.NOTES["Ledger"].replace("confirmed_on: 2026-10-01", "confirmed_on: 2026-10-05")
    assert not small.load(tmp_path / "b", Ledger=on_the_day).problems


def _two(tmp_path, second: str):
    kpi = small.NOTES["Sell-through"].replace('  - "[[Share]]"', '  - "[[Share]]"\n  - "[[Share 2]]"')
    m = small.load(tmp_path, Share_2=second, Sell__through=kpi)
    assert not m.problems, m.problems
    return [f.text for f in findings.two_ways(m)]


def test_two_calculations_that_agree_are_said_to_agree_and_two_that_do_not_are_not(tmp_path):
    same = _two(tmp_path / "a", small.NOTES["Share"])
    assert len(same) == 1 and "the same value on this date and read the same figures" in same[0]
    other = small.NOTES["Share"].replace("sold / made * 100", "(sold + 3) / made * 100")
    apart = _two(tmp_path / "b", other)
    assert len(apart) == 1 and "the same value" not in apart[0]


def test_a_calculation_in_a_sheet_is_found_only_when_a_number_uses_it(tmp_path):
    sheet = small.NOTES["Report"].replace("kind: document", "kind: sheet")
    used = small.load(tmp_path / "a", Report=sheet)
    assert [f.node for f in findings.by_hand(used)] == ["Share"]
    spare = small.load(tmp_path / "b", Report=sheet, Share_2=small.NOTES["Share"])      # no number is counted by it
    assert not spare.problems and [f.node for f in findings.by_hand(spare)] == ["Share"]


def test_an_old_value_of_a_figure_is_out_of_date_and_a_recent_one_is_not(tmp_path):
    old = small.load(tmp_path / "a", Sold=small.NOTES["Sold"].replace("as_of: 2026-09-30", "as_of: 2026-06-30"))
    assert [f.node for f in findings.stale(old)] == ["Sold"]
    assert findings.stale(small.load(tmp_path / "b")) == []


def test_a_measure_no_program_is_known_to_read_is_a_question_for_the_agenda(tmp_path):
    check = findings.start(small.load(tmp_path / "a", Ledger=small.without("Ledger", "reach")), "Selling")
    assert check.agenda == ("nobody has said how a program could read Ledger",) and check.before == () and check.clear
    whole = findings.start(small.load(tmp_path / "b"), "Selling")
    assert whole.clear and whole.agenda == () and whole.before == ()


def test_the_table_counts_the_examples_it_gives(tmp_path):
    m = small.load(tmp_path, Sell__through=small.NOTES["Sell-through"].replace("reported: 75.0", "reported: 60.0"))
    text = cli.summary(m)
    assert "One of them, in the words the code gives them." in text and "Three of them" not in text
    assert "1 more question was closed as not applying, 0 of them on a note no team has confirmed." in text


def test_a_map_with_no_number_still_builds(tmp_path):
    m = small.load(tmp_path, Sell__through=None, Share=None, Sell_more=None)
    assert not m.problems and m.kpis == []
    assert any(path.name == "index.html" for path in cli.built(m))


def test_a_readme_that_lost_its_markers_fails_the_build_and_one_that_has_them_does_not(tmp_path, monkeypatch):
    whole = cli.README.read_text(encoding="utf-8")
    broken = tmp_path / "README.md"
    broken.write_text(whole.replace("<!-- found:start -->", ""), encoding="utf-8")
    monkeypatch.setattr(cli, "README", broken)
    with pytest.raises(SystemExit):
        cli.built(model.load())
    broken.write_text(whole, encoding="utf-8")
    assert cli.built(model.load())[broken] == whole


def test_a_figure_that_is_no_input_still_shows_the_work_that_moves_it(tmp_path):
    calls = small.NOTES["Calls"].replace("owned_by", 'moved_by:\n  - "[[Selling]]"\nowned_by')
    m = small.load(tmp_path / "a", Calls=calls)
    asked = [a["q"] for a in page.data(m)["nodes"]["Calls"]["panel"]["answers"]]
    assert "What it is moved by" in asked
    plain = [a["q"] for a in page.data(small.load(tmp_path / "b"))["nodes"]["Calls"]["panel"]["answers"]]
    assert "What it is moved by" not in plain


def test_the_walk_says_how_many_of_its_questions_the_picture_draws(tmp_path):
    m = small.load(tmp_path / "a", Team_A=small.without("Team A", "skills"), Sold=small.without("Sold", "kept_in"))
    text = walk.text(m, "Sell-through")
    assert "2 questions on this walk have no answer" in text and "1 of them is drawn above with a question mark" in text
    assert "drawn above" not in walk.text(small.load(tmp_path / "b"), "Sell-through")


def test_a_calculation_says_which_figure_each_name_stands_for(tmp_path):
    m = small.load(tmp_path)
    assert ["Where", "sold is Sold and made is Made"] in page.data(m)["nodes"]["Share"]["panel"]["facts"]


def test_a_self_dependency_does_not_hang_the_walk(tmp_path):
    selling = small.NOTES["Selling"].replace("written_in", 'depends_on:\n  - "[[Selling]]"\nwritten_in')
    m = small.load(tmp_path, Selling=selling)
    assert walk.ladder(m, "Sell-through").has("Selling") and walk.rests(m)["Selling"] == ["Sell-through"]
