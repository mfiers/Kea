"""Kea2 projects on the hub: a snapshot to read by voice, and a queue of the person's actions (Kea 1.43).

Kea2 (/data/1/users/mark/kea2) keeps its graph where the data is. Its sync process (``kea2 hub watch``) sends
the hub a speakable snapshot (what needs the person, the claims, each node as text, each test's read-back with
its hash) and pulls the actions people took through their MCP link (Go, Agreed, a comment, a flag, a
reconfirmation, starting a run), applies them as that person's actions and posts the outcome back.

On the hub, a Kea2 project lives inside a hub project (its key authenticates the sync), in
``<project>/feedback/kea2/<name>/``: ``state.json`` (the latest snapshot), ``actions.jsonl`` (queued actions)
and ``answers.jsonl`` (their outcomes). The hub interprets nothing: Kea2 checks every action again (a Go must
name the read-back hash that is current where the data is).
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
STATE_LIMIT = 8 * 1024 * 1024
ACTION_TYPES = ("readback_heard", "go", "agreed", "comment", "attention", "not_meant", "reconfirm", "run", "seen")
STALE_SECONDS = 180
_lock = threading.Lock()


class Refusal(ValueError):
    """Said back to the person (MCP) or the agent (HTTP 400)."""


def folder(hub, project: str, name: str) -> Path:
    if not NAME.match(name or ""):
        raise Refusal(f"not a Kea2 project name: {name!r}")
    return hub.feedback(project) / "kea2" / name


def names(hub, project: str) -> list[str]:
    base = hub.feedback(project) / "kea2"
    return sorted(p.name for p in base.glob("*") if (p / "state.json").exists()) if base.is_dir() else []


def read_state(hub, project: str, name: str) -> dict:
    try:
        return json.loads((folder(hub, project, name) / "state.json").read_text())
    except (OSError, ValueError):
        raise Refusal(f"{project}/{name} has sent no snapshot yet") from None


def _lines(path: Path) -> list[dict]:
    try:
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    except OSError:
        return []


def _private_folder(path: Path) -> None:
    """Create a Kea2 folder (and feedback/kea2 above it) readable by the hub's user only, like the rest of a project."""
    for folder_path in (path.parent, path):
        folder_path.mkdir(parents=True, exist_ok=True)
        os.chmod(folder_path, 0o700)


def _append(path: Path, entry: dict) -> None:
    _private_folder(path.parent)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(descriptor, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")


# ---------------------------------------------------------------- the agent's side (project key)

def agent_call(hub, project: str, action: str, method: str, body: dict | None, query: dict) -> dict:
    """``/p/<project>/hub/kea2/<action>``: state (POST), actions (GET ?name=&from=), answer (POST)."""
    if action == "state" and method == "POST":
        name = str((body or {}).get("name", ""))
        state = (body or {}).get("state")
        if not isinstance(state, dict):
            raise Refusal("state must be an object")
        text = json.dumps(state)
        if len(text) > STATE_LIMIT:
            raise Refusal(f"the snapshot is {len(text) // 1024} kB; at most {STATE_LIMIT // 1024} kB")
        path = folder(hub, project, name) / "state.json"
        _private_folder(path.parent)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps({**state, "received": time.time()}))
        os.chmod(temporary, 0o600)
        temporary.replace(path)
        return {"ok": True}
    if action == "actions" and method == "GET":
        name = str(query.get("name", ""))
        start = int(query.get("from", 0) or 0)
        actions = _lines(folder(hub, project, name) / "actions.jsonl")
        return {"actions": actions[start:], "next": len(actions)}
    if action == "answer" and method == "POST":
        name = str((body or {}).get("name", ""))
        answer = {"id": str((body or {}).get("id", "")), "ok": bool((body or {}).get("ok")),
                  "text": str((body or {}).get("text", ""))[:4000], "ts": time.time()}
        if not answer["id"]:
            raise Refusal("an answer names the action id")
        with _lock:
            _append(folder(hub, project, name) / "answers.jsonl", answer)
        return {"ok": True}
    raise Refusal(f"no kea2 action {method} {action}")


# ---------------------------------------------------------------- the person's side (MCP link)

