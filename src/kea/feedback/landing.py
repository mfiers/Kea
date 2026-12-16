"""The hub's own pages on the apex (https://<domain>/): a landing page for visitors and a page for a signed-in reader.

What it does: renders two self-contained HTML pages (no external resources; the only image is the Kea head the hub
serves at /kea-head.png) from plain data that hub.HubApp collects:

    visitor_page(hub_title, sign_in_url, public_rows)
        what Kea and the hub are, a large "Sign in with ORCID" button (when the hub has an ORCID client), the
        public projects as a table, and the reader's help (kea/help/*.md, the same text as on every site and GitHub).
    help_page(hub_title, domain, signed_in)
        the reader's help on its own (/help), readable without an account.
    reader_page(hub_title, person, rows, public_rows, sign_out_url)
        the reader's name and ORCID iD, a table of the projects they can open (their role there and what it may do,
        public or private, last published), the projects waiting for approval, the public projects where they have
        no role, and Sign out.

A row is a dict: title, url, name, public (bool), published ('YYYY-MM-DD' or ''), role ('' or an accounts.ROLES
name), pending (bool). Every value is escaped here.
"""
from __future__ import annotations

from kea import TAGLINE, __version__

import html

from kea.feedback import accounts

LOGO = "/kea-head.png"
GITHUB = "https://github.com/mfiers/Kea"


def help_section() -> str:
    """The reader's help (kea/help/*.md, verbatim: the same text as every site's Help, GitHub and the PDF); it opens
    with "What is Kea?" and the tagline."""
    from kea import help as kea_help
    toc = " ".join(f"<a href='#{kea_help.slug(title)}'>{_esc(title)}</a>" for title in help_titles())
    return (f"<section class='help' id='help'>" + kea_help.render(tag=kea_help.plain_tag)
            + f"<p class='toc'>Sections: {toc}</p></section>")


def help_titles() -> list[str]:
    """The ## headings of the help files, for the contents line."""
    import re
    from kea import help as kea_help
    return [match for name in kea_help.NAMES for match in re.findall(r"^## (.+)$", kea_help.text(name), flags=re.M)]

