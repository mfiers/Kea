"""Kea3's graph on the hub's web pages: the lab's research graph to look at, read and annotate after the fact.

Kea3 is worked on by talking (voice and chat, the kea3_* tools); these pages are for inspecting what came of it. The
hub fetches the whole graph live from Kea3 (``kea3link.graph``).

- The graph (Kea 1.47; full screen 1.49) fills the window, laid out in fixed lanes from left to right: what the work
  stands on (data, premises, decisions, terms), questions, hypotheses, tests, probes and surveys (Kea 1.51: Kea3 0.6
  calls the exploratory kind probe and the formal one test), results, and the caveats
  and objections that qualify them. Within a lane, nodes are ordered next to the nodes they link to, so the picture
  is the same at every visit.
- Clicking a node (or Enter) opens it in the reading view (1.49): Kea3's text for it (Markdown, rendered here) in
  large type, with the notes people left in the margin on the right, each beside the passage it is about. A reader
  can leave a note on a passage (click it, or select words, then ``c``), on the whole node, rate the node (support
  from 1, maybe, to 5, certain) or reject it with a reason. The hub records these as the signed-in person's own,
  via web; Claude takes notes and rejects up in the next conversation.
- /kea3/chats and /kea3/chat/<id> (1.49) show the conversations the chat agent saved, each with Kea3's capture
  check: which of the points said the graph holds, partly holds, misses or distorts.

Everything can be done from the keyboard, with the keys of Kea 1's graph where they mean the same. /kea3/help
explains the pages.
"""

from __future__ import annotations

import json

from kea.feedback.landing import _esc, _page

FORM_SECONDS = 12 * 3600

STYLE = """
main{max-width:none;padding:0}main>footer{display:none}
@media (max-width:640px){.topbar .right a.wide{display:none}}
.k3 kbd{font:600 11.5px/1 ui-monospace,Menlo,monospace;border:1px solid #c3c9d4;border-bottom-width:2px;border-radius:4px;
padding:2px 5px;background:#fff;color:#1d2330}
.k3 button{font:inherit;font-size:13.5px;padding:5px 11px;border:1px solid var(--line);border-radius:6px;background:#fff;
cursor:pointer;color:var(--fg)}
.k3 button:hover{border-color:#b8c0cc}
.k3 button:focus-visible,.k3 #graph:focus-visible,.k3 .blk:focus-visible,.k3 tr.row:focus-visible,.k3 a:focus-visible{
outline:3px solid #f0b429;outline-offset:2px}
.k3 [hidden]{display:none !important}
.k3 .empty{color:var(--muted)}
/* the graph, full screen */
.k3 .stage{position:fixed;left:0;right:0;top:var(--k3-top,46px);bottom:30px;background:#fff}
.k3 #graph{position:absolute;inset:0}
.k3 .tools{position:absolute;left:12px;top:10px;right:12px;display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;
pointer-events:none;font-size:13.5px;z-index:5}
.k3 .tools>*{pointer-events:auto}
.k3 .tools h1{font-size:17px;margin:0 6px 0 0;background:rgba(255,255,255,.9);padding:3px 6px;border-radius:6px}
.k3 .tools input[type=search]{font:inherit;padding:5px 8px;border:1px solid var(--line);border-radius:6px;min-width:230px;
background:#fff}
.k3 .tools label{white-space:nowrap;color:var(--muted);background:rgba(255,255,255,.9);padding:3px 6px;border-radius:6px}
.k3 .tools .spacer{flex:1;pointer-events:none}
.k3 .tools a.button{display:inline-block;font-size:13.5px;padding:5px 11px;border:1px solid var(--line);border-radius:6px;
background:#fff;color:var(--fg);text-decoration:none}
.k3 .legend{position:absolute;left:12px;bottom:10px;display:flex;gap:4px 12px;flex-wrap:wrap;font-size:12px;
color:var(--muted);background:rgba(255,255,255,.92);padding:5px 9px;border-radius:6px;max-width:calc(100% - 24px);z-index:5}
.k3 .legend span{display:inline-flex;align-items:center;gap:5px}
.k3 .legend i{display:inline-block;width:11px;height:11px;border-radius:3px}
.k3 .attn{position:absolute;right:12px;top:52px;width:min(440px,calc(100% - 24px));max-height:calc(100% - 110px);
overflow:auto;background:#fff;border:1px solid var(--line);border-radius:8px;box-shadow:0 6px 24px rgba(20,24,33,.14);
z-index:6;padding:8px 10px}
.k3 .attn h2{font-size:12.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:2px 0 6px}
.k3 table.att{width:100%;border-collapse:collapse;font-size:13.5px}
.k3 table.att td{padding:5px 6px;border-bottom:1px solid var(--line);vertical-align:top}
.k3 tr.row{cursor:pointer}.k3 tr.row:hover td,.k3 tr.row.at td{background:#f3f6fb}
.k3 td.why{color:#9b3d12;font-size:12.5px}
/* the reading view */
.k3 .read{position:fixed;left:0;right:0;top:var(--k3-top,46px);bottom:30px;background:var(--bg);z-index:10;display:flex;
flex-direction:column}
.k3 .readbar{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;padding:8px 18px;background:#fff;
border-bottom:1px solid var(--line);font-size:13.5px}
.k3 .readbar .where{color:var(--muted);min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1}
.k3 .levels{display:flex;gap:5px;flex-wrap:wrap;align-items:center}
.k3 .levels .q{color:var(--muted);margin-right:4px}
.k3 .levels button{padding:4px 9px}
.k3 .levels button.on{background:#1f5fa8;border-color:#1f5fa8;color:#fff}
.k3 .levels button.reject.on{background:#b3261e;border-color:#b3261e}
.k3 .levels .sep{width:8px}
.k3 .scroll{flex:1;overflow:auto;padding:26px 18px 80px}
.k3 .page{position:relative;display:grid;grid-template-columns:minmax(0,74ch) 340px;gap:0 64px;justify-content:center;
align-items:start}
.k3 .md{position:relative;background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 34px 22px;font-size:17px;
line-height:1.65;color:#1d2330}
.k3 .md h2{font-size:24px;line-height:1.3;margin:14px 0 6px}
.k3 .md h3{font-size:18px;margin:18px 0 4px}
.k3 .md p{margin:12px 0}.k3 .md ul,.k3 .md ol{margin:8px 0;padding-left:26px}.k3 .md li{margin:5px 0}
.k3 .md blockquote{margin:14px 0;padding:8px 14px;border-left:4px solid #d1495b;background:#fdf1f2}
.k3 .md blockquote p{margin:2px 0}
.k3 .md table{border-collapse:collapse;font-size:14.5px;margin:10px 0;width:auto}
.k3 .md th,.k3 .md td{border:1px solid var(--line);padding:4px 9px;text-align:left;vertical-align:top}
.k3 .md code{background:#eef0f4;padding:1px 4px;border-radius:4px;font-size:14px}
.k3 .md input[type=checkbox]{margin-right:6px}
.k3 .md .files{margin-top:22px;border-top:1px solid var(--line)}.k3 .md .files h3{margin-top:14px}
.k3 .md figure{margin:14px 0}.k3 .md figure img{max-width:100%;height:auto;border:1px solid var(--line);border-radius:6px;background:#fff}
.k3 .md figcaption{font-size:14px;color:#4a5160;margin-top:4px}.k3 .md .file{margin:8px 0}.k3 .md .file small{color:#5c6370}
.k3 .md:focus{outline:none}
.k3 .blk{border-radius:4px;transition:background .12s;scroll-margin:90px}
.k3 .blk.noted{background:#fff7dc;box-shadow:-10px 0 0 #fff7dc,10px 0 0 #fff7dc}
.k3 .blk.at{background:#eaf1fb;box-shadow:-10px 0 0 #eaf1fb,10px 0 0 #eaf1fb}
.k3 .blk.hot{background:#ffe9a8;box-shadow:-10px 0 0 #ffe9a8,10px 0 0 #ffe9a8}
.k3 .md mark{background:#ffe08a;padding:0 1px;border-radius:2px}
.k3 .addnote{position:absolute;width:30px;height:30px;padding:0;border-radius:15px;font-size:17px;line-height:1;
background:#fff;color:#1f5fa8;border:1px solid #b9c9e2;z-index:3}
.k3 .notes{position:relative;min-height:10px}
.k3 .card{position:absolute;left:0;right:0;background:#fff;border:1px solid var(--line);border-left:4px solid #e3b341;
border-radius:8px;padding:8px 11px;font-size:14px;line-height:1.45;box-shadow:0 1px 3px rgba(20,24,33,.06);cursor:pointer}
.k3 .card.reject{border-left-color:#b3261e}
.k3 .card.node{border-left-color:#1f5fa8}
.k3 .card.hot{box-shadow:0 0 0 2px #f0b429}
.k3 .card .who{font-weight:600}.k3 .card .when{color:var(--muted);font-size:12.5px;margin-left:6px}
.k3 .card .quote{color:var(--muted);font-style:italic;font-size:13px;margin:3px 0;border-left:2px solid var(--line);
padding-left:7px}
.k3 .card .state{color:var(--muted);font-size:12.5px;margin-top:4px}
.k3 .card p{margin:4px 0}
.k3 .card.compose{cursor:default;border-left-color:#1f5fa8;box-shadow:0 4px 18px rgba(20,24,33,.14)}
.k3 .compose textarea{width:100%;min-height:90px;font:14px/1.45 system-ui,sans-serif;padding:7px;border:1px solid var(--line);
border-radius:6px;margin-top:6px}
.k3 .compose .row-buttons{display:flex;gap:8px;margin-top:6px;align-items:center;flex-wrap:wrap;font-size:12.5px}
.k3 .orphans{color:var(--muted);font-size:12.5px;text-transform:uppercase;letter-spacing:.04em}
.k3 .selnote{position:fixed;z-index:15;background:#1f5fa8;color:#fff;border-color:#1f5fa8;box-shadow:0 3px 12px rgba(0,0,0,.2)}
.k3 .people{font-size:13px;color:var(--muted)}
/* bars, toasts, the keys */
.k3 .status{position:fixed;left:0;right:0;bottom:0;height:30px;background:#1d2330;color:#e8ecf3;font-size:13px;
padding:6px 16px;display:flex;gap:16px;align-items:center;z-index:20}
.k3 .status .what{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.k3 .status kbd{background:#2c3446;color:#e8ecf3;border-color:#4a5468}
.k3 .status .keys{white-space:nowrap;color:#aab3c5}
.k3 .toast{position:fixed;left:50%;transform:translateX(-50%);top:70px;background:#1d2330;color:#fff;padding:8px 14px;
border-radius:8px;font-size:14px;z-index:30;max-width:calc(100% - 32px)}
.k3 .keysbox{position:fixed;inset:0;background:rgba(20,24,33,.55);z-index:40;display:flex;align-items:flex-start;
justify-content:center;padding:60px 16px;overflow:auto}
.k3 .keysbox .box{background:#fff;border-radius:10px;max-width:760px;width:100%;padding:18px 22px;
box-shadow:0 10px 40px rgba(0,0,0,.3)}
.k3 .keysbox h3,.k3 .doc h3{margin:14px 0 6px;font-size:14px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
.k3 .keysbox table,.k3 .doc table.keys{width:100%;font-size:14px;border:0}
.k3 .keysbox td,.k3 .doc table.keys td{padding:3px 8px;border:0;vertical-align:top}
.k3 .keysbox td:first-child,.k3 .doc table.keys td:first-child{white-space:nowrap;width:1%}
/* plain pages: help, conversations */
.k3 .doc{max-width:980px;margin:0 auto;padding:26px 18px 48px}
.k3 .doc p,.k3 .doc li{max-width:78ch}
.k3 .problem{background:#fde8e8;border:1px solid #f0b4b4;border-radius:8px;padding:12px 16px;max-width:70ch}
.k3 table.list{width:100%;border-collapse:collapse;font-size:14px;background:#fff}
.k3 table.list th,.k3 table.list td{text-align:left;padding:7px 9px;border-bottom:1px solid var(--line);vertical-align:top}
.k3 table.list th{color:var(--muted);font-weight:600;font-size:13px}
.k3 .n{font-variant-numeric:tabular-nums;white-space:nowrap}
.k3 .v-missing{color:#b3261e}.k3 .v-distorted{color:#8a2be2}.k3 .v-partly{color:#9b5d12}.k3 .v-captured{color:#2e7d4f}
.k3 .chat{display:grid;grid-template-columns:minmax(0,74ch) 380px;gap:0 40px;justify-content:center;align-items:start;
padding:26px 18px 48px}
.k3 .chat .points{position:sticky;top:12px;max-height:calc(100vh - 90px);overflow:auto;font-size:14px}
.k3 .chat .points h2{font-size:13px;text-transform:uppercase;letter-spacing:.04em;margin:16px 0 6px}
.k3 .chat .point{background:#fff;border:1px solid var(--line);border-radius:8px;padding:7px 10px;margin:0 0 7px}
.k3 .chat .point .meta{color:var(--muted);font-size:12.5px}
@media (max-width:900px){
.k3 .page,.k3 .chat{grid-template-columns:minmax(0,1fr)}
.k3 .notes{display:none}
.k3 .card{position:static;margin:8px 0 12px;font-size:14px}
.k3 .md{padding:6px 16px 16px;font-size:16px}.k3 .md h2{font-size:20px}
.k3 .scroll{padding:12px 8px 80px}
.k3 .addnote{display:none}
.k3 .status .keys{display:none}
.k3 .tools input[type=search]{min-width:0;width:150px}
.k3 .legend{display:none}
.k3 .chat .points{position:static;max-height:none}}
"""

