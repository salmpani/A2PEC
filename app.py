"""A2PEC Assurance Studio - a focused Streamlit application."""

from __future__ import annotations

import html
import json
import hashlib
import re
from copy import deepcopy
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from a2pec.engine import ACTIVE, CLIPPED, UNDECIDED, Evaluation, evaluate_case, time_key
from a2pec.diffing import compare_cases
from a2pec.graph import GRAPH_MODES, argument_graph_html, argument_graph_svg
from a2pec.health import HealthReport, assess_case_health
from a2pec.integrations import normalize_webhook
from a2pec.notifications import build_notifications
from a2pec.oscal import case_from_oscal, oscal_assessment_results
from a2pec.repository import CaseRepository
from a2pec.reports import (
    ReportOptions,
    case_json,
    events_csv,
    health_csv,
    html_report,
    integrity_manifest,
    pdf_report,
    sacm_exchange_xml,
)
from a2pec.sample_case import (
    blank_case,
    example_case_names,
    load_domain_template,
    load_example_case,
    load_uav_case,
    starter_case_from_template,
    template_case_names,
)
from a2pec.schema import AssuranceCase, Claim, EvidenceArtifact, ProofEvent, ReviewDecision
from a2pec.timeline import STATUS, render_timeline


EVENT_TYPES = ["Support", "Undercut", "Undermine", "Rebut", "Mitigation", "Validation"]
UNCERTAINTY_TYPES = ["None", "Epistemic", "Ontological", "Aleatory", "Argument"]
PROJECT_AUTHOR = "Sofia Almpani"
PROJECT_AFFILIATION = "School of Applied Mathematical and Physical Sciences, National Technical University of Athens, Greece"
PROJECT_EMAIL = "salmpani@mail.ntua.gr"
PROJECT_RIGHTS = "Copyright (c) 2026 Sofia Almpani. All rights reserved unless explicitly licensed otherwise."
PROJECT_USAGE = "Academic demonstration and research prototype. Not certified for production assurance or cybersecurity use."
PROJECT_CITATION = "Sofia Almpani, A²PEC Assurance Studio: Temporal Argumentation-Based Assurance Cases for Cybersecurity, research prototype, 2026."
NAVIGATION = {
    "Overview": [
        "Dashboard",
        "About",
    ],
    "Build assurance case": [
        "Assurance studio",
        "Evidence registry",
    ],
    "Analyze argument": [
        "Temporal board",
        "Argument graph",
        "Proof trace",
    ],
    "Review & govern": [
        "Reviews & approvals",
        "Notifications",
    ],
    "Manage & export": [
        "Case library",
        "API & integrations",
        "Interoperability & reports",
    ],
}
PAGE_EXPLANATIONS = {
    "Dashboard": "See the current assurance posture, case health, open defeaters, approvals, and the A\u00b2PEC method at a glance.",
    "About": "Understand the purpose, research basis, authorship, and intended use of the A\u00b2PEC Assurance Studio.",
    "Assurance studio": "Build and edit the assurance case by defining claims, subclaims, proof-events, evidence, attacks, and mitigations.",
    "Evidence registry": "Register, inspect, and maintain the evidence artifacts that support or challenge assurance claims.",
    "Temporal board": "Follow how every claim and subclaim changes between Active, Clipped, and Undecided as proof-events occur over time.",
    "Argument graph": "Explore the relationships among claims, evidence, attacks, and mitigations as an interactive argument structure.",
    "Proof trace": "Read the event-by-event reasoning that explains why each claim received its current A\u00b2PEC status.",
    "Reviews & approvals": "Record reviewer decisions and approvals so that assurance conclusions have visible governance and accountability.",
    "Notifications": "Prioritize assurance issues that require attention, including stale evidence, unresolved attacks, and pending reviews.",
    "Case library": "Save, reopen, duplicate, and manage assurance cases for continued work and comparison.",
    "API & integrations": "Connect A\u00b2PEC case data with external tools and automated cybersecurity workflows.",
    "Interoperability & reports": "Import, export, and produce shareable assurance reports for stakeholders and other assurance tools.",
}
REPOSITORY = CaseRepository()
EVIDENCE_DIR = Path(__file__).resolve().parent / "data" / "evidence"

