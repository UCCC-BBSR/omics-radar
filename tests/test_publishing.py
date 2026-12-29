from datetime import date

from omics_radar.database import (
    create_article,
    get_report_entries,
    initialize_database,
    save_published_report,
    update_article,
)
from omics_radar.publishing import LOGO, build_site, render_preview


def test_publish_builds_site_and_snapshots_article(tmp_path):
    database = tmp_path / "radar.duckdb"
    output = tmp_path / "docs"
    initialize_database(database)
    article_id = create_article(
        database,
        title="New cancer atlas",
        summary="Researchers present a new atlas.",
        date_added=date(2026, 7, 12),
        url="https://example.org/atlas",
        primary_category="Cancer Research",
        tags=("atlas", "single-cell"),
    )
    report_id = save_published_report(
        database,
        slug="2026-07",
        title="July 2026",
        period_start=date(2026, 7, 1),
        period_end=date(2026, 7, 31),
        article_ids=[article_id],
    )

    update_article(database, article_id, title="Working copy changed")
    assert get_report_entries(database, report_id)[0]["title"] == "New cancer atlas"

    written = build_site(database, output, base_url="https://uccc-bbsr.github.io/omics-radar/")
    assert output / "index.html" in written
    assert (output / "archive.html").exists()
    assert (output / "feed.xml").exists()
    assert (output / ".nojekyll").exists()
    issue = (output / "reports" / "2026-07.html").read_text()
    assert "New cancer atlas" in issue
    assert "Working copy changed" not in issue
    assert "Cancer Research" in issue
    assert "Added July" not in issue
    assert "../assets/styles.css" in issue
    assert (output / "assets" / LOGO.name).read_bytes() == LOGO.read_bytes()
    assert 'src="../assets/omics-radar.svg"' in issue
    for page in ("index.html", "archive.html"):
        assert 'src="assets/omics-radar.svg"' in (output / page).read_text()


def test_preview_embeds_logo():
    preview = render_preview(title="July", period_start=date(2026, 7, 1),
                             period_end=date(2026, 7, 31), entries=[])
    assert 'src="data:image/svg+xml;base64,' in preview
    assert 'alt="BBSR Omics Radar"' in preview


def test_republishing_slug_replaces_snapshot(tmp_path):
    database = tmp_path / "radar.duckdb"
    initialize_database(database)
    first = create_article(
        database,
        title="First",
        summary="First summary",
        date_added=date(2026, 7, 1),
        url="https://example.org/first",
    )
    second = create_article(
        database,
        title="Second",
        summary="Second summary",
        date_added=date(2026, 7, 2),
        url="https://example.org/second",
    )
    report_id = save_published_report(
        database,
        slug="2026-07",
        title="July",
        period_start=date(2026, 7, 1),
        period_end=date(2026, 7, 31),
        article_ids=[first],
    )
    replaced_id = save_published_report(
        database,
        slug="2026-07",
        title="July revised",
        period_start=date(2026, 7, 1),
        period_end=date(2026, 7, 31),
        article_ids=[second],
    )
    entries = get_report_entries(database, report_id)
    assert replaced_id == report_id
    assert [entry["title"] for entry in entries] == ["Second"]


def test_editorial_section_order_and_legacy_categories():
    from omics_radar.publishing import render_issue_body

    def entry(title, category):
        return dict(title=title, summary="Summary", url="https://example.org/" + title,
                    primary_category=category, tags=[])

    report = dict(title="November", period_start=date(2026, 11, 1),
                  period_end=date(2026, 11, 30))
    body = render_issue_body(report, [
        entry("software-one", "Software & Workflow Updates"),
        entry("spatial", "Single-Cell & Spatial Omics"),
        entry("cancer", "Cancer & Translational Research"),
        entry("software-two", "Software & Workflow Updates"),
        entry("legacy", "Other"),
    ])
    assert body.index("cancer</a>") < body.index("spatial</a>") < body.index("software-one</a>")
    assert body.index("software-one</a>") < body.index("software-two</a>")
    assert body.count('class="category"') == 4
    assert '>Other</h2>' in body
    # An entirely historical issue retains the supplied section order.
    legacy = render_issue_body(report, [entry("tools", "Software & Tools"),
                                        entry("old-cancer", "Cancer Research")])
    assert legacy.index("Software &amp; Tools") < legacy.index("Cancer Research")
