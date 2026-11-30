"""kea context: what the agent must take into account before working on a question (or a whole experiment).

    kea context <question-id | project:id>     the question's part of the knowledge tree
    kea context <experiment>                   the experiment: open work, open caveats, decisions in force

Printed as Markdown for the agent to read at the start of an analysis run. For a question:
    - the question and its answer so far (answer:, conclusions, results, hypotheses with when they were written);
    - the premises the experiment relies on and the decisions in force (the method as it stands);
    - every caveat that limits the question or any page of its evidence, open ones first;
    - open reader comments on any of these pages;
    - gaps: what the tree still lacks for this question (hypotheses not tested, results without sources, …).
For an experiment: every question with its state, all open caveats, the decisions in force, open comments and gaps.
Each line names the source file to read or edit. Reads only; writes nothing.
"""
from __future__ import annotations

import argparse
import sys

from kea.docsite import questions
from kea.docsite.nodes import PROJECT_ROOT, TYPE_LABELS, Node, Tree, load_tree

OPEN_CAVEAT = ("open", "questioned", None, "")         # caveat statuses that still constrain the work


def rel(path) -> str:
    """A source path relative to the project when it lies inside it."""
    if not path:
        return ""
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def line(node: Node, extra: str = "") -> str:
    from kea.docsite.nodes import analysis_of
    status = f" [{node.status}]" if node.status else ""
    if analysis_of(node) and analysis_of(node) != node.status:
        status += f" [{analysis_of(node)}]"
    if node.header.get("certainty"):
        status += f" [certainty {node.header['certainty']}]"
    path = rel(node.source)
    return f"- {node.number or TYPE_LABELS.get(node.type, node.type)} {node.title}{status}{extra} — {node.short} (`{path}`)"


def written(node: Node) -> str:
    fixed = node.header.get("fixed_before_results")
    return " (written before its test)" if fixed is True else " (written after results)" if fixed is False else \
        " (when written: not stated)"


def of_type(tree: Tree, project: str, node_type: str) -> list[Node]:
    return sorted((node for node in tree.nodes.values() if node.project == project and node.type == node_type),
                  key=questions.ORDER)


def caveats_for(tree: Tree, keys: set[str]) -> list[Node]:
    """Caveats that limit any of these pages (or the experiment as a whole: caveats without limits:)."""
    found = []
    for node in tree.nodes.values():
        if node.type != "caveat":
            continue
        limits = set(node.relations.get("limits", []))
        if limits & keys:
            found.append(node)
    return sorted(found, key=lambda node: (node.status not in OPEN_CAVEAT, questions.ORDER(node)))


def open_threads(keys: set[str]) -> list[str]:
    try:
        from kea.feedback import store
        threads = store.threads()
    except Exception:                    # no feedback folder yet
        return []
    return [f"- {thread.page} · {thread.status} · {thread.author}: {thread.text[:160]!r}"
            + (f" (on: {thread.quote[:80]!r})" if thread.quote else "")
            + (f" [attached: {', '.join(item.get('name', '?') for item in thread.all_attachments())}; "
               f"kea show {thread.thread_id}]" if thread.all_attachments() else "")
            for thread in threads if thread.page in keys and thread.status in ("open", "planned")]


