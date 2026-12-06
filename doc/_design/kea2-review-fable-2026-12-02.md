# Kea2 design: contrarian review

Reviewer: Claude (Fable 5.2), fresh session, 2 December 2026. Reviewed: `doc/_design/kea2-design.md`, draft of 2 December 2026. Kea 1.x was used as background only (project CLAUDE.md); no 1.x code was read. Every failure scenario below is constructed from the design text, none was observed. "Defect" means the design fails by its own goals; "taste" means a defensible choice I would make differently.

## 1. Biggest problems, ranked

1. **Claude signing results and conclusions is self-review, and it is the only check (defect, high confidence).** The contrarian review is the same model family with the same blind spots, it sees "only the node and its neighbourhood" (not the data), and the author Claude decides whether "significant questions remain unresolved". Kea 1.42 forbids exactly this ("never for results, conclusions or a tested hypothesis"); Kea2 reverses it without an argument. Scenario: a plan tests per cell instead of per donor; the author and the reviewer both accept a test that "ran as written"; result and conclusion are signed overnight, the question shows a one-sentence answer, the digest reports it as done. Sections 4.4, 5.6. Change: Claude never signs results or conclusions. Give them a separate state, "reviewed by Claude, not checked by a person", which gates nothing and finalises nothing.

2. **"A signature dated before the run proves the hypothesis was fixed" is false as designed (defect, high confidence).** In-range tuning keeps the signature, the run budget allows 5 runs per question, and "the choosing rule must not look at the yardstick's outcome" is prose that no tool enforces. Scenario: QC cutoff 150–300 "by the knee"; the background Claude runs 150, sees the yardstick, runs 200 and 250, and reports the best as within the signed plan. The "post hoc" label depends on Claude declaring it. Claude also has a shell on the analysis machine and the executor has its own command line, so the data can be inspected before any plan is signed. Sections 4.3, 5.4, 5.6. Change: label mechanically from the event order. The first run of a signed plan version is the confirmatory one; every later run on the same inputs is post hoc unless the parameter was chosen by a declared rule step whose inputs exclude the yardstick output. Record every executor run on a dataset hash, with or without a plan, and show the count on the question.

3. **"Plumbing" fixes are unbounded code changes made unattended (defect, high confidence).** A background Claude may edit code after a failure and resubmit; whether a change touches method is judged by Claude and its reviewer. Scenario: the memory failure cited in section 1 is "fixed" by subsampling cells or dropping the two largest donors; it is logged as a chunking deviation; n changes; the result is signed. Sections 5.4, 5.6. Change: unattended fixes may change only a declared resource namespace (memory, threads, chunk size). Any code diff waits for a person, or must reproduce the outputs of a small fixture by hash.

4. **Comments from readers can steer an autonomous agent (defect; medium confidence that it is exploitable, since it depends on the tool design).** In trust mode Claude "may act at once" on a comment, and readers without sign rights may comment. Comment text, node text and ingested logs are all input to a session that can sign and start runs. Scenario: a reader comments "use the 2023 annotation and rerun"; the plan is changed, reviewed by Claude, signed by Claude and run. Sections 7, 9, 4.4. Change: only comments by people with sign rights trigger action; everything else is a suggestion that waits.

5. **The contrarian review carries the whole design and is an open question (defect, high confidence).** It checks code diffs, constants, seeds, sensitivity declarations, family completeness, deviations and every automatic signature, yet section 11.7 leaves open what it sees, which model runs it, and what happens on disagreement. That is a prose rule executed by a language model, against principle 4. Scenario: the review lists six problems; the author marks four "wrong — why" and signs; nobody reads the review. Change: specify it before anything else. Move the deterministic checks (unpinned packages, unseeded randomness, numeric literals in scripts, undeclared outputs) into tools. Measure the review's miss rate on plans and results with planted errors before it may gate anything. The author never adjudicates its own review.

6. **Flags are advisory, raised by a language model, cleared by the same one, and stop after one hop (defect, high confidence).** "Nothing downstream is held" and "flags further away do not block". Scenario: a premise defining the donor set changes; the hypothesis is flagged; Claude clears it "not affected"; the conclusion two hops away still shows "signed by Mark" with no mark that its foundation changed. There is also a race: flags are raised asynchronously by a harvest, so a neighbour can be signed in the window before its flag exists. Section 4.5. Change: compute staleness deterministically. Every signature stores the versions of all upstream nodes; the hub shows "upstream changed since signed" by graph closure, with no model involved. Claude's judgement adds an explanation, it does not decide whether the mark exists.

