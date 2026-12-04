"""Plain-language help shown on every page ("How to read this page") and the glossary in the sidebar.

Each guide answers three questions in a few short lines: what the page shows, how to use it, and what to look
for. Keyed by the page file's name (views/<key>.py).
"""

GUIDES: dict[str, dict] = {
    "briefing": {
        "what": "The whole project in five minutes: the problem, proof the control works, what it protected, "
                "where risk sits, time saved, how AI is kept safe, and what it would take to run for real.",
        "how": ["Turn on **Walk-through mode** to show one question at a time, with Next and Back.",
                "Each section starts with a one-line answer; open the small panels under it for detail.",
                "Use the arrow links to jump to the page that does the work."],
        "look": ["**0 critical records in production**: the control's main promise.",
                 "**156 of 156** planted problems caught, **0** false alarms.",
                 "One client and one issue cause over a third of all exceptions."],
    },
    "plan": {
        "what": "How these controls would be brought into a real team without disrupting month-end.",
        "how": ["Read the three phases left to right: learn, add controls, scale.",
                "The table under **Who owns what** shows who does, approves, advises and is told.",
                "Each working principle links to the page that shows it."],
        "look": ["Nothing changes in production in the first 30 days.",
                 "Success is measured with numbers a manager can track every month."],
    },
    "home": {
        "what": "Every file for every client and month on one board, with what arrived, passed, was held or is missing.",
        "how": ["Click any tile on the board to see that file's checks and decision.",
                "Further down, pick a client and month for a short AI briefing."],
        "look": ["Magenta tiles are held files: nothing from them loaded.",
                 "Pale tiles loaded, but some records were held back for correction."],
    },
    "executive": {
        "what": "One page for leadership: where the month stands, what is at risk, and the decisions needed.",
        "how": ["Slide to a month; the arrows compare it with the month before.",
                "Download the summary to share it."],
        "look": ["**Ceded exposure not yet loaded**: money waiting on a client resend.",
                 "**Decisions needed**: items only a manager can close."],
    },
    "role": {
        "what": "Every responsibility and requirement in the job posting, each linked to the page that does it.",
        "how": ["Click a link to see that responsibility working."],
        "look": ["Every line of the posting has a working page, not just a description."],
    },
    "intake": {
        "what": "Step 1: every file is logged before anyone opens it, with a fingerprint (SHA-256 hash) so a "
                "renamed duplicate is still caught.",
        "how": ["Read the timeline: each dot is a file, the line is its due date (10th of the next month).",
                "**Try it**: upload a client file and watch it get logged, matched and checked."],
        "look": ["Files to the right of their due date are late.",
                 "The **Missing files** table lists files that never came."],
    },
    "mapping": {
        "what": "Step 2: four clients send four different layouts; one configuration entry per client turns each "
                "into the same standard format.",
        "how": ["Pick a client to see its raw file next to the standard format.",
                "Onboard a new client: upload a sample and let the mapping assistant suggest each field."],
        "look": ["Adding a client is configuration, not new code.",
                 "The assistant's confidence for each field, and anything it could not map."],
    },
    "rules": {
        "what": "Step 3: the 31 checks. 23 run on every record (each is one SQL query that returns the bad rows); "
                "8 run on whole files.",
        "how": ["Pick a check to read its SQL and see the records it flagged.",
                "Use the **Rule workbench** to draft a new rule and run it safely (read-only)."],
        "look": ["**Critical** checks hold a record back; **warnings** load it and list it for the client."],
    },
    "recon": {
        "what": "Step 4: numbers must agree before anything loads: with the client's own totals, with last month, "
                "and across files.",
        "how": ["Use the tabs: control totals, the inforce roll-forward, premiums against the treaty rate, claims "
                "against the amount ceded."],
        "look": ["A roll-forward that does not tie out: policies appeared or vanished without a reason.",
                 "Premiums far from the treaty rate."],
    },
    "exceptions": {
        "what": "Step 5: everything the checks flagged, where it concentrates, and whether it keeps coming back.",
        "how": ["Filter by client, month, file and severity at the top.",
                "Start with the Pareto chart and the client heat map.",
                "Type a policy number to see its full history across months.",
                "Run AI triage for a likely root cause; track each case to closure."],
        "look": ["The Pareto chart: a few checks usually cause most of the exceptions.",
                 "**Recurring issues**: the same problem two months running needs a decision, not another fix."],
    },
    "followup": {
        "what": "Step 6: the email to each client, drafted from the exceptions, with the Excel report attached.",
        "how": ["Pick a client and month; choose a tone; edit; download."],
        "look": ["Every request names the exact file, records and what to fix, so the client can act on it."],
    },
    "gate": {
        "what": "Step 7: the decision to load. A file is held if a file check fails or too many rows fail; "
                "otherwise clean rows load and only bad rows wait.",
        "how": ["Move the **what-if** sliders to see which files would change decision before changing a limit."],
        "look": ["How many files flip between Load and Hold as the limit moves.",
                 "Lineage: where each production record came from."],
    },
    "scorecards": {
        "what": "A quality score for each client and month, from four equal parts: records passing critical checks, "
                "control totals agreeing, on time, and loaded.",
        "how": ["Hover a cell for the score; pick a client and month to see which part pulled it down.",
                "Download this run's data for the Power BI report."],
        "look": ["A low part tells you what to raise with that client."],
    },
    "trends": {
        "what": "Checks catch bad records; this page catches a bad month, by comparing each client with its own "
                "last month.",
        "how": ["Each flag says what moved, by how much, and the question to ask the client."],
        "look": ["Sudden jumps in lapses, volume or premium: real, or a problem with the extract?"],
    },
    "ask_data": {
        "what": "Ask a question in plain English; the assistant writes SQL, shows it, and runs it read-only.",
        "how": ["Type a question or click an example; edit the SQL if you like and run it again."],
        "look": ["The SQL is always shown, so the answer can be checked."],
    },
    "ask_runbook": {
        "what": "Ask how to do something; the answer comes only from the team's runbook and rule catalogue, "
                "with each source cited.",
        "how": ["Type a question; open the cited passages to check the answer."],
        "look": ["Every sentence of the answer points to a passage you can read."],
    },
    "architecture": {
        "what": "How this would run on a Microsoft stack: SQL Server, Azure Data Factory or Fabric, Power BI and "
                "Azure OpenAI.",
        "how": ["Read the diagram top to bottom, then the table of what maps to what."],
        "look": ["Every box already exists in the repository as code or a template."],
    },
    "automation": {
        "what": "What the pipeline does that would otherwise be done by hand, and the time it saves.",
        "how": ["Change the minutes per step to your own estimates; the savings update."],
        "look": ["Time moves from copying and checking to investigating real issues."],
    },
    "testing": {
        "what": "Proof the checks work: the test data has known problems planted on purpose, and every run is "
                "scored against that answer key.",
        "how": ["Read planted vs caught by check; see how accurate each AI feature is.",
                "Run the tests yourself; compare a rule change before making it."],
        "look": ["Caught equals planted, and **0 false alarms**.",
                 "AI misses are shown, not hidden."],
    },
    "governance": {
        "what": "What each field means and how sensitive it is, how every record traces to its file, and how AI "
                "use is controlled.",
        "how": ["Read the data dictionary; type a policy number to trace a production record back to its file."],
        "look": ["The audit trail ends at a file hash, so nobody can swap a file unnoticed."],
    },
}

