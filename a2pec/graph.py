"""Dependency graph rendering for claims, events, evidence, and defeaters."""

from __future__ import annotations

import html
from collections import defaultdict
from typing import Literal

from .engine import ACTIVE, CLIPPED, UNDECIDED, Evaluation
from .schema import AssuranceCase, Claim, EvidenceArtifact


GraphMode = Literal[
    "Full graph",
    "Claims only",
    "Open defeaters",
    "Evidence links",
    "Mitigation chain",
]

GRAPH_MODES: tuple[GraphMode, ...] = (
    "Full graph",
    "Claims only",
    "Open defeaters",
    "Evidence links",
    "Mitigation chain",
)

ATTACK_KINDS = {"Rebut", "Undercut", "Undermine"}
RESTORE_KINDS = {"Mitigation", "Validation"}
STATUS_STYLES = {
    ACTIVE: ("Active", "#15803d", "#dcfce7"),
    CLIPPED: ("Clipped", "#b45309", "#ffedd5"),
    UNDECIDED: ("Undecided", "#64748b", "#f1f5f9"),
}


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _short(value: object, limit: int) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= limit else f"{text[: max(0, limit - 1)]}…"


def _claim_lookup(case: AssuranceCase) -> dict[str, Claim]:
    return {claim.id: claim for claim in case.claims}


def _final_claim_status(evaluation: Evaluation, claim_id: str) -> str:
    if not evaluation.claim_snapshots:
        return UNDECIDED
    return evaluation.claim_snapshots[-1].get(claim_id, {}).get("status", UNDECIDED)


def _top_status(evaluation: Evaluation) -> str:
    if not evaluation.top_snapshots:
        return UNDECIDED
    return evaluation.top_snapshots[-1].get("status", UNDECIDED)


def _ancestor_path(case: AssuranceCase, claim_id: str) -> set[str]:
    claim_map = _claim_lookup(case)
    path: set[str] = set()

    def visit(current: str) -> None:
        if current in path:
            return
        path.add(current)
        claim = claim_map.get(current)
        if claim is None:
            return
        for parent in claim.parent_ids:
            path.add(parent)
            if parent in claim_map:
                visit(parent)

    if claim_id == case.top_claim_id:
        return {case.top_claim_id}
    visit(claim_id)
    path.add(case.top_claim_id)
    return path


def _visible_claim_ids(case: AssuranceCase, evaluation: Evaluation, mode: GraphMode) -> set[str]:
    claim_ids = {claim.id for claim in case.claims}
    if mode in {"Full graph", "Claims only", "Evidence links"}:
        return claim_ids
    if mode == "Open defeaters":
        affected = set(evaluation.unresolved_attacks)
        if not affected:
            return claim_ids
        visible = set(affected)
        for claim_id in list(affected):
            visible.update(_ancestor_path(case, claim_id) & claim_ids)
        return visible
    if mode == "Mitigation chain":
        relevant = {
            evaluation.resolved_targets.get(event.id, "")
            for event in case.events
            if event.kind in ATTACK_KINDS | RESTORE_KINDS or event.resolves
        }
        relevant.discard("")
        if not relevant:
            return claim_ids
        visible = set(relevant)
        for claim_id in list(relevant):
            visible.update(_ancestor_path(case, claim_id) & claim_ids)
        return visible
    return claim_ids


def _visible_event_ids(case: AssuranceCase, evaluation: Evaluation, mode: GraphMode) -> set[str]:
    if mode in {"Claims only", "Evidence links"}:
        return set()
    all_ids = {event.id for event in case.events}
    if mode == "Full graph":
        return all_ids
    unresolved = {
        event_id
        for event_ids in evaluation.unresolved_attacks.values()
        for event_id in event_ids
    }
    if mode == "Open defeaters":
        if not unresolved:
            return set()
        return {
            event.id
            for event in case.events
            if event.id in unresolved or bool(set(event.resolves) & unresolved)
        }
    if mode == "Mitigation chain":
        attack_ids = {event.id for event in case.events if event.kind in ATTACK_KINDS}
        return {
            event.id
            for event in case.events
            if event.kind in ATTACK_KINDS | RESTORE_KINDS
            or bool(set(event.resolves) & attack_ids)
        }
    return all_ids


