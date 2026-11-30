"""Signatures that bind to what was signed (Kea 1.29): a sign-off holds for the wording the reader saw, and only
for that wording; minor edits carry it, with a reason, and anything else makes the page wait again.

A signature is one entry of ``approved:`` (a list, one entry per person) in a page's front matter:

    approved:
      - {by: Ann, orcid: 0000-…, date: 2026-11-15, version: <page version id>, how: site, thread: t2026_…,
         content: <hash of what the page says>, minor: [{content: <hash>, because: "typo", date: …, run: …}]}

1. What is signed (:func:`content`): the page's title, summary, text and fields, without the fields that record
   progress or bookkeeping (status, answer, the signatures themselves, order, uid, rechecked, …) and without the
   links that say what the page goes on to support (supports, opposes, answers, shown_in). A step that runs, a
   hypothesis that gets its outcome, a question that gets its answer keep their signature; a changed prediction,
   criterion, method, number or link does not.

2. The state of a signature (:func:`state`): ``current`` (the page says what was signed), ``minor`` (only edits
   declared minor since), ``legacy`` (made before 1.29, without ``content:``; it counts, unbound, until
   ``kea sign --adopt`` binds it to the wording of today) or ``changed`` (the page says something else: the
   signature no longer counts, the page waits again, and the site says so). :func:`approved` is true when any
   signature (or ``confirmed:``) still holds.

3. Minor edits (:func:`minor_reasons`): the agent judges an edit minor (wording, a typo, a clearer sentence, a
   link to a page that already existed) and records it with ``kea sign <id> --minor --because "…"``. Kea checks
   the edit mechanically against the signed wording (from git) and refuses it as minor when a number, a
   negation or other meaning-bearing word (direction, quantifier, modal, causal verb), a link, a non-text field,
   a short field (certainty, analysis, …) or more than a few words changed. The signer sees each minor edit and its reason on the page and can Revise it.

4. One page per click (since 1.31.1; 1.29-1.31.0 signed a whole stage at once, with a ``Signs:`` line naming each
   page and the version seen, still read by ``kea sign``). :func:`sign_order` lists the pages that wait, top down
   through the tree; the site's "Approve & next" signs one and opens the next.

5. Trust mode (Kea 1.42; ``trust_mode: true`` in kea.yaml for the whole project, or on a question's page for that question):
   the owner signs a question's plan once and directs it with comments. An edit the agent makes to a plan page in
   answer to a comment of the person who signed it keeps that person's signature, marked as such:
   ``kea sign <id> --asked <thread> --because "…"`` adds ``asked: [{content, thread, because, date}]`` to the
   signature (:func:`carry_asked`). State ``asked``: the signature holds, and the page shows what changed since it
   was read and which comment asked for it; the pages built on it are not held (propagation._same), only rechecked.
   Never for results and conclusions, never for a hypothesis whose test ran, never from someone else's comment.
   Before a step runs on a plan with such edits, an independent review must have read them (review.py).

6. Who writes a signature: never the agent by hand. ``kea sign --thread <id>`` applies a reader's Approve or
   Approve & go (the thread names the reader, the page versions they saw and the bundle); ``kea sign <id> --by
   <name> --how chat`` records the owner's word in the conversation (shown as recorded by the agent).
   ``kea check`` reports a site signature whose thread is missing from the comment log or names someone else.

Input: the tree of pages, git history of doc/, data/feedback/events.jsonl. Output: :func:`approved`,
:func:`state`, :func:`sign_order`, :func:`problems_and_notes`, and the ``kea sign`` command (:func:`main`).
"""
from __future__ import annotations

import datetime as dt
import difflib
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import yaml

# front-matter fields that record progress or bookkeeping, not what the page says
# run: how a step is executed (kea run, 1.40): the record of each run says exactly what ran
UNSIGNED_FIELDS = {"order", "confirmed", "approved", "uid", "rechecked", "link", "aliases", "status", "answer", "label",
                   "run", "number", "trust_mode"}
# links that say what the page goes on to support: written later, by the pages that build on it
UNSIGNED_RELATIONS = {"supports", "opposes", "answers", "shown_in", "supersedes"}
# words that carry meaning beyond their length: a change of any of them is never minor
MEANING_WORDS = set("""
not no nor never none neither without cannot cant dont doesnt didnt isnt arent wasnt werent wont fail fails failed
absent lack lacks lacking increase increases increased decrease decreases decreased higher lower more less fewer
greater smaller larger up down above below positive negative all every each some only most few many any
may might could must will would should significant significantly nonsignificant causes cause caused drives drive
regulates regulate leads lead depends predicts predict supports support supported opposes oppose contradicts before
after unless except
""".split())
MINOR_WORDS_ABS, MINOR_WORDS_SHARE = 5, 0.15          # at most this many changed words (or this share of the text)
SHORT_FIELD_WORDS = 4                                  # a field this short (certainty: high) must stay as it is
NUMBER = re.compile(r"(?<![A-Za-z_])[-+]?\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?%?")
LINK = re.compile(r"\[\[([^\]|#]+)")
WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


# ------------------------------------------------------------------ what is signed

