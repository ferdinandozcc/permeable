"""A map of your own: started with `new`, filled in sessions, shown with `page`. None of it touches the example."""
import builtins
import io

import pytest
import small

from permeable import __main__ as cli
from permeable import findings, model, session, walk


class Terminal(io.StringIO):
    def isatty(self):
        return True


def run(*args):
    return cli.main([str(a) for a in args])


def hold(root, lines, team=None, on=None):
    feed = iter(lines)
    rec = session.run(root, team, on, lambda prompt: next(feed, ""), lambda line: None)
    assert next(feed, None) is None, "a typed line was never read"
    return rec


def test_a_new_map_is_empty_and_can_be_walked_at_once(tmp_path, capsys):
    root = tmp_path / "acme"
    assert run("new", root, "--company", "Acme Coffee", "--as-of", "2027-01-11", "--purpose", "Finding out why churn moved.",
               "--number", "Monthly churn", "--number", "Gross margin") == 0
    assert "A map of Acme Coffee" in capsys.readouterr().out
    m = model.load(root)
    assert not m.fatal and m.kpis == ["Gross margin", "Monthly churn"] and len(m.notes) == 2
    assert m.about["company"] == "Acme Coffee" and m.about["fictional"] is False and m.about["purpose"].startswith("Finding out")
    assert sorted(p.name for p in (root / "Templates").glob("*.md")) == sorted(p.name for p in (model.MAP / "Templates").glob("*.md"))
    assert all((root / folder).is_dir() for folder in ("KPIs", "Work", "Teams", "Data", "Figures", "Calculations", "Links"))
    assert all("a kpi needs" in p for p in m.problems) and len(m.problems) == 6      # nothing wrong but what nobody has said yet
    assert len(walk.opens(m)) == 14 and run("--map", root, "walk") == 0 and run("--map", root, "next") == 0
    assert (root / ".gitignore").read_text(encoding="utf-8") == "Sessions/\nDrafts/\n"        # what a team says stays out of a repository


@pytest.mark.parametrize("args", [
    ("--as-of", "11 January"), ("--as-of", "2027-02-30"), ("--as-of", "2027-13-40"), ("--as-of", "2027-01-11", "--number", "a/b"),
    ("--as-of", "2027-01-11", "--number", "Churn", "--number", "churn"),
])
def test_a_map_is_not_started_from_something_unreadable(tmp_path, args, capsys):
    assert run("new", tmp_path / "acme", "--company", "Acme", *args) == 1
    assert not (tmp_path / "acme").exists() and capsys.readouterr().err


def test_a_map_is_not_started_in_a_folder_that_holds_something(tmp_path, capsys):
    (tmp_path / "notes.txt").write_text("mine", encoding="utf-8")
    assert run("new", tmp_path, "--company", "Acme", "--as-of", "2027-01-11") == 1
    assert "is not empty" in capsys.readouterr().err and sorted(p.name for p in tmp_path.iterdir()) == ["notes.txt"]


def test_a_real_companys_map_is_not_started_inside_this_repository(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli.model, "ROOT", tmp_path)                               # stand in for the repository
    assert run("new", tmp_path / "client", "--company", "Acme", "--as-of", "2027-01-11") == 1
    assert "is public" in capsys.readouterr().err and not (tmp_path / "client").exists()
    assert run("new", tmp_path / "invented", "--company", "Acme", "--as-of", "2027-01-11", "--fictional") == 0
    assert model.load(tmp_path / "invented").about["fictional"] is True


def test_the_session_command_refuses_to_run_without_a_person_at_a_terminal(tmp_path, monkeypatch, capsys):
    root = small.write(tmp_path, {**small.NOTES, "Selling": small.without("Selling", "confirmed_by", "confirmed_on")})
    before = {p.name: p.read_text(encoding="utf-8") for p in root.glob("*.md")}
    monkeypatch.setattr("sys.stdin", io.StringIO("Team A lead\n"))                 # a pipe, not a person
    assert run("--map", root, "session", "--team", "Team A") == 1
    assert "by a person at a terminal" in capsys.readouterr().err
    assert {p.name: p.read_text(encoding="utf-8") for p in root.glob("*.md")} == before and not (root / "Sessions").exists()
    monkeypatch.setattr("sys.stdin", Terminal())
    assert run("session", "--team", "Team A") == 1 and "Say which with --map" in capsys.readouterr().err
    typed = iter(["Team A lead"])
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(typed, "no"))
    assert run("--map", root, "session", "--team", "Team A") == 0
    assert model.load(root).standing("Selling") == "confirmed" and "1 note confirmed" in capsys.readouterr().out
    assert run("--map", root, "session", "--team", "Team Z") == 1 and "No team in the map is called Team Z" in capsys.readouterr().err


def test_the_end_of_what_is_typed_reads_as_stop(monkeypatch):
    def ended(prompt=""):
        raise EOFError

    monkeypatch.setattr(builtins, "input", ended)
    assert cli._ask("  > ") == session.STOP


def test_the_sheet_command(tmp_path, capsys):
    root = small.write(tmp_path, small.NOTES)
    assert run("--map", root, "sheet", "--team", "Team A", "--number", "sell-through") == 0
    assert "# Session sheet for Team A" in capsys.readouterr().out
    assert run("--map", root, "sheet", "--team", "Team B") == 1 and "No team in the map" in capsys.readouterr().err


