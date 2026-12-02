from datetime import date, datetime
from pathlib import Path

from seo import guard as G
from seo import posts as P
from seo import weekly_report as W
from seo import config as C
from seo.config import TZ
from seo.mailer import build

REPO = Path(__file__).resolve().parents[2]


def row(keys, clicks=0, impressions=0, position=0.0):
    return {"keys": keys, "clicks": clicks, "impressions": impressions, "ctr": 0, "position": position}


# ---- weekly report -------------------------------------------------------------------------
def test_report_dates_respect_data_lag():
    d = W.report_dates(date(2026, 12, 7))
    assert d["end"] == date(2026, 12, 4)
    assert (d["end"] - d["week_start"]).days == 6
    assert (d["end"] - d["chart_start"]).days == 89


def test_fill_daily_adds_zero_days():
    rows = [row(["2026-12-02"], 3, 40)]
    out = W.fill_daily(rows, date(2026, 12, 1), date(2026, 12, 3))
    assert out == [(date(2026, 12, 1), 0, 0), (date(2026, 12, 2), 3, 40), (date(2026, 12, 3), 0, 0)]


def test_totals_weights_position_by_impressions():
    t = W.totals([row(["a"], 1, 10, 5.0), row(["b"], 1, 30, 15.0)])
    assert t["clicks"] == 2 and t["impressions"] == 40
    assert abs(t["position"] - 12.5) < 1e-9


def test_post_ideas_window_floor_and_cannibalization():
    S = C.SITE_URL
    rows = [
        row(["query one", S + "/"], impressions=50, position=9.2),
        row(["query one", S + "/x.html"], impressions=12, position=14.0),
        row(["too high", S + "/x.html"], impressions=80, position=3.0),
        row(["too low", S + "/y.html"], impressions=20, position=21.0),
        row(["tiny", S + "/"], impressions=2, position=12.0),
        row(["query two", S + "/z.html"], impressions=70, position=19.9),
    ]
    ideas = W.post_ideas(rows)
    assert [r["keys"][0] for r in ideas] == ["query two", "query one"]
    assert ideas[1]["keys"][1] == S + "/" and ideas[1]["competing_pages"] == 2
    assert "compete" in W.idea_action(ideas[1]) and "section" in W.idea_action(ideas[0])


def test_ctr_fixes():
    rows = [row(["a", "/p"], clicks=0, impressions=100, position=3.0),
            row(["b", "/p"], clicks=10, impressions=100, position=3.0),
            row(["c", "/p"], clicks=0, impressions=100, position=9.0)]
    assert [r["keys"][0] for r in W.ctr_fixes(rows)] == ["a"]


def test_top_queries_sorted_by_clicks_then_impressions():
    rows = [row(["a"], 0, 100), row(["b"], 2, 5), row(["c"], 0, 300)]
    assert [r["keys"][0] for r in W.top_queries(rows)] == ["b", "c", "a"]


def test_pct_change():
    assert W.pct_change(0, 0) == "flat" and W.pct_change(5, 0) == "new" and W.pct_change(15, 10) == "+50%"


def test_email_builds_with_chart_and_no_data():
    d = W.report_dates(date(2026, 12, 7))
    daily = W.fill_daily([], d["chart_start"], d["end"])
    png = W.chart_png(daily)
    assert png[:4] == b"\x89PNG"
    zero = W.totals([])
    subject, html, text = W.build_email(date(2026, 12, 7), daily, zero, zero, [], [], [], d)
    assert "cid:chart" in html and "No search data yet" in html
    msg = build(subject, html, text, "me@example.com", ["a@x.com", "b@x.com"], {"chart": png})
    assert "a@x.com, b@x.com" in msg["To"]
    assert any(p.get_content_type() == "image/png" for p in msg.walk())


# ---- pages / index check -------------------------------------------------------------------
def test_real_pages_parse():
    pages = P.all_posts(REPO)
    assert pages, "no content pages found"
    for page in pages:
        assert page.url.startswith(C.SITE_URL + "/")
        assert page.published


