"""Kea2 projects on the hub's web pages (Kea 1.45): the snapshot laid out for a person, and their actions as buttons.

The page opens with what needs the person: one card per decision (Go on a test, Agreed on a node), saying what the
decision means, with the read-back or the node laid out as sections and the buttons for it (each confirmed in a second
step). Below: the hypotheses, what the person did here or by voice and its outcome, and every node grouped by type.

The snapshot holds text written for voice; this module lays that text out (numbered read-back sections, tables,
warnings, fields, links) and falls back to the plain text for anything it does not recognise. Actions go into the
same queue as the voice link's (kea2link), and Kea2 checks each one again where the data is.
"""

from __future__ import annotations

import re
import time

from kea.feedback import accounts, kea2link
from kea.feedback.landing import _esc, _page

ACTION_ROLE = {"go": "pi", "agreed": "pi", "comment": "reviewer", "attention": "reviewer", "not_meant": "reviewer"}
TYPES = [("hypothesis", "Hypotheses"), ("test", "Tests"), ("result", "Results"), ("interpretation", "Interpretations"),
         ("survey", "Surveys"), ("probe", "Probes"), ("idea", "Ideas"), ("caveat", "Caveats"), ("premise", "Premises"),
         ("decision", "Decisions"), ("term", "Terms"), ("resource", "Resources")]
FORM_SECONDS = 12 * 3600

STYLE = """
.k2 h1.page{margin-bottom:2px}.k2 .lead{color:#333a47;max-width:70ch;margin:6px 0 0}
.k2 h2{font-size:18px;margin:34px 0 10px}.k2 h2 .count{color:var(--muted);font-weight:500}
.k2 .card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:0 0 16px}
.k2 .card.ask{border-left:5px solid var(--accent)}
.k2 .card h3{font-size:17px;margin:0 0 2px;line-height:1.35}.k2 .card h3 .id{color:var(--muted);font-weight:600;margin-right:6px}
.k2 .chip{display:inline-block;font:600 12px/1 system-ui,sans-serif;padding:4px 9px;border-radius:10px;margin:0 6px 6px 0;
background:#eef0f4;color:#4a5160;vertical-align:middle}
.k2 .chip.go{background:#e3edf9;color:#1f5fa8}.k2 .chip.agreed{background:#e6f3e8;color:#1e5e22}
.k2 .chip.wait{background:#fff3cf;color:#6d5300}.k2 .chip.bad{background:#fde8e8;color:#9b1c1c}
.k2 .what{background:#f6f7f9;border-radius:8px;padding:10px 12px;margin:10px 0 12px;font-size:14px;color:#333a47}
.k2 dl{margin:8px 0;display:grid;grid-template-columns:max-content 1fr;gap:6px 14px}
.k2 dt{font-weight:600;color:#4a5160;font-size:13.5px;padding-top:1px}.k2 dd{margin:0;max-width:75ch}
.k2 dd ul,.k2 .warn ul{margin:2px 0;padding-left:18px}.k2 dd li{margin:3px 0}
.k2 .fixed{color:#1e5e22;font-size:11.5px;font-weight:600;margin-left:4px;white-space:nowrap}
.k2 .example{border:1px dashed #b9c3d3;border-radius:8px;padding:10px 12px;margin:12px 0;font-size:14px}
.k2 .example b{display:block;font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin-bottom:3px}
.k2 .warn{background:#fff7e0;border:1px solid #ecd48a;border-radius:8px;padding:8px 12px;margin:12px 0;font-size:13.5px}
.k2 .small{font-size:13px;color:var(--muted)}.k2 code{background:#eef0f4;padding:1px 4px;border-radius:4px;font-size:12.5px}
.k2 table{margin:10px 0;font-size:13px}.k2 th,.k2 td{padding:6px 8px}
.k2 pre{white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.5 ui-monospace,Menlo,monospace;margin:6px 0}
.k2 .actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px;align-items:flex-start}
.k2 .actions details{flex:0 0 auto}.k2 .actions details[open]{flex:1 1 100%}
.k2 .actions summary{list-style:none;cursor:pointer;display:inline-block;padding:9px 16px;border-radius:8px;font-weight:600;
border:1px solid var(--line);background:#fff;font-size:14.5px}.k2 .actions summary::-webkit-details-marker{display:none}
.k2 .actions summary.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.k2 .actions form{margin-top:10px;background:#f6f7f9;border-radius:8px;padding:12px}
.k2 textarea{width:100%;min-height:64px;font:14px/1.4 system-ui,sans-serif;padding:8px;border:1px solid var(--line);border-radius:6px}
.k2 button{margin-top:8px;padding:9px 18px;border-radius:8px;border:0;background:var(--accent);color:#fff;font-weight:700;
font-size:14.5px;cursor:pointer}.k2 button.quiet{background:#4a5160}
.k2 .todo{background:#fff;border:1px solid var(--line);border-left:5px solid var(--accent);border-radius:10px;
padding:12px 16px;margin:16px 0 0;font-size:15px}.k2 .todo ol{margin:6px 0 0;padding-left:22px}.k2 .todo li{margin:4px 0}
.k2 .todo a{font-weight:600}
.k2 .banner{border-radius:8px;padding:10px 14px;margin:14px 0;background:#e6f3e8;border:1px solid #a9d3b1}
.k2 .banner.bad{background:#fde8e8;border-color:#f0b4b4}
.k2 details.node{background:#fff;border:1px solid var(--line);border-radius:8px;margin:6px 0;padding:8px 12px}
.k2 details.node>summary{cursor:pointer}.k2 details.node>summary .t{color:#333a47}
.k2 details.node>summary .id{font-weight:700;margin-right:6px}
.k2 details.howto{margin:12px 0 0;font-size:14px}.k2 details.howto summary{cursor:pointer;color:var(--accent)}
.k2 details.howto p{max-width:72ch;margin:6px 0}
@media (max-width:640px){.k2 dl{grid-template-columns:1fr;gap:2px}.k2 dd{margin-bottom:8px}.k2 .card{padding:14px}}
"""


