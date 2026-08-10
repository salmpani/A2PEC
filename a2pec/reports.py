"""Interoperability formats and assurance report generation."""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

from .engine import Evaluation
from .graph import argument_graph_svg
from .health import HealthReport
from .schema import AssuranceCase


SACM_NS = "http://www.omg.org/spec/SACM/20220301"
ET.register_namespace("sacm", SACM_NS)


@dataclass
class ReportOptions:
    cover_title: str = "A²PEC Assurance Report"
    author: str = ""
    organization: str = ""
    accent_color: str = "#2455d6"
    include_claims: bool = True
    include_events: bool = True
    include_evidence: bool = True
    include_reviews: bool = True
    include_health: bool = True


def case_json(case: AssuranceCase) -> str:
    return json.dumps(case.to_dict(), indent=2, ensure_ascii=False)


def integrity_manifest(case: AssuranceCase) -> str:
    payload = case_json(case).encode("utf-8")
    return json.dumps(
        {
            "schema": "a2pec-integrity-manifest/1.0",
            "case_id": case.case_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "algorithm": "SHA-256",
            "digest": hashlib.sha256(payload).hexdigest(),
        },
        indent=2,
    )


def events_csv(case: AssuranceCase, evaluation: Evaluation) -> str:
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["id", "time", "stage", "type", "target", "actor", "uncertainty", "evidence", "resolves", "premise", "local_claim", "warrant"])
    for event in case.events:
        writer.writerow([
            event.id, event.time, event.stage, event.kind,
            evaluation.resolved_targets.get(event.id, ""), event.actor, event.uncertainty,
            ";".join(event.evidence_ids), ";".join(event.resolves),
            event.premise, event.local_claim, event.warrant,
        ])
    return output.getvalue()


def health_csv(report: HealthReport) -> str:
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["severity", "code", "node_id", "message", "recommendation"])
    for issue in report.issues:
        writer.writerow([issue.severity, issue.code, issue.node_id, issue.message, issue.recommendation])
    return output.getvalue()