# lane (left to right) and colour per kind; entities (datasets, genes, cell types ...) share lane 0
LANES = [("Data and what is taken as given", ["entity", "premise", "decision", "term"]),
         ("Questions", ["question"]), ("Hypotheses", ["hypothesis"]),
         ("Tests, probes and surveys", ["test", "probe", "survey"]),
         ("Results", ["result"]), ("Caveats and objections", ["caveat", "objection"])]
COLOURS = {"question": "#1f5fa8", "hypothesis": "#6a4c93", "premise": "#2e7d4f", "decision": "#5f6b73",
           "term": "#8a7f3d", "entity": "#8c8577", "survey": "#2b8a8b", "probe": "#4a9b6e", "test": "#3f7cac",
           "result": "#1d2330",
           "caveat": "#b5651d", "objection": "#b3261e"}
EDGE_COLOURS = {"supports": "#2e7d4f", "refutes": "#b3261e", "disputes": "#b3261e", "tests": "#6a4c93",
                "addresses": "#1f5fa8", "answers": "#1f5fa8", "qualifies": "#b5651d", "rival_of": "#6a4c93"}
LEVEL_WORDS = {1: "maybe", 2: "somewhat sure", 3: "fairly sure", 4: "quite sure", 5: "certain"}
VERDICT_WORDS = {"missing": "Missing from the graph", "distorted": "Said differently in the graph",
                 "partly": "Partly in the graph", "captured": "In the graph"}