# ---------------------------------------------------------------- reading the snapshot's text

def _inline(text: str, ids: set[str] | None = None) -> str:
    """Escaped text with `code` and links to the project's nodes."""
    out = _esc(text)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    if ids:
        out = re.sub(r"(?<![\w-])([A-Za-z]+\d+[a-z]?|idea\d+|probe\d+|term[A-Za-z0-9]+|res\d+)(?![\w-])",
                     lambda m: f"<a href='#n-{m.group(1)}'>{m.group(1)}</a>" if m.group(1) in ids else m.group(1), out)
    return out


def overview_sections(text: str) -> dict[str, list[tuple[str, str]]]:
    """'Needs you: 3\\n  T1: read back, waiting for Go …' → {'Needs you': [('T1', 'read back, waiting for Go')], …}."""
    sections: dict[str, list[tuple[str, str]]] = {}
    current = None
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        if not line.startswith(" "):
            current = line.split(":", 1)[0].strip()
            sections.setdefault(current, [])
            continue
        if current is not None:
            node, _, what = line.strip().partition(": ")
            sections[current].append((node, what))
    return sections


def need_kind(what: str) -> str:
    what = what.lower()
    if "waiting for go" in what:
        return "go"
    if "waiting for agreed" in what:
        return "agreed"
    if "failed" in what:
        return "failed"
    if "reconfirm" in what:
        return "reconfirm"
    return "other"


def _table(lines: list[str], ids: set[str]) -> str:
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in lines]
    rows = [row for row in rows if not all(re.fullmatch(r":?-{2,}:?", cell) for cell in row)]
    if not rows:
        return ""
    head, body = rows[0], rows[1:]
    return ("<div class='scroll'><table><thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in head) + "</tr></thead>"
            "<tbody>" + "".join("<tr>" + "".join(f"<td>{_inline(c, ids)}</td>" for c in row) + "</tr>" for row in body)
            + "</tbody></table></div>")


def _rivals(text: str, ids: set[str]) -> str:
    parts = re.split(r";\s+(?=[A-Za-z0-9]+-[\w-]+ \()", text)
    items = []
    for part in parts:
        match = re.match(r"^(\S+) \((.*)\):\s*(.*)$", part.strip())
        if match:
            items.append(f"<li><b>{_esc(match.group(1))}</b> {_inline(match.group(2), ids)} <span class='small'>Would "
                         f"show as: {_inline(match.group(3).rstrip('.'), ids)}</span></li>")
        else:
            items.append(f"<li>{_inline(part, ids)}</li>")
    return "<ul>" + "".join(items) + "</ul>"


