"""Kea3's graph on the hub's web pages: the lab's research graph to look at, read and annotate after the fact.

Kea3 is worked on by talking (voice and chat, the kea3_* tools); these pages are for inspecting what came of it. The
hub fetches the whole graph live from Kea3 (``kea3link.graph``).

- The story (Kea 1.52) is the first view, and the one for phones: the work as a list, read from top to bottom. *Most
  relied on* first (Kea3's ``relied_on_by``: what a change to the node would reach), to grade first; then questions
  and hypotheses, each with its standing and one line on what tests it; opened, a hypothesis shows its tests, probes
  and surveys, each of those its results with their label (a priori, post hoc, exploratory), caveats under what they
  qualify. A test shows how much of its plan is fixed and how a run now would count (Kea3's ``criteria``); a result
  that alone decides a hypothesis's standing says so. Keys: arrows (or j k) move and open, Enter reads, 1-5 grade, v
  switches to the graph.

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
.k3 .k3bar{position:fixed;left:0;right:0;top:var(--k3-hub,46px);display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;
padding:8px 16px;background:#fff;border-bottom:1px solid var(--line);z-index:7;font-size:13.5px}
.k3 .k3bar h1{font-size:17px;margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:30ch}
.k3 .k3bar input[type=search]{font:inherit;padding:5px 8px;border:1px solid var(--line);border-radius:6px;min-width:240px;background:#fff}
.k3 .k3bar .spacer{flex:1}
.k3 .k3bar a.button{display:inline-block;font-size:13.5px;padding:5px 11px;border:1px solid var(--line);border-radius:6px;
background:#fff;color:var(--fg);text-decoration:none}
.k3 .k3bar .short{display:none}
.k3 .tabs{display:inline-flex;border:1px solid var(--line);border-radius:7px;overflow:hidden;align-items:stretch}
.k3 .tabs button{border:0;border-radius:0;padding:5px 13px}
.k3 .tabs button+button{border-left:1px solid var(--line)}
.k3 .tabs button[aria-selected=true]{background:#1d2330;color:#fff}
.k3 .stage{position:fixed;left:0;right:0;top:var(--k3-top,90px);bottom:30px;background:#fff}
/* the story: the work as a list */
.k3 .storyview{position:fixed;left:0;right:0;top:var(--k3-top,90px);bottom:30px;overflow:auto;background:var(--bg)}
.k3 .tree{max-width:1080px;margin:0 auto;padding:6px 16px 70px}
.k3 .lede{color:var(--muted);font-size:13.5px;margin:10px 0 2px;line-height:1.5}
.k3 .srow{display:grid;grid-template-columns:24px minmax(0,1fr) auto;gap:1px 12px;align-items:start;
padding:7px 12px 7px calc(8px + var(--d,0) * 24px);border-bottom:1px solid var(--line);background:#fff;cursor:pointer;
font-size:14.5px;line-height:1.4;scroll-margin:60px}
.k3 .srow:hover{background:#f6f8fc}
.k3 .srow.at{background:#eaf1fb;box-shadow:inset 3px 0 0 #1f5fa8}
.k3 .srow:focus{outline:none}.k3 .srow:focus-visible{outline:3px solid #f0b429;outline-offset:-3px}
.k3 .srow.sec{background:transparent;border-bottom:1px solid #cfd5df;padding-top:20px;font-size:12.5px;text-transform:uppercase;
letter-spacing:.05em;color:#4a5160;font-weight:700}
.k3 .srow.sec .count{color:var(--muted);font-weight:600;margin-left:4px}
.k3 .srow.sec .secnote{grid-column:2/4;text-transform:none;letter-spacing:0;font-weight:400;font-size:13px;color:var(--muted)}
.k3 .srow.sec.at{background:#eaf1fb}
.k3 .srow.more{color:#1f5fa8;font-size:13.5px}
.k3 .tw{display:inline-block;width:20px;text-align:center;color:#7a8291;font-size:11px;line-height:20px;transition:transform .12s}
.k3 .srow[aria-expanded=true]>.tw{transform:rotate(90deg)}
.k3 .sline{display:flex;gap:8px;align-items:baseline;min-width:0}
.k3 .sid{font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}
.k3 .stitle{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.k3 .smeta{grid-column:2;color:#5c6370;font-size:12.5px;display:flex;flex-wrap:wrap;gap:1px 12px}
.k3 .smeta:empty{display:none}
.k3 .sside{grid-row:1;grid-column:3;display:flex;gap:12px;align-items:baseline;font-size:12.5px;white-space:nowrap;color:#5c6370}
.k3 .warn{color:#b3261e}.k3 .ref{font-weight:600;color:#1d2330}
.k3 .rely{font-variant-numeric:tabular-nums}.k3 .rely b{color:#1d2330}
.k3 .g-none{color:#9b5d12}.k3 .g-on{color:#1f5fa8;font-weight:600}.k3 .g-rej{color:#b3261e;font-weight:600}.k3 .g-me{color:#1d2330}
.k3 .chip{display:inline-block;font-size:11.5px;line-height:1.15;padding:2px 6px;border-radius:4px;border:1px solid #d5d9e0;
white-space:nowrap;font-weight:600;color:#5c6370;background:#fff}
.k3 .c-test{background:#fff;border:1.5px solid #2a7f62;color:#1f5f49}
.k3 .c-probe{color:#3d6b21;border:1px dashed #4f8a2b}
.k3 .c-survey{color:#12656c;border:1px dotted #17818a}
.k3 .c-apriori{background:#1d2330;border-color:#1d2330;color:#fff}
.k3 .c-posthoc{background:#fff3e0;border-color:#e0a050;color:#8a4f0c}
.k3 .c-exploratory{color:#5c6370;border-color:#c3c9d4}
.k3 .c-supported{background:#e6f4ea;border-color:#9fd0ae;color:#1e6b3a}
.k3 .c-refuted{background:#fde8e8;border-color:#f0b4b4;color:#9b1c1c}
.k3 .c-contested{background:#f3e8fd;border-color:#cfb0ec;color:#6a2c91}
.k3 .readbar .trail{display:flex;gap:4px;align-items:center;flex-wrap:wrap;font-size:13px;color:var(--muted)}
.k3 .readbar .trail button{padding:2px 7px;font-size:12.5px}
.k3 .readbar .trail .here{font-weight:700;color:#1d2330}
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
.k3 .attn{position:fixed;right:12px;top:calc(var(--k3-top,90px) + 8px);width:min(440px,calc(100% - 24px));
max-height:calc(100% - var(--k3-top,90px) - 60px);
overflow:auto;background:#fff;border:1px solid var(--line);border-radius:8px;box-shadow:0 6px 24px rgba(20,24,33,.14);
z-index:6;padding:8px 10px}
.k3 .attn h2{font-size:12.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:2px 0 6px}
.k3 table.att{width:100%;border-collapse:collapse;font-size:13.5px}
.k3 table.att td{padding:5px 6px;border-bottom:1px solid var(--line);vertical-align:top}
.k3 tr.row{cursor:pointer}.k3 tr.row:hover td,.k3 tr.row.at td{background:#f3f6fb}
.k3 td.why{color:#9b3d12;font-size:12.5px}
/* the reading view */
.k3 .read{position:fixed;left:0;right:0;top:var(--k3-hub,46px);bottom:30px;background:var(--bg);z-index:10;display:flex;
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
.k3 .side{position:relative;min-width:0}
.k3 .notes{position:relative;min-height:10px}
/* beside the text: what the node is, its connections and its objections */
.k3 .facts{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 12px 12px;margin-bottom:16px;
font-size:13.5px;line-height:1.45}
.k3 .facts:empty{display:none}
.k3 .facts .what{margin:0 0 4px}.k3 .facts .what a{color:#1f5fa8;font-size:12.5px;white-space:nowrap}
.k3 .facts h3{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:12px 0 3px}
.k3 .facts h3 .count{text-transform:none;letter-spacing:0;margin-left:5px}
.k3 .facts .gw{color:var(--muted);font-size:12.5px;margin:6px 0 0}
.k3 .facts .lk{display:flex;gap:6px;align-items:baseline;padding:3px 5px;margin:0 -5px;border-radius:5px;color:inherit;
text-decoration:none;min-width:0}
.k3 .facts .lk:hover,.k3 .facts .lk:focus{background:#eef3fb;outline:none}
.k3 .facts .lk:focus-visible{box-shadow:0 0 0 2px #1f5fa8}
.k3 .facts .lk .sid,.k3 .facts .lk .chip,.k3 .facts .lk .sev{flex:none}
.k3 .facts .lk .lt{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.k3 .facts .sev{font-size:11.5px;font-weight:600;color:#b3261e}.k3 .facts .done{font-size:11.5px;color:var(--muted)}
.k3 .facts .ids{display:flex;flex-wrap:wrap;gap:4px;margin:2px 0}
.k3 .facts a.idc{display:inline-block;margin:0;padding:1px 7px;border:1px solid #c9ced8;border-radius:4px;font-weight:700;
font-size:13px;font-variant-numeric:tabular-nums}
.k3 .facts a.idc[class*=' k-']{background:var(--k);border-color:var(--k);color:#fff}
.k3 .facts a.idc:hover,.k3 .facts a.idc:focus{filter:brightness(1.12);background:var(--k)}
.k3 .facts a.idc.l-apriori{box-shadow:0 0 0 2px #fff,0 0 0 3.5px #1d2330}
.k3 .facts a.idc.l-posthoc{box-shadow:0 0 0 2px #fff,0 0 0 3.5px #d08a2e}
.k3 .facts details summary{cursor:pointer;color:var(--muted);font-size:12.5px;margin-top:6px}
.k3 .facts .hint2{color:var(--muted);font-size:12.5px;margin:0 0 3px}
.k3 .what-top{display:none}
/* the contents of a node: a column on the left on wide screens, else a list under the Contents button */
.k3 .toc{display:none;font-size:13.5px;line-height:1.35}
.k3 .toc.open{display:block;position:fixed;left:18px;width:300px;max-height:65vh;overflow:auto;z-index:16;background:#fff;
border:1px solid var(--line);border-radius:10px;padding:8px 8px 10px;box-shadow:0 6px 24px rgba(20,24,33,.18)}
.k3 .toc .toch{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:2px 8px 6px}
.k3 .toc ol{list-style:none;margin:0;padding:0}
.k3 .toc li.sep{border-top:1px solid var(--line);margin:6px 8px}
.k3 .toc button{display:block;width:100%;text-align:left;background:none;border:none;border-left:3px solid transparent;
border-radius:0 5px 5px 0;padding:4px 8px;color:#1d2330;font:inherit;cursor:pointer}
.k3 .toc button.sub{padding-left:20px}
.k3 .toc button:hover,.k3 .toc button:focus{background:#eef3fb;outline:none}
.k3 .toc button:focus-visible{box-shadow:inset 0 0 0 2px #1f5fa8}
.k3 .toc button.on{border-left-color:#1f5fa8;font-weight:600}
@media (min-width:1400px){
.k3 .page{grid-template-columns:170px minmax(0,74ch) 340px;gap:0 48px}
.k3 .toc,.k3 .toc.open{display:block;position:sticky;top:0;left:auto;width:auto;max-height:calc(100vh - 170px);overflow:auto;
background:none;border:none;box-shadow:none;padding:4px 0;z-index:auto}
.k3 .tocbtn{display:none}}
.k3 .card .reply{border-top:1px solid var(--line);margin-top:7px;padding:6px 0 0 9px}
.k3 .card .acts{margin-top:4px}
.k3 button.linkish{background:none;border:none;padding:2px 0;color:#1f5fa8;font-size:13px;cursor:pointer;text-decoration:underline}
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
.k3 .storyview,.k3 .stage,.k3 .read{bottom:0}
.k3 .status{display:none}
.k3 .k3bar{padding:6px 10px;gap:6px 8px}
.k3 .k3bar h1{font-size:15px;max-width:40vw}
.k3 .k3bar input[type=search]{order:9;flex:1 1 100%;min-width:0;width:auto;font-size:16px}
.k3 .k3bar a.wide,.k3 kbd.hint,.k3 .k3bar .long,.k3 .secnote .long{display:none}
.k3 .k3bar .short{display:inline}
.k3 .k3bar button,.k3 .k3bar a.button{padding:6px 10px}
.k3 .tree{padding:4px 0 60px}
.k3 .lede{padding:0 12px}
.k3 .srow{grid-template-columns:32px minmax(0,1fr);padding:10px 12px 10px calc(4px + var(--d,0) * 14px);min-height:46px;
font-size:15px}
.k3 .srow.sec{padding-top:18px}
.k3 .stitle{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.k3 .sline{flex-wrap:wrap;row-gap:2px}
.k3 .sside{grid-row:auto;grid-column:2;flex-wrap:wrap;gap:2px 12px}
.k3 .tw{width:40px;height:40px;line-height:40px;margin:-9px 0 -9px -8px;font-size:14px}
.k3 .readbar{padding:6px 10px;gap:6px 8px}
.k3 .readbar .where{flex:1 1 auto}
.k3 .levels .q,.k3 .levels .long{display:none}
.k3 .levels button{padding:7px 11px;min-width:42px;min-height:44px}
.k3 .tools{top:6px;left:8px;right:8px;gap:6px}
.k3 .page,.k3 .chat{grid-template-columns:minmax(0,1fr)}
.k3 .notes{display:none}
.k3 .card{position:static;margin:8px 0 12px;font-size:14px}
.k3 .side{margin-top:14px}
.k3 .what-top{display:block;color:#4a5160;font-size:14.5px;margin:8px 0 4px}
.k3 .toc.open{left:10px;right:10px;width:auto}
.k3 .toc button{min-height:42px}
.k3 .tocbtn kbd{display:none}
.k3 .facts .what{display:none}
.k3 .facts .lk{min-height:40px;align-items:center}
.k3 .facts a.idc{min-width:44px;min-height:40px;line-height:36px;text-align:center}
.k3 button.linkish{min-height:40px;font-size:14px}
.k3 .md{padding:6px 16px 16px;font-size:16px}.k3 .md h2{font-size:20px}
.k3 .scroll{padding:12px 8px 80px}
.k3 .addnote{display:none}
.k3 .legend{display:none}
.k3 .chat .points{position:static;max-height:none}}
"""

