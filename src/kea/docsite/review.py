"""kea review (Kea 1.42): an independent, adversarial review of a question's plan where it changed as the owner asked
but the owner has not read it (trust mode, signing.py), before a step runs on it.

In trust mode the owner signs a question's plan once and directs it with comments; the agent's edits that answer those
comments keep the signature (state ``asked``). Nobody has then read the new wording as signed, so a second reader
does: an independent session that did not write the plan and is asked only for problems.

1. The brief (:func:`brief`, ``kea review <question>``): the pages of the plan changed as asked, each with the
   comment that asked for the change and a diff from the wording signed, the rest of the plan by path, and the task:
   the five biggest problems (design, confounders, controls, statistics, and whether each edit does what the comment
   asked and nothing more). The agent gives it to a fresh session (a subagent with only the brief) that writes the
   problems into a file, one ``## N. title`` section each, and edits no page.

2. The outcome of each problem (:func:`problems`): the agent adds a line ``Outcome: fixed — …`` (the plan was
   changed; then review again), ``Outcome: caveat [[w-x]] — …`` (a real problem that stays: overruled or not
   fixable now, written as a caveat page that limits the plan) or ``Outcome: wrong — …`` (the reviewer misread; say
   why). A problem that makes sense is never dropped: it is fixed or it becomes a caveat.

3. The record (``kea review <question> --record <file>``): checks every outcome, stamps the file with the question,
   the date and ``covers: {page: content hash}`` of every plan page as it reads now, and saves it as
   ``doc/_reviews/<question id>-<date>[-n].md``. The site shows it on the question's sign-off page.

4. The gate (:func:`unreviewed`, runs.refusals): ``kea run`` refuses a step whose design holds a page changed as asked
   that no recorded review covers as it reads now.

Input: the tree, doc/_reviews/, the comment log (for the comments that asked). Output: the brief, the review
records, and the pages still to review.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

REVIEWS = "_reviews"
SECTION = re.compile(r"^##\s+(.+)$", re.M)
OUTCOME = re.compile(r"^\s*Outcome:\s*(fixed|caveat|wrong)\b[\s:—–-]*(.*)$", re.M | re.I)
LINK = re.compile(r"\[\[([^\]|#]+)")
PROBLEMS_ASKED = 5


@dataclass
class Review:
    path: Path
    question: str
    date: str
    covers: dict = field(default_factory=dict)
    body: str = ""


def folder(doc: Path) -> Path:
    return doc / REVIEWS


def load(doc: Path) -> list[Review]:
    """Every recorded review, oldest first."""
    from kea.docsite.nodes import split_front_matter
    found = []
    for path in sorted(folder(doc).glob("*.md")):
        try:
            header, body = split_front_matter(path.read_text(encoding="utf-8"), path)
        except ValueError:
            continue
        found.append(Review(path, str(header.get("question") or ""), str(header.get("date") or ""),
                            {str(key): str(value) for key, value in (header.get("covers") or {}).items()}, body))
    return sorted(found, key=lambda review: (review.date, review.path.name))


def problems(body: str) -> list[tuple[str, str, str]]:
    """[(title, outcome, outcome text)] per ``## `` section; outcome '' when the section has none."""
    found = []
    heads = list(SECTION.finditer(body or ""))
    for index, head in enumerate(heads):
        end = heads[index + 1].start() if index + 1 < len(heads) else len(body)
        part = body[head.end():end]
        outcome = OUTCOME.search(part)
        found.append((head.group(1).strip(), outcome.group(1).lower() if outcome else "",
                      outcome.group(2).strip() if outcome else ""))
    return found


def outcome_problems(tree, body: str, project: str) -> list[str]:
    """What is missing or wrong in the outcomes of a review file ([] when it can be recorded)."""
    found = problems(body)
    if not found:
        return ["no problems found in the file: one '## N. title' section per problem"]
    reasons = []
    for title, outcome, text in found:
        if not outcome:
            reasons.append(f"'{title}': no 'Outcome: fixed | caveat [[id]] | wrong' line")
        elif outcome == "caveat":
            links = [tree.resolve(link.strip(), project) for link in LINK.findall(text)]
            if not any(node is not None and node.type == "caveat" for node in links):
                reasons.append(f"'{title}': a caveat outcome links the caveat page ([[w-…]]) that keeps the problem")
        elif len(text.split()) < 3:
            reasons.append(f"'{title}': say what was {'fixed' if outcome == 'fixed' else 'misread'} ({outcome} — …)")
    return reasons


