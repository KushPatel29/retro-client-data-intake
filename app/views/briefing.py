"""Leadership briefing: the five-minute version of the whole app, one question per section."""
import pandas as pd
import plotly.express as px
import streamlit as st

import core

res = core.current()
t, sc = res["summary"], res["score"]

core.header("Leadership briefing",
            "The five-minute version: seven questions a leader would ask, each answered in one line first, from one "
            "quarter of client files run through the full monthly control.")


def compact(x: float) -> str:
    for size, unit in ((1e9, " bn"), (1e6, " m"), (1e3, "k")):
        if abs(x) >= size:
            return f"{x / size:,.2f}{unit}" if unit.strip() in ("bn", "m") else f"{x / size:,.0f}{unit}"
    return f"{x:,.0f}"


def section(n: int, question: str, answer: str):
    """Question, then the answer in one line, so a reader who stops here still has it."""
    st.markdown(f"<div style='margin-top:1.2rem;font-size:.8rem;font-weight:700;letter-spacing:.08em;color:{core.MAG}'>"
                f"{n} OF 7</div>", unsafe_allow_html=True)
    st.subheader(question, anchor=False)
    st.markdown(f"<div style='border-left:4px solid {core.MAG};background:#fbf3f6;padding:.6rem .9rem;"
                f"border-radius:6px;font-size:1.05rem;margin-bottom:.6rem'>{answer}</div>", unsafe_allow_html=True)


def links(*pages):
    cols = st.columns(len(pages))
    for c, (page, label) in zip(cols, pages):
        with c:
            st.page_link(page, label=label, icon=":material/arrow_forward:")


# ---------- numbers, all computed live from this run ----------
clients = core.q("SELECT cedant_id, cedant_name, country, currency, file_format FROM ref_cedant ORDER BY cedant_id")
fs = core.q("SELECT * FROM mart_file_scorecard")
exc = core.q("SELECT * FROM exceptions")
held_files = fs[fs.decision == "HOLD"]
held_rows = int(core.q("""SELECT coalesce(sum(f.row_count), 0) n FROM file_register f JOIN file_decision d USING (file_id)
                          WHERE d.decision = 'HOLD'""").n.iloc[0])
exposure = core.q("""SELECT r.currency, count(*) AS policies, sum(i.face_amount * i.retro_share) AS ceded
                     FROM stg_inforce i JOIN file_decision d USING (file_id) JOIN file_register f USING (file_id)
                     JOIN ref_cedant r ON r.cedant_id = f.cedant_id
                     WHERE d.decision = 'HOLD' AND i.status = 'ACTIVE' AND i.retro_share BETWEEN 0 AND 1
                     GROUP BY 1 ORDER BY 3 DESC""")
premium = core.q("""SELECT b.currency, count(*) AS lines, sum(abs(b.premium)) AS premium
                    FROM stg_billing b JOIN file_decision d USING (file_id)
                    WHERE d.decision = 'HOLD' GROUP BY 1 ORDER BY 3 DESC""")
crit_in_prod = int(core.q("""
    SELECT count(*) n FROM (
        SELECT file_id, row_num FROM prod_inforce UNION ALL SELECT file_id, row_num FROM prod_billing
        UNION ALL SELECT file_id, row_num FROM prod_claims) p
    JOIN (SELECT DISTINCT file_id, row_num FROM exceptions WHERE severity = 'CRITICAL' AND row_num IS NOT NULL) e
    USING (file_id, row_num)""").n.iloc[0])
recurring = core.q("SELECT * FROM mart_recurring_issues")
seconds = float(core.q("SELECT sum(seconds) s FROM run_log").s.iloc[0])
files_n = int(t["files_registered"])
manual_min = sum(s[-1] for s in core.MANUAL_STEPS)
hours_by_hand = manual_min * files_n / 60
hours_review = core.REVIEW_MINUTES_PER_FILE * files_n / 60
em, ea, er = core.ai_evals()
map_right, map_total = int(round(em.score.mean() * 12 * len(em))), 12 * len(em)

core.kpis([(f"{int(t['rows_received']):,}", "records received this quarter"),
           (f"{sc['caught']} / {sc['planted']}", "planted problems caught"),
           (f"{len(sc['false_alarms'])}", "false alarms"),
           (f"{crit_in_prod}", "critical records in production"),
           (f"~{hours_by_hand - hours_review:,.0f} h", "manual work removed per quarter (estimate)")])

