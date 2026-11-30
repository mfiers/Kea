"""Review cycles: comment everywhere → a reader harvests the comments into a plan → implement → release.

State is an append-only log, ``data/feedback/cycle.jsonl`` (one JSON event per line, never edited); the current
state is the replay of all events. Transitions (since Kea 1.18, 2026-11-09):

    collecting ──(PI presses "Harvest comments")──► harvest-requested     comments everywhere
    harvest-requested ──(Claude folds the comments: plan-updated)──► harvested  the plan stands until the next harvest
    harvested ──(PI presses "Harvest comments" again)──► harvest-requested
    harvested ──(PI presses "Implement the plan")──► implement-requested   no comments
    implement-requested / harvest-requested ──(PI cancels)──► the state before
    implement-requested ──(Claude starts)──► implementing                       no comments
    implementing ──(Claude releases: run id + commit)──► collecting, next cycle number

Claude is woken only by a harvest or an Implement, never by a comment: a long review round costs no agent time
until a PI asks for the plan. Comments made after a harvest are counted on the plan page ("not in the plan");
on Implement they stay for the next cycle.

Older logs replay too: ``frozen`` (Freeze for review, before 1.18) reads as harvested, ``unfrozen`` as collecting.
``plan-updated`` records when Claude last folded the comments into the plan (doc/_cycles/<cycle>.md); threads with
activity after the harvest request it answered still need planning.

Input: nothing (the log is created on first write). Output: the log; :func:`state` for server, CLI and builder.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from kea.config import FEEDBACK_DIR, PROJECT_ROOT
from kea.feedback.store import FeedbackError, now_iso

EVENT_TYPES = ("plan-updated", "harvest-requested", "implement-requested", "cancelled", "implementing", "released",
               "slides-requested", "slides-done", "deck-order", "trust-mode")
# Presentations (Kea 1.41, docsite/slides.py) live beside the cycle, never in it: "Build slides" wakes Claude at once
# (no harvest, no plan), the slide sorter's order is kept here until the deck file records it, and comments on
# presentation pages are taken in every state and never go into a plan.
SLIDE_EVENTS = ("slides-requested", "slides-done", "deck-order")
# Trust mode (Kea 1.42, docsite/signing.py): a PI switches it on or off on the site, for one question or the whole
# project (question ""), beside the cycle: in force at once, read by kea build and kea sign --asked, wakes nobody.
TRUST_EVENT = "trust-mode"
PRESENTATIONS_PREFIX = "presentations"
ANY_STATE = ("collecting", "harvest-requested", "harvested", "implement-requested", "implementing")
LEGACY_EVENTS = ("frozen", "unfrozen")                                 # replayed, no longer written
PAUSED_STATES = ("implement-requested", "implementing")               # comments refused everywhere
FROZEN_STATES = PAUSED_STATES                                          # the old name
PLAN_PAGE_PREFIX = "plan/"
ALLOWED = {  # event type -> states in which it may happen
    "plan-updated": ("collecting", "harvest-requested", "harvested"),  # also when the owner asks in chat
    "harvest-requested": ("collecting", "harvested"),
    "implement-requested": ("harvested",),
    "cancelled": ("implement-requested", "harvest-requested"),
    "implementing": ("implement-requested", "harvested", "harvest-requested", "collecting"),   # or asked in chat
    "released": ("implementing",),
    "slides-requested": ANY_STATE,
    "slides-done": ANY_STATE,
    "deck-order": ANY_STATE,
    "trust-mode": ANY_STATE,
}
_lock = threading.Lock()


def default_path() -> Path:
    return FEEDBACK_DIR / "cycle.jsonl"


@dataclass
class CycleState:
    cycle: int = 1                    # number of the cycle being collected or implemented
    state: str = "collecting"
    since: str = ""                   # time of the last transition
    by: str = ""                      # who made the last transition
    plan_updated_at: str = ""         # last plan-updated event in this cycle
    harvested_until: str = ""         # activity up to this moment is in the plan (the harvest request it answered)
    harvest_requested_at: str = ""    # the pending harvest request
    plan_commit: str = ""
    last_release: dict | None = None  # {cycle, run, commit, at}
    requested_from: str = ""          # state before a request (cancel returns there)
    slides_requested: dict = field(default_factory=dict)   # deck -> {at, by}: Build slides pressed, not yet done
    deck_orders: dict = field(default_factory=dict)        # deck -> [slide ids]: the latest order (sorter or Claude)
    trust_modes: dict = field(default_factory=dict)        # question key ("" = the project) -> {on, at, by}

    @property
    def frozen(self) -> bool:
        """Comments paused (Implement requested or running)."""
        return self.state in PAUSED_STATES

    def accepts_comments_on(self, page_key: str) -> bool:
        """Whether a new comment, reply or status change on this page key is accepted now."""
        return self.state not in PAUSED_STATES or is_presentation(page_key)

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["frozen"] = self.frozen
        return result


def is_presentation(page_key: str) -> bool:
    """A presentation page (presentations, presentations/<deck>, presentations/<deck>/<slide>)."""
    return page_key == PRESENTATIONS_PREFIX or page_key.startswith(PRESENTATIONS_PREFIX + "/")


def load_events(path: Path | None = None) -> list[dict[str, Any]]:
    path = path or default_path()
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def fold(events: list[dict[str, Any]]) -> CycleState:
    current = CycleState()
    for event in events:
        kind, at = event.get("type"), event.get("at", "")
        if kind in SLIDE_EVENTS:                         # beside the cycle: no transition, no since/by
            deck = event.get("deck", "")
            if kind == "slides-requested":
                current.slides_requested[deck] = {"at": at, "by": event.get("by", "")}
            elif kind == "slides-done":
                current.slides_requested.pop(deck, None)
            else:
                current.deck_orders[deck] = [item for item in str(event.get("order", "")).split(",") if item]
            continue
        if kind == TRUST_EVENT:                          # beside the cycle too
            current.trust_modes[str(event.get("question") or "")] = {
                "on": str(event.get("on")).lower() in ("on", "true", "1"), "at": at, "by": event.get("by", "")}
            continue
        if kind == "plan-updated":
            current.plan_updated_at, current.plan_commit = at, event.get("commit", "")
            # a harvest covers what was there when it was asked for (later comments may not have been read)
            current.harvested_until = current.harvest_requested_at or at
            current.harvest_requested_at = ""
            if current.state in ("collecting", "harvest-requested"):
                current.state = "harvested"
            continue
        current.since, current.by = at, event.get("by", "")
        if kind in ("implement-requested", "harvest-requested"):
            current.requested_from = current.state
            current.state = kind
            if kind == "harvest-requested":
                current.harvest_requested_at = at
        elif kind == "frozen":                           # before 1.18: Freeze for review
            current.state = "harvested"
        elif kind == "unfrozen":
            current.state = "collecting"
        elif kind == "cancelled":
            if current.state == "harvest-requested":
                current.harvest_requested_at = ""
            current.state = current.requested_from or "collecting"
            if current.state == "frozen":                # a request made while frozen (before 1.18)
                current.state = "harvested"
        elif kind == "implementing":
            current.state = "implementing"
        elif kind == "released":
            current.last_release = {"cycle": current.cycle, "run": event.get("run", ""),
                                    "commit": event.get("commit", ""), "at": at,
                                    "version": event.get("version", "")}
            current.cycle += 1
            current.state = "collecting"
            current.plan_updated_at = current.plan_commit = current.harvested_until = ""
            current.harvest_requested_at = ""
    return current


def state(path: Path | None = None) -> CycleState:
    return fold(load_events(path))


def append(kind: str, by: str, path: Path | None = None, **fields: str) -> CycleState:
    """Record a transition if it is allowed in the current state; returns the new state."""
    if kind not in EVENT_TYPES:
        raise FeedbackError(f"unknown cycle event {kind!r}")
    path = path or default_path()
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a+", encoding="utf-8") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            current = state(path)
            if current.state not in ALLOWED[kind]:
                fcntl.flock(handle, fcntl.LOCK_UN)
                raise FeedbackError(f"cannot {kind} while the site is {current.state}")
            if kind == TRUST_EVENT and fields.get("on") not in ("on", "off"):
                fcntl.flock(handle, fcntl.LOCK_UN)
                raise FeedbackError("trust-mode needs on: on or off")
            if kind == "released" and not (fields.get("run") and fields.get("commit")):
                fcntl.flock(handle, fcntl.LOCK_UN)
                raise FeedbackError("released needs run and commit")
            event = {"type": kind, "cycle": current.cycle, "at": now_iso(), "by": by,
                     **{key: str(value)[:4000 if key == "order" else 200] for key, value in fields.items() if value}}
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
            fcntl.flock(handle, fcntl.LOCK_UN)
    return state(path)


def needs_attention(thread) -> bool:
    """Open, or a reader replied after Claude's last word (and not resolved). Marks (manuscript tags) never do."""
    if thread.status == "marked":
        return False
    if thread.status == "open":
        return True
    last_author = thread.replies[-1].author if thread.replies else thread.author
    return thread.status != "resolved" and last_author != "claude"


