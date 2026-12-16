"""Kea3 through the hub's MCP link (Kea 1.46): calls forwarded live to Kea3 where the data is.

Kea3 (/data/1/users/mark/kea3) is a research graph you talk to. It runs on the data machine and serves its tools
as stateless JSON MCP over HTTP behind a bearer token (``kea3 mcp --http``), reachable from the hub over the
Nebula mesh. The hub offers those tools on each person's MCP link as ``kea3_<tool>``, forwards every call and
passes the answer back. It interprets nothing; it only decides who may use Kea3 and fills in who is speaking.

Configuration: ``<hub folder>/kea3.yaml`` (mode 600), written by the hub's administrator. Several graphs (Kea 1.57),
each served by its own Kea3 service (one store each), each at ``https://<name>.<project_domain>/`` (Kea 1.58;
``<url>/g/<name>/`` without project_domain)::

    graphs:
      fiers:                              # the graph's name, in its address (lower case, digits, -)
        url: http://10.42.0.3:8733/mcp     # Kea3's MCP address on the Nebula mesh
        token_file: /path/to/kea3-token     # mode 600; the token travels only by scp, never by chat
        title: Fiers lab
      other:
        url: http://10.42.0.3:8734/mcp
        token_file: /path/to/other-token
        title: Another group

Who may open a graph is set per ORCID iD (accounts.py ``graphs``; the graph's Access page or
``kea hub users role <orcid> <role> --graph <name>``): auditor reads, reviewer also rates and leaves notes, PI also
works in it by chat (Kea3's writing tools), director also decides who has access. A graph may keep the rule of
Kea 1.46-1.56, ``project`` and ``role``: anyone with at least that role on that hub project has the same role on the
graph unless given one of their own. The file of Kea 1.46-1.56 (``url``, ``token_file``, ``project``, ``role``,
``title`` at the top, one graph) still works: that graph is named by ``name`` there, else ``lab``.

Without the file the hub offers no Kea3 tools. A link that reads only gets Kea3's reading tools; a reviewer's link also react and save_conversation.

The graph page (``/kea3``, kea3web.py, Kea 1.47; reading view 1.49) reads Kea3's whole graph from ``GET /graph.json``
next to the MCP address (or ``graph_url``), with the same token, and sends a reader's ratings and comments (on the
node, or on one passage of it) through Kea3's react tool. Saved conversations (Kea 1.49: ``kea3_save_conversation``,
saved by the chat agent and recorded as the link's person's) are read from ``GET /conversation/<id>.json``.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

from . import accounts

PREFIX = "kea3_"
TIMEOUT_SECONDS = 60
LIST_TIMEOUT_SECONDS = 5
TOOLS_CACHE_SECONDS = 300
# Kea3 tools that change the graph; a read-only link does not get them
WRITE_TOOLS = {"add", "edit", "link", "promote", "start_review", "resolve_objection", "react", "comment_handled",
               "add_result", "save_conversation", "capture_handled", "attach", "upload_link",
               "unlink", "resolve_theme",   # Kea3 0.10: remove or replace a link, one ruling on a theme
               "request_run", "job_action", "worker"}   # Kea3 0.13: jobs run by workers on the data machine
# Kea3 tools that only read (Kea3 before 0.13 does not mark them). Since Kea 1.60 a tool counts as reading only when
# it is listed here or Kea3 marks it readOnlyHint: a tool the hub does not know is treated as one that writes.
READ_TOOLS = {"brief", "show", "context", "find", "attention", "ladder", "settled", "inbox", "files", "conversations",
              "conversation", "list_promises", "query_promise", "find_entity", "lookup_entity", "jobs_overview"}
# Kea3's upload links name this placeholder; the hub puts its own address there (Kea 1.50)
UPLOAD_BASE = "KEA3_UPLOAD_BASE"
UPLOAD_MAX_BYTES = 2_000_000   # the hub's own cap on an upload body; Kea3 applies its limit (1 MB by default)
# Kea3 tools that always speak for the link's person (the hub fills in who, whatever the caller says)
PERSON_TOOLS = {"react", "save_conversation", "brief"}   # brief: what mentions the person (Kea3 0.9)
# reading tools with a flag that would write; forced off for a read-only link
WRITE_FLAGS = {"query_promise": "write_to_graph", "find_entity": "add_to_graph"}

STATUS_TOOL = {"name": PREFIX + "status", "description": "Kea3 (the lab's research graph) is configured on this hub "
               "but cannot be reached now; this says why.", "inputSchema": {"type": "object", "properties": {}}}

INSTRUCTIONS = (
    " Kea's research graph (the kea3_* tools, where this link offers them; the old name stays so that chats keep "
    "their tools; call it Kea, not Kea3) is where the lab works: questions, hypotheses, premises, "
    "caveats, decisions, surveys, probes (exploratory analyses), tests (formal, planned ones) and results. A graph can "
    "hold several people's and projects' work in views. The same marks hold everywhere in Kea (nodes, notes on the "
    "hub, this chat): #name is a view (#name/sub a subview; a node tagged #name, and everything made from it, is in "
    "it), @name mentions a person by first name or first-last, and @kea is Kea's development session, not a person: "
    "what the person says about Kea itself goes to @kea as a note, not into the science. Put new work in the view "
    "the person works in. Call kea3_brief first: it gives the level to write at and the "
    "working rules. Talk about the science and keep the graph in the background. Kea3 has no sign-offs; a person's "
    "own statements (a premise they know, a decision they make) are added with their words as quote, and you never "
    "put words in their mouth. Attach every figure, table or file you make to its node without asking (kea3_attach for "
    "text files and records, kea3_upload_link for other files up to 1 MB, sent from your sandbox with curl). Save the conversation with kea3_save_conversation as the working rules in "
    "kea3_brief say (by default at each logical progression point of a conversation that uses Kea3, after warning the "
    "person once, before the first save, that it will be saved to the graph and readable by everyone with access to it, "
    "and saving nothing if they say \"don't save\"): "
    "the exchange as faithfully as you have it, never a summary in its place; Kea3 then checks how much of it the "
    "graph holds. Chats prepare, workers run: never compute an analysis in the chat; ask for a survey, probe or test "
    "to run with kea3_request_run (or kea3_edit with status \"run\"), and tell the person about jobs that wait for "
    "them (kea3_jobs_overview; held jobs and workers' questions show in kea3_brief). The Kea skill holds the method "
    "(sound hypotheses; survey, probe or test; datasets; runs): the hub publishes it and its version at /skills, "
    "kea3_brief names the current version, and a chat without the skill reads it with kea3_guide.")

_caches: dict[str, dict] = {}     # per graph: {"tools", "time", "error"}


def _cache_of(config: dict) -> dict:
    with _lock:
        return _caches.setdefault(str(config.get("name") or ""), {"tools": None, "time": 0.0, "error": ""})
_lock = threading.Lock()


class Refusal(ValueError):
    """Said back to the person."""


GRAPH_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
LEGACY_NAME = "lab"
# a reviewer's writing tools: rate, note, reject, and save the conversation they had; everything else that writes
# is working in the graph (PI)
REVIEWER_TOOLS = {"react", "save_conversation"}


def graphs(hub) -> dict[str, dict]:
    """The Kea graphs of this hub, {name: settings with "name"}, in the file's order ({} without kea3.yaml)."""
    path = Path(hub.folder) / "kea3.yaml"
    if not path.is_file():
        return {}
    try:
        loaded = yaml.safe_load(path.read_text()) or {}
    except (OSError, yaml.YAMLError):
        return {}
    if not isinstance(loaded, dict):
        return {}
    entries = loaded.get("graphs") if isinstance(loaded.get("graphs"), dict) else \
        {str(loaded.get("name") or LEGACY_NAME): loaded}
    found = {}
    for name, entry in entries.items():
        name = str(name)
        if GRAPH_NAME.match(name) and isinstance(entry, dict) and entry.get("url") and entry.get("token_file"):
            found[name] = {**entry, "name": name}
    return found