def gaps_for_question(tree: Tree, question: Node, hypotheses, results, conclusions) -> list[str]:
    gaps = []
    for node in [question] + list(hypotheses) + list(results) + list(conclusions):
        if node.recheck:
            gaps.append(f"{node.number or node.label}: RECHECK ({'; '.join(node.recheck)}): read it against what "
                        "changed; update it if it is even slightly affected; then kea recheck "
                        f"{node.project}:{node.id} --because \"…\"")
    if conclusions and not questions.answer(question):
        gaps.append(f"{question.number} has conclusions but no `answer:` summary")
    if not hypotheses:
        gaps.append(f"{question.number} has no hypothesis: write one (fixed_before_results: true, with prediction: "
                    "and criterion:) before testing, or set analysis: exploratory on its results")
    if not of_type(tree, question.project, "premise"):
        gaps.append(f"{question.project} has no premises: write what the analysis takes as given (data, methods, "
                    "earlier findings), so a reader can question it")
    tested = {key for result in results for key in result.relations.get("tests", [])}
    for hypothesis in hypotheses:
        if hypothesis.header.get("fixed_before_results") is None:
            gaps.append(f"{hypothesis.number}: fixed_before_results not stated")
        if not (hypothesis.header.get("prediction") and hypothesis.header.get("criterion")):
            gaps.append(f"{hypothesis.number}: no prediction: / criterion: (what you expect, and what result counts "
                        "as support and what counts against) — fix them before the test runs")
        if hypothesis.key not in tested and hypothesis.status in (None, "", "open"):
            gaps.append(f"{hypothesis.number} is not tested yet")
    for result in results:
        if not result.header.get("sources"):
            gaps.append(f"{result.number}: no sources (every number must come from a named file)")
    for conclusion in conclusions:
        evidence = (conclusion.relations.get("supported_by", []) + conclusion.relations.get("opposed_by", [])
                    + conclusion.incoming.get("Supported by", []) + conclusion.incoming.get("Opposed by", []))
        if not evidence:
            gaps.append(f"{conclusion.number}: no supported_by / opposed_by")
        unreasoned = [tree.nodes[key].label for key in dict.fromkeys(evidence)
                      if key in tree.nodes and not tree.reason(conclusion.key, key)]
        if unreasoned:
            gaps.append(f"{conclusion.number}: no reason for its link(s) to {', '.join(unreasoned)} "
                        "({id: …, because: …})")
        if not conclusion.header.get("certainty") and conclusion.status != "deprecated":
            gaps.append(f"{conclusion.number}: no certainty: (high, moderate, low, very_low; certainty_because: why)")
    return gaps


PACE_NOTE = {
    "guided": "pace: guided — do this one step, then stop: tell the owner what to review on the site and wait. "
              "Go further only when the owner says so in this conversation.",
    "design": "pace: design — two rounds, each ending in a stop: the design round writes the whole experiment from "
              "the owner's brief (questions, premises, decisions, hypotheses, planned steps) and stops for the "
              "sign-off; the execution round runs every step whose design is signed and writes results, figures, "
              "caveats and draft conclusions, then stops for review. The owner's review of results and conclusions "
              "holds back only the pages that rely on them. Go further only when the owner says so in this "
              "conversation or the step is an item of the plan being implemented."}


TRUST_NOTE = (
    "Trust mode is on for {which} (Kea 1.42): the owner signs a question's plan once and directs it with comments. When you "
    "change a signed plan page because the person who signed it asked for it in a comment, record it with `kea sign "
    "<id> --asked <thread> --because \"…\"` (not `kea change`): their signature is kept, marked as changed as asked, and "
    "nothing below is held; still recheck the pages below (`kea recheck --list`). Before `kea run` on a plan with such "
    "edits: `kea review <question>`, give the brief to a fresh subagent that sees only the brief, add each problem's "
    "outcome (fixed / caveat [[w-…]] / wrong — why; a problem that makes sense is fixed or becomes a caveat, never "
    "dropped), then `kea review <question> --record <file>`. Add no waits the owner did not ask for (\"runs only after "
    "review of …\"): a step whose plan is signed runs at the next Implement. Results and conclusions are still signed "
    "after the run.")


def trust_line(tree: Tree, project: str) -> str:
    """The trust mode note for the agent when the project or any of its questions is in trust mode ('' otherwise)."""
    from kea.docsite import signing
    trusted = [question for question in questions.questions(tree, project) if signing.trust_mode_on(tree, question)]
    if not trusted:
        return ""
    which = "the whole project" if tree.trust_mode and len(trusted) == len(questions.questions(tree, project)) \
        else ", ".join(question.number or question.label for question in trusted)
    return TRUST_NOTE.format(which=which)


def pace_lines(tree: Tree, project: str, question_number: str = "") -> list[str]:
    from kea.docsite import graph
    if not graph.signs(tree):
        return []
    found = graph.next_steps(tree, project)
    if question_number:
        found = [item for item in found if item.startswith(question_number + ":")] or found
    trust_mode = trust_line(tree, project)
    return [f"- {item}" for item in found] + ["", PACE_NOTE[tree.pace]] + (["", trust_mode] if trust_mode else [])