def _answered(thread) -> bool:
    """Claude has had the last word (it answered the request; the thread may still show as open)."""
    return bool(thread.replies) and thread.replies[-1].author == "claude"


def sign_requests(threads: list) -> list:
    """Sign-offs given on the site that Claude has not written onto the pages: open Approve threads (and Approve & go
    threads from 1.28-1.30 that start with "Approve &"), oldest first. Applied at the harvest (`kea sign --pending`)."""
    return sorted((thread for thread in threads if ("approve" in thread.tags or (
                   "go" in thread.tags and (thread.text or "").startswith("Approve &")))
                   and thread.status == "open" and not _answered(thread)), key=lambda thread: thread.created_at)


def last_activity(thread) -> str:
    times = [thread.created_at, thread.status_at] + [reply.created_at for reply in thread.replies]
    return max(time for time in times if time)


def heartbeat_path() -> Path:
    """Written by the watcher on every poll (not in git): lets the plan page say when Claude last looked."""
    return default_path().parent / "watch_heartbeat.json"


def write_heartbeat(path: Path | None = None, extra: dict | None = None) -> None:
    path = path or heartbeat_path()
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"at": now_iso(), **(extra or {})}))
    os.replace(temporary, path)


def read_heartbeat_info(path: Path | None = None) -> dict:
    """Everything the watcher wrote ({} when no watcher has run): at, pid, deadline, state, cycle, started."""
    path = path or heartbeat_path()
    try:
        info = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return info if isinstance(info, dict) and info.get("at") else {}