def settings(hub, name: str = "") -> dict | None:
    """One graph's settings (the first graph when no name is given), or None."""
    every = graphs(hub)
    if not name:
        return next(iter(every.values()), None)
    return every.get(name)


def title(config: dict) -> str:
    return str(config.get("title") or config.get("name") or "Kea")


def graph_role(hub, book: accounts.Accounts, config: dict, orcid: str = "", project_role=None) -> str:
    """A person's role on a graph: the one given to their ORCID iD, else the graph's legacy project rule.
    project_role(name) gives their role on a hub project (default: the account's)."""
    if orcid:
        own = book.graph_role(orcid, config["name"])
        if own:
            return own
    project = str(config.get("project") or "")
    if not project or project not in hub.names():
        return ""
    role = project_role(project) if project_role else (book.role(orcid, project) if orcid else "")
    return role if role and accounts.rank(role) >= accounts.rank(str(config.get("role") or "pi")) else ""


def writes(name: str, tool: dict | None = None) -> bool:
    """Does Kea3's tool ``name`` change the graph? Unknown tools do, unless Kea3 marks them read-only."""
    if name in WRITE_TOOLS:
        return True
    if name in READ_TOOLS:
        return False
    return ((tool or {}).get("annotations") or {}).get("readOnlyHint") is not True


