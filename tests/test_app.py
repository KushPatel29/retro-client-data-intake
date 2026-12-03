"""Smoke test: every page of the Streamlit app runs without an error."""
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
st_testing = pytest.importorskip("streamlit.testing.v1")

PAGES = ["briefing", "plan", "home", "executive", "trends", "architecture", "automation", "role", "intake", "mapping", "rules", "recon", "exceptions", "followup", "gate",
         "scorecards", "ask_data", "ask_runbook", "testing", "governance"]


@pytest.fixture(scope="module")
def app():
    at = st_testing.AppTest.from_file(str(APP / "streamlit_app.py"), default_timeout=300)
    at.run()
    return at


@pytest.mark.parametrize("page", PAGES)
def test_page_runs(app, page):
    app.switch_page(f"views/{page}.py")
    app.run()
    assert not app.exception, [e.value for e in app.exception]


def test_briefing_is_the_landing_page_and_shows_no_critical_records_in_production(app):
    app.switch_page("views/briefing.py")
    app.run()
    assert app.title[0].value == "Leadership briefing"
    text = " ".join(m.value for m in app.markdown)
    assert "0 records with a critical issue reached production" in text