def signed_part(header: dict, body: str) -> tuple[dict, str]:
    """The header without unsigned fields and links, and the body with whitespace runs made one space."""
    kept = {key: value for key, value in header.items() if key not in UNSIGNED_FIELDS}
    relations = kept.get("relations")
    if isinstance(relations, dict):
        kept["relations"] = {key: value for key, value in relations.items() if key not in UNSIGNED_RELATIONS}
        if not kept["relations"]:
            del kept["relations"]
    return kept, re.sub(r"\s+", " ", body or "").strip()


def content_of(header: dict, body: str) -> str:
    """16 hex characters of the sha256 of what the page says (signed_part)."""
    kept, text = signed_part(header, body)
    blob = json.dumps(kept, sort_keys=True, ensure_ascii=False, default=str) + "\n" + text
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def content(node) -> str:
    return content_of(node.header, node.body)


def signatures(node) -> list[dict]:
    """approved: as a list of mappings (one mapping before 1.28; a bare string counts as a name)."""
    value = node.header.get("approved")
    items = value if isinstance(value, list) else [value] if value else []
    return [item if isinstance(item, dict) else {"by": str(item)} for item in items]


def asked_edits(signature: dict) -> list[dict]:
    """The edits made as the signer asked (trust mode, Kea 1.42), oldest first."""
    return [edit for edit in signature.get("asked") or [] if isinstance(edit, dict) and edit.get("content")]


def valid_contents(signature: dict) -> list[str]:
    """The wordings a signature holds for: the signed one, then each minor edit and each edit made as the signer
    asked (trust mode) after it."""
    found = [str(signature["content"])] if signature.get("content") else []
    for edit in list(signature.get("minor") or []) + asked_edits(signature):
        if isinstance(edit, dict) and edit.get("content"):
            found.append(str(edit["content"]))
    return found


def state(signature: dict, node) -> str:
    """current | minor | asked | legacy | changed (see the module docstring). ``asked``: it holds, and the page
    carries an edit the signer asked for in a comment but has not read as signed (trust mode)."""
    if not signature.get("content"):
        return "legacy"
    now = content(node)
    if now not in valid_contents(signature):
        return "changed"
    if asked_edits(signature):
        return "asked"
    return "current" if str(signature["content"]) == now else "minor"


def holds(signature: dict, node) -> bool:
    return state(signature, node) != "changed"


def confirmation_holds(node) -> bool:
    confirmed = node.header.get("confirmed")
    if not confirmed:
        return False
    return not (isinstance(confirmed, dict) and confirmed.get("content")) or holds(confirmed, node)


def own_approved(node) -> bool:
    """A signature (or confirmed:) that still holds for what the page says now."""
    return confirmation_holds(node) or any(holds(item, node) for item in signatures(node))


def approved(node) -> bool:
    """The page's own sign-off holds, and so does what it was built on (propagation.bind sets node.chain_ok: false
    when a page it is built on changed since, or no longer counts as signed)."""
    return own_approved(node) and getattr(node, "chain_ok", True)


def ever_signed(node) -> bool:
    """Signed at some point, whether or not the signature still holds (the page changed after the sign-off)."""
    return bool(signatures(node) or node.header.get("confirmed"))


def stale(node) -> list[dict]:
    """The signatures that no longer hold, when none holds ([] when the page is signed or was never signed)."""
    items = signatures(node)
    if not items or approved(node):
        return []
    return [item for item in items if not holds(item, node)]


LEVEL = re.compile(r"^Level:\s*(plan|interpretation)\s*$", re.M)


def batch_level(text: str) -> str:
    """'interpretation' for a question's interpretation signed in one go (a 'Level: interpretation' line, Kea
    1.39.0), else 'plan' (its design: "Sign this design", "Sign the plan")."""
    found = LEVEL.search(text or "")
    return found.group(1) if found else "plan"


def batch_label(signature: dict, tree=None) -> str:
    """The page whose design a batch signature came with ("Q1" with the tree, else its id), from its key."""
    key = str(signature.get("batch") or "")
    other = tree.nodes.get(key) if tree is not None else None
    return (other.number or other.label) if other is not None else key.split(":")[-1]


def describe(signature: dict, node, tree=None) -> str:
    """One line for a tooltip or a table: who, which version, when, how (alone or with a question's design), and its
    state."""
    how = {"chat": "recorded by the agent from the chat", "site": "on the site"}.get(str(signature.get("how") or ""), "")
    parts = [str(signature.get("by") or "?")]
    parts += [f"version {signature['version']}"] if signature.get("version") else []
    parts += [str(signature["date"])] if signature.get("date") else []
    parts += [how] if how else []
    if signature.get("batch"):
        what = "interpretation" if signature.get("level") == "interpretation" else "design"
        parts.append(f"signed in one go with the {what} of {batch_label(signature, tree)}")
    which = state(signature, node)
    if which == "asked":
        edits = asked_edits(signature)
        parts.append(f"{len(edits)} change(s) made as {signature.get('by') or '?'} asked since (trust mode): "
                     + "; ".join(f"{edit.get('because') or ''} (comment {edit.get('thread') or '?'})" for edit in edits))
    elif which == "minor":
        edits = [edit for edit in signature.get("minor") or [] if isinstance(edit, dict)]
        parts.append(f"{len(edits)} minor edit(s) since: " + "; ".join(str(edit.get("because") or "") for edit in edits))
    elif which == "legacy":
        parts.append("signed before Kea 1.29, not bound to the wording")
    elif which == "changed":
        parts.append("the page has changed since; this signature no longer holds")
    return ", ".join(parts)