def readback_html(text: str, ids: set[str]) -> str:
    """A test's read-back laid out: the numbered sections as a list of fields, its table, the made-up outcome and the
    warnings apart; anything else as paragraphs."""
    out = []
    for block in re.split(r"\n\s*\n", (text or "").strip()):
        lines = [line for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        if lines[0].startswith("Read-back for"):
            lines = lines[1:]
            if not lines:
                continue
        if re.match(r"^\d+\.\s", lines[0]):
            fields: list[list[str]] = []
            for line in lines:
                match = re.match(r"^\d+\.\s+([^:]{1,40}):\s*(.*)$", line)
                if match:
                    fields.append([match.group(1), match.group(2)])
                elif fields:
                    fields[-1][1] += " " + line.strip()
            out.append("<dl>" + "".join(
                f"<dt>{_esc(label)}</dt><dd>{_rivals(value, ids) if label.lower().startswith('rival') else _inline(value, ids)}</dd>"
                for label, value in fields) + "</dl>")
        elif lines[0].lstrip().startswith("|"):
            table = [line for line in lines if line.lstrip().startswith("|")]
            rest = [line for line in lines if not line.lstrip().startswith("|")]
            out.append(_table(table, ids) + "".join(f"<p class='small'>{_inline(line, ids)}</p>" for line in rest))
        elif lines[0].startswith("Warnings"):
            items = [line.lstrip("- ").strip() for line in lines[1:]]
            out.append("<div class='warn'><b>Warnings</b><ul>" + "".join(f"<li>{_inline(i, ids)}</li>" for i in items)
                       + "</ul></div>")
        elif lines[0].startswith("If it comes out"):
            out.append("<div class='example'><b>A made-up outcome, to check the rule</b>"
                       + _inline(" ".join(lines), ids) + "</div>")
        else:
            out.append("".join(f"<p class='small'>{_inline(line, ids)}</p>" for line in lines))
    return "".join(out)


def node_parts(text: str) -> dict:
    """A node's text (views.show) → header bits, fields [(name, value, fixed)], lists {name: [lines]}."""
    lines = (text or "").splitlines()
    header = lines[0] if lines else ""
    fields: list[tuple[str, str, bool]] = []
    lists: dict[str, list[str]] = {}
    current = None
    for line in lines[1:]:
        if not line.strip():
            current = None
            continue
        if line.startswith("(* ="):
            continue
        if line.startswith("  ") and current is not None:
            lists[current].append(line.strip())
            continue
        match = re.match(r"^([\w ]{1,40}?)(\s\*)?:\s?(.*)$", line)
        if match and not match.group(3):
            current = match.group(1)
            lists[current] = []
        elif match:
            current = None
            fields.append((match.group(1), match.group(3), bool(match.group(2))))
        elif fields:
            name, value, fixed = fields[-1]
            fields[-1] = (name, value + " " + line.strip(), fixed)
    bits = header.split(" · ")
    return {"header": header, "status": [b.strip() for b in bits[1:]], "fields": fields, "lists": lists}


def node_html(node: dict, ids: set[str]) -> str:
    parts = node_parts(node.get("text", ""))
    rows = []
    for name, value, fixed in parts["fields"]:
        shown = _inline(value, ids)
        if value.startswith("{") and value.endswith("}"):
            try:
                import json
                data = json.loads(value)
                shown = "<ul>" + "".join(f"<li>{_esc(k)}: {_esc(v)}</li>" for k, v in data.items()) + "</ul>"
            except ValueError:
                pass
        rows.append(f"<dt>{_esc(name)}{'<span class=fixed>fixed</span>' if fixed else ''}</dt><dd>{shown}</dd>")
    for name, items in parts["lists"].items():
        if name == "links":
            shown = "<ul>" + "".join(f"<li>{_inline(item.replace('_', ' '), ids)}</li>" for item in items) + "</ul>"
            rows.append(f"<dt>Linked</dt><dd>{shown}</dd>")
        else:
            rows.append(f"<dt>{_esc(name)}</dt><dd><ul>" + "".join(f"<li>{_inline(i, ids)}</li>" for i in items)
                        + "</ul></dd>")
    if not rows:
        return f"<pre>{_esc(node.get('text', ''))}</pre>"
    note = ("<p class='small'><span class='fixed'>fixed</span> = covered by a Go or an Agreed.</p>"
            if any(fixed for _, _, fixed in parts["fields"]) else "")
    return "<dl>" + "".join(rows) + "</dl>" + note


def _status_chips(node: dict) -> str:
    status = node_parts(node.get("text", ""))["status"]
    return "".join(f"<span class='chip'>{_esc(s)}</span>" for s in status[:3])


# ---------------------------------------------------------------- the person's actions

def form_token(hub_accounts, orcid: str, project: str, name: str) -> str:
    return hub_accounts.token("kea2form", FORM_SECONDS, orcid=orcid, project=project, name=name)


def can(role: str, kind: str) -> bool:
    return accounts.rank(role) >= accounts.rank(ACTION_ROLE.get(kind, "director"))


def act(hub, project: str, name: str, orcid: str, author: str, role: str, form: dict) -> tuple[bool, str]:
    """One button press: checks it and queues it for Kea2, like the voice link. Returns (queued, what to say)."""
    kind = str(form.get("kind") or "")
    if kind not in ACTION_ROLE:
        return False, f"unknown action {kind!r}"
    if not can(role, kind):
        return False, (f"your role in {project} is {accounts.role_label(role)}; "
                       f"{kind.replace('_', ' ')} needs {accounts.role_label(ACTION_ROLE[kind])}")
    state = kea2link.read_state(hub, project, name)
    person = kea2link.person_for(state, orcid, author)
    if not person:
        return False, f"{author} is not one of the people of {name}"
    node_id = str(form.get("node") or "")
    if node_id not in (state.get("nodes") or {}):
        return False, f"no node {node_id!r}"
    words = str(form.get("words") or "").strip()[:4000]
    if kind == "go":
        readback = (state.get("readbacks") or {}).get(node_id) or {}
        if not readback or str(form.get("hash") or "") != readback.get("hash"):
            return False, (f"{node_id} changed since you opened this page (its read-back, code or data). Nothing was "
                           "given; read it again below.")
        kea2link.queue_as(hub, project, name, author, orcid, "readback_heard", node=node_id, hash=readback["hash"],
                          via="web")
        action = kea2link.queue_as(hub, project, name, author, orcid, "go", node=node_id, hash=readback["hash"],
                                   words=words or "Go (on the hub's page)", via="web")
    else:
        if kind in ("comment", "not_meant", "attention") and not words:
            return False, "say in a few words what you mean; nothing was sent"
        action = kea2link.queue_as(hub, project, name, author, orcid, kind, node=node_id,
                                   words=words or "Agreed (on the hub's page)", via="web")
    label = {"go": "Go", "agreed": "Agreed", "comment": "Comment", "not_meant": "Not what I meant",
             "attention": "Attention"}[kind]
    return True, f"{label} on {node_id} sent ({action}). {kea2link.applied_when(state)}"


# ---------------------------------------------------------------- the page

def _form(token: str, kind: str, node_id: str, label: str, button: str, prompt: str, primary: bool = False,
          readback_hash: str = "", need_words: bool = False, what: str = "") -> str:
    words = (f"<textarea name='words' placeholder='{_esc(prompt)}'{' required' if need_words else ''}></textarea>"
             if prompt else "")
    return (f"<details><summary class='{'primary' if primary else ''}'>{_esc(label)}</summary>"
            f"<form method='post' action='act'>{_esc_hidden(token, kind, node_id, readback_hash)}"
            + (f"<p class='small' style='margin:0 0 6px'>{what}</p>" if what else "")
            + f"{words}<button type='submit' class='{'' if primary else 'quiet'}'>{_esc(button)}</button></form></details>")


def _esc_hidden(token: str, kind: str, node_id: str, readback_hash: str) -> str:
    fields = {"token": token, "kind": kind, "node": node_id}
    if readback_hash:
        fields["hash"] = readback_hash
    return "".join(f"<input type='hidden' name='{k}' value='{_esc(v)}'>" for k, v in fields.items())


def _waiting(actions: list[dict], node_id: str) -> dict | None:
    for action in actions:
        if action["node"] == node_id and action["status"] == "waiting" and action["type"] in ("go", "agreed"):
            return action
    return None


def need_card(data: dict, node_id: str, what: str, token: str, role: str, ids: set[str]) -> str:
    node = next((n for n in data["nodes"] if n["id"] == node_id), {"id": node_id, "title": "", "text": ""})
    kind = need_kind(what)
    chip = {"go": "<span class='chip go'>Your Go</span>", "agreed": "<span class='chip agreed'>Your Agreed</span>",
            "failed": "<span class='chip bad'>Failed</span>", "reconfirm": "<span class='chip wait'>Reconfirm</span>"}
    out = [f"<section class='card ask' id='need-{_esc(node_id)}'>{chip.get(kind, '')}"
           f"<h3><span class='id'>{_esc(node_id)}</span>{_esc(node.get('title'))}</h3>"]
    readback = data["readbacks"].get(node_id) if kind == "go" else None
    if kind == "go":
        out.append("<div class='what'><b>Should this test run exactly as written below?</b> Your Go fixes the "
                   "prediction and the rule before anyone sees the result. A reviewer then checks it, and it runs by "
                   "itself. The buttons are at the end of the card.</div>")
        out.append(readback_html((readback or {}).get("text", ""), ids) if readback else node_html(node, ids))
    elif kind == "agreed":
        out.append("<div class='what'><b>Does this stand?</b> Agreed says you read it and it says what the work "
                   "shows. The buttons are at the end of the card.</div>")
        out.append(node_html(node, ids))
    else:
        out.append(f"<div class='what'>{_esc(what)}</div>" + node_html(node, ids))
    pending = _waiting(data["actions"], node_id)
    buttons = []
    if pending:
        out.append(f"<p class='banner'>Your {_esc(pending['type'])} was sent ({_esc(pending['id'])}) and waits to be "
                   f"applied where the data is. {_esc(data['applied'])}</p>")
    elif kind in ("go", "agreed") and can(role, kind):
        if kind == "go":
            buttons.append(_form(token, "go", node_id, "Go…", f"Yes, Go on {node_id}", "Your words (optional)",
                                 primary=True, readback_hash=readback["hash"] if readback else "",
                                 what=f"Run {_esc(node_id)} as written above. A reviewer checks it first."))
        else:
            buttons.append(_form(token, "agreed", node_id, "Agreed…", f"Yes, {node_id} stands", "Your words (optional)",
                                 primary=True))
    if can(role, "not_meant") and not pending:
        buttons.append(_form(token, "not_meant", node_id, "Not what I meant…", "Send", "What is off?", need_words=True))
    if can(role, "comment"):
        buttons.append(_form(token, "comment", node_id, "Comment…", "Send comment", "Your comment for Claude",
                             need_words=True))
    if buttons:
        out.append("<div class='actions'>" + "".join(buttons) + "</div>")
    elif not pending:
        out.append(f"<p class='small'>Your role ({_esc(accounts.role_label(role))}) reads only.</p>")
    if readback:
        out.append(f"<p class='small'>Read-back {_esc(readback['hash'][:16])}: the code and data it names are "
                   "fingerprinted; if they change, this Go is refused and the read-back is shown again.</p>")
    out.append("</section>")
    return "".join(out)


def page(hub_title: str, domain: str, account_name: str, data: dict, token: str, role: str, sign_out_url: str,
         banner: tuple[bool, str] | None = None) -> str:
    ids = {node["id"] for node in data["nodes"]}
    sections = overview_sections(data["overview"])
    needs = sections.get("Needs you", [])
    right = (f"<a href='/'>Your projects</a><span class='who'>{_esc(account_name)}</span>"
             f"<a href='{_esc(sign_out_url)}'>Sign out</a>")
    out = [f"<style>{STYLE}</style><div class='k2'>",
           f"<h1 class='page'>{_esc(data['title'])}</h1>",
           f"<p class='person'>Kea2 project · {_esc(data['age'])}"
           + (f" · you are <b>{_esc(data['person'])}</b>" if data.get("person") else "") + "</p>"]
    if banner:
        out.append(f"<p class='banner{'' if banner[0] else ' bad'}'>{_esc(banner[1])}</p>")
    if data.get("stale"):
        out.append(f"<p class='notice'>The computer where the data is has not reported for {_esc(data['stale'])}. "
                   "This page shows the project as it was then; what you do here waits until it is back.</p>")
    out.append("<details class='howto'><summary>How a Kea2 project works</summary>"
               "<p>Claude writes ideas, hypotheses with their rivals, and tests. A test runs only after your <b>Go</b> "
               "on its read-back (what it predicts, the rule that decides, the data, the code), so its result was "
               "fixed before anyone saw it. An independent reviewer checks every test before it runs.</p>"
               "<p>Results come back labelled (decided before the data, decided after, or descriptive). Claude "
               "writes an interpretation; your <b>Agreed</b> says the reading stands. Not what I meant and comments "
               "go to Claude, who answers in its next session.</p></details>")
    verbs = {"go": "Go on", "agreed": "Agreed on", "failed": "A failed run:", "reconfirm": "Reconfirm"}
    titles = {node["id"]: node.get("title", "") for node in data["nodes"]}
    if needs:
        out.append(f"<div class='todo'><b>{len(needs)} decision{'s' if len(needs) != 1 else ''} wait for you</b><ol>"
                   + "".join(f"<li><a href='#need-{_esc(n)}'>{_esc(verbs.get(need_kind(w), 'Look at'))} {_esc(n)}</a>"
                             f" <span class='small'>{_esc(titles.get(n, ''))}</span></li>" for n, w in needs)
                   + "</ol></div>")
    out.append(f"<h2>Needs you <span class='count'>({len(needs)})</span></h2>")
    if needs:
        out += [need_card(data, node_id, what, token, role, ids) for node_id, what in needs]
    else:
        out.append("<p class='empty'>Nothing waits for you.</p>")
    running = sections.get("Running", [])
    if running:
        out.append("<h2>Running</h2><ul>" + "".join(f"<li><b>{_inline(n, ids)}</b> {_esc(w)}</li>" for n, w in running)
                   + "</ul>")
    hypotheses = [node for node in data["nodes"] if node.get("type") == "hypothesis"]
    if hypotheses:
        out.append("<h2>Hypotheses</h2>")
        for node in hypotheses:
            out.append(f"<section class='card' id='h-{_esc(node['id'])}'>{_status_chips(node)}"
                       f"<h3><span class='id'>{_esc(node['id'])}</span>{_esc(node.get('title'))}</h3>"
                       f"{node_html(node, ids)}</section>")
    if data["actions"]:
        rows = "".join(f"<tr><td class='nowrap'>{_esc(time.strftime('%d %b %H:%M', time.localtime(a['ts'] or 0)))}</td>"
                       f"<td>{_esc(a['type'].replace('_', ' '))} {_inline(a['node'], ids)}<span class='sub'>"
                       f"{_esc(a['author'])}{' (web)' if a.get('via') == 'web' else ''}</span></td>"
                       f"<td><span class='chip {'agreed' if a['status'] == 'done' else 'bad' if a['status'] == 'refused' else 'wait'}'>"
                       f"{_esc(a['status'])}</span><span class='sub'>{_esc(a['text'])}</span></td></tr>"
                       for a in data["actions"] if a["type"] != "readback_heard")
        out.append("<h2>What you did</h2><div class='scroll'><table><thead><tr><th>When</th><th>Action</th>"
                   f"<th>Outcome</th></tr></thead><tbody>{rows}</tbody></table></div>")
    out.append(f"<h2>Everything in the project <span class='count'>({len(data['nodes'])})</span></h2>")
    known = {kind for kind, _ in TYPES}
    groups = TYPES + [(kind, kind.title()) for kind in sorted({n.get("type", "") for n in data["nodes"]} - known)]
    for kind, heading in groups:
        members = [node for node in data["nodes"] if node.get("type") == kind]
        if not members:
            continue
        out.append(f"<h3 style='font-size:15px;margin:18px 0 4px'>{_esc(heading)} <span class='small'>"
                   f"({len(members)})</span></h3>")
        for node in members:
            readback = data["readbacks"].get(node["id"])
            body = node_html(node, ids) + (
                f"<details class='howto'><summary>Its read-back</summary>{readback_html(readback['text'], ids)}</details>"
                if readback else "")
            out.append(f"<details class='node' id='n-{_esc(node['id'])}'><summary><span class='id'>{_esc(node['id'])}"
                       f"</span><span class='t'>{_esc(node.get('title'))}</span> {_status_chips(node)}</summary>"
                       f"{body}</details>")
    new = sections.get("New since you last looked", [])
    if new:
        out.append(f"<details class='howto'><summary>Recent changes ({len(new)})</summary><ul>"
                   + "".join(f"<li>{_inline(n, ids)}: {_esc(w)}</li>" for n, w in new) + "</ul></details>")
    out.append("</div>")
    body = "".join(out).replace("action='act'", f"action='/kea2/{_esc(data['project'])}/{_esc(data['name'])}/act'")
    return _page(f"{data['title']} · {hub_title}", hub_title, domain, right, body)