# How the watcher's heartbeats are read (watcher_status). A live watcher sends one at least every --slow-interval
# seconds (60 by default); one that stops on purpose sends a last one with "exit" (planning, implementing, deadline).
# A crash, a closed terminal, a sleeping machine or a lost network sends nothing: the heartbeats just stop, and the
# hub infers "gone" from the silence (a dead-man's switch).
STALE_SECONDS = 180                      # no heartbeat for this long (or 3 x the watcher's slow interval): not watching
WORKING_LIMITS = {"planning": 30 * 60, "implementing": 4 * 3600, "going": 4 * 3600, "slides": 2 * 3600}   # a deliberate pause longer than this: gone
EXIT_REASONS = ("planning", "implementing", "going", "slides", "deadline")


def watcher_status(info: dict, now: float | None = None) -> dict:
    """The agent's session as seen from its heartbeats: {state, seen_at, seconds, deadline, exit, text, doing, page}.

    state: none (never ran), watching (heartbeat fresh), working (stopped on purpose to plan comments or implement,
    within WORKING_LIMITS; going = an Approve & go of 1.28-1.30), ended (deadline reached or passed), gone (heartbeats stopped without a reason while the
    deadline is ahead, or a deliberate pause ran past its limit)."""
    import datetime as dt
    import time as time_module
    now = time_module.time() if now is None else now
    seen_at = str(info.get("at") or "")
    if not seen_at:
        return {"state": "none", "seen_at": "", "seconds": None, "deadline": None, "exit": "", "text": ""}
    try:
        seen = dt.datetime.fromisoformat(seen_at.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return {"state": "none", "seen_at": "", "seconds": None, "deadline": None, "exit": "", "text": ""}
    seconds = max(0, round(now - seen))
    try:
        deadline = float(info.get("deadline")) if info.get("deadline") is not None else None
    except (TypeError, ValueError):
        deadline = None
    reason = str(info.get("exit") or "")
    try:
        stale = max(STALE_SECONDS, 3 * float(info.get("slow_interval") or 0))
    except (TypeError, ValueError):
        stale = STALE_SECONDS
    if reason == "deadline" or (deadline is not None and now >= deadline):
        state = "ended"
    elif reason in WORKING_LIMITS:
        state = "working" if seconds <= WORKING_LIMITS[reason] else "gone"
    elif seconds <= stale:
        state = "watching"
    else:
        state = "gone"
    minutes = _duration(seconds)
    doing, page = str(info.get("doing") or "")[:300], str(info.get("page") or "")[:200]
    text = {"watching": f"watching; last heartbeat {minutes} ago",
            "working": (f"working: {doing}; last word {minutes} ago" if doing
                        else f"working ({reason}); the watcher paused {minutes} ago and comes back after"),
            "ended": f"session ended; last heartbeat {minutes} ago",
            "gone": (f"stopped unexpectedly: {reason} for {minutes} (longer than expected)" if reason in WORKING_LIMITS
                     else f"stopped unexpectedly: no heartbeat for {minutes}, the session's deadline is still ahead")}[state]
    return {"state": state, "seen_at": seen_at, "seconds": seconds, "deadline": deadline, "exit": reason,
            "text": text, "doing": doing if state == "working" else "", "page": page if state == "working" else ""}


def _duration(seconds: float) -> str:
    seconds = int(seconds)
    if seconds < 90:
        return f"{seconds} s"
    if seconds < 90 * 60:
        return f"{round(seconds / 60)} min"
    if seconds < 48 * 3600:
        return f"{seconds / 3600:.1f} h"
    return f"{seconds / 86400:.1f} days"


def read_heartbeat(path: Path | None = None) -> str:
    path = path or heartbeat_path()
    try:
        return json.loads(path.read_text()).get("at", "")
    except (OSError, ValueError):
        return ""


def needs_planning(threads: list, current: CycleState) -> list:
    """Threads not in the plan: needing attention, with activity after the moment the last harvest covers."""
    threads = [thread for thread in threads if not is_presentation(thread.page)]   # Build slides takes these
    cutoff = current.harvested_until or current.plan_updated_at
    if not cutoff:
        return [thread for thread in threads if needs_attention(thread)]
    if not current.harvested_until:              # a plan updated without a harvest (asked in chat): as before 1.18
        return [thread for thread in threads if needs_attention(thread) and last_activity(thread) > cutoff]
    # after a harvest: what readers did from the moment of the request on (one-second timestamps: the same second
    # counts as later, so nothing is missed); Claude's own replies and status changes do not count
    return [thread for thread in threads if needs_attention(thread) and reader_activity(thread) >= cutoff
            and not claude_activity(thread) > reader_activity(thread)]


def claude_activity(thread) -> str:
    """Claude's last reply or status change on the thread ('' if none)."""
    times = [reply.created_at for reply in thread.replies if reply.author == "claude"]
    if thread.status_by == "claude":
        times.append(thread.status_at)
    return max((time for time in times if time), default="")


def reader_activity(thread) -> str:
    times = [thread.created_at] + [reply.created_at for reply in thread.replies if reply.author != "claude"]
    if thread.status_by and thread.status_by != "claude":
        times.append(thread.status_at)
    return max(time for time in times if time)


AGENT_TRAILER = re.compile(r"^Run:\s*\S+", flags=re.M)   # every agent commit names its run (see the skill)


def direct_edits(since_iso: str) -> list[dict]:
    """Commits after ``since_iso`` that change doc/ and were not made by the agent (no ``Run:`` trailer):
    a reader's own edits (e.g. in Obsidian), to be checked and listed in the plan like a comment."""
    import subprocess
    from kea.feedback import store
    repository = PROJECT_ROOT
    if not since_iso:       # no plan yet: only commits after the first comment can be reactions to the site
        events = store.load_events()
        if not events:
            return []
        since_iso = min(event.get("created_at", "") for event in events)
    arguments = ["git", "log", "--format=%x1e%h%x1f%an%x1f%aI%x1f%s%x1f%b%x1f", "--name-only"]
    if since_iso:
        arguments.append(f"--since={since_iso}")
    output = subprocess.run(arguments + ["--", "doc"], cwd=repository, capture_output=True, text=True).stdout
    edits = []
    for record in output.split("\x1e"):
        if "\x1f" not in record:
            continue
        fields = record.strip("\n").split("\x1f")
        body_and_files = fields[5] if len(fields) > 5 else ""
        if AGENT_TRAILER.search(fields[4] if len(fields) > 4 else ""):
            continue
        files = [line for line in body_and_files.splitlines() if line.startswith("doc/")]
        edits.append({"commit": fields[0].strip(), "author": fields[1], "date": fields[2], "subject": fields[3],
                      "files": files})
    return edits