# ------------------------------------------------------------------ minor or not

def _words(text: str) -> list[str]:
    return [word.lower().replace("'", "") for word in WORD.findall(text or "")]


def _changed_words(old: str, new: str) -> int:
    before, after = _words(old), _words(new)
    matcher = difflib.SequenceMatcher(a=before, b=after, autojunk=False)
    return sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag != "equal")


def text_reasons(name: str, old: str, new: str) -> list[str]:
    """Why a change of one text is not minor ([] when it is)."""
    reasons = []
    if Counter(NUMBER.findall(old)) != Counter(NUMBER.findall(new)):
        gone = sorted(set(NUMBER.findall(old)) - set(NUMBER.findall(new)))
        came = sorted(set(NUMBER.findall(new)) - set(NUMBER.findall(old)))
        reasons.append(f"{name}: numbers changed ({', '.join(gone) or '–'} → {', '.join(came) or '–'})")
    meaning_old = Counter(word for word in _words(old) if word in MEANING_WORDS)
    meaning_new = Counter(word for word in _words(new) if word in MEANING_WORDS)
    if meaning_old != meaning_new:
        changed = sorted(set((meaning_old - meaning_new) + (meaning_new - meaning_old)))
        reasons.append(f"{name}: words that carry meaning changed ({', '.join(changed)})")
    if set(LINK.findall(old)) != set(LINK.findall(new)):
        reasons.append(f"{name}: links changed")
    count = len(_words(old))
    changed = _changed_words(old, new)
    if changed > max(MINOR_WORDS_ABS, MINOR_WORDS_SHARE * count):
        reasons.append(f"{name}: {changed} of {count} words changed (minor allows {max(MINOR_WORDS_ABS, int(MINOR_WORDS_SHARE * count))})")
    return reasons


def _without_moved(old_text: str, new_text: str, answer: str) -> str:
    """The signed text without the sentences that left it for the answer: field, word for word (progress moved out
    of an experiment's text, Kea 1.32.2: what the page says did not change)."""
    moved = re.sub(r"\s+", " ", answer).strip()
    if not moved:
        return old_text
    sentences = re.split(r"(?<=[.!?])\s+", old_text)
    kept = [sentence for sentence in sentences if not (sentence.strip() and sentence.strip() in moved
                                                       and sentence.strip() not in new_text)]
    return " ".join(kept).strip()


def minor_reasons(old_header: dict, old_body: str, new_header: dict, new_body: str) -> list[str]:
    """Why the edit from the signed wording to the new one is not minor ([] when it is)."""
    old, old_text = signed_part(old_header, old_body)
    new, new_text = signed_part(new_header, new_body)
    old_text = _without_moved(old_text, new_text, str(new_header.get("answer") or ""))
    reasons = []
    for key in sorted(set(old) | set(new)):
        before, after = old.get(key), new.get(key)
        if before == after:
            continue
        if isinstance(before, str) and isinstance(after, str) and len(_words(before)) >= SHORT_FIELD_WORDS:
            reasons += text_reasons(key, before, after)
        else:
            reasons.append(f"{key}: changed ({json.dumps(before, default=str, ensure_ascii=False)[:60]} → "
                           f"{json.dumps(after, default=str, ensure_ascii=False)[:60]})")
    if old_text != new_text:
        reasons += text_reasons("text", old_text, new_text)
    return reasons


# ------------------------------------------------------------------ the order of sign-offs: one page per click

def sign_order(tree) -> list:
    """Every page that waits for a sign-off (pace: guided), in the reading order (:func:`reading_order`): the
    site's "Approve & next" and the N/P keys walk this list; one Approve signs one page (since 1.31.1)."""
    return [node for node in reading_order(tree) if node.waiting]


def reading_order(tree) -> list:
    """Every page in the order a reader should read (and sign) them: top down through the tree. Per experiment:
    the experiment, its premises and decisions; then each question in turn with its hypotheses, planned steps,
    results and conclusions (the route's order); a page that fits nowhere comes right after its parent, else at
    the end. Always the same order: the site's n/p keys walk it, and the sign-off order is this list filtered."""
    from kea.docsite import graph, questions
    from kea.docsite.nodes import natural
    rank = {"experiment": 0, "premise": 1, "decision": 2, "question": 3, "hypothesis": 4, "step": 5, "result": 6,
            "figure": 7, "conclusion": 8}
    order: list = []

    seen: set[str] = set()

    def add(node) -> None:
        if node.key not in seen:
            seen.add(node.key)
            order.append(node)
    for project, home in tree.projects.items():
        add(home)
        top = [node for node in tree.nodes.values() if node.project == project and node.type in ("premise", "decision")
               and node.parent in (None, "home")]
        for node in sorted(top, key=lambda node: (rank[node.type], natural(node.number or node.id))):
            add(node)
        for question in questions.questions(tree, project):
            add(question)
            for stage in graph.question_route(tree, question)["stages"]:
                for node in sorted(stage["pages"], key=lambda node: (rank.get(node.type, 9), natural(node.number or node.id))):
                    add(node)
    rest = sorted((node for node in tree.nodes.values() if node.key not in seen),
                  key=lambda node: (node.project, rank.get(node.type, 9), natural(node.number or node.id)))
    for node in rest:                              # after its parent (and the parent's earlier children), if listed
        parent = tree.nodes.get(f"{node.project}:{node.parent}") if node.parent else None
        if parent in order:
            index = order.index(parent) + 1
            while index < len(order) and order[index].parent == node.parent and order[index].project == node.project:
                index += 1
            order.insert(index, node)
        else:
            order.append(node)
    return order