st.set_page_config(
    page_title="A²PEC Assurance Studio",
    page_icon="◉",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      :root {
        --ink:#14213d; --muted:#64748b; --line:#dbe4ef; --blue:#2455d6;
        --green:#15803d; --amber:#b45309; --paper:#f6f8fc;
      }
      .stApp {
        background:var(--paper); color:var(--ink);
        font-size:17px; line-height:1.55;
      }
      .block-container { padding-top:1.3rem; max-width:1500px; }
      .block-container h1 { font-size:2.45rem; line-height:1.12; letter-spacing:-.03em; }
      .block-container h2 { font-size:2rem; line-height:1.18; letter-spacing:-.025em; }
      .block-container h3 { font-size:1.55rem; line-height:1.25; }
      .block-container h4 { font-size:1.25rem; line-height:1.3; }
      .block-container p, .block-container li { font-size:1rem; }
      div[data-testid="stCaptionContainer"] p {
        font-size:.86rem; line-height:1.45; color:var(--muted);
      }
      [data-testid="stSidebar"] { background:#101c4f; }
      [data-testid="stSidebar"] * { color:#eff6ff; }
      [data-testid="stSidebar"] input { color:#14213d !important; }
      [data-testid="stSidebar"] button {
        background:#ffffff !important;
        border:1px solid #bfdbfe !important;
        min-height:43px !important;
      }
      [data-testid="stSidebar"] button p,
      [data-testid="stSidebar"] button span,
      [data-testid="stSidebar"] button div {
        color:#101c4f !important;
        font-size:15px !important;
        font-weight:800 !important;
      }
      [data-testid="stSidebar"] button:hover {
        background:#dbeafe !important;
        border-color:#60a5fa !important;
      }
      [data-testid="stSidebar"] button[kind="primary"] {
        background:#2563eb !important;
        border-color:#60a5fa !important;
      }
      [data-testid="stSidebar"] button[kind="primary"] p,
      [data-testid="stSidebar"] button[kind="primary"] span,
      [data-testid="stSidebar"] button[kind="primary"] div {
        color:#ffffff !important;
      }
      [data-testid="stSidebar"] .nav-group {
        color:#93c5fd; font-size:12px; font-weight:900;
        letter-spacing:.13em; text-transform:uppercase;
        margin:16px 0 7px;
      }
      [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
        font-size:12px; font-weight:800; letter-spacing:.04em;
      }
      .stButton > button {
        min-height:40px; font-weight:750;
      }
      label[data-testid="stWidgetLabel"] p {
        font-size:15px; font-weight:750; color:var(--ink);
      }
      .hero {
        padding:30px 30px; border-radius:18px; color:white; margin-bottom:22px;
        background:
          radial-gradient(circle at 85% 10%, rgba(75,147,255,.36), transparent 32%),
          linear-gradient(125deg, #101c4f, #173b8f 68%, #0f766e);
        box-shadow:0 18px 38px rgba(16,28,79,.18);
      }
      .hero .eyebrow { color:#93c5fd; font-size:12px; font-weight:900; letter-spacing:.14em; text-transform:uppercase; }
      .hero h1 { color:white; margin:6px 0 8px; font-size:42px; line-height:1.08; letter-spacing:-.035em; }
      .hero p { color:#dbeafe; margin:0; max-width:900px; font-size:17px; line-height:1.5; }
      .status-card {
        padding:17px 18px; border:1px solid var(--line); border-top:5px solid var(--accent);
        border-radius:12px; background:white; min-height:118px; box-shadow:0 4px 14px rgba(15,23,42,.05);
      }
      .status-card span { color:var(--muted); font-size:12px; font-weight:850; text-transform:uppercase; letter-spacing:.06em; }
      .status-card b { display:block; color:var(--ink); font-size:31px; line-height:1.08; margin:6px 0; }
      .status-card small { color:var(--muted); font-size:13px; line-height:1.35; }
      .explain {
        padding:12px 14px; border:1px solid #bfdbfe; border-left:4px solid var(--blue);
        background:#eff6ff; border-radius:9px; color:#1e3a8a; margin:10px 0 18px;
        font-size:14px; line-height:1.5;
      }
      .page-explanation {
        display:flex; align-items:center; gap:12px; padding:13px 16px;
        border:1px solid #a5d8d3; border-left:5px solid #0f766e;
        background:#ecfdf5; border-radius:11px; color:#134e4a;
        margin:-6px 0 22px; box-shadow:0 3px 10px rgba(15,118,110,.07);
        font-family:Georgia, "Times New Roman", serif; font-size:15px;
        font-style:italic; line-height:1.45;
      }
      .page-explanation .note-node {
        display:inline-flex; align-items:center; justify-content:center; flex:0 0 28px;
        width:28px; height:28px; border-radius:50%; background:#0f766e; color:white;
        font-family:Arial, sans-serif; font-size:16px; font-style:normal; font-weight:900;
      }
      .page-explanation strong {
        color:#0f5f59; font-family:Arial, sans-serif; font-style:normal;
        font-size:13px; letter-spacing:.04em; text-transform:uppercase;
      }
      .legend { display:flex; gap:8px; flex-wrap:wrap; margin:5px 0 14px; }
      .legend span { display:inline-flex; align-items:center; gap:7px; padding:6px 11px; border-radius:999px; font-size:12px; font-weight:800; background:white; border:1px solid var(--line); }
      .legend i { width:9px; height:9px; border-radius:50%; }
      div[data-testid="stMetric"] {
        background:white; border:1px solid var(--line); padding:16px; border-radius:12px;
        min-height:110px;
      }
      label[data-testid="stMetricLabel"],
      label[data-testid="stMetricLabel"] *,
      div[data-testid="stMetricLabel"] p {
        font-size:16px !important; font-weight:800 !important; color:var(--muted) !important;
      }
      div[data-testid="stMetricValue"] {
        font-size:2.35rem !important;
        font-weight:750 !important;
      }
      div[data-testid="stMetricValue"],
      div[data-testid="stMetricValue"] * {
        font-size:2.35rem !important;
        font-weight:750 !important;
        line-height:1.08;
      }
      div[data-testid="stDataFrame"] { border:1px solid var(--line); border-radius:10px; overflow:hidden; }
      .event-detail { padding:12px 14px; background:white; border:1px solid var(--line); border-left:4px solid var(--event); border-radius:9px; margin:8px 0; }
      .event-detail h4 { margin:0 0 6px; color:var(--ink); font-size:18px; }
      .event-detail p { margin:3px 0; color:#475569; font-size:14px; line-height:1.45; }
      .about-card {
        padding:18px 20px; background:white; border:1px solid var(--line);
        border-radius:12px; margin:0 0 14px; box-shadow:0 4px 14px rgba(15,23,42,.05);
      }
      .about-card h3 { color:#101c4f; margin:0 0 8px; font-size:21px; }
      .about-card p { color:#475569; margin:5px 0; font-size:15px; line-height:1.55; }
      .about-card a { color:#2455d6; }
      .argument-card {
        padding:18px 20px; background:white; border:1px solid var(--line);
        border-left:5px solid var(--accent); border-radius:12px; margin:12px 0 16px;
        box-shadow:0 4px 14px rgba(15,23,42,.05);
      }
      .argument-card h3 { margin:0 0 8px; color:var(--ink); font-size:22px; }
      .argument-card p { margin:6px 0; color:#334155; font-size:15px; line-height:1.55; }
      .argument-card .next-action {
        margin-top:10px; padding:10px 12px; border-radius:9px; background:#eff6ff;
        color:#1e3a8a; font-weight:750;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def _ensure_state() -> None:
    if "assurance_case" not in st.session_state:
        st.session_state.assurance_case = load_uav_case()
    if "selected_stage" not in st.session_state:
        st.session_state.selected_stage = 0
    st.session_state.setdefault("undo_stack", [])
    st.session_state.setdefault("redo_stack", [])
    st.session_state.setdefault("current_page", "Dashboard")
    st.session_state.setdefault("new_case_wizard_open", False)
    st.session_state.setdefault("selected_example_case", None)


def _checkpoint(case: AssuranceCase) -> None:
    payload = json.dumps(case.to_dict(), sort_keys=True, ensure_ascii=False)
    if not st.session_state.undo_stack or st.session_state.undo_stack[-1] != payload:
        st.session_state.undo_stack.append(payload)
        st.session_state.undo_stack = st.session_state.undo_stack[-30:]
    st.session_state.redo_stack = []


def _undo_case() -> None:
    if not st.session_state.undo_stack:
        return
    current = json.dumps(st.session_state.assurance_case.to_dict(), sort_keys=True, ensure_ascii=False)
    st.session_state.redo_stack.append(current)
    st.session_state.assurance_case = AssuranceCase.from_dict(json.loads(st.session_state.undo_stack.pop()))


def _redo_case() -> None:
    if not st.session_state.redo_stack:
        return
    current = json.dumps(st.session_state.assurance_case.to_dict(), sort_keys=True, ensure_ascii=False)
    st.session_state.undo_stack.append(current)
    st.session_state.assurance_case = AssuranceCase.from_dict(json.loads(st.session_state.redo_stack.pop()))


def _load_sample() -> None:
    if "assurance_case" in st.session_state:
        _checkpoint(st.session_state.assurance_case)
    st.session_state.assurance_case = load_uav_case()
    st.session_state.selected_stage = 0


def _load_example(name: str) -> None:
    if "assurance_case" in st.session_state:
        _checkpoint(st.session_state.assurance_case)
    st.session_state.assurance_case = load_example_case(name)
    st.session_state.selected_stage = 0


def _load_blank() -> None:
    if "assurance_case" in st.session_state:
        _checkpoint(st.session_state.assurance_case)
    st.session_state.assurance_case = blank_case()
    st.session_state.selected_stage = 0


def _next_event_id(case: AssuranceCase) -> str:
    values = []
    for event in case.events:
        match = re.search(r"\d+", event.id)
        if match:
            values.append(int(match.group()))
    return f"e{max(values, default=0) + 1}"


def _stage_count(case: AssuranceCase) -> int:
    return len({event.time for event in case.events})


def _status_card(label: str, value: str | int, note: str, color: str) -> None:
    st.markdown(
        f"""
        <div class="status-card" style="--accent:{color}">
          <span>{label}</span><b>{value}</b><small>{note}</small>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _hero(case: AssuranceCase) -> None:
    st.markdown(
        f"""
        <div class="hero">
          <div class="eyebrow">Assurance & Argumentation-based Proof-Events Calculus</div>
          <h1>A<sup>2</sup>PEC Assurance Studio</h1>
          <p>{case.description or "Author and inspect living cybersecurity assurance cases through claims, attacks, fluents, and temporal proof-events."}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_navigation() -> str:
    available_pages = {page for pages in NAVIGATION.values() for page in pages}
    if st.session_state.current_page == "Method":
        st.session_state.current_page = "Dashboard"
    if st.session_state.current_page not in available_pages:
        st.session_state.current_page = "Dashboard"

    for group, pages in NAVIGATION.items():
        st.markdown(f'<div class="nav-group">{group}</div>', unsafe_allow_html=True)
        for page in pages:
            active = st.session_state.current_page == page
            if st.button(
                page,
                key=f"nav_{page}",
                type="primary" if active else "secondary",
                use_container_width=True,
            ):
                st.session_state.current_page = page
                st.rerun()
    return st.session_state.current_page


def _render_page_explanation(page: str) -> None:
    explanation = PAGE_EXPLANATIONS.get(page)
    if explanation:
        st.markdown(
            f'<div class="page-explanation"><span class="note-node">i</span>'
            f'<span>{explanation}</span></div>',
            unsafe_allow_html=True,
        )


def _render_sidebar(case: AssuranceCase, evaluation: Evaluation) -> str:
    with st.sidebar:
        st.markdown("## A²PEC")
        st.caption("Continuous cyber-safety assurance")
        st.caption("QUICK START")
        examples = example_case_names()
        example_prompt = "Choose example case ▼"
        if st.session_state.selected_example_case not in examples:
            st.session_state.selected_example_case = None
        selected_example = st.selectbox(
            "Example case",
            examples,
            index=None,
            placeholder=example_prompt,
            key="selected_example_case",
            label_visibility="collapsed",
        )
        selected_example_ready = selected_example is not None
        if st.button("Load example", disabled=not selected_example_ready, use_container_width=True):
            _load_example(selected_example)
            st.session_state.current_page = "Dashboard"
            st.rerun()
        st.divider()
        page = _render_navigation()
        st.divider()
        st.caption("EDIT HISTORY")
        u1, u2 = st.columns(2)
        if u1.button("Undo", disabled=not st.session_state.undo_stack, use_container_width=True):
            _undo_case()
            st.rerun()
        if u2.button("Redo", disabled=not st.session_state.redo_stack, use_container_width=True):
            _redo_case()
            st.rerun()
        st.divider()
        st.caption("CURRENT CASE")
        st.markdown(f"**{case.title}**")
        st.write(f"{len(case.claims)} subclaims · {len(case.events)} proof-events · {len(case.evidence)} evidence items")
        if evaluation.top_snapshots:
            selected = min(st.session_state.selected_stage, len(evaluation.top_snapshots) - 1)
            state = evaluation.top_snapshots[selected]["status"]
            label, color, _ = STATUS[state]
            st.markdown(f"Top claim: :{('green' if state == ACTIVE else 'orange' if state == CLIPPED else 'gray')}[**{label}**]")
        return page


def _render_dashboard(case: AssuranceCase, evaluation: Evaluation, health: HealthReport) -> None:
    notifications = build_notifications(health)
    final = evaluation.top_snapshots[-1] if evaluation.top_snapshots else {
        "status": UNDECIDED,
        "predicate": "Undecided",
    }
    accepted = any(
        review.target_id == case.top_claim_id and review.decision.lower() == "accepted"
        for review in case.reviews
    )
    st.subheader("Assurance operations dashboard")
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Top claim", STATUS[final["status"]][0])
    c2.metric("Governance", "Approved" if accepted else "Pending")
    c3.metric("Case health", f"{health.score}/100")
    c4.metric("Open defeaters", sum(len(value) for value in evaluation.unresolved_attacks.values()))
    c5.metric("Action alerts", len(notifications))

    left, right = st.columns([3, 2])
    with left:
        st.markdown("#### Cases requiring review")
        rows = [
            {
                "Target": item.target_id,
                "Priority": item.level.title(),
                "Action": item.title,
                "Reason": item.message,
            }
            for item in notifications
        ]
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        else:
            st.success("No immediate review actions.")
    with right:
        st.markdown("#### Current baseline")
        st.write(f"**{case.top_claim_id}:** {case.top_claim}")
        st.write(f"**Nodes:** {len(case.claims)}")
        st.write(f"**Proof-events:** {len(case.events)}")
        st.write(f"**Evidence artifacts:** {len(case.evidence)}")
        st.write(f"**Review decisions:** {len(case.reviews)}")
        st.write(f"**Saved versions:** {len(REPOSITORY.list_versions(case.case_id))}")

    st.markdown("#### Branch status")
    if case.claims and evaluation.claim_snapshots:
        snapshot = evaluation.claim_snapshots[-1]
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "ID": claim.id,
                        "Type": claim.node_type,
                        "Branch": claim.title,
                        "Owner": claim.owner or "Unassigned",
                        "Assurance": STATUS[snapshot[claim.id]["status"]][0],
                        "Review": claim.workflow_status,
                        "Due": claim.review_due or "-",
                    }
                    for claim in case.claims
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )
    st.divider()
    _render_method()


def _render_temporal_board(case: AssuranceCase, evaluation: Evaluation, health: HealthReport) -> None:
    if not case.claims:
        st.info("Add at least one subclaim in Assurance studio to create the temporal board.")
        return
    labels = [f"{stage.time} · {stage.label}" for stage in evaluation.stages]
    index = min(st.session_state.selected_stage, len(labels) - 1)
    p1, p2, p3 = st.columns([1, 1, 3])
    if p1.button("Previous stage", disabled=index == 0, use_container_width=True):
        st.session_state.selected_stage = max(0, index - 1)
        st.rerun()
    if p2.button("Next stage", disabled=index == len(labels) - 1, use_container_width=True):
        st.session_state.selected_stage = min(len(labels) - 1, index + 1)
        st.rerun()
    autoplay = p3.checkbox(
        "Autoplay timeline presentation",
        value=False,
        help="Animates the board locally without changing the underlying assurance case.",
    )
    chosen = st.select_slider(
        "Temporal presentation progress",
        options=labels,
        value=labels[index],
        help="Move the assurance clock; future stages remain visible but dimmed.",
    )
    index = labels.index(chosen)
    st.session_state.selected_stage = index
    top = evaluation.top_snapshots[index]
    label, color, _ = STATUS[top["status"]]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        _status_card("Top claim", label, top["predicate"], color)
    with c2:
        _status_card("Active", top["active"], "critical fluents", STATUS[ACTIVE][1])
    with c3:
        _status_card("Clipped", top["clipped"], "localized challenges", STATUS[CLIPPED][1])
    with c4:
        _status_card("Undecided", top["undecided"], "unsupported or terminated", STATUS[UNDECIDED][1])

    st.markdown(
        """
        <div class="legend">
          <span><i style="background:#15803d"></i>Active</span>
          <span><i style="background:#b45309"></i>Clipped</span>
          <span><i style="background:#64748b"></i>Undecided</span>
          <span>Hover an event to inspect its actor, premise, and warrant</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    height = min(1100, 255 + 145 * len(case.claims))
    components.html(render_timeline(case, evaluation, index, autoplay=autoplay), height=height, scrolling=True)

    st.subheader("Assurance health")
    h1, h2, h3, h4 = st.columns(4)
    h1.metric("Case health", f"{health.score}/100")
    h2.metric("Critical findings", health.critical_count)
    h3.metric("Warnings", health.warning_count)
    h4.metric("Open defeaters", sum(len(items) for items in evaluation.unresolved_attacks.values()))
    if health.issues:
        with st.expander("Inspect health findings", expanded=health.critical_count > 0):
            st.dataframe(
                pd.DataFrame([issue.to_dict() for issue in health.issues]),
                hide_index=True,
                use_container_width=True,
            )
    else:
        st.success("No structural, evidence, or defeater health issues detected.")

    st.subheader("Fluent sequences")
    rows = []
    snapshot = evaluation.claim_snapshots[index]
    selected_time = evaluation.stages[index].time
    for claim in case.claims:
        sequence = [
            item for item in evaluation.sequences[claim.id]
            if time_key(item["time"]) <= time_key(selected_time)
        ]
        rows.append(
            {
                "Claim": claim.id,
                "Fluent": claim.fluent,
                "State": STATUS[snapshot[claim.id]["status"]][0],
                "Predicate": snapshot[claim.id]["predicate"],
                "Sequence through selected stage": " → ".join(
                    f"{item['time']} {item['event_id']}:{item['predicate']}" for item in sequence
                ) or "No event yet",
            }
        )
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

    selected_claim = st.selectbox(
        "Inspect complete claim history",
        [claim.id for claim in case.claims],
        format_func=lambda value: next(
            f"{claim.id} · {claim.title}" for claim in case.claims if claim.id == value
        ),
    )
    claim = next(item for item in case.claims if item.id == selected_claim)
    with st.expander(f"{selected_claim} complete history", expanded=False):
        st.write(claim.statement)
        history_rows = evaluation.sequences.get(selected_claim, [])
        st.dataframe(pd.DataFrame(history_rows), hide_index=True, use_container_width=True)


def _render_new_case_wizard(case: AssuranceCase) -> None:
    expanded = bool(st.session_state.get("new_case_wizard_open", False))
    with st.expander("Guided New Case Wizard", expanded=expanded):
        st.markdown(
            """
            <div class="explain">
              Use this wizard when you want a coherent A<sup>2</sup>PEC case quickly:
              choose a domain, decide whether you want a complete demonstration or a starter
              template, then tailor the top claim before editing details below.
            </div>
            """,
            unsafe_allow_html=True,
        )
        mode = st.radio(
            "Starting point",
            ["Starter template", "Complete example", "Blank case"],
            horizontal=True,
            help=(
                "Starter templates keep the claim/evidence skeleton and initial supports; "
                "complete examples include attacks, mitigations, validation, and monitoring."
            ),
        )
        options = template_case_names() if mode == "Starter template" else example_case_names()
        selected = None
        preview = None
        if mode != "Blank case":
            selected = st.selectbox(
                "Domain / example",
                options,
                help="Choose the assurance domain to preload.",
            )
            preview = load_domain_template(selected) if mode == "Starter template" else load_example_case(selected)
            p1, p2, p3 = st.columns(3)
            p1.metric("Starter claims", len(preview.claims))
            p2.metric("Evidence items", len(preview.evidence))
            p3.metric("Proof-events", len(preview.events))
            st.caption(preview.description)

        default_title = preview.title if preview is not None else "New cybersecurity assurance case"
        default_claim = preview.top_claim if preview is not None else ""
        default_description = preview.description if preview is not None else ""
        with st.form("guided_new_case_form"):
            c1, c2 = st.columns([2, 1])
            title = c1.text_input("Case title", value=default_title)
            top_claim_id = c2.text_input("Top claim ID", value="C0")
            top_claim = st.text_area(
                "Top-level assurance claim",
                value=default_claim,
                height=90,
                placeholder="The system remains acceptably cyber-secure for its approved operational use.",
            )
            description = st.text_area(
                "Mission / system context",
                value=default_description,
                height=80,
                help="Short description shown in the app hero and reports.",
            )
            c3, c4, c5 = st.columns(3)
            default_owner = c3.text_input("Default owner", value="Assurance team")
            reviewer = c4.text_input("Initial reviewer", value="Independent assessor")
            require_approval = c5.checkbox("Require approval", value=True)
            include_evidence = True
            include_initial_events = True
            add_initial_review = True
            if mode == "Starter template":
                s1, s2, s3 = st.columns(3)
                include_evidence = s1.checkbox("Preload evidence placeholders", value=True)
                include_initial_events = s2.checkbox("Preload initial support events", value=True)
                add_initial_review = s3.checkbox("Create review request", value=True)
            submitted = st.form_submit_button("Create case from wizard", type="primary", use_container_width=True)

        if submitted:
            _checkpoint(case)
            if mode == "Blank case":
                new_case = blank_case()
            elif mode == "Starter template" and selected is not None:
                new_case = starter_case_from_template(selected)
                if not include_evidence:
                    new_case.evidence = []
                if not include_initial_events:
                    new_case.events = []
            elif selected is not None:
                new_case = load_example_case(selected)
            else:
                new_case = blank_case()
            new_case.title = title.strip() or new_case.title
            new_case.top_claim_id = top_claim_id.strip() or "C0"
            new_case.top_claim = top_claim.strip()
            new_case.description = description.strip()
            new_case.require_approval = require_approval
            if default_owner.strip():
                for claim in new_case.claims:
                    if mode == "Blank case" or not claim.owner:
                        claim.owner = default_owner.strip()
            if mode == "Starter template" and add_initial_review and reviewer.strip():
                new_case.reviews = [
                    ReviewDecision(
                        id="R1",
                        target_id=new_case.top_claim_id,
                        target_kind="claim",
                        reviewer=reviewer.strip(),
                        decision="In Review",
                        comment="Initial assurance case review requested from the guided wizard.",
                        created_at=datetime.now(timezone.utc).isoformat(),
                    )
                ]
            st.session_state.assurance_case = new_case
            st.session_state.selected_stage = 0
            st.session_state.new_case_wizard_open = False
            st.success("Created the new assurance case. You can now refine claims, evidence, and proof-events below.")
            st.rerun()


def _render_claim_editor(case: AssuranceCase) -> None:
    st.subheader("1. Define the assurance goal")
    st.caption("Changes are applied together, giving Undo a clean structural checkpoint.")
    frame = pd.DataFrame(
        [
            {
                **asdict(claim),
                "additional_parents": ", ".join(claim.additional_parents),
            }
            for claim in case.claims
        ],
        columns=[
            "id",
            "node_type",
            "title",
            "statement",
            "fluent",
            "critical",
            "parent_id",
            "additional_parents",
            "owner",
            "workflow_status",
            "review_due",
        ],
    )
    with st.form("case_structure_form"):
        c1, c2 = st.columns([2, 1])
        title = c1.text_input("Case title", value=case.title)
        top_claim_id = c2.text_input("Top claim ID", value=case.top_claim_id)
        top_claim = st.text_area("Top-level assurance claim", value=case.top_claim, height=90)
        description = st.text_input("Short description", value=case.description)
        require_approval = st.checkbox(
            "Require an accepted top-claim review before operational use",
            value=case.require_approval,
        )
        st.subheader("2. Build the hierarchical assurance structure")
        st.caption(
            "Use primary and additional parents for nested or shared dependencies. "
            "Strategies, contexts, hazards, and controls can coexist with assurance claims."
        )
        edited = st.data_editor(
            frame,
            hide_index=True,
            use_container_width=True,
            num_rows="dynamic",
            key="claim_editor",
            column_config={
                "id": st.column_config.TextColumn("ID", required=True, width="small"),
                "node_type": st.column_config.SelectboxColumn(
                    "Type",
                    options=["Claim", "Strategy", "Context", "Assumption", "Justification", "Hazard", "Control"],
                    required=True,
                    width="medium",
                ),
                "title": st.column_config.TextColumn("Title", width="medium"),
                "statement": st.column_config.TextColumn("Statement", required=True, width="large"),
                "fluent": st.column_config.TextColumn("Assurance fluent", width="medium"),
                "critical": st.column_config.CheckboxColumn("Critical"),
                "parent_id": st.column_config.TextColumn("Primary parent", width="small"),
                "additional_parents": st.column_config.TextColumn("Other parents", help="Comma-separated IDs.", width="medium"),
                "owner": st.column_config.TextColumn("Owner", width="medium"),
                "workflow_status": st.column_config.SelectboxColumn(
                    "Review status",
                    options=["Draft", "In Review", "Accepted", "Rejected", "Superseded"],
                    width="medium",
                ),
                "review_due": st.column_config.TextColumn("Review due", help="YYYY-MM-DD", width="small"),
            },
        )
        if st.form_submit_button("Apply assurance structure", type="primary", use_container_width=True):
            _checkpoint(case)
            case.title = title
            case.top_claim_id = top_claim_id
            case.top_claim = top_claim
            case.description = description
            case.require_approval = require_approval
            rows = edited.fillna("").to_dict("records")
            for row in rows:
                row["additional_parents"] = [
                    item.strip()
                    for item in str(row.get("additional_parents", "")).split(",")
                    if item.strip()
                ]
            case.claims = [
                Claim.from_dict(row)
                for row in rows
                if str(row.get("id", "")).strip() or str(row.get("statement", "")).strip()
            ]
            st.session_state.assurance_case = case
            st.success("Assurance structure updated.")
            st.rerun()


def _render_event_editor(case: AssuranceCase) -> None:
    st.subheader("3. Add argumentation-based proof-events")
    st.markdown(
        """
        <div class="explain"><b>Proof-event form:</b> e = &lt;&lt;Φ, c&gt;, w&gt;.
        Support activates a fluent; undercut attacks a warrant; undermine attacks evidence;
        rebut attacks a claim; mitigation and validation restore it.</div>
        """,
        unsafe_allow_html=True,
    )
    event_options = [event.id for event in case.events]
    attack_options = [event.id for event in case.events if event.kind in {"Undercut", "Undermine", "Rebut"}]
    evidence_options = [artifact.id for artifact in case.evidence]
    claim_options = [case.top_claim_id] + [claim.id for claim in case.claims]
    with st.form("event_form", clear_on_submit=True):
        r1 = st.columns([1, 1, 2, 2])
        event_id = r1[0].text_input("Event ID", value=_next_event_id(case))
        time = r1[1].text_input("Time", value=f"t{max(_stage_count(case) + 1, 1)}")
        stage = r1[2].text_input("Stage name", value="Assurance update")
        actor = r1[3].text_input("Actor", value="Assurance reviewer")
        r2 = st.columns(4)
        kind = r2[0].selectbox("Argument move", EVENT_TYPES)
        target_kind = r2[1].selectbox("Target kind", ["claim", "event"])
        choices = claim_options if target_kind == "claim" else event_options
        target_id = r2[2].selectbox("Target", choices) if choices else r2[2].text_input("Target")
        uncertainty = r2[3].selectbox("Uncertainty", UNCERTAINTY_TYPES)
        r3 = st.columns(2)
        cited_evidence = r3[0].multiselect(
            "Cited evidence",
            evidence_options,
            help="Evidence artifacts interpreted by this proof-event.",
        )
        resolves = r3[1].multiselect(
            "Resolves defeaters",
            attack_options,
            help="Mitigation and validation must explicitly name the attacks they close.",
        )
        premise = st.text_area("Premises / evidence Φ", placeholder="Observation, evidence, assumption, or record")
        local_claim = st.text_area("Local claim c", placeholder="What the event supports or challenges")
        warrant = st.text_area("Warrant w", placeholder="Why Φ justifies c")
        if st.form_submit_button("Append proof-event", type="primary", use_container_width=True):
            _checkpoint(case)
            case.events.append(
                ProofEvent(
                    id=event_id or _next_event_id(case),
                    time=time or "t1",
                    stage=stage or "Assurance update",
                    kind=kind,
                    target_id=target_id,
                    target_kind=target_kind,
                    actor=actor,
                    premise=premise,
                    local_claim=local_claim,
                    warrant=warrant,
                    uncertainty=uncertainty,
                    evidence_ids=cited_evidence,
                    resolves=resolves,
                )
            )
            st.session_state.assurance_case = case
            st.rerun()

    if case.events:
        st.markdown("#### Proof-event ledger")
        table = pd.DataFrame(
            [
                {
                    "ID": event.id,
                    "Time": event.time,
                    "Stage": event.stage,
                    "Type": event.kind,
                    "Target": f"{event.target_kind}:{event.target_id}",
                    "Actor": event.actor,
                    "Uncertainty": event.uncertainty,
                    "Evidence": ", ".join(event.evidence_ids),
                    "Resolves": ", ".join(event.resolves),
                    "Local claim": event.local_claim,
                }
                for event in case.events
            ]
        )
        st.dataframe(table, hide_index=True, use_container_width=True)
        selected_id = st.selectbox("Select proof-event", [""] + [event.id for event in case.events])
        b1, b2 = st.columns(2)
        if b1.button("Duplicate selected event", disabled=not selected_id, use_container_width=True):
            _checkpoint(case)
            source = next(event for event in case.events if event.id == selected_id)
            duplicate = deepcopy(source)
            duplicate.id = _next_event_id(case)
            duplicate.local_claim = f"{duplicate.local_claim} (copy)"
            case.events.append(duplicate)
            st.session_state.assurance_case = case
            st.rerun()
        if b2.button("Remove selected event", disabled=not selected_id, use_container_width=True):
            _checkpoint(case)
            case.events = [event for event in case.events if event.id != selected_id]
            st.session_state.assurance_case = case
            st.rerun()
        if selected_id:
            selected_event = next(event for event in case.events if event.id == selected_id)
            with st.expander(f"Edit {selected_id}", expanded=False):
                with st.form(f"edit_event_{selected_id}"):
                    e1, e2, e3 = st.columns(3)
                    edited_time = e1.text_input("Time", value=selected_event.time, key=f"edit_time_{selected_id}")
                    edited_stage = e2.text_input("Stage", value=selected_event.stage, key=f"edit_stage_{selected_id}")
                    edited_actor = e3.text_input("Actor", value=selected_event.actor, key=f"edit_actor_{selected_id}")
                    e4, e5, e6 = st.columns(3)
                    edited_kind = e4.selectbox(
                        "Type",
                        EVENT_TYPES,
                        index=EVENT_TYPES.index(selected_event.kind),
                        key=f"edit_kind_{selected_id}",
                    )
                    edited_target_kind = e5.selectbox(
                        "Target kind",
                        ["claim", "event"],
                        index=["claim", "event"].index(selected_event.target_kind),
                        key=f"edit_target_kind_{selected_id}",
                    )
                    edited_target = e6.text_input("Target ID", value=selected_event.target_id, key=f"edit_target_{selected_id}")
                    edited_uncertainty = st.selectbox(
                        "Uncertainty",
                        UNCERTAINTY_TYPES,
                        index=UNCERTAINTY_TYPES.index(selected_event.uncertainty),
                        key=f"edit_uncertainty_{selected_id}",
                    )
                    edited_evidence = st.multiselect(
                        "Cited evidence",
                        evidence_options,
                        default=[item for item in selected_event.evidence_ids if item in evidence_options],
                        key=f"edit_evidence_{selected_id}",
                    )
                    edited_resolves = st.multiselect(
                        "Resolves",
                        attack_options,
                        default=[item for item in selected_event.resolves if item in attack_options],
                        key=f"edit_resolves_{selected_id}",
                    )
                    edited_premise = st.text_area("Premise Φ", value=selected_event.premise, key=f"edit_premise_{selected_id}")
                    edited_local_claim = st.text_area("Local claim c", value=selected_event.local_claim, key=f"edit_claim_{selected_id}")
                    edited_warrant = st.text_area("Warrant w", value=selected_event.warrant, key=f"edit_warrant_{selected_id}")
                    if st.form_submit_button("Save proof-event changes", type="primary", use_container_width=True):
                        _checkpoint(case)
                        selected_event.time = edited_time
                        selected_event.stage = edited_stage
                        selected_event.actor = edited_actor
                        selected_event.kind = edited_kind
                        selected_event.target_kind = edited_target_kind
                        selected_event.target_id = edited_target
                        selected_event.uncertainty = edited_uncertainty
                        selected_event.evidence_ids = edited_evidence
                        selected_event.resolves = edited_resolves
                        selected_event.premise = edited_premise
                        selected_event.local_claim = edited_local_claim
                        selected_event.warrant = edited_warrant
                        st.session_state.assurance_case = case
                        st.rerun()


def _render_studio(case: AssuranceCase, evaluation: Evaluation) -> None:
    _render_new_case_wizard(case)
    st.divider()
    _render_claim_editor(case)
    st.divider()
    _render_event_editor(case)
    st.session_state.assurance_case = case
    updated = evaluate_case(case)
    if updated.warnings:
        with st.expander(f"Model validation notices ({len(updated.warnings)})"):
            for warning in updated.warnings:
                st.warning(warning)


def _next_review_id(case: AssuranceCase) -> str:
    values = []
    for review in case.reviews:
        match = re.search(r"\d+", review.id)
        if match:
            values.append(int(match.group()))
    return f"R{max(values, default=0) + 1}"


def _render_reviews(case: AssuranceCase) -> None:
    st.subheader("Reviews, approvals, and sign-off")
    st.write(
        "Record accountable decisions separately from technical proof-events. "
        "Accepted assurance does not become an operational approval unless the required reviewer signs it."
    )
    targets = [
        (case.top_claim_id, "claim", f"{case.top_claim_id} · Top claim"),
        *[(claim.id, "claim", f"{claim.id} · {claim.title}") for claim in case.claims],
        *[(artifact.id, "evidence", f"{artifact.id} · {artifact.title}") for artifact in case.evidence],
    ]
    target_labels = [label for _, _, label in targets]
    with st.form("review_decision_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        target_label = c1.selectbox("Review target", target_labels)
        reviewer = c2.text_input("Reviewer", value="Independent assessor")
        decision = c3.selectbox("Decision", ["In Review", "Accepted", "Rejected", "Superseded"])
        due_at = st.text_input("Review due date", placeholder="YYYY-MM-DD")
        comment = st.text_area("Decision rationale / review request")
        if st.form_submit_button("Record review decision", type="primary", use_container_width=True):
            target_id, target_kind, _ = next(item for item in targets if item[2] == target_label)
            _checkpoint(case)
            case.reviews.append(
                ReviewDecision(
                    id=_next_review_id(case),
                    target_id=target_id,
                    target_kind=target_kind,
                    reviewer=reviewer,
                    decision=decision,
                    comment=comment,
                    created_at=datetime.now(timezone.utc).isoformat(),
                    due_at=due_at,
                )
            )
            if target_kind == "claim":
                claim = next((item for item in case.claims if item.id == target_id), None)
                if claim is not None:
                    claim.workflow_status = decision
                    if due_at:
                        claim.review_due = due_at
            st.session_state.assurance_case = case
            st.rerun()

    latest: dict[str, ReviewDecision] = {}
    for review in case.reviews:
        latest[review.target_id] = review
    st.markdown("#### Current review state")
    rows = []
    for target_id, target_kind, label in targets:
        review = latest.get(target_id)
        rows.append(
            {
                "Target": label,
                "Kind": target_kind.title(),
                "Decision": review.decision if review else "No decision",
                "Reviewer": review.reviewer if review else "-",
                "Recorded": review.created_at if review else "-",
                "Due": review.due_at if review and review.due_at else "-",
            }
        )
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    if case.reviews:
        st.markdown("#### Immutable decision history")
        st.dataframe(
            pd.DataFrame([asdict(review) for review in reversed(case.reviews)]),
            hide_index=True,
            use_container_width=True,
        )


def _render_notifications(health: HealthReport) -> None:
    st.subheader("Assurance notifications")
    notifications = build_notifications(health)
    if not notifications:
        st.success("No current assurance notifications.")
        return
    st.write("Notifications are derived from open defeaters, evidence lifecycle dates, and review governance.")
    for item in notifications:
        renderer = st.error if item.level == "critical" else st.warning if item.level == "warning" else st.info
        renderer(f"**{item.title} · {item.target_id}** — {item.message}")


def _next_evidence_id(case: AssuranceCase) -> str:
    numbers = []
    for artifact in case.evidence:
        match = re.search(r"\d+", artifact.id)
        if match:
            numbers.append(int(match.group()))
    return f"EV{max(numbers, default=0) + 1}"


def _render_evidence_registry(case: AssuranceCase) -> None:
    st.subheader("Evidence registry")
    st.write(
        "Register the artifacts behind assurance arguments. Uploaded files are stored locally with "
        "a SHA-256 digest; external evidence can be referenced by URI."
    )
    with st.form("evidence_form", clear_on_submit=True):
        c1, c2, c3 = st.columns([1, 3, 2])
        artifact_id = c1.text_input("Evidence ID", value=_next_evidence_id(case))
        title = c2.text_input("Title")
        kind = c3.selectbox("Artifact type", ["Document", "Test report", "Runtime log", "Attestation", "Model", "Dataset", "Certificate", "Other"])
        c4, c5, c6 = st.columns(3)
        owner = c4.text_input("Evidence owner")
        collected_at = c5.text_input("Collected date", value=date.today().isoformat(), help="ISO date: YYYY-MM-DD")
        expires_at = c6.text_input("Expiry date", placeholder="YYYY-MM-DD")
        status = st.selectbox("Lifecycle status", ["Current", "Draft", "Superseded", "Revoked", "Invalid"])
        claim_ids = st.multiselect("Linked claims", [claim.id for claim in case.claims])
        uri = st.text_input("External URI or repository reference", placeholder="repository://evidence/report-17")
        uploaded = st.file_uploader("Or upload an evidence file", key="evidence_upload")
        description = st.text_area("Description")
        supplied_hash = st.text_input("SHA-256 (optional for external evidence)")
        if st.form_submit_button("Register evidence", type="primary", use_container_width=True):
            if not title.strip():
                st.error("Evidence title is required.")
            else:
                _checkpoint(case)
                digest = supplied_hash.strip()
                final_uri = uri.strip()
                if uploaded is not None:
                    data = uploaded.getvalue()
                    digest = hashlib.sha256(data).hexdigest()
                    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
                    suffix = Path(uploaded.name).suffix[:12]
                    safe_id = re.sub(r"[^A-Za-z0-9_.-]", "_", artifact_id or _next_evidence_id(case))
                    destination = EVIDENCE_DIR / f"{safe_id}{suffix}"
                    destination.write_bytes(data)
                    final_uri = str(destination.relative_to(Path(__file__).resolve().parent))
                case.evidence.append(
                    EvidenceArtifact(
                        id=artifact_id or _next_evidence_id(case),
                        title=title,
                        kind=kind,
                        uri=final_uri,
                        description=description,
                        sha256=digest,
                        owner=owner,
                        collected_at=collected_at,
                        expires_at=expires_at,
                        status=status,
                        claim_ids=claim_ids,
                    )
                )
                st.session_state.assurance_case = case
                st.rerun()

    if case.evidence:
        st.markdown("#### Registered evidence")
        st.dataframe(
            pd.DataFrame([asdict(artifact) for artifact in case.evidence]),
            hide_index=True,
            use_container_width=True,
        )
        c1, c2 = st.columns([4, 1])
        remove_id = c1.selectbox("Select evidence to remove", [""] + [artifact.id for artifact in case.evidence])
        if c2.button("Remove evidence", disabled=not remove_id, use_container_width=True):
            _checkpoint(case)
            case.evidence = [artifact for artifact in case.evidence if artifact.id != remove_id]
            st.session_state.assurance_case = case
            st.rerun()
        preview_id = st.selectbox(
            "Preview evidence",
            [""] + [artifact.id for artifact in case.evidence],
            key="evidence_preview",
        )
        if preview_id:
            artifact = next(item for item in case.evidence if item.id == preview_id)
            st.markdown(f"#### {artifact.id} · {artifact.title}")
            st.write(artifact.description or "No description.")
            st.caption(
                f"Owner: {artifact.owner or 'Unassigned'} · Status: {artifact.status} · "
                f"SHA-256: {artifact.sha256 or 'Not recorded'}"
            )
            local_path = (Path(__file__).resolve().parent / artifact.uri).resolve() if artifact.uri else None
            project_root = Path(__file__).resolve().parent
            if local_path and local_path.is_relative_to(project_root) and local_path.exists():
                suffix = local_path.suffix.lower()
                if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
                    st.image(str(local_path), caption=artifact.title)
                elif suffix == ".pdf" and hasattr(st, "pdf"):
                    st.pdf(local_path.read_bytes(), height=650)
                elif suffix in {".txt", ".md", ".json", ".yaml", ".yml", ".csv", ".log", ".xml"}:
                    st.code(local_path.read_text(encoding="utf-8", errors="replace")[:20000])
                else:
                    st.download_button(
                        "Download evidence file",
                        local_path.read_bytes(),
                        file_name=local_path.name,
                        use_container_width=True,
                    )
            elif artifact.uri:
                st.code(artifact.uri)
    else:
        st.info("No evidence has been registered.")


def _render_argument_graph(case: AssuranceCase, evaluation: Evaluation, health: HealthReport) -> None:
    st.subheader("Argument and evidence graph")
    st.write(
        "Inspect claim decomposition, supporting and attacking proof-events, mitigation links, "
        "and evidence dependencies in one view."
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Claims", len(case.claims) + 1)
    c2.metric("Open defeaters", sum(len(items) for items in evaluation.unresolved_attacks.values()))
    c3.metric("Case health", f"{health.score}/100")
    st.markdown(
        """
        <div class="legend">
          <span><i style="background:#15803d"></i>Active / support</span>
          <span><i style="background:#b45309"></i>Clipped</span>
          <span><i style="background:#64748b"></i>Undecided</span>
          <span><i style="background:#be123c"></i>Attack</span>
          <span><i style="background:#4f46e5"></i>Mitigation / validation</span>
          <span><i style="background:#d97706"></i>Evidence</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    f1, f2, f3 = st.columns([1.2, 1.3, 1.5])
    graph_mode = f1.selectbox(
        "Graph mode",
        list(GRAPH_MODES),
        help="Change the graph emphasis without changing the assurance case.",
    )
    highlight_options = [""] + [case.top_claim_id] + [claim.id for claim in case.claims]
    highlight_claim = f2.selectbox(
        "Highlight claim path",
        highlight_options,
        format_func=lambda value: "No highlight" if not value else _claim_label(case, value),
        help="Dims unrelated nodes and emphasizes the selected claim's path to the top claim.",
    )
    search = f3.text_input("Search graph", placeholder="Claim, actor, evidence, event...")
    f4, f5 = st.columns(2)
    stage_options = sorted({event.time for event in case.events}, key=time_key)
    stage_filter = f4.multiselect(
        "Stages",
        stage_options,
        default=stage_options,
    )
    kind_filter = f5.multiselect("Event types", EVENT_TYPES, default=EVENT_TYPES)
    filtered_case = deepcopy(case)
    filtered_case.events = [
        event
        for event in filtered_case.events
        if event.time in stage_filter and event.kind in kind_filter
    ]
    if search.strip():
        needle = search.casefold()
        matching_claims = {
            claim.id for claim in filtered_case.claims
            if needle in " ".join([claim.id, claim.title, claim.statement, claim.owner]).casefold()
        }
        matching_events = [
            event for event in filtered_case.events
            if needle in " ".join([
                event.id, event.actor, event.kind, event.premise,
                event.local_claim, event.warrant,
            ]).casefold()
        ]
        matching_claims.update(
            evaluation.resolved_targets.get(event.id, "") for event in matching_events
        )
        filtered_case.claims = [claim for claim in filtered_case.claims if claim.id in matching_claims]
        filtered_case.events = [
            event for event in filtered_case.events
            if event in matching_events or evaluation.resolved_targets.get(event.id) in matching_claims
        ]
        filtered_case.evidence = [
            artifact for artifact in filtered_case.evidence
            if needle in " ".join([artifact.id, artifact.title, artifact.description, artifact.owner]).casefold()
            or bool(set(artifact.claim_ids) & matching_claims)
        ]
    st.caption(
        "Use the graph toolbar to zoom. The canvas is intentionally tall and scrollable so dense proof-event branches stay readable."
    )
    components.html(
        argument_graph_html(
            filtered_case,
            evaluation,
            mode=graph_mode,
            highlight_claim=highlight_claim,
        ),
        height=1040,
        scrolling=True,
    )
    st.download_button(
        "Download current graph SVG",
        argument_graph_svg(filtered_case, evaluation, mode=graph_mode, highlight_claim=highlight_claim),
        file_name="a2pec_argument_graph.svg",
        mime="image/svg+xml",
    )


def _render_case_library(case: AssuranceCase) -> None:
    st.subheader("Case library and immutable versions")
    st.write("Save named snapshots for audit, comparison, and later restoration.")
    with st.form("save_version_form"):
        c1, c2 = st.columns(2)
        author = c1.text_input("Author / reviewer", value="Assurance author")
        note = c2.text_input("Version note", placeholder="Initial baseline, review update, mitigation accepted...")
        if st.form_submit_button("Save new immutable version", type="primary", use_container_width=True):
            version = REPOSITORY.save_version(case, author, note)
            st.success(f"Saved {case.case_id} as version {version}.")

    cases = REPOSITORY.list_cases()
    if not cases:
        st.info("No saved cases yet.")
        return
    st.dataframe(pd.DataFrame(cases), hide_index=True, use_container_width=True)
    selected_case_id = st.selectbox(
        "Saved case",
        [item["case_id"] for item in cases],
        format_func=lambda value: next(
            f"{item['title']} · {value} · v{item['latest_version']}"
            for item in cases if item["case_id"] == value
        ),
    )
    versions = REPOSITORY.list_versions(selected_case_id)
    st.dataframe(pd.DataFrame(versions), hide_index=True, use_container_width=True)
    selected_version = st.selectbox(
        "Version",
        [item["version"] for item in versions],
        format_func=lambda value: next(
            f"v{item['version']} · {item['author']} · {item['created_at']} · {item['note'] or 'No note'}"
            for item in versions if item["version"] == value
        ),
    )
    if st.button("Load selected version into workspace", type="primary"):
        loaded = REPOSITORY.load_version(selected_case_id, int(selected_version))
        if loaded is not None:
            _checkpoint(case)
            st.session_state.assurance_case = loaded
            st.session_state.selected_stage = 0
            st.rerun()

    st.markdown("#### Compare baselines and change impact")
    d1, d2 = st.columns(2)
    base_version = d1.selectbox(
        "Baseline version",
        [item["version"] for item in versions],
        key="diff_base_version",
    )
    comparison_options = ["Current workspace"] + [
        f"Version {item['version']}" for item in versions if item["version"] != base_version
    ]
    comparison = d2.selectbox("Compare with", comparison_options)
    before = REPOSITORY.load_version(selected_case_id, int(base_version))
    if comparison == "Current workspace":
        after = case
    else:
        after = REPOSITORY.load_version(selected_case_id, int(comparison.split()[-1]))
    if before is not None and after is not None:
        diff = compare_cases(before, after)
        st.metric("Detected changes", diff.change_count)
        summary_rows = []
        for category, values in diff.to_dict().items():
            if category in {"state_changes", "affected_paths"}:
                continue
            for value in values:
                summary_rows.append({"Category": category.replace("_", " ").title(), "ID": value})
        if summary_rows:
            st.dataframe(pd.DataFrame(summary_rows), hide_index=True, use_container_width=True)
        if diff.state_changes:
            st.markdown("**Assurance-state changes**")
            st.dataframe(pd.DataFrame(diff.state_changes), hide_index=True, use_container_width=True)
        if diff.affected_paths:
            st.markdown("**Affected paths to the top claim**")
            st.code("\n".join(diff.affected_paths))
        if diff.change_count == 0:
            st.success("The selected baselines are identical.")


def _render_integrations(case: AssuranceCase) -> None:
    st.subheader("API and continuous evidence ingestion")
    st.write(
        "The optional REST service appends proof-events to immutable case versions. "
        "Connector normalization is available for GitHub, GitLab, SIEM, MLflow, and generic webhooks."
    )
    st.code(
        "$env:A2PEC_API_TOKEN='replace-with-a-secret'\n"
        "python -m uvicorn api:app --host 127.0.0.1 --port 8503",
        language="powershell",
    )
    st.caption("Interactive API documentation: http://localhost:8503/docs")
    c1, c2 = st.columns(2)
    if c1.button("Publish current baseline to API repository", use_container_width=True):
        version = REPOSITORY.save_version(case, "Streamlit workspace", "Published for REST/webhook ingestion")
        st.success(f"Published {case.case_id} version {version}.")
    c2.code(f"Case ID: {case.case_id}")

    st.markdown("#### Test connector normalization")
    source = st.selectbox("Connector", ["github", "gitlab", "siem", "mlflow", "generic"])
    target = st.selectbox("Target claim", [case.top_claim_id] + [claim.id for claim in case.claims])
    event_time = st.text_input("Assurance time", value=f"t{max(_stage_count(case) + 1, 1)}")
    examples = {
        "github": '{"workflow_run":{"name":"Security regression","conclusion":"success"},"sender":{"login":"github-actions"}}',
        "gitlab": '{"object_attributes":{"name":"Security pipeline","status":"failed"},"user_name":"gitlab-ci"}',
        "siem": '{"title":"Model integrity alert","severity":"high","source":"SIEM"}',
        "mlflow": '{"model_name":"Perception model","validation_status":"passed","user":"mlflow"}',
        "generic": '{"title":"External control check","status":"passed","actor":"Assurance tool"}',
    }
    payload_text = st.text_area("Webhook JSON payload", value=examples[source], height=150)
    if st.button("Ingest simulated webhook", type="primary", use_container_width=True):
        try:
            payload = json.loads(payload_text)
            event = normalize_webhook(
                source,
                payload,
                event_id=_next_event_id(case),
                target_claim=target,
                time=event_time,
                stage=f"{source.title()} webhook",
            )
            _checkpoint(case)
            case.events.append(event)
            st.session_state.assurance_case = case
            st.success(f"Created {event.id}: {event.kind} → {target}")
            st.rerun()
        except json.JSONDecodeError as exc:
            st.error(f"Invalid JSON payload: {exc}")

    with st.expander("REST endpoint summary"):
        st.code(
            "GET  /health\n"
            "GET  /cases\n"
            "POST /cases\n"
            "GET  /cases/{case_id}\n"
            "POST /cases/{case_id}/events\n"
            "POST /webhooks/{source}/{case_id}?target_claim=C1&time=t6",
            language="text",
        )


def _download_card(title: str, description: str, label: str, data: str | bytes, filename: str, mime: str) -> None:
    st.markdown(f"**{title}**")
    st.caption(description)
    st.download_button(label, data, file_name=filename, mime=mime, use_container_width=True)


def _render_interoperability(case: AssuranceCase, evaluation: Evaluation, health: HealthReport) -> None:
    st.subheader("Interoperability and reporting")
    st.write("Export the current assurance baseline for review, archiving, integration, or presentation.")
    html_data = html_report(case, evaluation, health)
    xml_data = sacm_exchange_xml(case, evaluation)
    svg_data = argument_graph_svg(case, evaluation)
    json_data = case_json(case)
    oscal_data = oscal_assessment_results(case, evaluation)
    with st.expander("Report customization", expanded=True):
        r1, r2, r3, r4 = st.columns(4)
        cover_title = r1.text_input("Cover title", value="A²PEC Assurance Report")
        author = r2.text_input("Report author")
        organization = r3.text_input("Organization")
        accent = r4.color_picker("Accent color", value="#2455d6")
        s1, s2, s3, s4, s5 = st.columns(5)
        include_claims = s1.checkbox("Claims", value=True)
        include_events = s2.checkbox("Proof-events", value=True)
        include_evidence = s3.checkbox("Evidence", value=True)
        include_reviews = s4.checkbox("Reviews", value=True)
        include_health = s5.checkbox("Health findings", value=True)
    report_options = ReportOptions(
        cover_title=cover_title,
        author=author,
        organization=organization,
        accent_color=accent,
        include_claims=include_claims,
        include_events=include_events,
        include_evidence=include_evidence,
        include_reviews=include_reviews,
        include_health=include_health,
    )
    final_top = evaluation.top_snapshots[-1] if evaluation.top_snapshots else {"status": UNDECIDED, "predicate": "Undecided"}
    st.markdown("#### Executive report package")
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Top claim state", STATUS[final_top["status"]][0])
    r2.metric("Health score", f"{health.score}/100")
    r3.metric("Open defeaters", sum(len(items) for items in evaluation.unresolved_attacks.values()))
    r4.metric("Report sections", sum([include_claims, include_events, include_evidence, include_reviews, include_health]) + 2)
    with st.expander("Preview temporal summary included in reports"):
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Time": stage.time,
                        "Stage": stage.label,
                        "Top state": STATUS[evaluation.top_snapshots[index]["status"]][0],
                        "Predicate": evaluation.top_snapshots[index]["predicate"],
                        "Critical fluent mix": (
                            f"{evaluation.top_snapshots[index]['active']} active / "
                            f"{evaluation.top_snapshots[index]['clipped']} clipped / "
                            f"{evaluation.top_snapshots[index]['undecided']} undecided"
                        ),
                    }
                    for index, stage in enumerate(evaluation.stages)
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )
    c1, c2, c3 = st.columns(3)
    with c1:
        _download_card("A²PEC JSON", "Complete lossless case exchange.", "Download JSON", json_data, "a2pec_case.json", "application/json")
    with c2:
        _download_card("SACM exchange XML", "A documented SACM 2.3 namespace profile; not a certification claim.", "Download SACM XML", xml_data, "a2pec_sacm_exchange.xml", "application/xml")
    with c3:
        _download_card("OSCAL Assessment Results", "NIST-style observations, evidence, risks, and remediation state.", "Download OSCAL JSON", oscal_data, "a2pec_oscal_assessment_results.json", "application/json")
    c4, c5, c6 = st.columns(3)
    with c4:
        _download_card("Integrity manifest", "SHA-256 digest for the exported JSON baseline.", "Download manifest", integrity_manifest(case), "a2pec_integrity_manifest.json", "application/json")
    with c5:
        _download_card("Proof-event ledger", "CSV for analysis and audit tooling.", "Download event CSV", events_csv(case, evaluation), "a2pec_proof_events.csv", "text/csv")
    with c6:
        _download_card("Health findings", "Machine-readable quality and completeness findings.", "Download health CSV", health_csv(health), "a2pec_case_health.csv", "text/csv")
    c7, c8, c9 = st.columns(3)
    with c7:
        _download_card("Argument graph", "Portable GSN-style SVG visualization.", "Download graph SVG", svg_data, "a2pec_argument_graph.svg", "image/svg+xml")
    with c8:
        _download_card("Standalone HTML report", "Claims, graph, proof ledger, and health findings.", "Download HTML report", html_data, "a2pec_assurance_report.html", "text/html")
    with c9:
        try:
            pdf_data = pdf_report(case, evaluation, health, report_options)
            _download_card("Printable PDF report", "Paginated assurance summary for review and archive.", "Download PDF report", pdf_data, "a2pec_assurance_report.pdf", "application/pdf")
        except RuntimeError as exc:
            st.warning(str(exc))

    st.markdown("#### Import OSCAL Assessment Results")
    oscal_upload = st.file_uploader("OSCAL JSON", type=["json"], key="oscal_import")
    if oscal_upload is not None and st.button("Import OSCAL as a new A²PEC case", type="primary"):
        try:
            imported = case_from_oscal(oscal_upload.getvalue().decode("utf-8"))
            _checkpoint(case)
            st.session_state.assurance_case = imported
            st.session_state.selected_stage = 0
            st.rerun()
        except Exception as exc:
            st.error(f"Could not import OSCAL: {exc}")

    with st.expander("SACM exchange profile notes"):
        st.markdown(
            """
            The XML maps top-level and decomposed claims, asserted inference/counter-evidence
            relations, proof-event actor/time metadata, and artifact assets into the SACM 2.3
            namespace. It is an interoperability profile for this prototype, not a declaration
            of full OMG conformance or tool qualification.
            """
        )
        st.code(xml_data[:6000], language="xml")


def _event_color(kind: str) -> str:
    return {
        "Support": "#15803d", "Validation": "#2455d6", "Mitigation": "#2455d6",
        "Undercut": "#c2410c", "Undermine": "#b91c1c", "Rebut": "#be123c",
    }.get(kind, "#64748b")


def _events_affecting_claim(case: AssuranceCase, evaluation: Evaluation, claim_id: str, through_time: str) -> list[ProofEvent]:
    return [
        event for event in case.events
        if evaluation.resolved_targets.get(event.id) == claim_id
        and time_key(event.time) <= time_key(through_time)
    ]


def _claim_label(case: AssuranceCase, claim_id: str) -> str:
    if claim_id == case.top_claim_id:
        return f"{case.top_claim_id} · Top claim"
    claim = next((item for item in case.claims if item.id == claim_id), None)
    return f"{claim.id} · {claim.title}" if claim else claim_id


def _render_argument_explanation(case: AssuranceCase, evaluation: Evaluation) -> None:
    st.subheader("Argument explanation")
    st.write(
        "Select a claim and a temporal stage to see why A²PEC currently treats it as Active, "
        "Clipped, or Undecided."
    )
    if not evaluation.stages:
        st.info("No temporal stages are available yet.")
        return
    target_options = [case.top_claim_id] + [claim.id for claim in case.claims]
    stage_labels = [f"{stage.time} · {stage.label}" for stage in evaluation.stages]
    default_stage = min(st.session_state.selected_stage, len(stage_labels) - 1)
    c1, c2 = st.columns([2, 2])
    target_id = c1.selectbox(
        "Explain claim",
        target_options,
        format_func=lambda value: _claim_label(case, value),
        key="argument_explain_claim",
    )
    stage_label = c2.selectbox(
        "At temporal stage",
        stage_labels,
        index=default_stage,
        key="argument_explain_stage",
    )
    stage_index = stage_labels.index(stage_label)
    selected_time = evaluation.stages[stage_index].time

    if target_id == case.top_claim_id:
        top = evaluation.top_snapshots[stage_index]
        status_label, color, _ = STATUS[top["status"]]
        snapshot = evaluation.claim_snapshots[stage_index] if evaluation.claim_snapshots else {}
        clipped = [claim.id for claim in case.claims if snapshot.get(claim.id, {}).get("status") == CLIPPED and claim.critical]
        undecided = [claim.id for claim in case.claims if snapshot.get(claim.id, {}).get("status") == UNDECIDED and claim.critical]
        if top["status"] == ACTIVE:
            reason = "All critical assurance fluents are active at this stage, so the top claim remains accepted by the localized A²PEC update rule."
            next_action = "Keep monitoring critical fluents and record new proof-events when operational evidence changes."
        elif top["status"] == CLIPPED:
            reason = f"The top claim is clipped because at least one critical branch is currently challenged: {', '.join(clipped) or 'unknown branch'}."
            next_action = "Add a mitigation or validation proof-event that explicitly resolves the open defeater on the clipped branch."
        else:
            reason = f"The top claim is undecided because some critical branches are unsupported or terminated: {', '.join(undecided) or 'unknown branch'}."
            next_action = "Add support, mitigation, or validation proof-events for the undecided critical branches."
        st.markdown(
            f"""
            <div class="argument-card" style="--accent:{color}">
              <h3>{html.escape(_claim_label(case, target_id))}: {html.escape(status_label)}</h3>
              <p><b>Temporal predicate:</b> {html.escape(top["predicate"])}</p>
              <p><b>Reason:</b> {html.escape(reason)}</p>
              <p><b>Critical-branch count:</b> {top["active"]} active, {top["clipped"]} clipped, {top["undecided"]} undecided.</p>
              <div class="next-action">{html.escape(next_action)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if snapshot:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Claim": claim.id,
                            "Title": claim.title,
                            "Critical": claim.critical,
                            "State": STATUS[snapshot[claim.id]["status"]][0],
                            "Predicate": snapshot[claim.id]["predicate"],
                            "Open attacks": ", ".join(snapshot[claim.id]["active_attacks"]) or "-",
                        }
                        for claim in case.claims
                    ]
                ),
                hide_index=True,
                use_container_width=True,
            )
        return

    claim = next((item for item in case.claims if item.id == target_id), None)
    if claim is None or not evaluation.claim_snapshots:
        st.info("Select a concrete subclaim to inspect its argument.")
        return
    state = evaluation.claim_snapshots[stage_index][target_id]
    status_label, color, _ = STATUS[state["status"]]
    events = _events_affecting_claim(case, evaluation, target_id, selected_time)
    support_events = [event for event in events if event.kind == "Support"]
    attack_ids = list(state["active_attacks"])
    resolved_ids = list(state["resolved_attacks"])
    latest_event = events[-1] if events else None
    if state["status"] == ACTIVE:
        reason = (
            "This fluent has effective support and no unresolved active defeater at the selected stage."
            if not attack_ids
            else "This fluent is active because its relevant defeaters have been explicitly mitigated or validated."
        )
        next_action = "Continue monitoring evidence freshness and append support events when new operational evidence arrives."
    elif state["status"] == CLIPPED:
        reason = f"This fluent is clipped by unresolved attack event(s): {', '.join(attack_ids)}."
        next_action = f"Create a Mitigation or Validation proof-event for {target_id} that resolves {', '.join(attack_ids)}."
    else:
        if attack_ids:
            reason = f"This fluent is undecided because rebuttal event(s) terminated the claim: {', '.join(attack_ids)}."
            next_action = f"Create a Mitigation or Validation proof-event for {target_id} that resolves {', '.join(attack_ids)}."
        else:
            reason = "This fluent is undecided because it has no effective support yet."
            next_action = f"Add a Support or Validation proof-event for {target_id}, with premise, local claim, warrant, and evidence."
    evidence_ids = sorted({
        evidence_id
        for event in events
        for evidence_id in event.evidence_ids
    })
    linked_evidence = [
        artifact for artifact in case.evidence
        if artifact.id in evidence_ids or target_id in artifact.claim_ids
    ]
    st.markdown(
        f"""
        <div class="argument-card" style="--accent:{color}">
          <h3>{html.escape(_claim_label(case, target_id))}: {html.escape(status_label)}</h3>
          <p><b>Claim statement:</b> {html.escape(claim.statement)}</p>
          <p><b>Assurance fluent:</b> {html.escape(claim.fluent)} · <b>Predicate:</b> {html.escape(state["predicate"])}</p>
          <p><b>Reason:</b> {html.escape(reason)}</p>
          <p><b>Latest local update:</b> {html.escape(latest_event.id + ' · ' + latest_event.kind if latest_event else 'No proof-event yet')}</p>
          <p><b>Support events:</b> {html.escape(', '.join(event.id for event in support_events) or 'None yet')} ·
             <b>Resolved attacks:</b> {html.escape(', '.join(resolved_ids) or 'None')}</p>
          <div class="next-action">{html.escape(next_action)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if events:
        st.markdown("#### Proof-events affecting this claim")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Event": event.id,
                        "Time": event.time,
                        "Stage": event.stage,
                        "Move": event.kind,
                        "Premise": event.premise,
                        "Local claim": event.local_claim,
                        "Warrant": event.warrant,
                        "Evidence": ", ".join(event.evidence_ids) or "-",
                        "Resolves": ", ".join(event.resolves) or "-",
                    }
                    for event in events
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )
    if linked_evidence:
        st.markdown("#### Evidence connected to this explanation")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Evidence": artifact.id,
                        "Title": artifact.title,
                        "Kind": artifact.kind,
                        "Owner": artifact.owner or "-",
                        "Status": artifact.status,
                        "Expiry": artifact.expires_at or "-",
                    }
                    for artifact in linked_evidence
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )


def _render_trace(case: AssuranceCase, evaluation: Evaluation) -> None:
    _render_argument_explanation(case, evaluation)
    st.divider()
    st.subheader("Proof-event trace")
    q1, q2, q3 = st.columns(3)
    search = q1.text_input("Search proof trace", placeholder="Claim, actor, warrant, evidence...")
    stage_filter = q2.multiselect(
        "Stages",
        [stage.time for stage in evaluation.stages],
        default=[stage.time for stage in evaluation.stages],
    )
    type_filter = q3.multiselect("Event types", EVENT_TYPES, default=EVENT_TYPES)
    f1, f2 = st.columns(2)
    actor_filter = f1.multiselect(
        "Actors",
        sorted({event.actor for event in case.events}),
        default=sorted({event.actor for event in case.events}),
    )
    unresolved_only = f2.checkbox("Unresolved attacks only", key="trace_unresolved")
    unresolved_ids = {
        event_id
        for values in evaluation.unresolved_attacks.values()
        for event_id in values
    }
    visible = [
        event for event in case.events
        if event.time in stage_filter
        and event.kind in type_filter
        and event.actor in actor_filter
        and (not unresolved_only or event.id in unresolved_ids)
        and (
            not search.strip()
            or search.casefold() in " ".join([
                event.id,
                event.actor,
                event.kind,
                event.premise,
                event.local_claim,
                event.warrant,
                " ".join(event.evidence_ids),
                evaluation.resolved_targets.get(event.id, ""),
            ]).casefold()
        )
    ]
    for event in visible:
        target = evaluation.resolved_targets.get(event.id) or "unresolved"
        st.markdown(
            f"""
            <div class="event-detail" style="--event:{_event_color(event.kind)}">
              <h4>{event.id} · {event.kind} → {target}</h4>
              <p><b>{event.time} · {event.stage}</b> · Actor: {event.actor} · {event.uncertainty} uncertainty</p>
              <p><b>Φ</b> {event.premise or "—"}</p>
              <p><b>c</b> {event.local_claim or "—"}</p>
              <p><b>w</b> {event.warrant or "—"}</p>
              <p><b>Evidence</b> {", ".join(event.evidence_ids) or "—"} · <b>Resolves</b> {", ".join(event.resolves) or "—"}</p>
              <p><b>Localized update</b> {target} → {case.top_claim_id}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    if not visible:
        st.info("No proof-events match the current filters.")

    st.subheader("Portable case file")
    payload = case_json(case)
    c1, c2 = st.columns(2)
    c1.download_button(
        "Download A²PEC JSON",
        payload,
        file_name="a2pec_assurance_case.json",
        mime="application/json",
        use_container_width=True,
    )
    uploaded = c2.file_uploader("Import A²PEC JSON", type=["json"])
    if uploaded is not None and st.button("Load imported case", type="primary"):
        try:
            data = json.loads(uploaded.getvalue().decode("utf-8"))
            _checkpoint(case)
            st.session_state.assurance_case = AssuranceCase.from_dict(data)
            st.session_state.selected_stage = 0
            st.rerun()
        except Exception as exc:
            st.error(f"Could not import case: {exc}")


def _render_method() -> None:
    st.subheader("Evaluation method")
    st.write(
        "A²PEC treats assurance as a temporal, multi-actor, defeasible argument. "
        "Each proof-event changes only its target branch and the path from that branch to the top claim."
    )
    st.markdown(
        """
        1. **Support** applies `Initiates`, or `ActiveAt` when assurance is sustained.
        2. **Undercut** attacks the warrant and applies `Clipped`.
        3. **Undermine** attacks premises or evidence and applies `Clipped`.
        4. **Rebut** attacks the claim and applies `Terminates`; the visible state becomes Undecided.
        5. **Mitigation / Validation** applies `ReValidated` only when it explicitly resolves the
           relevant defeater. Additional support does not silently erase an open attack.
        6. The top claim is Active only when every critical fluent is Active; it is Clipped when any
           critical fluent is Clipped; otherwise it is Undecided.
        """
    )
    st.info(
        "This prototype implements the paper's compact localized-update kernel. "
        "It does not assign regulatory acceptance thresholds or replace expert review."
    )


def _render_about() -> None:
    st.subheader("About this project")
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown(
            """
            <div class="about-card">
              <h3>Project identity</h3>
              <p><b>A<sup>2</sup>PEC Assurance Studio</b> supports living cybersecurity assurance
              cases through temporal fluents, defeasible argumentation, evidence, review decisions,
              and argumentation-based proof-events.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""
            <div class="about-card">
              <h3>Author</h3>
              <p><b>Name:</b> {html.escape(PROJECT_AUTHOR)}</p>
              <p><b>Affiliation:</b> {html.escape(PROJECT_AFFILIATION)}</p>
              <p><b>Contact:</b> <a href="mailto:{html.escape(PROJECT_EMAIL)}">{html.escape(PROJECT_EMAIL)}</a></p>
              <p><b>Repository:</b> A<sup>2</sup>PEC Assurance Studio standalone project</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""
            <div class="about-card">
              <h3>Rights and permitted use</h3>
              <p>{html.escape(PROJECT_RIGHTS)}</p>
              <p>{html.escape(PROJECT_USAGE)}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            """
            <div class="about-card">
              <h3>Communication</h3>
              <p>Use the contact below for questions, academic discussion, or collaboration requests.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.code(PROJECT_EMAIL, language="text")
        st.markdown(
            """
            <div class="about-card">
              <h3>Suggested citation</h3>
              <p>Use this text when referencing the prototype in slides, reports, or academic material.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.code(PROJECT_CITATION, language="text")


def main() -> None:
    _ensure_state()
    case: AssuranceCase = st.session_state.assurance_case
    evaluation = evaluate_case(case)
    health = assess_case_health(case, evaluation)
    _hero(case)
    page = _render_sidebar(case, evaluation)
    _render_page_explanation(page)

    if page == "Dashboard":
        _render_dashboard(case, evaluation, health)
    elif page == "Temporal board":
        _render_temporal_board(case, evaluation, health)
    elif page == "Assurance studio":
        _render_studio(case, evaluation)
    elif page == "Reviews & approvals":
        _render_reviews(case)
    elif page == "Evidence registry":
        _render_evidence_registry(case)
    elif page == "Argument graph":
        _render_argument_graph(case, evaluation, health)
    elif page == "Notifications":
        _render_notifications(health)
    elif page == "Case library":
        _render_case_library(case)
    elif page == "API & integrations":
        _render_integrations(case)
    elif page == "Interoperability & reports":
        _render_interoperability(case, evaluation, health)
    elif page == "Proof trace":
        _render_trace(case, evaluation)
    else:
        _render_about()


if __name__ == "__main__":
    main()