TOOLS = [
    {"name": "kea2_projects", "description": "The Kea2 projects this link can open (Kea2: ideas, hypotheses, tests, "
     "results and interpretations, run where the data is), with how fresh each one's snapshot is. Start here for Kea2.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "kea2_overview", "description": "A Kea2 project now: what needs the person (Go, Agreed, failed runs, "
     "changes to reconfirm), what is running, what is new, the claims with their tests and results, and the outcome "
     "of actions taken by voice.", "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}},
                                                     "required": ["project"]}},
    {"name": "kea2_get", "description": "One Kea2 node in full (H1, T2, R3, I1, idea4, or words from its title): its "
     "fields, marks, results with label and data use, reviews and runs. Read it before discussing it.",
     "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}, "node": {"type": "string"}},
                     "required": ["project", "node"]}},
    {"name": "kea2_readback", "description": "The read-back of a test before Go: prediction, rule, data, rivals, a "
     "made-up outcome, the code it runs, warnings. Read it out UNCHANGED and in full, then ask the question it ends "
     "with. It returns the read-back's hash, which kea2_go needs.",
     "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}, "test": {"type": "string"}},
                     "required": ["project", "test"]}},
    {"name": "kea2_go", "description": "Go on a test, as the person this link belongs to: run it as read back. Only "
     "after kea2_readback was read out and the person said go. Pass the read-back's hash and the person's own words. "
     "Go starts a contrarian review, then the run. Call with confirmed=false first, say what will happen, then "
     "confirmed=true after a yes.",
     "inputSchema": {"type": "object", "properties": {
         "project": {"type": "string"}, "test": {"type": "string"}, "readback_hash": {"type": "string"},
         "words": {"type": "string", "description": "what the person said"},
         "confirmed": {"type": "boolean", "default": False}}, "required": ["project", "test", "readback_hash", "words"]}},
    {"name": "kea2_agree", "description": "Agreed on a node (a result's numbers stand, an interpretation's reading "
     "stands, a premise or decision holds), as the person. Only when the person says so; read the node first. "
     "Call with confirmed=false first, then confirmed=true after a yes.",
     "inputSchema": {"type": "object", "properties": {
         "project": {"type": "string"}, "node": {"type": "string"}, "words": {"type": "string"},
         "confirmed": {"type": "boolean", "default": False}}, "required": ["project", "node", "words"]}},
    {"name": "kea2_comment", "description": "A comment on a node, in the person's own words; Claude reads it at the "
     "start of its next session. Read the text back before sending.",
     "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}, "node": {"type": "string"},
                                                      "text": {"type": "string"}},
                     "required": ["project", "node", "text"]}},
    {"name": "kea2_flag", "description": "Flag a node: attention (look at this) or not_meant (this is not what I "
     "meant), with the person's words on what is off.",
     "inputSchema": {"type": "object", "properties": {
         "project": {"type": "string"}, "node": {"type": "string"},
         "kind": {"type": "string", "enum": ["attention", "not_meant"]}, "words": {"type": "string"}},
         "required": ["project", "node", "kind", "words"]}},
    {"name": "kea2_reconfirm", "description": "Reconfirm after a change: the node named changed, and what relies on "
     "it still stands, because of the person's words. Only when the person says so. confirmed=false first.",
     "inputSchema": {"type": "object", "properties": {
         "project": {"type": "string"}, "changed": {"type": "string"}, "because": {"type": "string"},
         "confirmed": {"type": "boolean", "default": False}}, "required": ["project", "changed", "because"]}},
    {"name": "kea2_run", "description": "Start a run of a test, survey or probe now, as the person (for instance "
     "without waiting for the review). Only when the person asks. confirmed=false first.",
     "inputSchema": {"type": "object", "properties": {
         "project": {"type": "string"}, "node": {"type": "string"}, "words": {"type": "string"},
         "confirmed": {"type": "boolean", "default": False}}, "required": ["project", "node", "words"]}},
    {"name": "kea2_seen", "description": "Mark everything new in a Kea2 project as seen by the person (after "
     "going through it).", "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}},
                                           "required": ["project"]}},
]
WRITE_TOOLS = ("kea2_readback", "kea2_go", "kea2_agree", "kea2_comment", "kea2_flag", "kea2_reconfirm", "kea2_run",
               "kea2_seen")
