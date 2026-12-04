"""Role-specific views for manual reviews, assigned crews and analyst findings."""

from urllib.parse import quote

import streamlit as st


REVIEW_ACTIONS = {
    "pending": {"accept": "Accept", "reject": "Reject"},
    "accepted": {"start": "In progress", "reject": "Reject"},
    "in_progress": {"resolve": "Resolved", "reject": "Reject"},
}
CREW_ACTIONS = {
    "assigned": {"acknowledge": "Accept", "reject": "Reject"},
    "acknowledged": {"start": "In progress", "reject": "Reject"},
    "in_progress": {"resolve": "Resolved", "reject": "Reject"},
}
CREW_STATUS = {"acknowledged": "Accepted", "escalated": "Returned to operator"}
# What the crew found on site (same list as the operator's Case page) and what the control-room reviewer decided.
CREW_OUTCOMES = ["Leak found and repaired", "No leak found", "False positive: billing mistake",
                 "False positive: hot-weather demand", "False positive: copied or viral reports",
                 "Data problem (sensor or feed)", "Other (see note)"]
REVIEW_OUTCOMES = ["Signals look real: send a crew", "False positive: copied or viral reports",
                   "False positive: billing mistake", "False positive: hot-weather demand",
                   "Data problem (sensor or feed)", "Needs more evidence", "Other (see note)"]
FINDINGS = {
    "suspected_loss": "Signals support suspected loss",
    "inconclusive": "Needs more evidence",
    "billing_artifact": "False positive: billing mistake",
    "demand_surge": "False positive: hot-weather demand",
    "duplicate_reports": "False positive: copied or viral reports",
    "data_quality": "Data problem (sensor or feed)",
}


def status_label(status):
    return CREW_STATUS.get(status, status.replace("_", " ").capitalize())


def case_path(case):
    return "/api/cases/" + quote(case["case_id"], safe="")


def _case_summary(case, item):
    st.subheader(item.get("dma_name", case["dma_id"]))
    st.caption(case["case_id"])
    priority, confidence, ownership = st.columns(3)
    priority.metric("Priority", f"{case['priority']:.1f} / 100")
    confidence.metric("Confidence", f"{item['confidence_band'].title()} · {item['confidence']:.2f}" if item else "Unavailable")
    ownership.metric("Case status", status_label(case["status"]))
    st.write(f"**Owner** {case['owner'] or 'Unassigned'}  ·  **Crew** {case['crew_id'] or 'Unassigned'}")
    st.markdown("**Suggested next step**")
    st.write(case["next_step"])
    if case["review_required"]:
        st.warning("This case needs a human check.")
    uncertainty = item.get("caveats", []) + item.get("conflicts", [])
    if uncertainty:
        with st.expander("Uncertainty and conflicting signals", expanded=True):
            for text in uncertainty:
                st.write(text)


def _actions(form_key, actions, button, actor_hint, outcomes=None):
    with st.form(form_key):
        actor = st.text_input("Your name or role", placeholder=actor_hint)
        action = st.radio("Update status", list(actions), format_func=actions.get, horizontal=True)
        outcome = None
        if outcomes and "resolve" in actions:
            outcome = st.selectbox(f"Outcome (saved when you choose {actions['resolve']})", outcomes,
                                   help="Pick a 'False positive' outcome when the alarm turned out not to be a leak.")
        note = st.text_area("Note", placeholder="Include the reason if rejecting.")
        if st.form_submit_button(button, type="primary"):
            if not actor.strip():
                st.error("Enter your name or role to save the decision.")
            else:
                note = note.strip()
                if action == "resolve" and outcome:
                    note = f"Outcome: {outcome}." + (f" {note}" if note else "")
                return {"actor": actor.strip(), "action": action, "note": note}
    return None