STYLE = """
:root{--navy:#1d2330;--fg:#1d2330;--muted:#5a6270;--line:#e1e4ea;--bg:#f6f7f9;--accent:#1f5fa8;--orcid:#a6ce39}
*{box-sizing:border-box}
body{margin:0;font:15px/1.55 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;color:var(--fg);background:var(--bg)}
a{color:var(--accent)}
.topbar{background:var(--navy);color:#fff;display:flex;align-items:center;gap:12px;padding:8px 18px;min-height:46px}
.topbar img{width:30px;height:30px}
.topbar .brand{font-weight:700;font-size:15px;color:#fff;text-decoration:none;display:flex;align-items:center;gap:10px}
.topbar .domain{color:#aab3c5;font-size:13px}
.topbar select.graphs{font:600 14px system-ui,sans-serif;color:#fff;background:#ffffff14;border:1px solid #4a5468;border-radius:6px;padding:4px 8px;max-width:min(260px,40vw);cursor:pointer}
.topbar select.graphs:hover,.topbar select.graphs:focus{background:#ffffff26}.topbar select.graphs option{color:#1b2230;background:#fff}
.topbar .version{color:#9aa3b2;font:500 11px/1 system-ui,sans-serif;border:1px solid #4a5468;border-radius:9px;padding:3px 7px;margin-left:10px;white-space:nowrap}
.topbar .right{margin-left:auto;display:flex;gap:14px;align-items:center;font-size:14px;min-width:0}
.topbar .right a{color:#fff}
.topbar .who{color:#d5dbe6;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
main{max-width:920px;margin:0 auto;padding:28px 18px 48px}
.hero{display:flex;gap:28px;align-items:flex-start;padding:18px 0 26px;border-bottom:1px solid var(--line);margin-bottom:26px}
.hero img{width:120px;height:120px;flex:0 0 auto;margin-top:2px}
.hero h1{font-size:30px;line-height:1.15;margin:0 0 10px;letter-spacing:-.01em}
.hero .links{font-size:14px;margin:12px 0 0;color:var(--muted)}
.help{margin-top:34px;padding-top:6px;border-top:1px solid var(--line)}main>.help:first-child{margin-top:0;padding-top:0;border-top:0}main>.help:first-child h2:first-child{margin-top:4px}
.help h2{font-size:20px;margin:30px 0 8px}.help h3{font-size:16px;margin:22px 0 6px}
.help p,.help li{max-width:75ch}.help li{margin:3px 0}
.help code{background:#eef0f4;padding:1px 4px;border-radius:4px;font-size:13px}
.help table td:first-child{white-space:nowrap}
.tag{display:inline-flex;align-items:center;gap:4px;color:#fff;font:700 12px system-ui,sans-serif;border-radius:11px;padding:1px 8px 1px 6px;white-space:nowrap}
.tag .ico{width:13px;height:13px}
.toc{font-size:14px;color:var(--muted)}.toc a{margin-right:12px;white-space:nowrap}
.hero p{margin:0 0 10px;max-width:60ch;color:#333a47}
.orcid-button{display:inline-flex;align-items:center;gap:12px;margin:10px 0 6px;padding:13px 22px;border-radius:9px;
background:var(--orcid);color:var(--navy);font-weight:700;font-size:17px;text-decoration:none;box-shadow:0 1px 3px #0002}
.orcid-button:hover{background:#97bd2f}
.orcid-id{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;background:#fff;color:var(--orcid);
font-size:12.5px;font-weight:800}
.note{font-size:13px;color:var(--muted);margin:4px 0 0}
h1.page{font-size:24px;margin:0 0 4px}
h2{font-size:17px;margin:30px 0 8px}
.person{color:var(--muted);margin:0 0 18px}
.notice{background:#fff7e0;border:1px solid #ecd48a;border-radius:8px;padding:10px 14px;margin:14px 0}
.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);border-radius:8px;font-size:14px}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);background:#fafbfc;font-weight:600}
tr:last-child td{border-bottom:0}
td .sub{display:block;font-size:12.5px;color:var(--muted);overflow-wrap:anywhere}
td.date{white-space:nowrap;color:#333a47}td .sub.date{margin-top:4px}.nowrap{white-space:nowrap}
.role{font-weight:700}
.pill{display:inline-block;font-size:12px;padding:1px 9px;border-radius:10px;border:1px solid var(--line);white-space:nowrap}
.pill.public{background:#e6f3e8;border-color:#a9d3b1;color:#1e5e22}
.pill.private{background:#eef0f4;color:#4a5160}
.pill.pending{background:#fff3cf;border-color:#ecd48a;color:#6d5300}
.empty{color:var(--muted);font-style:italic}
.waiting{max-width:62ch;margin:6vh auto 0;text-align:center}.waiting img{width:96px;height:96px;opacity:.9}
.waiting h1{font-size:26px;margin:14px 0 6px}.waiting .address{color:var(--muted);font-size:14px;margin:0 0 18px}
.waiting p{color:#333a47}.waiting .owner{text-align:left;background:#fff;border:1px solid var(--line);border-radius:8px;
padding:12px 16px;margin-top:26px;font-size:14px}.waiting .owner code{background:#eef0f4;padding:1px 4px;border-radius:4px;font-size:13px}
footer{color:var(--muted);font-size:12.5px;margin-top:36px}
@media (max-width:640px){
 .hero{flex-direction:column;align-items:flex-start;gap:14px}.hero img{width:84px;height:84px}.hero h1{font-size:25px}
 .topbar .domain{display:none}.topbar{gap:8px;padding:8px 12px}.topbar .version{margin-left:0}.topbar .right{gap:10px}.topbar .brand{white-space:nowrap}main{padding:20px 16px 40px}th,td{padding:8px 7px}table{font-size:13.5px}
 td .sub{font-size:12px}th{font-size:11px}
 .orcid-button{display:flex;justify-content:center}
}
@media (max-width:400px){.topbar .version{display:none}}
"""