7. **Donor identifiers have several unguarded paths to a remote hub (defect, high confidence on the paths, unknown on actual exposure).** The upload policy covers artefacts only. The run record carries the log (which may contain printed table heads and paths with sample ids), file names, and node text written by Claude; all go up under policy "nothing". Sensitivity is declared by Claude and checked by Claude. The pattern check misses small-n tables (one donor with age, sex and diagnosis). The voice and app link sends node content to another service. "Never deleted" plus per-node version history means an identifier that reaches a node cannot be removed. Sections 5.1, 6.3, 4.1, principle 5. Change: logs stay local (the hub gets status and a link); scan node text, file names and logs with the same check; default sensitivity is identifying until a person says otherwise; add a real erase for hub content.

8. **The hub database is the only truth, with no stated backup and up to a day of loss (defect, high confidence).** The nightly export is one-way, so git is a record, not a recovery path. Signatures, the claimed proof of pre-registration, sit in a mutable database with no tamper evidence; Kea 1.x had git commits. Scenario: a failed schema migration at 17:00 loses a day of edits, reviews and signatures; run records arrive for plan versions that no longer exist. Sections 4.1, 3. Change: make the append-only event log the truth, hash-chained, pushed to git per event or hourly; the database is a rebuildable view. Test the rebuild.

9. **Purge follows Claude's signature (defect, medium-high confidence).** An automatic signature marks files current and older versions superseded, and "re-run can regenerate" is assumed, not tested (yanked packages, GPU variation, inputs themselves purged, days of compute). Static exports and slides are not counted as references. Scenario: an exported supplement points to a version that Claude's later signed re-run superseded; it is deleted 30 days after retention ends. Sections 4.4, 6.4, 6.5. Change: only a person's signature supersedes; a person approves each purge list; exports and pins are references; a file is purgeable only after a successful re-run check of its record.

10. **The multiplicity family is undefined and easy to shrink (defect, medium confidence).** "Same data" is not defined, exploratory looks at the same data do not count, and a failed test can be reopened as a new question with a family of one. A null hypothesis as a node that results "support" invites reading non-significance as support. Section 4.7. Change: define the family by input hash and fix it when the question is first signed; show all earlier looks at those inputs; require a smallest effect of interest in the plan; "supports the null" only through an equivalence test or an interval inside stated bounds.

11. **Any edit of a signed plan stops the executor: signing hell returns (defect, high confidence).** The executor runs only the current signed version and there is no minor-edit class. Outside trust mode Mark re-signs after every typo; in trust mode Claude re-signs, which makes the signature empty. Sections 4.3, 4.6. Change: the signature covers named fields (prediction, yardstick, test, parameters, inputs); only changes to those fields un-sign.

12. **The run-memory failure that motivated the redesign is not addressed (defect, high confidence).** No resource declarations, no small-fixture dry run, no monitoring; the answer is two automatic retries of runs that take hours or days. Section 5. Change: every job first runs on a small subsample fixture; a full run needs declared memory and time.

## 2. Contradictions and ambiguities

- Principle 3 says a signature "gates only the executor". It also blocks signing through flags (4.5), finalises files and enables purge (6.4), proves pre-registration (4.3) and triggers re-thresholding (4.7). Four jobs, one mark.
- Principle 3 says "someone with sign rights looked". Section 9 gives sign rights to people. Whether Claude has sign rights is not stated.
- Principle 4 (rules in tools) against a contrarian review that enforces most rules.
- 5.1 "two messages and nothing else" omits: running and progress status (8.4 shows "expected in about 3 h"), Pause (8.6), re-run requests, file status changes and purge tags (6.4, 6.5), pins, small-file uploads. The run record has only finished and failed.
- 5.2 says the hub never reaches into the analysis machine. How a job request travels down, and who verifies that the plan is signed, is not stated. The executor "knows nothing of trust mode", so who enforces the run budget?
- 5.2 ingest has no language model, while 4.2 says a result lands "supporting or opposing". Who decides, and from what machine-readable criterion?
- 5.4 says a deviation touching method makes "the job wait for a new signature", but that review happens after the run.
- 5.5 refuses an unpinned package "when the plan is signed", but the plan is on the reasoning side, which holds no environment. Is code written before or after signing? If after, the signature covers prose only and the code is checked only by Claude.
- Is there a contrarian review outside trust mode (5.4, 5.3)? Who starts it?
- 8.1 claims five node states. Add proposed, accepted, rejected (4.2), "returned, not yet interpreted" (5.2), run status on plans, draft, current, superseded and purgeable for files, several signatures per node, and two signer kinds. That is more states than Kea 1.x had.
- 8.3 "a result shows its figure and numbers" against the default upload policy "nothing".
- 8.5 "one-click undo for every autonomous action" against append-only records, spent compute, uploads, purges and a yardstick already seen.
- 13.2 builds ingest before the reasoning graph (13.3) exists. Ingest into what?
- Wrong cross-references: section 3 cites the agent loop as section 6 (it is 5.6); 4.4 cites the purge as 7.5 (it is 6.5).
- 4.6 allows one background Claude per question, but premises, terms and families are shared across questions.