# lane (left to right) and colour per kind; entities (datasets, genes, cell types ...) share lane 0
LANES = [("Data and what is taken as given", ["entity", "premise", "decision", "term"]),
         ("Questions", ["question"]), ("Hypotheses", ["hypothesis"]),
         ("Tests, probes and surveys", ["test", "probe", "survey"]),
         ("Results", ["result"]), ("Caveats and objections", ["caveat", "objection"])]
# one colour per kind, Kea 1's where the kind is the same (question, hypothesis, premise, result, decision, caveat,
# term), so a reader of Kea 1 knows them at a glance; ids are badges in these colours, the graph's borders use them
COLOURS = {"question": "#1f77b4", "hypothesis": "#a23c9e", "premise": "#6a4c93", "decision": "#757575",
           "term": "#5f6b7a", "entity": "#8c8577", "survey": "#17818a", "probe": "#4f8a2b", "test": "#2a7f62",
           "result": "#8c564b",
           "caveat": "#c64f00", "objection": "#c0392b"}
# .k-<kind> sets --k, the kind's colour; .sid (an id) is a badge in it
STYLE += "".join(f".k3 .k-{kind}{{--k:{colour}}}" for kind, colour in COLOURS.items()) + (
    ".k3 .sid[class*=' k-']{background:var(--k);color:#fff;border-radius:4px;padding:1px 6px;font-size:.92em}"
    ".k3 .md h2 .sid{font-size:.8em;vertical-align:.12em;padding:2px 8px;margin-right:2px}")
EDGE_COLOURS = {"supports": "#2e7d4f", "refutes": "#b3261e", "disputes": "#b3261e", "tests": "#6a4c93",
                "addresses": "#1f5fa8", "answers": "#1f5fa8", "qualifies": "#b5651d", "rival_of": "#6a4c93"}
LEVEL_WORDS = {1: "maybe", 2: "somewhat sure", 3: "fairly sure", 4: "quite sure", 5: "certain"}
VERDICT_WORDS = {"missing": "Missing from the graph", "distorted": "Said differently in the graph",
                 "partly": "Partly in the graph", "captured": "In the graph"}

# the keys, shown in the keys overlay, on /kea3/help and (some) in the status bar
KEYS = [
    ("In the story (the list)", [("↓ ↑ or j k", "the next or previous line"),
                                 ("→ ←", "open a line to see its tests, probes and results / close it, or go up a level"),
                                 ("Enter or Space", "read the node (a click does the same)"),
                                 ("x", "open or close every line"),
                                 ("v", "switch between the story and the graph")]),
    ("In the graph", [("← → or A D", "along the links: left to what the node rests on, right to what builds on it"),
                      ("↑ ↓ or W S", "the node above or below in the same lane"),
                      ("n / p", "the next or previous node that needs a look"),
                      ("Enter or Space", "read the selected node (a click on a node does the same)"),
                      ("/", "find by id, word or tag; Enter goes to the first match"),
                      ("f", "fit the whole graph; z zooms to the node and its links"),
                      ("o / e", "show or hide objections as nodes / data, genes and other entities"),
                      ("v", "back to the story")]),
    ("Reading a node", [("j k or ↓ ↑", "the next or previous passage"),
                        ("c", "a note on the passage (or on the words you selected); on the title: on the whole node"),
                        ("C", "reply to the last note on the passage (Shift+c)"),
                        ("i", "to the connections and objections beside the text; Tab moves through them"),
                        ("t", "the contents of the node: ↓ ↑ choose a section, Enter goes there, Esc closes"),
                        ("u", "up the trail: from a result to its probe or test, from there to the hypothesis"),
                        ("← → n p", "to a linked node, or the next that needs a look, as in the graph"),
                        ("Esc", "back to the graph (or close the note you are writing)")]),
    ("Grading (anywhere)", [("1 … 5", "support it: 1 maybe, 2 somewhat sure, 3 fairly sure, 4 quite sure, 5 certain"),
                                   ("r", "reject it: say why (Ctrl+Enter sends)")]),
    ("Elsewhere", [("?", "these keys; Esc closes"), ("l", "the list of what needs a look"), ("g h", "the hub's front page"), ("g k", "the help page"),
                   ("g c", "the saved conversations")]),
]


# kind -> (letter, meaning), as in Kea3's vocab.KINDS; the graph of Kea3 0.6.2 or later brings its own ("kinds")
KIND_INFO = {
    "question": ("Q", "What we want to know, in one sentence; answered through the hypotheses that address it and the probes and tests that test them. It does not run itself."),
    "hypothesis": ("H", "A claim about biology that data could show wrong; says what we would see if it holds and if it fails."),
    "premise": ("P", "Something taken as true for now (known, or stated by a person); can carry settled conventions such as the replicate unit."),
    "caveat": ("C", "A doubt or limit that could make a result misleading."),
    "decision": ("D", "A choice made, with its reason (a threshold, a cohort, a method)."),
    "term": ("W", "A definition: what a measure or word means here."),
    "survey": ("S", "A look at the data without a hypothesis (counts, distributions)."),
    "probe": ("E", "A careful but exploratory analysis, not fixed in advance; its results are exploratory. Promoted to a test once its criteria are complete."),
    "test": ("T", "A formal, planned test of a hypothesis: prediction, method, data, replicate unit, threshold and alpha fixed before it runs; its result is a priori when they were complete at its first run."),
    "result": ("R", "What a run found: facts, effect sizes, n; no interpretation."),
    "objection": ("X", "A problem raised against a node by the adversarial reviewer or a person; ends as fixed, caveat or dismissed."),
}


def letters_table() -> str:
    """What the letter of an id means (W1 is a term), for the help page."""
    rows = "".join(f"<tr><td><b>{letter}</b></td><td>{_esc(kind)}</td><td>{_esc(meaning)}</td></tr>"
                   for kind, (letter, meaning) in KIND_INFO.items())
    return (f"<table class='keys'><tr><th>Letter</th><th>Kind</th><th>What it is</th></tr>{rows}</table>"
            "<p>Data, genes, cell types and other entities keep their own ids (for example <code>HGNC:11999</code> "
            "for a gene).</p>")