# the keys, shown in the keys overlay, on /kea3/help and (some) in the status bar
KEYS = [
    ("In the graph", [("← → or A D", "along the links: left to what the node rests on, right to what builds on it"),
                      ("↑ ↓ or W S", "the node above or below in the same lane"),
                      ("n / p", "the next or previous node that needs a look"),
                      ("Enter or Space", "read the selected node (a click on a node does the same)"),
                      ("/", "find by id, word or tag; Enter goes to the first match"),
                      ("l", "show or hide the list of what needs a look"),
                      ("f", "fit the whole graph; z zooms to the node and its links"),
                      ("o / e", "show or hide objections as nodes / data, genes and other entities")]),
    ("Reading a node", [("j k or ↓ ↑", "the next or previous passage"),
                        ("c", "a note on the passage (or on the words you selected); on the title: on the whole node"),
                        ("← → n p", "to a linked node, or the next that needs a look, as in the graph"),
                        ("Esc", "back to the graph (or close the note you are writing)")]),
    ("Rating (graph or reading)", [("1 … 5", "support it: 1 maybe, 2 somewhat sure, 3 fairly sure, 4 quite sure, 5 certain"),
                                   ("r", "reject it: say why (Ctrl+Enter sends)")]),
    ("Elsewhere", [("?", "these keys; Esc closes"), ("g h", "the hub's front page"), ("g k", "the help page"),
                   ("g c", "the saved conversations")]),
]


def sent_text(kind: str, node: str, level, anchored: bool = False) -> str:
    """What the page says after a rating or a note went to Kea3."""
    if kind == "support":
        return f"You support {node}: {level} of 5 ({LEVEL_WORDS.get(int(level), '')})."
    if kind == "reject":
        return f"You reject {node}. Claude takes your reason up in the next conversation."
    return ("Note sent. Claude takes it up in the next conversation and changes that passage, or says why not."
            if anchored else "Note sent. Claude takes it up in the next conversation.")


def form_token(hub_accounts, orcid: str) -> str:
    return hub_accounts.token("kea3form", FORM_SECONDS, orcid=orcid)