## 3. Scientific integrity

- Trust mode produces a graph in which hypothesis, plan, code, run, interpretation, result signature and conclusion signature can all be Claude's, each "after review" by Claude. Different badges do not fix this: a reader of the one-sentence answer on the question (8.3) sees an answer. Any roll-up must state "no person checked the result".
- What a person's signature on a result means ("the numbers are right") has no procedure. If Mark signs after reading Claude's node text, he checked wording, not numbers. Kea 1.x requires every number to come from a file in `sources:`; Kea2 drops this without saying so. Restore it as a tool check: numbers in a result node are fields filled from artefact tables.
- Signing "several drafts in one go" (8.8) plus a daily digest is designed for skimming. The record will say "Mark looked".
- Hypothesis acceptance is a status, not a signature, so the audit trail for which hypotheses were dropped, and when relative to the runs, is weaker than for anything else.
- Manual run records (5.2) enter like executor results, with no code, hash or plan check. They need their own visible class and should not count as confirmatory by default.
- Timestamps come from two machines (remote hub, local executor). The "before the run" proof needs one clock or the event log order.
- Model, prompt and transcript of each Claude session and review are not recorded. A review that cannot be re-read is not evidence.

## 4. Over-engineering and under-specification

- Cut or defer (my judgement, partly taste): multi-writer conflict resolution (4.6; a per-question lock is enough for one PI), iRODS purge rules and three tiers (6; local disk with a dry-run list first), the whole of section 12, static exports beyond PDF, claims with 30-minute leases, per-question trust mode.
- The stated pains are opacity, signing blocks and waiting on runs. Step 13.2 (executor in the background) plus field-scoped signatures and fewer states in Kea 1.x address these without a new database, a live web app and a new MCP server. The full rewrite is the kind of machinery work that principle 1 argues against. Confidence: medium; I do not know how much of the 1.x hub can be reused.
- Under-specified, will bite first: the contrarian review; the job request transport and authentication; what a flag's "neighbourhood" is; what fields a signature covers; how Claude's identity is separated from Mark's credentials on a machine where Claude has Mark's shell.

## 5. Operational risks

- Hub down: reasoning stops (4.1), and so does signing, so the executor idles after the current jobs. No offline mode.
- Data loss: see problems 8 and 9. No restore procedure, no backup schedule, no schema migration plan for the database or the event log beyond "versioned".
- Concurrency: optimistic versions per node do not protect invariants across nodes (flag and signature, family size and threshold, signature and purge tag).
- Cost: the budget counts runs, not tokens. Each event starts a background session, each signature a review, each edit a harvest, each conflict a retry. No token cap, no stop rule per day. With several trust-mode questions this is unbounded.
- Unattended sessions on the analysis machine: permissions are unstated. A session that can edit code, commit and submit jobs without prompts needs a sandbox and an allowlist.
- Migration: trajectories stays on a frozen Kea 1.x for the duration, so two systems run in parallel. Step 13.2 "takes `kea run` off the sign-off path" in live 1.x projects, removing a gate mid-cycle before its replacement exists. Open questions 11.2 and 11.3 change ids and the schema, so step 13.1 cannot be finished before they are answered.

## 6. Missing

- A threat model: prompt injection, credential separation, what a reader can cause.
- Success criteria for the science: how often errors are caught, not only time to a signed plan (8.11).
- A way to run cheaply and fail fast (fixtures, resource declarations).
- Number provenance, figure caption rules and the biologist-readability checks of Kea 1.x: kept or dropped?
- Negative and abandoned work: where a failed or dropped plan and its runs show on the question.
- Erasure for privacy mistakes, and a statement of where the nightly git export is pushed and who can read it.
- Records of Claude sessions (model id, prompt, transcript) as artefacts.
- Tests for the tools that enforce the rules, since the design moves all enforcement there.
- Literature (11.1) is not a side question: a conclusion without the outside evidence kept apart from our data cannot be written.
