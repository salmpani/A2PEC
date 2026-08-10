"""HTML renderer for the temporal assurance board."""

from __future__ import annotations

import html
import json
from typing import Any

from .engine import Evaluation
from .schema import AssuranceCase, ProofEvent


STATUS = {
    "active": ("Active", "#15803d", "#eaf7ee"),
    "clipped": ("Clipped", "#b45309", "#fff7e6"),
    "undecided": ("Undecided", "#64748b", "#f1f5f9"),
}

EVENT = {
    "Support": ("#166534", "#dcfce7"),
    "Validation": ("#1d4ed8", "#dbeafe"),
    "Mitigation": ("#1d4ed8", "#dbeafe"),
    "Undercut": ("#c2410c", "#ffedd5"),
    "Undermine": ("#b91c1c", "#fee2e2"),
    "Rebut": ("#be123c", "#ffe4e6"),
}


def _escape(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _badge(status: str, predicate: str) -> str:
    label, color, background = STATUS[status]
    return (
        f"<span class='status' style='--color:{color};--background:{background}'>"
        f"<i></i>{label}</span><code>{_escape(predicate)}</code>"
    )


def _event_card(event: ProofEvent) -> str:
    color, background = EVENT.get(event.kind, ("#475569", "#e2e8f0"))
    uncertainty = (
        f"<em>{_escape(event.uncertainty)}</em>"
        if event.uncertainty != "None"
        else ""
    )
    text = event.local_claim or event.premise or "Proof-event"
    title = (
        f"Actor: {event.actor} | Premise: {event.premise} | Warrant: {event.warrant}"
        f" | Evidence: {', '.join(event.evidence_ids) or '-'}"
        f" | Resolves: {', '.join(event.resolves) or '-'}"
    )
    return (
        f"<div class='event' style='--event:{color};--event-bg:{background}' title='{_escape(title)}'>"
        f"<div><b>{_escape(event.id)}</b><span>{_escape(event.kind)}</span>{uncertainty}</div>"
        f"<p>{_escape(text)}</p></div>"
    )


def render_timeline(
    case: AssuranceCase,
    evaluation: Evaluation,
    selected_index: int,
    *,
    autoplay: bool = False,
) -> str:
    selected_index = max(0, min(selected_index, len(evaluation.stages) - 1))
    count = len(evaluation.stages)
    columns = f"220px repeat({count}, minmax(260px, 1fr))"
    min_width = 220 + count * 260

    headers = ["<div class='corner'>Assurance thread</div>"]
    for index, stage in enumerate(evaluation.stages):
        classes = "stage"
        if index == selected_index:
            classes += " current"
        if index > selected_index:
            classes += " future"
        headers.append(
            f"<div class='{classes}'><span>{_escape(stage.time)}</span>"
            f"<b>{_escape(stage.label)}</b><small>{index + 1} / {count}</small></div>"
        )

    top_cells = [
        f"<div class='label top-label inspectable' data-claim='{_escape(case.top_claim_id)}'><span>Top claim</span><b>{_escape(case.top_claim_id)}</b>"
        "<small>Derived from critical assurance fluents</small></div>"
    ]
    for index, state in enumerate(evaluation.top_snapshots):
        future = " future" if index > selected_index else ""
        events = "".join(_event_card(event) for event in state["events"])
        if not events:
            events = (
                f"<p class='carry'>{state['active']} active · {state['clipped']} clipped · "
                f"{state['undecided']} undecided</p>"
            )
        top_cells.append(
            f"<div class='cell top-cell{future}'>{_badge(state['status'], state['predicate'])}"
            f"<p class='statement'>{_escape(case.top_claim)}</p>{events}</div>"
        )

    rows: list[str] = []
    for claim in case.claims:
        critical = "<strong class='critical'>Critical</strong>" if claim.critical else ""
        cells = [
            f"<div class='label inspectable' data-claim='{_escape(claim.id)}'><span>{_escape(claim.fluent)}</span><b>{_escape(claim.id)} · "
            f"{_escape(claim.title)}</b>{critical}<small>{_escape(claim.statement)}</small></div>"
        ]
        for index, snapshot in enumerate(evaluation.claim_snapshots):
            state = snapshot[claim.id]
            future = " future" if index > selected_index else ""
            events = "".join(_event_card(event) for event in state["stage_events"])
            if not events:
                events = "<p class='carry'>State carried forward</p>"
            cells.append(
                f"<div class='cell{future}'>{_badge(state['status'], state['predicate'])}{events}</div>"
            )
        rows.append(f"<div class='grid row'>{''.join(cells)}</div>")

    progress = (selected_index + 1) / count * 100
    histories = {
        case.top_claim_id: {
            "title": f"{case.top_claim_id} · Top claim",
            "statement": case.top_claim,
            "history": [
                f"{stage.time}: {state['status'].title()} ({state['predicate']})"
                for stage, state in zip(evaluation.stages, evaluation.top_snapshots)
            ],
        },
        **{
            claim.id: {
                "title": f"{claim.id} · {claim.title}",
                "statement": claim.statement,
                "history": [
                    f"{item['time']} {item['event_id']}: {item['event_type']} → {item['status'].title()} ({item['predicate']})"
                    for item in evaluation.sequences.get(claim.id, [])
                ],
            }
            for claim in case.claims
        },
    }
    histories_json = json.dumps(histories, ensure_ascii=False).replace("</", "<\\/")
    autoplay_js = "true" if autoplay else "false"
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f7f9fc;color:#17233b;font-family:Inter,system-ui,sans-serif}}
.shell{{overflow:auto;border:1px solid #d8e1ec;border-radius:16px;background:#fff;box-shadow:0 14px 34px rgba(15,23,42,.08)}}
.board{{min-width:{min_width}px}}.grid{{display:grid;grid-template-columns:{columns}}}
.progress{{height:5px;background:#e2e8f0}}.progress i{{display:block;width:{progress:.2f}%;height:100%;background:linear-gradient(90deg,#2455d6,#26a269)}}
.header{{position:sticky;top:0;z-index:4;background:white;border-bottom:1px solid #cbd5e1}}
.corner{{padding:20px 16px;background:#f8fafc;border-right:1px solid #e2e8f0;color:#64748b;font-size:12px;font-weight:900;letter-spacing:.08em;text-transform:uppercase}}
.stage{{position:relative;padding:16px;min-height:88px;border-right:1px solid #e2e8f0}}.stage span{{display:block;color:#2455d6;font-weight:900;font-size:13px}}
.stage b{{display:block;font-size:16px;line-height:1.22;margin:3px 20px 0 0}}.stage small{{color:#94a3b8;font-size:10px}}
.stage:not(:last-child):after{{content:"";position:absolute;right:-5px;top:38px;width:9px;height:9px;border-top:2px solid #64748b;border-right:2px solid #64748b;transform:rotate(45deg);z-index:3}}
.stage.current{{background:#eff6ff;box-shadow:inset 0 -3px #2455d6}}.row{{border-bottom:1px solid #e2e8f0}}
.label{{min-height:150px;padding:14px;background:#f8fafc;border-right:1px solid #d8e1ec}}.label>span{{display:block;color:#2455d6;font-size:11px;font-weight:900;overflow-wrap:anywhere}}
.inspectable{{cursor:pointer}}.inspectable:hover{{box-shadow:inset 4px 0 #2455d6;background:#eff6ff}}
.label>b{{display:block;font-size:15px;line-height:1.3;margin:6px 0}}.label small{{display:block;color:#64748b;font-size:11px;line-height:1.45}}
.top-label{{background:#101c4f;color:white}}.top-label>span,.top-label small{{color:#bfdbfe}}.critical{{display:inline-block;padding:3px 7px;border-radius:999px;background:#fee2e2;color:#991b1b;font-size:10px;font-weight:900}}
.cell{{min-height:150px;padding:12px;border-right:1px solid #e2e8f0;background:#fff}}.top-cell{{min-height:172px;background:#f8fbff}}
.status{{display:inline-flex;align-items:center;gap:6px;padding:5px 10px;border-radius:999px;background:var(--background);color:var(--color);font-size:11px;font-weight:900}}
.status i{{width:8px;height:8px;border-radius:50%;background:var(--color)}}code{{float:right;padding-top:5px;color:#64748b;font-size:10px}}
.statement{{font-size:12px;line-height:1.4;color:#475569;margin:9px 0}}.event{{margin-top:9px;padding:10px;border-radius:8px;background:var(--event-bg);border-left:4px solid var(--event)}}
.event>div{{display:flex;align-items:center;gap:6px;flex-wrap:wrap;color:var(--event);font-size:10px}}.event span{{font-weight:900;text-transform:uppercase;letter-spacing:.04em}}
.event em{{padding:2px 5px;border:1px solid currentColor;border-radius:4px;font-style:normal}}.event p{{margin:5px 0 0;font-size:12px;line-height:1.35;color:#334155}}
.carry{{margin:12px 0;color:#94a3b8;font-size:11px;font-style:italic}}.future{{opacity:.32;filter:saturate(.4)}}
.inspector{{position:fixed;right:16px;bottom:14px;width:340px;max-height:300px;overflow:auto;padding:14px;background:#101c4f;color:white;border-radius:12px;box-shadow:0 18px 45px rgba(15,23,42,.3);z-index:20}}
.inspector.hidden{{display:none}}.inspector h3{{margin:0 24px 6px 0;font-size:16px}}.inspector p,.inspector li{{font-size:12px;line-height:1.45;color:#dbeafe}}.inspector button{{position:absolute;right:10px;top:8px;border:0;background:transparent;color:white;font-size:20px;cursor:pointer}}
</style>
</head>
<body><div class="shell"><div class="board"><div class="progress"><i></i></div>
<div class="grid header">{''.join(headers)}</div>
<div class="grid row">{''.join(top_cells)}</div>{''.join(rows)}
</div></div><aside id="inspector" class="inspector hidden"><button id="closeInspector">×</button><h3 id="inspectTitle"></h3><p id="inspectStatement"></p><ul id="inspectHistory"></ul></aside>
<script>
const histories={histories_json};
document.querySelectorAll('.inspectable').forEach(function(node){{
  node.addEventListener('click',function(){{
    const item=histories[node.dataset.claim]; if(!item)return;
    document.getElementById('inspectTitle').textContent=item.title;
    document.getElementById('inspectStatement').textContent=item.statement;
    document.getElementById('inspectHistory').innerHTML=item.history.map(function(line){{return '<li>'+line.replaceAll('<','&lt;')+'</li>';}}).join('');
    document.getElementById('inspector').classList.remove('hidden');
  }});
}});
document.getElementById('closeInspector').addEventListener('click',function(){{document.getElementById('inspector').classList.add('hidden');}});
if({autoplay_js}){{
  let current={selected_index};
  setInterval(function(){{
    current=(current+1)%{count};
    document.querySelectorAll('.stage').forEach(function(node,index){{node.classList.toggle('current',index===current);node.classList.toggle('future',index>current);}});
    document.querySelectorAll('.row').forEach(function(row){{Array.from(row.children).slice(1).forEach(function(cell,index){{cell.classList.toggle('future',index>current);}});}});
    document.querySelector('.progress i').style.width=(((current+1)/{count})*100)+'%';
  }},1800);
}}
</script></body></html>"""