def plan_pages(tree, question) -> list:
    from kea.docsite import graph
    return graph.question_signoffs(tree, question).get("plan", [])


def asked_pages(tree, pages) -> list:
    """The pages among these whose signature was kept over an edit asked for (state asked)."""
    from kea.docsite import signing
    return [node for node in pages if signing.asked_since(node)]


def covered(reviews: list[Review], node) -> bool:
    from kea.docsite import signing
    now = signing.content(node)
    return any(review.covers.get(node.key) == now for review in reviews)


def unreviewed(tree, doc: Path, pages) -> list:
    """Pages changed as asked that no recorded review covers as they read now (kea run refuses on them)."""
    reviews = load(doc)
    return [node for node in asked_pages(tree, pages) if not covered(reviews, node)]


def for_question(doc: Path, question) -> list[Review]:
    return [review for review in load(doc) if review.question == question.key]


def _thread_texts() -> dict[str, tuple[str, str]]:
    try:
        from kea.feedback import store
        return {thread.thread_id: (thread.author, thread.text) for thread in store.threads()}
    except Exception:                       # no comment log here
        return {}


def brief(tree, question, out_path: str) -> str:
    """The text for the independent session (module docstring, 1)."""
    from kea.docsite import signing
    from kea.docsite.context import rel
    pages = plan_pages(tree, question)
    changed = asked_pages(tree, pages)
    threads = _thread_texts()
    lines = [f"# Independent review of the plan of {question.number} {question.title}", "",
             "You are an independent reviewer. You did not write this plan and you owe its author nothing. Your only "
             f"task is to find the {PROBLEMS_ASKED} biggest problems with it: a design that cannot answer the question, "
             "confounders, a missing control or null (permutation, specificity), circular reasoning, the wrong unit of "
             "replication, statistics that do not fit, a criterion that cannot fail, and for each page changed below: "
             "whether the edit does exactly what the owner's comment asked, and nothing more or less.", "",
             "Read the pages (paths below) and their data where needed. Edit nothing. Write the problems, the biggest "
             f"first, to `{out_path}`, one section each:", "",
             "    ## 1. <the problem in one line>", "    <what is wrong, where (page number), why it matters, what would "
             "fix it>", "",
             "Do not pad: fewer than five when there are fewer real problems; no praise, no summary.", "",
             f"## Pages changed as the owner asked, not read by the owner since ({len(changed)})", ""]
    for node in changed:
        lines.append(f"### {node.number or node.label} {node.title} (`{rel(node.source)}`)")
        for signature, edit in signing.asked_since(node):
            author, text = threads.get(str(edit.get("thread") or ""), (signature.get("by") or "?", ""))
            lines.append(f"- Asked by {author} in comment {edit.get('thread')}: "
                         + (f"\"{' '.join(text.split())[:600]}\"" if text else "(comment text not in the local log)"))
            lines.append(f"- The agent's account of the edit: {edit.get('because')}")
        for signature in signing.signatures(node):
            old = signing.signed_wording(node, signature) if signing.state(signature, node) == "asked" else None
            if old is not None:
                before = f"{old[0].get('title', '')}\n{old[0].get('short', '')}\n{old[1].strip()}"
                lines += ["", "As signed:", "", "    " + before.replace("\n", "\n    "), ""]
                break
        lines.append("")
    lines += [f"## The rest of the plan ({len(pages) - len(changed)} pages)", ""]
    lines += [f"- {node.number or node.label} {node.title} (`{rel(node.source)}`)" for node in pages
              if node not in changed]
    return "\n".join(lines) + "\n"


def target_path(doc: Path, question, date: str) -> Path:
    base = folder(doc) / f"{question.id}-{date}.md"
    number = 2
    while base.exists():
        base = folder(doc) / f"{question.id}-{date}-{number}.md"
        number += 1
    return base