def _question_waits(question) -> bool:
    """A question waits as a question (to be approved before its plan), not for its plan or results."""
    return question.waiting and not signatures(question)


# ------------------------------------------------------------------ checks (kea build / kea check)

def problems_and_notes(tree, events_path: Path | None = None) -> tuple[list[str], list[str]]:
    """Site signatures not backed by the comment log (problems); pages whose signature no longer holds, and
    signatures made before 1.29 (notes)."""
    from kea.feedback import store
    problems, notes = [], []
    path = events_path or store.default_path()
    threads = {}
    if path.exists():
        try:
            threads = {thread.thread_id: thread for thread in store.threads(path)}
        except (OSError, ValueError):
            threads = {}
    legacy = 0
    for node in tree.nodes.values():
        for signature in signatures(node):
            if not signature.get("content"):
                legacy += 1
            thread_id = str(signature.get("thread") or "")
            if thread_id and threads:
                thread = threads.get(thread_id)
                if thread is None:                       # a note: the local log may lag behind a hub
                    notes.append(f"{node.key}: signature of {signature.get('by')} names thread {thread_id}, which "
                                    "is not in the comment log (a signature is applied with kea sign --thread)")
                elif not ({"approve", "go"} & set(thread.tags)) or thread.author != signature.get("by") \
                        or (thread.page != node.key and node.key not in _signed_labels(thread)):
                    problems.append(f"{node.key}: signature of {signature.get('by')} does not match thread "
                                    f"{thread_id} (by {thread.author} on {thread.page}, tags {thread.tags})")
                elif signature.get("batch") and (not _signed_labels(thread) or signature.get("batch") != thread.page):
                    problems.append(f"{node.key}: signature of {signature.get('by')} says batch: "
                                    f"{signature.get('batch')}, but thread {thread_id} "
                                    + ("signed this page alone" if not _signed_labels(thread) else
                                       f"signed a design on {thread.page}") + " (kea sign --thread writes it)")
        gone = stale(node)
        if gone:
            names = ", ".join(dict.fromkeys(str(item.get("by") or "?") for item in gone))
            notes.append(f"{node.key}: changed since {names} signed it: it waits for a new sign-off (or, when the "
                         f"edit is minor, kea sign {node.id} --minor --because \"…\")")
    if legacy:
        notes.append(f"{legacy} signature(s) made before Kea 1.29 are not bound to the wording they signed; kea sign "
                     "--adopt binds them to the wording of today")
    return problems, notes


def _signed_labels(thread) -> list[str]:
    return [label for label, _ in parse_signs(thread.text)]


SIGNS = re.compile(r"^Signs:\s*(.+)$", re.M)


def parse_signs(text: str) -> list[tuple[str, str]]:
    """[(page key, version)] from a thread's 'Signs: exp:q-a@ver, exp:h-b@ver' line ([] without one)."""
    found = SIGNS.search(text or "")
    if not found:
        return []
    items = []
    for part in found.group(1).split(","):
        label, _, version = part.strip().partition("@")
        if label:
            items.append((label.strip(), version.strip()))
    return items


# ------------------------------------------------------------------ git: the wording that was signed