def _esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def _page(title: str, hub_title: str, domain: str, right: str, body: str, home: str = "/", picker: str = "") -> str:
    """A hub page: the top bar (brand, an optional graph menu, the domain, the version, the links on the right), the
    body and the footer."""
    return (f"<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'><title>{_esc(title)}</title>"
            f"<link rel='icon' href='{_esc(home.rstrip('/'))}{LOGO}' type='image/png'><style>{STYLE}</style></head><body>"
            f"<header class='topbar'><a class='brand' href='{_esc(home)}'><img src='{_esc(home.rstrip('/'))}{LOGO}' alt=''>"
            f"{_esc(hub_title)}</a>{picker}"
            f"<span class='domain'>{_esc(domain)}</span><span class='version' title='This hub runs Kea {_esc(__version__)}'>"
            f"Kea {_esc(__version__)}</span><span class='right'>{right}</span></header>"
            f"<main>{body}<footer>Kea: {_esc(TAGLINE)} "
            f"<a href='{GITHUB}'>Kea on GitHub</a> · <a href='{GITHUB}#readme'>documentation</a> · "
            f"<a href='{_esc(home.rstrip('/'))}/help'>help</a></footer></main></body></html>")


def _orcid_button(url: str) -> str:
    return (f"<a class='orcid-button' href='{_esc(url)}'><span class='orcid-id' aria-hidden='true'>iD</span>"
            "Sign in with ORCID</a>")


def _access(row: dict) -> str:
    return "<span class='pill public'>public</span>" if row.get("public") else "<span class='pill private'>private</span>"


def _published(row: dict) -> str:
    return _esc(row["published"]) if row.get("published") else "<span class='empty'>not yet</span>"


def _project_cell(row: dict) -> str:
    archived = f" · archived on {_esc(row['archived'])}, read only" if row.get("archived") else ""
    return (f"<a href='{_esc(row['url'])}'>{_esc(row.get('title') or row['name'])}</a>"
            f"<span class='sub'>{_esc(row['url'].split('://', 1)[-1].rstrip('/'))}{archived}</span>")


def public_table(rows: list[dict], note: str = "") -> str:
    if not rows:
        return "<p class='empty'>No public projects on this hub.</p>"
    body = "".join(f"<tr><td>{_project_cell(row)}</td><td class='date'>{_published(row)}</td></tr>" for row in rows)
    return (f"{note}<div class='scroll'><table><thead><tr><th>Project</th><th>Last published</th></tr></thead>"
            f"<tbody>{body}</tbody></table></div>")


def visitor_page(hub_title: str, domain: str, sign_in_url: str | None, public_rows: list[dict]) -> str:
    """The apex for a visitor who is not signed in."""
    if sign_in_url:
        sign_in = (f"{_orcid_button(sign_in_url)}<p class='note'>One sign-in opens every project on this hub you "
                   "have a role in. A new ORCID iD waits for approval by the hub's administrator before it opens a "
                   "private project.</p>")
        right = f"<a href='#help'>Help</a><a href='{GITHUB}'>GitHub</a><a href='{_esc(sign_in_url)}'>Sign in</a>"
    else:
        sign_in = ("<p class='note'>This hub has no ORCID sign-in; every project asks for its own password. Open "
                   "the link to your project.</p>")
        right = f"<a href='#help'>Help</a><a href='{GITHUB}'>GitHub</a>"
    body = (f"<section class='hero'><img src='{LOGO}' alt='Kea, a mountain parrot'><div>"
            f"<h1>{_esc(hub_title)}</h1>"
            f"<p>{_esc(TAGLINE)}</p>"
            "<p>This hub hosts the sites of several research projects. Readers comment on any sentence; the project's "
            "agent folds the comments into a plan and works through it in review cycles.</p>"
            f"{sign_in}<p class='links'><a href='#help'>What is Kea?</a> · "
            f"<a href='{GITHUB}'>Kea on GitHub</a></p></div></section>"
            "<h2>Public projects</h2>" + public_table(public_rows) + help_section())
    return _page(hub_title, hub_title, domain, right, body)


