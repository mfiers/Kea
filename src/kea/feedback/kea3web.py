"""Kea3's graph on the hub's web pages (Kea 1.47; keys, ratings and Markdown 1.48): the lab's research graph to
look at after the fact.

Kea3 is worked on by talking (voice and chat, the kea3_* tools); this page is for inspecting what came of it. The hub
fetches the whole graph live from Kea3 (``kea3link.graph``) and lays it out in fixed lanes, left to right: what the
work stands on (data, premises, decisions, terms), questions, hypotheses, tests and surveys, results, and the caveats
and objections that qualify them. Within a lane, nodes are ordered next to the nodes they link to, so the picture is
the same at every visit.

Everything can be done from the keyboard, with the keys of Kea 1's graph where they mean the same (arrows or WASD to
move along the links, Space to read, / to find, ? for the keys, f to fit). Selecting a node shows Kea3's text for it
(Markdown, rendered here) with the reader's rating: support from 1 (maybe) to 5 (certain), or reject with a reason,
and comments. The hub records these as the signed-in person's own, via web. /kea3/help explains the page.
"""

from __future__ import annotations

import json

from kea.feedback.landing import _esc, _page

FORM_SECONDS = 12 * 3600

STYLE = """
main{max-width:none}
.k3 .lead{color:var(--muted);margin:2px 0 10px;font-size:14px;max-width:110ch}
.k3 .bar{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;margin:0 0 8px;font-size:13.5px}
.k3 .bar input[type=search]{font:inherit;padding:5px 8px;border:1px solid var(--line);border-radius:6px;min-width:220px}
.k3 .bar label{white-space:nowrap;color:var(--muted)}
.k3 button{font:inherit;font-size:13.5px;padding:5px 11px;border:1px solid var(--line);border-radius:6px;background:#fff;
cursor:pointer;color:var(--fg)}
.k3 button:focus-visible,.k3 #graph:focus-visible,.k3 tr.row:focus-visible{outline:3px solid #f0b429;outline-offset:2px}
.k3 kbd{font:600 11.5px/1 ui-monospace,Menlo,monospace;border:1px solid #c3c9d4;border-bottom-width:2px;border-radius:4px;
padding:2px 5px;background:#fff;color:#1d2330}
.k3 .lanes{display:flex;gap:6px;flex-wrap:wrap;font-size:12.5px;color:var(--muted);margin:0 0 8px}
.k3 .lanes span{display:inline-flex;align-items:center;gap:5px;margin-right:8px}
.k3 .lanes i{display:inline-block;width:11px;height:11px;border-radius:3px}
.k3 .grid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(320px,1fr);gap:14px;align-items:start}
.k3 #graph{height:76vh;min-height:420px;border:1px solid var(--line);border-radius:8px;background:#fff}
.k3 .side{max-height:76vh;overflow:auto;padding-right:4px}
.k3 .side h2{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:16px 0 6px}
.k3 .side h2:first-child{margin-top:0}
.k3 .md{background:#fff;border:1px solid var(--line);border-radius:8px;padding:4px 16px 10px;font-size:14.5px;line-height:1.55}
.k3 .md h2{font-size:17px;text-transform:none;letter-spacing:0;color:var(--fg);margin:12px 0 4px}
.k3 .md p{margin:8px 0}.k3 .md ul,.k3 .md ol{margin:6px 0;padding-left:22px}.k3 .md li{margin:3px 0}
.k3 .md blockquote{margin:10px 0;padding:6px 12px;border-left:4px solid #d1495b;background:#fdf1f2}
.k3 .md blockquote p{margin:2px 0}
.k3 .md table{border-collapse:collapse;font-size:12.5px;margin:6px 0;width:auto}
.k3 .md th,.k3 .md td{border:1px solid var(--line);padding:3px 7px;text-align:left;vertical-align:top}
.k3 .md code{background:#eef0f4;padding:1px 4px;border-radius:4px;font-size:12.5px}
.k3 .md input[type=checkbox]{margin-right:6px}
.k3 .rate{background:#fff;border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:10px 0}
.k3 .rate .q{font-size:13.5px;color:var(--muted);margin:0 0 6px}
.k3 .levels{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.k3 .levels button.on{background:#1f5fa8;border-color:#1f5fa8;color:#fff}
.k3 .levels button.reject.on{background:#b3261e;border-color:#b3261e}
.k3 .levels .sep{width:10px}
.k3 textarea{width:100%;min-height:60px;font:14px/1.4 system-ui,sans-serif;padding:8px;border:1px solid var(--line);
border-radius:6px;box-sizing:border-box;margin-top:8px}
.k3 .row-buttons{display:flex;gap:8px;margin-top:6px;align-items:center;flex-wrap:wrap}
.k3 .sent{font-size:13px;color:var(--muted);margin:6px 0 0}.k3 .sent.bad{color:#9b1c1c}
.k3 table.att{width:100%}.k3 tr.row{cursor:pointer}.k3 tr.row:hover td,.k3 tr.row.at td{background:#f3f6fb}
.k3 td.why{color:#9b3d12;font-size:13px}
.k3 .empty{color:var(--muted)}
.k3 .problem{background:#fde8e8;border:1px solid #f0b4b4;border-radius:8px;padding:12px 16px;max-width:70ch}
.k3 .status{position:fixed;left:0;right:0;bottom:0;background:#1d2330;color:#e8ecf3;font-size:13px;padding:6px 16px;
display:flex;gap:16px;align-items:center;z-index:20}
.k3 .status .what{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.k3 .status kbd{background:#2c3446;color:#e8ecf3;border-color:#4a5468}
.k3 .status .keys{white-space:nowrap;color:#aab3c5}
.k3 .toast{position:fixed;left:50%;transform:translateX(-50%);top:64px;background:#1d2330;color:#fff;padding:8px 14px;
border-radius:8px;font-size:14px;z-index:30}
.k3 .help{position:fixed;inset:0;background:rgba(20,24,33,.55);z-index:40;display:flex;align-items:flex-start;
justify-content:center;padding:60px 16px;overflow:auto}
.k3 .help .box{background:#fff;border-radius:10px;max-width:760px;width:100%;padding:18px 22px;box-shadow:0 10px 40px rgba(0,0,0,.3)}
.k3 .help h3{margin:14px 0 6px;font-size:14px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
.k3 .help table{width:100%;font-size:14px;border:0}.k3 .help td{padding:3px 8px;border:0;vertical-align:top}
.k3 .help td:first-child{white-space:nowrap;width:1%}
body{padding-bottom:34px}
.k3 [hidden]{display:none !important}
@media (max-width:860px){.k3 .grid{grid-template-columns:1fr}.k3 #graph{height:60vh}.k3 .side{max-height:none}
.k3 .status .keys{display:none}}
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
LEVEL_WORDS = {1: "maybe", 2: "somewhat sure", 3: "fairly sure", 4: "quite sure", 5: "certain"}

# the keys, shown in the help overlay, on /kea3/help and (some) in the status bar
KEYS = [
    ("Moving", [("← → or A D", "along the links: left to what the node rests on, right to what builds on it"),
                ("↑ ↓ or W S", "the node above or below in the same lane"),
                ("n / p", "the next or previous node that needs a look"),
                ("Space or Enter", "read the node: move to its text (Esc comes back to the graph)"),
                ("/", "find by id, word or tag; Enter goes to the first match"),
                ("f", "fit the whole graph; z zooms to the node and its links"),
                ("o / e", "show or hide objections as nodes / data, genes and other entities")]),
    ("Rating the selected node", [("1 … 5", "support it: 1 maybe, 2 somewhat sure, 3 fairly sure, 4 quite sure, 5 certain"),
                                  ("r", "reject it: say why (Ctrl+Enter sends)"),
                                  ("c", "write a comment for Claude (Ctrl+Enter sends)")]),
    ("Elsewhere", [("?", "these keys; Esc closes"), ("g h", "the hub's front page"), ("g k", "the help page")]),
]


def sent_text(kind: str, node: str, level) -> str:
    """What the page says after a rating or a comment went to Kea3."""
    if kind == "support":
        return f"You support {node}: {level} of 5 ({LEVEL_WORDS.get(int(level), '')})."
    if kind == "reject":
        return f"You reject {node}. Claude takes your reason up in the next conversation."
    return "Sent. Claude takes your comment up in the next conversation."


def form_token(hub_accounts, orcid: str) -> str:
    return hub_accounts.token("kea3form", FORM_SECONDS, orcid=orcid)


def _json_for_script(value) -> str:
    """JSON safe inside a <script> element."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def keys_table() -> str:
    parts = []
    for heading, rows in KEYS:
        body = "".join(f"<tr><td>{_keys(key)}</td><td>{_esc(text)}</td></tr>" for key, text in rows)
        parts.append(f"<h3>{_esc(heading)}</h3><table>{body}</table>")
    return "".join(parts)


