"""Kea3's graph on the hub's web pages (Kea 1.47): the lab's research graph to look at after the fact.

Kea3 is worked on by talking (voice and chat, the kea3_* tools); this page is for inspecting what came of it. The hub
fetches the whole graph live from Kea3 (``kea3link.graph``) and lays it out in fixed lanes, left to right: what the
work stands on (data, premises, decisions, terms), questions, hypotheses, tests and surveys, results, and the caveats
and objections that qualify them. Within a lane, nodes are ordered next to the nodes they link to, so the picture is
the same at every visit. Clicking a node shows Kea3's own text for it (standing, rigour, flags, links, review) and
lets the reader like, dislike or comment; the hub records that as the signed-in person's, via web.
"""

from __future__ import annotations

import json

from kea.feedback.landing import _esc, _page

FORM_SECONDS = 12 * 3600

STYLE = """
main{max-width:none}
.k3 .lead{color:var(--muted);margin:2px 0 10px;font-size:14px}
.k3 .bar{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;margin:0 0 8px;font-size:13.5px}
.k3 .bar input[type=search]{font:inherit;padding:5px 8px;border:1px solid var(--line);border-radius:6px;min-width:200px}
.k3 .bar label{white-space:nowrap;color:var(--muted)}
.k3 .bar button,.k3 .react button{font:inherit;font-size:13.5px;padding:5px 12px;border:1px solid var(--line);border-radius:6px;
background:#fff;cursor:pointer}
.k3 .lanes{display:flex;gap:6px;flex-wrap:wrap;font-size:12.5px;color:var(--muted);margin:0 0 8px}
.k3 .lanes span{display:inline-flex;align-items:center;gap:5px;margin-right:8px}
.k3 .lanes i{display:inline-block;width:11px;height:11px;border-radius:3px}
.k3 .grid{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(300px,1fr);gap:14px;align-items:start}
.k3 #graph{height:74vh;min-height:420px;border:1px solid var(--line);border-radius:8px;background:#fff}
.k3 .side{max-height:74vh;overflow:auto}
.k3 .side h2{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:16px 0 6px}
.k3 .side h2:first-child{margin-top:0}
.k3 pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.5 system-ui,-apple-system,'Segoe UI',sans-serif;background:#fff;
border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:0}
.k3 .react{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
.k3 textarea{width:100%;min-height:64px;font:14px/1.4 system-ui,sans-serif;padding:8px;border:1px solid var(--line);
border-radius:6px;box-sizing:border-box}
.k3 .sent{font-size:13px;color:var(--muted)}.k3 .sent.bad{color:#9b1c1c}
.k3 tr.row{cursor:pointer}.k3 tr.row:hover td{background:#f3f6fb}.k3 td.why{color:#9b3d12;font-size:13px}
.k3 .empty{color:var(--muted)}
.k3 .problem{background:#fde8e8;border:1px solid #f0b4b4;border-radius:8px;padding:12px 16px;max-width:70ch}
@media (max-width:860px){.k3 .grid{grid-template-columns:1fr}.k3 #graph{height:60vh}.k3 .side{max-height:none}}
"""

# lane (left to right) and colour per kind; entities (datasets, genes, cell types ...) share lane 0
LANES = [("Data and what is taken as given", ["entity", "premise", "decision", "term"]),
         ("Questions", ["question"]), ("Hypotheses", ["hypothesis"]), ("Tests and surveys", ["test", "survey"]),
         ("Results", ["result"]), ("Caveats and objections", ["caveat", "objection"])]
COLOURS = {"question": "#1f5fa8", "hypothesis": "#6a4c93", "premise": "#2e7d4f", "decision": "#5f6b73",
           "term": "#8a7f3d", "entity": "#8c8577", "survey": "#2b8a8b", "test": "#3f7cac", "result": "#1d2330",
           "caveat": "#b5651d", "objection": "#b3261e"}