def _edge_class(base: str, highlighted: bool, has_highlight: bool) -> str:
    classes = ["edge", base]
    if has_highlight:
        classes.append("highlight" if highlighted else "dim")
    return " ".join(classes)


def _node_class(base: str, highlighted: bool, has_highlight: bool, *extra: str) -> str:
    classes = ["node", base, *[item for item in extra if item]]
    if has_highlight:
        classes.append("highlight" if highlighted else "dim")
    return " ".join(classes)


def _claim_node(
    claim: Claim,
    evaluation: Evaluation,
    x: float,
    y: float,
    highlighted: bool,
    has_highlight: bool,
) -> str:
    status = _final_claim_status(evaluation, claim.id)
    label, color, background = STATUS_STYLES[status]
    return (
        f"<g class='{_node_class('claim', highlighted, has_highlight, status)}' "
        f"data-title='{_esc(claim.id + ' · ' + claim.title)}' "
        f"data-detail='{_esc(claim.statement)}'>"
        f"<rect x='{x-128:.1f}' y='{y:.1f}' width='256' height='96' rx='16'/>"
        f"<text class='node-title' x='{x:.1f}' y='{y+29:.1f}'>{_esc(claim.id)} · {_esc(_short(claim.title, 30))}</text>"
        f"<text class='node-subtitle' x='{x:.1f}' y='{y+53:.1f}'>{_esc(claim.node_type)} · {_esc(_short(claim.fluent, 30))}</text>"
        f"<rect class='status-badge' x='{x-54:.1f}' y='{y+66:.1f}' width='108' height='22' rx='11' "
        f"fill='{background}' stroke='{color}'/>"
        f"<text class='status-text' x='{x:.1f}' y='{y+82:.1f}' fill='{color}'>{_esc(label)}</text>"
        "</g>"
    )


def _evidence_node(
    artifact: EvidenceArtifact,
    x: float,
    y: float,
    highlighted: bool,
    has_highlight: bool,
) -> str:
    return (
        f"<g class='{_node_class('evidence', highlighted, has_highlight)}' "
        f"data-title='{_esc(artifact.id + ' · ' + artifact.title)}' "
        f"data-detail='{_esc(artifact.description or artifact.uri)}'>"
        f"<rect x='{x-112:.1f}' y='{y:.1f}' width='224' height='76' rx='14'/>"
        f"<text class='node-title' x='{x:.1f}' y='{y+28:.1f}'>{_esc(artifact.id)} · {_esc(_short(artifact.kind, 22))}</text>"
        f"<text class='node-subtitle' x='{x:.1f}' y='{y+52:.1f}'>{_esc(_short(artifact.title, 30))}</text>"
        "</g>"
    )