held_in_go = int(fs.loc[fs.decision == "GO", "critical_rows"].sum())
lines = []
for _, e in exposure.iterrows():
    lines.append(f"**{e.currency} {compact(e.ceded)}** of ceded face amount on {e.policies:,} active policies")
for _, p in premium.iterrows():
    lines.append(f"**{p.currency} {compact(p.premium)}** of premium on {p.lines:,} billing lines")
top = (exc.groupby(["cedant_id", "rule_name"]).size().reset_index(name="issues")
       .sort_values("issues", ascending=False).head(5))
top["client"] = top.cedant_id.map(core.cname)


def s1():
    section(1, "What problem does this solve?",
            "Client files arrive in many layouts and drive billing, claims and valuation. Each one has to be "
            "<b>accurate, complete and on time</b> before anyone relies on it.")
    c1, c2 = st.columns([1, 1])
    with c1:
        st.markdown(f"- **{len(clients)} clients**, each with **its own layout** ({clients.file_format.nunique()} formats)\n"
                    f"- **{clients.currency.nunique()} currencies**, **{files_n} files**, "
                    f"**{int(t['rows_received']):,} records** this quarter\n"
                    "- Three files a month per client: policies (inforce), premiums (billing), claims")
        with st.expander("Why it matters"):
            st.markdown("A bad record that reaches production becomes a wrong invoice or a wrong reserve, and it is "
                        "far more expensive to unwind than to stop at the door.")
    with c2:
        st.dataframe(clients.rename(columns={"cedant_name": "client (fictional)", "file_format": "layout"})
                     .drop(columns=["cedant_id"]), hide_index=True, width="stretch")
    links(("views/intake.py", "Intake and file tracking"), ("views/mapping.py", "Mapping each client's layout"))


def s2():
    ok = sc["planted"] > 0
    section(2, "Does the control actually work?",
            f"Yes. <b>{sc['caught']} of {sc['planted']}</b> planted problems caught, "
            f"<b>{len(sc['false_alarms'])} false alarms</b>." if ok else
            "Clean scenario: nothing was planted and nothing was raised.")
    c1, c2 = st.columns([2, 3])
    with c1:
        st.markdown(f"- The test files contain **{sc['planted']} problems planted on purpose**, with an answer key\n"
                    f"- **{t['checks']} checks** look for them: 23 on every record, 8 on whole files\n"
                    "- A clean data set must raise nothing")
        with st.expander("What kind of problems?"):
            st.markdown("The kinds real client files contain: missing fields, unreadable dates, duplicates, wrong "
                        "currency, totals that do not tie to the client's control record, and policies that vanish "
                        "from one month to the next. The score is recomputed on every run, and the automated tests "
                        "repeat it on several random seeds, so it is measured, not claimed.")
    with c2:
        dim = exc.groupby("dimension").size().sort_values().reset_index(name="issues")
        if len(dim):
            fig = px.bar(dim, x="issues", y="dimension", orientation="h", text="issues",
                         color_discrete_sequence=[core.NAVY], title="Issues found, by data quality dimension")
            fig.update_layout(height=300, yaxis_title=None, xaxis_title=None)
            fig.update_traces(textposition="outside", cliponaxis=False)
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        else:
            st.success("Clean scenario: no issues planted, none raised.")
    links(("views/rules.py", "The checks, with their SQL"), ("views/testing.py", "Testing and UAT evidence"))


def s3():
    section(3, "What did it protect this quarter?",
            f"<b>{crit_in_prod} records with a critical issue reached production.</b> {t['files_hold']} files and "
            f"{t['rows_held_back']:,} records wait for a client correction.")
    k = st.columns(4)
    k[0].metric("Files loaded", f"{t['files_go']} of {t['files_registered']}")
    k[1].metric("Whole files held for resend", f"{t['files_hold']}", help=f"{held_rows:,} records in those files")
    k[2].metric("Records held back for correction", f"{t['rows_held_back']:,}",
                help=f"Every record that failed a critical check: {held_in_go:,} from files that loaded "
                     f"(the rest of each file loaded), {t['rows_held_back'] - held_in_go:,} inside the files held "
                     "for resend.")
    k[3].metric("Missing or duplicate files caught", f"{t['files_missing'] + t['files_rejected']}")
    if lines:
        st.markdown("**Kept out of production until the client sends a corrected file:**\n\n"
                    + "\n".join(f"- {x}" for x in lines))
    st.caption(f"{crit_in_prod} records with a critical issue reached production. Clean records load; bad records "
               "and untrustworthy files wait, with a request telling the client exactly what to fix.")
    links(("views/gate.py", "Gate and load, with what-if limits"), ("views/executive.py", "Monthly executive summary"))


