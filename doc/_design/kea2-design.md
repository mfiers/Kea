# Kea2 design

Mark Fiers, with Claude. Draft 4 of 2 December 2026, for review.

Sources:
- the report "Kea2: splitting Kea into three tools" (1 December);
- the voice notes "Kea2: staying on the science" (1 December);
- the discussion of 1–2 December;
- the contrarian reviews of draft 1 (`kea2-review-fable-2026-12-02.md`) and draft 3 (`kea2-review-fable-draft3-2026-12-02.md`).

Earlier drafts are kept beside this file: `kea2-design-draft1.md`, `kea2-design-draft2.md` and `kea2-design-draft3.md`. This folder starts with `_`, so Kea does not read it as pages.

## What changed since draft 3

Draft 4 folds in the second review and Mark's answers to it. The line throughout: record, warn, and trust the scientist.

- **Data reuse: record, warn, trust (4.8).** Every run records the data it used and what it measured. Claude warns when it suspects a conflict. There is no counting of looks, no lineage machinery and no reserved-data flag. One sentence says we don't game this.
- **Labels:** a priori, post hoc and descriptive. "Confirmatory" and "after N looks" are gone (4.8).
- **Descriptive work has a home: the survey (4.3).** It is a formal node without a bet, with two kinds of run, survey and build, and no Go. Agreeing afterwards means "fit to rely on".
- **Go has a fixed read-back** of four lines plus one made-up outcome. The example session is rewritten so it obeys its own rules (6.4, 6.6).
- **Storage: the hub database is the truth,** an append-only event table. A one-way Markdown export goes to git after every change, and an offline outbox holds ideas. The content store and the hash chain are gone (4.1).
- **The hub gets figures and data by default.** It is not public. Claude watches for private data and discusses or proposes relabelling when in doubt (8.3).
- **Permissions:**
  - "careful" writes drafts on "tell";
  - minimum levels for Claude's commitments and for code fixes that change outputs;
  - "drop" is now an action, archive, not a signal;
  - the missing actions are added;
  - tuning counts include errors found later (4.5).
- **Changed upstream:**
  - Go records every upstream node, drafts included;
  - "reconfirm" is kept apart from "re-run";
  - one reconfirmation covers one change;
  - a change under a running test asks at once whether to cancel it (4.6).
- **The family** is declared by name at Go. Every result shows how many tests have used the same data (4.8).
- **Failures notify at once.** A resumed run is the same run. Pilot outputs are compared within a tolerance, and memory is estimated from two pilot sizes (5.5, 5.7).
- **Voice:** Go and settings changes are read back, and the person's spoken yes is recorded as theirs, by voice (11.1).
- **A rule on what may enter a Claude context** from donor data (11.2).
- **The review** runs after Go and before the first full run. It is calibrated on both catch rate and false-alarm rate, and Claude commits nothing before calibration (7).
- **A "disputed" mark;** short names for speaking.
- **Section 8 states requirements,** checked against DataLad and git-annex before anything is built.
- **A paper prototype before any code,** and a number for the checkpoint (15).

## 1. Why

Kea 1.x is opaque and cumbersome. It is hard to see what is happening, runs take hours or days, and the execution machinery keeps pulling the conversation away from the reasoning. Several things produced "signing hell":
- six signature states;
- process words (harvest, implement, recheck);
- hidden mechanics (exit codes, cycle events, builds);
- rules written as prose for Claude;
- a pace rule that stopped Claude after every step;
- two sources of truth: pages in git and sign-offs on the hub, joined only at a harvest.

On trajectories a holding rule kept a signed step from running (Q8 and S7, fixed in 1.42.1). A run was killed for lack of memory while Claude waited on it (S21).

Kea2 keeps the science in the centre and should not hamper the scientist. It aims at the sweet spot between a scientist breezing through a problem with wild ideas and the formal structure that makes reasoning with Claude precise and results defensible.

## 2. Principles

1. **The reasoning is the centre;** execution distracts as little as possible.
2. **Formality serves two purposes,** each with its own price:
   - **precision,** so that Claude and the scientist talk about the same thing; cheap, constant, mostly done by Claude;
   - **commitment,** so that a test is fixed before its results; needed only where something will count as evidence.
3. **Thinking is free; commitments are formal.** Ideas and probes need no permission. Drafts of formal nodes are written freely and shown. Only commitments (Go, Agreed) need a person, or Claude where its permissions allow.
4. **Record, warn, trust.** Kea records what was done with which data and warns when something looks wrong. It does not police the scientist: someone who wants to cheat will find a way around any rule, so rules that only make honest work slower are left out.
5. **Two graphs that meet at two points:** a run request goes down, its output comes up.
6. **What Claude may do is enforced by its tools.** Every check that can be computed is computed; a language model judges only what cannot. Conversation habits (read-back, terms) are taught by the skill.
7. **Only bytes are deleted in normal work;** nodes and records are archived. The one exception is erasing content that should never have reached the hub (8.3).
8. **Prefer existing software** (Snakemake, uv, SQLite, iRODS, DataLad) over own code.
9. **Everything Claude does on its own is visible and attributed,** with the model and prompt version. It can be undone where undoing is possible.
10. **Few concepts, in a biologist's words.**

## 3. The parts

- **Reasoning graph (a).** Ideas, probes, hypotheses, surveys, tests, results, interpretations and their support. People with sign rights and Claude build it on the hub.
- **Executor (b).** Jobs, runs and files, with scripts, configs, environments and inputs. It runs on the analysis machine and knows nothing about hypotheses.
- **Hub web interface (c).** The live view of both graphs, comments, the inbox, settings, the voice and app link (MCP), and exports.
- **Between them:** the hub's event table (4.1) and a small, versioned contract (5.1), so that each part can be upgraded on its own.

Shared concerns that belong to no single part:
- working with Claude (6);
- the contrarian review (7);
- background Claude (5.7);
- people, permissions and threats (11);
- identity: every node has one stable id and a short name across all parts and exports.

## 4. Reasoning graph

### 4.1 Storage: the hub database is the truth

Most interaction happens on the hub, in small writes from several places at once: a mark from a phone, a Go by voice, a comment, a finished run, Claude editing a draft. A database handles that with transactions; git does not.

- **One append-only event table** in a SQLite database on the hub. Every change is an event:
  - a node written;
  - a mark set;
  - a run requested or finished;
  - a comment;
  - a setting changed.

  Nothing in it is edited or deleted, except by erase (8.3). The current state is a view of it.
