"""Dependency graph rendering for claims, events, evidence, and defeaters."""

from __future__ import annotations

import html
from collections import defaultdict

from .engine import Evaluation
from .schema import AssuranceCase


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def argument_graph_svg(case: AssuranceCase, evaluation: Evaluation) -> str:
    columns = max(len(case.claims), 1)
    width = max(1100, columns * 250)
    events_by_claim: dict[str, list] = defaultdict(list)
    for event in case.events:
        events_by_claim[evaluation.resolved_targets.get(event.id, "")].append(event)
    claim_map = {claim.id: claim for claim in case.claims}
    depth_cache: dict[str, int] = {}

    def claim_depth(claim_id: str, path: set[str] | None = None) -> int:
        if claim_id in depth_cache:
            return depth_cache[claim_id]
        path = set(path or ())
        if claim_id in path:
            return 1
        path.add(claim_id)
        claim = claim_map[claim_id]
        parents = [parent for parent in claim.parent_ids if parent in claim_map]
        depth = 1 + max((claim_depth(parent, path) for parent in parents), default=0)
        depth_cache[claim_id] = depth
        return depth

    claim_x = {
        claim.id: 130 + index * ((width - 260) / max(columns - 1, 1))
        for index, claim in enumerate(case.claims)
    }
    claim_y = {claim.id: 155 + claim_depth(claim.id) * 115 for claim in case.claims}
    events_base = max(claim_y.values(), default=205) + 120
    max_events = max((len(value) for value in events_by_claim.values()), default=1)
    evidence_y = events_base + max_events * 82 + 90
    height = evidence_y + 170
    top_x = width / 2
    lines: list[str] = []
    nodes: list[str] = []

    for claim in case.claims:
        x = claim_x[claim.id]
        y_claim = claim_y[claim.id]
        for parent_id in claim.parent_ids:
            if parent_id == case.top_claim_id or parent_id not in claim_x:
                lines.append(f"<line x1='{top_x}' y1='100' x2='{x}' y2='{y_claim}' class='support-edge'/>")
            else:
                lines.append(
                    f"<line x1='{claim_x[parent_id]}' y1='{claim_y[parent_id] + 70}' "
                    f"x2='{x}' y2='{y_claim}' class='support-edge'/>"
                )
        nodes.append(
            f"<g class='node claim' data-title='{_esc(claim.id + ' - ' + claim.title)}' "
            f"data-detail='{_esc(claim.statement)}'><rect x='{x-95}' y='{y_claim}' width='190' height='70' rx='12'/>"
            f"<text x='{x}' y='{y_claim+26}'>{_esc(claim.id)} · {_esc(claim.title[:24])}</text>"
            f"<text class='small' x='{x}' y='{y_claim+47}'>{_esc(claim.node_type)} · {_esc(claim.fluent[:22])}</text></g>"
        )
        for row, event in enumerate(events_by_claim.get(claim.id, [])):
            y = events_base + row * 82
            color_class = "attack-edge" if event.kind in {"Rebut", "Undercut", "Undermine"} else "mitigation-edge" if event.kind in {"Mitigation", "Validation"} else "support-edge"
            lines.append(f"<line x1='{x}' y1='{y_claim+70}' x2='{x}' y2='{y}' class='{color_class}'/>")
            nodes.append(
                f"<g class='node event {event.kind.lower()}' data-title='{_esc(event.id + ' - ' + event.kind)}' "
                f"data-detail='{_esc(event.local_claim or event.premise)}'><rect x='{x-88}' y='{y}' width='176' height='56' rx='10'/>"
                f"<text x='{x}' y='{y+23}'>{_esc(event.id)} · {_esc(event.kind)}</text>"
                f"<text class='small' x='{x}' y='{y+41}'>{_esc(event.time)} · {_esc(event.actor[:22])}</text></g>"
            )

    for event in case.events:
        for resolved in event.resolves:
            source_claim = evaluation.resolved_targets.get(event.id, "")
            target_claim = evaluation.resolved_targets.get(resolved, "")
            if source_claim in claim_x and target_claim in claim_x:
                lines.append(
                    f"<path d='M {claim_x[source_claim]} {events_base-15} Q {top_x} 130 "
                    f"{claim_x[target_claim]} {events_base-15}' class='resolution-edge'/>"
                )

    evidence_x_step = width / max(len(case.evidence) + 1, 2)
    for index, artifact in enumerate(case.evidence, start=1):
        x = evidence_x_step * index
        for claim_id in artifact.claim_ids:
            if claim_id in claim_x:
                lines.append(
                    f"<line x1='{x}' y1='{evidence_y}' x2='{claim_x[claim_id]}' "
                    f"y2='{claim_y[claim_id]+70}' class='evidence-edge'/>"
                )
        nodes.append(
            f"<g class='node evidence' data-title='{_esc(artifact.id + ' - ' + artifact.title)}' "
            f"data-detail='{_esc(artifact.description or artifact.uri)}'><rect x='{x-85}' y='{evidence_y}' width='170' height='58' rx='10'/>"
            f"<text x='{x}' y='{evidence_y+23}'>{_esc(artifact.id)} · {_esc(artifact.kind[:18])}</text>"
            f"<text class='small' x='{x}' y='{evidence_y+42}'>{_esc(artifact.status)}</text></g>"
        )

    top = (
        f"<g class='node top' data-title='{_esc(case.top_claim_id + ' - Top claim')}' "
        f"data-detail='{_esc(case.top_claim)}'><rect x='{top_x-180}' y='30' width='360' height='70' rx='14'/>"
        f"<text x='{top_x}' y='58'>{_esc(case.top_claim_id)} · Top assurance claim</text>"
        f"<text class='small' x='{top_x}' y='79'>{_esc(case.top_claim[:55])}</text></g>"
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="A squared PEC assurance argument graph">
<style>
text{{font-family:Arial,sans-serif;font-size:12px;font-weight:700;text-anchor:middle;fill:#17233b}}.small{{font-size:9px;font-weight:400;fill:#64748b}}
.node{{cursor:pointer}}.node rect{{fill:#fff;stroke:#94a3b8;stroke-width:1.5}}.top rect{{fill:#101c4f;stroke:#101c4f}}.top text{{fill:#fff}}.top .small{{fill:#bfdbfe}}
.claim rect{{fill:#eff6ff;stroke:#2455d6}}.support rect{{fill:#ecfdf5;stroke:#15803d}}.undercut rect,.undermine rect,.rebut rect{{fill:#fff1f2;stroke:#be123c}}
.mitigation rect,.validation rect{{fill:#eef2ff;stroke:#4f46e5}}.evidence rect{{fill:#fffbeb;stroke:#d97706}}
line,path{{fill:none;stroke-width:1.7}}.support-edge{{stroke:#15803d}}.attack-edge{{stroke:#be123c;stroke-dasharray:5 4}}
.mitigation-edge{{stroke:#4f46e5}}.resolution-edge{{stroke:#4f46e5;stroke-width:2.5;stroke-dasharray:3 3}}.evidence-edge{{stroke:#d97706;stroke-dasharray:2 3}}
</style>{''.join(lines)}{top}{''.join(nodes)}</svg>"""


def argument_graph_html(case: AssuranceCase, evaluation: Evaluation) -> str:
    svg = argument_graph_svg(case, evaluation)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#f8fafc;font-family:Arial,sans-serif}}.wrap{{display:grid;grid-template-columns:minmax(850px,1fr) 280px;gap:12px}}
.canvas{{overflow:auto;border:1px solid #dbe4ef;border-radius:12px;background:white}}svg{{min-width:1000px;width:100%;height:auto}}
.panel{{padding:15px;border:1px solid #dbe4ef;border-radius:12px;background:white;position:sticky;top:0;height:fit-content}}
.panel h3{{margin:0 0 8px;color:#101c4f}}.panel p{{font-size:12px;line-height:1.45;color:#475569}}
</style></head><body><div class="wrap"><div class="canvas">{svg}</div>
<aside class="panel"><h3 id="title">Select a node</h3><p id="detail">Click a claim, proof-event, or evidence artifact to inspect it.</p>
<p><b>Edges:</b><br>Green support<br>Red dashed attack<br>Blue mitigation/resolution<br>Amber evidence</p></aside></div>
<script>document.querySelectorAll('.node').forEach(function(n){{n.addEventListener('click',function(){{
document.getElementById('title').textContent=n.dataset.title;document.getElementById('detail').textContent=n.dataset.detail;}});}});</script>
</body></html>"""