def argument_graph_svg(
    case: AssuranceCase,
    evaluation: Evaluation,
    *,
    mode: GraphMode = "Full graph",
    highlight_claim: str = "",
) -> str:
    """Return a readable, presentation-oriented SVG argument graph."""

    if mode not in GRAPH_MODES:
        mode = "Full graph"

    claim_map = _claim_lookup(case)
    visible_claim_ids = _visible_claim_ids(case, evaluation, mode)
    visible_events = _visible_event_ids(case, evaluation, mode)
    visible_claims = [claim for claim in case.claims if claim.id in visible_claim_ids]
    columns = max(len(visible_claims), 1)
    width = max(1380, columns * 330)
    top_x = width / 2
    has_highlight = bool(highlight_claim)
    highlight_path = _ancestor_path(case, highlight_claim) if highlight_claim else set()

    events_by_claim: dict[str, list] = defaultdict(list)
    for event in case.events:
        target = evaluation.resolved_targets.get(event.id, "")
        if event.id in visible_events and target in visible_claim_ids:
            events_by_claim[target].append(event)

    depth_cache: dict[str, int] = {}

    def claim_depth(claim_id: str, path: set[str] | None = None) -> int:
        if claim_id in depth_cache:
            return depth_cache[claim_id]
        path = set(path or ())
        if claim_id in path or claim_id not in claim_map:
            return 1
        path.add(claim_id)
        claim = claim_map[claim_id]
        parents = [parent for parent in claim.parent_ids if parent in claim_map and parent in visible_claim_ids]
        depth = 1 + max((claim_depth(parent, path) for parent in parents), default=0)
        depth_cache[claim_id] = depth
        return depth

    claim_x = {
        claim.id: 170 + index * ((width - 340) / max(columns - 1, 1))
        for index, claim in enumerate(visible_claims)
    }
    claim_y = {claim.id: 175 + claim_depth(claim.id) * 145 for claim in visible_claims}
    events_base = max(claim_y.values(), default=235) + 150
    max_events = max((len(value) for value in events_by_claim.values()), default=0)
    show_evidence = mode in {"Full graph", "Evidence links"}
    evidence_y = events_base + max(max_events, 1) * 112 + 120
    graph_bottom = evidence_y + 98 if show_evidence else events_base + max(max_events, 1) * 112 + 30
    legend_y = graph_bottom + 50
    height = legend_y + 130

    lines: list[str] = []
    nodes: list[str] = []
    edge_labels: list[str] = []

    top_status = _top_status(evaluation)
    top_label, top_color, top_background = STATUS_STYLES[top_status]
    top_highlight = not has_highlight or case.top_claim_id in highlight_path
    top_classes = _node_class("top", top_highlight, has_highlight, top_status)
    top = (
        f"<g class='{top_classes}' data-title='{_esc(case.top_claim_id + ' · Top claim')}' "
        f"data-detail='{_esc(case.top_claim)}'>"
        f"<rect x='{top_x-235:.1f}' y='34' width='470' height='92' rx='18'/>"
        f"<text class='top-title' x='{top_x:.1f}' y='70'>{_esc(case.top_claim_id)} · Top assurance claim</text>"
        f"<text class='top-subtitle' x='{top_x:.1f}' y='96'>{_esc(_short(case.top_claim, 72))}</text>"
        f"<rect class='status-badge' x='{top_x-58:.1f}' y='107' width='116' height='24' rx='12' fill='{top_background}' stroke='{top_color}'/>"
        f"<text class='status-text' x='{top_x:.1f}' y='124' fill='{top_color}'>{_esc(top_label)}</text>"
        "</g>"
    )

    for claim in visible_claims:
        x = claim_x[claim.id]
        y_claim = claim_y[claim.id]
        claim_highlight = not has_highlight or claim.id in highlight_path
        for parent_id in claim.parent_ids:
            parent_is_visible = parent_id in claim_x
            if parent_id == case.top_claim_id or not parent_is_visible:
                if parent_id == case.top_claim_id or not parent_is_visible:
                    highlighted = not has_highlight or (claim.id in highlight_path and case.top_claim_id in highlight_path)
                    lines.append(
                        f"<line x1='{top_x:.1f}' y1='126' x2='{x:.1f}' y2='{y_claim:.1f}' "
                        f"class='{_edge_class('support-edge', highlighted, has_highlight)}'/>"
                    )
            else:
                highlighted = not has_highlight or (claim.id in highlight_path and parent_id in highlight_path)
                lines.append(
                    f"<line x1='{claim_x[parent_id]:.1f}' y1='{claim_y[parent_id] + 96:.1f}' "
                    f"x2='{x:.1f}' y2='{y_claim:.1f}' "
                    f"class='{_edge_class('support-edge', highlighted, has_highlight)}'/>"
                )
        nodes.append(_claim_node(claim, evaluation, x, y_claim, claim_highlight, has_highlight))
        for row, event in enumerate(events_by_claim.get(claim.id, [])):
            y = events_base + row * 112
            edge_base = (
                "attack-edge"
                if event.kind in ATTACK_KINDS
                else "mitigation-edge"
                if event.kind in RESTORE_KINDS
                else "support-edge"
            )
            event_highlight = not has_highlight or claim.id in highlight_path
            lines.append(
                f"<line x1='{x:.1f}' y1='{y_claim+96:.1f}' x2='{x:.1f}' y2='{y:.1f}' "
                f"class='{_edge_class(edge_base, event_highlight, has_highlight)}'/>"
            )
            nodes.append(
                f"<g class='{_node_class('event', event_highlight, has_highlight, event.kind.lower())}' "
                f"data-title='{_esc(event.id + ' · ' + event.kind)}' "
                f"data-detail='{_esc(event.local_claim or event.premise)}'>"
                f"<rect x='{x-118:.1f}' y='{y:.1f}' width='236' height='78' rx='14'/>"
                f"<text class='node-title' x='{x:.1f}' y='{y+29:.1f}'>{_esc(event.id)} · {_esc(event.kind)}</text>"
                f"<text class='node-subtitle' x='{x:.1f}' y='{y+53:.1f}'>{_esc(event.time)} · {_esc(_short(event.actor, 28))}</text>"
                "</g>"
            )

    for event in case.events:
        if event.id not in visible_events:
            continue
        for resolved in event.resolves:
            source_claim = evaluation.resolved_targets.get(event.id, "")
            target_claim = evaluation.resolved_targets.get(resolved, "")
            if source_claim in claim_x and target_claim in claim_x:
                highlighted = not has_highlight or source_claim in highlight_path or target_claim in highlight_path
                lines.append(
                    f"<path d='M {claim_x[source_claim]:.1f} {events_base-24:.1f} Q {top_x:.1f} 152 "
                    f"{claim_x[target_claim]:.1f} {events_base-24:.1f}' "
                    f"class='{_edge_class('resolution-edge', highlighted, has_highlight)}'/>"
                )

    if show_evidence:
        visible_evidence = [
            artifact for artifact in case.evidence
            if not visible_claim_ids.isdisjoint(artifact.claim_ids)
        ]
        evidence_x_step = width / max(len(visible_evidence) + 1, 2)
        for index, artifact in enumerate(visible_evidence, start=1):
            x = evidence_x_step * index
            evidence_highlight = not has_highlight or bool(set(artifact.claim_ids) & highlight_path)
            for claim_id in artifact.claim_ids:
                if claim_id in claim_x:
                    lines.append(
                        f"<line x1='{x:.1f}' y1='{evidence_y:.1f}' x2='{claim_x[claim_id]:.1f}' "
                        f"y2='{claim_y[claim_id]+96:.1f}' "
                        f"class='{_edge_class('evidence-edge', evidence_highlight, has_highlight)}'/>"
                    )
            nodes.append(_evidence_node(artifact, x, evidence_y, evidence_highlight, has_highlight))

    if mode == "Open defeaters" and not evaluation.unresolved_attacks:
        edge_labels.append(
            f"<text class='empty-note' x='{top_x:.1f}' y='{events_base+20:.1f}'>No unresolved defeaters in the current case.</text>"
        )

    legend_items = [
        ("Claim active", "#15803d", "#dcfce7"),
        ("Claim clipped", "#b45309", "#ffedd5"),
        ("Claim undecided", "#64748b", "#f1f5f9"),
        ("Support", "#15803d", "none"),
        ("Attack", "#be123c", "dash"),
        ("Mitigation / validation", "#4f46e5", "none"),
        ("Evidence", "#d97706", "dash-small"),
    ]
    legend_parts = [
        f"<rect x='34' y='{legend_y:.1f}' width='{width-68:.1f}' height='92' rx='16' fill='#ffffff' stroke='#dbe4ef'/>",
        f"<text class='legend-title' x='60' y='{legend_y+28:.1f}'>Legend</text>",
    ]
    lx = 150
    for label, color, style in legend_items:
        if style == "none":
            mark = f"<line x1='{lx}' y1='{legend_y+57:.1f}' x2='{lx+34}' y2='{legend_y+57:.1f}' stroke='{color}' stroke-width='4'/>"
        elif style == "dash":
            mark = f"<line x1='{lx}' y1='{legend_y+57:.1f}' x2='{lx+34}' y2='{legend_y+57:.1f}' stroke='{color}' stroke-width='4' stroke-dasharray='7 5'/>"
        elif style == "dash-small":
            mark = f"<line x1='{lx}' y1='{legend_y+57:.1f}' x2='{lx+34}' y2='{legend_y+57:.1f}' stroke='{color}' stroke-width='4' stroke-dasharray='3 4'/>"
        else:
            mark = f"<rect x='{lx}' y='{legend_y+44:.1f}' width='34' height='22' rx='11' fill='{style}' stroke='{color}'/>"
        legend_parts.append(mark)
        legend_parts.append(f"<text class='legend-label' x='{lx+44}' y='{legend_y+62:.1f}'>{_esc(label)}</text>")
        lx += 190

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="A squared PEC assurance argument graph">
<style>
text{{font-family:Arial,sans-serif;text-anchor:middle;fill:#17233b}}
.node{{cursor:pointer;transition:opacity .15s ease, filter .15s ease}}.node rect{{fill:#fff;stroke:#94a3b8;stroke-width:2}}
.top rect:first-child{{fill:#101c4f;stroke:#101c4f}}.top .top-title{{fill:#fff;font-size:22px;font-weight:800}}.top .top-subtitle{{fill:#dbeafe;font-size:13px;font-weight:500}}
.node-title{{font-size:16px;font-weight:800}}.node-subtitle{{font-size:12px;font-weight:600;fill:#64748b}}.status-text{{font-size:12px;font-weight:900;text-anchor:middle}}
.claim.active rect:first-child{{fill:#eff6ff;stroke:#15803d}}.claim.clipped rect:first-child{{fill:#fff7ed;stroke:#b45309}}.claim.undecided rect:first-child{{fill:#f8fafc;stroke:#64748b}}
.support rect{{fill:#ecfdf5;stroke:#15803d}}.undercut rect,.undermine rect,.rebut rect{{fill:#fff1f2;stroke:#be123c}}
.mitigation rect,.validation rect{{fill:#eef2ff;stroke:#4f46e5}}.evidence rect{{fill:#fffbeb;stroke:#d97706}}
.edge{{fill:none;stroke-width:2.6}}.support-edge{{stroke:#15803d}}.attack-edge{{stroke:#be123c;stroke-dasharray:7 5}}
.mitigation-edge{{stroke:#4f46e5}}.resolution-edge{{stroke:#4f46e5;stroke-width:3.3;stroke-dasharray:4 4}}.evidence-edge{{stroke:#d97706;stroke-dasharray:3 4}}
.highlight{{opacity:1;filter:drop-shadow(0 4px 7px rgba(36,85,214,.22))}}.dim{{opacity:.22;filter:saturate(.45)}}
.legend-title{{font-size:15px;font-weight:900;text-anchor:start;fill:#101c4f}}.legend-label{{font-size:12px;font-weight:700;text-anchor:start;fill:#334155}}
.empty-note{{font-size:18px;font-weight:800;fill:#15803d}}
</style>{''.join(lines)}{''.join(edge_labels)}{top}{''.join(nodes)}{''.join(legend_parts)}</svg>"""


def argument_graph_html(
    case: AssuranceCase,
    evaluation: Evaluation,
    *,
    mode: GraphMode = "Full graph",
    highlight_claim: str = "",
) -> str:
    svg = argument_graph_svg(case, evaluation, mode=mode, highlight_claim=highlight_claim)
    mode_note = {
        "Full graph": "All claims, proof-events, evidence links, attacks, and mitigations.",
        "Claims only": "Only the assurance-claim hierarchy and current claim states.",
        "Open defeaters": "Branches with unresolved attacks; shows a confirmation note when none are open.",
        "Evidence links": "Claims and their evidence artifacts.",
        "Mitigation chain": "Attacks and the mitigation or validation events that resolve them.",
    }.get(mode, "")
    highlight_note = (
        f"Highlighted path: {html.escape(highlight_claim)} to the top claim."
        if highlight_claim
        else "No claim path is highlighted."
    )
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f8fafc;font-family:Arial,sans-serif;color:#17233b}}
.wrap{{display:grid;grid-template-columns:minmax(980px,1fr) 340px;gap:14px;align-items:start}}
.canvas-shell{{min-height:920px;overflow:auto;border:1px solid #dbe4ef;border-radius:16px;background:white;box-shadow:0 8px 24px rgba(15,23,42,.07)}}
.toolbar{{position:sticky;top:0;z-index:5;display:flex;gap:8px;align-items:center;padding:10px 12px;background:#f8fafc;border-bottom:1px solid #dbe4ef}}
.toolbar button{{border:1px solid #bfdbfe;background:white;color:#101c4f;border-radius:9px;padding:7px 10px;font-weight:800;cursor:pointer}}
.toolbar button:hover{{background:#dbeafe}}#graphInner{{display:inline-block;transform-origin:0 0;padding:14px;transition:transform .12s ease}}svg{{min-width:1320px;width:100%;height:auto}}
.panel{{padding:18px;border:1px solid #dbe4ef;border-radius:16px;background:white;position:sticky;top:0;height:fit-content;box-shadow:0 8px 24px rgba(15,23,42,.07)}}
.panel h3{{margin:0 0 8px;color:#101c4f;font-size:20px}}.panel p{{font-size:14px;line-height:1.5;color:#475569}}
.pill{{display:inline-flex;align-items:center;gap:7px;margin:4px 4px 4px 0;padding:6px 9px;border-radius:999px;border:1px solid #dbe4ef;background:#f8fafc;font-size:12px;font-weight:800}}
.dot{{width:9px;height:9px;border-radius:50%;display:inline-block}}.hint{{padding:10px 12px;background:#eff6ff;border-left:4px solid #2455d6;border-radius:9px;color:#1e3a8a}}
</style></head><body><div class="wrap"><div class="canvas-shell">
<div class="toolbar"><button id="zoomIn">Zoom +</button><button id="zoomOut">Zoom -</button><button id="resetZoom">Reset</button><span class="pill">Mode: {html.escape(mode)}</span></div>
<div id="graphInner">{svg}</div></div>
<aside class="panel"><h3 id="title">Select a node</h3><p id="detail">Click a claim, proof-event, or evidence artifact to inspect it.</p>
<p class="hint">{html.escape(mode_note)}<br>{highlight_note}</p>
<p><b>Visual legend</b></p>
<span class="pill"><span class="dot" style="background:#15803d"></span>Active</span>
<span class="pill"><span class="dot" style="background:#b45309"></span>Clipped</span>
<span class="pill"><span class="dot" style="background:#64748b"></span>Undecided</span>
<span class="pill"><span class="dot" style="background:#be123c"></span>Attack</span>
<span class="pill"><span class="dot" style="background:#4f46e5"></span>Mitigation</span>
<span class="pill"><span class="dot" style="background:#d97706"></span>Evidence</span>
</aside></div>
<script>
let scale=1;
const inner=document.getElementById('graphInner');
function applyZoom(){{inner.style.transform='scale('+scale+')';inner.style.marginRight=((scale-1)*100)+'%';inner.style.marginBottom=((scale-1)*100)+'%';}}
document.getElementById('zoomIn').addEventListener('click',function(){{scale=Math.min(2.2,scale+.15);applyZoom();}});
document.getElementById('zoomOut').addEventListener('click',function(){{scale=Math.max(.55,scale-.15);applyZoom();}});
document.getElementById('resetZoom').addEventListener('click',function(){{scale=1;applyZoom();}});
document.querySelectorAll('.node').forEach(function(n){{n.addEventListener('click',function(){{
document.getElementById('title').textContent=n.dataset.title;document.getElementById('detail').textContent=n.dataset.detail;}});}});
</script>
</body></html>"""
