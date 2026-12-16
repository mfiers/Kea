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
- /jobs (1.61) is the job panel: jobs run by workers on the data machine (Kea3 0.14's jobs.json), what waits for a
  person, the workers and the datasets; a PI or the director releases a held job, answers a worker or stops a job.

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
.k3 .k3bar select{font:inherit;font-size:13.5px;padding:4px 6px;border:1px solid var(--line);border-radius:6px;background:#fff;max-width:200px}
.k3.ro .acts,.k3.ro .selnote{display:none!important}
.k3 a.mk-tag{color:#1f5fa8;text-decoration:none;font-weight:500}.k3 a.mk-tag:hover{text-decoration:underline}
.k3 .mk-at{color:#6a3d9a;font-weight:500}.k3 .mk-at.me{background:#efe6f7;border-radius:3px;padding:0 2px}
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
/* the claims board and the evidence of one claim */
.k3 .cluster{background:#fff;border:1px solid var(--line);border-radius:8px;margin:0 0 12px;overflow:hidden}
.k3 .claim{display:grid;grid-template-columns:minmax(0,1fr) auto auto;grid-template-areas:"main strip grade" "meta meta meta";
gap:3px 18px;padding:9px 12px;border-top:1px solid var(--line);cursor:pointer;scroll-margin:70px}
.k3 .claim:first-child{border-top:none}
.k3 .claim.at,.k3 .claim:focus{outline:3px solid #f0b429;outline-offset:-3px;background:#f5f8fd}
.k3 .cl-main{grid-area:main;display:flex;gap:7px;align-items:baseline;min-width:0}
.k3 .cl-title{overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;line-height:1.35}
.k3 .cl-strip{grid-area:strip;display:flex;flex-wrap:wrap;gap:4px;max-width:340px;align-self:center}
.k3 .cl-grade{grid-area:grade;font-size:13px;white-space:nowrap;align-self:center}
.k3 .cl-meta{grid-area:meta;color:var(--muted);font-size:13px;display:flex;flex-wrap:wrap;gap:2px 16px;padding-left:2px}
.k3 .dot{color:#1f5fa8;font-size:11px;flex:none}
.k3 .mk{display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:4px;
border:2px solid var(--k,#9aa3b2);font-size:13px;font-weight:700;background:#fff;color:#5c6370;box-sizing:border-box}
.k3 .mk.k-probe{border-style:dashed}.k3 .mk.k-survey{border-style:dotted}.k3 .mk.about{opacity:.55}
.k3 .mk.m-pro{background:#e3f3e7;color:#1e7b3a}.k3 .mk.m-con{background:#fde8e6;color:#b3261e}
.k3 .mk.l-apriori{box-shadow:0 0 0 2px #fff,0 0 0 4px #1d2330}.k3 .mk.l-posthoc{box-shadow:0 0 0 2px #fff,0 0 0 4px #d08a2e}
.k3 .bh{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:22px 0 8px}
.k3 .muted-line{color:var(--muted);font-size:13px;margin:6px 2px 10px}.k3 .muted-line.key{font-size:12px}
.k3 .theme{background:#fff;border:1px solid var(--line);border-radius:8px;margin:0 0 6px;padding:2px 10px}
.k3 .theme summary{display:flex;gap:12px;align-items:baseline;cursor:pointer;padding:6px 0;flex-wrap:wrap}
.k3 .theme .tn{flex:1 1 220px;font-weight:600}.k3 .theme .tc{font-size:13px}.k3 .theme .ton{font-size:12.5px;color:var(--muted)}
.k3 .theme .lk{display:flex;gap:6px;align-items:baseline;padding:3px 4px;color:inherit;text-decoration:none;min-width:0}
.k3 .theme .lk:hover,.k3 .theme .lk:focus{background:#eef3fb}
.k3 .theme .lt{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.k3 .theme .sev{font-size:11.5px;font-weight:600;color:#b3261e;flex:none}
.k3 .trailhead{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center;margin:8px 0 14px}
.k3 .trailhead h2{flex:1 1 100%;font-size:19px;margin:4px 0 0;line-height:1.35}
.k3 .trailhead h2 .tr-item{padding:4px 6px}
.k3 .trailhead .rivals{font-size:13.5px}
.k3 .tr-step{background:#fff;border:1px solid var(--line);border-radius:8px;margin:0 0 12px;padding:6px 6px 8px}
.k3 .tr-item{display:flex;gap:7px;align-items:baseline;flex-wrap:wrap;padding:6px 8px;border-radius:6px;cursor:pointer;scroll-margin:70px}
.k3 .tr-item.at,.k3 .tr-item:focus{outline:3px solid #f0b429;outline-offset:-3px;background:#f5f8fd}
.k3 .tr-item.sub{margin-left:28px}
.k3 .tr-title{flex:1 1 300px;min-width:0}
.k3 .tr-why{color:var(--muted);font-size:13px;flex-basis:100%;padding-left:2px}
.k3 .tr-plan{margin:0 8px 3px 38px;color:var(--muted);font-size:13px}.k3 .tr-more{margin:0 8px 0 64px;color:var(--muted);font-size:12.5px}
.k3 .tr-item .sev{font-size:11.5px;font-weight:600;color:#b3261e}
.k3 .verdict{font-size:13px;white-space:nowrap}.k3 .verdict.pro{color:#1e7b3a;font-weight:600}.k3 .verdict.con{color:#b3261e;font-weight:600}
.k3 .verdict.none{color:var(--muted)}
.k3 .side{position:relative;min-width:0}
.k3 .notes{position:relative;min-height:10px}
/* beside the text: what the node is, its connections and its objections */
.k3 .facts{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 12px 12px;margin-bottom:16px;
font-size:13.5px;line-height:1.45}
.k3 .facts:empty{display:none}
.k3 .facts h3{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:12px 0 3px}
.k3 .facts h3:first-child{margin-top:2px}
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
.k3 .claim{grid-template-columns:minmax(0,1fr);grid-template-areas:"main" "strip" "meta" "grade";padding:10px}
.k3 .cl-strip{max-width:none}.k3 .mk{width:26px;height:26px}
.k3 .tr-item{min-height:44px}.k3 .tr-item.sub{margin-left:12px}.k3 .tr-plan{margin-left:16px}.k3 .tr-more{margin-left:28px}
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
.k3 .toc.open{left:10px;right:10px;width:auto}
.k3 .toc button{min-height:42px}
.k3 .tocbtn kbd{display:none}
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
    ("On the claims board", [("↓ ↑ or j k", "the next or previous hypothesis"),
                             ("Enter or →", "its evidence: each probe, test and survey with its plan, results and caveats"),
                             ("Space", "read the hypothesis"),
                             ("v", "switch between the claims and the story")]),
    ("In the evidence", [("↓ ↑ or j k", "the next or previous step, result, caveat or objection"),
                         ("Enter", "read it"),
                         ("] or [", "the evidence of the rival hypothesis"),
                         ("Esc or ←", "back to the claims")]),
    ("In the story (the list)", [("↓ ↑ or j k", "the next or previous line"),
                                 ("→ ←", "open a line to see its tests, probes and results / close it, or go up a level"),
                                 ("Enter or Space", "read the node (a click does the same)"),
                                 ("x", "open or close every line"),
                                 ("/", "find by id, word, tag, kind or label; Enter goes to the first match"),
                                 ("v", "switch between the story and the claims")]),
    ("Reading a node", [("j k or ↓ ↑", "the next or previous passage"),
                        ("c", "a note on the passage (or on the words you selected); on the title: on the whole node"),
                        ("C", "reply to the last note on the passage (Shift+c)"),
                        ("i", "to the connections and objections beside the text; Tab moves through them"),
                        ("t", "the contents of the node: ↓ ↑ choose a section, Enter goes there, Esc closes"),
                        ("u", "up the trail: from a result to its probe or test, from there to the hypothesis"),
                        ("n p", "the next or previous node that needs a look"),
                        ("Esc", "back to where you were (or close the note you are writing)")]),
    ("Grading (anywhere)", [("1 … 5", "support it: 1 maybe, 2 somewhat sure, 3 fairly sure, 4 quite sure, 5 certain"),
                                   ("r", "reject it: say why (Ctrl+Enter sends)")]),
    ("Elsewhere", [("?", "these keys; Esc closes"), ("l", "the list of what needs a look"), ("g a", "the archive: earlier projects"), ("g k", "the help page"),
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


def form_token(hub_accounts, orcid: str, graph: str = "") -> str:
    return hub_accounts.token("kea3form", FORM_SECONDS, orcid=orcid, graph=graph)


def handles_of(name: str) -> list[str]:
    """The @handles that reach a person: first name and full name joined by hyphens (as Kea3's marks.handles_of)."""
    import re
    import unicodedata
    plain = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode()
    full = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
    return sorted({full, full.split("-")[0]} - {""}) if full else []


def for_you(graph: dict, person: str) -> list[dict]:
    """What mentions the reader: notes not taken up yet that name them, and nodes whose text names them."""
    mine = set(handles_of(person))
    rows = []
    for node in graph.get("nodes") or []:
        said = [item for item in node.get("comments") or [] if mine & set(item.get("mentions") or []) and not item.get("handled")]
        if said:
            last = said[-1]
            rows.append({"id": node["id"], "title": node.get("title") or "",
                         "why": f"{last.get('person')}: {last.get('text')}" + (f" (+{len(said) - 1})" if len(said) > 1 else "")})
        elif mine & set(node.get("mentions") or []):
            rows.append({"id": node["id"], "title": node.get("title") or "", "why": "the text mentions you"})
    return rows


# kinds shown in a view next to its own nodes when they link to them: what the work stands on (shared, so not in the
# view themselves) and entities
CONTEXT_KINDS = {"premise", "decision", "term"}


def in_view(graph: dict, view: str) -> dict:
    """The graph seen through one view (Kea 1.57, Kea3 0.8): the nodes in it (a subview a/b is in a), and the premises,
    decisions, terms and entities they link to; links between those; Needs a look within them. Only a filter."""
    view = str(view or "").strip("/ ")
    if not view:
        return graph
    nodes = graph.get("nodes") or []
    inside = {node["id"] for node in nodes
              if any(item == view or str(item).startswith(view + "/") for item in node.get("views") or [])}
    edges = graph.get("edges") or []
    context_ok = {node["id"] for node in nodes if node.get("entity") or node.get("kind") in CONTEXT_KINDS}
    context = {other for edge in edges for one, other in ((edge["source"], edge["target"]), (edge["target"], edge["source"]))
               if one in inside and other in context_ok}
    keep = inside | context
    return {**graph, "nodes": [node for node in nodes if node["id"] in keep],
            "edges": [edge for edge in edges if edge["source"] in keep and edge["target"] in keep],
            "attention": [item for item in graph.get("attention") or [] if item.get("id") in keep], "view": view}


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
  const viewChoice = document.getElementById('k3-view');
  if (viewChoice) viewChoice.onchange = () => { location.href = CONF.base + '/?view=' + encodeURIComponent(viewChoice.value) + location.hash; };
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
  /* the node's name: "Objection X7", its meaning on hover */
  const kindName = n => n.kind.charAt(0).toUpperCase() + n.kind.slice(1) + ' ' + n.id;
  const attn = box('k3-attn');
  function toggleAttention(show) { attn.hidden = show === undefined ? !attn.hidden : !show; box('k3-attn-button').setAttribute('aria-expanded', String(!attn.hidden)); }
  box('k3-attn-button').onclick = () => toggleAttention();

  let selected = null;
  function select(id) {
    if (!byId[id]) return;
    selected = id;
    document.querySelectorAll('#k3-attn tr.row').forEach(r => r.classList.toggle('at', r.dataset.id === id));
    status();
  }
  function clear() { selected = null; status(); }

  /* ---------------------------------------------------------------- moving */
  function attentionOrder() { return Array.from(document.querySelectorAll('#k3-attn tr.row')).map(r => r.dataset.id).filter(id => byId[id]); }
  function nextAttention(delta) {
    const order = attentionOrder(); if (!order.length) return null;
    const at = order.indexOf(selected);
    return order[at < 0 ? (delta > 0 ? 0 : order.length - 1) : (at + delta + order.length) % order.length];
  }
  function bump(element) { const target = element || document.body; if (target.animate) target.animate([{transform: 'translateX(0)'}, {transform: 'translateX(-3px)'}, {transform: 'translateX(3px)'}, {transform: 'translateX(0)'}], {duration: 160}); }

  /* ================================================================ the reading view */
  const reader = box('k3-read'), article = box('k3-text'), notes = box('k3-notes'), scroller = box('k3-scroll'), facts = box('k3-facts');
  let reading = null, blocks = [], at = -1, composing = null, pushed = false;
  /* #views and @people (Kea 1.57, Kea3 0.9): a #view opens that view, an @mention of the reader stands out */
  const MY = CONF.handles || [], RESERVED = DATA.reserved || {};
  function marks(s) {
    return String(s).replace(/(?<![\w&\/#(\[\]@])#([a-z][a-z0-9_-]*(?:\/[a-z0-9_-]+)*)/gi, (m, v) =>
        `<a class="mk-tag" href="${CONF.base}/?view=${encodeURIComponent(v.toLowerCase())}" title="Show the view">${m}</a>`)
      .replace(/(?<![\w@.#\/])@([a-z][a-z0-9_-]*)/gi, (m, h) => { const key = h.toLowerCase();
        return `<span class="mk-at${MY.includes(key) ? ' me' : ''}" title="${esc(RESERVED[key] || (MY.includes(key) ? 'you' : 'a person'))}">${m}</span>`; });
  }
  function marksHtml(html) {          // marks in text, never inside a link, code or a tag
    let skip = 0;
    return html.split(/(<[^>]+>)/).map(part => {
      if (part.startsWith('<')) { if (/^<(a|code|pre)\b/i.test(part)) skip++; else if (/^<\/(a|code|pre)>/i.test(part)) skip = Math.max(0, skip - 1); return part; }
      return skip ? part : marks(part); }).join('');
  }
  function renderMarkdown(text) {
    const safe = String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;');    // no HTML from node texts
    if (typeof marked === 'undefined') return '<pre style="white-space:pre-wrap">' + safe + '</pre>';
    const renderer = new marked.Renderer();
    renderer.link = (href, title, text) => /^(#|https?:)/.test(href || '') ? `<a href="${esc(href)}">${text}</a>` : text;
    return marksHtml(marked.parse(safe, {renderer, gfm: true, breaks: false}));
  }
  const kilo = b => b >= 1e6 ? (b / 1e6).toFixed(1) + ' MB' : b >= 1e3 ? Math.round(b / 1e3) + ' kB' : b + ' bytes';
  function filesHtml(n) {
    // figures inline, other files as downloads, held and recorded-only files by name (Kea3 0.5 artefacts)
    const items = (n.artefacts || []).slice().sort((a, b) => (b.inline ? 1 : 0) - (a.inline ? 1 : 0)); if (!items.length) return '';
    return '<div class="files"><h3>Files</h3>' + items.map(a => {
      const cap = `<b>${esc(a.id)}</b> ${esc(a.name)}${a.version > 1 ? ' (version ' + a.version + ')' : ''}${a.description ? ': ' + esc(a.description) : ''}`;
      if (a.status === 'held') return `<p class="file">${cap} <small>held for a person's check: ${esc(a.reason)}</small></p>`;
      if (!a.stored) return `<p class="file">${cap} <small>${a.size ? kilo(a.size) + ', ' : ''}kept at ${esc(a.location)}</small></p>`;
      const url = CONF.base + '/file/' + encodeURIComponent(a.id);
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
    return `<h3${n.kind === 'probe' ? ' title="A light review: only a major objection is raised before the run; the rest are taken into account during or after it."' : ''}>Objections<span class="count${heavy ? ' warn' : ''}">${open.length ? open.length + ' open' + (heavy ? ', ' + heavy + ' major' : '') : 'all handled'}</span></h3>`
      + open.slice(0, SHOWN).map(row).join('')
      + (open.length > SHOWN ? `<details><summary>${open.length - SHOWN} more open</summary>${open.slice(SHOWN).map(row).join('')}</details>` : '')
      + (done.length ? `<details><summary>${done.length} handled</summary>${done.map(row).join('')}</details>` : '');
  }
  function factsHtml(n, links) {
    const groups = [];
    links.forEach(l => { let g = groups.find(x => x.word === l.word); if (!g) groups.push(g = {word: l.word, ids: []}); if (!g.ids.includes(l.id)) g.ids.push(l.id); });
    return (groups.length ? '<h3>Connections</h3>' + groups.map(g => `<div class="gw">${esc(g.word)}</div>`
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
    select(id);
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
    const statusLine = blocks.find(b => b.tagName === 'P' && headOf(b).toLowerCase() === n.kind);   // "**Result** · open": the badge says the kind
    if (statusLine && statusLine.firstChild.nextSibling && /^\s*·\s*/.test(statusLine.firstChild.nextSibling.data || '')) {
      statusLine.firstChild.remove(); statusLine.firstChild.data = statusLine.firstChild.data.replace(/^\s*·\s*/, ''); }
    if (blocks[0]) { const first = blocks[0].firstChild, lead = n.id + ' · ';
      if (first && first.nodeType === 3 && first.data.startsWith(lead)) { first.data = first.data.slice(lead.length);
        blocks[0].insertAdjacentHTML('afterbegin', `<span class="sid ${kc(n)}" title="${esc(kindTip(n))}">${esc(kindName(n))}</span> `); } }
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
    if (!CONF.canReact) { const others = p.stances.map(s => s.kind === 'reject' ? esc(s.person) + ' rejects' : esc(s.person) + ' ' + s.level).join(', ');
      box('k3-rate').innerHTML = '<span class="q">You can read this graph.</span>' + (others ? `<span class="people">${others}</span>` : ''); return; }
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
      + `<p>${marks(esc(c.text))}</p><div class="state">${c.handled ? 'Taken up: ' + esc(c.handled) : 'Waiting for Claude.'}</div></div>`).join('');
    const answer = root => root ? `<div class="acts"><button type="button" class="linkish" data-reply="${root}" title="Reply (Shift+c)">Reply</button></div>` : '';
    rejects.forEach(s => list.push({kind: 'reject', block: 0, thread: s.id || null, html:
      `<div><span class="who">${esc(s.person)}</span> rejects this<span class="when">${when(s.time)}</span></div><p>${esc(s.text || '')}</p>`
      + `<div class="state">${s.answered ? 'Claude answered: ' + esc(s.answered) : 'Waiting for Claude.'}</div>` + thread(s.id) + answer(s.id)}));
    all.filter(c => rootOf(c) === c.id).forEach(c => { const block = blockOf(c.anchor);
      const quote = c.anchor && (block < 0 || !wholePassage(blocks[block], c.anchor)) ? `<div class="quote">“${esc(cut(c.anchor, 160))}”</div>` : '';
      list.push({kind: c.anchor ? 'note' : 'node', block, anchor: c.anchor, id: c.id, thread: c.id, person: c.person, html:
        `<div><span class="who">${esc(c.person)}</span>${c.anchor ? '' : ' on the whole node'}<span class="when">${when(c.time)}</span></div>${quote}<p>${marks(esc(c.text))}</p>`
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
    if (!CONF.canReact) { toast('You can read this graph; its director can let you rate and leave notes.'); return; }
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
    if (!CONF.canReact) { toast('You can read this graph; its director can let you rate and leave notes.'); return null; }
    const id = reading || selected; if (!id) { toast('Select a node first.'); return null; }
    let answer;
    try {
      const reply = await fetch(CONF.base + '/react', {method: 'POST', headers: {'content-type': 'application/json'},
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
    if (answer.ok) { if (reading === id) { rateBar(n); if (kind !== 'comment') placeNotes(); }
                     renderStory(!reading && view === 'story'); refreshClaims(!reading && view === 'claims'); }
    toast(answer.text);
    return answer;
  }
  /* a selection of words in the text offers a note on them */
  const selectionButton = box('k3-selnote');
  function hideSelectionButton() { selectionButton.hidden = true; }
  document.addEventListener('selectionchange', () => {
    if (!reading || !CONF.canReact) return hideSelectionButton();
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
    return `<span class="trail">${steps}<span class="here sid ${kc(n)}" title="${esc(kindTip(n))}">${esc(n.id)}</span>${tag ? chip(n) : ''}</span>`;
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


  /* ================================================================ claims: one row per hypothesis, its evidence step by step */
  /* The board answers "where do we stand on each claim, and on what": standing, one mark per probe, test or survey
     (what its results say), how many results and of which label, the major validity objections, the lab's grades.
     Enter opens the evidence of one claim: each step with its plan, its results and what qualifies them. */
  const claimsView = box('k3-claims'), boardList = box('k3-board'), themesBox = box('k3-themes');
  const evidenceView = box('k3-evidence'), evidenceBox = box('k3-trail');
  let seenBefore = 0;                                  // this reader's previous visit (this browser only)
  try { seenBefore = Date.parse(localStorage.getItem('k3-seen') || '') || 0; localStorage.setItem('k3-seen', new Date().toISOString()); } catch (error) {}
  const stamp = id => Date.parse((byId[id] || {}).updated || (byId[id] || {}).created || '') || 0;
  const LABELS = ['a priori', 'post hoc', 'exploratory'];
  const labelOf = id => byId[id].label || 'exploratory';
  const openObjections = id => sources(id, 'challenges').filter(x => byId[x].kind === 'objection' && byId[x].status === 'open');
  const validity = x => !byId[x].class || byId[x].class === 'validity';      // before Kea3 0.7 every objection counts
  const heavy = id => openObjections(id).filter(x => byId[x].severity === 'major' && validity(x));
  const hypotheses = DATA.nodes.filter(n => n.kind === 'hypothesis' && n.status !== 'dropped').map(n => n.id).sort(natural);
  const rivalsOf = h => [...new Set([...targets(h, 'rival_of'), ...sources(h, 'rival_of')])].filter(x => byId[x].kind === 'hypothesis').sort(natural);
  function evidenceOf(h) {
    const steps = childrenOf(h).filter(x => isAction(byId[x].kind)).map(a => ({id: a, tests: targets(a, 'tests').includes(h),
      results: sources(a, 'answers').map(r => ({id: r, verdict: targets(r, 'supports').includes(h) ? 'pro' : targets(r, 'refutes').includes(h) ? 'con' : 'none'}))}));
    const answered = new Set(steps.flatMap(step => step.results.map(r => r.id)));
    const direct = [...sources(h, 'supports').map(r => ({id: r, verdict: 'pro'})), ...sources(h, 'refutes').map(r => ({id: r, verdict: 'con'}))]
      .filter(r => !answered.has(r.id));
    return {steps, direct};
  }
  const GLYPH = {pro: '✓', con: '✗', none: '–', open: ''};
  const VERDICT_WORDS = {pro: 'supports', con: 'refutes', none: 'no verdict'};
  const strongest = results => LABELS.find(l => results.some(r => labelOf(r.id) === l)) || '';
  function mark(step) {
    const verdict = step.results.some(r => r.verdict === 'con') ? 'con' : step.results.some(r => r.verdict === 'pro') ? 'pro' : step.results.length ? 'none' : 'open';
    const lab = strongest(step.results.filter(r => r.verdict !== 'none'));
    const tip = `${step.id} ${byId[step.id].kind}${step.tests ? '' : ', about it, does not test it'}: `
      + (step.results.length ? step.results.map(r => `${r.id} ${VERDICT_WORDS[r.verdict]} (${labelOf(r.id)})`).join('; ') : 'no result yet');
    return `<span class="mk m-${verdict} k-${byId[step.id].kind}${lab && lab !== 'exploratory' ? ' l-' + lab.replace(/\s+/g, '') : ''}${step.tests ? '' : ' about'}" title="${esc(tip)}">${GLYPH[verdict]}</span>`;
  }
  function strip(h) {
    const {steps, direct} = evidenceOf(h);
    return steps.map(mark).join('') + direct.map(r => `<span class="mk m-${r.verdict} k-result${labelOf(r.id) !== 'exploratory' ? ' l-' + labelOf(r.id).replace(/\s+/g, '') : ''}" `
      + `title="${esc(r.id + ' ' + VERDICT_WORDS[r.verdict] + ' (' + labelOf(r.id) + ')')}">${GLYPH[r.verdict]}</span>`).join('');
  }
  function basis(h) {
    const pro = sources(h, 'supports'), con = sources(h, 'refutes'), bits = [];
    if (pro.length) bits.push(`✓ ${pro.length} (${labelMix(pro)})`);
    if (con.length) bits.push(`<span class="warn">✗ ${con.length} (${labelMix(con)})</span>`);
    if (!evidenceOf(h).steps.length && !pro.length && !con.length) bits.push('<span class="warn">nothing tests it yet</span>');
    return bits;
  }
  const changedSince = h => { if (!seenBefore) return false; const {steps, direct} = evidenceOf(h);
    return [h, ...steps.map(s => s.id), ...steps.flatMap(s => s.results.map(r => r.id)), ...direct.map(r => r.id)].some(id => stamp(id) > seenBefore); };
  function grade(n) {
    const p = people(n), me = mine(n), parts = [];
    if (p.rejects) parts.push(`<span class="g-rej">⊘ ${plural(p.rejects, 'reject')}</span>`);
    parts.push(p.supporters ? `<span class="g-on" title="mean support of ${plural(p.supporters, 'person', 'people')}, 1 maybe to 5 certain">◆ ${p.mean_level}${p.supporters > 1 ? ' (' + p.supporters + ')' : ''}</span>` : '<span class="g-none">not graded</span>');
    if (me) parts.push(`<span class="g-me">you: ${me.kind === 'reject' ? 'reject' : me.level}</span>`);
    return parts.join(' ');
  }
  function claimHtml(h) {
    const n = byId[h], majors = heavy(h), rivals = rivalsOf(h), bits = basis(h);
    if (rivals.length) bits.push('rival of ' + rivals.map(ref).join(', '));
    if (majors.length) bits.push(`<span class="warn" title="${esc(majors.map(x => x + ': ' + byId[x].title).join('\n'))}">⚑ ${plural(majors.length, 'major objection')}</span>`);
    return `<div class="claim" role="listitem" tabindex="-1" data-id="${esc(h)}" aria-label="${esc(kindName(n) + ': ' + n.title)}">`
      + `<div class="cl-main"><span class="sid ${kc(n)}" title="${esc(kindTip(n))}">${esc(h)}</span>${chip(n)}<span class="cl-title">${esc(n.title)}</span>`
      + (changedSince(h) ? '<span class="dot" title="changed since your last visit">●</span>' : '') + '</div>'
      + `<div class="cl-strip" aria-hidden="true">${strip(h)}</div><div class="cl-grade">${grade(n)}</div>`
      + `<div class="cl-meta">${bits.map(b => `<span>${b}</span>`).join('')}</div></div>`;
  }
  /* rivals sit together: a group per set of hypotheses linked by rival_of; under questions when there are questions */
  function groups() {
    const done = new Set(), out = [];
    const cluster = h => { const members = [], todo = [h]; while (todo.length) { const x = todo.pop(); if (done.has(x)) continue; done.add(x); members.push(x); rivalsOf(x).forEach(y => todo.push(y)); } return members.sort(natural); };
    const questions = DATA.nodes.filter(n => n.kind === 'question').map(n => n.id).sort(natural);
    questions.forEach(q => { const under = sources(q, 'addresses').filter(h => hypotheses.includes(h) && !done.has(h)).sort(natural);
      const sets = []; under.forEach(h => { if (!done.has(h)) sets.push(cluster(h)); }); if (sets.length) out.push({question: q, sets}); });
    const rest = []; hypotheses.forEach(h => { if (!done.has(h)) rest.push(cluster(h)); });
    if (rest.length) out.push({question: null, sets: rest});
    return out;
  }
  let claimCursor = null;
  function renderBoard(focus) {
    const parts = groups().map(g => (g.question ? `<h2 class="bh"><span class="sid ${kc(byId[g.question])}">${esc(g.question)}</span> ${esc(byId[g.question].title)}</h2>` : '')
      + g.sets.map(set => `<div class="cluster">${set.map(claimHtml).join('')}</div>`).join(''));
    boardList.innerHTML = parts.join('') || '<p class="empty" style="padding:12px">No hypothesis yet.</p>';
    themesBox.innerHTML = themesHtml();
    const ids = Array.from(boardList.querySelectorAll('.claim')).map(e => e.dataset.id);
    if (!ids.includes(claimCursor)) claimCursor = ids.includes(selected) ? selected : ids[0] || null;
    markClaim(focus);
  }
  function markClaim(focus) {
    boardList.querySelectorAll('.claim.at').forEach(e => { e.classList.remove('at'); e.tabIndex = -1; });
    const element = claimCursor && boardList.querySelector(`.claim[data-id="${CSS.escape(claimCursor)}"]`); if (!element) return;
    element.classList.add('at'); element.tabIndex = 0; select(claimCursor);
    if (focus) { element.focus({preventScroll: true}); element.scrollIntoView({block: 'nearest'}); }
  }
  boardList.addEventListener('click', ev => { const element = ev.target.closest('.claim'); if (!element) return;
    claimCursor = element.dataset.id; markClaim(false); openEvidence(claimCursor, {push: true}); });
  function boardKey(ev) {
    const ids = Array.from(boardList.querySelectorAll('.claim')).map(e => e.dataset.id), here = ids.indexOf(claimCursor);
    const go = to => { const next = ids[Math.max(0, Math.min(ids.length - 1, to))]; if (next && next !== claimCursor) { claimCursor = next; markClaim(true); } else bump(claimsView); };
    switch (ev.key) {
      case 'ArrowDown': case 'j': case 's': go(here + 1); return true;
      case 'ArrowUp': case 'k': case 'w': go(here - 1); return true;
      case 'Home': go(0); return true;
      case 'End': go(ids.length - 1); return true;
      case 'Enter': case 'ArrowRight': if (claimCursor) openEvidence(claimCursor, {push: true}); return true;
      case ' ': if (claimCursor) open(claimCursor, {push: true}); return true;
    }
    return false;
  }
  /* the open objections, by theme: wording ones are Claude's and only counted */
  function themesHtml() {
    const open = DATA.nodes.filter(n => n.kind === 'objection' && n.status === 'open'); if (!open.length) return '';
    const wording = open.filter(n => n.class === 'wording').length, byTheme = {};
    open.filter(n => n.class !== 'wording').forEach(n => { const theme = n.theme || 'not sorted yet'; (byTheme[theme] = byTheme[theme] || []).push(n); });
    const major = n => n.severity === 'major';
    const list = Object.entries(byTheme).sort((a, b) => b[1].filter(major).length - a[1].filter(major).length || b[1].length - a[1].length || natural(a[0], b[0]));
    const on = items => [...new Set(items.flatMap(n => targets(n.id, 'challenges')))].sort(natural);
    return `<h2 class="bh">Open objections by theme</h2>`
      + (wording ? `<p class="muted-line">${plural(wording, 'objection')} about wording, for Claude to fix.</p>` : '')
      + list.map(([theme, items]) => { const heavyOnes = items.filter(major).length, nodes = on(items);
          return `<details class="theme"><summary><span class="tn">${esc(theme)}</span><span class="tc${heavyOnes ? ' warn' : ''}">${items.length}${heavyOnes ? ', ' + heavyOnes + ' major' : ''}</span>`
            + `<span class="ton">on ${nodes.slice(0, 6).map(ref).join(' ')}${nodes.length > 6 ? ' +' + (nodes.length - 6) : ''}</span></summary>`
            + items.sort((a, b) => major(b) - major(a) || natural(a.id, b.id)).map(n => linkRow(n.id, major(n) ? '<span class="sev">major</span>' : '')
              .replace('<span class="lt">', `<span class="lt">${esc(targets(n.id, 'challenges').join(', '))}: `)).join('') + '</details>'; }).join('');
  }
  themesBox.addEventListener('click', ev => { const link = ev.target.closest('a.lk'); if (!link) return;
    ev.preventDefault(); const id = decodeURIComponent(link.getAttribute('href').slice(1)); if (byId[id]) open(id, {push: true}); });
  function refreshClaims(focus) { if (evidenceOf && claimsView) { renderBoard(focus && !evidenceShown()); if (evidenceShown()) renderEvidence(false); } }

  /* ---------------------------------------------------------------- the evidence of one claim */
  let evidenceFor = null, evidencePushed = false, itemCursor = null;
  const evidenceShown = () => !!evidenceFor && view === 'claims';
  function planLine(n) {
    const plan = n.criteria; if (!plan) return '';
    if (n.kind === 'test') return plan.have === plan.need ? `plan complete: a run now counts as <b>${esc(plan.would_be)}</b>${plan.would_be === 'post hoc' && plan.why ? ' (' + esc(cut(plan.why, 90)) + ')' : ''}`
                                                        : `<span class="warn">plan ${plan.have} of ${plan.need}</span>: still open ${esc((plan.missing || []).join(', '))}`;
    return plan.have === plan.need ? 'plan complete: can be promoted to a test' : `plan ${plan.have} of ${plan.need}`;
  }
  const trItem = (id, inner, extra = '') => `<div class="tr-item${extra}" tabindex="-1" data-id="${esc(id)}"><span class="sid ${kc(byId[id])}" title="${esc(kindTip(byId[id]))}">${esc(id)}</span>${inner}</div>`;
  function qualifiers(ids) {        // caveats on these nodes, and their open major validity objections (three at most)
    const caveats = [...new Set(ids.flatMap(id => sources(id, 'qualifies').filter(c => byId[c].kind === 'caveat')))].sort(natural);
    const majors = [...new Set(ids.flatMap(heavy))].sort(natural);
    return caveats.map(c => trItem(c, `<span class="tr-title">${esc(byId[c].title)}</span>`, ' sub cav')).join('')
      + majors.slice(0, 3).map(x => trItem(x, `<span class="sev">major</span><span class="tr-title">${esc(byId[x].title)}</span>`, ' sub obj')).join('')
      + (majors.length > 3 ? `<p class="tr-more">and ${plural(majors.length - 3, 'more major objection')}</p>` : '');
  }
  function resultItem(r, verdict, h) {
    return trItem(r, `${chip(byId[r])}<span class="tr-title">${esc(byId[r].title)}</span><span class="verdict ${verdict}">${VERDICT_WORDS[verdict]}${verdict !== 'none' ? ' ' + esc(h) : ''}</span>`
      + (decides[r] && decides[r].some(d => d.id === h) ? `<span class="tr-why"><b>${esc(withoutIt(r))}</b></span>` : ''), ' sub');
  }
  function renderEvidence(focus) {
    const h = evidenceFor, n = byId[h]; if (!n) return;
    const {steps, direct} = evidenceOf(h), rivals = rivalsOf(h);
    const head = `<div class="trailhead"><button type="button" class="linkish" id="k3-board-back" title="Esc">← Claims</button>`
      + `<h2>${trItem(h, `${chip(n)}<span class="tr-title">${esc(n.title)}</span>`)}</h2><div class="cl-grade">${grade(n)}</div>`
      + (rivals.length ? `<div class="rivals">rival${rivals.length > 1 ? 's' : ''}: ${rivals.map(r => `<button type="button" class="linkish" data-rival="${esc(r)}" title="its evidence ( ] )">${esc(r)} ${esc((STANDING_WORDS[byId[r].standing] || '').replace(/^\S+ /, ''))}</button>`).join(' ')}</div>` : '')
      + `<div class="cl-meta">${basis(h).map(b => `<span>${b}</span>`).join('')}</div></div>`;
    const top = qualifiers([h]);
    const body = steps.map(step => { const a = byId[step.id];
      return `<section class="tr-step">` + trItem(step.id, `${chip(a)}<span class="tr-title">${esc(a.title)}</span>${step.tests ? '' : '<span class="tr-why">about it, does not test it</span>'}`)
        + (planLine(a) ? `<p class="tr-plan">${planLine(a)}</p>` : '')
        + (step.results.length ? step.results.map(r => resultItem(r.id, r.verdict, h)).join('') : '<p class="tr-plan">no result yet</p>')
        + qualifiers([step.id, ...step.results.map(r => r.id)]) + '</section>'; }).join('')
      + (direct.length ? `<section class="tr-step"><p class="tr-plan">Results tied to it directly</p>${direct.map(r => resultItem(r.id, r.verdict, h) + qualifiers([r.id])).join('')}</section>` : '');
    evidenceBox.innerHTML = head + (top ? `<section class="tr-step">${top}</section>` : '') + (body || '<p class="empty">Nothing tests it yet.</p>');
    box('k3-board-back').onclick = () => closeEvidence();
    evidenceBox.querySelectorAll('[data-rival]').forEach(b => b.onclick = () => openEvidence(b.dataset.rival));
    const ids = Array.from(evidenceBox.querySelectorAll('.tr-item')).map(e => e.dataset.id);
    if (!ids.includes(itemCursor)) itemCursor = ids[0] || null;
    markItem(focus);
  }
  function markItem(focus) {
    evidenceBox.querySelectorAll('.tr-item.at').forEach(e => { e.classList.remove('at'); e.tabIndex = -1; });
    const element = Array.from(evidenceBox.querySelectorAll('.tr-item')).find(e => e.dataset.id === itemCursor && (!markItem.key || e === markItem.key)) || evidenceBox.querySelector(`.tr-item[data-id="${CSS.escape(itemCursor || '')}"]`);
    if (!element) return;
    element.classList.add('at'); element.tabIndex = 0; select(itemCursor);
    if (focus) { element.focus({preventScroll: true}); element.scrollIntoView({block: 'nearest'}); }
  }
  evidenceBox.addEventListener('click', ev => { if (ev.target.closest('button')) return; const element = ev.target.closest('.tr-item'); if (!element) return;
    itemCursor = element.dataset.id; markItem.key = element; markItem(false); open(itemCursor, {push: true}); });
  function openEvidence(h, options = {}) {
    if (!byId[h]) return;
    if (view !== 'claims') setView('claims', {quiet: true});
    if (evidenceFor === h && !evidenceView.hidden) return;
    evidenceFor = h; itemCursor = null; markItem.key = null; claimCursor = hypotheses.includes(h) ? h : claimCursor;
    claimsView.hidden = true; evidenceView.hidden = false; evidenceView.scrollTop = 0;
    const hash = '#evidence/' + encodeURIComponent(h);
    if (options.push && !evidencePushed) { history.pushState({kea3: 'evidence'}, '', hash); evidencePushed = true; }
    else if (location.hash !== hash) history.replaceState(history.state, '', hash);
    renderEvidence(true); status();
  }
  function closeEvidence(options = {}) {
    if (!evidenceFor) return;
    evidenceFor = null; evidenceView.hidden = true; claimsView.hidden = view !== 'claims';
    if (!options.fromHistory) { if (evidencePushed) { evidencePushed = false; history.back(); } else history.replaceState(null, '', location.pathname); }
    else evidencePushed = false;
    renderBoard(true); status();
  }
  function evidenceKey(ev) {
    const elements = Array.from(evidenceBox.querySelectorAll('.tr-item')), here = elements.findIndex(e => e.classList.contains('at'));
    const go = to => { const next = elements[Math.max(0, Math.min(elements.length - 1, to))]; if (next && next !== elements[here]) { itemCursor = next.dataset.id; markItem.key = next; markItem(true); } else bump(evidenceView); };
    const rivals = rivalsOf(evidenceFor);
    switch (ev.key) {
      case 'ArrowDown': case 'j': case 's': go(here + 1); return true;
      case 'ArrowUp': case 'k': case 'w': go(here - 1); return true;
      case 'Home': go(0); return true;
      case 'End': go(elements.length - 1); return true;
      case 'Enter': case ' ': if (itemCursor) open(itemCursor, {push: true}); return true;
      case ']': case 'l': if (rivals.length) openEvidence(rivals[(rivals.indexOf(evidenceFor) + 1) % rivals.length]); else toast('No rival hypothesis.'); return true;
      case '[': case 'h': if (rivals.length) openEvidence(rivals[rivals.length - 1]); else toast('No rival hypothesis.'); return true;
      case 'Escape': case 'ArrowLeft': closeEvidence(); return true;
    }
    return false;
  }

  /* ================================================================ two views: the claims and the story */
  let view = 'claims';
  try { if (localStorage.getItem('k3-view') === 'story') view = 'story'; } catch (error) {}
  function setView(next, options = {}) {
    view = next === 'story' ? 'story' : 'claims'; try { localStorage.setItem('k3-view', view); } catch (error) {}
    story.hidden = view !== 'story'; claimsView.hidden = view !== 'claims' || !!evidenceFor; evidenceView.hidden = view !== 'claims' || !evidenceFor;
    document.querySelectorAll('.tabs [data-view]').forEach(b => b.setAttribute('aria-selected', String(b.dataset.view === view)));
    if (view === 'story') {
      if (!(selected && reveal(selected, {quiet: true}))) renderStory(false);
      if (!options.quiet) markCursor(true);
    } else if (evidenceFor) renderEvidence(!options.quiet);
    else { if (selected && hypotheses.includes(selected)) claimCursor = selected; renderBoard(!options.quiet); }
    status();
  }
  function backToView() {
    if (view === 'story') { if (selected) reveal(selected, {quiet: true}); markCursor(true); }
    else if (evidenceFor) markItem(true); else markClaim(true);
  }
  document.querySelectorAll('.tabs [data-view]').forEach(b => b.onclick = () => setView(b.dataset.view));

  /* ================================================================ find, keys, status */
  const filter = box('k3-filter');
  filter.oninput = () => {                          // finding works on the story, the list of everything
    if (filter.value.trim() && view !== 'story') setView('story', {quiet: true});
    if (view === 'story' && query !== filter.value) { query = filter.value; renderStory(false); } };
  filter.onkeydown = ev => {
    if (ev.key === 'Enter' || ev.key === 'ArrowDown') { ev.preventDefault(); const q = filter.value.toLowerCase().trim();
      if (view !== 'story') setView('story', {quiet: true});
      const first = rows.find(row => row.id && (!q || matches(row.id, q)));
      if (first) { cursor = first.key; markCursor(true); } else toast('Nothing matches “' + filter.value + '”.'); }
    else if (ev.key === 'Escape') { ev.preventDefault(); filter.value = ''; query = ''; filter.oninput(); if (view === 'story') renderStory(true); else backToView(); }
  };
  const keys = box('k3-keys');
  function toggleKeys(show) { keys.hidden = show === undefined ? !keys.hidden : !show; if (!keys.hidden) keys.querySelector('.box').focus(); else if (reading) article.focus(); else backToView(); }
  keys.onclick = ev => { if (ev.target === keys) toggleKeys(false); };
  const bar = box('k3-status');
  function status() {
    const n = selected && byId[selected];
    let text = n ? `${n.id} · ${n.title}` + (n.flags.length ? ' — needs a look: ' + n.flags.join('; ') : '')
                 : (view === 'story' ? 'Arrow keys move through the story; Enter reads a line; ? lists the keys.' : 'Arrow keys move; Enter opens; ? lists the keys.');
    if (reading && at > 0) text = `${reading} · passage ${at} of ${blocks.length - 1}: c leaves a note on it`;
    bar.querySelector('.what').textContent = text;
    bar.querySelector('.keys').innerHTML = reading
      ? '<kbd>j</kbd><kbd>k</kbd> passages <kbd>c</kbd> note <kbd>C</kbd> reply <kbd>t</kbd> contents <kbd>i</kbd> links <kbd>1</kbd>…<kbd>5</kbd> grade <kbd>u</kbd> up <kbd>Esc</kbd> back <kbd>?</kbd> keys'
      : view === 'story'
      ? '<kbd>↑</kbd><kbd>↓</kbd> lines <kbd>→</kbd><kbd>←</kbd> open, close <kbd>Enter</kbd> read <kbd>1</kbd>…<kbd>5</kbd> grade <kbd>v</kbd> claims <kbd>?</kbd> keys'
      : evidenceFor
      ? '<kbd>↑</kbd><kbd>↓</kbd> steps <kbd>Enter</kbd> read <kbd>]</kbd> rival <kbd>1</kbd>…<kbd>5</kbd> grade <kbd>Esc</kbd> claims <kbd>?</kbd> keys'
      : '<kbd>↑</kbd><kbd>↓</kbd> claims <kbd>Enter</kbd> evidence <kbd>Space</kbd> read <kbd>1</kbd>…<kbd>5</kbd> grade <kbd>v</kbd> story <kbd>?</kbd> keys';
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
      const to = {a: '/archive', k: '/kea3/help', c: CONF.base + '/chats'}[ev.key]; if (to) { ev.preventDefault(); location.href = to; }
      return; }
    const onTab = ev.target instanceof Element && ev.target.closest('.tabs');
    if (onTab && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) { ev.preventDefault(); setView(ev.key === 'ArrowLeft' ? 'claims' : 'story', {quiet: true});
      document.querySelector(`.tabs [data-view="${view}"]`).focus(); return; }
    if (view === 'story' && !reading && storyKey(ev)) { ev.preventDefault(); return; }
    if (view === 'claims' && !reading && (evidenceFor ? evidenceKey(ev) : boardKey(ev))) { ev.preventDefault(); return; }
    let target = null, handled = true, moving = false;
    const where = () => reading || selected;
    switch (ev.key) {
      case 'ArrowDown': case 's': if (reading) focusBlock(at + 1); else handled = false; break;
      case 'ArrowUp': case 'w': if (reading) focusBlock(at - 1); else handled = false; break;
      case 'j': if (reading) focusBlock(at + 1); else handled = false; break;
      case 'k': if (reading) focusBlock(at - 1); else handled = false; break;
      case 'n': target = nextAttention(1); moving = true; break;
      case 'p': target = nextAttention(-1); moving = true; break;
      case 'Enter': if (reading) { if (at >= 0) noteHere(); } else if (selected) open(selected, {push: true}); else handled = false; break;
      case ' ': if (reading) handled = false; else if (selected) open(selected, {push: true}); else handled = false; break;
      case 'Escape': if (reading) close(); else if (evidenceFor) closeEvidence(); else clear(); break;
      case '/': if (reading) close(); filter.focus(); filter.select(); break;
      case '?': toggleKeys(true); break;
      case 'l': if (!reading) toggleAttention(); else handled = false; break;
      case 'v': if (reading) close(); setView(view === 'story' ? 'claims' : 'story'); break;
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
    if (target) { if (reading) open(target); else if (view === 'story') reveal(target);
                  else if (!evidenceFor && hypotheses.includes(target)) { claimCursor = target; markClaim(true); } else open(target, {push: true}); }
    else if (moving) bump(reading ? article : view === 'story' ? story : claimsView);
  });

  const forYou = box('k3-mine');
  if (forYou) box('k3-mine-button').onclick = () => { forYou.hidden = !forYou.hidden; box('k3-mine-button').setAttribute('aria-expanded', String(!forYou.hidden)); };
  document.querySelectorAll('#k3-attn tr.row, #k3-mine tr.row').forEach(r => {
    r.onclick = () => open(r.dataset.id, {push: true});
    r.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); open(r.dataset.id, {push: true}); } }; });
  const hidden = () => { pushed = false; reader.hidden = true; reading = null; composing = null; hideSelectionButton(); closeToc(false); };
  window.addEventListener('popstate', () => {
    const hash = decodeURIComponent(location.hash.slice(1)), claim = hash.startsWith('evidence/') ? hash.slice(9) : '';
    if (byId[hash]) { pushed = !!(history.state && history.state.kea3 === 'read'); open(hash); return; }
    if (reading) hidden();
    if (claim && byId[claim]) { evidencePushed = !!(history.state && history.state.kea3 === 'evidence'); openEvidence(claim); }
    else if (evidenceFor) closeEvidence({fromHistory: true});
    status(); backToView();
  });
  const start = decodeURIComponent(location.hash.slice(1)), startClaim = start.startsWith('evidence/') ? start.slice(9) : '';
  setView(byId[startClaim] ? 'claims' : view, {quiet: !!byId[start] || !!byId[startClaim]});
  if (byId[startClaim]) openEvidence(startClaim);
  else if (byId[start]) open(start);
})();
"""


def _view_options(views: list[str], current: str) -> str:
    """The view menu: everything, then each view with its subviews under it."""
    options = [f"<option value=''{' selected' if not current else ''}>All work</option>"]
    for view in views:
        depth = view.count("/")
        label = ("\u2003" * depth) + "#" + view
        options.append(f"<option value='{_esc(view)}'{' selected' if view == current else ''}>{_esc(label)}</option>")
    return "".join(options)


def graph_picker(graphs: list[dict] | None, current: str, then: str = "") -> str:
    """The graph menu in the hub's top bar (Kea 1.62; Mark, 16 December 2026), on every page of a graph, when the person
    may open more than one: choosing a graph opens the same page there (then: "jobs", "chats"; empty: its claims)."""
    if not graphs or len(graphs) < 2:
        return ""
    options = "".join(
        f"<option value='{_esc((item.get('url') or '/g/' + item['name'] + '/') + then)}'"
        f"{' selected' if item['name'] == current else ''}>{_esc(item['title'])}</option>" for item in graphs)
    return (f"<select id='k3-graph' class='graphs' aria-label='Graph' title='Switch to another graph' "
            f"onchange='location.href=this.value'>{options}</select>")


def page(hub_title: str, domain: str, person: str, graph: dict, token: str, sign_out_url: str, base: str = "/g/lab",
         graph_title: str = "", role: str = "pi", graphs: list[dict] | None = None, view: str = "",
         graph_name: str = "") -> str:
    """A graph's page (/g/<name>/): claims, story and the reading view with notes in the margin, keys everywhere.
    With several graphs a menu switches between those the person may open; with views a menu filters to one (Kea 1.57).
    An auditor reads only: no rating, notes or rejects."""
    right = (f"<a class='wide' href='{base}/jobs'>Jobs</a><a class='wide' href='{base}/chats'>Conversations</a>"
             f"<a class='wide' href='/kea3/help'>Help</a><a class='wide' href='/skills'>Skills</a>"
             + (f"<a class='wide' href='{base}/access'>Access</a>" if role == "director" else "")
             + f"<a class='wide' href='/archive'>Archive</a><span class='who'>{_esc(person)}</span>"
             f"<a href='{_esc(sign_out_url)}'>Sign out</a>")
    nodes = graph.get("nodes") or []
    reasoning = [node for node in nodes if not node.get("entity")]
    name = graph_title or str(graph.get("name") or "Kea")
    can_react = role in ("reviewer", "pi", "director")
    current = graph_name or base.rsplit("/", 1)[-1]
    graph_menu = graph_picker(graphs, current)
    views = [str(item) for item in graph.get("views") or []]
    yours = for_you(graph, person)
    your_rows = "".join(f"<tr class='row' tabindex='0' data-id='{_esc(item['id'])}'><td><b>{_esc(item['id'])}</b> "
                        f"{_esc(item['title'])}</td><td class='why'>{_esc(item['why'])}</td></tr>" for item in yours)
    view_menu = (f"<select id='k3-view' aria-label='View' title='Show one view of the graph'>{_view_options(views, view)}"
                 "</select>") if views else ""
    attention = graph.get("attention") or []
    chats = graph.get("conversations") or []
    rows = "".join(f"<tr class='row' tabindex='0' data-id='{_esc(item.get('id'))}'><td><b>{_esc(item.get('id'))}</b> "
                   f"{_esc(item.get('title'))}</td><td class='why'>{_esc('; '.join(item.get('reasons') or []))}</td></tr>"
                   for item in attention)
    conf = {"lanes": LANES, "colours": COLOURS, "edges": EDGE_COLOURS, "levels": LEVEL_WORDS, "token": token, "me": person,
            "base": base, "canReact": can_react, "view": view, "handles": handles_of(person),
            "kinds": {kind: {"letter": letter, "meaning": meaning} for kind, (letter, meaning) in KIND_INFO.items()}}
    counts = _story_counts(nodes)
    body = (
        f"<div class='k3{'' if can_react else ' ro'}'>"
        f"<div class='k3bar'><h1{' hidden' if graph_menu else ''} title='{len(reasoning)} nodes and {len(graph.get('edges') or [])} links, written for a "
        f"{_esc(graph.get('audience') or 'reader')}'>{_esc(name)}</h1>{view_menu}"
        "<div class='tabs' role='tablist' aria-label='View'>"
        "<button type='button' role='tab' data-view='claims' aria-selected='true' title='Each hypothesis and its evidence (v)'>Claims</button>"
        "<button type='button' role='tab' data-view='story' aria-selected='false' title='Everything, as a list (v)'>Story</button>"
        "</div><kbd class='hint'>v</kbd>"
        "<input type='search' id='k3-filter' placeholder='Find by id, word or tag  ( / )' aria-label='Find a node'>"
        "<span class='spacer'></span>"
        f"<button id='k3-attn-button' type='button' aria-expanded='false' aria-label='Needs a look: {len(attention)}'>"
        f"<span class='long'>Needs a look · </span><span class='short'>⚑ </span>{len(attention)} <kbd class='hint'>l</kbd></button>"
        + (f"<button id='k3-mine-button' type='button' aria-expanded='false' title='Notes and nodes that mention you'>"
           f"@ For you · {len(yours)}</button>" if yours else "")
        + f"<a class='button wide' href='{base}/chats'>Conversations · {len(chats)}</a></div>"
        "<div class='storyview' id='k3-claims' role='region' aria-label='Claims'><div class='tree'>"
        f"<p class='lede'>{counts}</p>"
        "<div id='k3-board' role='list' aria-label='Hypotheses, rivals together'></div>"
        "<p class='muted-line key'>✓ supports · ✗ refutes · – no verdict · empty: no result yet; border: test solid, probe "
        "dashed, survey dotted; ring: a priori (dark) or post hoc (orange)</p>"
        "<div id='k3-themes'></div></div></div>"
        "<div class='storyview' id='k3-evidence' role='region' aria-label='The evidence of one hypothesis' hidden>"
        "<div class='tree' id='k3-trail'></div></div>"
        "<div class='storyview' id='k3-story' role='region' aria-label='The story' hidden><div class='tree-wrap'>"
        f"<div class='tree'><p class='lede'>{counts}</p>"
        "<div id='k3-tree' role='tree' aria-label='The work: questions, hypotheses, their tests, probes and results'></div>"
        "</div></div></div>"
        "<div class='attn' id='k3-attn' hidden><h2>Needs a look <kbd>n</kbd> <kbd>p</kbd></h2>"
        + (f"<table class='att'><tbody>{rows}</tbody></table>" if rows else "<p class='empty'>Nothing needs a look.</p>")
        + "</div>"
        + (f"<div class='attn' id='k3-mine' hidden><h2>For you</h2><table class='att'><tbody>{your_rows}</tbody></table></div>"
           if yours else "")
        + "<div class='read' id='k3-read' hidden role='region' aria-label='The node'>"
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
        "<script src='/kea3/marked.min.js'></script>"
        f"<script>{SCRIPT}</script>")
    return _page(f"{name} · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}", picker=graph_menu)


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


def conversations_page(hub_title: str, domain: str, person: str, graph: dict, sign_out_url: str,
                       base: str = "/g/lab", graphs: list[dict] | None = None, graph_name: str = "") -> str:
    """/g/<name>/chats: the conversations the chat agent saved, and how much of each the graph holds."""
    right = (f"<a href='{base}/'>Claims</a><a href='/kea3/help'>Help</a><span class='who'>{_esc(person)}</span>"
             f"<a href='{_esc(sign_out_url)}'>Sign out</a>")
    chats = graph.get("conversations") or []
    rows = "".join(
        f"<tr><td><a href='{base}/chat/{_esc(item.get('id'))}'>{_esc(item.get('title'))}</a></td><td>{_esc(item.get('person'))}</td>"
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
    return _page(f"Conversations · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}",
                 picker=graph_picker(graphs, graph_name, "chats"))


JOBS_SCRIPT = r"""
(function () {
  const CONF = JSON.parse(document.getElementById('kea3-jobs').textContent);
  document.querySelectorAll('[data-job-action]').forEach(button => button.addEventListener('click', async () => {
    const job = button.dataset.job, action = button.dataset.jobAction;
    const box = document.getElementById('k3-text-' + job);
    const text = box ? box.value : '';
    if (action === 'answer' && !text.trim()) { box.focus(); return; }
    if (action === 'stop' && !confirm('Stop ' + job + '? A running analysis is killed at its next check.')) return;
    const out = document.getElementById('k3-out-' + job);
    button.disabled = true;
    let answer;
    try {
      const reply = await fetch(CONF.base + '/job', {method: 'POST', headers: {'content-type': 'application/json'},
        body: JSON.stringify({token: CONF.token, job, action, text})});
      answer = await reply.json();
    } catch (error) { answer = {ok: false, text: 'Not done: the hub could not be reached.'}; }
    out.textContent = answer.text || '';
    out.className = answer.ok ? 'out ok' : 'out problem';
    if (answer.ok) setTimeout(() => location.reload(), 1200); else button.disabled = false;
  }));
})();
"""

JOBS_STYLE = """
.k3 .job{border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin:10px 0;background:#fff}
.k3 .job .q{white-space:pre-wrap;margin:6px 0}
.k3 .job textarea{width:100%;box-sizing:border-box;min-height:64px;font:inherit;font-size:14px;margin:6px 0;
  border:1px solid var(--line);border-radius:6px;padding:6px 8px}
.k3 .job .acts{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.k3 .out{font-size:13.5px}.k3 .out.ok{color:#2f6b3a}.k3 .out.problem{color:#a3342a}
.k3 td.state{white-space:nowrap}.k3 .tablewrap{overflow-x:auto}
"""


def _job_meta(job: dict, base: str) -> str:
    parts = [f"asked by {_esc(job.get('requested_by'))}"]
    if job.get("worker"):
        parts.append(f"{_esc(job['worker'])}, attempt {_esc(job.get('attempt'))}")
    if job.get("datasets"):
        parts.append("data " + _esc(", ".join(job["datasets"])))
    if job.get("estimate_hours") not in (None, ""):
        parts.append(f"estimated {_esc(job['estimate_hours'])} h")
    if job.get("result"):
        parts.append(f"result <a href='{base}/#{_esc(job['result'])}'>{_esc(job['result'])}</a>")
    if job.get("rerun_of"):
        parts.append(f"repeats {_esc(job['rerun_of'])}")
    return " · ".join(parts)


def jobs_page(hub_title: str, domain: str, person: str, panel: dict, token: str, sign_out_url: str,
              base: str = "/g/lab", graph_title: str = "", can_act: bool = False, graphs: list[dict] | None = None,
              graph_name: str = "") -> str:
    """/g/<name>/jobs: the job panel (Kea 1.61). The runs of surveys, probes and tests by the workers on the data
    machine: what waits for a person (a held job to release, a worker's question to answer), every job with its
    state, the workers and the datasets. A PI or the director releases, answers and stops; others read."""
    right = (f"<a href='{base}/'>Claims</a><a href='{base}/chats'>Conversations</a><a href='/kea3/help'>Help</a>"
             f"<span class='who'>{_esc(person)}</span><a href='{_esc(sign_out_url)}'>Sign out</a>")
    all_jobs = panel.get("jobs") or []
    waiting = [job for job in all_jobs if job.get("state") in ("held", "waiting_person")]

    def node_link(job: dict) -> str:
        return (f"<a href='{base}/#{_esc(job.get('node'))}'>{_esc(job.get('node'))}</a> "
                f"{_esc(job.get('node_title') or '')}")

    def buttons(job: dict, actions: list[str]) -> str:
        labels = {"release": "Release: let it run", "answer": "Send the answer", "stop": "Stop the job"}
        return "".join(f"<button type='button' data-job='{_esc(job['id'])}' data-job-action='{action}'>"
                       f"{labels[action]}</button>" for action in actions if action in labels)

    cards = []
    for job in waiting:
        held = job["state"] == "held"
        answers = "".join(f"<div class='meta'>Answered by {_esc(item.get('by'))}: {_esc(item.get('text'))}</div>"
                          for item in job.get("answers") or [])
        head = ("Held: the worker estimates this run is long; it waits until a person lets it run."
                if held else "The worker asks:")
        acts = ""
        if can_act:
            box = (f"<textarea id='k3-text-{_esc(job['id'])}' placeholder='"
                   + ("Why it may run (optional)" if held else "Your answer for the worker") + "'></textarea>")
            acts = box + f"<div class='acts'>{buttons(job, job.get('actions') or [])}<span class='out' id='k3-out-{_esc(job['id'])}'></span></div>"
        cards.append(f"<div class='job'><div><b>{_esc(job['id'])}</b> for {node_link(job)}</div>"
                     f"<div class='meta'>{_job_meta(job, base)}</div><div class='q'><b>{head}</b> "
                     f"{'' if held else _esc(job.get('reason'))}</div>"
                     + (f"<div class='meta'>{_esc(job.get('reason'))}</div>" if held and job.get("reason") else "")
                     + answers + acts + "</div>")
    rows = []
    for job in all_jobs:
        stop = ""
        if can_act and "stop" in (job.get("actions") or []) and job.get("state") not in ("held", "waiting_person"):
            stop = (f"{buttons(job, ['stop'])}<div class='out' id='k3-out-{_esc(job['id'])}'></div>")
        note = f"<div class='meta'>Note: {_esc(job.get('note'))}</div>" if job.get("note") else ""
        reason = (f"<div class='meta'>{_esc(str(job.get('reason') or '')[:300])}</div>"
                  if job.get("reason") and job.get("state") != "done" else "")
        rows.append(f"<tr><td><b>{_esc(job.get('id'))}</b></td><td>{node_link(job)}{note}</td>"
                    f"<td class='state'>{_esc(job.get('state_words') or job.get('state'))}</td>"
                    f"<td>{_job_meta(job, base)}{reason}</td>"
                    f"<td class='n'>{_esc(str(job.get('updated') or '')[:16].replace('T', ' '))}</td><td>{stop}</td></tr>")
    workers = "".join(
        f"<tr><td><b>{_esc(item.get('id'))}</b></td><td>{_esc(item.get('kind'))}</td><td>{_esc(item.get('status'))}</td>"
        f"<td>{_esc(item.get('repository'))}</td><td>"
        + _esc(", ".join(f"{key} {value}" for key, value in (item.get("limits") or {}).items()))
        + f"</td><td>{_esc(item.get('started_by'))}</td></tr>" for item in panel.get("workers") or [])
    data = "".join(f"<tr><td><b>{_esc(item.get('id'))}</b></td><td>{_esc(item.get('title'))}</td>"
                   f"<td>{_esc(item.get('access'))}</td></tr>" for item in panel.get("datasets") or [])
    body = (
        "<div class='k3'><div class='doc'><h1 class='page'>Jobs" + (f" · {_esc(graph_title)}" if graph_title else "")
        + "</h1><p class='empty'>Surveys, probes and tests run by workers on the lab's data machine: a Claude session "
        "writes the code on a synthetic sample, and the analysis runs on the real data in a sandbox without network. "
        "A job starts once the node's review found no major objection; a long one waits here for a person. A chat asks "
        "for a run."
        + ("" if can_act else " A PI or the director of this graph releases, answers and stops jobs.") + "</p>"
        + (f"<h2>Waiting for a person · {len(waiting)}</h2>{''.join(cards)}" if waiting else "")
        + "<h2>All jobs</h2>"
        + (f"<div class='tablewrap'><table class='list'><thead><tr><th>Job</th><th>Node</th><th>State</th><th>Details</th>"
           f"<th>Changed</th><th></th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>" if rows
           else "<p>No job yet.</p>")
        + "<h2>Workers</h2>"
        + (f"<div class='tablewrap'><table class='list'><thead><tr><th>Worker</th><th>Kind</th><th>Status</th>"
           f"<th>Repository</th><th>Limits</th><th>Started by</th></tr></thead><tbody>{workers}</tbody></table></div>"
           if workers else "<p>No worker yet.</p>")
        + "<h2>Datasets a job can read</h2>"
        + (f"<div class='tablewrap'><table class='list'><thead><tr><th>Dataset</th><th>Title</th><th>Access</th></tr>"
           f"</thead><tbody>{data}</tbody></table></div>" if data else "<p>None registered.</p>")
        + "</div></div>"
        f"<script type='application/json' id='kea3-jobs'>{_json_for_script({'token': token, 'base': base})}</script>"
        + (f"<script>{JOBS_SCRIPT}</script>" if can_act else ""))
    return _page(f"Jobs · {hub_title}", hub_title, domain, right, f"<style>{STYLE}{JOBS_STYLE}</style>{body}",
                 picker=graph_picker(graphs, graph_name, "jobs"))


CHAT_SCRIPT = r"""
(function () {
  const CHAT = JSON.parse(document.getElementById('kea3-chat').textContent);
  const safe = s => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const renderer = typeof marked === 'undefined' ? null : new marked.Renderer();
  if (renderer) renderer.link = (href, title, text) => /^#/.test(href || '') ? `<a href="${CHAT.base}/${href}">${text}</a>`
                                         : /^https?:/.test(href || '') ? `<a href="${safe(href).replace(/"/g, '&quot;')}">${text}</a>` : text;
  document.getElementById('k3-log').innerHTML = renderer ? marked.parse(safe(CHAT.text), {renderer, gfm: true, breaks: true})
                                                         : '<pre style="white-space:pre-wrap">' + safe(CHAT.text) + '</pre>';
})();
"""


def conversation_page(hub_title: str, domain: str, person: str, chat: dict, sign_out_url: str,
                      base: str = "/g/lab", graphs: list[dict] | None = None, graph_name: str = "") -> str:
    """/g/<name>/chat/<id>: one saved conversation, with the capture check beside it."""
    right = (f"<a href='{base}/chats'>Conversations</a><a href='{base}/'>Claims</a><span class='who'>{_esc(person)}</span>"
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
            + "".join(f" · <a href='{base}/#{_esc(node)}'>{_esc(node)}</a>" for node in point.get("nodes") or [])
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
    nodes = " ".join(f"<a href='{base}/#{_esc(node)}'>{_esc(node)}</a>" for node in chat.get("nodes") or [])
    body = (
        "<div class='k3'><div class='chat'><div><h1 class='page'>" + _esc(chat.get("title")) + "</h1>"
        f"<p class='empty'>With {_esc(chat.get('person'))}, saved by {_esc(chat.get('saved_by'))} "
        f"{_esc(str(chat.get('started') or '')[:16].replace('T', ' '))}; {len(str(chat.get('text') or ''))} characters"
        + (f"; nodes: {nodes}" if nodes else "") + ". As written down by the chat agent, not a word-for-word recording.</p>"
        "<article class='md' id='k3-log'></article></div>"
        f"<aside class='points'><h2 style='margin-top:0'>Does the graph hold it?</h2>{head}{''.join(groups)}</aside></div></div>"
        f"<script type='application/json' id='kea3-chat'>{_json_for_script({'text': chat.get('text') or '', 'base': base})}</script>"
        f"<script src='/kea3/marked.min.js'></script><script>{CHAT_SCRIPT}</script>")
    return _page(f"{chat.get('title') or 'Conversation'} · {hub_title}", hub_title, domain, right,
                 f"<style>{STYLE}</style>{body}", picker=graph_picker(graphs, graph_name, "chats"))


def help_page(hub_title: str, domain: str, signed_in: bool) -> str:
    """https://<domain>/kea3/help: what Kea is, what the pages show, notes, ratings, conversations and the keys."""
    right = ("<a href='/'>Claims</a><a href='/archive'>Archive</a>" if signed_in else "<a href='/'>Sign in</a>")
    body = (
        "<div class='k3'><div class='doc'><h1 class='page'>Help</h1>"
        "<h2>What Kea is</h2>"
        "<p>Kea keeps a research project as a graph: the questions we ask, the hypotheses that could answer them, the "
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
        "<h2 id='graphs'>Graphs, views and access</h2>"
        "<p>A hub can hold several graphs, each with its own people. Who may open a graph is decided per person, by "
        "their ORCID iD: an <b>auditor</b> reads it, a <b>reviewer</b> also rates nodes and leaves notes and rejects, "
        "a <b>PI</b> also works in it by chat, and a <b>director</b> also decides who has access, on the graph's "
        "<b>Access</b> page. With more than one graph, the menu at the top left switches; the chat works in the graph "
        "you opened last.</p>"
        "<p>One graph can hold the work of several people and projects. A <b>view</b> shows one of them: the nodes "
        "put in it, everything made from them (a question's hypotheses, their tests, results, caveats and "
        "objections), and the premises and terms they use. A subview (PIT under trajectories) is part of its view. "
        "Ask Claude to put a line of work in a view. A view only changes what you see; it gives and takes no "
        "access.</p>"
        "<h2 id='letters'>What the letters mean</h2>"
        "<p>Every node has an id: a letter for its kind and a number, such as H1 or W1.</p>"
        f"{letters_table()}"
        "<h2>The story</h2>"
        "<p>The story is the work as a list you read from top to bottom. <b>Most relied on</b> comes "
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
        "<h2>Claims</h2>"
        "<p>The page opens on the claims: one row per hypothesis, rivals together (under their question, when there "
        "are questions). A row shows where the hypothesis stands, one mark per probe, test or survey on it, how many "
        "results support or refute it and with which label, its major objections on whether it holds, and the lab's "
        "grades. A blue dot marks what changed since your last visit (remembered by this browser).</p>"
        "<ul><li>Marks: <b>✓</b> a result supports it, <b>✗</b> refutes it, <b>–</b> results without a verdict on it, "
        "empty: no result yet. The border is the kind: solid for a test, dashed for a probe, dotted for a survey "
        "(faint: about the hypothesis, not testing it). A ring marks a result that is <b>a priori</b> (dark) or <b>post "
        "hoc</b> (orange); no ring: exploratory.</li>"
        "<li>Below the claims, the open objections grouped by theme (the issue several objections share), the themes "
        "with most major objections first. Objections about wording are only counted: Claude fixes them.</li></ul>"
        "<p><b>Enter</b> (or a click) opens the <b>evidence</b> of a hypothesis: each probe, test and survey on it, with "
        "how far its plan is fixed, its results and what each says about the hypothesis (and <i>without it, H1 would be "
        "untested</i> when its standing hangs on that result), the caveats that qualify a step and its major objections. "
        "<kbd>]</kbd> goes to the rival's evidence, Enter reads a line, Esc goes back. The <b>Story</b> tab (or "
        "<kbd>v</kbd>) lists everything; finding (<kbd>/</kbd>) works there.</p>"
        "<h2>Reading a node</h2>"
        "<p>Click a line or a node (or select it with the arrow keys and press Enter) to read it: Kea's text on the "
        "left, in large type. The text says what the node says, where it stands, what a probe or test still needs "
        "before its result can count as fixed in advance, and the numbers recorded. The title starts with the kind and "
        "the id (<i>Objection X7</i>; the kind's meaning on hover). On the right: its <b>connections</b> (what it tests, what tests it, what it uses, its results) and the review's "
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
        "in the graph, partly, missing, or said differently. <b>Conversations</b> in the menu shows them; Claude "
        "takes up what is missing in the next conversation. This is how we see whether talking builds the graph "
        "well.</p>"
        "<h2>Jobs</h2>"
        "<p>Surveys, probes and tests run on the lab's data machine, not in the chat. Ask Claude to run one (\"run "
        "P12\"). A worker there writes the code on a synthetic copy of the data, then the analysis runs on the real "
        "data in a sandbox without network, and the worker writes the result with the numbers the run produced. A job "
        "starts once the node's review found no major objection. <b>Jobs</b> in the menu lists every job with its "
        "state, the workers and the datasets. A long job waits there until a person lets it run, and a worker's "
        "question waits for an answer; a PI or the director releases, answers or stops.</p>"
        "<h2 id='skills'>Skills</h2><p>A skill teaches Claude how to work with Kea: the method toward sound "
        "hypotheses, when to use a survey, a probe or a test, how a dataset becomes readable for Kea, and how to ask "
        "for a run. <a href='/skills'>Skills</a> has each one with its version, to download for claude.ai or Claude "
        "Code. In a conversation that uses Kea, Claude tells you once when a newer version is there.</p>"
        f"<h2>Keys</h2><p>The pages work without a mouse, and on a phone by touch. The keys are those of Kea 1's graph "
        "where they mean the same.</p>"
        f"{keys_table('keys')}"
        "</div></div>")
    return _page(f"Help · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")


def problem_page(hub_title: str, domain: str, person: str, text: str, sign_out_url: str, plain: bool = False) -> str:
    right = f"<a href='/archive'>Archive</a><span class='who'>{_esc(person)}</span><a href='{_esc(sign_out_url)}'>Sign out</a>"
    said = f"<p>{_esc(text)}</p>" if plain else f"<p class='problem'>This cannot be shown now: {_esc(text)}.</p>"
    body = f"<div class='k3'><div class='doc'><h1 class='page'>Kea</h1>{said}</div></div>"
    return _page(f"Kea · {hub_title}", hub_title, domain, right, f"<style>{STYLE}</style>{body}")


ACCESS_ROLES = ("auditor", "reviewer", "pi", "director")
ROLE_NAMES = {"auditor": "Auditor", "reviewer": "Reviewer", "pi": "PI", "director": "Director"}


def _role_form(token: str, orcid: str, current: str, action: str, label: str = "Save", with_none: bool = True) -> str:
    options = (["<option value='none'>No access</option>"] if with_none else []) + [
        f"<option value='{role}'{' selected' if role == current else ''}>{ROLE_NAMES[role]}</option>" for role in ACCESS_ROLES]
    return (f"<form method='post' action='{_esc(action)}' class='inline'><input type='hidden' name='token' value='{_esc(token)}'>"
            f"<input type='hidden' name='orcid' value='{_esc(orcid)}'><select name='role' aria-label='Role'>{''.join(options)}"
            f"</select> <button type='submit'>{_esc(label)}</button></form>")


def access_page(hub_title: str, domain: str, person: str, config: dict, people: list[dict], waiting: list[dict],
                token: str, me: str, banner: tuple[bool, str] | None, sign_out_url: str, base: str = "") -> str:
    """…/access (Kea 1.57): who may open the graph and what they may do, per ORCID iD, for its director."""
    from kea.feedback.accounts import GRAPH_ROLE_TEXT
    name = str(config["name"])
    action = f"{base}/access"
    title = str(config.get("title") or name)
    right = (f"<a href='{base}/'>Claims</a><a href='/kea3/help#graphs'>Help</a><span class='who'>{_esc(person)}</span>"
             f"<a href='{_esc(sign_out_url)}'>Sign out</a>")
    rows = []
    for row in people:
        who = _esc(row["name"] or row["orcid"])
        how = "" if row["own"] else f" <span class='muted'>(through project {_esc(config.get('project'))})</span>"
        control = ("<span class='muted'>you</span>" if row["orcid"] == me
                   else _role_form(token, row["orcid"], row["role"] if row["own"] else "", action))
        rows.append(f"<tr><td>{who}</td><td class='n'><a href='https://orcid.org/{_esc(row['orcid'])}'>{_esc(row['orcid'])}</a></td>"
                    f"<td>{ROLE_NAMES.get(row['role'], _esc(row['role']))}{how}</td><td>{control}</td>"
                    f"<td class='n'>{_esc(row['last_seen'])}</td></tr>")
    asked = "".join(
        f"<tr><td>{_esc(row['name'] or row['orcid'])}</td><td class='n'><a href='https://orcid.org/{_esc(row['orcid'])}'>"
        f"{_esc(row['orcid'])}</a></td><td>{_role_form(token, row['orcid'], 'reviewer', action, 'Give', with_none=False)}</td></tr>"
        for row in waiting)
    note = (f"<p class='{'sent' if banner[0] else 'problem'}' role='status'>{_esc(banner[1])}</p>" if banner else "")
    roles = "".join(f"<li><b>{ROLE_NAMES[role]}</b>: {_esc(GRAPH_ROLE_TEXT[role])}</li>" for role in ACCESS_ROLES)
    body = (
        f"<div class='k3'><div class='doc'><h1 class='page'>Access · {_esc(title)}</h1>{note}"
        f"<ul class='roles'>{roles}</ul>"
        + (f"<h2>Asked for access · {len(waiting)}</h2><table class='list'><tbody>{asked}</tbody></table>" if waiting else "")
        + f"<h2>People · {len(people)}</h2><table class='list'><thead><tr><th>Name</th><th>ORCID iD</th><th>Role</th>"
        f"<th>Change</th><th>Last seen</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
        "<h2>Add a person</h2><p class='empty'>By their ORCID iD; they can then sign in with ORCID.</p>"
        f"<form method='post' action='{_esc(action)}' class='inline'><input type='hidden' name='token' value='{_esc(token)}'>"
        "<input name='orcid' placeholder='0000-0000-0000-0000' aria-label='ORCID iD' required "
        "pattern='\\s*(https://orcid.org/)?\\d{4}-\\d{4}-\\d{4}-\\d{3}[0-9Xx]\\s*'> <select name='role' aria-label='Role'>"
        + "".join(f"<option value='{role}'{' selected' if role == 'reviewer' else ''}>{ROLE_NAMES[role]}</option>"
                  for role in ACCESS_ROLES)
        + "</select> <button type='submit'>Add</button></form></div></div>")
    style = (".k3 form.inline{display:inline;margin:0}.k3 form.inline select,.k3 form.inline input{font:inherit;padding:3px 6px}"
             ".k3 .muted{color:var(--muted);font-size:13px}.k3 ul.roles{color:var(--muted);font-size:14px;padding-left:18px}"
             ".k3 p.sent{color:#1b6b3a}")
    return _page(f"Access · {title} · {hub_title}", hub_title, domain, right, f"<style>{STYLE}{style}</style>{body}")