def skills_page(hub_title: str, domain: str, signed_in: bool, apex: str, listing: list[dict], problem: str = "") -> str:
    """https://<domain>/skills (Kea 1.62): the skills that teach Claude to work with Kea, each with its version and its
    files, and how to install or update them. Readable without an account, like the skills' own update check."""
    apex = apex.rstrip("/")
    right = f"<a href='/'>{'Your graphs' if signed_in else 'Home'}</a><a href='/help'>Help</a><a href='{GITHUB}'>GitHub</a>"
    rows = "".join(
        f"<tr><td><b>{_esc(item.get('name'))}</b></td><td class='nowrap'>{_esc(item.get('version') or '?')}</td>"
        f"<td>{_esc(item.get('description'))}</td>"
        f"<td class='nowrap'><a href='/skills/{_esc(item.get('name'))}.zip'>zip</a> · "
        f"<a href='/skills/{_esc(item.get('name'))}/SKILL.md'>SKILL.md</a></td></tr>" for item in listing)
    table = (f"<div class='scroll'><table><thead><tr><th>Skill</th><th>Version</th><th>What it does</th><th>Files</th>"
             f"</tr></thead><tbody>{rows}</tbody></table></div>" if rows
             else f"<p class='empty'>No skill can be shown now{': ' + _esc(problem) if problem else ''}.</p>")
    first = _esc(listing[0]["name"]) if listing else "kea"
    body = (
        "<h1 class='page'>Skills</h1>"
        "<p class='person'>A skill teaches Claude how to work with Kea: the method toward sound hypotheses, when to use "
        "a survey, a probe or a test, how a dataset becomes readable for Kea, and how to ask for a run. Install it "
        "once; every conversation that uses Kea then follows it.</p>" + table +
        "<div class='help'><h2>Install or update</h2>"
        f"<p><b>claude.ai and the Claude app:</b> download the zip, then Settings → Capabilities → Skills: remove the "
        "old version and upload the zip (code execution must be on).</p>"
        f"<p><b>Claude Code:</b> <code>curl -fsSL {_esc(apex)}/skills/{first}.zip -o /tmp/{first}-skill.zip &amp;&amp; "
        f"unzip -o /tmp/{first}-skill.zip -d ~/.claude/skills/</code></p>"
        "<h2>Is mine the latest?</h2>"
        "<p>Each skill says its version at the top of its text. In a conversation that uses Kea, Claude compares it "
        "with the version Kea names and tells you once when a newer one is here. Scripts can read "
        f"<a href='/skills.json'>{_esc(apex)}/skills.json</a>: each skill's name, version and the SHA-256 of its "
        "files.</p>"
        "<p>The skills are kept up with Kea: a release that changes a tool or a way of working changes the skill and "
        "raises its version.</p></div>")
    return _page(f"Skills · {hub_title}", hub_title, domain, right, body)


def help_page(hub_title: str, domain: str, signed_in: bool) -> str:
    """https://<domain>/help: the reader's help on its own, readable without an account."""
    right = (f"<a href='/'>{'Your projects' if signed_in else 'Projects'}</a><a href='{GITHUB}'>GitHub</a>")
    body = help_section()
    return _page(f"Help · {hub_title}", hub_title, domain, right, body)


def _project_table(rows: list[dict]) -> str:
    body = []
    for row in rows:
        if row.get("pending"):
            role = ("<span class='pill pending'>pending approval</span><span class='sub'>you asked to open this "
                    "project; the hub's administrator has not given you a role yet</span>")
        else:
            role = (f"<span class='role'>{_esc(accounts.role_label(row['role']))}</span>"
                    f"<span class='sub'>{_esc(accounts.ROLE_TEXT.get(row['role'], ''))}</span>")
        body.append(f"<tr><td>{_project_cell(row)}</td><td>{role}</td><td>{_access(row)}"
                    + (f"<span class='sub date'>published <span class='nowrap'>{_esc(row['published'])}</span></span>"
                       if row.get("published") else "<span class='sub date'>not published yet</span>") + "</td></tr>")
    return ("<div class='scroll'><table><thead><tr><th>Project</th><th>Your role</th><th>Access</th></tr></thead>"
            f"<tbody>{''.join(body)}</tbody></table></div>")


def _kea2_table(rows: list[dict]) -> str:
    body = "".join(f"<tr><td><a href='{_esc(row['url'])}'>{_esc(row['title'])}</a><span class='sub'>Kea2 · "
                   f"{_esc(row['name'])}</span></td><td>{_esc(row['age'])}</td></tr>" for row in rows)
    return ("<div class='scroll'><table><thead><tr><th>Project</th><th>Last snapshot</th></tr></thead>"
            f"<tbody>{body}</tbody></table></div>")