def _json_for_script(value) -> str:
    """JSON safe inside a <script> element."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def keys_table(css_class: str = "") -> str:
    parts = []
    for heading, rows in KEYS:
        body = "".join(f"<tr><td>{_keys(key)}</td><td>{_esc(text)}</td></tr>" for key, text in rows)
        table_class = f" class='{css_class}'" if css_class else ""
        parts.append(f"<h3>{_esc(heading)}</h3><table{table_class}>{body}</table>")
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
  const norm = s => String(s || '').replace(/\s+/g, ' ').trim();
  const box = id => document.getElementById(id);
  const top = document.querySelector('.topbar');
  const setTop = () => document.documentElement.style.setProperty('--k3-top', (top ? top.offsetHeight : 46) + 'px');
  setTop(); window.addEventListener('resize', setTop);
  const objections = {};
  DATA.edges.forEach(e => { const from = byId[e.source]; if (from && from.kind === 'objection' && from.open) objections[e.target] = (objections[e.target] || 0) + 1; });
  const people = n => n.people || {supporters: 0, rejects: 0, stances: []};
  const notesOf = n => n.comments || (n.comments = []);
  const label = n => {
    const p = people(n), notes = notesOf(n).filter(c => !c.handled).length;
    return (p.rejects ? '⊘ ' : '') + (STAND[n.standing] || '') + n.id + '  ' + cut(n.title, 64)
      + (objections[n.id] ? '  ⚑' + objections[n.id] : '') + (p.supporters ? '  ◆' + p.mean_level : '') + (notes ? '  ✎' + notes : '');
  };

  /* ================================================================ the graph */
  const cy = cytoscape({container: box('graph'), wheelSensitivity: 0.25, minZoom: 0.1, maxZoom: 2.5,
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
    fit();
  }
  const fit = () => cy.fit(cy.nodes(':visible'), 60);
  function visibility() {
    const hideX = !box('k3-objections').checked, hideE = !box('k3-entities').checked;
    cy.nodes().forEach(n => n.toggleClass('hidden', (hideX && n.data('kind') === 'objection') || (hideE && n.data('kind') === 'entity')));
    layout();
    if (selected && cy.$id(selected).hasClass('hidden')) clear();
  }
  ['k3-objections', 'k3-entities'].forEach(id => box(id).onchange = visibility);
  box('k3-fit').onclick = fit;
  const attn = box('k3-attn');
  function toggleAttention(show) { attn.hidden = show === undefined ? !attn.hidden : !show; box('k3-attn-button').setAttribute('aria-expanded', String(!attn.hidden)); }
  box('k3-attn-button').onclick = () => toggleAttention();

  let selected = null;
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
    document.querySelectorAll('#k3-attn tr.row').forEach(r => r.classList.toggle('at', r.dataset.id === id));
    status();
  }
  function clear() { selected = null; cy.elements().removeClass('near faded'); cy.$(':selected').unselect(); status(); }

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
  function attentionOrder() { return Array.from(document.querySelectorAll('#k3-attn tr.row')).map(r => r.dataset.id).filter(id => byId[id]); }
  function nextAttention(delta) {
    const order = attentionOrder(); if (!order.length) return null;
    const at = order.indexOf(selected);
    return order[at < 0 ? (delta > 0 ? 0 : order.length - 1) : (at + delta + order.length) % order.length];
  }
  function bump(element) { const target = element || box('graph'); if (target.animate) target.animate([{transform: 'translateX(0)'}, {transform: 'translateX(-3px)'}, {transform: 'translateX(3px)'}, {transform: 'translateX(0)'}], {duration: 160}); }

  /* ================================================================ the reading view */
  const reader = box('k3-read'), article = box('k3-text'), notes = box('k3-notes'), scroller = box('k3-scroll');
  let reading = null, blocks = [], at = -1, composing = null, pushed = false;
  function renderMarkdown(text) {
    const safe = String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;');    // no HTML from node texts
    if (typeof marked === 'undefined') return '<pre style="white-space:pre-wrap">' + safe + '</pre>';
    const renderer = new marked.Renderer();
    renderer.link = (href, title, text) => /^(#|https?:)/.test(href || '') ? `<a href="${esc(href)}">${text}</a>` : text;
    return marked.parse(safe, {renderer, gfm: true, breaks: false});
  }
  const kilo = b => b >= 1e6 ? (b / 1e6).toFixed(1) + ' MB' : b >= 1e3 ? Math.round(b / 1e3) + ' kB' : b + ' bytes';
  function filesHtml(n) {
    // figures inline, other files as downloads, held and recorded-only files by name (Kea3 0.5 artefacts)
    const items = (n.artefacts || []).slice().sort((a, b) => (b.inline ? 1 : 0) - (a.inline ? 1 : 0)); if (!items.length) return '';
    return '<div class="files"><h3>Files</h3>' + items.map(a => {
      const cap = `<b>${esc(a.id)}</b> ${esc(a.name)}${a.version > 1 ? ' (version ' + a.version + ')' : ''}${a.description ? ': ' + esc(a.description) : ''}`;
      if (a.status === 'held') return `<p class="file">${cap} <small>held for a person's check: ${esc(a.reason)}</small></p>`;
      if (!a.stored) return `<p class="file">${cap} <small>${a.size ? kilo(a.size) + ', ' : ''}kept at ${esc(a.location)}</small></p>`;
      const url = '/kea3/file/' + encodeURIComponent(a.id);
      if (a.inline) return `<figure><a href="${url}" target="_blank" rel="noopener"><img src="${url}" alt="${esc(a.name)}" loading="lazy"></a><figcaption>${cap}</figcaption></figure>`;
      return `<p class="file"><a href="${url}">${cap}</a> <small>${kilo(a.size)}</small></p>`;
    }).join('') + '</div>';
  }
  function dropFilesList(n) {
    // the node's text lists its files for voice; on the page the Files block below replaces that list
    if (!(n.artefacts || []).length) return;
    const head = Array.from(article.querySelectorAll(':scope > p')).find(p => p.textContent.trim() === 'Files');
    if (head && head.nextElementSibling && head.nextElementSibling.tagName === 'UL') head.nextElementSibling.remove();
    if (head) head.remove();
  }
  const mine = n => people(n).stances.find(s => s.person === CONF.me);
  const when = t => t ? String(t).slice(0, 10) : '';
  function open(id, options = {}) {
    const n = byId[id]; if (!n) return;
    select(id, {center: true});
    const fresh = reading !== id;
    reading = id; composing = composing && composing.node === id ? composing : null;
    reader.hidden = false;
    if (options.push && !pushed) { history.pushState({kea3: 'read'}, '', '#' + encodeURIComponent(id)); pushed = true; }
    else if (location.hash.slice(1) !== encodeURIComponent(id)) history.replaceState(history.state, '', '#' + encodeURIComponent(id));
    box('k3-where').innerHTML = `<b>${esc(n.id)}</b> · ${esc(n.kind)}${n.flags.length ? ' · <span style="color:#9b3d12">needs a look: ' + esc(n.flags.join('; ')) + '</span>' : ''}`;
    rateBar(n);
    article.innerHTML = renderMarkdown(n.text);
    dropFilesList(n);
    article.insertAdjacentHTML('beforeend', filesHtml(n));
    blocks = Array.from(article.querySelectorAll(':scope > h2, :scope > h3, :scope > p, :scope > blockquote, :scope > table, :scope > pre, :scope > ul > li, :scope > ol > li'));
    blocks.forEach((b, i) => { b.classList.add('blk'); b.dataset.b = i; b.tabIndex = -1; });
    if (fresh) { at = -1; scroller.scrollTop = 0; }
    placeNotes();
    status();
    if (fresh) article.focus({preventScroll: true});
  }
  function close() {
    if (reader.hidden) return;
    reader.hidden = true; reading = null; composing = null; hideSelectionButton();
    if (pushed) { pushed = false; history.back(); } else history.replaceState(null, '', location.pathname);
    status(); box('graph').focus();
  }
  function rateBar(n) {
    const stance = mine(n), p = people(n);
    const levels = [1, 2, 3, 4, 5].map(level => `<button type="button" data-level="${level}" class="${stance && stance.kind === 'support' && stance.level === level ? 'on' : ''}" title="${esc(LEVELS[level])} (key ${level})">${level}${level === 1 ? ' maybe' : level === 5 ? ' certain' : ''}</button>`).join('');
    const others = p.stances.filter(s => s.person !== CONF.me).map(s => s.kind === 'reject' ? esc(s.person) + ' rejects' : esc(s.person) + ' ' + s.level).join(', ');
    box('k3-rate').innerHTML = `<span class="q">${stance ? (stance.kind === 'reject' ? 'You reject this.' : `You: ${stance.level} (${esc(LEVELS[stance.level])}).`) : 'How sure are you?'}</span>${levels}<span class="sep"></span>`
      + `<button type="button" class="reject ${stance && stance.kind === 'reject' ? 'on' : ''}" data-act="reject" title="key r">Reject…</button>`
      + `<button type="button" data-act="node" title="key c on the title">Note on the node…</button>`
      + (others ? `<span class="people">${others}</span>` : '');
    box('k3-rate').querySelectorAll('button[data-level]').forEach(b => b.onclick = () => react('support', {level: Number(b.dataset.level)}));
    box('k3-rate').querySelector('[data-act=reject]').onclick = () => compose('reject', 0, '');
    box('k3-rate').querySelector('[data-act=node]').onclick = () => compose('comment', 0, '');
  }
  /* which passage a note is about: the first block whose words contain its anchor; no anchor: the title */
  function blockOf(anchor) {
    const words = norm(anchor); if (!words) return 0;
    const hit = blocks.findIndex(b => norm(b.textContent).includes(words));
    return hit;                                        // -1: the passage changed since
  }
  /* a note made on a whole passage carries its first 400 characters; a note on selected words, fewer */
  const wholePassage = (block, anchor) => norm(anchor).length >= Math.min(norm(block.textContent).length, 400) - 2;
  function markQuote(block, quote) {
    const words = norm(quote); if (!words || wholePassage(block, words)) return;
    const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const index = node.data.indexOf(words); if (index < 0) continue;
      const range = document.createRange(); range.setStart(node, index); range.setEnd(node, index + words.length);
      const mark = document.createElement('mark'); range.surroundContents(mark); return;
    }
  }
  const narrow = () => window.matchMedia('(max-width: 900px)').matches;
  function cards() {
    const n = byId[reading], list = [];
    people(n).stances.filter(s => s.kind === 'reject').forEach(s => list.push({kind: 'reject', block: 0, html:
      `<div><span class="who">${esc(s.person)}</span> rejects this<span class="when">${when(s.time)}</span></div><p>${esc(s.text || '')}</p>`
      + `<div class="state">${s.answered ? 'Claude answered: ' + esc(s.answered) : 'Waiting for Claude.'}</div>`}));
    notesOf(n).forEach(c => { const block = blockOf(c.anchor);
      const quote = c.anchor && (block < 0 || !wholePassage(blocks[block], c.anchor)) ? `<div class="quote">“${esc(cut(c.anchor, 160))}”</div>` : '';
      list.push({kind: c.anchor ? 'note' : 'node', block, anchor: c.anchor, id: c.id, html:
        `<div><span class="who">${esc(c.person)}</span>${c.anchor ? '' : ' on the whole node'}<span class="when">${when(c.time)}</span></div>${quote}<p>${esc(c.text)}</p>`
        + `<div class="state">${c.handled ? 'Taken up: ' + esc(c.handled) : 'Waiting for Claude.'}</div>`}); });
    return list;
  }
  function placeNotes() {
    notes.innerHTML = ''; article.querySelectorAll('.card, .addnote, .orphans').forEach(e => e.remove());
    blocks.forEach(b => b.classList.remove('noted', 'hot'));
    article.querySelectorAll('mark').forEach(m => m.replaceWith(...m.childNodes));
    const list = cards();
    list.forEach(card => { if (card.block > 0 && card.anchor) markQuote(blocks[card.block], card.anchor); if (card.block > 0) blocks[card.block].classList.add('noted'); });
    if (composing) list.push({kind: 'compose', block: composing.block, compose: true});
    const ordered = list.map((card, i) => ({...card, order: i})).sort((a, b) => (a.block < 0 ? 1e6 : a.block) - (b.block < 0 ? 1e6 : b.block) || a.order - b.order);
    const inline = narrow();
    let floor = 0, orphansShown = false;
    ordered.forEach(card => {
      const element = document.createElement('div');
      element.className = 'card ' + card.kind + (card.compose ? ' compose' : '');
      if (card.compose) element.innerHTML = composerHtml(); else element.innerHTML = card.html;
      if (!card.compose) { element.tabIndex = -1;
        element.onmouseenter = () => card.block >= 0 && blocks[card.block].classList.add('hot');
        element.onmouseleave = () => card.block >= 0 && blocks[card.block].classList.remove('hot');
        element.onclick = () => { if (card.block >= 0) focusBlock(card.block); }; }
      if (inline) {
        if (card.block < 0) { if (!orphansShown) { const head = document.createElement('p'); head.className = 'orphans'; head.textContent = 'On an earlier wording'; article.append(head); orphansShown = true; } article.append(element); }
        else blocks[card.block].after(element);
      } else {
        notes.append(element);
        if (card.block < 0 && !orphansShown) { const head = document.createElement('p'); head.className = 'orphans'; head.textContent = 'On an earlier wording'; head.style.position = 'absolute'; head.style.top = floor + 'px'; notes.append(head); floor += 28; orphansShown = true; }
        const wanted = card.block >= 0 ? blocks[card.block].offsetTop : floor;
        const y = Math.max(wanted, floor); element.style.top = y + 'px'; floor = y + element.offsetHeight + 8;
      }
      if (card.compose) wireComposer(element);
    });
    notes.style.height = floor + 'px';
    if (at >= 0) focusBlock(at, {quiet: true});
  }
  function focusBlock(index, options = {}) {
    if (!blocks.length) return;
    at = Math.max(0, Math.min(blocks.length - 1, index));
    blocks.forEach((b, i) => b.classList.toggle('at', i === at));
    const block = blocks[at];
    if (!options.quiet) { block.focus({preventScroll: true}); block.scrollIntoView({block: 'nearest', behavior: 'smooth'}); }
    let add = article.querySelector('.addnote');
    if (!narrow()) {
      if (!add) { add = document.createElement('button'); add.type = 'button'; add.className = 'addnote'; add.textContent = '+';
                  add.title = 'A note on this passage (c)'; add.setAttribute('aria-label', 'A note on this passage'); article.append(add); }
      add.onclick = () => noteHere();
      add.style.top = (block.offsetTop + 2) + 'px'; add.style.left = (article.offsetWidth + 16) + 'px';
    }
    status();
  }
  function selectedWords() {
    const selection = window.getSelection(); if (!selection || selection.isCollapsed) return null;
    const words = norm(selection.toString()); if (!words) return null;
    const node = selection.anchorNode && (selection.anchorNode.nodeType === 1 ? selection.anchorNode : selection.anchorNode.parentElement);
    const block = node && node.closest('.blk'); if (!block || !article.contains(block)) return null;
    return {block: Number(block.dataset.b), words: words.slice(0, 400)};
  }
  function noteHere() {
    const chosen = selectedWords();
    if (chosen) return compose('comment', chosen.block, chosen.words);
    if (at <= 0) return compose('comment', 0, '');
    return compose('comment', at, norm(blocks[at].textContent).slice(0, 400));
  }
  function compose(kind, block, anchor) {
    if (!reading) return;
    hideSelectionButton();
    composing = {node: reading, kind, block, anchor, text: composing && composing.kind === kind && composing.block === block ? composing.text : ''};
    placeNotes();
  }
  function composerHtml() {
    const c = composing;
    const what = c.kind === 'reject' ? 'Why do you reject this node? Claude takes it up; the node is flagged until you change your rating.'
               : c.anchor ? 'A note on this passage, for Claude to take up:' : 'A note on the whole node, for Claude to take up:';
    const quote = c.anchor && blocks[c.block] && !wholePassage(blocks[c.block], c.anchor) ? `<div class="quote">“${esc(cut(c.anchor, 160))}”</div>` : '';
    return `<div>${esc(what)}</div>${quote}<textarea id="k3-words" aria-label="${esc(what)}">${esc(c.text)}</textarea>`
      + `<div class="row-buttons"><button type="button" id="k3-send">${c.kind === 'reject' ? 'Reject' : 'Send'}</button>`
      + `<button type="button" id="k3-cancel">Cancel</button><span class="empty">Ctrl+Enter sends, Esc cancels</span></div><p id="k3-sent" class="empty" role="status"></p>`;
  }
  function wireComposer(element) {
    const words = element.querySelector('textarea');
    words.oninput = () => composing.text = words.value;
    words.onkeydown = ev => { if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); sendNote(); }
                              else if (ev.key === 'Escape') { ev.preventDefault(); cancelNote(); } };
    element.querySelector('#k3-send').onclick = sendNote;
    element.querySelector('#k3-cancel').onclick = cancelNote;
    words.focus({preventScroll: true}); element.scrollIntoView({block: 'nearest'});
  }
  function cancelNote() { composing = null; placeNotes(); if (at >= 0) blocks[at].focus({preventScroll: true}); else article.focus({preventScroll: true}); }
  async function sendNote() {
    const c = composing; if (!c || !c.text.trim()) { toast(c && c.kind === 'reject' ? 'Say why you reject it first.' : 'Write the note first.'); return; }
    const answer = await react(c.kind, {text: c.text, anchor: c.kind === 'comment' ? c.anchor : ''});
    if (answer && answer.ok) { composing = null; placeNotes(); }
    else if (answer) { const out = box('k3-sent'); if (out) { out.textContent = answer.text; out.style.color = '#9b1c1c'; } }
  }
  async function react(kind, {level = null, text = '', anchor = ''} = {}) {
    const id = reading || selected; if (!id) { toast('Select a node first.'); return null; }
    let answer;
    try {
      const reply = await fetch('/kea3/react', {method: 'POST', headers: {'content-type': 'application/json'},
        body: JSON.stringify({token: CONF.token, node: id, kind, level, text, anchor})});
      answer = await reply.json();
    } catch (error) { answer = {ok: false, text: 'Not sent: the hub could not be reached.'}; }
    const n = byId[id];
    if (answer.ok && (kind === 'support' || kind === 'reject')) {        // show the new stance at once
      const p = people(n); n.people = p;
      p.stances = p.stances.filter(s => s.person !== CONF.me).concat([{person: CONF.me, kind, level, text, time: new Date().toISOString(), answered: ''}]);
      const levels = p.stances.filter(s => s.kind === 'support').map(s => s.level);
      p.supporters = levels.length; p.rejects = p.stances.filter(s => s.kind === 'reject').length;
      p.mean_level = levels.length ? Math.round(levels.reduce((a, b) => a + b, 0) / levels.length * 10) / 10 : null;
    } else if (answer.ok && kind === 'comment') {
      notesOf(n).push({id: answer.id, person: CONF.me, text: text.trim(), anchor: norm(anchor), time: new Date().toISOString(), handled: ''});
    }
    if (answer.ok) { cy.$id(id).data({label: label(n), rejected: people(n).rejects ? 1 : 0}); if (reading === id) { rateBar(n); if (kind !== 'comment') placeNotes(); } }
    toast(answer.text);
    return answer;
  }
  /* a selection of words in the text offers a note on them */
  const selectionButton = box('k3-selnote');
  function hideSelectionButton() { selectionButton.hidden = true; }
  document.addEventListener('selectionchange', () => {
    if (!reading) return hideSelectionButton();
    const chosen = selectedWords(); if (!chosen) return hideSelectionButton();
    const rect = window.getSelection().getRangeAt(0).getBoundingClientRect();
    selectionButton.hidden = false;
    selectionButton.style.top = Math.min(window.innerHeight - 80, rect.bottom + 8) + 'px';
    selectionButton.style.left = Math.max(8, Math.min(window.innerWidth - 220, rect.left)) + 'px';
  });
  selectionButton.onmousedown = ev => ev.preventDefault();          // keep the selection
  selectionButton.onclick = () => noteHere();
  article.addEventListener('click', ev => {
    const link = ev.target.closest('a[href^="#"]');
    if (link) { ev.preventDefault(); const id = decodeURIComponent(link.getAttribute('href').slice(1)); if (byId[id]) open(id); return; }
    const block = ev.target.closest('.blk');
    if (block && !(window.getSelection() && !window.getSelection().isCollapsed)) focusBlock(Number(block.dataset.b), {quiet: true});
  });
  window.addEventListener('resize', () => { if (reading) placeNotes(); });
  box('k3-back').onclick = close;

  /* ================================================================ find, keys, status */
  const filter = box('k3-filter');
  filter.oninput = () => { const q = filter.value.toLowerCase().trim();
    cy.nodes().forEach(n => { const d = byId[n.id()]; n.toggleClass('faded', !!q && !(d.id + ' ' + d.title + ' ' + d.tags.join(' ')).toLowerCase().includes(q)); }); };
  filter.onkeydown = ev => {
    if (ev.key === 'Enter') { ev.preventDefault(); const q = filter.value.toLowerCase().trim();
      const hit = DATA.nodes.find(d => visibleNode(d.id) && (d.id.toLowerCase() === q || (d.id + ' ' + d.title + ' ' + d.tags.join(' ')).toLowerCase().includes(q)));
      if (hit) { select(hit.id, {center: true}); box('graph').focus(); } else toast('Nothing matches “' + filter.value + '”.'); }
    else if (ev.key === 'Escape') { ev.preventDefault(); filter.value = ''; filter.oninput(); box('graph').focus(); }
  };
  const keys = box('k3-keys');
  function toggleKeys(show) { keys.hidden = show === undefined ? !keys.hidden : !show; if (!keys.hidden) keys.querySelector('.box').focus(); else (reading ? article : box('graph')).focus(); }
  keys.onclick = ev => { if (ev.target === keys) toggleKeys(false); };
  const bar = box('k3-status');
  function status() {
    const n = selected && byId[selected];
    let text = n ? `${n.id} · ${n.title}` + (n.flags.length ? ' — needs a look: ' + n.flags.join('; ') : '') : 'Click a node or press an arrow key; Enter reads it; ? lists the keys.';
    if (reading && at > 0) text = `${reading} · passage ${at} of ${blocks.length - 1}: c leaves a note on it`;
    bar.querySelector('.what').textContent = text;
    bar.querySelector('.keys').innerHTML = reading
      ? '<kbd>j</kbd><kbd>k</kbd> passages <kbd>c</kbd> note <kbd>1</kbd>…<kbd>5</kbd> support <kbd>r</kbd> reject <kbd>←</kbd><kbd>→</kbd> links <kbd>Esc</kbd> graph <kbd>?</kbd> keys'
      : '<kbd>←</kbd><kbd>→</kbd> links <kbd>↑</kbd><kbd>↓</kbd> lane <kbd>Enter</kbd> read <kbd>l</kbd> needs a look <kbd>1</kbd>…<kbd>5</kbd> support <kbd>?</kbd> keys';
  }
  function toast(text) {
    let t = box('k3-toast'); if (!t) { t = document.createElement('div'); t.id = 'k3-toast'; t.className = 'toast'; t.setAttribute('role', 'status'); document.querySelector('.k3').append(t); }
    t.textContent = text; t.hidden = false; clearTimeout(toast.timer); toast.timer = setTimeout(() => t.hidden = true, 2800);
  }

  let goPending = 0;
  document.addEventListener('keydown', ev => {
    if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
    const typing = ev.target instanceof Element && ev.target.closest('input, textarea, select');
    if (typing) return;
    if ((ev.key === 'Enter' || ev.key === ' ') && ev.target instanceof Element && ev.target.closest('a, button, tr.row')) return;
    if (!keys.hidden) { if (ev.key === 'Escape' || ev.key === '?') { ev.preventDefault(); toggleKeys(false); } return; }
    if (Date.now() - goPending < 1500) { goPending = 0;
      const to = {h: '/', k: '/kea3/help', c: '/kea3/chats'}[ev.key]; if (to) { ev.preventDefault(); location.href = to; }
      return; }
    let target = null, handled = true, moving = false;
    const where = () => reading || selected;
    switch (ev.key) {
      case 'ArrowRight': case 'd': target = step(1); moving = true; break;
      case 'ArrowLeft': case 'a': target = step(-1); moving = true; break;
      case 'ArrowDown': case 's': if (reading) focusBlock(at + 1); else { target = vertical(1); moving = true; } break;
      case 'ArrowUp': case 'w': if (reading) focusBlock(at - 1); else { target = vertical(-1); moving = true; } break;
      case 'j': if (reading) focusBlock(at + 1); else handled = false; break;
      case 'k': if (reading) focusBlock(at - 1); else handled = false; break;
      case 'n': target = nextAttention(1); moving = true; break;
      case 'p': target = nextAttention(-1); moving = true; break;
      case 'Enter': if (reading) { if (at >= 0) noteHere(); } else if (selected) open(selected, {push: true}); else target = firstNode(); break;
      case ' ': if (reading) handled = false; else if (selected) open(selected, {push: true}); else target = firstNode(); break;
      case 'Escape': if (reading) close(); else clear(); break;
      case '/': if (reading) close(); filter.focus(); filter.select(); break;
      case '?': toggleKeys(true); break;
      case 'f': if (!reading) fit(); else handled = false; break;
      case 'z': if (!reading && selected) cy.animate({fit: {eles: cy.$id(selected).closedNeighborhood(':visible'), padding: 60}, duration: 200}); else handled = false; break;
      case 'l': if (!reading) toggleAttention(); else handled = false; break;
      case 'o': if (!reading) { box('k3-objections').checked = !box('k3-objections').checked; visibility(); } else handled = false; break;
      case 'e': if (!reading) { box('k3-entities').checked = !box('k3-entities').checked; visibility(); } else handled = false; break;
      case '1': case '2': case '3': case '4': case '5': if (where()) react('support', {level: Number(ev.key)}); else toast('Select a node first.'); break;
      case 'r': if (reading) compose('reject', 0, ''); else if (selected) { open(selected, {push: true}); compose('reject', 0, ''); } else toast('Select a node first.'); break;
      case 'c': if (reading) noteHere(); else if (selected) { open(selected, {push: true}); compose('comment', 0, ''); } else toast('Select a node first.'); break;
      case 'g': goPending = Date.now(); break;
      default: handled = false;
    }
    if (!handled) return;
    ev.preventDefault();
    if (target) { if (reading) open(target); else select(target); }
    else if (moving) bump(reading ? article : null);
  });

  cy.on('tap', 'node', ev => open(ev.target.id(), {push: true}));
  cy.on('tap', ev => { if (ev.target === cy) clear(); });
  document.querySelectorAll('#k3-attn tr.row').forEach(r => {
    r.onclick = () => open(r.dataset.id, {push: true});
    r.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); open(r.dataset.id, {push: true}); } }; });
  window.addEventListener('popstate', () => {
    const id = decodeURIComponent(location.hash.slice(1));
    if (byId[id]) { pushed = !!(history.state && history.state.kea3); open(id); }
    else if (reading) { pushed = false; reader.hidden = true; reading = null; composing = null; status(); box('graph').focus(); }
  });
  visibility();
  const start = decodeURIComponent(location.hash.slice(1));
  if (byId[start]) open(start); else { status(); box('graph').focus({preventScroll: true}); }
})();
"""