def _keys(text: str) -> str:
    """'← → or A D' as keys: every token but 'or' and '…' and '/' in a kbd."""
    if text == "/":
        return "<kbd>/</kbd>"
    return " ".join(f"<kbd>{_esc(token)}</kbd>" if token not in ("or", "…", "/") else _esc(token) for token in text.split())


SCRIPT = r"""
(function () {
  const DATA = JSON.parse(document.getElementById('kea3-data').textContent);
  const CONF = JSON.parse(document.getElementById('kea3-conf').textContent);
  const LANES = CONF.lanes, COLOURS = CONF.colours, EDGES = CONF.edges, LEVELS = CONF.levels;
  const laneOf = {}; LANES.forEach((lane, i) => lane[1].forEach(kind => laneOf[kind] = i));
  const kindOf = n => n.entity ? 'entity' : n.kind;
  const byId = Object.fromEntries(DATA.nodes.map(n => [n.id, n]));
  const STAND = {supported: '✓ ', refuted: '✗ ', contested: '≠ '};
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const cut = (s, n) => s.length > n ? s.slice(0, n - 1) + '…' : s;
  const objections = {};
  DATA.edges.forEach(e => { const from = byId[e.source]; if (from && from.kind === 'objection' && from.open) objections[e.target] = (objections[e.target] || 0) + 1; });
  const people = n => n.people || {supporters: 0, rejects: 0, stances: []};
  const label = n => {
    const p = people(n);
    return (p.rejects ? '⊘ ' : '') + (STAND[n.standing] || '') + n.id + '  ' + cut(n.title, 64)
      + (objections[n.id] ? '  ⚑' + objections[n.id] : '') + (p.supporters ? '  ◆' + p.mean_level : '');
  };

  /* ---------------------------------------------------------------- the graph */
  const cy = cytoscape({container: document.getElementById('graph'), wheelSensitivity: 0.25, minZoom: 0.1, maxZoom: 2.5,
    elements: [...DATA.nodes.map(n => ({data: {id: n.id, kind: kindOf(n), c: COLOURS[kindOf(n)] || '#8a94a6', label: label(n),
                 flagged: n.flags.length ? 1 : 0, rejected: people(n).rejects ? 1 : 0, open: n.open ? 1 : 0}})),
               ...DATA.edges.map((e, i) => ({data: {id: 'e' + i, source: e.source, target: e.target, pred: e.pred,
                 c: EDGES[e.pred] || '#a9b0bc', dashed: ['rival_of', 'derived_from', 'about'].includes(e.pred) ? 1 : 0}}))],
    style: [
      {selector: 'node', style: {shape: 'round-rectangle', width: 200, height: 50, 'background-color': '#fff',
        'border-width': 2, 'border-color': 'data(c)', label: 'data(label)', 'font-size': 11, color: '#1d2330',
        'text-wrap': 'wrap', 'text-max-width': 186, 'text-valign': 'center', 'text-halign': 'center'}},
      {selector: 'node[flagged = 1]', style: {'border-width': 4, 'border-color': '#d1495b', 'border-style': 'double'}},
      {selector: 'node[rejected = 1]', style: {'background-color': '#f6e3e1'}},
      {selector: 'node[kind = "objection"][open = 1]', style: {'background-color': '#fdecea'}},
      {selector: 'edge', style: {width: 1.4, 'line-color': 'data(c)', 'target-arrow-color': 'data(c)',
        'target-arrow-shape': 'triangle', 'curve-style': 'bezier', opacity: 0.55, 'font-size': 10, color: '#3d4452',
        'text-background-color': '#fff', 'text-background-opacity': 0.9, 'text-background-padding': 2}},
      {selector: 'edge[dashed = 1]', style: {'line-style': 'dashed'}},
      {selector: 'edge.near', style: {label: 'data(pred)', opacity: 1, width: 2.4}},
      {selector: ':selected', style: {'background-color': '#eaf1fb', 'border-width': 4, 'border-color': '#f0b429'}},
      {selector: '.faded', style: {opacity: 0.12}}, {selector: '.hidden', style: {display: 'none'}}],
    layout: {name: 'preset'}});
  let lanes = [];                                   // visible nodes per lane, top to bottom
  function layout() {
    lanes = LANES.map(() => []);
    cy.nodes(':visible').forEach(n => lanes[laneOf[n.data('kind')] ?? 0].push(n));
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
      lane.forEach((n, i) => n.position({x: x * 240, y: offset + i * 66})); });
    cy.fit(cy.nodes(':visible'), 30);
  }
  const box = id => document.getElementById(id);
  function visibility() {
    const hideX = !box('k3-objections').checked, hideE = !box('k3-entities').checked;
    cy.nodes().forEach(n => n.toggleClass('hidden', (hideX && n.data('kind') === 'objection') || (hideE && n.data('kind') === 'entity')));
    layout();
    if (selected && cy.$id(selected).hasClass('hidden')) clear();
  }
  ['k3-objections', 'k3-entities'].forEach(id => box(id).onchange = visibility);
  box('k3-fit').onclick = () => cy.fit(cy.nodes(':visible'), 30);

  /* ---------------------------------------------------------------- the node */
  const detail = box('k3-detail');
  let selected = null;
  function renderMarkdown(text) {
    const safe = String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;');    // no HTML from node texts
    const renderer = new marked.Renderer();
    renderer.link = (href, title, text) => /^(#|https?:)/.test(href || '') ? `<a href="${esc(href)}">${text}</a>` : text;
    return marked.parse(safe, {renderer, gfm: true, breaks: false});
  }
  function mine(n) { return people(n).stances.find(s => s.person === CONF.me); }
  function select(id, options = {}) {
    const n = byId[id]; if (!n) return;
    if (cy.$id(id).hasClass('hidden')) { if (n.kind === 'objection') { box('k3-objections').checked = true; visibility(); }
                                         else if (n.entity) { box('k3-entities').checked = true; visibility(); } }
    selected = id;
    cy.$(':selected').unselect(); const node = cy.$id(id); node.select();
    cy.elements().removeClass('near faded'); node.connectedEdges().addClass('near');
    cy.elements().not(node.closedNeighborhood()).addClass('faded');
    const view = cy.extent(), p = node.position();
    if (options.center || p.x < view.x1 || p.x > view.x2 || p.y < view.y1 || p.y > view.y2) cy.animate({center: {eles: node}, duration: 200});
    if (location.hash.slice(1) !== id) history.replaceState(null, '', '#' + encodeURIComponent(id));
    const stance = mine(n);
    const levels = [1, 2, 3, 4, 5].map(level => `<button type="button" data-level="${level}" class="${stance && stance.kind === 'support' && stance.level === level ? 'on' : ''}" title="${esc(LEVELS[level])} (key ${level})">${level}${level === 1 ? ' maybe' : level === 5 ? ' certain' : ''}</button>`).join('');
    detail.innerHTML = `<div class="md" id="k3-text" tabindex="-1">${renderMarkdown(n.text)}</div>
      <div class="rate"><p class="q">${stance ? (stance.kind === 'reject' ? 'You reject this.' : `You support this: ${stance.level} of 5 (${esc(LEVELS[stance.level])}).`) + ' Choose again to change it.' : 'How sure are you that this holds?'}</p>
      <div class="levels">${levels}<span class="sep"></span><button type="button" class="reject ${stance && stance.kind === 'reject' ? 'on' : ''}" data-act="reject" title="key r">Reject…</button>
      <button type="button" data-act="comment" title="key c">Comment…</button></div>
      <div id="k3-write" hidden><textarea id="k3-words"></textarea><div class="row-buttons"><button type="button" id="k3-send">Send</button>
      <span class="empty">Ctrl+Enter sends, Esc cancels</span></div></div><p id="k3-sent" class="sent" role="status"></p></div>`;
    detail.querySelectorAll('button[data-level]').forEach(b => b.onclick = () => react('support', Number(b.dataset.level)));
    detail.querySelectorAll('button[data-act]').forEach(b => b.onclick = () => write(b.dataset.act));
    box('k3-send').onclick = send;
    box('k3-words').onkeydown = ev => { if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); send(); }
                                       else if (ev.key === 'Escape') { ev.preventDefault(); box('k3-write').hidden = true; box('graph').focus(); } };
    document.querySelectorAll('#k3-attention tr.row').forEach(r => r.classList.toggle('at', r.dataset.id === id));
    status();
  }
  function clear() { selected = null; cy.elements().removeClass('near faded'); cy.$(':selected').unselect(); status(); }
  let writing = '';
  function write(kind) {
    if (!selected) return;
    writing = kind;
    box('k3-write').hidden = false;
    const words = box('k3-words');
    words.placeholder = kind === 'reject' ? 'Why do you reject it? (Claude takes it up; the node is flagged until you change your rating)'
                                          : 'A comment for Claude to take up (e.g. this is not what I meant; please check ...)';
    words.focus();
  }
  function send() { const text = box('k3-words').value; react(writing, null, text); }
  async function react(kind, level, text = '') {
    if (!selected) return;
    const id = selected, out = box('k3-sent');
    out.className = 'sent'; out.textContent = 'Sending…';
    try {
      const reply = await fetch('/kea3/react', {method: 'POST', headers: {'content-type': 'application/json'},
        body: JSON.stringify({token: CONF.token, node: id, kind, level, text})});
      const answer = await reply.json();
      if (answer.ok && (kind === 'support' || kind === 'reject')) {        // show the new stance at once
        const p = people(byId[id]); byId[id].people = p;
        p.stances = p.stances.filter(s => s.person !== CONF.me).concat([{person: CONF.me, kind, level}]);
        const levels = p.stances.filter(s => s.kind === 'support').map(s => s.level);
        p.supporters = levels.length; p.rejects = p.stances.filter(s => s.kind === 'reject').length;
        p.mean_level = levels.length ? Math.round(levels.reduce((a, b) => a + b, 0) / levels.length * 10) / 10 : null;
        cy.$id(id).data({label: label(byId[id]), rejected: p.rejects ? 1 : 0});
        select(id);
      }
      const shown = box('k3-sent');
      shown.className = answer.ok ? 'sent' : 'sent bad'; shown.textContent = answer.text;
      toast(answer.text);
    } catch (error) { out.className = 'sent bad'; out.textContent = 'Not sent: the hub could not be reached.'; }
  }
  let toastTimer = null;
  function toast(text) {
    let t = box('k3-toast'); if (!t) { t = document.createElement('div'); t.id = 'k3-toast'; t.className = 'toast'; t.setAttribute('role', 'status'); document.querySelector('.k3').append(t); }
    t.textContent = text; t.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => t.hidden = true, 2600);
  }

  /* ---------------------------------------------------------------- moving */
  const visibleNode = id => byId[id] && !cy.$id(id).hasClass('hidden');
  function laneIndex(id) { for (let x = 0; x < lanes.length; x++) { const y = lanes[x].findIndex(n => n.id() === id); if (y >= 0) return [x, y]; } return [0, 0]; }
  function step(direction) {                         // -1: what it rests on (left), +1: what builds on it (right)
    if (!selected) return firstNode();
    const [x] = laneIndex(selected), here = cy.$id(selected).position();
    const near = cy.$id(selected).neighborhood('node:visible').filter(n => Math.sign(laneOf[n.data('kind')] - x) === direction);
    let pool = near.length ? near.toArray() : [];
    if (!pool.length) {                              // no link that way: the nearest node in the next lane with nodes
      for (let lane = x + direction; lane >= 0 && lane < lanes.length; lane += direction) if (lanes[lane].length) { pool = lanes[lane]; break; }
    }
    if (!pool.length) return null;
    pool.sort((a, b) => Math.abs(a.position().y - here.y) - Math.abs(b.position().y - here.y));
    return pool[0].id();
  }
  function vertical(delta) {
    if (!selected) return firstNode();
    const [x, y] = laneIndex(selected), lane = lanes[x];
    return lane[y + delta] ? lane[y + delta].id() : null;
  }
  function firstNode() {
    const order = attentionOrder(); if (order.length) return order[0];
    for (const lane of lanes) if (lane.length) return lane[0].id();
    return null;
  }
  function attentionOrder() { return Array.from(document.querySelectorAll('#k3-attention tr.row')).map(r => r.dataset.id).filter(visibleNode); }
  function nextAttention(delta) {
    const order = attentionOrder(); if (!order.length) return null;
    const at = order.indexOf(selected);
    return order[at < 0 ? (delta > 0 ? 0 : order.length - 1) : (at + delta + order.length) % order.length];
  }
  function bump() { const graph = box('graph'); if (graph.animate) graph.animate([{transform: 'translateX(0)'}, {transform: 'translateX(-3px)'}, {transform: 'translateX(3px)'}, {transform: 'translateX(0)'}], {duration: 160}); }

  /* ---------------------------------------------------------------- find, help, status */
  const filter = box('k3-filter');
  filter.oninput = () => { const q = filter.value.toLowerCase().trim();
    cy.nodes().forEach(n => { const d = byId[n.id()]; n.toggleClass('faded', !!q && !(d.id + ' ' + d.title + ' ' + d.tags.join(' ')).toLowerCase().includes(q)); }); };
  filter.onkeydown = ev => {
    if (ev.key === 'Enter') { ev.preventDefault(); const q = filter.value.toLowerCase().trim();
      const hit = DATA.nodes.find(d => visibleNode(d.id) && (d.id.toLowerCase() === q || (d.id + ' ' + d.title + ' ' + d.tags.join(' ')).toLowerCase().includes(q)));
      if (hit) { select(hit.id, {center: true}); box('graph').focus(); } else toast('Nothing matches “' + filter.value + '”.'); }
    else if (ev.key === 'Escape') { ev.preventDefault(); filter.value = ''; filter.oninput(); box('graph').focus(); }
  };
  const help = box('k3-help');
  function toggleHelp(show) { help.hidden = show === undefined ? !help.hidden : !show; if (!help.hidden) help.querySelector('.box').focus(); else box('graph').focus(); }
  help.onclick = ev => { if (ev.target === help) toggleHelp(false); };
  const bar = box('k3-status');
  function status() {
    const n = selected && byId[selected];
    bar.querySelector('.what').textContent = n ? `${n.id} · ${n.title}` + (n.flags.length ? ' — needs a look: ' + n.flags.join('; ') : '')
                                               : 'Press an arrow key to start, or ? for the keys.';
  }

  let goPending = 0;
  document.addEventListener('keydown', ev => {
    if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
    const typing = ev.target instanceof Element && ev.target.closest('input, textarea, select');
    if (typing) return;
    if (!help.hidden) { if (ev.key === 'Escape' || ev.key === '?') { ev.preventDefault(); toggleHelp(false); } return; }
    if (Date.now() - goPending < 1500) { goPending = 0;
      if (ev.key === 'h') { ev.preventDefault(); location.href = '/'; } else if (ev.key === 'k') { ev.preventDefault(); location.href = '/kea3/help'; }
      return; }
    let target = null, handled = true, moving = false;
    switch (ev.key) {
      case 'ArrowRight': case 'd': target = step(1); moving = true; break;
      case 'ArrowLeft': case 'a': target = step(-1); moving = true; break;
      case 'ArrowDown': case 's': target = vertical(1); moving = true; break;
      case 'ArrowUp': case 'w': target = vertical(-1); moving = true; break;
      case 'n': target = nextAttention(1); moving = true; break;
      case 'p': target = nextAttention(-1); moving = true; break;
      case ' ': case 'Enter': if (selected) { const text = box('k3-text'); text.scrollIntoView({block: 'start', behavior: 'smooth'}); text.focus({preventScroll: true}); } else target = firstNode(); break;
      case 'Escape': if (document.activeElement && document.activeElement.id === 'k3-text') box('graph').focus(); else clear(); break;
      case '/': filter.focus(); filter.select(); break;
      case '?': toggleHelp(true); break;
      case 'f': cy.fit(cy.nodes(':visible'), 30); break;
      case 'z': if (selected) cy.animate({fit: {eles: cy.$id(selected).closedNeighborhood(':visible'), padding: 40}, duration: 200}); break;
      case 'o': box('k3-objections').checked = !box('k3-objections').checked; visibility(); break;
      case 'e': box('k3-entities').checked = !box('k3-entities').checked; visibility(); break;
      case '1': case '2': case '3': case '4': case '5': if (selected) react('support', Number(ev.key)); else toast('Select a node first.'); break;
      case 'r': if (selected) write('reject'); else toast('Select a node first.'); break;
      case 'c': if (selected) write('comment'); else toast('Select a node first.'); break;
      case 'g': goPending = Date.now(); break;
      default: handled = false;
    }
    if (!handled) return;
    ev.preventDefault();
    if (target) select(target);
    else if (moving) bump();
  });

  cy.on('tap', 'node', ev => { select(ev.target.id()); box('graph').focus(); });
  cy.on('tap', ev => { if (ev.target === cy) clear(); });
  document.querySelectorAll('#k3-attention tr.row').forEach(r => {
    r.onclick = () => select(r.dataset.id, {center: true});
    r.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); select(r.dataset.id, {center: true}); box('graph').focus(); } }; });
  detail.addEventListener('click', ev => { const link = ev.target.closest('a[href^="#"]'); if (link) { ev.preventDefault(); const id = decodeURIComponent(link.getAttribute('href').slice(1)); if (byId[id]) { select(id, {center: true}); box('graph').focus(); } } });
  window.addEventListener('hashchange', () => { const id = decodeURIComponent(location.hash.slice(1)); if (byId[id] && id !== selected) select(id, {center: true}); });
  visibility();
  const start = decodeURIComponent(location.hash.slice(1));
  if (byId[start]) select(start, {center: true}); else status();
  box('graph').focus({preventScroll: true});
})();
"""


