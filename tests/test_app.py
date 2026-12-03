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


def test_testing_page_states_the_real_test_counts(request):
    """The Testing page quotes how many tests exist. Hold that text to the suite actually collected."""
    items = request.session.items
    if len(items) < 50:
        pytest.skip("only meaningful when the whole suite is collected")
    app_tests = sum(1 for i in items if i.nodeid.startswith("tests/test_app.py"))
    pbi_tests = sum(1 for i in items if i.nodeid.startswith("tests/test_powerbi.py"))
    text = (Path(__file__).resolve().parents[1] / "app" / "views" / "testing.py").read_text()
    assert f"{len(items)} pytest tests" in text
    assert f"the {len(items) - app_tests - pbi_tests} engine tests" in text
    assert f"the {app_tests} app page tests and {pbi_tests} Power BI checks" in text