def sent_text(kind: str, node: str, level, anchored: bool = False, reply: bool = False) -> str:
    """What the page says after a rating or a note went to Kea3."""
    if reply:
        return "Reply sent. Claude reads it with the note it answers in the next conversation."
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
  const top = document.querySelector('.topbar'), ownBar = document.querySelector('.k3bar');
  const setTop = () => { const hub = top ? top.offsetHeight : 46;
    document.documentElement.style.setProperty('--k3-hub', hub + 'px');
    document.documentElement.style.setProperty('--k3-top', hub + (ownBar ? ownBar.offsetHeight : 44) + 'px'); };
  setTop(); window.addEventListener('resize', setTop);
  const objections = {};
  DATA.edges.forEach(e => { const from = byId[e.source]; if (from && from.kind === 'objection' && from.open) objections[e.target] = (objections[e.target] || 0) + 1; });
  const people = n => n.people || {supporters: 0, rejects: 0, stances: []};
  const notesOf = n => n.comments || (n.comments = []);
  /* flags that mean the node may be wrong (not: open objections, which have their own count, or wording) */
  const SERIOUS = /^(rests on |rejected by |results both support|changed since its last review)/;
  const seriousFlags = n => (n.flags || []).filter(f => SERIOUS.test(f));
  const objectionsOf = n => { for (const f of n.flags || []) { const m = /^(\d+) open objection\(s\)(?:, (\d+) major)?/.exec(f);
    if (m) return {open: Number(m[1]), major: Number(m[2] || 0)}; } return {open: objections[n.id] || 0, major: 0}; };
  const LABEL_MARK = {'a priori': ' · a priori', 'post hoc': ' · post hoc'};
  /* what the letter of an id means: W1 is a term */
  const KINDS = Object.assign({}, CONF.kinds || {}, DATA.kinds || {});
  const kc = n => 'k-' + (n.entity ? 'entity' : n.kind);
  const kindTip = n => { const k = KINDS[n.kind]; if (n.entity || !k) return n.kind;
    return `${k.letter} = ${n.kind}: ${k.meaning}`; };
  const an = word => /^[aeiou]/i.test(word) ? 'an' : 'a';
  const kindLine = n => { const k = KINDS[n.kind];
    if (n.entity) return `<span class="sid ${kc(n)}">${esc(n.id)}</span> is ${an(n.kind)} <b>${esc(n.kind)}</b>: data, a gene, a cell type or another entity the work names.`;
    return `<span class="sid ${kc(n)}">${esc(n.id)}</span> is ${an(n.kind)} <b>${esc(n.kind)}</b>${k ? ` (ids starting with ${esc(k.letter)}). ${esc(k.meaning)}` : '.'}`; };
  const label = n => {
    const p = people(n), notes = notesOf(n).filter(c => !c.handled).length;
    return (p.rejects ? '⊘ ' : '') + (STAND[n.standing] || '') + n.id + (n.kind === 'result' ? LABEL_MARK[n.label] || '' : '') + '  ' + cut(n.title, 64)
      + (objections[n.id] ? '  ⚑' + objections[n.id] : '') + (p.supporters ? '  ◆' + p.mean_level : '') + (notes ? '  ✎' + notes : '');
  };

  /* ================================================================ the graph */
  const cy = cytoscape({container: box('graph'), wheelSensitivity: 0.25, minZoom: 0.1, maxZoom: 2.5,
    elements: [...DATA.nodes.map(n => ({data: {id: n.id, kind: kindOf(n), c: COLOURS[kindOf(n)] || '#8a94a6', label: label(n),
                 flagged: seriousFlags(n).length ? 1 : 0, rejected: people(n).rejects ? 1 : 0, open: n.open ? 1 : 0,
                 lab: n.kind === 'result' ? n.label || '' : ''}})),
               ...DATA.edges.map((e, i) => ({data: {id: 'e' + i, source: e.source, target: e.target, pred: e.pred,
                 c: EDGES[e.pred] || '#a9b0bc', dashed: ['rival_of', 'derived_from', 'about'].includes(e.pred) ? 1 : 0}}))],
    style: [
      {selector: 'node', style: {shape: 'round-rectangle', width: 200, height: 50, 'background-color': '#fff',
        'border-width': 2, 'border-color': 'data(c)', label: 'data(label)', 'font-size': 11, color: '#1d2330',
        'text-wrap': 'wrap', 'text-max-width': 186, 'text-valign': 'center', 'text-halign': 'center'}},
      {selector: 'node[kind = "test"]', style: {'border-width': 3.5}},
      {selector: 'node[kind = "probe"]', style: {'border-style': 'dashed'}},
      {selector: 'node[kind = "survey"]', style: {'border-style': 'dotted', 'border-width': 2.5}},
      {selector: 'node[lab = "a priori"]', style: {'border-width': 4, 'background-color': '#eef2f8'}},
      {selector: 'node[lab = "post hoc"]', style: {'border-width': 3, 'border-color': '#d08a2e'}},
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
    readable();
  }
  const fit = () => cy.fit(cy.nodes(':visible'), 60);
  function readable() {                              // the whole graph when its labels can be read, else a readable part
    fit(); if (cy.zoom() >= 0.55) return;
    const at = (selected && cy.$id(selected).length) ? cy.$id(selected) : cy.$id(firstNode() || '');
    cy.zoom(0.75); if (at.length) cy.center(at);
  }
  function visibility() {
    const hideX = !box('k3-objections').checked, hideE = !box('k3-entities').checked;
    cy.nodes().forEach(n => n.toggleClass('hidden', (hideX && n.data('kind') === 'objection') || (hideE && n.data('kind') === 'entity')));
    layout();
    if (view !== 'graph') graphSized = false;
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
  const reader = box('k3-read'), article = box('k3-text'), notes = box('k3-notes'), scroller = box('k3-scroll'), facts = box('k3-facts');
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
  /* Kea3's text ends with the node's connections and its objections (for voice); on the page they go beside the text */
  const headOf = el => el && el.tagName === 'P' && el.firstChild && el.firstChild === el.firstElementChild
                       && el.firstElementChild.tagName === 'STRONG' ? el.firstElementChild.textContent.trim() : '';
  function takeSections() {
    const links = [];
    Array.from(article.querySelectorAll(':scope > p')).forEach(head => {
      const word = headOf(head); if (!head.isConnected) return;
      if (word === 'Connections') {
        const list = head.nextElementSibling;
        if (list && list.tagName === 'UL') { list.querySelectorAll(':scope > li').forEach(li => {
          const link = li.querySelector('a[href^="#"]'), said = li.textContent, colon = said.indexOf(':');
          if (link && colon > 0) links.push({word: said.slice(0, colon).trim(), id: decodeURIComponent(link.getAttribute('href').slice(1))}); });
          list.remove(); }
        head.remove();
      } else if (/^Objections from/.test(word)) {
        let next = head.nextElementSibling;
        while (next && !/^(Review|Runs|People)\b/.test(headOf(next)) && !/^H[23]$/.test(next.tagName)) { const after = next.nextElementSibling; next.remove(); next = after; }
        head.remove();
      }
    });
    return links;
  }
  function linkRow(id, extra = '') {
    const d = byId[id]; if (!d) return `<div class="lk"><span class="sid">${esc(id)}</span></div>`;
    const tag = d.kind === 'hypothesis' || d.kind === 'premise' || d.kind === 'result' || isAction(d.kind) ? chip(d) : '';
    return `<a class="lk" href="#${esc(id)}" title="${esc(id + ': ' + d.title)}"><span class="sid ${kc(d)}" title="${esc(kindTip(d))}">${esc(id)}</span>${extra}${tag}<span class="lt">${esc(d.title)}</span></a>`;
  }
  /* many links of one kind: ids only, the kind in the border (as in the graph), the title on hover */
  const idChip = id => { const d = byId[id]; if (!d) return `<span class="idc">${esc(id)}</span>`;
    const lab = d.kind === 'result' ? ' l-' + (d.label || 'exploratory').replace(/\s+/g, '') : '';
    return `<a class="lk idc ${kc(d)}${lab}" href="#${esc(id)}" title="${esc(id + ' · ' + d.kind + (d.kind === 'result' ? ', ' + (d.label || 'exploratory') : d.standing ? ', ' + d.standing : '') + ': ' + d.title)}">${esc(id)}</a>`; };
  const OBJECTION_STATE = {fixed: 'fixed', caveat: 'now a caveat', dismissed: 'dismissed'};
  function objectionsHtml(n) {
    const list = sources(n.id, 'challenges').filter(x => byId[x].kind === 'objection'); if (!list.length) return '';
    const major = x => byId[x].severity === 'major';
    const open = list.filter(x => byId[x].status === 'open').sort((a, b) => major(b) - major(a) || natural(a, b));
    const done = list.filter(x => byId[x].status !== 'open').sort(natural), heavy = open.filter(major).length, SHOWN = Math.max(2, heavy);
    const row = x => linkRow(x, major(x) && byId[x].status === 'open' ? '<span class="sev">major</span>' : byId[x].status !== 'open' ? `<span class="done">${esc(OBJECTION_STATE[byId[x].status] || byId[x].status)}</span>` : '');
    return `<h3>Objections<span class="count${heavy ? ' warn' : ''}">${open.length ? open.length + ' open' + (heavy ? ', ' + heavy + ' major' : '') : 'all handled'}</span></h3>`
      + (n.kind === 'probe' && open.length ? '<p class="hint2">A light review: only a major objection is raised before the run; the rest are taken into account during or after it.</p>' : '')
      + open.slice(0, SHOWN).map(row).join('')
      + (open.length > SHOWN ? `<details><summary>${open.length - SHOWN} more open</summary>${open.slice(SHOWN).map(row).join('')}</details>` : '')
      + (done.length ? `<details><summary>${done.length} handled</summary>${done.map(row).join('')}</details>` : '');
  }
  function factsHtml(n, links) {
    const groups = [];
    links.forEach(l => { let g = groups.find(x => x.word === l.word); if (!g) groups.push(g = {word: l.word, ids: []}); if (!g.ids.includes(l.id)) g.ids.push(l.id); });
    return `<p class="what">${kindLine(n)} <a href="/kea3/help#letters">All the letters</a></p>`
      + (groups.length ? '<h3>Connections</h3>' + groups.map(g => `<div class="gw">${esc(g.word)}</div>`
          + (g.ids.length <= 2 ? g.ids.map(id => linkRow(id)).join('') : `<div class="ids">${g.ids.map(idChip).join('')}</div>`)).join('') : '')
      + objectionsHtml(n);
  }
  facts.addEventListener('toggle', () => { if (reading) placeNotes(); }, true);
  facts.addEventListener('click', ev => {
    const link = ev.target.closest('a.lk'); if (!link) return;
    ev.preventDefault(); const id = decodeURIComponent(link.getAttribute('href').slice(1)); if (byId[id]) open(id);
  });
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
    if (!readKey || readKey.split(/[:/]/).pop() !== id) readKey = keyFor(id) || null;
    if (view === 'story' && !(rows.find(row => row.key === cursor) || {}).key?.startsWith('most:')) reveal(id, {quiet: true});
    box('k3-where').innerHTML = trailHtml(id);
    box('k3-where').querySelectorAll('button[data-go]').forEach(b => b.onclick = () => up(b.dataset.go));
    rateBar(n);
    article.innerHTML = renderMarkdown(n.text);
    dropFilesList(n);
    facts.innerHTML = factsHtml(n, takeSections());
    article.insertAdjacentHTML('beforeend', filesHtml(n));
    blocks = Array.from(article.querySelectorAll(':scope > h2, :scope > h3, :scope > p, :scope > blockquote, :scope > table, :scope > pre, :scope > ul > li, :scope > ol > li'));
    if (blocks[0]) { blocks[0].insertAdjacentHTML('afterend', `<p class="what-top">${kindLine(n)}</p>`);
      const first = blocks[0].firstChild, lead = n.id + ' · ';
      if (first && first.nodeType === 3 && first.data.startsWith(lead)) { first.data = first.data.slice(lead.length);
        blocks[0].insertAdjacentHTML('afterbegin', `<span class="sid ${kc(n)}" title="${esc(kindTip(n))}">${esc(n.id)}</span> `); } }
    blocks.forEach((b, i) => { b.classList.add('blk'); b.dataset.b = i; b.tabIndex = -1; });
    if (fresh) { at = -1; scroller.scrollTop = 0; }
    placeNotes();
    status();
    if (fresh) article.focus({preventScroll: true});
  }
  function close() {
    if (reader.hidden) return;
    reader.hidden = true; reading = null; composing = null; hideSelectionButton(); closeToc(false);
    if (pushed) { pushed = false; history.back(); } else history.replaceState(null, '', location.pathname);
    status(); backToView();
  }
  function rateBar(n) {
    const stance = mine(n), p = people(n);
    const levels = [1, 2, 3, 4, 5].map(level => `<button type="button" data-level="${level}" class="${stance && stance.kind === 'support' && stance.level === level ? 'on' : ''}" title="${esc(LEVELS[level])} (key ${level})" aria-label="${level}: ${esc(LEVELS[level])}">${level}${level === 1 ? '<span class="long"> maybe</span>' : level === 5 ? '<span class="long"> certain</span>' : ''}</button>`).join('');
    const others = p.stances.filter(s => s.person !== CONF.me).map(s => s.kind === 'reject' ? esc(s.person) + ' rejects' : esc(s.person) + ' ' + s.level).join(', ');
    box('k3-rate').innerHTML = `<span class="q">${stance ? (stance.kind === 'reject' ? 'You reject this.' : `You: ${stance.level} (${esc(LEVELS[stance.level])}).`) : 'How sure are you?'}</span>${levels}<span class="sep"></span>`
      + `<button type="button" class="reject ${stance && stance.kind === 'reject' ? 'on' : ''}" data-act="reject" title="key r">Reject<span class="long">…</span></button>`
      + `<button type="button" data-act="node" title="key c on the title">Note<span class="long"> on the node…</span></button>`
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
  /* a note and the replies to it are one thread: the first note (or a reject) with the answers under it */
  function cards() {
    const n = byId[reading], list = [], all = notesOf(n), byNote = Object.fromEntries(all.map(c => [c.id, c]));
    const rejects = people(n).stances.filter(s => s.kind === 'reject'), rejectIds = new Set(rejects.map(s => s.id).filter(Boolean));
    const rootOf = c => { let here = c;
      for (let i = 0; i < 50 && here.reply_to; i++) { if (rejectIds.has(here.reply_to)) return here.reply_to; const parent = byNote[here.reply_to]; if (!parent) return here.id; here = parent; }
      return here.id; };
    const replies = {};
    all.forEach(c => { const root = rootOf(c); if (root !== c.id) (replies[root] = replies[root] || []).push(c); });
    const thread = root => (replies[root] || []).map(c => `<div class="reply"><div><span class="who">${esc(c.person)}</span><span class="when">${when(c.time)}</span></div>`
      + `<p>${esc(c.text)}</p><div class="state">${c.handled ? 'Taken up: ' + esc(c.handled) : 'Waiting for Claude.'}</div></div>`).join('');
    const answer = root => root ? `<div class="acts"><button type="button" class="linkish" data-reply="${root}" title="Reply (Shift+c)">Reply</button></div>` : '';
    rejects.forEach(s => list.push({kind: 'reject', block: 0, thread: s.id || null, html:
      `<div><span class="who">${esc(s.person)}</span> rejects this<span class="when">${when(s.time)}</span></div><p>${esc(s.text || '')}</p>`
      + `<div class="state">${s.answered ? 'Claude answered: ' + esc(s.answered) : 'Waiting for Claude.'}</div>` + thread(s.id) + answer(s.id)}));
    all.filter(c => rootOf(c) === c.id).forEach(c => { const block = blockOf(c.anchor);
      const quote = c.anchor && (block < 0 || !wholePassage(blocks[block], c.anchor)) ? `<div class="quote">“${esc(cut(c.anchor, 160))}”</div>` : '';
      list.push({kind: c.anchor ? 'note' : 'node', block, anchor: c.anchor, id: c.id, thread: c.id, person: c.person, html:
        `<div><span class="who">${esc(c.person)}</span>${c.anchor ? '' : ' on the whole node'}<span class="when">${when(c.time)}</span></div>${quote}<p>${esc(c.text)}</p>`
        + `<div class="state">${c.handled ? 'Taken up: ' + esc(c.handled) : 'Waiting for Claude.'}</div>` + thread(c.id) + answer(c.id)}); });
    return list;
  }
  function reply(root) {
    const card = cards().find(c => c.thread === root); if (!card) return;
    compose('comment', card.block, card.anchor || '', root);
  }
  function replyHere() {
    const here = at > 0 ? at : 0, threads = cards().filter(c => c.thread && c.block === here);
    if (!threads.length) { toast('No note on this passage to reply to; c leaves a new one.'); return; }
    reply(threads[threads.length - 1].thread);
  }
  function placeNotes() {
    notes.innerHTML = ''; article.querySelectorAll('.card, .addnote, .orphans').forEach(e => e.remove());
    blocks.forEach(b => b.classList.remove('noted', 'hot'));
    article.querySelectorAll('mark').forEach(m => m.replaceWith(...m.childNodes));
    const list = cards();
    list.forEach(card => { if (card.block > 0 && card.anchor) markQuote(blocks[card.block], card.anchor); if (card.block > 0) blocks[card.block].classList.add('noted'); });
    if (composing && !(composing.replyTo && list.some(card => card.thread === composing.replyTo))) list.push({kind: 'compose', block: composing.block, compose: true});
    const ordered = list.map((card, i) => ({...card, order: i})).sort((a, b) => (a.block < 0 ? 1e6 : a.block) - (b.block < 0 ? 1e6 : b.block) || a.order - b.order);
    const inline = narrow();
    let floor = 0, orphansShown = false;
    ordered.forEach(card => {
      const element = document.createElement('div');
      element.className = 'card ' + card.kind + (card.compose ? ' compose' : '');
      if (card.compose) element.innerHTML = composerHtml(); else element.innerHTML = card.html;
      const answering = composing && composing.replyTo && card.thread === composing.replyTo;
      if (answering) { element.classList.add('compose'); element.insertAdjacentHTML('beforeend', composerHtml()); }
      if (!card.compose) { element.tabIndex = -1;
        element.onmouseenter = () => card.block >= 0 && blocks[card.block].classList.add('hot');
        element.onmouseleave = () => card.block >= 0 && blocks[card.block].classList.remove('hot');
        element.onclick = ev => { if (ev.target.closest('button, textarea, a')) return; if (card.block >= 0) focusBlock(card.block); };
        element.querySelectorAll('button[data-reply]').forEach(b => b.onclick = () => reply(Number(b.dataset.reply))); }
      if (inline) {
        if (card.block < 0) { if (!orphansShown) { const head = document.createElement('p'); head.className = 'orphans'; head.textContent = 'On an earlier wording'; article.append(head); orphansShown = true; } article.append(element); }
        else blocks[card.block].after(element);
      } else {
        notes.append(element);
        if (card.block < 0 && !orphansShown) { const head = document.createElement('p'); head.className = 'orphans'; head.textContent = 'On an earlier wording'; head.style.position = 'absolute'; head.style.top = floor + 'px'; notes.append(head); floor += 28; orphansShown = true; }
        const wanted = card.block >= 0 ? Math.round(blocks[card.block].getBoundingClientRect().top - notes.getBoundingClientRect().top) : floor;
        const y = Math.max(wanted, floor); element.style.top = y + 'px'; floor = y + element.offsetHeight + 8;
      }
      if (card.compose || answering) wireComposer(element);
    });
    notes.style.height = floor + 'px';
    if (at >= 0) focusBlock(at, {quiet: true});
    buildToc();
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
  function compose(kind, block, anchor, replyTo = null) {
    if (!reading) return;
    hideSelectionButton();
    const same = composing && composing.kind === kind && composing.block === block && composing.replyTo === replyTo;
    composing = {node: reading, kind, block, anchor, replyTo, text: same ? composing.text : ''};
    placeNotes();
  }
  function composerHtml() {
    const c = composing;
    const what = c.replyTo ? 'Your reply, for the people here and for Claude to read with the note:'
               : c.kind === 'reject' ? 'Why do you reject this node? Claude takes it up; the node is flagged until you change your rating.'
               : c.anchor ? 'A note on this passage, for Claude to take up:' : 'A note on the whole node, for Claude to take up:';
    const quote = !c.replyTo && c.anchor && blocks[c.block] && !wholePassage(blocks[c.block], c.anchor) ? `<div class="quote">“${esc(cut(c.anchor, 160))}”</div>` : '';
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
    const answer = await react(c.kind, {text: c.text, anchor: c.kind === 'comment' ? c.anchor : '', replyTo: c.replyTo});
    if (answer && answer.ok) { composing = null; placeNotes(); }
    else if (answer) { const out = box('k3-sent'); if (out) { out.textContent = answer.text; out.style.color = '#9b1c1c'; } }
  }
  async function react(kind, {level = null, text = '', anchor = '', replyTo = null} = {}) {
    const id = reading || selected; if (!id) { toast('Select a node first.'); return null; }
    let answer;
    try {
      const reply = await fetch('/kea3/react', {method: 'POST', headers: {'content-type': 'application/json'},
        body: JSON.stringify({token: CONF.token, node: id, kind, level, text, anchor, reply_to: replyTo || null})});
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
      notesOf(n).push({id: answer.id, person: CONF.me, text: text.trim(), anchor: norm(anchor), time: new Date().toISOString(), handled: '', reply_to: replyTo || null});
    }
    if (answer.ok) { cy.$id(id).data({label: label(n), rejected: people(n).rejects ? 1 : 0}); if (reading === id) { rateBar(n); if (kind !== 'comment') placeNotes(); }
                     renderStory(!reading && view === 'story'); }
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

  /* ---------------------------------------------------------------- the contents of the node */
  const toc = box('k3-toc'), tocButton = box('k3-toc-button');
  let tocItems = [];
  const tocWide = () => window.matchMedia('(min-width: 1400px)').matches;
  function buildToc() {
    const kindWords = new Set(Object.keys(KINDS)), items = [{label: 'Top', el: blocks[0], block: 0}];
    blocks.forEach((b, i) => {
      if (!i) return;
      if (/^H[234]$/.test(b.tagName)) { items.push({label: cut(norm(b.textContent), 48), el: b, block: i, sub: b.tagName !== 'H2'}); return; }
      const head = b.tagName === 'P' ? headOf(b) : '';
      if (head && head.length <= 50 && !/\.$/.test(head) && !kindWords.has(head.toLowerCase())) items.push({label: head.replace(/:$/, ''), el: b, block: i});
    });
    const files = article.querySelector('.files'); if (files) items.push({label: 'Files', el: files});
    const side = [];
    facts.querySelectorAll('h3').forEach(h => { const count = h.querySelector('.count');
      side.push({label: h.childNodes[0].textContent + (count ? ' · ' + count.textContent : ''), el: h, side: true}); });
    const threads = reading ? cards().length : 0, firstCard = (narrow() ? article : notes).querySelector('.card:not(.compose)') || (narrow() ? article : notes).querySelector('.card');
    if (threads && firstCard) side.push({label: 'Notes · ' + threads, el: firstCard, notes: true});
    tocItems = items.concat(side);
    toc.innerHTML = '<p class="toch">Contents</p><ol>' + items.map((item, k) => `<li><button type="button" data-i="${k}"${item.sub ? ' class="sub"' : ''}>${esc(item.label)}</button></li>`).join('')
      + (side.length ? '<li class="sep" aria-hidden="true"></li>' + side.map((item, k) => `<li><button type="button" data-i="${items.length + k}">${esc(item.label)}</button></li>`).join('') : '') + '</ol>';
    spy();
  }
  function spy() {
    if (!reading || !tocItems.length) return;
    const line = scroller.getBoundingClientRect().top + 100; let on = 0;
    tocItems.forEach((item, k) => { if (!item.side && !item.notes && item.el.isConnected && item.el.getBoundingClientRect().top <= line) on = k; });
    toc.querySelectorAll('button[data-i]').forEach(b => b.classList.toggle('on', Number(b.dataset.i) === on));
  }
  scroller.addEventListener('scroll', spy, {passive: true});
  function openToc() {
    if (!reading) return;
    if (!tocWide()) { const rect = tocButton.getBoundingClientRect(); toc.style.top = Math.round(rect.bottom + 6) + 'px';
                      toc.classList.add('open'); tocButton.setAttribute('aria-expanded', 'true'); }
    (toc.querySelector('button.on') || toc.querySelector('button[data-i]') || toc).focus({preventScroll: true});
  }
  function closeToc(back) {
    const was = toc.classList.contains('open');
    toc.classList.remove('open'); tocButton.setAttribute('aria-expanded', 'false');
    if (back && (was || toc.contains(document.activeElement))) { if (at >= 0) blocks[at].focus({preventScroll: true}); else article.focus({preventScroll: true}); }
  }
  function jumpTo(k) {
    const item = tocItems[k]; if (!item || !item.el.isConnected) return;
    closeToc(false);
    item.el.scrollIntoView({block: 'start', behavior: 'smooth'});
    if (item.block !== undefined) { focusBlock(item.block, {quiet: true}); blocks[item.block].focus({preventScroll: true}); }
    else if (item.side) { const link = Array.from(facts.querySelectorAll('a.lk, summary')).find(a => item.el.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING);
                          (link || facts).focus({preventScroll: true}); }
    else if (item.notes) item.el.focus({preventScroll: true});
    else article.focus({preventScroll: true});
  }
  toc.addEventListener('click', ev => { const b = ev.target.closest('button[data-i]'); if (b) jumpTo(Number(b.dataset.i)); });
  toc.addEventListener('keydown', ev => {
    const list = Array.from(toc.querySelectorAll('button[data-i]')), here = list.indexOf(document.activeElement);
    const move = to => { const target = list[Math.max(0, Math.min(list.length - 1, to))]; if (target) target.focus(); };
    const keysHere = {ArrowDown: () => move(here + 1), j: () => move(here + 1), ArrowUp: () => move(here - 1), k: () => move(here - 1),
                      Home: () => move(0), End: () => move(list.length - 1), Escape: () => closeToc(true), t: () => closeToc(true)};
    if (keysHere[ev.key] && !ev.ctrlKey && !ev.metaKey && !ev.altKey) { ev.preventDefault(); ev.stopPropagation(); keysHere[ev.key](); }
  });
  tocButton.onclick = () => toc.classList.contains('open') ? closeToc(true) : openToc();
  document.addEventListener('click', ev => { if (toc.classList.contains('open') && !toc.contains(ev.target) && !tocButton.contains(ev.target)) closeToc(false); });
  box('k3-back').onclick = close;

  /* ================================================================ the story: the work as a list */
  /* Questions, hypotheses, and under each hypothesis the tests, probes and surveys that test it, under each of those
     its results, and caveats under what they qualify. "Most relied on" lists what most else rests on, to grade first. */
  const story = box('k3-story'), tree = box('k3-tree');
  const natural = (a, b) => String(a).localeCompare(String(b), undefined, {numeric: true});
  const ACTIONS = {test: 0, probe: 1, survey: 2};
  const isAction = kind => Object.prototype.hasOwnProperty.call(ACTIONS, kind);
  const byAction = (a, b) => ACTIONS[byId[a].kind] - ACTIONS[byId[b].kind] || natural(a, b);
  const into = {}, outOf = {};
  DATA.edges.forEach(e => { (into[e.target + ' ' + e.pred] = into[e.target + ' ' + e.pred] || []).push(e.source);
                            (outOf[e.source + ' ' + e.pred] = outOf[e.source + ' ' + e.pred] || []).push(e.target); });
  const sources = (id, pred) => (into[id + ' ' + pred] || []).filter(x => byId[x]);
  const targets = (id, pred) => (outOf[id + ' ' + pred] || []).filter(x => byId[x]);
  const plural = (count, word, many) => count + ' ' + (count === 1 ? word : many || word + 's');
  const childCache = {};
  function childrenOf(id) {
    if (childCache[id]) return childCache[id];
    const n = byId[id]; let list = [];
    if (n.kind === 'question') list = sources(id, 'addresses').filter(x => byId[x].kind === 'hypothesis').sort(natural);
    else if (n.kind === 'hypothesis') {
      const testing = sources(id, 'tests').filter(x => isAction(byId[x].kind)).sort(byAction);
      const actions = testing.concat(sources(id, 'about').filter(x => isAction(byId[x].kind) && !testing.includes(x)).sort(byAction));
      const answered = new Set(actions.flatMap(a => sources(a, 'answers')));
      list = actions.concat([...sources(id, 'supports'), ...sources(id, 'refutes')].filter(r => !answered.has(r)).sort(natural));
    } else if (isAction(n.kind)) list = sources(id, 'answers').sort(natural);
    list = list.concat(sources(id, 'qualifies').filter(x => byId[x].kind === 'caveat').sort(natural));
    return childCache[id] = [...new Set(list)].filter(x => x !== id);
  }
  /* a result decides a hypothesis (or premise) when without it the standing would change */
  const decides = {};                               // result id -> [{id, without}]: the standing it alone holds up
  const standingOf = (pro, con) => pro && con ? 'contested' : con ? 'refuted' : pro ? 'supported' : 'untested';
  DATA.nodes.filter(n => n.kind === 'hypothesis' || n.kind === 'premise').forEach(h => {
    const pro = sources(h.id, 'supports'), con = sources(h.id, 'refutes'), now = standingOf(pro.length, con.length);
    const note = (r, without) => { if (without !== now) (decides[r] = decides[r] || []).push({id: h.id, without}); };
    pro.forEach(r => note(r, standingOf(pro.length - 1, con.length)));
    con.forEach(r => note(r, standingOf(pro.length, con.length - 1)));
  });
  const withoutIt = r => 'without it, ' + decides[r].map(d => d.id + ' would be ' + d.without).join('; ');
  const reasoning = DATA.nodes.filter(n => !n.entity && n.kind !== 'objection');
  /* most relied on: what most was built on; a result that alone holds up a standing ranks with what it holds up */
  const builtOn = n => n.relied_on_by || 0;
  const rank = n => Math.max(builtOn(n), ...(decides[n.id] || []).map(d => builtOn(byId[d.id])));
  const relied = reasoning.filter(n => n.kind !== 'question' && rank(n) > 0)
    .sort((a, b) => rank(b) - rank(a) || (a.kind === 'result') - (b.kind === 'result') || natural(a.id, b.id));
  const MOST = 5;
  let sectionList = null;
  function sections() {
    if (sectionList) return sectionList;
    const placed = new Set(), walk = id => { if (placed.has(id)) return; placed.add(id); childrenOf(id).forEach(walk); };
    const questions = reasoning.filter(n => n.kind === 'question').map(n => n.id).sort(natural); questions.forEach(walk);
    const hypotheses = reasoning.filter(n => n.kind === 'hypothesis' && !placed.has(n.id)).map(n => n.id).sort(natural); hypotheses.forEach(walk);
    const loose = reasoning.filter(n => isAction(n.kind) && !placed.has(n.id)).map(n => n.id).sort(byAction); loose.forEach(walk);
    reasoning.filter(n => n.kind === 'result' && !placed.has(n.id)).map(n => n.id).sort(natural).forEach(id => { loose.push(id); walk(id); });
    const GROUND = {premise: 0, decision: 1, term: 2};
    const rest = [];
    reasoning.filter(n => !placed.has(n.id)).map(n => n.id)
      .sort((a, b) => (GROUND[byId[a].kind] ?? 9) - (GROUND[byId[b].kind] ?? 9) || natural(byId[a].kind, byId[b].kind) || natural(a, b))
      .forEach(id => { if (!placed.has(id)) { rest.push(id); walk(id); } });
    const entities = DATA.nodes.filter(n => n.entity).map(n => n.id).sort(natural);
    return sectionList = [
      relied.length && {key: 'most', title: 'Most relied on', leaf: true, roots: relied.map(n => n.id),
                        note: 'What most of the work was built on (tests and probes designed against it, what uses it), and results a standing hangs on. If one of these changes, what was built on it needs another look. Grade these first.',
                        keys: 'Select a line and press 1 to 5, or open it.'},
      questions.length && {key: 'q', title: 'Questions', roots: questions},
      hypotheses.length && {key: 'h', title: questions.length ? 'Other hypotheses' : 'Hypotheses', roots: hypotheses},
      loose.length && {key: 'a', title: 'Not tied to a hypothesis', roots: loose},
      (rest.length || entities.length) && {key: 'g', title: 'What the work stands on', roots: rest.concat(entities)},
    ].filter(Boolean);
  }
  let expanded = new Set(['most', 'q', 'h', 'a']);
  try { const saved = JSON.parse(localStorage.getItem('k3-open') || 'null'); if (Array.isArray(saved)) expanded = new Set(saved); } catch (error) {}
  const saveOpen = () => { try { localStorage.setItem('k3-open', JSON.stringify([...expanded])); } catch (error) {} };
  let rows = [], cursor = null, query = '';
  const matches = (id, q) => { const d = byId[id]; return (d.id + ' ' + d.title + ' ' + d.kind + ' ' + (d.label || '') + ' ' + (d.tags || []).join(' ')).toLowerCase().includes(q); };
  function flatten() {
    const out = [], q = query.toLowerCase().trim();
    const visit = (id, depth, key, path, leaf) => {
      const kids = leaf || path.includes(id) ? [] : childrenOf(id);
      const isOpen = kids.length > 0 && (q ? true : expanded.has(key));
      let below = [];
      if (isOpen) kids.forEach(kid => { below = below.concat(visit(kid, depth + 1, key + '/' + kid, path.concat(id), false)); });
      if (q && !matches(id, q) && !below.length) return [];
      return [{id, depth, key, kids: kids.length, open: isOpen && below.length > 0}, ...below];
    };
    sections().forEach(section => {
      const isOpen = q ? true : expanded.has(section.key);
      const roots = section.key === 'most' && !expanded.has('most+') && !q ? section.roots.slice(0, MOST) : section.roots;
      let inner = [];
      if (isOpen) roots.forEach(root => { inner = inner.concat(visit(root, 1, section.key + ':' + root, [], section.leaf)); });
      if (q && !inner.length) return;
      out.push({section, depth: 0, key: section.key, kids: section.roots.length, open: isOpen});
      out.push(...inner);
      if (section.key === 'most' && isOpen && !q && section.roots.length > MOST)
        out.push({more: true, key: 'most+', depth: 1, count: section.roots.length - MOST, showing: expanded.has('most+')});
    });
    return out;
  }
  function labelMix(results) {
    const counts = {}; results.forEach(r => { const l = byId[r].label || 'exploratory'; counts[l] = (counts[l] || 0) + 1; });
    const names = Object.keys(counts);
    if (names.length === 1) return results.length === 1 ? names[0] : 'all ' + names[0];
    return ['a priori', 'post hoc', 'exploratory'].filter(l => counts[l]).map(l => counts[l] + ' ' + l).join(', ');
  }
  const ref = id => `<span class="ref">${esc(id)}</span>`;
  const STANDING_WORDS = {supported: '✓ supported', refuted: '✗ refuted', contested: '≠ contested', untested: 'untested'};
  function chip(n) {
    if (n.kind === 'hypothesis' || n.kind === 'premise') { const state = n.standing || 'untested';
      return `<span class="chip c-${esc(state)}" title="${esc(n.kind)}: ${esc(state)}">${n.kind === 'premise' ? 'premise · ' : ''}${STANDING_WORDS[state] || esc(state)}</span>`; }
    if (isAction(n.kind)) return `<span class="chip c-${n.kind}">${n.kind}</span>`;
    if (n.kind === 'result') { const l = n.label || 'exploratory';
      return `<span class="chip c-${esc(l.replace(/\s+/g, ''))}" title="result: ${esc(l)}">${esc(l)}</span>`; }
    return `<span class="chip">${esc(n.kind)}</span>`;
  }
  function meta(n, row) {
    const bits = [];
    if (n.kind === 'question') bits.push(plural(childrenOf(n.id).filter(x => byId[x].kind === 'hypothesis').length, 'hypothesis', 'hypotheses'));
    if (n.kind === 'hypothesis') {
      const actions = childrenOf(n.id).filter(x => isAction(byId[x].kind));
      ['test', 'probe', 'survey'].forEach(kind => { const c = actions.filter(x => byId[x].kind === kind).length; if (c) bits.push(plural(c, kind)); });
      const results = [...new Set([...actions.flatMap(a => sources(a, 'answers')), ...sources(n.id, 'supports'), ...sources(n.id, 'refutes')])];
      if (results.length) bits.push(plural(results.length, 'result') + ' (' + labelMix(results) + ')');
      if (!actions.length && !results.length) bits.push('<span class="warn">nothing tests it yet</span>');
    }
    if (isAction(n.kind)) {
      const plan = n.criteria;
      const planTip = plan ? ` title="${esc([plan.missing && plan.missing.length ? 'still open: ' + plan.missing.join(', ') : '', plan.why || ''].filter(Boolean).join('. '))}"` : '';
      if (plan && n.kind === 'test') bits.push(plan.have === plan.need ? `<span${planTip}>plan complete: a run now counts as <b>${esc(plan.would_be)}</b>${plan.would_be === 'post hoc' && plan.why ? ' (' + esc(cut(plan.why, 70)) + ')' : ''}</span>`
                                                                     : `<span class="warn"${planTip}>plan ${plan.have} of ${plan.need}</span>: a run now is exploratory`);
      if (plan && n.kind === 'probe') bits.push(plan.have === plan.need ? 'plan complete: can be promoted to a test' : `<span${planTip}>plan ${plan.have} of ${plan.need}</span>`);
      const results = sources(n.id, 'answers'); bits.push(results.length ? plural(results.length, 'result') : 'no result yet');
      const here = row ? row.key.split(/[:/]/) : [];
      const also = targets(n.id, 'tests').filter(h => !here.includes(h));
      if (also.length) bits.push((row && row.depth > 1 ? 'also tests ' : 'tests ') + also.map(ref).join(', '));
      const about = targets(n.id, 'about').filter(h => byId[h].kind === 'hypothesis' && !here.includes(h) && !also.includes(h));
      if (here.length > 1 && !targets(n.id, 'tests').includes(here[here.length - 2])) bits.push('about ' + ref(here[here.length - 2]) + ', does not test it');
      else if (about.length) bits.push('about ' + about.map(ref).join(', '));
    }
    if (n.kind === 'result') {
      const from = targets(n.id, 'answers'), here = row ? row.key.split(/[:/]/) : [];
      if (from.length && !from.every(a => here.includes(a))) bits.push('from ' + from.map(ref).join(', '));
      targets(n.id, 'supports').forEach(h => bits.push('supports ' + ref(h)));
      targets(n.id, 'refutes').forEach(h => bits.push('<span class="warn">refutes ' + ref(h) + '</span>'));
      if (decides[n.id]) bits.push('<b>' + esc(withoutIt(n.id)) + '</b>');
    }
    if (n.kind === 'caveat') { const on = targets(n.id, 'qualifies'); if (on.length) bits.push('qualifies ' + on.map(ref).join(', ')); }
    if (n.entity) bits.push(esc(n.kind));
    const x = objectionsOf(n);
    if (x.open) bits.push(`<span class="${x.major ? 'warn' : ''}">⚑ ${plural(x.open, 'open objection')}${x.major ? ', ' + x.major + ' major' : ''}</span>`);
    const serious = seriousFlags(n);
    if (serious.length) bits.push(`<span class="warn">● ${esc(cut(serious[0], 90))}${serious.length > 1 ? ' (and ' + (serious.length - 1) + ' more)' : ''}</span>`);
    const waiting = notesOf(n).filter(c => !c.handled).length;
    if (waiting) bits.push('✎ ' + plural(waiting, 'note') + ' waiting');
    return bits.map(b => `<span>${b}</span>`).join('');
  }
  function side(n, row) {
    const p = people(n), me = mine(n), parts = [];
    if (n.relied_on_by && (row.key.startsWith('most:') || !['hypothesis', 'question'].includes(n.kind)))
      parts.push(`<span class="rely" title="${n.relied_on_by} nodes were built on it, directly or through others: tests and probes designed against it, what assumes or uses it, and what those carry. If it changes, they need another look."><b>${n.relied_on_by}</b> built on it</span>`);
    if (p.rejects) parts.push(`<span class="g-rej" title="rejected by ${esc(p.stances.filter(s => s.kind === 'reject').map(s => s.person).join(', '))}">⊘ ${plural(p.rejects, 'reject')}</span>`);
    if (p.supporters) parts.push(`<span class="g-on" title="mean support of ${plural(p.supporters, 'person', 'people')}, from 1 (maybe) to 5 (certain)">◆ ${p.mean_level}${p.supporters > 1 ? ' (' + p.supporters + ')' : ''}</span>`);
    else if (!p.rejects && !n.entity && row.key.startsWith('most:')) parts.push('<span class="g-none">not graded</span>');
    if (me) parts.push(`<span class="g-me">you: ${me.kind === 'reject' ? 'reject' : me.level}</span>`);
    return parts.join('');
  }
  function rowHtml(row) {
    if (row.section) {
      const count = row.section.key === 'most' ? '' : `<span class="count">${row.kids}</span>`;
      return `<div class="srow sec" role="treeitem" aria-level="1" aria-expanded="${row.open}" tabindex="-1" data-key="${esc(row.key)}">`
        + `<span class="tw" aria-hidden="true">▸</span><span>${esc(row.section.title)}${count}</span>`
        + (row.open && row.section.note ? `<span class="secnote">${esc(row.section.note)}${row.section.keys ? ' <span class="long">' + esc(row.section.keys) + '</span>' : ''}</span>` : '') + '</div>';
    }
    if (row.more) return `<div class="srow more" role="treeitem" aria-level="2" tabindex="-1" data-key="most+" style="--d:1"><span class="tw"></span>`
      + `<span>${row.showing ? 'Show the first ' + MOST + ' only' : 'Show ' + row.count + ' more'}</span></div>`;
    const n = byId[row.id];
    return `<div class="srow" role="treeitem" aria-level="${row.depth + 1}"${row.kids ? ` aria-expanded="${row.open}"` : ''} tabindex="-1" `
      + `data-key="${esc(row.key)}" data-id="${esc(row.id)}" style="--d:${row.depth}">`
      + `<span class="tw" aria-hidden="true">${row.kids ? '▸' : ''}</span>`
      + `<span class="sline"><span class="sid ${kc(n)}" title="${esc(kindTip(n))}">${esc(n.id)}</span>${chip(n)}<span class="stitle">${esc(n.title)}</span></span>`
      + `<span class="sside">${side(n, row)}</span><span class="smeta">${row.key.startsWith('most:') ? (decides[n.id] ? '<span><b>' + esc(withoutIt(n.id)) + '</b></span>' : '') : meta(n, row)}</span></div>`;
  }
  const rowElement = key => tree.querySelector(`.srow[data-key="${CSS.escape(key)}"]`);
  function renderStory(focus) {
    rows = flatten();
    tree.innerHTML = rows.map(rowHtml).join('') || `<p class="empty" style="padding:12px">${query ? 'Nothing matches “' + esc(query) + '”.' : 'Nothing in the graph yet.'}</p>`;
    if (!rows.some(row => row.key === cursor)) cursor = (rows.find(row => row.id && row.id === selected) || rows.find(row => row.id) || rows[0] || {}).key || null;
    markCursor(focus);
  }
  function markCursor(focus) {
    tree.querySelectorAll('.srow.at').forEach(e => { e.classList.remove('at'); e.tabIndex = -1; });
    const element = cursor && rowElement(cursor); if (!element) return;
    element.classList.add('at'); element.tabIndex = 0;
    const row = rows.find(r => r.key === cursor);
    selected = row && row.id ? row.id : null;
    status();
    if (focus) { element.focus({preventScroll: true}); element.scrollIntoView({block: 'nearest'}); }
  }
  function toggle(row, want) {
    const key = row.more ? 'most+' : row.key, next = want === undefined ? !expanded.has(key) : want;
    if (next) expanded.add(key); else expanded.delete(key);
    saveOpen(); renderStory(true);
  }
  function everyKey() {
    const keys = [], visit = (id, key, path) => { const kids = path.includes(id) ? [] : childrenOf(id);
      if (kids.length) { keys.push(key); kids.forEach(kid => visit(kid, key + '/' + kid, path.concat(id))); } };
    sections().forEach(section => { if (section.leaf || section.key === 'g') return; keys.push(section.key);
      section.roots.forEach(root => visit(root, section.key + ':' + root, [])); });
    return keys;
  }
  function toggleAll() {
    const deep = [...expanded].some(key => key.includes(':'));
    if (deep) expanded = new Set([...expanded].filter(key => !key.includes(':')));
    else everyKey().forEach(key => expanded.add(key));
    saveOpen(); renderStory(true); toast(deep ? 'Every line closed.' : 'Every line open.');
  }
  /* where a node sits in the story: its first place under a question, hypothesis or probe (not the "most relied on" list) */
  function placeOf(id) {
    let found = null;
    const visit = (nid, key, path, chain) => { if (found) return;
      if (nid === id) { found = chain.concat(key); return; }
      if (path.includes(nid)) return;
      childrenOf(nid).forEach(kid => visit(kid, key + '/' + kid, path.concat(nid), chain.concat(key))); };
    sections().forEach(section => { if (found || section.key === 'most') return;
      section.roots.forEach(root => visit(root, section.key + ':' + root, [], [section.key])); });
    return found;
  }
  function reveal(id, options = {}) {
    const here = rows.find(row => row.key === cursor);
    if (here && here.id === id) return true;
    const shown = rows.find(row => row.id === id && !row.key.startsWith('most:'));
    if (shown) { cursor = shown.key; markCursor(!options.quiet); return true; }
    const chain = placeOf(id); if (!chain) return false;
    chain.slice(0, -1).forEach(key => expanded.add(key)); saveOpen();
    cursor = chain[chain.length - 1];
    if (query) { query = ''; filter.value = ''; }
    renderStory(!options.quiet);
    return true;
  }
  /* the branch a node is read from: the highlighted line when it holds the node (not in "most relied on"), else its first place */
  let readKey = null;
  function keyFor(id) {
    if (readKey && readKey.split(/[:/]/).pop() === id) return readKey;
    const here = rows.find(row => row.key === cursor);
    if (here && here.id === id && !here.key.startsWith('most:')) return here.key;
    return (placeOf(id) || []).slice(-1)[0] || '';
  }
  /* the trail in the reading view: H1 › E8 › R14 */
  function trailOf(id) {
    const key = keyFor(id);
    const path = key.includes(':') ? key.split(':')[1].split('/') : [id];
    return path[path.length - 1] === id ? path : [id];
  }
  function trailHtml(id) {
    const n = byId[id], path = trailOf(id);
    const steps = path.slice(0, -1).map(step => `<button type="button" data-go="${esc(step)}" title="${esc(byId[step].title)} (u goes up)">${esc(step)}</button><span>›</span>`).join('');
    const tag = n.kind === 'hypothesis' || n.kind === 'premise' || n.kind === 'result' || isAction(n.kind);
    return `<span class="trail">${steps}<span class="here sid ${kc(n)}" title="${esc(kindTip(n))}">${esc(n.id)}</span>${tag ? chip(n) : ''}<span title="${esc(kindTip(n))}">${esc(n.kind)}</span></span>`;
  }
  function up(to) {
    const key = keyFor(reading || selected), path = trailOf(reading || selected), target = to || path[path.length - 2];
    if (!target) { bump(article); return; }
    const cutAt = key.lastIndexOf('/' + target + '/') >= 0 ? key.lastIndexOf('/' + target + '/') + target.length + 1
                : key.lastIndexOf(':' + target + '/') >= 0 ? key.lastIndexOf(':' + target + '/') + target.length + 1 : -1;
    readKey = cutAt > 0 ? key.slice(0, cutAt) : null;
    if (readKey) { readKey.split('/').slice(0, -1).reduce((acc, part, i) => { const next = i ? acc + '/' + part : part; expanded.add(next); return next; }, ''); saveOpen(); cursor = readKey; renderStory(false); }
    open(target);
  }
  tree.addEventListener('click', ev => {
    const element = ev.target.closest('.srow'); if (!element) return;
    const row = rows.find(r => r.key === element.dataset.key); if (!row) return;
    cursor = row.key; markCursor(false);
    if (row.section || row.more || (row.kids && ev.target.closest('.tw'))) toggle(row);
    else open(row.id, {push: true});
  });
  function storyKey(ev) {
    const index = rows.findIndex(row => row.key === cursor), row = rows[index];
    const go = to => { const target = rows[Math.max(0, Math.min(rows.length - 1, to))];
      if (target && target.key !== cursor) { cursor = target.key; markCursor(true); } else bump(story); };
    switch (ev.key) {
      case 'ArrowDown': case 'j': case 's': go(index + 1); return true;
      case 'ArrowUp': case 'k': case 'w': go(index - 1); return true;
      case 'Home': go(0); return true;
      case 'End': go(rows.length - 1); return true;
      case 'PageDown': go(index + 12); return true;
      case 'PageUp': go(index - 12); return true;
      case 'ArrowRight': case 'd':
        if (!row) return true;
        if (row.kids && !row.open && !row.more) toggle(row, true); else if (row.open) go(index + 1); else bump(story);
        return true;
      case 'ArrowLeft': case 'a':
        if (!row) return true;
        if (row.open && !query) toggle(row, false);
        else { const parent = rows.slice(0, index).reverse().find(r => r.depth < row.depth);
               if (parent) { cursor = parent.key; markCursor(true); } else bump(story); }
        return true;
      case 'Enter': case ' ':
        if (!row) return true;
        if (row.section || row.more) toggle(row); else open(row.id, {push: true});
        return true;
      case 'x': toggleAll(); return true;
      case 'Escape': if (query) { query = ''; filter.value = ''; renderStory(true); } return true;
    }
    return false;
  }

  /* ================================================================ two views: the story and the graph */
  let view = 'story', graphSized = false;
  try { if (localStorage.getItem('k3-view') === 'graph' && !narrow()) view = 'graph'; } catch (error) {}
  function setView(next, options = {}) {
    view = next; try { localStorage.setItem('k3-view', view); } catch (error) {}
    story.hidden = view !== 'story'; box('k3-stage').hidden = view !== 'graph';
    document.querySelectorAll('.tabs [data-view]').forEach(b => b.setAttribute('aria-selected', String(b.dataset.view === view)));
    filter.oninput();
    if (view === 'graph') {
      cy.resize(); if (!graphSized) { graphSized = true; readable(); }
      if (selected) select(selected, {center: true});
      if (!options.quiet) box('graph').focus({preventScroll: true});
    } else {
      if (!(selected && reveal(selected, {quiet: true}))) renderStory(false);
      if (!options.quiet) markCursor(true);
    }
    status();
  }
  function backToView() { if (view === 'story') { if (selected) reveal(selected, {quiet: true}); markCursor(true); } else box('graph').focus(); }
  document.querySelectorAll('.tabs [data-view]').forEach(b => b.onclick = () => setView(b.dataset.view));

  /* ================================================================ find, keys, status */
  const filter = box('k3-filter');
  filter.oninput = () => { const q = filter.value.toLowerCase().trim();
    cy.nodes().forEach(n => { const d = byId[n.id()]; n.toggleClass('faded', view === 'graph' && !!q && !matches(d.id, q)); });
    if (view === 'story' && query !== filter.value) { query = filter.value; renderStory(false); } };
  filter.onkeydown = ev => {
    if (ev.key === 'Enter' || ev.key === 'ArrowDown') { ev.preventDefault(); const q = filter.value.toLowerCase().trim();
      if (view === 'story') { const first = rows.find(row => row.id && (!q || matches(row.id, q)));
        if (first) { cursor = first.key; markCursor(true); } else toast('Nothing matches “' + filter.value + '”.'); return; }
      const hit = DATA.nodes.find(d => visibleNode(d.id) && (d.id.toLowerCase() === q || matches(d.id, q)));
      if (hit) { select(hit.id, {center: true}); box('graph').focus(); } else toast('Nothing matches “' + filter.value + '”.'); }
    else if (ev.key === 'Escape') { ev.preventDefault(); filter.value = ''; query = ''; filter.oninput(); if (view === 'story') renderStory(true); else box('graph').focus(); }
  };
  const keys = box('k3-keys');
  function toggleKeys(show) { keys.hidden = show === undefined ? !keys.hidden : !show; if (!keys.hidden) keys.querySelector('.box').focus(); else if (reading) article.focus(); else backToView(); }
  keys.onclick = ev => { if (ev.target === keys) toggleKeys(false); };
  const bar = box('k3-status');
  function status() {
    const n = selected && byId[selected];
    let text = n ? `${n.id} · ${n.title}` + (n.flags.length ? ' — needs a look: ' + n.flags.join('; ') : '')
                 : (view === 'story' ? 'Arrow keys move through the story; Enter reads a line; ? lists the keys.' : 'Click a node or press an arrow key; Enter reads it; ? lists the keys.');
    if (reading && at > 0) text = `${reading} · passage ${at} of ${blocks.length - 1}: c leaves a note on it`;
    bar.querySelector('.what').textContent = text;
    bar.querySelector('.keys').innerHTML = reading
      ? '<kbd>j</kbd><kbd>k</kbd> passages <kbd>c</kbd> note <kbd>C</kbd> reply <kbd>t</kbd> contents <kbd>i</kbd> links <kbd>1</kbd>…<kbd>5</kbd> grade <kbd>u</kbd> up <kbd>Esc</kbd> back <kbd>?</kbd> keys'
      : view === 'story'
      ? '<kbd>↑</kbd><kbd>↓</kbd> lines <kbd>→</kbd><kbd>←</kbd> open, close <kbd>Enter</kbd> read <kbd>1</kbd>…<kbd>5</kbd> grade <kbd>v</kbd> graph <kbd>?</kbd> keys'
      : '<kbd>←</kbd><kbd>→</kbd> links <kbd>↑</kbd><kbd>↓</kbd> lane <kbd>Enter</kbd> read <kbd>1</kbd>…<kbd>5</kbd> grade <kbd>v</kbd> story <kbd>?</kbd> keys';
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
    const onTab = ev.target instanceof Element && ev.target.closest('.tabs');
    if (onTab && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) { ev.preventDefault(); setView(ev.key === 'ArrowLeft' ? 'story' : 'graph', {quiet: true});
      document.querySelector(`.tabs [data-view="${view}"]`).focus(); return; }
    if (view === 'story' && !reading && storyKey(ev)) { ev.preventDefault(); return; }
    let target = null, handled = true, moving = false;
    const where = () => reading || selected;
    const inGraph = view === 'graph' && !reading;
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
      case 'f': if (inGraph) fit(); else handled = false; break;
      case 'z': if (inGraph && selected) cy.animate({fit: {eles: cy.$id(selected).closedNeighborhood(':visible'), padding: 60}, duration: 200}); else handled = false; break;
      case 'l': if (!reading) toggleAttention(); else handled = false; break;
      case 'o': if (inGraph) { box('k3-objections').checked = !box('k3-objections').checked; visibility(); } else handled = false; break;
      case 'e': if (inGraph) { box('k3-entities').checked = !box('k3-entities').checked; visibility(); } else handled = false; break;
      case 'v': if (reading) close(); setView(view === 'story' ? 'graph' : 'story'); break;
      case 'u': if (reading) up(); else handled = false; break;
      case '1': case '2': case '3': case '4': case '5': if (where()) react('support', {level: Number(ev.key)}); else toast('Select a node first.'); break;
      case 'r': if (reading) compose('reject', 0, ''); else if (selected) { open(selected, {push: true}); compose('reject', 0, ''); } else toast('Select a node first.'); break;
      case 'c': if (reading) noteHere(); else if (selected) { open(selected, {push: true}); compose('comment', 0, ''); } else toast('Select a node first.'); break;
      case 'C': if (reading) replyHere(); else handled = false; break;
      case 't': if (reading) openToc(); else handled = false; break;
      case 'i': if (reading) { const first = facts.querySelector('a.lk'); if (first) { first.focus(); first.scrollIntoView({block: 'nearest'}); } else toast('Nothing linked to this node yet.'); } else handled = false; break;
      case 'g': goPending = Date.now(); break;
      default: handled = false;
    }
    if (!handled) return;
    ev.preventDefault();
    if (target) { if (reading) open(target); else if (view === 'story') reveal(target); else select(target); }
    else if (moving) bump(reading ? article : view === 'story' ? story : null);
  });

  cy.on('tap', 'node', ev => open(ev.target.id(), {push: true}));
  cy.on('tap', ev => { if (ev.target === cy) clear(); });
  document.querySelectorAll('#k3-attn tr.row').forEach(r => {
    r.onclick = () => open(r.dataset.id, {push: true});
    r.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); open(r.dataset.id, {push: true}); } }; });
  window.addEventListener('popstate', () => {
    const id = decodeURIComponent(location.hash.slice(1));
    if (byId[id]) { pushed = !!(history.state && history.state.kea3); open(id); }
    else if (reading) { pushed = false; reader.hidden = true; reading = null; composing = null; hideSelectionButton(); status(); backToView(); }
  });
  visibility();
  const start = decodeURIComponent(location.hash.slice(1));
  setView(view, {quiet: !!byId[start]});
  if (byId[start]) open(start);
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
    conf = {"lanes": LANES, "colours": COLOURS, "edges": EDGE_COLOURS, "levels": LEVEL_WORDS, "token": token, "me": person,
            "kinds": {kind: {"letter": letter, "meaning": meaning} for kind, (letter, meaning) in KIND_INFO.items()}}
    counts = _story_counts(nodes)
    body = (
        "<div class='k3'>"
        f"<div class='k3bar'><h1 title='{len(reasoning)} nodes and {len(graph.get('edges') or [])} links, written for a "
        f"{_esc(graph.get('audience') or 'reader')}'>{_esc(name)}</h1>"
        "<div class='tabs' role='tablist' aria-label='View'>"
        "<button type='button' role='tab' data-view='story' aria-selected='true' title='The work as a list (v)'>Story</button>"
        "<button type='button' role='tab' data-view='graph' aria-selected='false' title='The work as a graph (v)'>Graph</button>"
        "</div><kbd class='hint'>v</kbd>"
        "<input type='search' id='k3-filter' placeholder='Find by id, word or tag  ( / )' aria-label='Find a node'>"
        "<span class='spacer'></span>"
        f"<button id='k3-attn-button' type='button' aria-expanded='false' aria-label='Needs a look: {len(attention)}'>"
        f"<span class='long'>Needs a look · </span><span class='short'>⚑ </span>{len(attention)} <kbd class='hint'>l</kbd></button>"
        f"<a class='button wide' href='/kea3/chats'>Conversations · {len(chats)}</a></div>"
        "<div class='storyview' id='k3-story' role='region' aria-label='The story'><div class='tree-wrap'>"
        f"<div class='tree'><p class='lede'>{counts}</p>"
        "<div id='k3-tree' role='tree' aria-label='The work: questions, hypotheses, their tests, probes and results'></div>"
        "</div></div></div>"
        "<div class='stage' id='k3-stage' hidden>"
        "<div id='graph' tabindex='0' role='application' aria-label='The graph: arrow keys move, Enter reads a node, "
        "question mark lists the keys'></div>"
        "<div class='tools'>"
        "<label><input type='checkbox' id='k3-objections'> objections <kbd class='hint'>o</kbd></label>"
        "<label><input type='checkbox' id='k3-entities' checked> data and entities <kbd class='hint'>e</kbd></label>"
        "<button id='k3-fit' type='button'>Fit <kbd class='hint'>f</kbd></button></div>"
        f"<div class='legend'>{legend}<span>Border: solid test, dashed probe, dotted survey; dark result a priori, orange "
        "post hoc; double red: may be wrong (rests on something refuted or rejected, contested, changed since its review)"
        "</span><span>✓ supported ✗ refuted ≠ contested ⊘ rejected ⚑ objections ◆ mean support ✎ notes waiting</span></div>"
        "</div>"
        "<div class='attn' id='k3-attn' hidden><h2>Needs a look <kbd>n</kbd> <kbd>p</kbd></h2>"
        + (f"<table class='att'><tbody>{rows}</tbody></table>" if rows else "<p class='empty'>Nothing needs a look.</p>")
        + "</div>"
        "<div class='read' id='k3-read' hidden role='region' aria-label='The node'>"
        "<div class='readbar'><button type='button' id='k3-back' title='Esc'>← Back</button>"
        "<button type='button' id='k3-toc-button' class='tocbtn' aria-expanded='false' aria-controls='k3-toc' "
        "title='The sections of this node (t)'>Contents <kbd class='hint'>t</kbd></button>"
        "<span class='where' id='k3-where'></span><div class='levels' id='k3-rate'></div></div>"
        "<div class='scroll' id='k3-scroll'><div class='page'><nav class='toc' id='k3-toc' aria-label='Contents of the node'></nav>"
        "<article class='md' id='k3-text' tabindex='-1'></article>"
        "<div class='side'><section class='facts' id='k3-facts' aria-label='What it is, its connections and objections'>"
        "</section><aside class='notes' id='k3-notes' aria-label='Notes'></aside></div></div></div>"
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


def _story_counts(nodes: list[dict]) -> str:
    """One line over the story: how many of each kind, and how the results were labelled."""
    def count(kind: str) -> int:
        return sum(1 for node in nodes if node.get("kind") == kind and not node.get("entity"))
    words = {"question": ("question", "questions"), "hypothesis": ("hypothesis", "hypotheses"), "test": ("test", "tests"),
             "probe": ("probe", "probes"), "survey": ("survey", "surveys"), "result": ("result", "results")}
    parts = [f"{count(kind)} {one if count(kind) == 1 else many}" for kind, (one, many) in words.items() if count(kind)]
    labels: dict[str, int] = {}
    for node in nodes:
        if node.get("kind") == "result":
            labels[node.get("label") or "exploratory"] = labels.get(node.get("label") or "exploratory", 0) + 1
    if labels:
        parts[-1] += " (" + ", ".join(f"{labels[name]} {name}" for name in ("a priori", "post hoc", "exploratory")
                                      if labels.get(name)) + ")"
    objections = sum(1 for node in nodes if node.get("kind") == "objection" and node.get("open"))
    if objections:
        parts.append(f"{objections} open objection{'' if objections == 1 else 's'}")
    return _esc(" · ".join(parts)) + ("." if parts else "")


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
        "<h2 id='letters'>What the letters mean</h2>"
        "<p>Every node has an id: a letter for its kind and a number, such as H1 or W1.</p>"
        f"{letters_table()}"
        "<h2>The story</h2>"
        "<p>The page opens on the story: the work as a list you read from top to bottom. <b>Most relied on</b> comes "
        "first: the nodes most of the work was built on (the number says how many nodes, directly or through others: "
        "tests and probes designed against it, what assumes or uses it, and what those carry), and results a "
        "hypothesis's standing hangs on. If one of these changes, what was built on it needs another look. Grade these "
        "first. Then the questions and hypotheses, each with one line "
        "on where it stands (supported, refuted, contested or untested) and what tests it. Open a hypothesis (click "
        "the arrow, or <kbd>→</kbd>) to see its tests and probes, and open those to see their results, with the caveats "
        "under what they qualify. Surveys and probes that test no hypothesis come after, and last what the work stands "
        "on: premises, decisions, terms and data.</p>"
        "<ul><li>A <b>test</b> (solid green tag) says how much of its plan is fixed (prediction, method, replicate "
        "unit, smallest effect, error rate, data, rivals) and how a run now would count: <b>a priori</b> only when "
        "the plan was complete before any result on these data; <b>post hoc</b> when the plan was set or changed after "
        "results were seen; <b>exploratory</b> while the plan is incomplete.</li>"
        "<li>A <b>probe</b> (dashed olive tag) is exploratory; its line says how much of a plan it has. With the "
        "whole plan in place it can be promoted to a test.</li>"
        "<li>A <b>result</b> carries its label: <b>a priori</b> (dark), <b>post hoc</b> (orange) or "
        "<b>exploratory</b> (grey). Its line says what it supports or refutes, and, for example, <b>without it, H7 "
        "would be untested</b> when the standing of H7 hangs on it alone: such a result is worth a close look.</li>"
        "<li><b>⚑</b> counts the review's open objections (red when one is major); <b>●</b> marks a node that may be "
        "wrong: it rests on something refuted or rejected, results disagree about it, or it changed since its "
        "review.</li></ul>"
        "<h2>The graph</h2>"
        f"<p><b>Graph</b> (or <kbd>v</kbd>) shows the same work as a graph, laid out in lanes from left to right:</p><ul>{lanes}</ul>"
        "<p>An arrow points from a node to what it rests on or bears on (a result <i>answers</i> a survey and "
        "<i>supports</i> a hypothesis; a probe or test <i>tests</i> a hypothesis; a caveat <i>qualifies</i> a result). Within a "
        "lane, nodes sit next to what they link to, so the picture is the same at every visit.</p>"
        "<ul><li>The border tells the kind of analysis: solid for a test, dashed for a probe, dotted for a survey. A "
        "result a priori is dark, post hoc orange.</li>"
        "<li>A <b>double red rim</b> means the node may be wrong: it rests on something refuted or rejected, results "
        "disagree about it, or it changed since its review. <i>Needs a look</i> (top right, or <kbd>l</kbd>) lists "
        "these and also nodes with open objections, wording that is hard to read for this hub's readers, or that "
        "nobody has rated yet, the most relied on first.</li>"
        "<li><b>✓ ✗ ≠</b>: results support, refute, or disagree about a hypothesis or premise.</li>"
        "<li><b>⊘</b>: someone rejects the node. <b>⚑3</b>: three objections from the review are still open (tick "
        "<i>objections</i> to see them). <b>◆4</b>: the mean support of the people who rated it. <b>✎2</b>: two notes "
        "wait for Claude.</li></ul>"
        "<h2>Reading a node</h2>"
        "<p>Click a line or a node (or select it with the arrow keys and press Enter) to read it: Kea3's text on the "
        "left, in large type. The text says what the node says, where it stands, what a probe or test still needs "
        "before its result can count as fixed in advance, and the numbers recorded. On the right: what kind of node it "
        "is, its <b>connections</b> (what it tests, what tests it, what it uses, its results) and the review's "
        "<b>objections</b>, the open and major ones first; click one to read it (or press <kbd>i</kbd> and move with "
        "Tab). Under those, the notes people left, each beside the passage it is about. On a phone the notes sit under "
        "their passage and the connections and objections follow the text. The bar on top shows the trail, such as "
        "H1 › E8 › R14: click a step, or press <kbd>u</kbd>, to go up. <kbd>Esc</kbd> or the browser's back button "
        "returns to where you were.</p>"
        "<p><b>Contents</b> lists the sections of the node (for a result: asked, done, found, means, limits; the "
        "details, the numbers recorded, the review, the files) and what is beside the text (connections, objections, "
        "notes); the section you are reading is marked. On a wide screen it stays on the left; otherwise the "
        "<i>Contents</i> button opens it, or <kbd>t</kbd>: <kbd>↓</kbd> <kbd>↑</kbd> choose, Enter goes there.</p>"
        "<h2>Notes</h2>"
        "<p>Click a passage (or move to it with <kbd>j</kbd> and <kbd>k</kbd>) and press <kbd>c</kbd> or the <b>+</b> "
        "beside it to leave a note on it; select a few words to leave a note on just those. A note on the title, or "
        "<i>Note on the node</i>, is about the whole node. Claude takes each note up in the next conversation: it "
        "changes the passage, adds a caveat, or says why not; the note then shows what was done. <b>Reply</b> under a "
        "note (or a reject), or <kbd>Shift</kbd>+<kbd>c</kbd> on its passage, to answer it: the reply stays with the "
        "note, the others see it, and Claude reads it with the note it answers.</p>"
        "<h2>Rating a node</h2>"
        "<p>In the story, the graph or the reading view, select a node and say how sure you are that it holds: <b>1</b> maybe, <b>2</b> somewhat sure, <b>3</b> fairly sure, <b>4</b> "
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
        f"<h2>Keys</h2><p>The pages work without a mouse, and on a phone by touch. The keys are those of Kea 1's graph "
        "where they mean the same.</p>"
        f"{keys_table('keys')}"
        "</div></div>")
    return _page(f"Kea3 help · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")


def problem_page(hub_title: str, domain: str, person: str, text: str, sign_out_url: str) -> str:
    right = f"<a href='/'>Your projects</a><span class='who'>{_esc(person)}</span><a href='{_esc(sign_out_url)}'>Sign out</a>"
    body = (f"<div class='k3'><div class='doc'><h1 class='page'>Kea3</h1><p class='problem'>This cannot be shown now: "
            f"{_esc(text)}.</p></div></div>")
    return _page(f"Kea3 · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")