def page(hub_title: str, domain: str, person: str, graph: dict, token: str, sign_out_url: str) -> str:
    """The graph page: lanes, a filter, the node's text with the rating, what needs a look, keys everywhere."""
    right = (f"<a href='/kea3/help'>Help</a><a href='/'>Your projects</a><span class='who'>{_esc(person)}</span>"
             f"<a href='{_esc(sign_out_url)}'>Sign out</a>")
    nodes = graph.get("nodes") or []
    reasoning = [node for node in nodes if not node.get("entity")]
    name = str(graph.get("name") or "Kea3")
    attention = graph.get("attention") or []
    rows = "".join(f"<tr class='row' tabindex='0' data-id='{_esc(item.get('id'))}'><td><b>{_esc(item.get('id'))}</b> "
                   f"{_esc(item.get('title'))}</td><td class='why'>{_esc('; '.join(item.get('reasons') or []))}</td></tr>"
                   for item in attention)
    legend = "".join(f"<span><i style='background:{COLOURS[kinds[0]]}'></i>{_esc(label)}</span>" for label, kinds in LANES)
    conf = {"lanes": LANES, "colours": COLOURS, "edges": EDGE_COLOURS, "levels": LEVEL_WORDS, "token": token, "me": person}
    body = (
        "<div class='k3'>"
        f"<h1 class='page'>{_esc(name)}</h1>"
        f"<p class='lead'>The research graph as Kea3 holds it now: {len(reasoning)} nodes and {len(graph.get('edges') or [])} "
        f"links, written for a {_esc(graph.get('audience') or 'reader')}. Work on it by talking (voice or chat); this page "
        "is for looking at what came of it and rating it. A double red rim: the node needs a look. "
        "✓ supported, ✗ refuted, ≠ contested by results; ⊘ rejected by someone; ⚑3 three open objections; ◆4 the "
        "people's mean support (1 maybe … 5 certain). Keys: <kbd>?</kbd> · <a href='/kea3/help'>help</a>.</p>"
        f"<div class='lanes'>Left to right: {legend}</div>"
        "<div class='bar'><input type='search' id='k3-filter' placeholder='Find by id, word or tag  ( / )' "
        "aria-label='Find a node'>"
        "<label><input type='checkbox' id='k3-objections'> objections as nodes <kbd>o</kbd></label>"
        "<label><input type='checkbox' id='k3-entities' checked> data, genes and other entities <kbd>e</kbd></label>"
        "<button id='k3-fit' type='button'>Fit <kbd>f</kbd></button></div>"
        "<div class='grid'><div id='graph' tabindex='0' role='application' aria-label='The graph: arrow keys move, "
        "question mark lists the keys'></div><div class='side'>"
        "<h2>Node</h2><div id='k3-detail'><p class='empty'>Select a node: click it, press an arrow key, or "
        "<kbd>n</kbd> for the first that needs a look.</p></div>"
        "<h2>Needs a look <kbd>n</kbd> <kbd>p</kbd></h2>"
        + (f"<table id='k3-attention' class='att'><tbody>{rows}</tbody></table>" if rows
           else "<p class='empty' id='k3-attention'>Nothing needs a look.</p>")
        + "</div></div>"
        "<div class='status' id='k3-status'><span class='what'></span><span class='keys'><kbd>←</kbd><kbd>→</kbd> links "
        "<kbd>↑</kbd><kbd>↓</kbd> lane <kbd>Space</kbd> read <kbd>1</kbd>…<kbd>5</kbd> support <kbd>r</kbd> reject "
        "<kbd>c</kbd> comment <kbd>?</kbd> keys</span></div>"
        "<div class='help' id='k3-help' hidden role='dialog' aria-modal='true' aria-label='Keys'><div class='box' "
        f"tabindex='-1'><h2 style='margin-top:0'>Keys</h2>{keys_table()}<p class='empty'>More on the "
        "<a href='/kea3/help'>help page</a>. <kbd>Esc</kbd> closes.</p></div></div>"
        "</div>"
        f"<script type='application/json' id='kea3-data'>{_json_for_script(graph)}</script>"
        f"<script type='application/json' id='kea3-conf'>{_json_for_script(conf)}</script>"
        "<script src='/kea3/cytoscape.min.js'></script><script src='/kea3/marked.min.js'></script>"
        f"<script>{SCRIPT}</script>")
    return _page(f"{name} · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")