class RoleDashboards:
    def __init__(self, *, get, post, flash, when, show_data, show_map, audit_url, crew_ids):
        self.get = get
        self.post = post
        self.flash = flash
        self.when = when
        self.show_data = show_data
        self.show_map = show_map
        self.audit_url = audit_url
        self.crew_ids = crew_ids

    def show(self, view, queue):
        heading, refresh = st.columns([4, 1], vertical_alignment="center")
        heading.header({"Control Room": "Control room review inbox", "Crew": "Crew assignments",
                        "NRW Analyst": "NRW analyst workspace"}[view])
        refresh.button("Refresh tasks", key="refresh_role_dashboard", width="stretch")
        if queue.get("read_only"):
            st.info("Case records and role actions are paused until the database is back.")
            return

        cases = {case["case_id"]: case for case in self.get("/api/cases")}
        items = {item["dma_id"]: item for item in queue["items"]}
        if view == "Control Room":
            self.control_room(cases, items)
        elif view == "Crew":
            self.crew(cases, items)
        else:
            self.analyst(cases, items)

    def control_room(self, cases, items):
        reviews = {r["case_id"]: r for r in self.get("/api/manual-reviews") if r["case_id"] in cases}
        active = {cid for cid, r in reviews.items() if r["status"] in REVIEW_ACTIONS and cases[cid]["status"] != "closed"}
        left, right = st.columns(2)
        left.metric("Open reviews", len(active))
        right.metric("Completed or closed", len(reviews) - len(active))
        if not reviews:
            st.info("Cases flagged for manual review will appear here.")
            return

        if target := st.session_state.pop("next_review_inbox", None):
            st.session_state["review_inbox"] = target
        scope = st.radio("Review inbox", ["Open", "Completed", "All"], horizontal=True, key="review_inbox")
        choices = [cid for cid in cases if cid in reviews and
                   (scope == "All" or (scope == "Open") == (cid in active))]
        if not choices:
            st.info("No review tasks in this view.")
            return

        def review_label(cid):
            case = cases[cid]
            review_state = "Case closed" if case["status"] == "closed" else status_label(reviews[cid]["status"])
            return f"{case['dma_id']} · {review_state} · priority {case['priority']:.1f}"

        cid = st.selectbox("Review task", choices, format_func=review_label, key="review_task")
        case, review = cases[cid], reviews[cid]
        _case_summary(case, items.get(case["dma_id"], {}))
        with st.container(border=True):
            st.subheader(f"Manual review · {status_label(review['status'])}")
            st.caption(f"Requested {self.when(review['requested_at'])} · Reviewer {review['reviewer'] or 'Unassigned'}")
            if review["note"]:
                st.write(review["note"])
            if cid in active:
                update = _actions(f"review_{cid}_{review['revision']}", REVIEW_ACTIONS[review["status"]],
                                  "Save review update", "control-room-1", REVIEW_OUTCOMES)
                if update:
                    result = self.post(case_path(case) + "/manual-review",
                                       {**update, "expected_revision": review["revision"]})
                    if result["status"] not in REVIEW_ACTIONS and scope == "Open":
                        st.session_state["next_review_inbox"] = "Completed"
                    self.flash(f"Manual review saved as {status_label(result['status']).lower()}.")
                    st.rerun()
            elif review["status"] == "resolved" and case["status"] in ("new", "escalated"):
                self._assign(case)
        self._history(case["audit"])

    def _assign(self, case):
        with st.form(f"handoff_{case['case_id']}"):
            st.markdown("**Assign to a crew**")
            actor = st.text_input("Assigning operator", placeholder="control-room-1")
            owner = st.text_input("Who owns it", placeholder="crew_lead_night")
            crew = st.selectbox("Crew to assign", self.crew_ids)
            if st.form_submit_button("Assign to crew"):
                if not actor.strip() or not owner.strip():
                    st.error("Enter the assigning operator and the case owner.")
                    return
                self.post(case_path(case) + "/actions", {
                    "action": "assign", "actor": actor.strip(), "owner": owner.strip(), "crew_id": crew,
                    "expected_status": case["status"],
                })
                self.flash(f"Assignment sent to {crew}.")
                st.rerun()

    def crew(self, cases, items):
        extra = {case["crew_id"] for case in cases.values() if case["crew_id"]}
        choices = [*self.crew_ids, *sorted(extra.difference(self.crew_ids))]
        crew = st.selectbox("View assignments for", choices, key="crew_dashboard_team")
        assigned = {cid: case for cid, case in cases.items() if case["crew_id"] == crew}
        active = sum(case["status"] in CREW_ACTIONS for case in assigned.values())
        left, right = st.columns(2)
        left.metric("Active assignments", active)
        right.metric("Resolved or returned", len(assigned) - active)
        if not assigned:
            st.info(f"{crew} has no assignments. Choose a crew with assigned work or assign a case from Operator.")
            return

        def crew_label(cid):
            case = assigned[cid]
            return f"{case['dma_id']} · {status_label(case['status'])} · priority {case['priority']:.1f}"

        cid = st.selectbox("Crew assignment", list(assigned), format_func=crew_label, key="crew_dashboard_case")
        case = assigned[cid]
        item = items.get(case["dma_id"], {})
        _case_summary(case, item)
        with st.expander("Why this area was selected", expanded=True):
            for evidence in item.get("evidence", [])[:5]:
                value = evidence.get("value")
                measurement = f" · {value} {evidence.get('unit', '')}".rstrip() if value is not None else ""
                st.write(evidence["label"] + measurement)
        with st.expander("Location and nearby sites"):
            self.show_map(case["dma_id"])

        if actions := CREW_ACTIONS.get(case["status"]):
            update = _actions(f"crew_{cid}_{case['status']}", actions, "Save crew update", case["owner"] or crew,
                              CREW_OUTCOMES)
            if update:
                self.post(case_path(case) + "/crew-actions", {
                    **update, "crew_id": crew, "expected_status": case["status"],
                })
                self.flash("Assignment returned to the operator." if update["action"] == "reject" else "Crew update saved.")
                st.rerun()
        self._history(case["audit"])

    def analyst(self, cases, items):
        findings = [entry for case in cases.values() for entry in case["audit"] if entry["action"] == "analyst_finding"]
        left, middle, right = st.columns(3)
        left.metric("Cases available for analysis", len(cases))
        middle.metric("Analyst findings", len(findings))
        right.metric("False positives documented", sum((a["note"] or "").startswith("Outcome: False positive")
                                                     for case in cases.values() for a in case["audit"]))
        if not cases:
            st.info("Cases appear here when the queue identifies an area that needs attention.")
            return

        def analyst_label(cid):
            case = cases[cid]
            return f"{case['dma_id']} · {status_label(case['status'])} · priority {case['priority']:.1f}"

        cid = st.selectbox("Case to evaluate", list(cases), format_func=analyst_label, key="analyst_case")
        case = cases[cid]
        item = items.get(case["dma_id"], {})
        _case_summary(case, item)
        evidence_tab, finding_tab, history_tab = st.tabs(["Validate signals", "Record a finding", "Findings history"])
        with evidence_tab:
            if item:
                detail = self.get(f"/api/dma/{quote(case['dma_id'], safe='')}")
                if detail.get("card_en"):
                    st.text(detail["card_en"])
                self.show_data(detail, item)
        with finding_tab:
            with st.form(f"finding_{cid}", clear_on_submit=True):
                actor = st.text_input("Your name or role", placeholder="analyst-1")
                finding = st.selectbox("Finding", list(FINDINGS), format_func=FINDINGS.get)
                note = st.text_area("Evidence notes", placeholder="Explain which signals support your finding.")
                if st.form_submit_button("Save analyst finding", type="primary"):
                    self.post(case_path(case) + "/analyst-findings", {"actor": actor, "finding": finding, "note": note})
                    self.flash("Finding recorded in the case audit.")
                    st.rerun()
        with history_tab:
            self._history([entry for entry in case["audit"] if entry["action"] == "analyst_finding"])

    def _history(self, entries):
        st.markdown("**Recorded decisions**")
        if entries:
            st.dataframe([{"Replay time": self.when(a["ts"]), "Actor": a["actor"],
                           "Action": a["action"].replace("_", " "), "From": status_label(a["from_status"]),
                           "To": status_label(a["to_status"]), "Note": a["note"]} for a in entries],
                         hide_index=True, width="stretch")
        else:
            st.caption("There are no recorded decisions for this case yet.")
        st.link_button("Download case audit CSV", self.audit_url)