def _git(*args: str) -> str:
    from kea.docsite.nodes import PROJECT_ROOT
    result = subprocess.run(["git", "-C", str(PROJECT_ROOT), *args], capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else ""


def history(path: Path, limit: int = 200):
    """(commit, header, body) of the file at each commit that changed it, newest first."""
    from kea.docsite.nodes import PROJECT_ROOT, split_front_matter
    try:
        relative = path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:                      # a page outside the repository: no history
        return
    for commit in _git("log", f"-n{limit}", "--format=%H", "--", relative).split():
        text = _git("show", f"{commit}:{relative}")
        if not text:
            continue
        try:
            header, body = split_front_matter(text, path)
        except ValueError:
            continue
        yield commit, header, body


def find_wording(node, contents: list[str] | None = None, version: str = ""):
    """(header, body) of the page as it was when it said one of ``contents`` (or had page ``version``): the
    working copy first, then git history. None when not found."""
    from kea.docsite import identity

    def matches(header, body) -> bool:
        if version:
            probe = type("Probe", (), {"header": header, "body": body})()
            return identity.version_of(probe) == version
        return content_of(header, body) in (contents or [])
    if matches(node.header, node.body):
        return node.header, node.body
    for _, header, body in history(node.source):
        if matches(header, body):
            return header, body
    return None


# ------------------------------------------------------------------ writing approved:

def _flow(entry: dict) -> str:
    return yaml.safe_dump(entry, default_flow_style=True, allow_unicode=True, width=100000, sort_keys=False).strip()


def write_signatures(source: Path, entries: list[dict]) -> None:
    """Replace the page's approved: block with ``entries`` (one flow mapping per line); nothing else changes."""
    text = source.read_text(encoding="utf-8")
    lines = text.split("\n")
    end = lines.index("---", 1)
    head, rest = lines[1:end], lines[end:]
    kept, skipping = [], False
    for line in head:
        if re.match(r"^approved:", line):
            skipping = True
            continue
        if skipping and (line.startswith((" ", "\t", "-")) or not line.strip()):
            continue
        skipping = False
        kept.append(line)
    if entries:
        kept.append("approved:")
        kept += [f"  - {_flow(entry)}" for entry in entries]
    source.write_text("\n".join(["---"] + kept + rest), encoding="utf-8")


def _upstream_field(tree, node) -> dict:
    """{"upstream": {page: hash}} of what the page is built on now (propagation.py), {} when it is built on nothing."""
    from kea.docsite import propagation
    found = propagation.upstream_hashes(tree, node)
    return {"upstream": found} if found else {}


def add_signature(node, entry: dict) -> None:
    """Add (or replace, for the same person) a signature on the page, and on the node in memory, so a second
    sign-off of the same page in one run (two readers, or a page in two designs) keeps the first."""
    entries = [item for item in signatures(node) if item.get("by") != entry.get("by")] + [entry]
    write_signatures(node.source, entries)
    node.header["approved"] = entries


# ------------------------------------------------------------------ Trust mode (Kea 1.42)

def find_page(tree, target: str):
    """A page from its id (s-a), key (exp:s-a) or number (S16, exp:S16); None when none or more than one match."""
    found = tree.resolve(target, next(iter(tree.projects), ""))
    if found is not None:
        return found
    project, _, name = target.rpartition(":")
    matches = [node for node in tree.nodes.values() if name.lower() in {(node.number or "").lower(),
                                                                         (node.label or "").lower()} - {""}
               and (not project or node.project == project)]
    return matches[0] if len(matches) == 1 else None


def trust_mode_on(tree, node) -> bool:
    """Trust mode holds for this page. The first that says: the switch on the site for its question, ``trust_mode:``
    on its question's page, the switch on the site for the whole project, ``trust_mode:`` in kea.yaml."""
    from kea.docsite import graph
    question = graph.owner_question(tree, node)
    switches = getattr(tree, "trust_switches", None) or {}
    if question is not None and question.key in switches:
        return switches[question.key]
    if question is not None and "trust_mode" in question.header:
        return bool(question.header.get("trust_mode"))
    if "" in switches:
        return switches[""]
    return bool(getattr(tree, "trust_mode", False))


TRUST_HELP = ("In trust mode you sign a question's plan once and then direct it with comments. A change Claude makes "
              "to a signed plan page because you asked for it in a comment keeps your sign-off, marked &ldquo;changed "
              "as asked&rdquo; with what changed, and the pages built on it are not held. An independent review reads "
              "such changes before a step runs. Results and conclusions are still signed after the run.")


def trust_switch_html(tree, question=None) -> str:
    """Trust mode on a question's sign-off page (question) or on Progress (the whole project): the state as built,
    and what the files say without the site's switches, so cycle.js (trustSwitches) can show the live state from
    /api/status and give PIs the switch (POST /api/cycle/trust)."""
    from kea.docsite.render import esc
    switches = getattr(tree, "trust_switches", None) or {}
    on = trust_mode_on(tree, question) if question is not None else switches.get("", bool(tree.trust_mode))
    in_file = (question.header.get("trust_mode") if question is not None and "trust_mode" in question.header else None)
    label = (question.number or question.label) if question is not None else "the whole project"
    return (f"<div class='so-trust{' so-trust-on' if on else ''} not-annotatable' data-question='{esc(question.key if question is not None else '')}' "
            f"data-label='{esc(label)}' data-on='{int(bool(on))}' "
            f"data-file-question='{'' if in_file is None else int(bool(in_file))}' "
            f"data-file-project='{int(bool(tree.trust_mode))}'>"
            f"<p class='so-trust-state'><b>Trust mode is {'on' if on else 'off'}</b> for {esc(label)}.</p>"
            f"<p class='help'>{TRUST_HELP}</p><p class='so-trust-buttons'></p></div>")


def names_page(text: str, node) -> bool:
    """The comment names the page: its number (S16), id (s-a), key (exp:s-a) or a [[link]] to it."""
    names = {name for name in (node.number, node.id, node.key, node.label) if name}
    return any(re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text or "", re.I) for name in names)