GLOSSARY: dict[str, str] = {
    "Ceding company (cedant)": "The company passing part of its risk to a reinsurer. Here, the four clients sending files.",
    "Retrocession": "Reinsurance for reinsurers: a reinsurer passes part of its own risk on. This is the business "
                    "the files describe.",
    "Treaty": "The contract that says which policies are shared, in what share, and at what rate.",
    "Bordereau": "A periodic file from a client listing the policies, premiums or claims under a treaty.",
    "Inforce file": "The client's list of policies active at month-end.",
    "Billing file": "The premiums the client owes for the month, policy by policy.",
    "Claims file": "Deaths or other claims reported in the month.",
    "Face amount": "The amount the policy pays out.",
    "Ceded amount / retro share": "The part of the face amount passed on under the treaty.",
    "Net amount at risk (NAR)": "What would actually be paid on a claim, after any reserve. Drives premiums.",
    "Roll-forward": "Last month's policies, minus exits (lapses, claims), plus entries (new business), should equal "
                    "this month's. If not, something is missing or extra.",
    "Lapse": "A policy that ended because premiums stopped.",
    "Control total": "The count and sum the client puts in the file's trailer, so the receiver can prove nothing "
                     "was lost or cut off.",
    "Critical check": "A failure that holds the record back from production until the client corrects it.",
    "Warning": "A failure that still loads the record, and is listed for the client to confirm.",
    "Gate": "The decision point before production: load the file, load it without its bad records, or hold it.",
    "Held file": "A file where nothing loads, because a file check failed or too many rows failed.",
    "Held back record": "One bad record kept out of production while the rest of its file loads.",
    "SHA-256 hash": "A fingerprint of a file's exact contents. A renamed copy has the same hash, so duplicates are "
                    "caught.",
    "Exception": "One flagged problem: which file, which record, which check, and why.",
    "Recurring issue": "The same check failing for the same client in two or more months.",
    "Planted problem": "A problem put into the synthetic test files on purpose, with an answer key, to prove the "
                       "checks find it.",
    "False alarm": "A clean record flagged by mistake.",
    "Staging / production": "Staging holds data being checked; production holds data others rely on for billing, "
                            "claims and valuation.",
    "Valuation": "The actuarial calculation of reserves. It needs complete, correct inforce data.",
    "UAT": "User acceptance testing: the business confirms a change works before it goes live.",
    "OSFI": "Canada's regulator of federally regulated insurers and banks.",
    "SSIS / ADF / Fabric": "Microsoft tools that move and transform data on a schedule (SQL Server Integration "
                           "Services, Azure Data Factory, Microsoft Fabric).",
}