def record(tree, doc: Path, question, source: Path, date: str = "") -> tuple[Path | None, list[str]]:
    """Check the outcomes and save the review with what it covers (module docstring, 3)."""
    from kea.docsite import signing
    from kea.docsite.nodes import split_front_matter
    text = source.read_text(encoding="utf-8")
    body = text
    if text.startswith("---"):
        try:
            body = split_front_matter(text, source)[1]
        except ValueError:
            pass
    reasons = outcome_problems(tree, body, question.project)
    if reasons:
        return None, reasons
    date = date or dt.date.today().isoformat()
    header = {"question": question.key, "date": date, "reviewer": "an independent session, asked only for problems",
              "covers": {node.key: signing.content(node) for node in plan_pages(tree, question)}}
    folder(doc).mkdir(parents=True, exist_ok=True)
    path = source.resolve() if source.resolve().parent == folder(doc).resolve() else target_path(doc, question, date)
    path.write_text("---\n" + yaml.safe_dump(header, sort_keys=False, allow_unicode=True, width=100000) + "---\n"
                    + body.lstrip("\n"), encoding="utf-8")
    return path, []


def html(tree, doc: Path, question, prefix: str) -> str:
    """The reviews of a question for its sign-off page: each problem with its outcome."""
    from kea.docsite.render import esc, node_link
    reviews = for_question(doc, question)
    waiting = unreviewed(tree, doc, plan_pages(tree, question))
    if not reviews and not waiting:
        return ""
    words = {"fixed": "fixed", "caveat": "kept as a caveat", "wrong": "not a problem"}
    parts = ["<section class='so-reviews not-annotatable'><h2>Independent reviews <small>an adversarial reading of "
             "the plan where it changed as asked</small></h2>"]
    if waiting:
        parts.append("<p class='so-review-wait'>Changed as asked and not reviewed yet: "
                     + ", ".join(node_link(node, prefix) for node in waiting)
                     + ". Its steps do not run until an independent review has read them.</p>")
    for review in reversed(reviews):
        found = problems(review.body)
        items = []
        for title, outcome, text in found:
            linked = LINK.sub(lambda match: "", text).strip(" —–-")
            caveats = [tree.resolve(link.strip(), question.project) for link in LINK.findall(text)]
            items.append(f"<li><b>{esc(title)}</b> → {esc(words.get(outcome, outcome))}"
                         + "".join(f" {node_link(node, prefix)}" for node in caveats if node is not None)
                         + (f": {esc(linked)}" if linked else "") + "</li>")
        parts.append(f"<details class='so-review'><summary>{esc(review.date)}: {len(found)} problem(s), "
                     f"{sum(outcome == 'fixed' for _, outcome, _ in found)} fixed, "
                     f"{sum(outcome == 'caveat' for _, outcome, _ in found)} kept as caveats</summary>"
                     f"<ol>{''.join(items)}</ol></details>")
    return "".join(parts) + "</section>"


def main(argv: list[str] | None = None) -> int:
    from kea.docsite.nodes import DOC, PROJECT_ROOT, load_tree
    parser = argparse.ArgumentParser(
        prog="kea review", description="An independent review of a question's plan where it changed as the owner "
                                       "asked (trust mode, Kea 1.42).",
        epilog="kea review Q: print the brief for a fresh session.  kea review Q --record FILE: check the outcomes "
               "and save the review.  kea review --list: what still needs a review.")
    parser.add_argument("question", nargs="?", default="")
    parser.add_argument("--record", default="", metavar="FILE")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args(argv)
    tree = load_tree(DOC)
    if args.list or not args.question:
        from kea.docsite import questions
        found = False
        for name in tree.projects:
            for question in questions.questions(tree, name):
                waiting = unreviewed(tree, DOC, plan_pages(tree, question))
                if waiting:
                    found = True
                    print(f"{question.number} {question.title}: to review: "
                          + ", ".join(node.number or node.label for node in waiting))
        if not found:
            print("nothing changed as asked waits for a review")
        return 0
    from kea.docsite.signing import find_page
    question = find_page(tree, args.question)
    if question is None or question.type != "question":
        raise SystemExit(f"{args.question!r} is not a question")
    if args.record:
        path, reasons = record(tree, DOC, question, Path(args.record))
        if reasons:
            print("NOT recorded:\n  " + "\n  ".join(reasons))
            return 1
        print(f"recorded {path.relative_to(PROJECT_ROOT) if path.is_relative_to(PROJECT_ROOT) else path}; commit it")
        return 0
    out = target_path(DOC, question, dt.date.today().isoformat())
    try:
        shown = out.relative_to(PROJECT_ROOT)
    except ValueError:
        shown = out
    print(brief(tree, question, str(shown)))
    return 0