EDGE_COLOURS = {"supports": "#2e7d4f", "refutes": "#b3261e", "disputes": "#b3261e", "tests": "#6a4c93",
                "addresses": "#1f5fa8", "answers": "#1f5fa8", "qualifies": "#b5651d", "rival_of": "#6a4c93"}

SCRIPT = """
(function () {
  const DATA = JSON.parse(document.getElementById('kea3-data').textContent);
  const LANES = __LANES__, COLOURS = __COLOURS__, EDGES = __EDGES__, TOKEN = __TOKEN__;
  const laneOf = {}; LANES.forEach((lane, i) => lane[1].forEach(kind => laneOf[kind] = i));
  const kindOf = n => n.entity ? 'entity' : n.kind;
  const byId = Object.fromEntries(DATA.nodes.map(n => [n.id, n]));
  const mark = {supported: '\\u2713 ', refuted: '\\u2717 ', contested: '\\u2260 '};
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const cut = (s, n) => s.length > n ? s.slice(0, n - 1) + '\\u2026' : s;
  const objections = {};                               // open objections per node they challenge
  DATA.edges.forEach(e => { const from = byId[e.source]; if (from && from.kind === 'objection' && from.open) objections[e.target] = (objections[e.target] || 0) + 1; });
  const count = id => objections[id] ? `  \\u2691${objections[id]}` : '';
  const cy = cytoscape({container: document.getElementById('graph'), wheelSensitivity: 0.25, minZoom: 0.1, maxZoom: 2.5,
    elements: [...DATA.nodes.map(n => ({data: {id: n.id, kind: kindOf(n), c: COLOURS[kindOf(n)] || '#8a94a6',
                 label: (mark[n.standing] || '') + n.id + '  ' + cut(n.title, 66) + count(n.id), flagged: n.flags.length ? 1 : 0,
                 open: n.open ? 1 : 0}})),
               ...DATA.edges.map((e, i) => ({data: {id: 'e' + i, source: e.source, target: e.target, pred: e.pred,
                 c: EDGES[e.pred] || '#a9b0bc', dashed: ['rival_of', 'derived_from', 'about'].includes(e.pred) ? 1 : 0}}))],
    style: [
      {selector: 'node', style: {shape: 'round-rectangle', width: 200, height: 50, 'background-color': '#fff',
        'border-width': 2, 'border-color': 'data(c)', label: 'data(label)', 'font-size': 11, color: '#1d2330',
        'text-wrap': 'wrap', 'text-max-width': 186, 'text-valign': 'center', 'text-halign': 'center'}},
      {selector: 'node[flagged = 1]', style: {'border-width': 4, 'border-color': '#d1495b', 'border-style': 'double'}},
      {selector: 'node[kind = "objection"][open = 1]', style: {'background-color': '#fdecea'}},
      {selector: 'edge', style: {width: 1.4, 'line-color': 'data(c)', 'target-arrow-color': 'data(c)',
        'target-arrow-shape': 'triangle', 'curve-style': 'bezier', opacity: 0.55, 'font-size': 10, color: '#3d4452',
        'text-background-color': '#fff', 'text-background-opacity': 0.9, 'text-background-padding': 2}},
      {selector: 'edge[dashed = 1]', style: {'line-style': 'dashed'}},
      {selector: 'edge.near', style: {label: 'data(pred)', opacity: 1, width: 2.4}},
      {selector: ':selected', style: {'background-color': '#eaf1fb', 'border-width': 4}},
      {selector: '.faded', style: {opacity: 0.12}}, {selector: '.hidden', style: {display: 'none'}}],
    layout: {name: 'preset'}});

  function layout() {
    const visible = cy.nodes(':visible');
    const lanes = LANES.map(() => []);
    visible.forEach(n => lanes[laneOf[n.data('kind')] ?? 0].push(n));
    const natural = (a, b) => a.id().localeCompare(b.id(), undefined, {numeric: true});
    lanes.forEach(lane => lane.sort(natural));
    const row = {}; lanes.forEach(lane => lane.forEach((n, i) => row[n.id()] = i));
    for (let pass = 0; pass < 4; pass++) {             // order each lane next to what its nodes link to
      lanes.forEach(lane => {
        const centre = n => { const near = n.neighborhood('node:visible').filter(m => laneOf[m.data('kind')] !== laneOf[n.data('kind')]);
          return near.length ? near.reduce((s, m) => s + row[m.id()], 0) / near.length : row[n.id()]; };
        const keys = Object.fromEntries(lane.map(n => [n.id(), centre(n)]));
        lane.sort((a, b) => keys[a.id()] - keys[b.id()] || natural(a, b));
        lane.forEach((n, i) => row[n.id()] = i); });
    }
    const tallest = Math.max(1, ...lanes.map(lane => lane.length));
    lanes.forEach((lane, x) => { const offset = (tallest - lane.length) * 33;
      lane.forEach((n, i) => n.position({x: x * 250, y: offset + i * 66})); });
    cy.fit(cy.nodes(':visible'), 30);
  }
  function visibility() {
    const hideX = !document.getElementById('k3-objections').checked, hideE = !document.getElementById('k3-entities').checked;
    cy.nodes().forEach(n => n.toggleClass('hidden', (hideX && n.data('kind') === 'objection') || (hideE && n.data('kind') === 'entity')));
    layout();
  }
  ['k3-objections', 'k3-entities'].forEach(id => document.getElementById(id).onchange = visibility);
  document.getElementById('k3-fit').onclick = () => cy.fit(cy.nodes(':visible'), 30);
  document.getElementById('k3-filter').oninput = ev => { const q = ev.target.value.toLowerCase().trim();
    cy.nodes().forEach(n => { const d = byId[n.id()]; n.toggleClass('faded', !!q && !(d.id + ' ' + d.title + ' ' + d.tags.join(' ')).toLowerCase().includes(q)); }); };

  const detail = document.getElementById('k3-detail');
  function show(id) {
    const n = byId[id]; if (!n) return;
    cy.$(':selected').unselect(); const node = cy.$id(id); node.select();
    cy.elements().removeClass('near faded'); node.connectedEdges().addClass('near');
    cy.elements().not(node.closedNeighborhood()).addClass('faded');
    let html = `<pre>${esc(n.text)}</pre>`;
    if (n.score && (n.score.likes || n.score.dislikes)) html += `<p class="sent">${n.score.likes || 0} like, ${n.score.dislikes || 0} dislike</p>`;
    html += `<div class="react"><button data-kind="like">Like</button><button data-kind="dislike">Dislike</button></div>
      <textarea id="k3-comment" placeholder="A comment for Claude to take up (e.g. this is not what I meant; please check ...)"></textarea>
      <div class="react"><button data-kind="comment">Send comment</button></div><p id="k3-sent" class="sent"></p>`;
    detail.innerHTML = html;
    detail.querySelectorAll('button[data-kind]').forEach(b => b.onclick = () => react(id, b.dataset.kind));
  }
  async function react(id, kind) {
    const out = document.getElementById('k3-sent');
    const text = kind === 'comment' ? document.getElementById('k3-comment').value : '';
    out.className = 'sent'; out.textContent = 'Sending\\u2026';
    try {
      const reply = await fetch('/kea3/react', {method: 'POST', headers: {'content-type': 'application/json'},
        body: JSON.stringify({token: TOKEN, node: id, kind, text})});
      const answer = await reply.json();
      out.className = answer.ok ? 'sent' : 'sent bad'; out.textContent = answer.text;
      if (answer.ok && kind === 'comment') document.getElementById('k3-comment').value = '';
    } catch (error) { out.className = 'sent bad'; out.textContent = 'Not sent: the hub could not be reached.'; }
  }
  cy.on('tap', 'node', ev => show(ev.target.id()));
  cy.on('tap', ev => { if (ev.target === cy) { cy.elements().removeClass('near faded'); cy.$(':selected').unselect(); } });
  document.querySelectorAll('#k3-attention tr.row').forEach(r => r.onclick = () => show(r.dataset.id));
  visibility();
  const start = location.hash.slice(1); if (start && byId[start]) show(start);
})();
"""