def tool_allowed(name: str, role: str, sign: bool, tool: dict | None = None) -> bool:
    """May a link with this role on the graph (and signing or not) use Kea3's tool ``name`` (as Kea3 lists it)?"""
    if not writes(name, tool):
        return accounts.rank(role) >= accounts.rank("auditor")
    if not sign:
        return False
    return accounts.rank(role) >= accounts.rank("reviewer" if name in REVIEWER_TOOLS else "pi")


def _token(config: dict) -> str:
    try:
        return Path(config["token_file"]).read_text().strip()
    except OSError:
        raise Refusal("the hub cannot read Kea3's token file; the hub's administrator must check kea3.yaml") from None


def allowed(server, config: dict | None = None) -> bool:
    """May this link use this graph (the link's current one by default)? Its person needs a role on it."""
    config = config if config is not None else server.current_graph()
    return bool(config) and accounts.rank(server.graph_role(config)) >= accounts.rank("auditor")


def _post(config: dict, message: dict, timeout: float) -> dict:
    request = urllib.request.Request(
        str(config["url"]), data=json.dumps(message).encode(), method="POST",
        headers={"Authorization": f"Bearer {_token(config)}", "Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        if error.code == 401:
            raise Refusal("Kea3 refused the hub's token; the token file on the hub and on the data machine differ") from None
        raise Refusal(f"Kea3 answered HTTP {error.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        reason = getattr(error, "reason", error)
        raise Refusal(f"Kea3 cannot be reached from the hub ({reason}); the data machine or the Nebula link may be "
                      "down") from None
    except ValueError:
        raise Refusal("Kea3 answered something that is not JSON") from None


def upstream_tools(config: dict) -> list[dict]:
    """Kea3's own tool list, cached for a few minutes; the last good list when Kea3 cannot be reached."""
    _cache = _cache_of(config)
    with _lock:
        fresh = _cache["tools"] is not None and time.time() - _cache["time"] < TOOLS_CACHE_SECONDS
        if fresh:
            return _cache["tools"]
    try:
        answer = _post(config, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, LIST_TIMEOUT_SECONDS)
        tools = (answer.get("result") or {}).get("tools") or []
        with _lock:
            _cache.update(tools=tools, time=time.time(), error="")
        return tools
    except Refusal as refusal:
        with _lock:
            _cache["error"] = str(refusal)
            return _cache["tools"] or []


def tools_for(server, sign: bool) -> list[dict]:
    """The kea3_* tools this link offers, from its current graph (none when the person may open no graph). The list
    is fixed when a chat starts, so it follows the role there; a call is checked against the role at the time."""
    config = server.current_graph()
    if not config or not allowed(server, config):
        return []
    upstream = upstream_tools(config)
    if not upstream:
        return [STATUS_TOOL]
    role = server.graph_role(config)
    offered = []
    for tool in upstream:
        name = str(tool.get("name") or "")
        if not name or not tool_allowed(name, role, sign, tool):
            continue
        schema = json.loads(json.dumps(tool.get("inputSchema") or {"type": "object", "properties": {}}))
        properties = schema.get("properties") or {}
        speaks = "person" in properties
        for hidden in ("person", "via"):      # the hub fills these in from the link
            properties.pop(hidden, None)
        if not sign and name in WRITE_FLAGS:
            properties.pop(WRITE_FLAGS[name], None)
        schema["required"] = [key for key in schema.get("required") or [] if key in properties]
        description = "Kea3: " + str(tool.get("description") or "")
        if speaks and name != "brief":
            description += (" The hub fills in who is speaking: pass quote (the person's own words) when it is the "
                            "person's statement or reaction; without quote it is recorded as yours.")
        offered.append({"name": PREFIX + name, "description": description,
                        "inputSchema": schema})
    return offered


def call(server, tool: str, args: dict) -> str:
    """Forward one kea3_* call; the person speaking is the link's person, never what the caller says."""
    if not graphs(server.hub):
        raise Refusal("Kea is not configured on this hub")
    config = server.current_graph()
    if not config or not allowed(server, config):
        raise Refusal("this link's person has no access to a Kea graph here; a graph's director gives it on the "
                      "graph's Access page")
    name = tool[len(PREFIX):]
    if name == "status":
        upstream_tools(config)
        return _cache_of(config)["error"] or f"Kea ({title(config)}) can be reached."
    upstream = {str(item.get("name")): item for item in upstream_tools(config)}
    if writes(name, upstream.get(name)) and not server.link.get("sign"):
        raise Refusal("this link reads only")
    role = server.graph_role(config)
    if not tool_allowed(name, role, True, upstream.get(name)):
        raise Refusal(f"on {title(config)} you are {accounts.role_label(role)}: "
                      + ("you can rate and leave notes, not change the graph" if role == "reviewer" else
                         "you can read, not write"))
    properties = ((upstream.get(name) or {}).get("inputSchema") or {}).get("properties") or {}
    arguments = {key: value for key, value in (args or {}).items() if key not in ("person", "via")}
    if "person" in properties and (name in PERSON_TOOLS or args.get("quote") or args.get("person")):
        arguments["person"] = server.author()  # a person's words are always the link's person's
    if "via" in properties:
        arguments["via"] = "hub" if name == "save_conversation" else "voice"
    if not server.link.get("sign") and name in WRITE_FLAGS:
        arguments[WRITE_FLAGS[name]] = False
    answer = _post(config, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                            "params": {"name": name, "arguments": arguments}}, TIMEOUT_SECONDS)
    if "error" in answer:
        raise Refusal(str((answer["error"] or {}).get("message") or "Kea3 refused the call"))
    result = answer.get("result") or {}
    text = "\n".join(str(block.get("text") or "") for block in result.get("content") or [] if block.get("type") == "text")
    if result.get("isError"):
        raise Refusal(text.replace(f"Error executing tool {name}: ", "") or "Kea3 refused the call")
    if UPLOAD_BASE in text:
        text = text.replace(UPLOAD_BASE, server.hub.graph_url(config["name"]))
    return text


def graph_url(config: dict) -> str:
    """Where Kea3 serves its whole graph (``graph_url`` in kea3.yaml, else next to the MCP address)."""
    if config.get("graph_url"):
        return str(config["graph_url"])
    base = str(config["url"]).rstrip("/")
    return (base[:-len("/mcp")] if base.endswith("/mcp") else base) + "/graph.json"


def graph(config: dict) -> dict:
    """The whole graph from Kea3 (nodes with standing, flags, weight and text; edges; what needs a look)."""
    return _get(config, graph_url(config))


def conversation(config: dict, conversation_id: str) -> dict:
    """One saved conversation from Kea3: who, when, the log and the capture check."""
    if not re.fullmatch(r"chat-\d{1,9}", conversation_id):
        raise Refusal("no such conversation")
    base = graph_url(config)
    return _get(config, base[:-len("graph.json")] + f"conversation/{conversation_id}.json")


def _get(config: dict, url: str) -> dict:
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {_token(config)}"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        if error.code == 401:
            raise Refusal("Kea3 refused the hub's token; the token file on the hub and on the data machine differ") from None
        if error.code == 404 and "/conversation/" in url:
            raise Refusal("no such conversation (or a Kea3 older than 0.3)") from None
        raise Refusal(f"Kea3 answered HTTP {error.code}; its graph view may need a newer Kea3") from None
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        reason = getattr(error, "reason", error)
        raise Refusal(f"Kea3 cannot be reached from the hub ({reason}); the data machine or the Nebula link may be "
                      "down") from None
    except ValueError:
        raise Refusal("Kea3 answered something that is not JSON") from None


def _base(config: dict) -> str:
    """Kea3's HTTP address without a path (next to graph.json)."""
    return graph_url(config)[:-len("graph.json")]


def upload(config: dict, ticket: str, body: bytes) -> tuple[int, str]:
    """Pass an upload from the chat agent's sandbox on to Kea3, which checks the ticket, size and hash."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", ticket):
        return 404, "unknown upload link\n"
    request = urllib.request.Request(_base(config) + f"upload/{ticket}", data=body, method="PUT",
                                     headers={"Authorization": f"Bearer {_token(config)}",
                                              "Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, response.read().decode(errors="replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode(errors="replace") or f"Kea3 answered HTTP {error.code}\n"
    except (urllib.error.URLError, TimeoutError, OSError):
        return 502, "Kea3 cannot be reached from the hub now; try again later\n"


def file(config: dict, artefact_id: str) -> tuple[bytes, str, str]:
    """One artefact's bytes from Kea3: (bytes, media type, file name)."""
    if not re.fullmatch(r"A\d{1,9}", artefact_id):
        raise Refusal("no such file")
    request = urllib.request.Request(_base(config) + f"file/{artefact_id}",
                                     headers={"Authorization": f"Bearer {_token(config)}"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return (response.read(), response.headers.get("Content-Type") or "application/octet-stream",
                    response.headers.get("X-Kea3-Name") or artefact_id)
    except urllib.error.HTTPError as error:
        raise Refusal("no such file" if error.code == 404 else f"Kea3 answered HTTP {error.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise Refusal("Kea3 cannot be reached from the hub now") from None


def jobs(config: dict) -> dict:
    """The job panel from Kea3 0.14: jobs (newest first, with the actions open to a person), workers, datasets; no
    paths."""
    try:
        return _get(config, _base(config) + "jobs.json")
    except Refusal as refusal:
        if "HTTP 404" in str(refusal):
            raise Refusal("this graph's Kea is older than 0.14 and has no job panel yet") from None
        raise


# ---- skills (Kea 1.62; Mark, 16 December 2026: the hub keeps a copy of the skills and publishes their versions)
SKILL_NAME = re.compile(r"^[a-z0-9-]{1,40}$")
SKILL_PARTS = (".zip", "/SKILL.md")
SKILLS_SECONDS = 300
_skills: dict = {"time": 0.0, "data": None, "graph": "", "files": {}}


def skills(hub) -> dict:
    """{"skills": [{name, version, description, sha256, bytes, zip_sha256, zip_bytes}], "graph": name, "checked":
    time} from the first graph whose Kea serves them (Kea 0.17), kept five minutes. A graph that is down is passed
    over; the last copy is kept while none answers."""
    with _lock:
        if _skills["data"] is not None and time.time() - _skills["time"] < SKILLS_SECONDS:
            return {"skills": _skills["data"], "graph": _skills["graph"], "checked": _skills["time"]}
    problems = []
    for config in graphs(hub).values():
        try:
            listed = _get(config, _base(config) + "skills.json").get("skills")
        except Refusal as refusal:
            problems.append(f"{config['name']}: {refusal}")
            continue
        if isinstance(listed, list):
            clean = [item for item in listed if isinstance(item, dict) and SKILL_NAME.match(str(item.get("name") or ""))]
            with _lock:
                _skills.update({"time": time.time(), "data": clean, "graph": config["name"]})
            return {"skills": clean, "graph": config["name"], "checked": _skills["time"]}
    with _lock:
        if _skills["data"] is not None:
            return {"skills": _skills["data"], "graph": _skills["graph"], "checked": _skills["time"]}
    raise Refusal("no graph's Kea publishes skills now (it needs Kea 0.17 or newer, and to be reachable)"
                  + (f": {'; '.join(problems)}" if problems else ""))


def skill_file(hub, name: str, part: str) -> tuple[bytes, str]:
    """A skill's zip or SKILL.md as the current listing names it: (bytes, media type). Kept by its hash, so a new
    version is fetched once and an old one is never served after the listing changed."""
    if not SKILL_NAME.match(name) or part not in SKILL_PARTS:
        raise Refusal("no such skill")
    listing = skills(hub)
    item = next((entry for entry in listing["skills"] if entry.get("name") == name), None)
    if item is None:
        raise Refusal("no such skill")
    digest = str(item.get("zip_sha256") if part == ".zip" else item.get("sha256") or "")
    media = "application/zip" if part == ".zip" else "text/markdown; charset=utf-8"
    key = (name, part, digest)
    with _lock:
        if key in _skills["files"]:
            return _skills["files"][key], media
    config = settings(hub, listing["graph"]) or settings(hub)
    request = urllib.request.Request(_base(config) + f"skill/{name}{part}",
                                     headers={"Authorization": f"Bearer {_token(config)}"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            data = response.read()
    except urllib.error.HTTPError as error:
        raise Refusal("no such skill" if error.code == 404 else f"Kea answered HTTP {error.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise Refusal("the graph's Kea cannot be reached from the hub now") from None
    import hashlib

    if digest and hashlib.sha256(data).hexdigest() != digest:
        raise Refusal("the skill changed while it was read; try again in a minute")
    with _lock:
        _skills["files"] = {stored: value for stored, value in _skills["files"].items() if stored[:2] != key[:2]}
        _skills["files"][key] = data
    return data, media


JOB_ACTIONS = ("release", "answer", "stop")


def job_action_web(config: dict, person: str, job_id: str, action: str, text: str) -> str:
    """A signed-in PI's or director's action on a job from the job panel: release a held job, answer a worker's
    question, or stop a job; recorded by Kea3 as theirs (via web). Answers the job's new line."""
    if action not in JOB_ACTIONS:
        raise Refusal("unknown action")
    if not re.fullmatch(r"job-\d{1,9}", job_id or ""):
        raise Refusal("no such job")
    if action == "answer" and not text.strip():
        raise Refusal("write the answer first")
    body = json.dumps({"job_id": job_id, "action": action, "text": text.strip()[:5000], "person": person}).encode()
    request = urllib.request.Request(_base(config) + "job-action", data=body, method="POST",
                                     headers={"Authorization": f"Bearer {_token(config)}",
                                              "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            answer = json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        raise Refusal("this graph's Kea is older than 0.14" if error.code == 404
                      else f"Kea3 answered HTTP {error.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise Refusal("Kea3 cannot be reached from the hub now") from None
    except ValueError:
        raise Refusal("Kea3 answered something that is not JSON") from None
    if not isinstance(answer, dict) or not answer.get("ok"):
        raise Refusal(str((answer or {}).get("text") or "Kea3 refused it") if isinstance(answer, dict) else "Kea3 refused it")
    return str(answer.get("text") or "")


WEB_REACTIONS = ("support", "reject", "comment")


def react_web(config: dict, person: str, node_id: str, kind: str, text: str, level=None, anchor: str = "",
              reply_to=None) -> str:
    """A signed-in reader's support (level 1 maybe .. 5 certain), reject (with the reason) or comment (on the whole
    node, or on the passage ``anchor`` quotes, or answering the comment or reject numbered ``reply_to``; Kea3 0.6.2)
    from the hub's graph page, recorded as theirs (via web). Answers Kea3's "#<id>"."""
    if kind not in WEB_REACTIONS:
        raise Refusal("unknown reaction")
    if kind == "support":
        try:
            level = int(level)
        except (TypeError, ValueError):
            level = 0
        if level not in range(1, 6):
            raise Refusal("support needs a level from 1 (maybe) to 5 (certain)")
    elif not text.strip():
        raise Refusal("write the comment first" if kind == "comment" else "say why you reject it")
    arguments = {"node_id": node_id, "kind": kind, "person": person, "text": text.strip(), "via": "web"}
    if kind == "support":
        arguments["level"] = level
    if kind == "comment" and anchor.strip():
        arguments["anchor"] = " ".join(anchor.split())[:400]
    if reply_to not in (None, "", 0):
        if kind != "comment":
            raise Refusal("only a note can answer a note")
        try:
            arguments["reply_to"] = int(reply_to)
        except (TypeError, ValueError):
            raise Refusal("the note to answer was not understood") from None
        if arguments["reply_to"] <= 0:
            raise Refusal("the note to answer was not understood")
    answer = _post(config, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                            "params": {"name": "react", "arguments": arguments}}, TIMEOUT_SECONDS)
    if "error" in answer:
        raise Refusal(str((answer["error"] or {}).get("message") or "Kea3 refused it"))
    result = answer.get("result") or {}
    text_out = "\n".join(str(block.get("text") or "") for block in result.get("content") or [])
    if result.get("isError"):
        raise Refusal(text_out.replace("Error executing tool react: ", "") or "Kea3 refused it")
    return text_out


def project_lines(server) -> list[str]:
    """The lines list_projects adds: the Kea graphs this link may open, the current one first."""
    current = server.current_graph()
    lines = []
    for config in server.graphs():
        role = accounts.role_label(server.graph_role(config))
        if current and config["name"] == current["name"]:
            lines.insert(0, f"Kea graph {config['name']}: {title(config)} (your role: {role}; the current graph: the "
                            "kea3_* tools act on it; start with kea3_brief)")
        else:
            lines.append(f"Kea graph {config['name']}: {title(config)} (your role: {role}; to work in it, call overview "
                         f"with project {config['name']})")
    return lines


def switch(server, name: str) -> str:
    """overview(project=<graph>): make that graph the link's current one (Kea 1.57; a chat's tool list is fixed when
    it starts, so switching goes through a tool every chat has)."""
    config = next((item for item in server.graphs() if item["name"] == name), None)
    if config is None:
        raise Refusal(f"no Kea graph {name!r} that this link may open")
    server.set_current_graph(name)
    role = accounts.role_label(server.graph_role(config))
    return (f"Kea graph {name} ({title(config)}) is now the current graph: the kea3_* tools act on it (your role: "
            f"{role}). Call kea3_brief to start. The graph's page: {server.hub.graph_url(name)}/")