INSTRUCTIONS = (
    " Kea2 projects (kea2_* tools; archived ones read only) are ideas, hypotheses with rivals, tests, results and interpretations; nodes are "
    "named H1, T2, R3, I1. Go on a test is the person's: read the test back with kea2_readback, unchanged and in "
    "full, hear go, then kea2_go with the read-back's hash and their words. Agreed and reconfirm likewise only on "
    "their word. Actions are applied where the data is within about a minute; kea2_overview reports their outcome.")


def _resolve(server, wanted: str) -> tuple[str, str]:
    """'trajectories2' or 'kea/trajectories2' → (hub project, Kea2 name), among the projects the link can open."""
    wanted = (wanted or "").strip()
    if "/" in wanted:
        project, name = wanted.split("/", 1)
        if project not in server.projects():
            raise Refusal(f"this link cannot open {project!r}")
        if name not in names(server.hub, project):
            raise Refusal(f"no Kea2 project {name!r} in {project}")
        return project, name
    found = [(p, n) for p in server.projects() for n in names(server.hub, p) if n == wanted]
    if not found:
        known = [f"{n}" for p in server.projects() for n in names(server.hub, p)]
        raise Refusal(f"no Kea2 project {wanted!r}; open: {', '.join(known) or 'none'}")
    return found[0]


def _age(state: dict) -> str:
    seconds = time.time() - float(state.get("received") or 0)
    if seconds < 90:
        return "synced just now"
    return f"last synced {seconds / 60:.0f} minutes ago" + (
        " (the sync where the data is may be down: actions wait until it is back)" if seconds > STALE_SECONDS else "")


def _person(server, state: dict) -> str:
    """The Kea2 person this link belongs to, by ORCID or by name (the snapshot's people map)."""
    people = state.get("people_map") or {}
    orcid = server.link.get("orcid") or ""
    if orcid and orcid in people:
        return people[orcid]
    author = server.author()
    for key in (author, author.lower(), (author.split() or [""])[0].lower()):
        if key in people:
            return people[key]
    first = (author.split() or [""])[0].lower()
    return first if first in (state.get("people") or []) else ""


def _node(state: dict, wanted: str) -> dict:
    nodes = state.get("nodes") or {}
    key = (wanted or "").strip()
    if key in nodes:
        return nodes[key]
    lower = {k.lower(): v for k, v in nodes.items()}
    if key.lower() in lower:
        return lower[key.lower()]
    words = [w for w in re.split(r"\W+", key.lower()) if w]
    hits = [n for n in nodes.values() if words and all(w in n.get("title", "").lower() for w in words)]
    if len(hits) == 1:
        return hits[0]
    if hits:
        raise Refusal("several nodes match: " + "; ".join(f"{n['id']} {n['title']}" for n in hits[:8]))
    raise Refusal(f"no node {wanted!r}")


def queue_as(hub, project: str, name: str, author: str, author_id: str, kind: str, link: str = "",
             **fields) -> str:
    """Append one action for Kea2 to apply as this person's; returns its id."""
    if kind not in ACTION_TYPES:
        raise Refusal(f"unknown action {kind}")
    if archived_on := hub.archived_on(project):
        raise Refusal(f"{name} is archived (since {archived_on}): it can be read, not changed")
    path = folder(hub, project, name) / "actions.jsonl"
    with _lock:
        count = len(_lines(path))
        action = {"id": f"a{count + 1}", "type": kind, "ts": time.time(), "author": author, "author_id": author_id,
                  "link": link, **{k: v for k, v in fields.items() if v not in (None, "")}}
        _append(path, action)
    return action["id"]


def _queue(server, project: str, name: str, kind: str, **fields) -> str:
    return queue_as(server.hub, project, name, server.author(), server.link.get("orcid") or "", kind,
                    link=server.link.get("id", ""), **fields)


def applied_when(state: dict) -> str:
    """When a queued action takes effect, for the person."""
    seconds = time.time() - float(state.get("received") or 0)
    if seconds > STALE_SECONDS:
        return (f"The computer where the data is last reported {_ago(seconds)} ago, so it waits until that is back; "
                "nothing is lost.")
    return "It is applied where the data is within about a minute; this page shows the outcome."