def page(hub_title: str, domain: str, person: str, graph: dict, token: str, sign_out_url: str) -> str:
    """The graph page: the graph full screen, the reading view with notes in the margin, keys everywhere."""
    right = (f"<a class='wide' href='/kea3/chats'>Conversations</a><a class='wide' href='/kea3/help'>Help</a>"
             f"<a class='wide' href='/'>Your projects</a><span class='who'>{_esc(person)}</span>"
             f"<a href='{_esc(sign_out_url)}'>Sign out</a>")
    nodes = graph.get("nodes") or []
    reasoning = [node for node in nodes if not node.get("entity")]
    name = str(graph.get("name") or "Kea3")
    attention = graph.get("attention") or []
    chats = graph.get("conversations") or []
    rows = "".join(f"<tr class='row' tabindex='0' data-id='{_esc(item.get('id'))}'><td><b>{_esc(item.get('id'))}</b> "
                   f"{_esc(item.get('title'))}</td><td class='why'>{_esc('; '.join(item.get('reasons') or []))}</td></tr>"
                   for item in attention)
    legend = "".join(f"<span><i style='background:{COLOURS[kinds[0]]}'></i>{_esc(label)}</span>" for label, kinds in LANES)
    conf = {"lanes": LANES, "colours": COLOURS, "edges": EDGE_COLOURS, "levels": LEVEL_WORDS, "token": token, "me": person}
    body = (
        "<div class='k3'>"
        "<div class='stage'>"
        "<div id='graph' tabindex='0' role='application' aria-label='The graph: arrow keys move, Enter reads a node, "
        "question mark lists the keys'></div>"
        f"<div class='tools'><h1 title='{len(reasoning)} nodes and {len(graph.get('edges') or [])} links, written for a "
        f"{_esc(graph.get('audience') or 'reader')}'>{_esc(name)}</h1>"
        "<input type='search' id='k3-filter' placeholder='Find by id, word or tag  ( / )' aria-label='Find a node'>"
        "<label><input type='checkbox' id='k3-objections'> objections <kbd>o</kbd></label>"
        "<label><input type='checkbox' id='k3-entities' checked> data and entities <kbd>e</kbd></label>"
        "<button id='k3-fit' type='button'>Fit <kbd>f</kbd></button><span class='spacer'></span>"
        f"<button id='k3-attn-button' type='button' aria-expanded='false'>Needs a look · {len(attention)} <kbd>l</kbd></button>"
        f"<a class='button' href='/kea3/chats'>Conversations · {len(chats)}</a></div>"
        "<div class='attn' id='k3-attn' hidden><h2>Needs a look <kbd>n</kbd> <kbd>p</kbd></h2>"
        + (f"<table class='att'><tbody>{rows}</tbody></table>" if rows else "<p class='empty'>Nothing needs a look.</p>")
        + "</div>"
        f"<div class='legend'>{legend}<span>· ✓ supported ✗ refuted ≠ contested ⊘ rejected ⚑ objections ◆ mean "
        "support ✎ notes waiting</span></div>"
        "</div>"
        "<div class='read' id='k3-read' hidden role='region' aria-label='The node'>"
        "<div class='readbar'><button type='button' id='k3-back' title='Esc'>← Graph</button>"
        "<span class='where' id='k3-where'></span><div class='levels' id='k3-rate'></div></div>"
        "<div class='scroll' id='k3-scroll'><div class='page'><article class='md' id='k3-text' tabindex='-1'></article>"
        "<aside class='notes' id='k3-notes' aria-label='Notes'></aside></div></div>"
        "</div>"
        "<button type='button' class='selnote' id='k3-selnote' hidden>✎ Note on these words <kbd>c</kbd></button>"
        "<div class='status' id='k3-status'><span class='what'></span><span class='keys'></span></div>"
        "<div class='keysbox' id='k3-keys' hidden role='dialog' aria-modal='true' aria-label='Keys'><div class='box' "
        f"tabindex='-1'><h2 style='margin-top:0'>Keys</h2>{keys_table()}<p class='empty'>More on the "
        "<a href='/kea3/help'>help page</a>. <kbd>Esc</kbd> closes.</p></div></div>"
        "</div>"
        f"<script type='application/json' id='kea3-data'>{_json_for_script(graph)}</script>"
        f"<script type='application/json' id='kea3-conf'>{_json_for_script(conf)}</script>"
        "<script src='/kea3/cytoscape.min.js'></script><script src='/kea3/marked.min.js'></script>"
        f"<script>{SCRIPT}</script>")
    return _page(f"{name} · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")


