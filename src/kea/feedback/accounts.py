"""Hub accounts: readers sign in with ORCID; the hub's administrator approves them; roles per project.

Why: a shared password per project means a second login for every project a reader follows a link into, and a
comment or a Confirm signed with whatever name was typed. With accounts a reader signs in once, and every comment,
tag and verdict carries a verified ORCID iD (``author_id`` in the event log).

Flow (hub.yaml ``project_domain`` set, each project on its own subdomain; all cookies host-only):
    <project>.<domain>/login             "Sign in with ORCID" links to the apex
    <domain>/auth/login?return=<url>     with a valid apex session: straight to the code below; else to ORCID
    orcid.org /oauth/authorize           the reader signs in at ORCID (scope openid)
    <domain>/auth/orcid/callback         the code is exchanged at ORCID for the reader's iD and name; a new iD is
                                         recorded as pending; an approved one gets the apex session cookie
                                         (__Host-kea_session) and a one-time code for the project
    <project>.<domain>/auth/finish       the code (signed, 60 s, single use, bound to that host) becomes the
                                         project's own session cookie (kea_account)
Without project_domain the same works under /p/<project>/ (cookie path /p/<project>/).

Sign in once: a project site without a session sends a first visit to <domain>/auth/check, which hands an existing hub
session straight back (a one-time code, as above) or returns without one (the site then shows its login page;
kea_sso_tried keeps it from asking again for an hour). Sign out on any site signs out of the hub and of every site:
sessions issued before users.json signed_out_at stop working.

Roles (ROLES, lowest first): auditor (reads the site and its comments, writes nothing) < reviewer (comments, tags,
suggests edits) < PI (also harvests the comments into the plan and asks Claude to implement it; stored as "pi") <
director (everything a PI may; the project's lead). A user's role in a project is roles[<project>], else roles["*"];
approving gives roles["*"] = reviewer unless told otherwise. The names before 1.19 (reader, commenter, steerer, owner)
are still accepted on the command line and read from users.json (OLD_ROLES); the new names are written. The project
passwords keep working next to accounts.

Sign in on the hub itself: <domain>/auth/login without a return address signs in for the hub's own page (the projects
a reader may open; hub.py, landing pages). A sign-in that is not approved yet, or not for the project it came from, is
recorded in users.json ``requested``, so the reader's page and ``kea hub users`` show it as pending.

Users live in <hub>/users.json (no secrets); the signing secret in <hub>/secret.key (0600). The ORCID client comes
from the environment: KEA_ORCID_CLIENT_ID, KEA_ORCID_CLIENT_SECRET (and KEA_ORCID_BASE, default https://orcid.org,
https://sandbox.orcid.org for testing). Without a client the hub has no ORCID sign-in and works as before.

    kea hub users                          list (pending first)
    kea hub users approve <orcid> [reviewer] [--project <name>|*]
    kea hub users role <orcid> <role> [--project <name>|*]
    kea hub users block <orcid>
    kea hub users role <orcid> <role>|none --graph <name>     a role on a Kea graph (Kea 1.57)

Kea graphs (Kea 1.57): access to each graph in kea3.yaml is per ORCID iD, in users.json ``graphs`` ({graph: role});
project roles and roles["*"] give none (except a graph's legacy ``project``/``role`` rule, kea3link.graph_role). The
graph's director gives and takes roles on its Access page (/g/<graph>/access), the administrator with the command.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

ORCID_ID = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
ROLES = ("auditor", "reviewer", "pi", "director")
OLD_ROLES = {"reader": "auditor", "commenter": "reviewer", "steerer": "pi", "owner": "director"}   # before 1.19
ROLE_LABELS = {"auditor": "Auditor", "reviewer": "Reviewer", "pi": "PI", "director": "Director"}
# what a role means in a Kea graph (Kea 1.57; users.json ``graphs``: {graph: role})
GRAPH_ROLE_TEXT = {"auditor": "reads the graph and its conversations",
                   "reviewer": "also rates nodes and leaves notes and rejects",
                   "pi": "also works in the graph by chat: adds and changes nodes, runs reviews",
                   "director": "everything a PI may, and decides who has access"}
ROLE_TEXT = {"auditor": "reads the site and its comments; writes nothing",
             "reviewer": "reads, comments, tags and suggests edits",
             "pi": "also harvests the comments into the plan and asks Claude to implement it",
             "director": "everything a PI may; the project's lead"}
APEX_COOKIE = "__Host-kea_session"        # host-only on the apex: Secure, Path=/, no Domain (browser-enforced)
SITE_COOKIE = "kea_account"               # host-only on a project subdomain (or path /p/<name>/)
SESSION_DAYS = 30
CODE_SECONDS = 60
_lock = threading.Lock()


def normalise_role(role: str) -> str:
    """The current name of a role: lower case, the names before 1.19 mapped (steerer -> pi, PI -> pi)."""
    name = str(role or "").strip().lower()
    return OLD_ROLES.get(name, name)


def role_label(role: str) -> str:
    """How a role is shown: Auditor, Reviewer, PI, Director ('' for no role)."""
    name = normalise_role(role)
    return ROLE_LABELS.get(name, name)


def rank(role: str) -> int:
    role = normalise_role(role)
    return ROLES.index(role) if role in ROLES else -1


def orcid_settings() -> dict:
    """The ORCID client from the environment; {} when not configured."""
    client_id = os.environ.get("KEA_ORCID_CLIENT_ID", "").strip()
    secret = os.environ.get("KEA_ORCID_CLIENT_SECRET", "").strip()
    if not (client_id and secret):
        return {}
    return {"client_id": client_id, "secret": secret,
            "base": os.environ.get("KEA_ORCID_BASE", "https://orcid.org").rstrip("/")}


def exchange_code(code: str, redirect_uri: str, settings: dict) -> dict:
    """ORCID's token endpoint: the authorisation code -> {"orcid": iD, "name": name}. Server to server over https,
    so the answer is trusted as is (no id_token signature check needed)."""
    data = urllib.parse.urlencode({"client_id": settings["client_id"], "client_secret": settings["secret"],
                                   "grant_type": "authorization_code", "code": code,
                                   "redirect_uri": redirect_uri}).encode()
    request = urllib.request.Request(settings["base"] + "/oauth/token", data=data,
                                     headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        answer = json.loads(response.read())
    return {"orcid": str(answer.get("orcid", "")), "name": str(answer.get("name") or "")}


class Accounts:
    def __init__(self, folder: Path):
        self.folder = folder
        self.path = folder / "users.json"
        self.used_codes: dict[str, float] = {}

    # ---- signing ----
    def secret(self) -> bytes:
        path = self.folder / "secret.key"
        if not path.exists():
            with _lock:
                if not path.exists():
                    temporary = path.with_suffix(".tmp")
                    temporary.write_text(secrets.token_hex(32))
                    os.chmod(temporary, 0o600)
                    os.replace(temporary, path)
        return path.read_text().strip().encode()

    def sign(self, payload: dict) -> str:
        body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
        mac = hmac.new(self.secret(), body.encode(), hashlib.sha256).hexdigest()[:40]
        return f"{body}.{mac}"

    def verify(self, token: str, kind: str) -> dict | None:
        """The payload of a token this hub signed, if the signature, kind and expiry hold."""
        body, _, mac = (token or "").partition(".")
        if not body or not hmac.compare_digest(hmac.new(self.secret(), body.encode(), hashlib.sha256).hexdigest()[:40], mac):
            return None
        try:
            payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        except ValueError:
            return None
        if payload.get("kind") != kind or float(payload.get("exp", 0)) < time.time():
            return None
        return payload

    def token(self, kind: str, seconds: float, **fields) -> str:
        return self.sign({"kind": kind, "exp": time.time() + seconds, "iat": time.time(), **fields})

    def sign_out(self, orcid: str) -> None:
        """Sign out everywhere: every session of this reader issued before now stops working, on the hub and on
        every project site (their cookies are host-only, so the hub cannot delete them; it stops honouring them)."""
        with _lock:
            users = self.users()
            if orcid in users:
                users[orcid]["signed_out_at"] = time.time()
                self.save(users)

    def current(self, payload: dict | None) -> dict | None:
        """The payload of a session token, unless its reader signed out after it was issued."""
        if not payload:
            return None
        user = self.users().get(str(payload.get("orcid"))) or {}
        if float(payload.get("iat", 0)) < float(user.get("signed_out_at", 0)):
            return None
        return payload

    def use_code(self, nonce: str) -> bool:
        """A one-time code is accepted once (remembered in memory for its lifetime)."""
        now = time.time()
        with _lock:
            self.used_codes = {key: until for key, until in self.used_codes.items() if until > now}
            if nonce in self.used_codes:
                return False
            self.used_codes[nonce] = now + CODE_SECONDS + 5
            return True

    # ---- users ----
    def users(self) -> dict:
        try:
            users = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return {}
        for user in users.values():                  # names before 1.19 read as the new ones (written on next save)
            if isinstance(user, dict) and isinstance(user.get("roles"), dict):
                user["roles"] = {project: normalise_role(role) for project, role in user["roles"].items()}
        return users

    def save(self, users: dict) -> None:
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(users, indent=1, sort_keys=True))
        os.chmod(temporary, 0o600)
        os.replace(temporary, self.path)

    def seen(self, orcid: str, name: str) -> dict:
        """Record a sign-in: a new iD becomes pending; the name is kept up to date."""
        with _lock:
            users = self.users()
            user = users.setdefault(orcid, {"status": "pending", "roles": {}, "requested_at": _now()})
            user["name"] = name or user.get("name", "")
            user["last_seen"] = _now()
            self.save(users)
            return user

    def request(self, orcid: str, project: str) -> None:
        """Remember that a reader asked to open a project they have no role in yet (shown as pending)."""
        with _lock:
            users = self.users()
            user = users.get(orcid)
            if user is None or project in user.get("requested", []):
                return
            user["requested"] = sorted({*user.get("requested", []), project})
            self.save(users)

    def approve(self, orcid: str, role: str = "reviewer", project: str = "*", by: str = "") -> dict:
        if not ORCID_ID.match(orcid):
            raise SystemExit(f"{orcid!r} is not an ORCID iD (0000-0000-0000-000X)")
        role = normalise_role(role)
        if role not in ROLES:
            raise SystemExit(f"role must be one of {', '.join(ROLES)} (or the old names {', '.join(OLD_ROLES)})")
        with _lock:
            users = self.users()
            user = users.setdefault(orcid, {"name": "", "roles": {}, "requested_at": _now()})
            user["status"] = "approved"
            user["roles"][project] = role
            user["approved_at"], user["approved_by"] = _now(), by
            waiting = [] if project == "*" else [name for name in user.get("requested", []) if name != project]
            if waiting:
                user["requested"] = waiting
            else:
                user.pop("requested", None)
            self.save(users)
            return user

    def block(self, orcid: str) -> None:
        with _lock:
            users = self.users()
            if orcid not in users:
                raise SystemExit(f"no user {orcid}")
            users[orcid]["status"] = "blocked"
            self.save(users)

    def role(self, orcid: str, project: str) -> str:
        """The user's role in a project, by its current name ('' when not approved or blocked)."""
        user = self.users().get(orcid) or {}
        if user.get("status") != "approved":
            return ""
        roles = user.get("roles") or {}
        return normalise_role(roles.get(project) or roles.get("*") or "")

    # ---- Kea graphs (Kea 1.57): a role per graph, given per ORCID iD by the graph's director or the administrator
    def graph_role(self, orcid: str, graph: str) -> str:
        """The role this account was given on a Kea graph ('' when none, not approved or blocked)."""
        user = self.users().get(orcid) or {}
        if user.get("status") != "approved":
            return ""
        return normalise_role((user.get("graphs") or {}).get(graph) or "")

    def set_graph_role(self, orcid: str, graph: str, role: str, by: str = "") -> dict:
        """Give an ORCID iD a role on a graph ('' takes it away). An iD that never signed in, or is still waiting,
        is approved by this; a blocked one stays blocked (ValueError)."""
        if not ORCID_ID.match(orcid):
            raise ValueError(f"{orcid!r} is not an ORCID iD (0000-0000-0000-000X)")
        role = normalise_role(role)
        if role and role not in ROLES:
            raise ValueError(f"role must be one of {', '.join(ROLES)}")
        with _lock:
            users = self.users()
            user = users.setdefault(orcid, {"name": "", "roles": {}, "requested_at": _now(), "status": "pending"})
            if user.get("status") == "blocked":
                raise ValueError(f"{orcid} is blocked on this hub; only the hub's administrator can change that")
            graphs = user.setdefault("graphs", {})
            if role:
                graphs[graph] = role
                if user.get("status") != "approved":
                    user["status"] = "approved"
                    user["approved_at"], user["approved_by"] = _now(), by
            else:
                graphs.pop(graph, None)
            if graph in user.get("graph_requested", []):
                user["graph_requested"] = [name for name in user["graph_requested"] if name != graph]
            self.save(users)
            return user

    def request_graph(self, orcid: str, graph: str) -> None:
        """Remember that a signed-in account tried to open a graph it has no role on (its director sees it)."""
        with _lock:
            users = self.users()
            user = users.get(orcid)
            if user is None or graph in user.get("graph_requested", []):
                return
            user["graph_requested"] = sorted({*user.get("graph_requested", []), graph})
            self.save(users)

    def current_graph(self, orcid: str) -> str:
        """The graph this account last opened (the voice link acts on it)."""
        return str((self.users().get(orcid) or {}).get("graph") or "")

    def set_current_graph(self, orcid: str, graph: str) -> None:
        with _lock:
            users = self.users()
            user = users.get(orcid)
            if user is None or user.get("graph") == graph:
                return
            user["graph"] = graph
            self.save(users)

    def graph_view(self, orcid: str, graph: str) -> str:
        """The view this account last chose on a graph ('' for everything)."""
        return str(((self.users().get(orcid) or {}).get("views") or {}).get(graph) or "")

    def set_graph_view(self, orcid: str, graph: str, view: str) -> None:
        with _lock:
            users = self.users()
            user = users.get(orcid)
            if user is None or ((user.get("views") or {}).get(graph) or "") == view:
                return
            views = user.setdefault("views", {})
            if view:
                views[graph] = view
            else:
                views.pop(graph, None)
            self.save(users)

    def account(self, cookie: str, project: str) -> dict | None:
        """The signed-in reader of a project site from its session cookie: {orcid, name, role} or None."""
        payload = self.current(self.verify(cookie, "site"))
        if not payload or payload.get("project") != project:
            return None
        role = self.role(str(payload.get("orcid")), project)
        if rank(role) < rank("auditor"):
            return None
        name = (self.users().get(payload["orcid"]) or {}).get("name") or payload["orcid"]
        return {"orcid": payload["orcid"], "name": name, "role": role}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