def _ago(seconds: float) -> str:
    if seconds < 5400:
        return f"{seconds / 60:.0f} minutes"
    if seconds < 172800:
        return f"{seconds / 3600:.0f} hours"
    return f"{seconds / 86400:.0f} days"


def _answers(hub, project: str, name: str) -> dict:
    return {a["id"]: a for a in _lines(folder(hub, project, name) / "answers.jsonl")}


def _writer(server, args: dict, need: str = "pi") -> tuple[str, str, dict, str]:
    if not server.link.get("sign"):
        raise Refusal("this link reads only; acting needs a link made with --sign")
    project, name = _resolve(server, str(args.get("project") or ""))
    from kea.feedback import accounts
    if accounts.rank(server.role(project)) < accounts.rank(need):
        raise Refusal(f"your role in {project} is {accounts.role_label(server.role(project))}; this needs "
                      f"{accounts.role_label(need)}")
    state = read_state(server.hub, project, name)
    person = _person(server, state)
    if not person:
        raise Refusal(f"{server.author()} is not one of the people of {name} ({', '.join(state.get('people') or [])})")
    return project, name, state, person


def _queued(server, project, name, state, action_id: str, what: str) -> str:
    return (f"{what}: queued as {action_id}. Kea2 applies it where the data is ({_age(state)}); kea2_overview "
            f"tells the outcome.")


def call(server, tool: str, args: dict) -> str:
    """Run one kea2_* tool for the MCP server (mcp.Server) of a link."""
    hub = server.hub
    if tool == "kea2_projects":
        lines = []
        for project in server.projects():
            for name in names(hub, project):
                state = read_state(hub, project, name)
                lines.append(f"{name} ({project}): {state.get('title') or name}; {_age(state)}")
        return "\n".join(lines) or "No Kea2 project on this hub yet."
    project, name = _resolve(server, str(args.get("project") or ""))
    state = read_state(hub, project, name)
    if tool == "kea2_overview":
        person = _person(server, state)
        overview = (state.get("overview") or {}).get(person) or (state.get("overview") or {}).get("", "")
        answers = _answers(hub, project, name)
        recent = [a for a in _lines(folder(hub, project, name) / "actions.jsonl")[-8:]]
        done = []
        for action in recent:
            answer = answers.get(action["id"])
            status = (("done: " if answer["ok"] else "refused: ") + answer["text"]) if answer else "waiting"
            done.append(f"- {action['id']} {action['type']} {action.get('node', '')} by {action.get('author')}: "
                        f"{status}")
        return (f"{state.get('title') or name} ({_age(state)}).\n{overview}\n\n{state.get('claims', '')}"
                + ("\n\nActions by voice:\n" + "\n".join(done) if done else ""))
    if tool == "kea2_get":
        return _node(state, str(args.get("node") or "")).get("text", "")
    if tool == "kea2_readback":
        project, name, state, person = _writer(server, args, "reviewer")
        node = _node(state, str(args.get("test") or ""))
        readback = (state.get("readbacks") or {}).get(node["id"])
        if not readback:
            raise Refusal(f"{node['id']} is not a test with a read-back")
        _queue(server, project, name, "readback_heard", node=node["id"], hash=readback["hash"])
        return f"{readback['text']}\n\n(read-back hash for kea2_go: {readback['hash']})"
    if tool == "kea2_go":
        project, name, state, person = _writer(server, args)
        node = _node(state, str(args.get("test") or ""))
        readback = (state.get("readbacks") or {}).get(node["id"]) or {}
        if str(args.get("readback_hash") or "") != readback.get("hash"):
            raise Refusal(f"Not given: {node['id']}, its code or its data changed since that read-back. Read it "
                          f"back again with kea2_readback.")
        if not args.get("confirmed"):
            return (f"Go on {node['id']} ({node['title']}) by {person}, as read back: a contrarian review of the "
                    f"test and its code runs first, then the run starts by itself. Say yes to give it.")
        action = _queue(server, project, name, "go", node=node["id"], hash=readback["hash"],
                        words=str(args.get("words") or ""))
        return _queued(server, project, name, state, action, f"Go on {node['id']}")
    if tool in ("kea2_agree", "kea2_reconfirm", "kea2_run"):
        project, name, state, person = _writer(server, args)
        key = "changed" if tool == "kea2_reconfirm" else "node"
        node = _node(state, str(args.get(key) or ""))
        words = str(args.get("because") or args.get("words") or "")
        what = {"kea2_agree": f"Agreed on {node['id']} ({node['title']}) by {person}",
                "kea2_reconfirm": f"{node['id']} changed; {person} reconfirms what relies on it, because: {words}",
                "kea2_run": f"Start a run of {node['id']} ({node['title']}) now, by {person}"}[tool]
        if not args.get("confirmed"):
            return what + ". Say yes to do it."
        kind = {"kea2_agree": "agreed", "kea2_reconfirm": "reconfirm", "kea2_run": "run"}[tool]
        return _queued(server, project, name, state, _queue(server, project, name, kind, node=node["id"],
                                                            words=words), what)
    if tool == "kea2_comment":
        project, name, state, person = _writer(server, args, "reviewer")
        node = _node(state, str(args.get("node") or ""))
        text = str(args.get("text") or "").strip()
        if not text:
            raise Refusal("a comment needs its text")
        return _queued(server, project, name, state, _queue(server, project, name, "comment", node=node["id"],
                                                            words=text), f"Comment on {node['id']}")
    if tool == "kea2_flag":
        project, name, state, person = _writer(server, args, "reviewer")
        node = _node(state, str(args.get("node") or ""))
        kind = str(args.get("kind") or "")
        if kind not in ("attention", "not_meant"):
            raise Refusal("kind is attention or not_meant")
        return _queued(server, project, name, state, _queue(server, project, name, kind, node=node["id"],
                                                            words=str(args.get("words") or "")),
                       f"{kind.replace('_', ' ')} on {node['id']}")
    if tool == "kea2_seen":
        project, name, state, person = _writer(server, args, "reviewer")
        return _queued(server, project, name, state, _queue(server, project, name, "seen"), "Seen")
    raise Refusal(f"unknown tool {tool}")