def form_token(hub_accounts, orcid: str) -> str:
    return hub_accounts.token("kea3form", FORM_SECONDS, orcid=orcid)


def _json_for_script(value) -> str:
    """JSON safe inside a <script> element."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def page(hub_title: str, domain: str, person: str, graph: dict, token: str, sign_out_url: str) -> str:
    """The graph page: lanes, a filter, the node's text with reactions, and what needs a look."""
    right = f"<a href='/'>Your projects</a><span class='who'>{_esc(person)}</span><a href='{_esc(sign_out_url)}'>Sign out</a>"
    nodes = graph.get("nodes") or []
    reasoning = [node for node in nodes if not node.get("entity")]
    name = str(graph.get("name") or "Kea3")
    attention = graph.get("attention") or []
    rows = "".join(f"<tr class='row' data-id='{_esc(item.get('id'))}'><td><b>{_esc(item.get('id'))}</b> "
                   f"{_esc(item.get('title'))}</td><td class='why'>{_esc('; '.join(item.get('reasons') or []))}</td></tr>"
                   for item in attention)
    legend = "".join(f"<span><i style='background:{COLOURS[kinds[0]]}'></i>{_esc(label)}</span>" for label, kinds in LANES)
    body = (
        "<div class='k3'>"
        f"<h1 class='page'>{_esc(name)}</h1>"
        f"<p class='lead'>The research graph as Kea3 holds it now: {len(reasoning)} nodes, {len(graph.get('edges') or [])} "
        f"links, written for a {_esc(graph.get('audience') or 'reader')}. Work on it by talking (voice or chat); this page "
        "is for looking at what came of it. A double red rim means the node needs a look; ✓ supported, ✗ refuted, "
        "≠ contested; ⚑3 = three open objections (tick the box below to show them as nodes). Click a node to read it, drag to move, scroll to zoom.</p>"
        f"<div class='lanes'>Left to right: {legend}</div>"
        "<div class='bar'><input type='search' id='k3-filter' placeholder='Find by id, word or tag'>"
        "<label><input type='checkbox' id='k3-objections'> objections as nodes</label>"
        "<label><input type='checkbox' id='k3-entities' checked> data, genes and other entities</label>"
        "<button id='k3-fit' type='button'>Fit</button></div>"
        "<div class='grid'><div id='graph'></div><div class='side'>"
        "<h2>Node</h2><div id='k3-detail'><p class='empty'>Click a node, or a row below.</p></div>"
        "<h2>Needs a look</h2>"
        + (f"<table id='k3-attention'><tbody>{rows}</tbody></table>" if rows
           else "<p class='empty' id='k3-attention'>Nothing needs a look.</p>")
        + "</div></div></div>"
        f"<script type='application/json' id='kea3-data'>{_json_for_script(graph)}</script>"
        "<script src='/kea3/cytoscape.min.js'></script>"
        "<script>" + SCRIPT.replace("__LANES__", _json_for_script(LANES)).replace("__COLOURS__", _json_for_script(COLOURS))
        .replace("__EDGES__", _json_for_script(EDGE_COLOURS)).replace("__TOKEN__", _json_for_script(token)) + "</script>")
    return _page(f"{name} · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")


def problem_page(hub_title: str, domain: str, person: str, text: str, sign_out_url: str) -> str:
    right = f"<a href='/'>Your projects</a><span class='who'>{_esc(person)}</span><a href='{_esc(sign_out_url)}'>Sign out</a>"
    body = (f"<div class='k3'><h1 class='page'>Kea3</h1><p class='problem'>The graph cannot be shown now: {_esc(text)}.</p>"
            "</div>")
    return _page(f"Kea3 · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")
