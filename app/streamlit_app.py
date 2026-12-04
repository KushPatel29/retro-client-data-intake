"""Retro Client Data Intake: Streamlit app.  Run:  streamlit run app/streamlit_app.py"""
import streamlit as st

st.set_page_config(page_title="Retro Data Intake", page_icon=":material/fact_check:", layout="wide")

import importlib  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

_LOCAL = (Path(__file__).resolve().parent, Path(__file__).resolve().parents[1] / "src")


@st.cache_resource(show_spinner=False)
def _module_stamps() -> dict:
    return {}


def _reload_changed_modules():
    """Streamlit Community Cloud pulls a new commit into the running server without restarting it. The page
    scripts are re-read, but modules they import (core, retro_intake.*) would stay at the old version and the
    app would mix old and new code. Reload this project's modules whenever their files change."""
    stamps = _module_stamps()
    local = {n: m for n, m in list(sys.modules.items())
             if (n in ("core", "guides") or n.startswith("retro_intake")) and getattr(m, "__spec__", None)
             and getattr(m, "__file__", None) and any(Path(m.__file__).resolve().is_relative_to(d) for d in _LOCAL)}
    now = {n: Path(m.__file__).stat().st_mtime for n, m in local.items()}
    first = not stamps
    changed = [n for n in local if first or stamps.get(n) != now[n]]
    if changed and not (first and len(local) == 0):
        order = sorted(local, key=lambda n: (n == "core", n))  # package modules and guides first, core last
        for _ in range(2):  # twice, so names imported between modules all point at new code
            for n in order:
                importlib.reload(local[n])
    stamps.clear()
    stamps.update(now)


_reload_changed_modules()
import core  # noqa: E402

P = "views/"
pages = {
    "Start here": [
        st.Page(P + "briefing.py", title="Leadership briefing", icon=":material/flag:", default=True),
        st.Page(P + "plan.py", title="90-day roll-out plan", icon=":material/route:"),
    ],
    "Overview": [
        st.Page(P + "home.py", title="Control room", icon=":material/dashboard:"),
        st.Page(P + "executive.py", title="Executive summary", icon=":material/summarize:"),
        st.Page(P + "role.py", title="Role coverage", icon=":material/checklist:"),
    ],
    "Monthly run": [
        st.Page(P + "intake.py", title="1. Intake and file tracking", icon=":material/inbox:"),
        st.Page(P + "mapping.py", title="2. Mapping and onboarding", icon=":material/swap_horiz:"),
        st.Page(P + "rules.py", title="3. Validation rules", icon=":material/rule:"),
        st.Page(P + "recon.py", title="4. Reconciliation", icon=":material/balance:"),
        st.Page(P + "exceptions.py", title="5. Exceptions and root cause", icon=":material/troubleshoot:"),
        st.Page(P + "followup.py", title="6. Client follow-up", icon=":material/mail:"),
        st.Page(P + "gate.py", title="7. Gate and load", icon=":material/rule_settings:"),
    ],
    "Reporting": [
        st.Page(P + "scorecards.py", title="Quality scorecards", icon=":material/monitoring:"),
        st.Page(P + "trends.py", title="Trends and anomalies", icon=":material/trending_up:"),
    ],
    "GenAI assistants": [
        st.Page(P + "ask_data.py", title="Ask the data", icon=":material/chat:"),
        st.Page(P + "ask_runbook.py", title="Ask the runbook", icon=":material/menu_book:"),
    ],
    "Platform": [
        st.Page(P + "architecture.py", title="Architecture and Azure roadmap", icon=":material/cloud:"),
        st.Page(P + "automation.py", title="Automation", icon=":material/bolt:"),
    ],
    "Controls and governance": [
        st.Page(P + "testing.py", title="Testing and UAT", icon=":material/science:"),
        st.Page(P + "governance.py", title="Data governance", icon=":material/shield:"),
    ],
}
nav = st.navigation(pages, expanded=True)
core.current()  # build the quarter once, with the progress message in the main area, not the sidebar

with st.sidebar:
    from guides import GLOSSARY
    with st.popover("Glossary: terms in plain words", icon=":material/menu_book:", width="stretch"):
        find = st.text_input("Search the glossary", placeholder="e.g. roll-forward, treaty, hash", key="gloss_q")
        hits = {t: d for t, d in GLOSSARY.items() if find.lower() in (t + " " + d).lower()}
        if not hits:
            st.caption("No term matches. Try a shorter word.")
        for term, text in hits.items():
            st.markdown(f"**{term}**  \n{text}")
    st.markdown("### Scenario")
    seed0, prof0 = core.scenario()
    profile = st.selectbox("Planted problems", ["baseline", "heavy", "clean"],
                           index=["baseline", "heavy", "clean"].index(prof0),
                           help="baseline: 156 planted problems; heavy: three times the record-level problems; "
                                "clean: no problems at all", key="sb_profile")
    seed = st.number_input("Random seed", value=int(seed0), step=1, help="A new seed builds a new book of policies.", key="sb_seed")
    if st.button("Generate and run", type="primary", width="stretch", key="sb_run"):
        st.session_state["scenario"] = (int(seed), profile)
        st.rerun()
    res = core.current()
    sc = res["score"]
    st.caption(f"{sc['caught']} of {sc['planted']} planted problems caught, {len(sc['false_alarms'])} false alarms.")
    st.divider()
    core.ai_mode_badge()
    st.caption("All data is synthetic. Every client, treaty and person is fictional. A portfolio project by Kush Patel.")

try:
    nav.run()
except Exception as exc:  # a page failed: show a calm message, keep the app usable, keep the detail for the logs
    import logging
    import traceback
    logging.getLogger("retro_intake.app").error("page %s failed\n%s", nav.title, traceback.format_exc())
    st.error(f"This page hit an unexpected problem ({type(exc).__name__}). The rest of the app is unaffected.",
             icon=":material/error:")
    st.caption("The error has been logged. Try **Generate and run** in the sidebar, or open another page.")
    if st.button("Reload this page", icon=":material/refresh:"):
        st.rerun()