def _counts(item: dict) -> str:
    counts = item.get("counts") or {}
    if item.get("capture_status") != "done" or not counts:
        return {"running": "being checked", "failed": "check failed"}.get(str(item.get("capture_status") or ""),
                                                                          "not checked yet" if item.get("complete") else "parts missing")
    shown = " · ".join(f"<span class='v-{verdict}'>{int(counts.get(verdict) or 0)} {verdict}</span>"
                       for verdict in ("captured", "partly", "missing", "distorted"))
    return shown + (" · taken up" if item.get("taken_up") else "")


def conversations_page(hub_title: str, domain: str, person: str, graph: dict, sign_out_url: str) -> str:
    """https://<domain>/kea3/chats: the conversations the chat agent saved, and how much of each the graph holds."""
    right = (f"<a href='/kea3'>Graph</a><a href='/kea3/help'>Help</a><span class='who'>{_esc(person)}</span>"
             f"<a href='{_esc(sign_out_url)}'>Sign out</a>")
    chats = graph.get("conversations") or []
    rows = "".join(
        f"<tr><td><a href='/kea3/chat/{_esc(item.get('id'))}'>{_esc(item.get('title'))}</a></td><td>{_esc(item.get('person'))}</td>"
        f"<td class='n'>{_esc(str(item.get('started') or '')[:10])}</td>"
        f"<td class='n'>{int(item.get('characters') or 0) // 1000 or '<1'} k characters</td><td>{_counts(item)}</td></tr>"
        for item in chats)
    body = (
        "<div class='k3'><div class='doc'><h1 class='page'>Conversations</h1>"
        "<p class='empty'>What was said in chats and calls, saved by Claude (ask it to \"save this conversation\"). "
        "After each one is saved, a fresh model lists the scientific points that were said and checks each against "
        "the graph: in the graph, partly, missing, or said differently. Claude takes up what is missing in the next "
        "conversation.</p>"
        + (f"<table class='list'><thead><tr><th>Conversation</th><th>With</th><th>Saved</th><th>Size</th>"
           f"<th>In the graph</th></tr></thead><tbody>{rows}</tbody></table>" if rows
           else "<p>No conversation saved yet.</p>")
        + "</div></div>")
    return _page(f"Conversations · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")


