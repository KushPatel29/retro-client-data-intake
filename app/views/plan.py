"""Roll-out plan and ways of working: how these controls would be brought into a real team, and how the work is run."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core

core.header("Roll-out plan and ways of working",
            "A proposal for bringing these controls into a working data integration team without disrupting the monthly "
            "cycle: what happens in the first 90 days, who owns what, how success is measured, and the principles "
            "behind the work. It is a starting point to adapt to the team's own stack, clients and priorities.")

st.subheader("First 90 days", anchor=False)
PHASES = [
    ("Days 1 to 30", "Learn and baseline", 0, 30,
     ["Shadow a full monthly cycle end to end, from file arrival to load and client follow-up",
      "Document each client's layout, due dates, known issues and contacts in a data specification",
      "Baseline the numbers: files late, files resent, rework hours, issues found after load",
      "Change nothing in production; agree priorities with the manager"],
     "Current process documented; baseline agreed"),
    ("Days 31 to 60", "Add controls around what exists", 30, 60,
     ["Add control-total and record-count checks to the existing SSIS, ADF or Fabric loads",
      "Turn the most frequent manual checks into SQL validation rules with an exception table",
      "Pilot the exception report and client follow-up with one or two clients",
      "Automate file logging and archiving with PowerShell; test every change in UAT first"],
     "Pilot clients: issues caught before load, not after"),
    ("Days 61 to 90", "Scale and report", 60, 90,
     ["Extend the rules to every client; hold a file only when its controls fail",
      "Publish a data quality scorecard in Power BI for Client Administration and leadership",
      "Write the runbook so anyone on the team can run the month",
      "Propose AI pilots (mapping a new client, drafting follow-ups) for governance review"],
     "All clients on controls; monthly scorecard reviewed"),
]
fig = go.Figure()
for i, (when, name, a, b, *_rest) in enumerate(PHASES):
    fig.add_trace(go.Bar(x=[b - a], y=[name], base=[a], orientation="h", marker_color=[core.NAVY, core.NAVY2, core.MAG][i],
                         text=f"{when}: {name}", textposition="inside", insidetextanchor="middle",
                         textfont=dict(color="white"), hoverinfo="skip"))
fig.update_layout(height=170, showlegend=False, barmode="overlay", margin=dict(l=10, r=10, t=10, b=10),
                  xaxis=dict(range=[0, 90], tickvals=[0, 30, 60, 90], ticktext=["Day 1", "Day 30", "Day 60", "Day 90"]),
                  yaxis=dict(visible=False, autorange="reversed"))
st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "staticPlot": True})
cols = st.columns(3)
for c, (when, name, _a, _b, acts, done) in zip(cols, PHASES):
    with c.container(border=True):
        st.markdown(f"**{when}: {name}**")
        st.markdown("\n".join(f"- {x}" for x in acts))
        st.markdown(f"<span class='pill go'>Done when</span> <span class='note'>{done}</span>", unsafe_allow_html=True)

st.subheader("Who owns what", anchor=False)
st.caption("R = responsible, A = accountable, C = consulted, I = informed. A proposal to agree with the team.")
raci = pd.DataFrame([
    ("Receive, log and archive client files", "R", "A", "I", "", ""),
    ("Map a new client layout and write its data specification", "R", "A", "C", "C", ""),
    ("Run validation and reconciliation", "R", "A", "I", "", ""),
    ("Decide to hold a file or load it", "R", "A", "I", "I", ""),
    ("Contact the client about corrections", "C", "I", "R", "", ""),
    ("Agree a documented exception for a recurring issue", "C", "A", "R", "", "C"),
    ("Change a pipeline, rule or system", "R", "A", "I", "C", ""),
    ("Use loaded data for billing, claims and valuation", "I", "I", "C", "", "R"),
], columns=["activity", "Data Integration Analyst", "Data / IT manager", "Client Administration", "IT",
            "Actuarial and Finance"])
st.dataframe(raci, hide_index=True, width="stretch")

st.subheader("How success is measured", anchor=False)
res = core.current()
fs = core.q("SELECT * FROM mart_file_scorecard WHERE decision <> 'REJECTED'")
received = fs[fs.decision != "MISSING"]
on_time = 100 * (received.days_late == 0).mean() if len(received) else 0
first_time = 100 * (fs.decision == "GO").mean() if len(fs) else 0
rec = len(core.q("SELECT * FROM mart_recurring_issues"))
st.dataframe(pd.DataFrame([
    ("Files received on time", f"{on_time:.0f}%", "Up", "Earlier files leave more time to check before the cut-off"),
    ("Files loaded first time, no resend", f"{first_time:.0f}%", "Up", "Fewer resends, less rework for clients and the team"),
    ("Critical issues found after load", "0", "Stay at 0", "The control's main promise"),
    ("Issues repeating two or more months", f"{rec}", "Down", "Problems fixed at the source, not every month"),
    ("Days from file receipt to load", "Baseline first", "Down", "Data ready sooner for billing and valuation"),
    ("Manual hours per month", "Baseline first", "Down", "Time moved to investigation and improvement"),
], columns=["measure", "in this demo", "target direction", "why it matters"]), hide_index=True, width="stretch")
st.caption("Measures with a demo value are computed live from this run. The last two need a real team's baseline.")

st.subheader("Working principles", anchor=False)
PRINCIPLES = [
    ("Nothing unchecked reaches production", "Every file passes the gate; clean records load, bad ones wait.",
     "views/gate.py", "Gate and load"),
    ("Accuracy is shown, not claimed", "Planted problems, false alarms and AI misses are all on display.",
     "views/testing.py", "Testing and UAT"),
    ("Fix at the source, not every month", "Recurring issues become a decision with an owner, not a monthly patch.",
     "views/exceptions.py", "Exceptions and root cause"),
    ("Clear, respectful client communication", "Each request says exactly which records, what is wrong and by when.",
     "views/followup.py", "Client follow-up"),
    ("Write it down so anyone can run it", "Data specifications, a runbook, a data dictionary and an audit trail.",
     "views/governance.py", "Data governance"),
    ("AI assists, people decide", "AI drafts and suggests; a person approves; every action is logged.",
     "views/ask_runbook.py", "Ask the runbook"),
]
cols = st.columns(2)
for i, (title, body, page, label) in enumerate(PRINCIPLES):
    with cols[i % 2].container(border=True):
        st.markdown(f"**{title}**  \n<span class='note'>{body}</span>", unsafe_allow_html=True)
        st.page_link(page, label=f"See it: {label}", icon=":material/arrow_forward:")

st.subheader("Risks to the roll-out, and how to handle them", anchor=False)
RISKS = [
    ("Too many false alarms erode trust in the checks", "Tune limits during the pilot; start with critical rules only; "
     "track false alarms as a measure"),
    ("Clients see more requests and push back", "Explain the change at the client review; group requests into one clear "
     "email per file; share the data specification"),
    ("A change breaks a load during month-end", "No changes in the last week before the cut-off; UAT and sign-off first; "
     "keep the old load ready to fall back to"),
    ("The process depends on one person", "Runbook, documented rules in SQL, and a second person trained on each step"),
    ("Personal data in client files", "Least-privilege access, masking outside production, retention schedule, "
     "no client records sent to AI"),
]
st.markdown("| risk | how to handle it |\n|---|---|\n" + "\n".join(f"| {r} | {h} |" for r, h in RISKS))