def asked_refusals(tree, node, thread, signature: dict | None) -> list[str]:
    """Why an edit of this page cannot keep the signature as asked in this thread ([] when it can)."""
    from kea.docsite import graph
    reasons = []
    if not trust_mode_on(tree, node):
        reasons.append("Trust mode is off for this page's question (trust_mode: true on the question, or in kea.yaml): a "
                       "change needs a new sign-off (kea change)")
    if graph.level_of(node) != "plan":
        reasons.append(f"a {node.type} is signed again after a change, also in trust mode")
    if node.type == "hypothesis" and any(node.key in other.relations.get("tests", []) and other.status in graph.RUNNING
                                         for other in tree.nodes.values()):
        reasons.append("its test ran: a changed hypothesis is a new, post hoc hypothesis (a new page)")
    if thread is None:
        return reasons + ["no such comment thread"]
    if {"approve", "go"} & set(thread.tags):
        reasons.append("an Approve is a sign-off, not a request for a change")
    if signature is None:
        reasons.append(f"{thread.author} has no signature on this page that the edit lapsed: only the signer's own "
                       "comment keeps their signature")
    elif str(thread.created_at)[:10] < str(signature.get("date") or ""):
        reasons.append(f"the comment ({str(thread.created_at)[:10]}) is older than the signature "
                       f"({signature.get('date')}): it cannot have asked for a change of the signed wording")
    question = graph.owner_question(tree, node)
    if thread.page not in {node.key} | ({question.key} if question is not None else set()) \
            and not names_page(thread.text, node):
        reasons.append(f"the comment is on {thread.page} and does not name {node.number or node.label}")
    return reasons


def carry_asked(tree, node, thread, because: str, run: str = "", today: str = "") -> list[str]:
    """Keep the thread author's signature over the edit they asked for (trust mode). Writes the page; returns the
    reasons it refused ([] when done)."""
    today = today or dt.date.today().isoformat()
    signature = next((item for item in signatures(node) if thread is not None and item.get("by") == thread.author
                      and state(item, node) == "changed"), None)
    reasons = asked_refusals(tree, node, thread, signature)
    if not reasons and find_wording(node, valid_contents(signature)) is None:
        reasons.append("the signed wording is not in git (commit the signed page before editing it), so the change "
                       "cannot be shown")
    if reasons:
        return reasons
    edit = {"content": content(node), "thread": thread.thread_id, "because": because, "date": today,
            **({"run": run} if run else {})}
    entries = [{**item, "asked": list(item.get("asked") or []) + [edit]} if item is signature else item
               for item in signatures(node)]
    write_signatures(node.source, entries)
    node.header["approved"] = entries
    return []


def asked_since(node) -> list[tuple[dict, dict]]:
    """[(signature, edit)] for every edit made as a signer asked that still stands (state asked)."""
    return [(item, edit) for item in signatures(node) if state(item, node) == "asked" for edit in asked_edits(item)]


def signed_wording(node, signature: dict):
    """(header, body) of the page as the signer read it (the signed content, or a minor edit before the first edit
    made as asked), None when git does not have it."""
    read = [str(signature["content"])] + [str(edit.get("content")) for edit in signature.get("minor") or []
                                          if isinstance(edit, dict) and edit.get("content")]
    return find_wording(node, read)


def asked_notice_html(tree, node, prefix: str) -> str:
    """The box on a page whose signature was kept over edits the signer asked for (trust mode): who asked, in which
    comment, why, and a word diff from the wording they signed."""
    from kea.docsite import comments
    from kea.docsite.render import esc
    kept = [item for item in signatures(node) if state(item, node) == "asked"]
    if not kept:
        return ""
    parts = []
    for item in kept:
        who = esc(str(item.get("by") or "?"))
        asked = "; ".join(f"{esc(str(edit.get('because') or ''))} <span class='help'>(comment "
                          f"{esc(str(edit.get('thread') or '?'))}, {esc(str(edit.get('date') or ''))})</span>"
                          for edit in asked_edits(item))
        old = signed_wording(node, item)
        if old is None:
            diff = "<p class='help'>The signed wording is not in git, so the change cannot be shown.</p>"
        else:
            before = f"{old[0].get('title', '')}\n{old[0].get('short', '')}\n{old[1].strip()}"
            after = f"{node.title}\n{node.short}\n{node.body.strip()}"
            diff = comments.text_diff_html(before, after) or "<p class='help'>Only fields changed.</p>"
        parts.append(f"<p>Changed as {who} asked: {asked}. {who}'s sign-off is kept (trust mode): the pages built on it "
                     "are not held. Not what you asked? Press Revise and say what is wrong.</p>"
                     f"<details class='page-diff'><summary>What changed since {who} signed</summary>{diff}</details>")
    return ("<div class='upstream-notice asked-notice not-annotatable'><b>Changed as asked, not yet read.</b>"
            + "".join(parts) + "</div>")


# ------------------------------------------------------------------ kea sign