CHAT_SCRIPT = r"""
(function () {
  const CHAT = JSON.parse(document.getElementById('kea3-chat').textContent);
  const safe = s => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const renderer = typeof marked === 'undefined' ? null : new marked.Renderer();
  if (renderer) renderer.link = (href, title, text) => /^#/.test(href || '') ? `<a href="/kea3${href}">${text}</a>`
                                         : /^https?:/.test(href || '') ? `<a href="${safe(href).replace(/"/g, '&quot;')}">${text}</a>` : text;
  document.getElementById('k3-log').innerHTML = renderer ? marked.parse(safe(CHAT.text), {renderer, gfm: true, breaks: true})
                                                         : '<pre style="white-space:pre-wrap">' + safe(CHAT.text) + '</pre>';
})();
"""


def conversation_page(hub_title: str, domain: str, person: str, chat: dict, sign_out_url: str) -> str:
    """https://<domain>/kea3/chat/<id>: one saved conversation, with the capture check beside it."""
    right = (f"<a href='/kea3/chats'>Conversations</a><a href='/kea3'>Graph</a><span class='who'>{_esc(person)}</span>"
             f"<a href='{_esc(sign_out_url)}'>Sign out</a>")
    capture = chat.get("capture") or {}
    status = str(chat.get("capture_status") or "")
    points = capture.get("points") or [] if status == "done" else []
    groups = []
    for verdict in ("missing", "distorted", "partly", "captured"):
        chosen = [point for point in points if point.get("verdict") == verdict]
        if not chosen:
            continue
        items = "".join(
            f"<div class='point'><div>{_esc(point.get('said'))}</div><div class='meta'>{_esc(point.get('who') or '')}"
            f"{' · ' + _esc(point.get('kind')) if point.get('kind') else ''}"
            + "".join(f" · <a href='/kea3#{_esc(node)}'>{_esc(node)}</a>" for node in point.get("nodes") or [])
            + "</div>" + (f"<div class='meta'>{_esc(point.get('note'))}</div>" if point.get("note") else "") + "</div>"
            for point in chosen)
        groups.append(f"<h2 class='v-{verdict}'>{_esc(VERDICT_WORDS[verdict])} · {len(chosen)}</h2>{items}")
    if status == "done":
        head = (f"<p>{_esc(capture.get('summary') or '')}</p><p class='empty'>Checked by {_esc(capture.get('model') or '')}, "
                f"{_esc(str(capture.get('ended') or '')[:16].replace('T', ' '))}."
                + (f" Taken up: {_esc(chat.get('capture_note') or '')}" if chat.get("capture_handled") else
                   " Claude takes up what is missing in the next conversation.") + "</p>")
    elif status == "running":
        head = "<p>The check is running; reload in a few minutes.</p>"
    elif status == "failed":
        head = f"<p class='problem'>The check could not run: {_esc(str(capture.get('error') or '')[:300])}</p>"
    else:
        head = "<p class='empty'>Not checked yet" + ("" if chat.get("complete") else " (parts are still missing)") + ".</p>"
    nodes = " ".join(f"<a href='/kea3#{_esc(node)}'>{_esc(node)}</a>" for node in chat.get("nodes") or [])
    body = (
        "<div class='k3'><div class='chat'><div><h1 class='page'>" + _esc(chat.get("title")) + "</h1>"
        f"<p class='empty'>With {_esc(chat.get('person'))}, saved by {_esc(chat.get('saved_by'))} "
        f"{_esc(str(chat.get('started') or '')[:16].replace('T', ' '))}; {len(str(chat.get('text') or ''))} characters"
        + (f"; nodes: {nodes}" if nodes else "") + ". As written down by the chat agent, not a word-for-word recording.</p>"
        "<article class='md' id='k3-log'></article></div>"
        f"<aside class='points'><h2 style='margin-top:0'>Does the graph hold it?</h2>{head}{''.join(groups)}</aside></div></div>"
        f"<script type='application/json' id='kea3-chat'>{_json_for_script({'text': chat.get('text') or ''})}</script>"
        f"<script src='/kea3/marked.min.js'></script><script>{CHAT_SCRIPT}</script>")
    return _page(f"{chat.get('title') or 'Conversation'} · {hub_title}", hub_title, domain, right,
                 f"<style>{STYLE}</style>{body}")


