import json
import pathlib
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import scout

NOW = datetime(2026, 12, 13, 6, 30, tzinfo=timezone.utc)


def make(**kw):
    base = dict(
        slug="x", title="X", url="https://make.fun/bounty/x", pot_usd=100.0,
        paid_places=10, entries=99, entry_fee_usd=0.0, category="",
        skills=[], published_at=NOW - timedelta(days=1),
        deadline=NOW + timedelta(days=1),
    )
    base.update(kw)
    return scout.Bounty(**base)


def test_ev_and_odds():
    b = make()
    assert abs(b.random_rank_ev - 1.0) < 1e-9
    assert abs(b.paid_place_odds - 0.10) < 1e-9
    assert abs(b.entries_per_paid_place - 10.0) < 1e-9


def test_fee_subtracted_and_free_filter():
    paid = make(slug="paid", entry_fee_usd=0.5)
    free = make(slug="free")
    assert abs(paid.random_rank_ev - 0.5) < 1e-9
    picked = scout.rank([paid, free], NOW, free_only=True)
    assert [b.slug for b in picked] == ["free"]


def test_dead_and_unopened_filtered():
    dead = make(slug="dead", deadline=NOW - timedelta(hours=1))
    future = make(slug="future", published_at=NOW + timedelta(hours=1))
    live = make(slug="live")
    picked = scout.rank([dead, future, live], NOW)
    assert [b.slug for b in picked] == ["live"]


def test_thin_field_beats_big_pot():
    big_crowded = make(slug="big", pot_usd=1325, entries=88773, paid_places=10)
    small_thin = make(slug="small", pot_usd=100, entries=49, paid_places=50)
    picked = scout.rank([big_crowded, small_thin], NOW)
    assert picked[0].slug == "small"


def test_parse_query():
    opts = scout.parse_query("show me 10 free game bounties closing soon")
    assert opts["free_only"] and opts["keyword"] == "game"
    assert opts["top"] == 10 and opts["max_hours_left"] == 24.0


def test_report_carries_source_timestamp_and_scoring_note():
    b = make()
    assert b.source_url == "https://make.fun/bounty/x"
    report = scout.format_report([b], NOW, fetched_at=NOW)
    assert "source: https://make.fun/bounty/x" in report
    assert "live from make.fun public API, fetched 2026-12-13 06:30 UTC" in report
    assert "EV = prize pot / (entries + 1) - entry fee" in report
    assert "not mock or sample data" in report
    assert "not a guarantee of earnings" in report


def test_empty_report_still_stamps_data():
    report = scout.format_report([], NOW, fetched_at=NOW)
    assert "fetched 2026-12-13 06:30 UTC" in report


def test_answer_includes_transparency_footer():
    report = scout.answer("best bounties", [make(deadline=NOW + timedelta(days=3650))])
    assert "source: https://make.fun/bounty/x" in report
    assert "Data: live from make.fun public API" in report


def test_fixture_page_normalizes():
    page = json.loads((pathlib.Path(__file__).parent / "fixture_competitions.json").read_text())
    bounties = [scout.normalize(it) for it in page["items"]]
    assert bounties and all(b.title for b in bounties)
    report = scout.format_report(scout.rank(bounties, NOW, top=3), NOW)
    assert "EV" in report