def apply_thread(tree, thread, resolve) -> int:
    """Write the signatures of one site sign-off (an Approve, or an Approve & go): every page on its 'Signs:' line,
    else the thread's page, each bound to the version the reader saw (from git when the page changed since).
    A 'Signs:' line ("Sign this design" on a question's page since 1.33.2; the stage bundles of 1.29-1.31.0) marks
    every signature batch: <the page it was given on>, and signs only what a batch may: never a result or a
    conclusion, and from a question's page only the pages of that question's design (graph.question_design_parts);
    a page the same reader has signed already, as it is now, is kept as it was (a page signed alone stays unmarked).
    Prints what it signed and what it did not; returns the number of pages not signed."""
    from kea.docsite import graph, identity
    listed = parse_signs(thread.text)
    items = listed or [(thread.page, thread.page_version)]
    owner = tree.nodes.get(thread.page)
    question = owner if owner is not None and owner.type == "question" else None
    # "Sign the interpretation" on a question's sign-off page (1.39.0): only that question's results and conclusions
    interpretation = bool(listed) and batch_level(thread.text) == "interpretation"
    batch = ({"batch": thread.page, **({"level": "interpretation"} if interpretation else {})} if listed else {})
    if interpretation:
        allowed = {node.key for node in graph.question_signoffs(tree, question).get("interpretation", [])} \
            if question is not None else set()
    else:
        allowed = (graph.question_design_parts(tree, owner)[2] if listed and tree.pace == "design"
                   and question is not None else None)     # a stage bundle of 1.29-1.31.0: the pages it names
        if listed and tree.pace != "design" and question is not None:   # pace: guided, the plan of a question
            allowed = {node.key for node in graph.question_signoffs(tree, question).get("plan", [])}
    refused = []
    for label, version in items:
        node = tree.nodes.get(label) or resolve(label)
        if listed and not interpretation and node.type in ("result", "conclusion"):
            refused.append(f"{node.label}: a {node.type} is signed with its question's interpretation, never with a plan")
            continue
        if interpretation and node.type not in ("result", "conclusion"):
            refused.append(f"{node.label}: a {node.type} is part of the plan, never of an interpretation")
            continue
        if allowed is not None and node.key not in allowed:
            what = "the interpretation" if interpretation else "the design"
            refused.append(f"{node.label}: not a page of {what} of {owner.number or owner.label if owner else thread.page}")
            continue
        if version and identity.version_of(node) != version:
            old = find_wording(node, version=version)
            if old is None:
                refused.append(f"{node.label}: the version {version} the reader saw is not in git")
                continue
            signed = content_of(*old)
        else:
            signed = content(node)
        upstream = _upstream_field(tree, node)
        if listed and any(item.get("by") == thread.author and holds(item, node) and item.get("content") == signed
                          and item.get("upstream") == upstream.get("upstream") for item in signatures(node)):
            print(f"{node.label}: signed by {thread.author} already, as it is (kept)")
            continue
        entry = {"by": thread.author, **({"orcid": thread.author_id} if thread.author_id else {}),
                 "date": thread.created_at[:10], **({"version": version} if version else {}), "how": "site",
                 "thread": thread.thread_id, **batch, "content": signed, **upstream}
        add_signature(node, entry)
        print(f"{node.label}: signed by {thread.author}"
              + (f" (in one go with the {'interpretation' if interpretation else 'design'} of {batch_label(batch, tree)})"
                 if batch else "")
              + ("" if signed == content(node) else " (an earlier wording: the page waits again)"))
    for reason in refused:
        print(f"{reason}: NOT signed")
    if refused:
        print(f"NOT SIGNED: {len(refused)} of {len(items)} page(s) of thread {thread.thread_id}; say so in the reply "
              "and ask the reader to sign them again (one page at a time where a batch may not)")
    return len(refused)


