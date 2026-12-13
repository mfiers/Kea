"""Kea3 through the hub's MCP link (Kea 1.46): calls forwarded live to Kea3 where the data is.

Kea3 (/data/1/users/mark/kea3) is a research graph you talk to. It runs on the data machine and serves its tools
as stateless JSON MCP over HTTP behind a bearer token (``kea3 mcp --http``), reachable from the hub over the
Nebula mesh. The hub offers those tools on each person's MCP link as ``kea3_<tool>``, forwards every call and
passes the answer back. It interprets nothing; it only decides who may use Kea3 and fills in who is speaking.

Configuration: ``<hub folder>/kea3.yaml`` (mode 600), written by the hub's administrator::

    url: http://10.42.0.3:8733/mcp     # Kea3's MCP address on the Nebula mesh
    token_file: /path/to/kea3-token     # mode 600; the token travels only by scp, never by chat
    project: kea                        # the hub project whose members may use Kea3
    role: pi                            # the lowest role on that project that may (auditor < reviewer < pi < director)
    title: Fiers lab (Kea3)

Without the file the hub offers no Kea3 tools. A link that reads only gets Kea3's reading tools.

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
               "add_result", "save_conversation", "capture_handled", "attach", "upload_link"}
# Kea3's upload links name this placeholder; the hub puts its own address there (Kea 1.50)
UPLOAD_BASE = "KEA3_UPLOAD_BASE"
UPLOAD_MAX_BYTES = 2_000_000   # the hub's own cap on an upload body; Kea3 applies its limit (1 MB by default)
# Kea3 tools that always speak for the link's person (the hub fills in who, whatever the caller says)
PERSON_TOOLS = {"react", "save_conversation"}
# reading tools with a flag that would write; forced off for a read-only link
WRITE_FLAGS = {"query_promise": "write_to_graph", "find_entity": "add_to_graph"}

STATUS_TOOL = {"name": PREFIX + "status", "description": "Kea3 (the lab's research graph) is configured on this hub "
               "but cannot be reached now; this says why.", "inputSchema": {"type": "object", "properties": {}}}

INSTRUCTIONS = (
    " Kea's research graph (the kea3_* tools, where this link offers them; the old name stays so that chats keep "
    "their tools; call it Kea, not Kea3) is where the lab works: questions, hypotheses, premises, "
    "caveats, decisions, surveys, probes (exploratory analyses), tests (formal, planned ones) and results. Call kea3_brief first: it gives the level to write at and the "
    "working rules. Talk about the science and keep the graph in the background. Kea3 has no sign-offs; a person's "
    "own statements (a premise they know, a decision they make) are added with their words as quote, and you never "
    "put words in their mouth. Attach every figure, table or file you make to its node without asking (kea3_attach for "
    "text files and records, kea3_upload_link for other files up to 1 MB, sent from your sandbox with curl). Save the conversation with kea3_save_conversation as the working rules in "
    "kea3_brief say (by default without asking, at each logical progression point of a conversation that uses Kea3): "
    "the exchange as faithfully as you have it, never a summary in its place; Kea3 then checks how much of it the "
    "graph holds.")

_cache: dict = {"tools": None, "time": 0.0, "error": ""}
_lock = threading.Lock()


class Refusal(ValueError):
    """Said back to the person."""


def settings(hub) -> dict | None:
    """The Kea3 settings of this hub, or None when Kea3 is not configured."""
    path = Path(hub.folder) / "kea3.yaml"
    if not path.is_file():
        return None
    try:
        loaded = yaml.safe_load(path.read_text()) or {}
    except (OSError, yaml.YAMLError):
        return None
    if not loaded.get("url") or not loaded.get("token_file"):
        return None
    return loaded


def _token(config: dict) -> str:
    try:
        return Path(config["token_file"]).read_text().strip()
    except OSError:
        raise Refusal("the hub cannot read Kea3's token file; the hub's administrator must check kea3.yaml") from None


def allowed(server, config: dict | None = None) -> bool:
    """May this link use Kea3? Its person needs the configured role on the configured hub project."""
    config = config if config is not None else settings(server.hub)
    if not config:
        return False
    project = str(config.get("project") or "")
    if project not in server.hub.names():
        return False
    return accounts.rank(server.role(project)) >= accounts.rank(str(config.get("role") or "pi"))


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
    """The kea3_* tools this link offers (none when Kea3 is not configured or the person may not use it)."""
    config = settings(server.hub)
    if not config or not allowed(server, config):
        return []
    upstream = upstream_tools(config)
    if not upstream:
        return [STATUS_TOOL]
    offered = []
    for tool in upstream:
        name = str(tool.get("name") or "")
        if not name or (not sign and name in WRITE_TOOLS):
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
        if speaks:
            description += (" The hub fills in who is speaking: pass quote (the person's own words) when it is the "
                            "person's statement or reaction; without quote it is recorded as yours.")
        offered.append({"name": PREFIX + name, "description": description,
                        "inputSchema": schema})
    return offered


def call(server, tool: str, args: dict) -> str:
    """Forward one kea3_* call; the person speaking is the link's person, never what the caller says."""
    config = settings(server.hub)
    if not config:
        raise Refusal("Kea3 is not configured on this hub")
    if not allowed(server, config):
        raise Refusal(f"this link may not use Kea3 (it needs the role {config.get('role') or 'pi'} on "
                      f"{config.get('project')})")
    name = tool[len(PREFIX):]
    if name == "status":
        upstream_tools(config)
        return _cache["error"] or "Kea3 can be reached."
    if name in WRITE_TOOLS and not server.link.get("sign"):
        raise Refusal("this link reads only")
    upstream = {str(item.get("name")): item for item in upstream_tools(config)}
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
        text = text.replace(UPLOAD_BASE, str(server.hub.settings().get("url") or "").rstrip("/") + "/kea3")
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
    """The line list_projects adds when this link may use Kea3."""
    config = settings(server.hub)
    if not config or not allowed(server, config):
        return []
    title = config.get("title") or "the lab's research graph"
    return [f"Kea3: {title} (use the kea3_* tools; start with kea3_brief)"]