def s4():
    if len(top):
        lead = top.iloc[0]
        share = 100 * lead.issues / max(len(exc), 1)
        answer = (f"One client, one issue: <b>{lead.rule_name.lower()}</b> at <b>{lead.client}</b> is "
                  f"{share:.0f}% of all exceptions.")
    else:
        answer = "Nowhere: no exceptions in this scenario."
    section(4, "Where is the risk concentrated?", answer)
    c1, c2 = st.columns([3, 2])
    with c1:
        if len(top):
            st.dataframe(top[["client", "rule_name", "issues"]].rename(columns={"rule_name": "issue"}),
                         hide_index=True, width="stretch")
    with c2:
        if len(top):
            st.markdown("- That is **one conversation with one client**, not a data problem everywhere")
        if len(recurring):
            st.markdown(f"- **{len(recurring)} issue(s) repeat** for two or more months: they need a decision "
                        "(fix at the source, or a documented exception), not another manual fix")
    links(("views/exceptions.py", "Exceptions and root cause"), ("views/trends.py", "Trends and anomalies"))


def s5():
    section(5, "What does it save?",
            f"About <b>{hours_by_hand - hours_review:,.0f} hours a quarter</b> of copy-and-check work (an estimate), "
            f"and the whole quarter runs in <b>{seconds:.1f} seconds</b>.")
    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown(f"- By hand: about **{manual_min} minutes per file**, **{hours_by_hand:,.0f} hours** a quarter\n"
                    f"- Automated: a person still reviews each file (about {core.REVIEW_MINUTES_PER_FILE} minutes), "
                    f"**{hours_review:,.0f} hours** a quarter\n"
                    "- The time moves to investigating real issues")
        with st.expander("Which steps, and how the estimate is made"):
            st.markdown("Logging files, reformatting each layout, tying out totals, checking every record, comparing "
                        "with last month and writing the follow-up. Minutes per step are assumptions, not "
                        "measurements from any team; change them on the Automation page.")
    with c2:
        cmp = pd.DataFrame({"approach": ["By hand", "Automated + review"], "hours": [hours_by_hand, hours_review]})
        fig = px.bar(cmp, x="approach", y="hours", text=cmp.hours.map(lambda h: f"{h:,.0f} h"),
                     color="approach", color_discrete_sequence=[core.SLATE, core.NAVY],
                     title="Hours per quarter (estimate)")
        fig.update_layout(height=260, showlegend=False, xaxis_title=None, yaxis_title=None)
        fig.update_traces(textposition="outside", cliponaxis=False)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    links(("views/automation.py", "Automation and time-saved calculator"),)


def s6():
    section(6, "Where is AI used, and how is it kept safe?",
            "AI helps with the slow, judgement-heavy steps. <b>A person approves, and AI never decides what loads.</b>")
    c1, c2 = st.columns([2, 3])
    with c1:
        st.markdown("Used for: mapping a new client's layout, plain-English questions, runbook search, likely root "
                    "causes and client email drafts. Measured every run on labelled tests (right / asked):")
        m = st.columns(3)
        m[0].metric("Mapping fields", f"{map_right}/{map_total}")
        m[1].metric("Data questions", f"{int(ea.correct.sum())}/{len(ea)}")
        m[2].metric("Runbook, top 3", f"{int(er['top 3'].sum())}/{len(er)}")
    with c2:
        core.guardrails(["AI suggests; a person reviews and approves. AI never decides what loads to production.",
                         "Only table and column names go to the model, never client records.",
                         "Generated SQL runs read-only: one SELECT, a row limit, no external access.",
                         "Every AI action is written to an audit log; misses are shown, not hidden.",
                         "Every feature has a transparent offline method, so the process never depends on a model."])
    links(("views/ask_data.py", "Try: ask the data"), ("views/governance.py", "AI use register and audit log"))