def test_the_page_of_a_real_map_does_not_call_itself_a_demo(tmp_path, capsys):
    real = small.write(tmp_path / "real", {**small.NOTES, "About": small.NOTES["About"].replace("fictional: true", "fictional: false")})
    assert run("--map", real, "page") == 0
    html = (tmp_path / "real.html").read_text(encoding="utf-8")
    assert not any(word in html for word in ("Demo with", "Ferdinando", "ferdinandozcc.github.io", "og:image", "twitter:card",
                                             "The company shown is fictional", "Fictional company.", "Testco is a fictional"))
    assert '"fictional":false' in html
    assert "<footer>Built with permeable from the map of Testco.</footer>" in html and "This page is as true as the notes" in html
    assert (real / "Canvases" / "Sell-through.canvas").is_file() and "1 canvases" in capsys.readouterr().out
    invented = small.write(tmp_path / "invented", small.NOTES)
    assert run("--map", invented, "page", "--out", tmp_path / "out.html") == 0
    html = (tmp_path / "out.html").read_text(encoding="utf-8")
    assert "Testco is a fictional company." in html and "<footer>Demo with fictional data. Ferdinando ZCC</footer>" in html
    assert run("page") == 1 and "for a map of your own" in capsys.readouterr().err
    assert model.load(real).problems == []                                          # the canvases are not read as notes


def test_from_an_empty_folder_to_a_confirmed_walk_in_one_session_with_the_team(tmp_path, capsys):
    root = tmp_path / "acme"
    run("new", root, "--company", "Acme Coffee", "--as-of", "2027-01-11", "--number", "Monthly churn")
    # Three days later, with the team in the room. The team is not in the map yet and the map describes an earlier day,
    # so the first two lines typed are a yes to each. Then the walk goes back from the number, note by note.
    rec = hold(root, team="Customer Success", on="2027-01-14", lines=[
        "yes", "yes",
        "Accounts lost in the month, as a share of the accounts at its start.", "%", "2", "down",                # the number
        "Board pack", "yes", "Churn calc", "yes", "Customer Success", "customer success", "", "2.4", "2027-01-08",
        "document", "https://acme.example/board",                                                                # Board pack
        "Lost accounts over accounts at the start.", "Lost accounts, Accounts at start", "figure", "figure",    # Churn calc
        "lost, start", "lost / start * 100", "Churn sheet", "yes", "Customer Success",
        "Looks after customers once they have signed.", "CS lead", "#cs", "chat assistant", "renewals", "CRM",  # the team
        "Chief Operating Officer",
        "Accounts paying on the first day of the month.", "CRM accounts", "yes", "Customer Success", "-",        # Accounts at start
        "1250", "accounts", "2026-12-31",
        "sheet", "https://acme.example/churn-sheet",                                                             # Churn sheet
        "Accounts that cancelled in the month.", "CRM accounts", "Customer Success", "Renewal calls", "yes",     # Lost accounts
        "30", "accounts", "2026-12-31",
        "The account records in the CRM.", "Customer Success", "Ask the CS lead.", "nightly",                    # CRM accounts
        "the CRM", "accounts table", "sql",
        "A call to each account a month before it renews.", "Customer Success", "Lost accounts", "-", "30",      # Renewal calls
        "amber", "Calls start late.", "Most of the week for the team.",
        "CS lead", *["same"] * 6])                                                                               # the read back
    m = model.load(root)
    assert m.problems == [] and m.about["as_of"] == "2027-01-14" and walk.opens(m) == [] and rec.left == []
    assert m.gives("Churn calc") == pytest.approx(2.4) and findings.counts(m)["no_match"] == 0
    assert all(m.confirmed(n) for n in m.notes if m.kind(n) not in ("link", "objective")) and len(rec.confirmed) == 7
    assert m.get("Monthly churn", "said_in") == "Sessions/2027-01-14 Customer Success.md" == rec.path
    assert m.said("Monthly churn") == ("Confirmed by the CS lead on 2027-01-14. Typed in a session, and the record is kept in "
                                       "Sessions/2027-01-14 Customer Success.md.")
    assert "The one piece of work behind it that gave a time says it shows after about 4 weeks." in walk.text(m, "Monthly churn")
    assert m.notes["Renewal calls"].first == "A call to each account a month before it renews."
    assert m.get("Renewal calls", "costs") == "Most of the week for the team."
    assert not any(note.first.startswith("Named ") for note in m.notes.values() if m.kind(note.name) != "link")
    assert run("--map", root, "check") == 0 and run("--map", root, "found") == 0 and run("--map", root, "page") == 0
    assert "0 problems" in capsys.readouterr().out and (tmp_path / "acme.html").is_file()
    assert sorted(p.name for p in (root / "Sessions").iterdir()) == ["2027-01-14 Customer Success.md"]


def test_alone_and_with_no_team_named_the_same_questions_are_asked_and_nothing_is_confirmed(tmp_path):
    root = tmp_path / "acme"
    run("new", root, "--company", "Acme Coffee", "--as-of", "2027-01-11", "--number", "Monthly churn")
    rec = hold(root, ["A share of accounts.", "%", "2", "down", "Board pack", "yes", "stop"])
    m = model.load(root)
    assert m.get("Monthly churn", "target") == 2 and m.kind("Board pack") == "link" and rec.confirmed == []
    assert not any(m.confirmed(n) for n in m.notes) and rec.path == "Sessions/2027-01-11 No team.md"