def question_context(tree: Tree, question: Node) -> str:
    hypotheses, results, conclusions = questions.evidence(tree, question)
    project = question.project
    keys = {question.key} | {node.key for node in hypotheses + results + conclusions}
    premises = of_type(tree, project, "premise")
    decisions = [node for node in of_type(tree, project, "decision") if node.status not in ("superseded", "dropped")]
    caveats = caveats_for(tree, keys | {node.key for node in premises + decisions})     # the method's limits count too
    out = [f"# Context for {question.number} {question.title}", "",
           f"Experiment `{project}` · status {question.status or '–'} · `{rel(question.source)}`", "",
           f"Answer so far: {questions.answer(question) or '(no answer: yet)'}", ""]
    sections = [
        ("Conclusions", [line(node) for node in conclusions]),
        ("Results", [line(node) for node in results]),
        ("Hypotheses", [line(node, written(node)) for node in hypotheses]),
        ("Premises the experiment relies on (take as given, or question explicitly)", [line(node) for node in premises]),
        ("Decisions in force (the method as it stands; change one only with a new decision page)",
         [line(node) for node in decisions]),
        ("Caveats on this question's pages, its premises and decisions (open ones first: address them, or say how "
         "they limit the new result)",
         [line(node, " limits " + ", ".join(tree.nodes[key].number or key for key in node.relations.get("limits", [])
                                             if key in tree.nodes)) for node in caveats]),
        ("Open reader comments on these pages", open_threads(keys | {node.key for node in caveats})),
        ("Gaps", [f"- {gap}" for gap in gaps_for_question(tree, question, hypotheses, results, conclusions)]),
    ]
    if pace_lines(tree, question.project):
        sections.insert(0, ("Next step on the route", pace_lines(tree, question.project, question.number)))
    for heading, lines in sections:
        out += [f"## {heading}", ""] + (lines or ["- none"]) + [""]
    return "\n".join(out)


def experiment_context(tree: Tree, project: str) -> str:
    home = tree.projects[project]
    intro, _ = questions.split_intro(home.body)
    out = [f"# Context for experiment {project}: {home.title}", "",
           f"Summary: {' '.join(intro.split()) or '(no summary before the first ## heading)'}", "", "## Questions", ""]
    gaps = []
    for question in questions.questions(tree, project):
        hypotheses, results, conclusions = questions.evidence(tree, question)
        out.append(line(question, f" · {len(hypotheses)} hypotheses, {len(results)} results, "
                                  f"{len(conclusions)} conclusions"))
        gaps += gaps_for_question(tree, question, hypotheses, results, conclusions)
    all_caveats = of_type(tree, project, "caveat")
    caveats = [node for node in all_caveats if node.status in OPEN_CAVEAT]
    handled = [node for node in all_caveats if node.status not in OPEN_CAVEAT]
    decisions = [node for node in of_type(tree, project, "decision") if node.status not in ("superseded", "dropped")]
    keys = {node.key for node in tree.nodes.values() if node.project == project}
    for heading, lines in [("Open caveats", [line(node) for node in caveats]),
                           ("Addressed caveats (dealt with once; check that new work does not reopen them)",
                            [line(node) for node in handled]),
                           ("Decisions in force", [line(node) for node in decisions]),
                           ("Premises", [line(node) for node in of_type(tree, project, "premise")]),
                           ("To recheck after an upstream change (kea recheck --list)",
                            [line(tree.nodes[key], f" — {'; '.join(why)}") for key, why in tree.compromised.items()
                             if key in keys]),
                           ("Open reader comments", open_threads(keys)),
                           ("Gaps", [f"- {gap}" for gap in gaps]),
                           *([("Next step on the route", pace_lines(tree, project))] if pace_lines(tree, project) else [])]:
        out += ["", f"## {heading}", ""] + (lines or ["- none"])
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kea context", description=__doc__.split("\n")[0])
    parser.add_argument("target", help="a question id (q-x or experiment:q-x) or an experiment name")
    args = parser.parse_args(argv)
    tree = load_tree()
    if args.target in tree.projects:
        print(experiment_context(tree, args.target))
        return 0
    node = tree.resolve(args.target, next(iter(tree.projects), ""))
    if node is None:
        print(f"unknown page or experiment {args.target!r}", file=sys.stderr)
        return 1
    if node.type == "question":
        print(question_context(tree, node))
        return 0
    if node.id == "home":
        print(experiment_context(tree, node.project))
        return 0
    owners = [question for question in questions.questions(tree, node.project)
              if node.key in {item.key for group in questions.evidence(tree, question) for item in group}]
    if not owners:
        print(f"{args.target} belongs to no question; showing its experiment", file=sys.stderr)
        print(experiment_context(tree, node.project))
        return 0
    for question in owners:
        print(question_context(tree, question))
    return 0