def reader_page(hub_title: str, domain: str, person: dict, rows: list[dict], public_rows: list[dict],
                sign_out_url: str, kea2_rows: list[dict] | None = None, graph_rows: list[dict] | None = None) -> str:
    """The front page for a signed-in reader, or /archive (Kea 1.56): the Kea graphs the reader may open (graph_rows:
    {name, title, url, role}; Kea 1.57; with one, it is itself the front page), live projects, and the archive of
    earlier ones. person: {orcid, name, status}."""
    orcid = person.get("orcid", "")
    name = person.get("name") or orcid
    status = person.get("status", "")
    right = (f"<a href='/help'>Help</a><a href='{GITHUB}'>GitHub</a><span class='who'>{_esc(name)}</span>"
             f"<a href='{_esc(sign_out_url)}'>Sign out</a>")
    parts = [f"<h1 class='page'>{_esc(name)}</h1>",
             f"<p class='person'>ORCID iD <a href='https://orcid.org/{_esc(orcid)}'>{_esc(orcid)}</a>"
             f" · <a href='{_esc(sign_out_url)}'>Sign out</a> (of this hub and every project site)</p>"]
    if status == "blocked":
        parts.append("<p class='notice'>This ORCID iD may not use this hub. Public projects stay readable.</p>")
    elif status != "approved":
        parts.append("<p class='notice'>You have no access yet. Send your ORCID iD to the director of the graph you "
                     "work in (or the hub's administrator); once they add it, it appears here.</p>")
    if graph_rows:
        parts.append("<h2>Kea</h2>")
        parts.append("<div class='scroll'><table><thead><tr><th>Graph</th><th>Your role</th></tr></thead><tbody>"
                     + "".join(f"<tr><td><a href='{_esc(row['url'])}'>{_esc(row['title'])}</a></td>"
                               f"<td>{_esc(row['role'])}</td></tr>" for row in graph_rows)
                     + "</tbody></table></div>")
    live = [row for row in rows if not row.get("archived")]
    archived = [row for row in rows if row.get("archived")]
    archived_names = {row["name"] for row in archived}
    if live or not (rows or graph_rows):
        parts.append("<h2>Your projects</h2>")
        parts.append(_project_table(live) if live else "<p class='empty'>No project gives you a role yet.</p>")
    old_kea2 = [row for row in kea2_rows or [] if row["project"] in archived_names]
    live_kea2 = [row for row in kea2_rows or [] if row["project"] not in archived_names]
    if live_kea2:
        parts.append("<h2>Kea2 projects</h2>" + _kea2_table(live_kea2))
    if archived or old_kea2:
        parts.append("<h2>Archive</h2><p class='note' style='margin-bottom:8px'>Earlier projects, kept to read: their "
                     "pages and comments stay; nothing can be added.</p>")
        if archived:
            parts.append(_project_table(archived))
        if old_kea2:
            parts.append(_kea2_table(old_kea2))
    if public_rows:
        parts.append("<h2>Other public projects</h2>")
        parts.append(public_table(public_rows, "<p class='note' style='margin-bottom:8px'>Readable without a role; "
                                               "to comment, ask the hub's administrator for one.</p>"))
    return _page(f"{name} · {hub_title}", hub_title, domain, right, "".join(parts))


def unpublished_page(hub_title: str, home: str, address: str, title: str) -> str:
    """A project's address before its first publish: the hub knows the project, there is no site yet."""
    root = home.rstrip("/")
    body = (f"<section class='waiting'><img src='{_esc(root)}{LOGO}' alt=''>"
            f"<h1>{_esc(title)} is not published yet</h1><p class='address'>{_esc(address)}</p>"
            "<p>This project has a place on the hub, but its site has not been sent here yet. The pages appear at "
            "this address as soon as the project publishes; there is nothing to sign in to until then.</p>"
            f"<p><a href='{_esc(home)}'>Other projects on {_esc(hub_title)}</a> · <a href='{_esc(root)}/help'>What is "
            "Kea?</a></p>"
            "<div class='owner'><b>Setting up this project?</b> In the project folder: <code>remote:</code> in "
            "<code>kea.yaml</code> points at this hub, the project key goes in <code>.env</code> as "
            "<code>KEA_REMOTE_KEY</code>, then <code>kea build</code> and <code>kea publish</code>.</div></section>")
    return _page(f"{title} · not published yet", hub_title, address, "", body, home)