- **One clock.** The hub numbers events in order. "Fixed before the run" means "earlier in the table".
- **Markdown export to git,** one way. Within a minute of every change, the hub writes one Markdown file per node, plus the events as JSON lines, and commits them to a private git repository with the project's readers. This gives diffs, history, grep and a copy that survives without Kea. Nobody edits the export; changes go through the hub, the command line or voice. A way back in would rebuild the 1.x sync problem.
- **Backups.** The database is backed up every night, and a restore is tested at least once before phase 2 is used in earnest.
- **Offline.** The command line and the app keep an outbox for ideas and comments, sent on reconnect. Commitments need the hub, because they bind to a version.
- **When the hub is down,** the executor finishes what it has and its records wait. Ideas wait in the outbox.
- **Evidence for outsiders.** A test that must convince people outside the lab can be exported to an external registry (OSF, AsPredicted) at Go. Only then is it called pre-registered.

### 4.2 Node types

One graph. Informal is a property of a node's type, not a place: an idea or a probe is informal by nature, everything else is formal, and any node may link to any other. Every node has an id (H3) and a short name for speaking ("the stress hypothesis").

**Informal: thinking out loud.** Claude adds these without asking; people check them on the trail.

| Node | What it is | Example |
| --- | --- | --- |
| **Idea** | A thought, hunch, observation, open question or wild idea, in free text. It hangs off anything. | "Maybe the late cells are just stressed early cells" |
| **Probe** | A quick look at data, with its output on the same node. No mark; a stratified subsample by default; effect sizes with intervals and a figure, no p-values; records the data it used (5.2). | "Stress score along the trajectory, per donor: rises mostly in D4" |

**Formal: what we would defend.** Claude drafts these and reads them back. They carry commitments (4.4).

| Node | What it is | Example |
| --- | --- | --- |
| **Hypothesis** | A claim we bet on, with its prediction and its rivals, each with its own prediction, always including the null. | H3 "Late cells are stressed early cells"; rivals H3b, a distinct state; H3c, a dissociation artefact; H3-null, no slope larger than the smallest we care about |
| **Survey** | What we want to see, on which data and by which method, with no bet (4.3). | S1 "Cell types in the 2027 cohort"; S2 "Genes that change along pseudotime" |
| **Premise** | An assumption we build on. | "Pseudotime orders cells by maturation in this tissue" |
| **Term** | What we mean by a word. | "Late cells: the top 20% of pseudotime, per donor" |
| **Test** | How we decide between the claim and its rivals. It holds the data, measure, decision rule, smallest effect of interest, statistics, family, parameters and pilot run. It is fixed before results. | T1 "Stress score against pseudotime, mixed model with donor as random effect, 2027 cohort" |
| **Result** | The facts a test or survey returned: numbers filled from files, the decision rule's outcome, its label and its data-use line (4.8). | R1 "Slope 0.12 (95% CI 0.08–0.16), 9 donors, 8 of 9 up; rule met · a priori · first test on this cohort" |
| **Interpretation** | What the results mean for one hypothesis or survey: which claim they support and how strongly, or for a survey what we see, and what is still open. One per hypothesis or survey, versioned. | "H3 supported by R1; H3c ruled out by R2; open: one sequencing batch" |
| **Caveat** | A limit on a result or an interpretation. | "One sequencing batch only" |
| **Decision** | A choice we made, with its reason. | "Normalise with scran, because…" |
| **Resource** | A dataset, tool or reference we rely on, with its versions. A dataset made by a build run is a resource version. | "2027 cohort, 9 donors, v2 (integrated)" |

Notes on the node types:

- **The usual paths:**
  - idea → probe → hypothesis → test → result → interpretation;
  - idea → survey → survey or build run → result or resource → interpretation.
- **Promoting** turns an idea into a hypothesis or a survey (6.3).
- **A hypothesis is a claim with rivals.** An open question without a candidate answer ("what drives X?") stays an idea, or becomes a survey when the answer is a description.
- **A rival that becomes interesting on its own** is promoted to its own hypothesis, linked to the first.
- **A result points to the claim or rival it bears on,** H3 or H3c.
- **A result carries no meaning.** It is "returned, not yet interpreted" until an interpretation cites it. A result and an interpretation are agreed separately.
- **A test may reuse a probe's script,** with a new config and new data. A probe never becomes a test afterwards, because a test is fixed before its results.
- **A survey hit may suggest a hypothesis,** linked "suggested by" (4.3).
- **Abandoned work stays visible.** An archived hypothesis, survey, test or probe stays visible with its runs. An export of a hypothesis always lists every test and run under it, including archived and failed ones.
- **Moved out of the reasoning graph:** step, figure and artefact. They live in the executor (jobs, runs, files), one click away under "How was this made".
- **Ids:** the prefixes (H, S, T, R) and the rival suffixes (H3b) are fixed with the contracts (15).

### 4.3 Surveys: descriptive work

Much single-cell work has no bet: quality control, integration, annotation, pseudotime, an atlas, composition per condition, a differential-expression screen. It still needs to be formal, because other work relies on it: every hypothesis about cell types relies on the annotation.

- **A survey states** what we want to see, on which data and by which method. It has no prediction and no rivals.
- **Two kinds of run** hang off a survey:
  - a **survey run** returns facts: tables, figures, gene lists, effect sizes; its result is labelled **descriptive**;
  - a **build run** makes a dataset, registered as a new version of a resource (an integrated, annotated cohort).
- **No Go.** There is nothing to fix beforehand when nothing is predicted. The executor still requires committed code and a locked environment, so survey and build runs are reproducible (5.7).
- **Agreed comes afterwards, and it is optional.** On a survey's result or a built resource version, Agreed means "fit to rely on". When a test relies on an output nobody agreed on, the read-back at Go says so (6.4). A warning, not a block.
- **Choices made by looking are visible.** Cluster resolution, quality control thresholds and marker lists are recorded with the run. One that matters can be promoted to a decision with one tap.
- **Statistics:** effect sizes with intervals. p-values only with correction across the whole screen (Benjamini–Hochberg), which is a field of the survey.
- **From survey to hypothesis.** A hit can become a hypothesis, linked "suggested by". If it is then tested on the same data, Claude says at Go that the result will be circular, and offers other data (4.8).
- **Interpretation** of a survey says what we see, never "supports" or "opposes". A descriptive result can be cited as context for a hypothesis, never as its test.
- **A new build version** marks what relied on the old one "needs re-run" (4.6).

### 4.4 Marks

A mark is one generic mechanism. Each mark type is a small definition:
- its name;
- its kind (commitment or signal);
- the node types it applies to;
- who may set it;
- a one-line meaning that Claude reads.

Node types come with presets. People with sign rights can add signals on the settings page. New commitments come only with a release, because their effects are built into the tools.

**Commitments.** They are bound to named fields and record the version of every node upstream, drafts included (4.6).

| Mark | On | Means | Covers these fields |
| --- | --- | --- | --- |
| **Go** | Test | Run this as written. | The hypothesis's claim, rivals and predictions (copied into the test); data; measure; decision rule; smallest effect of interest; statistics; family; parameters with ranges and choosing rules; pilot run. |
| **Agreed** | Any formal node | We mean the same thing, and I accept it. | Hypothesis: claim, rivals, predictions. Survey: aim, data, method. Premise, term, caveat, decision: statement. Resource: identity and version (= fit to rely on). Result: numbers, test or survey version, label (= the numbers match the files). Interpretation: statement and the results it cites (= the reading stands). |
| **Disputed** | Any node with an Agreed | A person with sign rights disagrees. | Its reason. It shows wherever the node shows, in exports too, and blocks nothing. |