def help_page(hub_title: str, domain: str, signed_in: bool) -> str:
    """https://<domain>/kea3/help: what Kea3 is, what the pages show, notes, ratings, conversations and the keys."""
    right = (f"<a href='/kea3'>Graph</a><a href='/'>{'Your projects' if signed_in else 'Projects'}</a>")
    lanes = "".join(f"<li><span style='display:inline-block;width:11px;height:11px;border-radius:3px;background:"
                    f"{COLOURS[kinds[0]]};margin-right:6px'></span><b>{_esc(label)}</b></li>" for label, kinds in LANES)
    body = (
        "<div class='k3'><div class='doc'><h1 class='page'>Kea3: help</h1>"
        "<h2>What Kea3 is</h2>"
        "<p>Kea3 keeps a research project as a graph: the questions we ask, the hypotheses that could answer them, the "
        "premises and decisions they rest on, the surveys, probes and tests that were run, their results, and the "
        "caveats and objections that qualify them. A <b>probe</b> is a careful but exploratory analysis, not fixed in "
        "advance; a <b>test</b> is formal and planned: its prediction, method, data, replicate unit, threshold and "
        "error rate are fixed before it runs, so its result can count as a priori. A probe whose plan is complete can "
        "be promoted to a test; it then gets a test number (E4 becomes T19). You build it by talking about the science, by voice or in a chat; Claude writes "
        "the nodes in the background, at the level set for this hub. Nothing waits for a sign-off. Instead, a "
        "stronger model reviews every new question, hypothesis and test and raises objections (a probe gets a light "
        "review that does not hold it back), a node is reviewed again once its objections are handled and it "
        "changed, and every node that much of "
        "the work rests on and that nobody has rated yet is listed under <i>Needs a look</i>.</p>"
        "<h2>The graph</h2>"
        f"<p>The graph fills the window, laid out in lanes from left to right:</p><ul>{lanes}</ul>"
        "<p>An arrow points from a node to what it rests on or bears on (a result <i>answers</i> a survey and "
        "<i>supports</i> a hypothesis; a probe or test <i>tests</i> a hypothesis; a caveat <i>qualifies</i> a result). Within a "
        "lane, nodes sit next to what they link to, so the picture is the same at every visit.</p>"
        "<ul><li>A <b>double red rim</b> means the node needs a look: it rests on something refuted or rejected, has "
        "open objections, changed since its review, or is hard to read for this hub's readers. <i>Needs a look</i> "
        "(top right, or <kbd>l</kbd>) lists them.</li>"
        "<li><b>✓ ✗ ≠</b>: results support, refute, or disagree about a hypothesis or premise.</li>"
        "<li><b>⊘</b>: someone rejects the node. <b>⚑3</b>: three objections from the review are still open (tick "
        "<i>objections</i> to see them). <b>◆4</b>: the mean support of the people who rated it. <b>✎2</b>: two notes "
        "wait for Claude.</li></ul>"
        "<h2>Reading a node</h2>"
        "<p>Click a node (or select it with the arrow keys and press Enter) to read it: Kea3's text in large type, with "
        "the notes people left in the margin on the right, each beside the passage it is about (on a phone, under it). "
        "The text says what the node says, where it stands, what a probe or test still needs before its result can count as "
        "fixed in advance, the numbers recorded, its connections (click an id to go there), and the review's "
        "objections. <kbd>Esc</kbd> or the browser's back button returns to the graph.</p>"
        "<h2>Notes</h2>"
        "<p>Click a passage (or move to it with <kbd>j</kbd> and <kbd>k</kbd>) and press <kbd>c</kbd> or the <b>+</b> "
        "beside it to leave a note on it; select a few words to leave a note on just those. A note on the title, or "
        "<i>Note on the node</i>, is about the whole node. Claude takes each note up in the next conversation: it "
        "changes the passage, adds a caveat, or says why not; the note then shows what was done.</p>"
        "<h2>Rating a node</h2>"
        "<p>Say how sure you are that it holds: <b>1</b> maybe, <b>2</b> somewhat sure, <b>3</b> fairly sure, <b>4</b> "
        "quite sure, <b>5</b> certain. Or <b>reject</b> it, with the reason. A new rating replaces your earlier one. A "
        "reject flags the node and everything that rests on it until you change your rating. Ratings and notes are "
        "recorded as yours, and you can give them by voice as well (\"I'm fairly sure about H1\", \"I reject R3: the "
        "null is wrong\").</p>"
        "<h2>Conversations</h2>"
        "<p>Ask Claude to save the conversation (\"save this conversation\"); it also offers when a working "
        "conversation ends. Claude writes the exchange down as it has it, so it is close to, but not, a word-for-word "
        "recording. A fresh model then lists the scientific points that were said and checks each against the graph: "
        "in the graph, partly, missing, or said differently. <a href='/kea3/chats'>Conversations</a> shows them; Claude "
        "takes up what is missing in the next conversation. This is how we see whether talking builds the graph "
        "well.</p>"
        f"<h2>Keys</h2><p>The pages work without a mouse. The keys are those of Kea 1's graph where they mean the same.</p>"
        f"{keys_table('keys')}"
        "</div></div>")
    return _page(f"Kea3 help · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")


def problem_page(hub_title: str, domain: str, person: str, text: str, sign_out_url: str) -> str:
    right = f"<a href='/'>Your projects</a><span class='who'>{_esc(person)}</span><a href='{_esc(sign_out_url)}'>Sign out</a>"
    body = (f"<div class='k3'><div class='doc'><h1 class='page'>Kea3</h1><p class='problem'>This cannot be shown now: "
            f"{_esc(text)}.</p></div></div>")
    return _page(f"Kea3 · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")