def sacm_exchange_xml(case: AssuranceCase, evaluation: Evaluation) -> str:
    """Return an exchange-oriented SACM subset.

    The export uses SACM 2.3 namespace concepts and stable identifiers. It is
    intentionally described as a profile rather than claimed as a full
    conformance implementation.
    """

    root = ET.Element(f"{{{SACM_NS}}}AssuranceCasePackage", {
        "id": case.case_id,
        "name": case.title,
        "profile": "A2PEC-SACM-exchange-1.0",
    })
    argument = ET.SubElement(root, f"{{{SACM_NS}}}ArgumentationPackage", {"id": f"{case.case_id}-argument"})
    ET.SubElement(argument, f"{{{SACM_NS}}}Claim", {
        "id": case.top_claim_id,
        "content": case.top_claim,
        "isAbstract": "false",
    })
    for claim in case.claims:
        ET.SubElement(argument, f"{{{SACM_NS}}}Claim", {
            "id": claim.id,
            "content": claim.statement,
            "parent": claim.parent_id,
            "critical": str(claim.critical).lower(),
            "fluent": claim.fluent,
        })
        for parent_index, parent_id in enumerate(claim.parent_ids, start=1):
            ET.SubElement(argument, f"{{{SACM_NS}}}AssertedInference", {
                "id": f"decompose-{claim.id}-{parent_index}",
                "source": claim.id,
                "target": parent_id,
                "a2pecNodeType": claim.node_type,
                "owner": claim.owner,
            })
    for event in case.events:
        target = evaluation.resolved_targets.get(event.id, event.target_id)
        relation = "AssertedInference" if event.kind in {"Support", "Mitigation", "Validation"} else "AssertedCounterEvidence"
        ET.SubElement(argument, f"{{{SACM_NS}}}{relation}", {
            "id": event.id,
            "source": event.id,
            "target": target,
            "a2pecType": event.kind,
            "time": event.time,
            "actor": event.actor,
            "resolves": " ".join(event.resolves),
        })
    artifacts = ET.SubElement(root, f"{{{SACM_NS}}}ArtifactPackage", {"id": f"{case.case_id}-artifacts"})
    for item in case.evidence:
        ET.SubElement(artifacts, f"{{{SACM_NS}}}ArtifactAsset", {
            "id": item.id,
            "name": item.title,
            "uri": item.uri,
            "sha256": item.sha256,
            "status": item.status,
        })
    for review in case.reviews:
        ET.SubElement(artifacts, f"{{{SACM_NS}}}ArtifactAsset", {
            "id": review.id,
            "name": f"{review.decision} review for {review.target_id}",
            "reviewer": review.reviewer,
            "target": review.target_id,
            "createdAt": review.created_at,
        })
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def html_report(case: AssuranceCase, evaluation: Evaluation, health: HealthReport) -> str:
    final_top = evaluation.top_snapshots[-1] if evaluation.top_snapshots else {"status": "undecided", "predicate": "Undecided"}
    claims = "".join(
        f"<tr><td>{html.escape(claim.id)}</td><td>{html.escape(claim.statement)}</td><td>{html.escape(claim.fluent)}</td><td>{'Yes' if claim.critical else 'No'}</td></tr>"
        for claim in case.claims
    )
    events = "".join(
        f"<tr><td>{html.escape(event.id)}</td><td>{html.escape(event.time)}</td><td>{html.escape(event.kind)}</td><td>{html.escape(evaluation.resolved_targets.get(event.id, ''))}</td><td>{html.escape(event.actor)}</td><td>{html.escape(', '.join(event.resolves) or '-')}</td></tr>"
        for event in case.events
    )
    issues = "".join(
        f"<tr><td>{html.escape(issue.severity.upper())}</td><td>{html.escape(issue.code)}</td><td>{html.escape(issue.node_id)}</td><td>{html.escape(issue.message)}</td></tr>"
        for issue in health.issues
    ) or "<tr><td colspan='4'>No health issues detected.</td></tr>"
    evidence = "".join(
        f"<tr><td>{html.escape(item.id)}</td><td>{html.escape(item.title)}</td><td>{html.escape(item.owner or '-')}</td><td>{html.escape(item.status)}</td><td>{html.escape(item.expires_at or '-')}</td></tr>"
        for item in case.evidence
    ) or "<tr><td colspan='5'>No evidence registered.</td></tr>"
    reviews = "".join(
        f"<tr><td>{html.escape(item.id)}</td><td>{html.escape(item.target_id)}</td><td>{html.escape(item.decision)}</td><td>{html.escape(item.reviewer)}</td><td>{html.escape(item.comment or '-')}</td></tr>"
        for item in case.reviews
    ) or "<tr><td colspan='5'>No review decisions recorded.</td></tr>"
    timeline = "".join(
        f"<tr><td>{html.escape(stage.time)}</td><td>{html.escape(stage.label)}</td><td>{html.escape(evaluation.top_snapshots[index]['status'].title())}</td><td>{html.escape(evaluation.top_snapshots[index]['predicate'])}</td><td>{evaluation.top_snapshots[index]['active']} active / {evaluation.top_snapshots[index]['clipped']} clipped / {evaluation.top_snapshots[index]['undecided']} undecided</td></tr>"
        for index, stage in enumerate(evaluation.stages)
    ) or "<tr><td colspan='5'>No temporal stages recorded.</td></tr>"
    event_lookup = {event.id: event for event in case.events}
    open_defeaters = "".join(
        f"<tr><td>{html.escape(claim_id)}</td><td>{html.escape(event_id)}</td><td>{html.escape(event_lookup[event_id].kind if event_id in event_lookup else 'Attack')}</td><td>{html.escape(event_lookup[event_id].local_claim if event_id in event_lookup else '-')}</td></tr>"
        for claim_id, event_ids in evaluation.unresolved_attacks.items()
        for event_id in event_ids
    ) or "<tr><td colspan='4'>No unresolved defeaters.</td></tr>"
    svg = argument_graph_svg(case, evaluation)
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(case.title)}</title>
<style>body{{font:15px Arial,sans-serif;color:#17233b;max-width:1220px;margin:36px auto;padding:0 24px;line-height:1.55;background:#f6f8fc}}h1,h2{{color:#101c4f}}h2{{margin-top:30px}}
.hero{{padding:30px;background:linear-gradient(125deg,#101c4f,#173b8f 68%,#0f766e);color:white;border-radius:18px;box-shadow:0 18px 38px rgba(16,28,79,.18)}}.hero h1{{color:white;margin:4px 0 8px;font-size:34px}}.hero p{{max-width:900px;color:#dbeafe}}
.metrics{{display:flex;gap:12px;margin:18px 0;flex-wrap:wrap}}.metric{{padding:14px 18px;border:1px solid #dbe4ef;border-radius:12px;min-width:160px;background:white;box-shadow:0 4px 14px rgba(15,23,42,.05)}}.metric b{{display:block;color:#64748b;font-size:12px;text-transform:uppercase;letter-spacing:.04em}}.metric span{{display:block;font-size:24px;font-weight:700;margin-top:5px}}
table{{border-collapse:collapse;width:100%;margin:10px 0 24px}}th,td{{border:1px solid #dbe4ef;padding:8px;text-align:left;vertical-align:top}}th{{background:#eff6ff}}
.graph{{overflow:auto;border:1px solid #dbe4ef;border-radius:12px;background:white}}.graph svg{{min-width:1000px;width:100%;height:auto}}
footer{{margin-top:30px;color:#64748b;font-size:12px}}</style></head><body>
<section class="hero"><div>A<sup>2</sup>PEC ASSURANCE REPORT</div><h1>{html.escape(case.title)}</h1><p>{html.escape(case.top_claim)}</p></section>
<div class="metrics"><div class="metric"><b>Current state</b><span>{html.escape(final_top['status'].title())}</span>{html.escape(final_top['predicate'])}</div>
<div class="metric"><b>Health score</b><span>{health.score}/100</span></div><div class="metric"><b>Proof-events</b><span>{len(case.events)}</span></div>
<div class="metric"><b>Evidence artifacts</b><span>{len(case.evidence)}</span></div><div class="metric"><b>Open defeaters</b><span>{sum(len(items) for items in evaluation.unresolved_attacks.values())}</span></div></div>
<h2>Executive summary</h2><p>{html.escape(case.description or 'No case description provided.')}</p>
<h2>Temporal assurance summary</h2><table><tr><th>Time</th><th>Stage</th><th>Top state</th><th>Predicate</th><th>Critical fluent mix</th></tr>{timeline}</table>
<h2>Unresolved defeaters</h2><table><tr><th>Claim</th><th>Event</th><th>Type</th><th>Local claim</th></tr>{open_defeaters}</table>
<h2>Argument graph</h2><div class="graph">{svg}</div>
<h2>Claims and fluents</h2><table><tr><th>ID</th><th>Claim</th><th>Fluent</th><th>Critical</th></tr>{claims}</table>
<h2>Proof-event ledger</h2><table><tr><th>ID</th><th>Time</th><th>Type</th><th>Target</th><th>Actor</th><th>Resolves</th></tr>{events}</table>
<h2>Evidence registry</h2><table><tr><th>ID</th><th>Artifact</th><th>Owner</th><th>Status</th><th>Expiry</th></tr>{evidence}</table>
<h2>Review decisions</h2><table><tr><th>ID</th><th>Target</th><th>Decision</th><th>Reviewer</th><th>Rationale</th></tr>{reviews}</table>
<h2>Case-health findings</h2><table><tr><th>Severity</th><th>Code</th><th>Node</th><th>Finding</th></tr>{issues}</table>
<footer>Generated by A<sup>2</sup>PEC Assurance Studio · {datetime.now(timezone.utc).isoformat()} · Research prototype</footer>
</body></html>"""


def pdf_report(
    case: AssuranceCase,
    evaluation: Evaluation,
    health: HealthReport,
    options: ReportOptions | None = None,
) -> bytes:
    options = options or ReportOptions()
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError as exc:
        raise RuntimeError("ReportLab is required for PDF reports.") from exc

    output = io.BytesIO()
    accent = colors.HexColor(options.accent_color)
    document = SimpleDocTemplate(
        output, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title=f"{options.cover_title} - {case.title}",
        author=options.author,
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], textColor=accent, alignment=TA_CENTER, spaceAfter=10, fontSize=27, leading=32))
    styles.add(ParagraphStyle(name="SmallBody", parent=styles["BodyText"], fontSize=8.5, leading=11))
    story = [
        Spacer(1, 38 * mm),
        Paragraph(html.escape(options.cover_title).replace("²", "<super>2</super>"), styles["ReportTitle"]),
        Paragraph(html.escape(case.title), styles["Heading1"]),
        Paragraph(f"<b>{html.escape(case.top_claim_id)}:</b> {html.escape(case.top_claim)}", styles["BodyText"]),
        Spacer(1, 12),
    ]
    if options.author:
        story.append(Paragraph(f"<b>Prepared by:</b> {html.escape(options.author)}", styles["BodyText"]))
    if options.organization:
        story.append(Paragraph(f"<b>Organization:</b> {html.escape(options.organization)}", styles["BodyText"]))
    story.extend([
        Spacer(1, 8),
        Paragraph(f"<b>Case ID:</b> {html.escape(case.case_id)}", styles["BodyText"]),
        Paragraph(f"<b>Generated:</b> {datetime.now(timezone.utc).isoformat()}", styles["BodyText"]),
        PageBreak(),
        Paragraph("Assurance summary", styles["Heading1"]),
    ])
    top = evaluation.top_snapshots[-1] if evaluation.top_snapshots else {"status": "undecided", "predicate": "Undecided"}
    summary = Table(
        [
            ["Current state", "Health", "Claims", "Events", "Evidence"],
            [f"{top['status'].title()} / {top['predicate']}", f"{health.score}/100", str(len(case.claims)), str(len(case.events)), str(len(case.evidence))],
        ],
        colWidths=[37 * mm, 28 * mm, 25 * mm, 25 * mm, 28 * mm],
    )
    summary.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(summary)
    story.extend([
        Spacer(1, 10),
        Paragraph("Executive summary", styles["Heading2"]),
        Paragraph(html.escape(case.description or "No case description provided."), styles["BodyText"]),
        Spacer(1, 8),
        Paragraph("Temporal assurance summary", styles["Heading2"]),
    ])
    stage_rows = [["Time", "Stage", "Top state", "Predicate", "Critical fluents"]] + [
        [
            stage.time,
            Paragraph(html.escape(stage.label), styles["SmallBody"]),
            evaluation.top_snapshots[index]["status"].title(),
            evaluation.top_snapshots[index]["predicate"],
            f"{evaluation.top_snapshots[index]['active']} active / {evaluation.top_snapshots[index]['clipped']} clipped / {evaluation.top_snapshots[index]['undecided']} undecided",
        ]
        for index, stage in enumerate(evaluation.stages)
    ]
    stage_table = Table(stage_rows, repeatRows=1, colWidths=[16 * mm, 58 * mm, 26 * mm, 28 * mm, 44 * mm])
    stage_table.setStyle(_pdf_table_style(colors, accent))
    story.extend([stage_table, Spacer(1, 12)])
    story.append(Paragraph("Open defeaters", styles["Heading2"]))
    event_lookup = {event.id: event for event in case.events}
    defeater_rows = [["Claim", "Event", "Type", "Local claim"]] + [
        [
            claim_id,
            event_id,
            event_lookup[event_id].kind if event_id in event_lookup else "Attack",
            Paragraph(html.escape(event_lookup[event_id].local_claim if event_id in event_lookup else "-"), styles["SmallBody"]),
        ]
        for claim_id, event_ids in evaluation.unresolved_attacks.items()
        for event_id in event_ids
    ]
    if len(defeater_rows) == 1:
        defeater_rows.append(["-", "-", "None", "No unresolved defeaters."])
    defeater_table = Table(defeater_rows, repeatRows=1, colWidths=[20 * mm, 22 * mm, 28 * mm, 102 * mm])
    defeater_table.setStyle(_pdf_table_style(colors, accent))
    story.extend([defeater_table, Spacer(1, 14)])
    if options.include_health and not health.issues:
        story.extend([
            Spacer(1, 8),
            Paragraph("<b>Case health:</b> No health issues detected.", styles["BodyText"]),
        ])
    story.append(Spacer(1, 14))
    if options.include_claims:
        story.append(Paragraph("Claims and assurance fluents", styles["Heading2"]))
        claim_rows = [["ID", "Type", "Claim", "Fluent", "Status"]] + [
            [claim.id, claim.node_type, Paragraph(html.escape(claim.statement), styles["SmallBody"]), claim.fluent, claim.workflow_status]
            for claim in case.claims
        ]
        claim_table = Table(claim_rows, repeatRows=1, colWidths=[12 * mm, 23 * mm, 75 * mm, 38 * mm, 24 * mm])
        claim_table.setStyle(_pdf_table_style(colors, accent))
        story.extend([claim_table, Spacer(1, 14)])
    if options.include_events:
        story.extend([PageBreak(), Paragraph("Proof-event ledger", styles["Heading2"])])
        event_rows = [["ID", "Time", "Type", "Target", "Actor", "Resolves"]] + [
            [event.id, event.time, event.kind, evaluation.resolved_targets.get(event.id, ""), event.actor, ", ".join(event.resolves) or "-"]
            for event in case.events
        ]
        event_table = Table(event_rows, repeatRows=1, colWidths=[17 * mm, 15 * mm, 26 * mm, 20 * mm, 55 * mm, 37 * mm])
        event_table.setStyle(_pdf_table_style(colors, accent))
        story.extend([event_table, Spacer(1, 14)])
    if options.include_evidence:
        story.append(Paragraph("Evidence registry", styles["Heading2"]))
        evidence_rows = [["ID", "Artifact", "Owner", "Status", "Expiry"]] + [
            [item.id, Paragraph(html.escape(item.title), styles["SmallBody"]), item.owner or "-", item.status, item.expires_at or "-"]
            for item in case.evidence
        ]
        evidence_table = Table(evidence_rows, repeatRows=1, colWidths=[18 * mm, 70 * mm, 40 * mm, 24 * mm, 24 * mm])
        evidence_table.setStyle(_pdf_table_style(colors, accent))
        story.extend([evidence_table, Spacer(1, 14)])
    if options.include_reviews:
        story.append(Paragraph("Review and approval history", styles["Heading2"]))
        review_rows = [["ID", "Target", "Decision", "Reviewer", "Rationale"]] + [
            [item.id, item.target_id, item.decision, item.reviewer, Paragraph(html.escape(item.comment or "-"), styles["SmallBody"])]
            for item in case.reviews
        ]
        if len(review_rows) == 1:
            review_rows.append(["-", "-", "No decisions", "-", "-"])
        review_table = Table(review_rows, repeatRows=1, colWidths=[16 * mm, 22 * mm, 28 * mm, 44 * mm, 66 * mm])
        review_table.setStyle(_pdf_table_style(colors, accent))
        story.extend([review_table, Spacer(1, 14)])
    if options.include_health and health.issues:
        story.append(Paragraph("Case-health findings", styles["Heading2"]))
        issue_rows = [["Severity", "Code", "Node", "Finding"]] + [
            [issue.severity.upper(), issue.code, issue.node_id, Paragraph(html.escape(issue.message), styles["SmallBody"])]
            for issue in health.issues
        ]
        issue_table = Table(issue_rows, repeatRows=1, colWidths=[23 * mm, 41 * mm, 26 * mm, 80 * mm])
        issue_table.setStyle(_pdf_table_style(colors, accent))
        story.append(issue_table)

    def footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(18 * mm, 10 * mm, f"A²PEC Assurance Studio · {case.case_id}")
        canvas.drawRightString(192 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()


def _pdf_table_style(colors, accent=None):
    from reportlab.platypus import TableStyle
    accent = accent or colors.HexColor("#2455d6")
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ])