Changing wording around those fields is not a change; changing a field is. All people with sign rights are equal: one Go or Agreed is enough, and every mark is kept.

**What a commitment does.** This is the only list.

| Effect | Set by a person | Set by Claude (where its permissions allow, 4.5) |
| --- | --- | --- |
| Go: the executor may run the test | yes | yes |
| Proves the fields were fixed before results, by event order | yes | yes |
| Agreed on a result: its files become current, older versions superseded (8.4) | yes | no |
| Counts towards a purge (8.5) | only through a person's approval of the purge list | no |
| An interpretation shown on the hypothesis | as agreed | with "no person has checked this" |
| Agreed on a result means | the numbers are right | the numbers match the files (a transcription check) |
| How it looks on screen, in exports and by voice | the person's name | "Claude, after review", visibly different |

A person may give a commitment on a node Claude committed to; the person's counts from then on. Agreeing on an interpretation also agrees on the results it cites, all shown with their numbers. Several tests under one hypothesis may get Go together, each read back (6.4).

**Signals.** One tap, with no wording bound and no effect in the tools: they show, they filter, and Claude reads them. Ideas and probes carry signals only.

| Signal | Means |
| --- | --- |
| **promising** | spend time here |
| **needs attention** | something is off; look at it (people and Claude both set it; Claude's comes with a note) |
| **not what I meant** | Claude misunderstood; Claude restates the node and asks before going on (6.1) |
| **park** | not now; hidden from the default views, kept |

Removing a node from the work is an action, **archive**, not a signal. People with sign rights archive; readers can't; Claude does so at the level in its permission table.

### 4.5 Claude's permissions and trust mode

What Claude may do on its own is a setting, not a rule written into the design. The workflow can then be smoothed where it proves too rigid, or tightened where Claude proves too free, without a release.

**One table, checked by the tools.** Every action Claude can take through the hub's tools has an id and a level in the project's permission table. The tools check the table on every call. A changed level applies from Claude's next call; Pause stops work already under way.

| Level | Claude… |
| --- | --- |
| **free** | does it; it shows on the trail |
| **tell** | does it and mentions it in the conversation or the next digest |
| **after review** | does it only after a passed contrarian review (7); otherwise it sets "needs attention" with the problems named, and the node waits for a person |
| **ask** | proposes it and waits for a person |
| **never** | the tool does not offer it |

**Presets and minimums.** "Careful" is the default. "Trust mode" is a preset, so it stays a single switch, on the settings page or by voice, for a project or a hypothesis. The minimum is fixed in code: no setting goes below it.

| Action | Careful | Trust mode | Minimum |
| --- | --- | --- | --- |
| Write down an idea, link informal nodes, set a signal, reply to a comment | free | free | |
| Run a probe | free | free | |
| Create or edit a draft formal node | tell | free | |
| Add a "relies on" link | free | free | |
| Promote a rival to its own hypothesis | tell | free | |
| Start a survey or build run | tell | free | |
| Archive a node | ask | tell | ask, on a node a person committed to |
| Edit a field a person committed to | ask | ask | ask |
| Reconfirm nodes after a wording change upstream (4.6) | ask | after review | after review |
| Re-run after an input change upstream (4.6) | ask | tell | |
| Go on a test | ask | after review | after review |
| Agreed on a hypothesis, survey, premise, term, caveat, decision or resource | ask | after review | after review |
| Agreed on a result | ask | after review | after review |
| Agreed on an interpretation | ask | after review | after review |
| Cancel a running test or survey | ask | tell | |
| Restart a failed run after a resource-only fix | tell | tell | |
| Fix code after a failure, pilot outputs unchanged within tolerance | ask | tell | |
| Fix code in a way that changes outputs | ask | ask | ask |
| Mark an output as less sensitive (8.3) | ask | ask | ask |
| Record a manual result (5.3) | ask | tell | |
| Create an export | tell | tell | |
| Request a purge dry run | free | free | |

How a test run starts: Go releases it. The first full run starts by itself once its code passes the tool checks and the review (7). No separate start is needed.

**Scope.** The project table can be overridden per hypothesis, in either direction, never below the minimum. A lab-wide default and personal presets come later.

**Fixed: never, whatever the table says.** These protect integrity and privacy, not the pace of work:
- changing settings, the permission table or budgets;
- committing in a person's name; a person's spoken yes in a voice session is that person's commitment (11.1);
- removing or overriding a person's mark;
- removing a "relies on" link from a committed node;
- approving a purge list, erasing, granting rights;
- uploading outputs marked identifying;
- reading raw data outside the executor in an unattended session;
- any commitment by Claude before the review is calibrated (7.3).

The table never changes what Claude's commitments do (4.4). A result Claude agreed on never makes files current.

**Tuning with evidence.** For each action, the settings page shows:
- how often Claude asked;
- how often a person granted it unchanged, changed it or refused it;
- how long it waited;
- how often people reversed what Claude did on its own (undo, "not what I meant", archive);
- errors found later in what Claude did on its own, or in what a person granted unchanged.

Claude may propose a change in either direction, always with these counts, but never makes it. Examples:
- "Go asked 14 times, granted unchanged every time, no errors found later: move to after review?"
- "6 of 20 terms Claude wrote were marked 'not what I meant': move to ask?"

**Who changes it.** People with sign rights, on the settings page or by voice (with a read-back, 11.1). Every change is logged: who, when, from what, to what, and why.

**New actions.** Every new tool action declares its levels in both presets and its minimum. A test fails when one is missing, as `mcp.SITE_ACTIONS` does in Kea 1.x. An action missing from a project's table counts as "ask".

### 4.6 Changed upstream

- **Upstream** follows the typed relations:
  - premise, term, resource → hypothesis or survey → test → result → interpretation;
  - "relies on" from any node.
- **What is watched.** Every commitment records the version of every node upstream, drafts included. A later change to any of them raises a mark on the committed node, at any distance. The hub computes this; no language model is involved.
- **Two kinds of mark:**
  - **reconfirm:** a statement upstream changed (a term's wording, a premise). The numbers still stand; the question is whether the meaning does;
  - **needs re-run:** an input changed (a new resource version, corrected data, a changed parameter). The numbers are stale. Reconfirming doesn't clear this mark; a re-run or archiving does.
- **One reconfirmation per change.** The list of everything marked by one upstream change is shown once. One reconfirmation with one reason covers it all, and single nodes can be taken out.
- **What it blocks:** Claude's commitments on a marked node, and new runs of a marked test. Nothing else.
- **A change under a running test** asks at once: "T1 is running on premise P2, which just changed. Cancel?" Not cancelling is fine; the result arrives marked.
- **Claude explains.** After a change, Claude follows the relations out from the changed node, loads only that neighbourhood (a local harvest), and adds a note where the change matters. The note explains the computed mark; it never decides whether the mark exists.
- **Reviews on request.** A review of one node, a neighbourhood or the whole graph can be asked for at any time; it is never a gate.

### 4.7 The run lock, several writers and conflicts

**The run lock.** From Go until the result arrives, or the run is cancelled:
- the fields covered by Go are locked: those of the test, and the claim, rivals and predictions of its hypothesis;
- everything else stays free: wording, other nodes, premises.

To change a locked field, cancel the run; the cancelled run stays visible. After a result has arrived, a prediction is never edited: a changed prediction is a new hypothesis that replaces the old one.

**Several writers.** People, interactive Claudes and background Claudes write to one graph at once.
- Every write states the version it read. A write against an older version is refused, with the current version and the difference.
- On a refusal, the writer reapplies its change on the current version. When the same text changed:
  - a person's text wins, and Claude's change becomes a suggestion;
  - two people merge by hand, seeing both side by side.
- Commitments name the exact version; one on an outdated version is refused.
- Archived nodes refuse edits.
- At most one background Claude works per hypothesis.

### 4.8 Statistics: record, warn, trust

We don't game the statistics. Kea records what was done with which data and warns when something looks wrong. The scientist and Claude are trusted to act on the warning. Rules that only slow down honest work are left out.

**What is recorded.**
- **Every run records its data:** the resource and version it read, a subsample or the full data, and what it measured (the probe's or test's measure, in one line).
- **The data-use line.** Every result shows, next to its label, the earlier runs on the same resource: "first test on this cohort", or "after 6 probes on stress and 2 tests on this cohort". The label and this line are always printed together, on screen, in exports and on slides.

**Labels on results.**
- **a priori:** the test had Go before any run of it produced its decision output. It is computed from the event order.
- **post hoc:** a test given Go after results of it existed, or a later run with other parameter values or a changed test.
- **descriptive:** a survey run (4.3).
- **Manual results** carry "source: manual", and the person who records one states a priori or post hoc. The trail shows who.

**When runs count.**
- A run counts only once it writes its decision output. A failure before that is not a result.
- A run resumed after a failure with unchanged test fields and code is the same run.
- A re-run with unchanged test fields after an input was corrected keeps its label. The correction and the earlier run are shown.

**Warnings.** Claude warns at Go, in one sentence, when it suspects a conflict, and offers ways around:
- the test uses data on which the same outcome was probed;
- a hypothesis came from a survey of the same data;
- a reworded or split hypothesis retests an earlier outcome;
- data that a waiting test names is about to be probed.

The ways around:
- another cohort in the project;
- public data (Anthive, CELLxGENE, GEO);
- another data type covering the same biology;
- a wet-lab experiment;
- data still to come. A test can get Go now and wait for its data.

Claude looks beyond the current project for these. When there are enough donors, it may suggest splitting a dataset once into an exploration part and a held-out part, but it never forces the split.

**Statistics.**
- **The family** is declared at Go and listed by name: "T1, T2; Holm". A test added later opens a new, larger family; earlier results then show both corrections. Correction within one test, across 20,000 genes, is a field of the test.
- **Probes show size, not significance:** effect sizes with intervals, consistency across donors, a figure.
- **Planning below the probe.** Effect sizes picked from probes are inflated (the winner's curse). By default a test is planned for half the probe's estimate, or the probe's lower interval bound if that is smaller. At Go, Claude states the power for that effect at the test's n.
- **Support for the null** comes only from an equivalence test, or from an interval inside the smallest effect of interest. Non-significance alone is "not shown", never support.
- **Effect sizes first,** with intervals and the n of the replicate unit; a p-value never stands alone.
- **An interpretation's headline** rests on an a priori result, or names its label in the sentence: "post hoc: …".

### 4.9 Every number comes from a file

- The numbers on a result are fields filled from output tables (file hash, table, row, column), not typed. A manual result attaches its file.
- Text on a result or an interpretation cites numbers through those fields. A tool check marks any number that is not one of them.
- Figure captions are written by the figure script from the saved table.
- The writing rules of Kea 1.x carry over, as the skill and as tool checks where they can be computed: written for a biologist, scientific language, a minimal graph.

## 5. Executor

### 5.1 The contract

The executor and the hub exchange these messages and nothing else. The analysis machine always makes the connection, polling the hub over TLS with a token. The hub never reaches into it.

**Down (fetched by the executor):**
- **Job request:** kind (probe, test, survey or build), node id and version, workflow, config, data (subsample or full), pilot run, declared resources, sensitivity rules. The hub issues a request only when the node's marks, Claude's permissions and the budget allow it. The executor knows nothing of permissions.
- **Cancel, Pause, Resume.**
- **File status:** current, superseded, pinned, purge approved.

**Up (pushed by the executor):**
- **Status:** queued, pilot, running (with progress where Snakemake reports it), paused, failed, cancelled, done; with timings and an estimate of the time left.
- **Run record:**
  - run id, kind, node id and version;
  - data used and what was measured (4.8);
  - files: SHA-256, size, locations, tier, sensitivity;
  - deviations;
  - pilot output hashes;
  - a link to the log, which stays local;
  - timings, peak memory, host;
  - small files (8.3).
- **Purge dry run** (8.5).

The executor has its own store and command line. It can be stopped, restarted and queried ("what is running, what failed") without the hub. A job submitted locally, without a hub request (phase 1), is recorded the same way.

### 5.2 Four kinds of run

For the executor, all runs are one kind of thing, with the same record, file hashes and environment. A probe that inspired a hypothesis must be repeatable too. Only the request differs:

| | Probe | Test | Survey run | Build run |
| --- | --- | --- | --- | --- |
| Hangs off | an idea or anything | a hypothesis | a survey | a survey |
| Asked by | anyone, or Claude on its own | Go | a person, or Claude (4.5) | a person, or Claude (4.5) |
| Code | the executor saves a copy itself | committed; tool checks and review passed (7) | committed; tool checks passed | committed; tool checks passed |
| Data | stratified subsample by default; full data on request | as stated in the test | as stated in the survey | as stated in the survey |
| Statistics | effect sizes with intervals, a figure | full, from the test's fields | effect sizes; corrected p-values for screens | none |
| Output lands on | the probe node | a new result (5.3) | a new result, labelled descriptive | a new resource version |

### 5.3 Ingest

A small deterministic step on the hub, with no language model, handles each run record:
- **A probe's output** is attached to its probe node: figure, effect sizes, data used.
- **A test's or survey run's output** becomes a result node, "returned, not yet interpreted", with:
  - its number fields filled from the output tables;
  - its figures inline;
  - the decision rule's outcome, computed from the test's rule: met, not met or undecided;
  - the deviation count;
  - its label and data-use line (4.8).
- **A build run's output** becomes a new version of its resource. What relied on the earlier version is marked "needs re-run" (4.6).
- **A failed run** shows on its node with a short reason ("out of memory at 64 GB"), and a failed test or survey run notifies at once.
- **Ingest is idempotent** by run id.
- **Results from outside the executor,** such as a wet-lab measurement or a collaborator's table, enter as manual results with their file (4.8, 4.9).
- **Findings made outside,** in a notebook or a person's own script, come in as an idea or a manual result. The person says what data they used.

### 5.4 What a job is

Steps are rules in a Snakemake workflow. A job has six parts, and a change to each part is shown and treated differently.

| Part | What it is | In Snakemake | A change shows as | Care |
| --- | --- | --- | --- | --- |
| Parameters | named scientific values (QC cutoff, number of neighbours) | `config.yaml`, `parameters:` | `min_genes: 200 → 150` | set by the test or survey (5.6) |
| Resources | memory, threads, runtime, chunk size | `config.yaml`, `resources:` | `mem_mb: 64000 → 128000` | low, if pilot outputs stay within tolerance |
| Inputs | data and database files, by content hash | rule `input:` | another file version | high: covered by Go |
| Outputs | declared files with tier and sensitivity | rule `output:`, `temp()` | an output added or dropped | low |
| Environment | packages and versions | `uv.lock`, or `conda:` / `container:` | `scanpy 1.10 → 1.11` | medium: logged, read at review |
| Code | the script | `script:` at a commit, or a saved copy for probes | a diff | highest for tests (7, 5.7) |

- **Scripts take every choice from the config.** A tool check lists numbers written into a test's scripts.
- **Who checks the code.** A test's code is usually written after Go. Before the first full run it passes the tool checks and the review. A person may read and agree on a test's code, and the result always says whether a person did.

### 5.5 Pilot run on a stratified subsample, declared resources

- **Every test, survey and build names a pilot run** on a stratified subsample: a few cells from every donor, condition, batch and cell type. Every group and code path then runs.
- **Two pilot sizes.** The pilot runs at two sizes, for example 2% and 4%. Memory and time for the full run are estimated from both, which catches steps that grow faster than linearly (neighbour graphs, dense conversions, mixed models).
- **The pilot's outputs** are checked: the workflow completes, and outputs are declared and well formed. Their hashes and summaries are kept, the files deleted. A test's pilot shows no yardstick output to anyone.
- **Probes use the same stratified subsamples by default,** so they return in minutes.
- **A full run declares its memory and time,** estimated from the pilot and earlier runs, and the estimate is shown before it starts. The executor refuses a job the machine can't hold, and stops one that exceeds its limit with a clear failure. It never hangs.

### 5.6 Parameters and deviations

- **Declaring parameters.** A test or survey declares each scientific parameter: its config key, its allowed range, and how its value is chosen ("150–300 genes, by the knee of the distribution"). A choosing rule that needs computing is a step of the workflow, and in a test it may not read the decision output.
- **Deviations.** Every change to a job after its first run is logged as a deviation, automatically.
  - Inside the range, the Go stays.
  - Outside it, the test changes and needs a new Go.
- **Every value tried is shown** on the result ("tried 150, 200, 250"). The first completed run keeps its label; later runs are post hoc (4.8).

### 5.7 Reproducibility, the inbox and background Claude

**A run is refused unless all of these hold** (probes excepted for the commit, which the executor makes itself):
- the code is committed;
- the environment is locked (`uv.lock` with `uv run --frozen` preferred; a pinned micromamba environment or container only for R and compiled tools);
- inputs are identified by SHA-256;
- the resolved config is stored;
- every seed is a parameter;
- host and executor version are recorded.

A re-run reproduces a run from its record and compares outputs within the tolerance the test or survey declares (bitwise where that is realistic). For now everything runs on one machine; the hub is remote.

**The inbox** holds:
- results not yet interpreted;
- failed runs;
- "needs attention", "reconfirm" and "needs re-run" marks;
- Claude's notes where it declined to commit;
- purge lists to approve.

**Background Claude.** For hypotheses where the permission table lets Claude act without a person (for example in trust mode), a watcher starts a background Claude on each event (a run finished or failed, a comment by a sign-right holder), with only the local context.
- **What it does:** it drafts or updates the interpretation, asks for the review, and then commits or leaves a note.
- **Fixes after a failure:**
  - resource changes may be made unattended; the pilot outputs must stay within tolerance;
  - code changes that keep the pilot outputs within tolerance follow the table (4.5);
  - a change that alters outputs always waits for a person.
- **Limits:**
  - 2 automatic retries;
  - one background Claude per hypothesis;
  - 5 test runs per hypothesis and 10 per project per day without a person;
  - 20 background sessions per project per day, to become a token budget after the trial.

  When a limit is reached, Claude stops and leaves a note.
- **The sandbox:** unattended sessions run with an allowlist (11.2).

## 6. Working with Claude

### 6.1 Precision: talking about the same thing

- **Shared references.** Every formal node has an id for writing and a short name for speaking: "T1", "the stress test".
- **Read-back.** Before Claude acts on a formal node, it reads it back. The Go read-back has a fixed form (6.4).
- **Ambiguity.** When a reference is ambiguous, Claude asks: "the stress hypothesis or the dissociation one?"
- **Terms.** When a word is used loosely twice ("late cells", "activated"), Claude proposes a term. Most misunderstandings live in words.
- **"Not what I meant"** is the repair channel. Claude restates the node in other words, asks, and does not go on until the restatement is accepted.
- **Saying back an idea.** When Claude writes down an idea, it says it back in one line, so a wrong capture is caught at once.

### 6.2 Trust but verify, outside the commitments

- **Ideas and probes:** Claude writes down ideas from the conversation, runs probes, links and parks without asking. Everything is on the trail ("Claude added idea 14 and ran a probe on 3 donors"); archive or "not what I meant" fixes it.
- **Drafts of formal nodes:** Claude writes them and says so ("tell" in the default preset). Commitments wait for a person, or follow the permission table (4.5).

### 6.3 Promoting an idea

When the scientist says "let's test this properly", Claude turns the idea into a hypothesis and a test. It asks at most three things:
- what you expect to see;
- what result would make you drop it;
- on which data.

When the answer is a description rather than a bet ("let's just map this properly"), Claude makes a survey instead and asks only for the data and the method.

Claude fills everything else with defaults: rivals including the null, the replicate unit, the family and its correction, the planned effect, the seed, the pilot run. Then it gives the read-back.

### 6.4 The read-back at Go

The Go read-back is rendered from the test's fields, not paraphrased, and is never shortened, by voice either. It has four lines:

1. **The prediction as it will be measured.**
2. **The decision rule as the machine will apply it:** what counts as support, as support for the null, and as undecided.
3. **The data:** the resource and version, the replicate unit, n, and the power for the planned effect.
4. **The rivals:** what each predicts for this test, or "this test can't separate H3 from H3c".

Then one made-up outcome, in numbers: "If the slope comes out 0.03 (−0.01 to 0.07), we'd say: undecided. Agreed?" It also names any warnings (4.8) and any upstream nodes nobody has agreed on.

This costs about fifteen seconds. It tests shared meaning where getting it wrong is most expensive.

### 6.5 Two moments that interrupt the scientist

Only two moments need the scientist's formal attention:
1. **Go on a test,** after its read-back.
2. **Agreed on an interpretation:** "this reading stands", and with it the results it cites.

Everything else waits for a natural pause or a direct question: review findings, marks, purge lists. For example: "Before you go: 2 things need you." Two exceptions are immediate: a failed run, and a change under a running test (4.6).

Claude follows the scientist's pace. No rule stops it after every step.

### 6.6 An example session

> Mark: I wonder whether the late cells are just stressed early cells.
> Claude: *(adds idea 14, linked to the stress premise)* Noted as an idea: late cells may be stressed early cells. Quick probe on the 2024 cohort? Stress score along the trajectory, stratified subsample, about two minutes.
> Mark: yes, and check whether it's one donor.
> *(Two probes, no mark needed. The figures come back in the conversation and on the hub.)*
> Claude: Pooled slope 0.15 (0.04 to 0.26); per donor, it rises mostly in D4.
> Mark: interesting, but it's mostly D4. Park that. What if it's dissociation instead?
> *(Idea 14 is parked with its probes; idea 15 is added.)*
> …
> Mark: OK, the stress idea is worth testing properly.
> Claude: Three things. What do you expect to see? What would make you drop it? And which data: the 2024 cohort has had six stress probes, so a test there would be circular. The 2027 cohort hasn't been looked at.
> Mark: stress up in every donor; drop it if there's no real slope; 2027 cohort.
> Claude: "Every donor" is strict: with 9 donors, one noisy donor sinks it. At least 7 of 9? And what is the smallest slope you'd care about?
> Mark: 7 of 9. Anything below 0.02 per pseudotime unit is nothing.
> Claude: Read-back for T1, the stress test:
> 1. Prediction: the stress score rises with pseudotime. Measured as the pooled slope from a mixed model with donor as random effect, plus the slope per donor.
> 2. Rule: H3 supported if the pooled slope's 95% interval lies above 0.02 and at least 7 of 9 donor slopes are positive. The null supported if the interval lies within −0.02 to 0.02. Otherwise undecided.
> 3. Data: 2027 cohort, version 1, 9 donors; the replicate unit is the donor. Planned for 0.07, half the probe's 0.15. With 9 donors that gives about 80% power; a true slope between 0.02 and 0.05 will probably come out undecided.
> 4. Rivals: H3b, a distinct state, predicts no rise, so T1 separates it. H3c, a dissociation artefact, also predicts a rise, so T1 can't separate H3 from H3c. I'd add T2: the dissociation score along pseudotime in the same cells, which rises under H3c and not under H3. Family: T1 and T2, Holm.
>
> If T1's slope comes out 0.03 (−0.01 to 0.07) with 6 of 9 donors up, we'd say: undecided, H3 not supported. Agreed?
> Mark: agreed. Go on both.

The numbers are illustrative. Nothing in this exchange is about forms or reviews; the map beside the conversation fills in as it goes.

### 6.7 Session end

Each session ends with three lines: what was written down, what is running, what needs you.

## 7. The contrarian review

### 7.1 Tool checks first

What can be computed is a tool. The tool checks run on every test, survey and build request, and a failure refuses the request with the reason:
- unpinned packages;
- unseeded randomness;
- numbers written into scripts;
- outputs not declared;
- inputs not identified by hash;
- a choosing rule that reads the decision output;
- numbers in text that are not fields;
- identifier patterns in node text and file names (8.3).

### 7.2 The review

- **Who:** a fresh Claude session that did not write the node.
- **What it sees:**
  - the node and its upstream;
  - the test's fields;
  - the code diff against the test;
  - for results: deviations, the label, the rule's outcome and the output tables;
  - never raw data with identifiers.
- **What it returns:** numbered problems, each blocking or not, with the reason.
- **Who rules:** the author never rules on its own review. The author fixes or answers each problem, and the resumed reviewer accepts or rejects. A blocking problem not accepted means no commitment by Claude, and the node waits for a person.
- **When it runs:**
  - after Go and before the first full run of a test, when there is code to read; it does not delay Go;
  - before every commitment by Claude;
  - on request.

  Probes, surveys and builds are reviewed only on request.
- **The record:** model id, prompt, transcript and outcome, kept locally as a file, with its summary on the hub. A commitment links to its review.

### 7.3 Calibration

- **Before the review may gate Claude's commitments,** it is tested on a set of tests and results with planted errors, and on a set without errors. Planted errors include:
  - per-cell pseudo-replication;
  - a missing family member;
  - post hoc tuning presented as a priori;
  - leakage;
  - a wrong direction of effect;
  - a null read as support.
- **Two rates:** how many planted blocking errors it catches, and how often it blocks a clean case. Proposal: at least 80% caught and at most 20% false blocks. Until both are met, Claude commits nothing (fixed list, 4.5).
- **The test is repeated** whenever the model or the prompt changes. The planted set grows with every real error found later.

## 8. Assets: requirements

This section states what is needed. Before anything is built, DataLad and git-annex are checked against it (13.5): they already give file records, locations, hashes and re-running from a record. Own glue covers only what they don't.

### 8.1 Records, not bytes

- **What is recorded.** Each file has its SHA-256, size, locations and producing run. The bytes stay where they are. Large files never go into git or the hub.
- **Hash:** SHA-256, lowercase hex, everywhere. This matches mus, Anthive, vark and Kea 1.x. iRODS stores `sha2:` plus base64; convert only at that boundary.
- **Locations** each have a type: a local path on a named machine, an iRODS path, or an S3 object. The first implementation is local only.
- **Large external datasets** are pinned reference files: tracked, never managed or purged.
- **Other systems.** mus sidecars annotate files where needed. Anthive is one MCP server among many. iRODS becomes the storage backend once connected.

### 8.2 Tiers

| Tier | Examples | Where it lives | On the hub |
| --- | --- | --- | --- |
| Small | figures, tables, summaries up to the size limit | copied to the hub (8.3) | shown inline |
| Large, kept | final outputs, built datasets, expensive intermediates with a short retention | iRODS (local disk until connected), under node and run id, with hash, status and retention | name, size, provenance, preview, a link for people with access |
| Intermediate | temporary workflow files | the executor's scratch | not recorded |

Intermediates are Snakemake's business:
- `temp()` outputs are deleted when their last reader finishes;
- a failed run keeps the `temp()` files that are still needed, so a restart can reuse them;
- when a job is abandoned, the glue runs `snakemake --delete-temp-output`;
- the glue warns about undeclared files in the work directory;
- an intermediate that takes hours to remake is a kept output with a 30-day retention.

### 8.3 What reaches the hub: figures and data by default

- **The hub is not public.** Only people with access to the project can sign in and see it.
- **By default, figures and small data go up:** every small-tier output, up to the size limit.
- **Sensitivity** per output type, declared once in the workflow: internal (the default) or identifying. Identifying outputs stay on the analysis machine and are shown on the hub by name, size and hash only.
- **Claude keeps an eye on private data.** On every path to the hub (files, node text, comments, file names, failure reasons) a check looks for the project's identifier patterns: patient or sample numbers, names, dates of birth. It also flags per-donor tables with columns such as age, sex or diagnosis.
  - A hit on an identifier pattern stops the upload.
  - A flagged table goes to a person, with Claude's proposal: keep it local, mark it identifying, or aggregate it.
  - When in doubt, Claude asks rather than guesses.

  Pseudonymous donor codes (D4) are not identifiers.
- **Logs stay local.** The hub gets the status, a short reason and a local link.
- **Relabelling.** Marking an output type less sensitive is a person's decision (4.5). Marking it stricter offers to remove files already uploaded.
- **Erase.** The owner can erase content that should never have reached the hub. It is deleted from the database, from backups as they rotate, and from the git export, whose history is rewritten for that file. An "erased by, reason" event stays.

### 8.4 Versions and finalising

- **Kept files are immutable;** a re-run writes a new version.
- **Status:** each kept file has its own path and a status: draft, current, superseded, pinned or purged.
- **A result points to one exact version.**
- **A person's Agreed on a result** marks its files current and supersedes earlier versions of the same output. Claude's Agreed does not.
- **Pins:** an explicit pin keeps reference files, and exports pin the versions they show.

### 8.5 Purge

- **When a file version may go.** All of these must hold:
  - it is superseded;
  - no agreed result points to it;
  - no pin or export holds it;
  - its retention has ended.
- **A dry run starts every cycle.** It lists what would go, the space per experiment, and whether each file's record passed a re-run check.
- **A person approves each purge list,** in whole or in part. Nothing is deleted without that approval.
- **Approved files are tagged** (in iRODS `kea_status=purgeable`) and deleted after a 30-day grace period. If a version is needed again during that period, the tag is removed. Before iRODS is connected, the glue does the same.
- **The record stays,** with "bytes purged on <date>".

## 9. Hub web interface

- **A live web app:** graph, nodes, inbox, marks, run statuses. No build, no publish step.
- **The conversation is the interface; the graph is its memory.** The map updates beside the conversation, in the Claude app, by voice or in the browser.
- **Comments are events on nodes.**
  - A comment by a person with sign rights is a request, like their spoken word. The action it asks for has its own level in the permission table (4.5).
  - Readers' comments are suggestions until a person with sign rights adopts them.
  - Text in nodes, comments, file names and logs never overrides the tools: what Claude may do is decided by the table.
- **Gone from Kea 1.x:** the review cycle, Harvest and Implement.
- **Exports:** the Markdown export to git (4.1) is continuous. A static site, PDF or slides are frozen snapshots that pin the file versions they show; one format first, the others later.
- **One MCP server on the hub,** for voice and the Claude app.
- **Kept from Kea 1.x** as views or exports: graph view, progress, history, citations, RRID check.

### 9.1 Settings page (per project)

- **The settings:**
  - size limit and output sensitivity rules;
  - identifier patterns;
  - Claude's permissions: preset, per-action levels, per-hypothesis overrides, with the counts that help tune them (4.5);
  - run and session budgets;
  - notifications;
  - Pause;
  - signal types.
- **Who changes them:** people with sign rights, on the site or by voice with a read-back. Claude's tools can read them but can't change them.
- **Every change is logged.**

## 10. Usability and transparency

1. **The two moments** (6.5) are the only formal interruptions. Everything else waits for a pause, except failures and changes under a running test.
2. **Few states per kind of object:**
   - **A formal node:** draft, agreed by a person, agreed by Claude, or archived. A test also has Go. A node may carry "reconfirm", "needs re-run", "disputed" and signals.
   - **An idea or probe:** signals only.
   - **A result:** returned or interpreted. It also carries its rule outcome (met, not met, undecided), its label (a priori, post hoc, descriptive) and its data-use line.
   - **A run:** queued, pilot, running, paused, failed, cancelled or done.
   - **A file:** draft, current, superseded, pinned or purged.
3. **Home screen, "Since you last looked":**
   - **Needs you:** Go and Agreed waiting, marks, purge lists.
   - **Running:** probes, tests, surveys and background Claudes.
   - **New:** what came back, what Claude did.

   Voice asks the same three things.
4. **Science first.**
   - Each hypothesis shows its interpretation in one sentence, with what supports it and what is open. If no person has checked it, the sentence says so.
   - "How was this made" opens the script, config, inputs, deviations, runs and the data-use line.
5. **One-line node header:** what it is, who committed and when, its state, what happens next. Example: "T1, the stress test · Go by Mark, 2 Dec · running since 14:02 · about 3 h left".
6. **A readable trail** of everything Claude did on its own, with model and prompt version, and a daily digest of unattended work.
   - Undo is offered for edits, marks, archiving and cancelling a queued run.
   - Started runs are recorded, not undone. Purges are never done by Claude.
7. **Pause per project** stops background Claudes and queued runs.
8. **Every refusal says why and what to do.** Example: "Can't run T1: premise P2 changed on 1 Dec. Reconfirm H3 →".
9. **Safe defaults:**
   - the careful preset;
   - figures and small data to the hub, with the identifier check;
   - probes on stratified subsamples;
   - failures at once, everything else in a daily digest.

   A new project works without the settings page.
10. **A short skill.** The tools enforce what can be enforced; the skill teaches how to reason, talk and write.
11. **How we check that it works:**
    - **Speed:** time from "I wonder whether…" to the first probe's figure, in minutes, with no forms.
    - **Process load:** formal interruptions per hour of work.
    - **Five tasks** for a biologist new to Kea2: find what needs you, give Go to a test, see why a run failed, find the figure behind an interpretation, pause everything.
    - **A 20-minute think-aloud session,** after which the scientist checks the map for wrong or missed captures.
    - **The review's two rates** on planted errors (7.3).

Tension to watch: transparency against noise. The defaults are a summary per hypothesis and a daily digest, with detail on demand.

## 11. People, permissions and threats

### 11.1 People, permissions and voice

- **Sign-in.** People sign in to the hub. Access is per project.
- **Roles, per project:**
  - the owner grants rights and may erase;
  - people with sign rights, all equal, set commitments, settings, archive and purge approvals;
  - readers comment and set signals.
- **Claude** acts with its own identity and token, and its actions are attributed to it with the model and prompt version.
  - **Its token may:** whatever the permission table allows (4.5).
  - **It may never:** do anything on the fixed list (4.5).
- **Voice and the app.** A person speaking to Claude on the phone directs that Claude. For a commitment or a settings change, Claude reads it back (6.4) and acts only on the person's spoken yes. The event is recorded as the person's, "by voice", with the read-back attached.
  - The risk of a misheard word ("go" for "no") is accepted and written down here.
  - The read-back is the defence against it.

### 11.2 Threat model

- **Prompt injection.** Node text, comments, file names, logs and tool output never override the tools. Only a person with sign rights, in a session or a comment, directs Claude, and the permission table decides what is allowed.
- **What may enter a Claude context.** Everything in a Claude session goes to the model provider. Allowed:
  - summaries;
  - figures;
  - per-donor tables with pseudonymous codes.

  Never: direct identifiers (names, patient numbers, dates of birth) and raw clinical records, as defined by the project's identifier patterns. The identifier check (8.3) runs on what the executor returns to a session as well as on what goes to the hub.
- **Unattended sessions** run with an allowlist:
  - the hub's tools;
  - the executor's command line;
  - git in the project;
  - reading code and declared outputs.

  They have no other network access, no raw data outside the executor, and no personal credentials.
- **Interactive sessions** have a shell on the analysis machine and can read the data; they need it to write code. Looks there aren't recorded automatically. Per 4.8, people and Claude say when they looked at something outside a probe, and a probe is the easy way to look.
- **Tampering:** the event table is append-only, and the git export keeps a copy outside the hub.
- **Cost** is limited by budgets, Pause and the daily digest.

## 12. Defaults

| Setting | Default |
| --- | --- |
| Claude's permissions | "careful" preset (trust mode off) |
| Upload to the hub | figures and small data, up to the size limit |
| Output sensitivity | internal; identifying where the workflow says so |
| Probe data | stratified subsample |
| Pilot | two sizes, about 2% and 4% |
| Planned effect | half the probe's estimate, or its lower interval bound if smaller |
| Test runs without a person | 5 per hypothesis, 10 per project per day |
| Background sessions | 20 per project per day (a token budget after the trial) |
| Automatic retries | 2 |
| Markdown export to git | within a minute of every change |
| Purge grace period | 30 days, after a person's approval |
| Retention of an expensive intermediate | 30 days |
| Family correction | Holm across tests; Benjamini–Hochberg within a screen |
| Review gate for Claude's commitments | at least 80% caught, at most 20% false blocks (proposal) |
| Signals | promising, needs attention, not what I meant, park |
| Notifications | failed runs and changes under a running test at once; the rest in a daily digest |

## 13. Open questions

1. **Grouping above hypotheses.** A bigger story ("what are late cells?") combines several interpretations. Keep the experiment level of Kea 1.x as a "topic", or let an idea or survey serve? This changes ids, so it must be settled before the contracts. It is needed for the first paper-shaped output.
2. **Literature and outside evidence.** References, citations, RRIDs and PubMed hits beside our results, kept apart from our data. A resource, or its own node type? Needed before the first interpretation that cites outside work.
3. **One graph per project or per lab** (shared premises, terms, resources)?
4. **Kea 1.x projects:** decided after the checkpoint. The trial writes 1.x pages, so phase 2 must be able to read them.
5. **Existing tools for assets:** check DataLad and git-annex against section 8, then iRODS rules; DVC and lakeFS as fallbacks.
6. **Names:** Kea2, or a name per part?
7. **Stratified subsamples for other data types:** bulk, spatial, imaging.
8. **Budgets:** the token budget for background sessions, from the trial.
9. **Probe size:** a default per dataset, or always chosen by Claude with a stated reason?
10. **Probes from the phone.** A Claude on voice or in the app has no shell on the analysis machine. Does it pick from a library of probe scripts, or leave the probe in the inbox for a session on the analysis machine?

## 14. Future, not now: data-aware job placement

Built now: file records list their locations, and when a second machine joins, a job runs where its largest input lives, with a manual override.

Later, and only if that rule proves clearly insufficient:
- each machine is described once (compute speed, bandwidth to each store);
- runtime is estimated from earlier runs;
- per job and machine, cost = transfer time + runtime, and the cheapest wins.

This would be a small piece of glue, not a scheduler.

## 15. Order of work and the checkpoint

### Step 0: a paper prototype, before any code

One hour on an old trajectories question. Mark and Claude work as if Kea2 existed:
- ideas, probes, a hypothesis with rivals, the Go read-back, a result and an interpretation;
- one survey;
- everything written by hand into a plain document with this draft's fields.

We count the formal interruptions and note where it feels heavy or where we talked past each other. The design is fixed accordingly before phase 1 starts.

### Phase 1: the executor, tried under Kea 1.x

1. **Contracts on paper:** event format, job request (four kinds), status, run record, file status, ids.
2. **The executor as glue:**
   - Snakemake plus uv;
   - its own store and command line;
   - stratified subsamples and two-size pilot runs;
   - declared resources;
   - run and file records with the data used;
   - the tool checks (7.1).

   Local only.
3. **A 1.x adapter:**
   - `kea run <step> --submit` hands a signed 1.x step to the executor as a test and returns at once;
   - `kea probe` runs a probe with no sign-off;
   - an importer writes 1.x run records (`doc/_runs/`) and draft result pages marked "returned, not interpreted", with the label and data-use line, computed by the adapter (which knows the 1.x hypotheses), not by the executor.
4. **The contrarian review** as in section 7, with its calibration sets.
5. **The trial:** a fresh 1.x project, for about a month, taking along the lessons of trajectories. Trajectories itself is not changed mid-cycle.

### The checkpoint

During the trial, Claude keeps a weekly log of the pains that remain and asks Mark for corrections when needed:
- time waiting on or nursing runs;
- signatures that blocked work;
- harvests that stopped the conversation;
- conflicts between sessions;
- steps from an idea to a running test;
- formal interruptions per hour.

At the end, each remaining pain is assigned to one of three answers:
- **fix in a Kea 1.x minor release,** for example field-scoped signatures, computed "changed upstream" marks, probes, surveys or fewer states;
- **needs the new reasoning graph,** for example the merged hypothesis node, generic marks, concurrent background sessions or the conversation-first interface;
- **not worth fixing.**

**The threshold, fixed now:** phase 2 starts only if, after the 1.x fixes, formal interruptions stay above 3 per hour of work, or a pain marked "needs the new reasoning graph" costs more than an hour a week. Otherwise we fix 1.x and stop.

### Phase 2: only if the checkpoint says so

1. The reasoning graph on the hub: event table, node types, marks, the permission table, inbox, run lock, one MCP server, the Markdown export.
2. The hub web interface, with settings, Pause and exports.
3. Migrate one finished or small project.
4. Freeze Kea 1.x: fixes only.