def help_page(hub_title: str, domain: str, signed_in: bool) -> str:
    """https://<domain>/kea3/help: what Kea3 is, what the graph page shows, ratings, comments and the keys."""
    right = (f"<a href='/kea3'>Graph</a><a href='/'>{'Your projects' if signed_in else 'Projects'}</a>")
    lanes = "".join(f"<li><span style='display:inline-block;width:11px;height:11px;border-radius:3px;background:"
                    f"{COLOURS[kinds[0]]};margin-right:6px'></span><b>{_esc(label)}</b></li>" for label, kinds in LANES)
    body = (
        "<div class='k3'><h1 class='page'>Kea3: help</h1>"
        "<h2>What Kea3 is</h2>"
        "<p>Kea3 keeps a research project as a graph: the questions we ask, the hypotheses that could answer them, the "
        "premises and decisions they rest on, the surveys and tests that were run, their results, and the caveats and "
        "objections that qualify them. You build it by talking about the science, by voice or in a chat; Claude writes "
        "the nodes in the background, at the level set for this hub. Nothing waits for a sign-off. Instead, a "
        "stronger model reviews every new question and hypothesis and raises objections, and every node that much of "
        "the work rests on and that nobody has rated yet is listed under <i>Needs a look</i>.</p>"
        "<h2>The graph page</h2>"
        f"<p>The graph is laid out in lanes, from left to right:</p><ul>{lanes}</ul>"
        "<p>An arrow points from a node to what it rests on or bears on (a result <i>answers</i> a survey and "
        "<i>supports</i> a hypothesis; a test <i>tests</i> a hypothesis; a caveat <i>qualifies</i> a result). Within a "
        "lane, nodes sit next to what they link to, so the picture is the same at every visit.</p>"
        "<ul><li>A <b>double red rim</b> means the node needs a look: it rests on something refuted or rejected, has "
        "open objections, changed since its review, or is hard to read for this hub's readers.</li>"
        "<li><b>✓ ✗ ≠</b>: results support, refute, or disagree about a hypothesis or premise.</li>"
        "<li><b>⊘</b>: someone rejects the node. <b>⚑3</b>: three objections from the review are still open (tick "
        "<i>objections as nodes</i> to see them). <b>◆4</b>: the mean support of the people who rated it.</li></ul>"
        "<h2>Rating a node</h2>"
        "<p>Select a node and say how sure you are that it holds: <b>1</b> maybe, <b>2</b> somewhat sure, <b>3</b> "
        "fairly sure, <b>4</b> quite sure, <b>5</b> certain. Or <b>reject</b> it, with the reason. A new rating "
        "replaces your earlier one. A reject flags the node and everything that rests on it until you change your "
        "rating; Claude takes the reason up in the next conversation (it changes the node, adds a caveat, or explains). "
        "A <b>comment</b> goes to Claude the same way. Ratings and comments are recorded as yours, and you can give "
        "them by voice as well (\"I'm fairly sure about H1\", \"I reject R3: the null is wrong\").</p>"
        "<h2>Reading a node</h2>"
        "<p>The text beside the graph is Kea3's own: what the node says, where it stands, what a test still needs "
        "before its result can count as fixed in advance, the numbers recorded, its connections (click an id to go "
        "there), the review's objections, and what people said. The same text is kept as a Markdown file per node "
        "beside the graph on the data machine.</p>"
        f"<h2>Keys</h2><p>The page works without a mouse. The keys are those of Kea 1's graph where they mean the same.</p>"
        f"{keys_table()}"
        "</div>")
    return _page(f"Kea3 help · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")


def problem_page(hub_title: str, domain: str, person: str, text: str, sign_out_url: str) -> str:
    right = f"<a href='/'>Your projects</a><span class='who'>{_esc(person)}</span><a href='{_esc(sign_out_url)}'>Sign out</a>"
    body = (f"<div class='k3'><h1 class='page'>Kea3</h1><p class='problem'>The graph cannot be shown now: {_esc(text)}.</p>"
            "</div>")
    return _page(f"Kea3 · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")