def s7():
    section(7, "What would it take to run this for real?",
            "Three phases on the tools a team already runs. <b>Nothing changes in production without testing and "
            "sign-off.</b>")
    c = st.columns(3)
    for col, (when, what) in zip(c, [("Days 1 to 30", "Learn the monthly cycle and baseline it; change nothing"),
                                      ("Days 31 to 60", "Add controls around the existing SSIS, ADF or Fabric "
                                                        "loads; pilot with one or two clients"),
                                      ("Days 61 to 90", "Every client on controls; a Power BI quality scorecard; "
                                                        "a runbook anyone can follow")]):
        with col.container(border=True):
            st.markdown(f"**{when}**  \n{what}")
    links(("views/plan.py", "90-day roll-out plan"), ("views/architecture.py", "Architecture and Azure roadmap"))


SECTIONS = [(s1, "1 · Problem"), (s2, "2 · Does it work?"), (s3, "3 · Protected"), (s4, "4 · Risk"),
            (s5, "5 · Time saved"), (s6, "6 · AI, safely"), (s7, "7 · Next steps")]

walk = st.toggle("Walk-through mode: one question at a time", key="brief_walk",
                 help="For presenting: shows one section at a time with Back and Next.")
if walk:
    labels = [lab for _, lab in SECTIONS]
    if st.session_state.get("brief_step") not in labels:
        st.session_state["brief_step"] = labels[0]

    def _move(d):
        i = labels.index(st.session_state["brief_step"])
        st.session_state["brief_step"] = labels[max(0, min(len(labels) - 1, i + d))]

    st.segmented_control("Section", labels, key="brief_step", label_visibility="collapsed", required=True)
    i = labels.index(st.session_state["brief_step"])
    SECTIONS[i][0]()
    b, _, n = st.columns([1, 4, 1])
    b.button("‹ Back", on_click=_move, args=(-1,), disabled=i == 0, width="stretch")
    n.button("Next ›", on_click=_move, args=(1,), disabled=i == len(labels) - 1, width="stretch", type="primary")
else:
    for fn, _lab in SECTIONS:
        fn()

# ---------- discussion ----------
st.divider()
st.subheader("Questions worth discussing", anchor=False)
QUESTIONS = [
    "Where does most of the manual effort in client intake go today, and which clients cause the most rework?",
    "When a file has problems, should the whole file wait, or only the bad records? Where should that limit sit?",
    "How much notice do clients give before changing a layout, and is that written into the data specification?",
    "Who signs off a load today, and what evidence would internal or external auditors want to see?",
    "Where would AI genuinely help this team, and where should it stay out?",
]
for i, qn in enumerate(QUESTIONS, 1):
    st.markdown(f"{i}. {qn}")
st.page_link("views/gate.py", label="Explore question 2 live with the what-if sliders", icon=":material/tune:")

# ---------- download ----------
brief = [
    "# Retro client data intake: leadership briefing",
    "",
    f"_Synthetic data; every client is fictional. Portfolio project by Kush Patel. Scenario: {core.scenario()[1]}, "
    f"seed {core.scenario()[0]}._",
    "",
    "## At a glance",
    f"- {int(t['rows_received']):,} records in {files_n} files from {len(clients)} clients "
    f"({clients.file_format.nunique()} layouts, {clients.currency.nunique()} currencies)",
    f"- {sc['caught']} of {sc['planted']} planted problems caught by {t['checks']} checks; "
    f"{len(sc['false_alarms'])} false alarms",
    f"- {t['files_go']} of {t['files_registered']} files loaded; {t['files_hold']} held for resend; "
    f"{t['rows_held_back']:,} records held back for correction; {crit_in_prod} critical records in production",
    *[f"- Kept out of production until corrected: {x.replace('**', '')}" for x in lines],
    f"- Estimated manual work removed: about {hours_by_hand - hours_review:,.0f} hours per quarter "
    f"(assumption: {manual_min} min per file by hand, {core.REVIEW_MINUTES_PER_FILE} min review)",
    f"- AI accuracy on labelled tests: mapping {map_right}/{map_total}, data questions {int(ea.correct.sum())}/{len(ea)}, "
    f"runbook top-3 {int(er['top 3'].sum())}/{len(er)}; AI never decides what loads",
    "",
    "## Questions worth discussing",
    *[f"{i}. {qn}" for i, qn in enumerate(QUESTIONS, 1)],
    "",
    "Live app: https://retro-intake-kp.streamlit.app",
]
st.download_button("Download this briefing (.md)", "\n".join(brief) + "\n", file_name="leadership_briefing.md",
                   icon=":material/download:")