# ---------------------------------------------------------------- the older tools (a chat that started before 1.43)

LEGACY_TOOLS = ("overview", "get_page", "search", "comment", "sign_page")


def is_kea2(server, project: str) -> bool:
    """A project argument that names a Kea2 project rather than one of the hub's projects."""
    project = (project or "").strip()
    if not project or project in server.hub.names():
        return False
    try:
        _resolve(server, project)
        return True
    except Refusal:
        return False


def project_lines(server) -> list[str]:
    """For list_projects: the Kea2 projects, so a chat that only has the older tools still finds them."""
    lines = []
    for project in server.projects():
        for name in names(server.hub, project):
            state = read_state(server.hub, project, name)
            if archived_on := server.hub.archived_on(project):
                lines.append(f"{name}: Kea2 project, {state.get('title') or name}, archived on {archived_on} (read "
                             f"only: overview, get_page, search with project {name})")
                continue
            lines.append(f"{name}: Kea2 project, {state.get('title') or name} ({_age(state)}); use overview, get_page "
                         f"(a test gives its read-back), search, comment and sign_page (Go on a test, Agreed on "
                         f"anything else) with project {name}")
    return lines


def legacy(server, tool: str, args: dict) -> str:
    """The Kea 1.42 tools on a Kea2 project: a chat whose tool list predates kea2_* can still read and act.

    overview → kea2_overview; get_page → the node (a test: its read-back first, with the hash as its version);
    search → nodes whose id or title holds the words; comment → kea2_comment; sign_page → Go on a test (the
    version must be the read-back hash) or Agreed on any other node, with confirmed=false first."""
    project = str(args.get("project") or "")
    if tool == "overview":
        return call(server, "kea2_overview", {"project": project})
    if tool == "get_page":
        state = read_state(server.hub, *_resolve(server, project))
        node = _node(state, str(args.get("page") or ""))
        readback = (state.get("readbacks") or {}).get(node["id"])
        if not readback:
            return node.get("text", "") + "\n(Version: none; sign_page on it means Agreed, version any.)"
        if server.link.get("sign"):
            heard = call(server, "kea2_readback", {"project": project, "test": node["id"]})
        else:
            heard = readback["text"]
        return (f"{heard}\n\nVersion (for sign_page, which gives Go on this test): {readback['hash']}\n\n"
                f"The test in full:\n{node.get('text', '')}")
    if tool == "search":
        state = read_state(server.hub, *_resolve(server, project))
        words = [w for w in re.split(r"\W+", str(args.get("query") or "").lower()) if w]
        hits = [n for n in (state.get("nodes") or {}).values()
                if words and all(w in (n["id"] + " " + n.get("title", "")).lower() for w in words)]
        return "\n".join(f"{n['id']} ({n.get('type')}): {n.get('title')}" for n in hits[:30]) or "nothing found"
    if tool == "comment":
        return call(server, "kea2_comment", {"project": project, "node": args.get("page"), "text": args.get("text")})
    if tool == "sign_page":
        state = read_state(server.hub, *_resolve(server, project))
        node = _node(state, str(args.get("page") or ""))
        words = "yes (by voice, sign_page)"
        if (state.get("readbacks") or {}).get(node["id"]):
            return call(server, "kea2_go", {"project": project, "test": node["id"], "readback_hash": args.get("version"),
                                            "words": words, "confirmed": bool(args.get("confirmed"))})
        return call(server, "kea2_agree", {"project": project, "node": node["id"], "words": words,
                                           "confirmed": bool(args.get("confirmed"))})
    raise Refusal(f"{tool} does not apply to a Kea2 project")