def test_due_exactly_seven_days_later():
    p1 = P.Post("a", "u1", "t", date(2026, 11, 19))
    p2 = P.Post("b", "u2", "t", date(2026, 11, 20))
    assert P.due_for_index_check([p1, p2], date(2026, 11, 26)) == [p1]


def test_every_page_is_in_sitemap():
    urls = P.sitemap_urls(REPO / "sitemap.xml")
    for page in P.all_posts(REPO):
        assert page.url.rstrip("/") in urls, f"{page.url} missing from sitemap.xml"


def test_launch_checklist_runs_on_real_pages():
    for page in P.all_posts(REPO):
        checks = {name: ok for name, ok, _ in P.launch_checklist(page, REPO)}
        assert checks["In sitemap.xml"] and checks["Self-referencing canonical"] and checks["Exactly one H1"]


def test_path_normalizing():
    assert P._path_for(C.SITE_URL + "/a.html") == P._path_for("/a") == P._path_for("/a/") == "/a"
    assert P._path_for(C.SITE_URL + "/") == P._path_for("/index.html") == "/"


# ---- guard ---------------------------------------------------------------------------------
def test_guard_periods():
    now = datetime(2026, 12, 7, 9, 0, tzinfo=TZ)
    runs = [{"id": 1, "conclusion": "success", "run_started_at": "2026-12-07T12:10:00Z"},
            {"id": 2, "conclusion": "failure", "run_started_at": "2026-12-07T12:40:00Z"}]
    assert G.already_ran(runs, now, "week", current_id=3)
    assert not G.already_ran(runs, now, "week", current_id=1)          # itself doesn't count
    assert not G.already_ran(runs[1:], now, "day", current_id=3)       # failures don't count
    old = [{"id": 1, "conclusion": "success", "run_started_at": "2026-11-30T12:10:00Z"}]
    assert not G.already_ran(old, now, "week", current_id=3)
    assert G.already_ran(old, now, "month", current_id=3) is False


# ---- topic picker / page refresher ---------------------------------------------------------
def test_topic_pick_prefers_searches_without_a_dedicated_page():
    S = C.SITE_URL
    brand = (C.BRAND_TERMS or ["zzbrand"])[0]
    rows = [
        row(["frameless glass door cost", S + "/"], impressions=40, position=25.0),
        row(["frameless glass door install", S + "/"], impressions=8, position=30.0),
        row(["topic with a page", S + "/some-guide.html"], impressions=90, position=12.0),   # has a page
        row([brand + " near me", S + "/"], impressions=200, position=1.0),                     # brand
        row(["tiny", S + "/"], impressions=1, position=40.0),
    ]
    pick = W.topic_pick(rows)
    assert pick["query"] == "frameless glass door cost" and pick["pages_now"] == ["/"]
    assert "frameless glass door install" in [r["query"] for r in pick["related"]]
    assert W.topic_pick(rows, {"frameless glass door cost"})["query"] == "frameless glass door install"


def test_ranking_drops():
    S = C.SITE_URL + "/"
    prev = [row([S + "a.html"], 10, 200, 6.0), row([S + "b.html"], 5, 100, 8.0), row([S + "c.html"], 1, 20, 9.0),
            row([S + "gone.html"], 3, 80, 9.0), row([S], 9, 500, 5.0)]
    now = [row([S + "a.html"], 9, 190, 10.0),   # position 6 -> 10: flag
           row([S + "b.html"], 5, 95, 8.5),     # fine
           row([S + "c.html"], 0, 2, 30.0),     # too small before to judge
           row([S], 0, 10, 50.0)]               # homepage is not watched
    flagged = sorted(d["url"].rsplit("/", 1)[-1] for d in W.ranking_drops(now, prev))
    assert flagged == ["a.html", "gone.html"]