def main(argv: list[str]) -> int:
    """kea sign: record sign-offs and minor edits (see the module docstring)."""
    import argparse
    from kea.docsite import identity
    from kea.docsite.nodes import DOC, load_tree
    parser = argparse.ArgumentParser(
        prog="kea sign", description="Record a sign-off bound to the page's wording, or a minor edit that keeps it.",
        epilog="kea sign --thread T: apply a reader's Approve (or Approve & go), with every page on its Signs: line (1.29-1.31.0).  "
               "kea sign ID… --by NAME --how chat: the owner signed off in the conversation.  "
               "kea sign ID --minor --because \"…\": an edit that changes no meaning keeps the signatures.  "
               "kea sign --adopt: bind signatures made before 1.29 to today's wording.  kea sign --list: every "
               "signature and whether it holds.")
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--thread", default="", help="apply the Approve / Approve & go of this comment thread")
    parser.add_argument("--pending", action="store_true",
                        help="apply every open Approve given on the site (at the harvest)")
    parser.add_argument("--by", default="", help="the person who signed off (with --how chat)")
    parser.add_argument("--orcid", default="")
    parser.add_argument("--how", default="chat", choices=["chat"], help="only chat: site sign-offs come with --thread")
    parser.add_argument("--date", default="")
    parser.add_argument("--minor", action="store_true", help="the edit since the signature is minor")
    parser.add_argument("--because", default="", help="with --minor: what changed and why it changes no meaning; "
                        "with --asked: what was changed as asked")
    parser.add_argument("--asked", default="", metavar="THREAD",
                        help="Trust mode (Kea 1.42): the edit was made as the signer asked in this comment thread; their "
                             "signature is kept, marked as such")
    parser.add_argument("--run", default="")
    parser.add_argument("--adopt", action="store_true")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args(argv)
    tree = load_tree(DOC)
    project = next(iter(tree.projects), "")
    today = dt.date.today().isoformat()

    def resolve(item: str):
        node = tree.resolve(item, project) or find_page(tree, item)
        if node is None:
            raise SystemExit(f"no page {item!r}")
        return node

    if args.list:
        for node in sorted(tree.nodes.values(), key=lambda item: (item.project, item.label)):
            for signature in signatures(node):
                print(f"{node.key}  {node.label}  {state(signature, node):8}  {describe(signature, node, tree)}")
        return 0

    if args.adopt:
        count = 0
        for node in tree.nodes.values():
            entries = signatures(node)
            if any(not item.get("content") for item in entries):
                now = content(node)
                write_signatures(node.source, [item if item.get("content") else {**item, "content": now}
                                               for item in entries])
                count += sum(not item.get("content") for item in entries)
        print(f"bound {count} signature(s) to the wording of today")
        return 0

    if args.asked:
        if not args.because.strip():
            parser.error("--asked needs --because: what was changed, as asked")
        if not args.ids:
            parser.error("--asked needs the page id(s)")
        from kea.feedback import backend, store
        client = backend.get()
        if client.remote:
            client.sync()
        thread = next((item for item in store.threads(client.events_path) if item.thread_id == args.asked), None)
        tree = load_tree(DOC)                    # after the sync: a trust mode switched on the site counts
        failed = 0
        for item in args.ids:
            node = resolve(item)
            reasons = carry_asked(tree, node, thread, args.because.strip(), args.run, today)
            if reasons:
                failed += 1
                print(f"{node.label}: signature NOT kept; the page waits for a new sign-off (kea change):\n  "
                      + "\n  ".join(reasons))
            else:
                print(f"{node.label}: changed as {thread.author} asked in {thread.thread_id}; signature kept (trust mode). "
                      "Before a step runs on it: kea review <question>")
        return 1 if failed else 0

    if args.minor:
        if not args.because.strip():
            parser.error("--minor needs --because: what changed, and why it changes no meaning")
        if not args.ids:
            parser.error("--minor needs the page id(s)")
        failed = 0
        for item in args.ids:
            node = resolve(item)
            gone = [entry for entry in signatures(node) if state(entry, node) == "changed"]
            if not gone:
                print(f"{node.label}: no signature waits on a change (nothing to carry)")
                continue
            now = content(node)
            entries, refused = [], []
            for entry in signatures(node):
                if entry in gone:
                    old = find_wording(node, valid_contents(entry))
                    if old is None:
                        refused.append(f"{entry.get('by')}: the signed wording is not in git (commit the signed page "
                                       "before editing it); ask for a new sign-off")
                    else:
                        reasons = minor_reasons(old[0], old[1], node.header, node.body)
                        if reasons:
                            refused += reasons
                        else:
                            entry = {**entry, "minor": list(entry.get("minor") or []) + [
                                {"content": now, "because": args.because.strip(), "date": today,
                                 **({"run": args.run} if args.run else {})}]}
                entries.append(entry)
            if refused:
                failed += 1
                print(f"{node.label}: NOT minor; the page waits for a new sign-off:\n  " + "\n  ".join(dict.fromkeys(refused)))
                continue
            write_signatures(node.source, entries)
            print(f"{node.label}: minor edit recorded; {len(gone)} signature(s) carried")
        return 1 if failed else 0

    if args.thread or args.pending:
        from kea.feedback import backend, cycle, store
        client = backend.get()
        if client.remote:
            client.sync()
        threads = store.threads(client.events_path)
        if args.pending:
            chosen = cycle.sign_requests(threads)
            if not chosen:
                print("no open sign-off on the site")
            for thread in chosen:
                print(f"thread {thread.thread_id} by {thread.author} on {thread.page}:")
                apply_thread(tree, thread, resolve)
            if chosen:
                print("next: commit, answer each thread with the commit ("
                      + "; ".join(f"kea reply {thread.thread_id} \"Signed off in <commit>\" --status answered"
                                  for thread in chosen)
                      + "), and add the next step of every stage this completes to the plan (kea context names it); "
                        "it runs at Implement")
            return 0
        found = {thread.thread_id: thread for thread in threads}
        thread = found.get(args.thread)
        if thread is None:
            raise SystemExit(f"no thread {args.thread!r} in the comment log")
        if not {"approve", "go"} & set(thread.tags):
            raise SystemExit(f"thread {args.thread} is not an Approve or Approve & go (tags {thread.tags})")
        if "go" in thread.tags and thread.text.startswith("Go:"):
            print("a Go: on a page signed off already: it adds no signature")
            return 0
        apply_thread(tree, thread, resolve)
        return 0

    if not args.ids or not args.by.strip():
        parser.error("name the page(s) and --by (the owner who signed off in the chat), or use --thread")
    for item in args.ids:
        node = resolve(item)
        entry = {"by": args.by.strip(), **({"orcid": args.orcid} if args.orcid else {}), "date": args.date or today,
                 "version": identity.version_of(node), "how": "chat", "content": content(node),
                 **_upstream_field(tree, node)}
        add_signature(node, entry)
        print(f"{node.label}: signed by {entry['by']} (from the chat)")
    return 0