# ---------------------------------------------------------------- the hub's web page (Kea 1.44)

def person_for(state: dict, orcid: str, name: str) -> str:
    """The Kea2 person of a signed-in account, by ORCID or by name."""
    people = state.get("people_map") or {}
    for key in (orcid, name, name.lower(), (name.split() or [""])[0].lower()):
        if key and key in people:
            return people[key]
    first = (name.split() or [""])[0].lower()
    return first if first in (state.get("people") or []) else ""


def page_data(hub, project: str, name: str, orcid: str, account_name: str) -> dict:
    """What the hub's page for a Kea2 project shows: the overview for this person, read-backs, claims, actions, nodes."""
    state = read_state(hub, project, name)
    person = person_for(state, orcid, account_name)
    overview = (state.get("overview") or {}).get(person) or (state.get("overview") or {}).get("", "")
    answers = _answers(hub, project, name)
    actions = []
    for action in _lines(folder(hub, project, name) / "actions.jsonl")[-20:]:
        answer = answers.get(action["id"])
        actions.append({"id": action["id"], "type": action["type"], "node": action.get("node", ""),
                        "author": action.get("author", ""), "ts": action.get("ts", 0), "via": action.get("via", ""),
                        "status": ("done" if answer["ok"] else "refused") if answer else "waiting",
                        "text": answer["text"] if answer else ""})
    order = {"hypothesis": 0, "test": 1, "result": 2, "interpretation": 3}
    nodes = sorted((state.get("nodes") or {}).values(),
                   key=lambda n: (order.get(n.get("type"), 9), n.get("type", ""),
                                  [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", n["id"])]))
    seconds = time.time() - float(state.get("received") or 0)
    return {"project": project, "name": name, "title": state.get("title") or name, "age": _age(state),
            "stale": _ago(seconds) if seconds > STALE_SECONDS else "", "applied": applied_when(state),
            "person": person, "overview": overview, "claims": state.get("claims", ""),
            "readbacks": state.get("readbacks") or {}, "nodes": nodes, "actions": list(reversed(actions))}


def rows_for(hub, projects: list[str]) -> list[dict]:
    """The Kea2 projects inside the hub projects given, for the hub's front page."""
    rows = []
    for project in projects:
        for name in names(hub, project):
            try:
                state = read_state(hub, project, name)
            except Refusal:
                continue
            rows.append({"project": project, "name": name, "title": state.get("title") or name, "age": _age(state),
                         "url": f"/kea2/{project}/{name}"})
    return rows
