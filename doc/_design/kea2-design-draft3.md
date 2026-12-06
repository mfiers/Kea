# Kea2 design

Mark Fiers, with Claude. Draft 3 of 2 December 2026, for review.

Sources:
- the report "Kea2: splitting Kea into three tools" (1 December);
- the voice notes "Kea2: staying on the science" (1 December);
- the discussion of 1–2 December;
- the contrarian review of draft 1 (`kea2-review-fable-2026-12-02.md`).

Earlier drafts are kept beside this file: `kea2-design-draft1.md`, and `kea2-design-draft2.md`, which lists what changed after the review. This folder starts with `_`, so Kea does not read it as pages.

## What changed since draft 2

Draft 3 is rebuilt around ease of use: a scientist should be able to think out loud with Claude, with formality only where it buys something.

- **Formality has two purposes** (2, 4):
  - **precision:** talking about the same thing with Claude, which is cheap and constant;
  - **commitment:** fixing a test before its results, which happens only at the test.
- **Two informal node types: idea and probe.**
  - Probes are quick runs with no signature. They are counted against the data they look at, and show effect sizes, not p-values.
  - Fiddling around is kept apart from building knowledge.
  - Outside the formal nodes the rule is trust but verify (4.2, 5.2, 6).
- **Question and hypothesis are merged into one node, the hypothesis.** It holds a claim plus its rivals, including the null (4.2).
- **Renames:** plan → test, conclusion → interpretation. A result now carries only facts; all meaning lives in the interpretation (4.2).
- **Signatures become marks**, one generic mechanism with presets per node type:
  - **two commitments:** Go and Agreed;
  - **signals:** promising, needs attention, not what I meant, park, drop.

  More signals can be added later (4.3).
- **Working with Claude:** read-back before acting, terms for loose words, "not what I meant" as the repair channel, at most three questions to formalise, and two moments that interrupt the scientist (6).
- **p-hacking: warn, don't block.** Ways around are offered: independent or future data, other data types, a held-out part of the data, and planning for a smaller effect than a probe showed (4.7).
- **Claude's permissions are a table, not rules.** Every action has a level: free, tell, after review, ask or never. Presets cover "careful" and trust mode, and levels can be overridden per hypothesis. Counts of how each permission was used help tune it, and a short fixed list can never be loosened (4.4).
- **The small first run is a "pilot run" on a stratified subsample.** "Test run" now means something else (5.5).

## 1. Why

Kea 1.x is opaque and cumbersome. It is hard to see what is happening, runs take hours or days, and the execution machinery keeps pulling the conversation away from the reasoning. Several things produced "signing hell":
- six signature states;
- process words (harvest, implement, recheck);
- hidden mechanics (exit codes, cycle events, builds);
- rules written as prose for Claude;
- a pace rule that stopped Claude after every step.

On trajectories a holding rule kept a signed step from running (Q8 and S7, fixed in 1.42.1). A run was killed for lack of memory while Claude waited on it (S21).

Kea2 keeps the science in the centre and should not hamper the scientist. It aims at the sweet spot between a scientist breezing through a problem with wild ideas and the formal structure that makes reasoning with Claude precise and results defensible.

## 2. Principles

1. **The reasoning is the centre;** execution distracts as little as possible.
2. **Formality serves two purposes,** each with its own price:
   - Precision, so that Claude and the scientist talk about the same thing. It is cheap, constant, and mostly done by Claude.
   - Commitment, so that a test is fixed before its results. It is needed only where something will count as evidence.
3. **Thinking is free; building knowledge is formal.** Ideas and probes need no permission. Tests and interpretations do.
4. **Two graphs that meet at two points:** a test goes down, a result comes up.
5. **Rules live in tools, not in prose.** What Claude must not do, its tools do not offer. Every check that can be computed is computed; a language model judges only what cannot.
6. **Only bytes are deleted in normal work;** nodes and records are archived. The one exception is erasing content that should never have reached the hub (8.3).
7. **Prefer existing software** (Snakemake, uv, iRODS) over own code.
8. **Everything Claude does on its own is visible and attributed.** It can be undone where undoing is possible. What cannot be undone is never done unattended, apart from runs within a budget.
9. **Few concepts, in a biologist's words.**

## 3. The parts

- **Reasoning graph (a).** Ideas, probes, hypotheses, tests, results, interpretations and their support. People with sign rights and Claude build it on the hub.
- **Executor (b).** Jobs, runs and files, with scripts, configs, environments and inputs. Runs on the analysis machine. Knows nothing about hypotheses.
- **Hub web interface (c).** The live view of both graphs, comments, the inbox, settings, the voice and app link (MCP), and static exports.
- **Between them:** the event log (4.1) and a small, versioned contract (5.1), so that each part can be upgraded on its own.

Shared jobs that belong to no single part:
- working with Claude (6);
- the contrarian review (7);
- the agent loop (5.7);
- people, permissions and threats (11);
- identity: every node has one stable id across all parts and exports.

## 4. Reasoning graph

### 4.1 Storage: the event log is the truth

- **Every change is an event** in an append-only log. Changes include:
  - a node written;
  - a mark set;
  - a probe or test requested;
  - a run finished;
  - a comment;
  - a setting changed;
  - a conflict resolved.
- **One clock.** The hub gives each event the next sequence number and the hash of the event before it. "Fixed before the run" means "earlier in the log". Timestamps from other machines are shown but prove nothing.
- **Content stored separately.** An event holds the hash of its content, and the content is stored separately under that hash. Content can then be erased (8.3) without breaking the chain.
- **Copies.** The log is pushed every hour to a private git repository, with the same readers as the project.
- **The database is a view** built from the log. Rebuilding it from scratch is a tested command, and the database is also backed up every night.
- **A nightly Markdown export,** one file per node, goes into the same repository. It is a readable record that survives without Kea, not a way back in.
- **Claude reads and writes** through the hub's tools (MCP or API), never by editing files.
- **When the hub is down,** reasoning and new requests stop. The executor finishes what it has, and its records wait.

### 4.2 Node types

One graph. Informal is a property of a node's type, not a place: an idea or a probe is informal by nature, everything else is formal, and any node may link to any other.

**Informal: thinking out loud.** Claude adds these without asking; people verify them on the trail.

| Node | What it is | Example |
| --- | --- | --- |
| **Idea** | a thought, hunch, observation, open question or wild idea, in free text; hangs off anything | "Maybe the late cells are just stressed early cells" |
| **Probe** | a quick look at data, with what came back on the same node: no signature, a stratified subsample by default, effect sizes and a figure, no p-values; counted against the data it looked at (5.2) | "Stress score along the trajectory, per donor: rises in donor 4 only" |

**Formal: what we would defend.** Claude proposes these and reads them back. They carry commitments (4.3).

| Node | What it is | Example |
| --- | --- | --- |
| **Hypothesis** | a claim we bet on, with its prediction, and its rivals, each with its own prediction, always including the null | H3 "Late cells are stressed early cells" (stress genes rise along the trajectory in every donor); rivals H3b a distinct state, H3c a dissociation artefact, H3-null no effect larger than the smallest we care about |
| **Premise** | an assumption we build on | "Pseudotime orders cells by maturation in this tissue" |
| **Term** | what we mean by a word | "Late cells: the top 20% of pseudotime, per donor" |
| **Test** | how we decide between the claim and its rivals: data, measure, yardstick, statistics, parameters, pilot run; fixed before results | T1 "Stress score against pseudotime, mixed model with donor as random effect, on the 2027 cohort" |
| **Result** | the facts a test returned: numbers filled from files, the yardstick check, and its computed label (4.7) | R1 "Slope 0.12 (95% CI 0.08–0.16), 9 donors; yardstick met; confirmatory" |
| **Interpretation** | what the results mean for one hypothesis: which claim or rival they support, how strongly, what is still open; one per hypothesis, versioned as results arrive | "H3 supported by R1 and R2; H3c ruled out by R2; open: one sequencing batch" |
| **Caveat** | a limit on a result or an interpretation | "One sequencing batch only" |
| **Decision** | a choice we made, with its reason | "Normalise with scran, because…" |
| **Resource** | a dataset, tool or reference we rely on | "2027 cohort, 9 donors" |

Notes on the node types:

- **The usual path:** idea → probe → (promote) hypothesis → test → result → interpretation.
- **Promoting** turns an idea into a formal node (6.3).
- **A hypothesis is a claim with rivals.** An open question without a candidate answer ("what drives X?") stays an idea until there is something to bet on.
- **A rival that becomes interesting on its own** is promoted to its own hypothesis, linked to the first.
- **A result points to the claim or the rival it bears on:** H3 or H3c.
- **A result carries no meaning.** "Returned, not yet interpreted" is literal: meaning lives only in the interpretation, so a result and an interpretation are agreed by different acts.
- **A test may reuse a probe's script,** with a new config and new data. A probe can never become a test afterwards, because a test is fixed before its results.
- **Abandoned work stays visible.** A dropped hypothesis, test or probe is archived, and stays visible with its runs counted.
- **Moved out of the reasoning graph:** step, figure and artefact. They live in the executor (jobs, runs, files), one click away under "How was this made".
- **Ids:** the prefixes (H3, T1, R1) and the rival suffixes (H3b) are fixed with the contracts (15).

### 4.3 Marks

A mark is one generic mechanism. Each mark type is a small definition:
- its name;
- its kind (commitment or signal);
- the node types it applies to;
- who may set it;
- a one-line meaning that Claude reads.

Node types come with presets. People with sign rights can add new signals on the settings page. New commitments come only with a release, because their effects are built into the tools.

**Commitments.** They are bound to the exact wording of named fields, recorded with their event number, and they have effects.

| Mark | On | Means | Covers these fields |
| --- | --- | --- | --- |
| **Go** | test | run this as written | the hypothesis's claim, rivals and predictions (copied into the test), data, measure, yardstick, smallest effect of interest, test and correction, parameters with ranges and choosing rules, output sensitivity, pilot run |
| **Agreed** | any formal node | we mean the same thing, and I accept it | hypothesis: claim, rivals, predictions; premise, term, caveat, decision: statement; resource: identity and version; result: numbers, plan version, label (= the numbers are right); interpretation: its statement and the results it cites (= the reading stands) |

Changing the wording around those fields does not count as a change; changing a field does. A commitment also records the version of every node upstream of it (4.5). All people with sign rights are equal: one Go or Agreed is enough, and every mark is kept.

**What a commitment does.** This is the only list.

| Effect | Set by a person | Set by Claude (where its permissions allow, 4.4) |
| --- | --- | --- |
| Go: the executor may run the test | yes | yes |
| Proves the fields were fixed before results, by log order | yes | yes |
| Agreed on a result: its files become current, older versions superseded (8.4) | yes | no |
| Counts towards a purge (8.5) | only through a person's approval of the purge list | no |
| An interpretation shown on the hypothesis | as agreed | with "no person has checked this" |
| How it looks on screen, in exports and by voice | the person's name | "Claude, after review", visibly different |

**Signals.** One tap, with no wording bound and no effect beyond attention: they show, they filter, and Claude reads them. Ideas and probes carry signals only.

| Signal | Means |
| --- | --- |
| **promising** | spend time here |
| **needs attention** | something is off; look at it (people and Claude both set it; Claude's comes with a note) |
| **not what I meant** | Claude misunderstood: it restates the node and asks before going on (6.1) |
| **park** | not now; keep it |
| **drop** | wrong or dead; archive it |

A person may give a commitment on a node Claude committed to; the person's counts from then on. Results and interpretations are agreed one at a time, with their numbers on screen. Several tests under one hypothesis may get Go together, each shown in full.

### 4.4 Claude's permissions and trust mode

What Claude may do on its own is a setting, not a rule written into the design. The workflow can then be smoothed where it proves too rigid, or tightened where Claude proves too free, without a release.

**One table, checked by the tools.** Every action Claude can take through the hub's tools has an id. The project's permission table gives each action a level. The tools check the table on every call, so a changed level applies from Claude's next call; actions already under way are not affected.

| Level | Claude… |
| --- | --- |
| **free** | does it; it shows on the trail |
| **tell** | does it and mentions it in the conversation or the next digest |
| **after review** | does it only after a passed contrarian review (7); otherwise it sets "needs attention" with the problems named, and the node waits for a person |
| **ask** | proposes it and waits for a person |
| **never** | the tool does not offer it |

**Presets.** "Careful" is the default. "Trust mode" is a preset, so it stays a single switch, on the settings page or by voice, for a project or a hypothesis.

| Action | Careful (default) | Trust mode |
| --- | --- | --- |
| Write down an idea, link nodes, park | free | free |
| Set a signal | free | free |
| Run a probe | free | free |
| Create or edit a formal node (as a draft) | ask | tell |
| Promote a rival to its own hypothesis | ask | tell |
| Archive (drop) a formal node | ask | ask |
| Reconfirm a node after a change upstream (4.5) | ask | after review |
| Go on a test | ask | after review |
| Agreed on a hypothesis, premise, term, caveat, decision or resource | ask | after review |
| Agreed on a result | ask | after review |
| Agreed on an interpretation | ask | after review |
| Start a test run without a person (5.7) | never | after review, within the budget |
| Fix resources after a failure (pilot outputs identical) | tell | tell |
| Fix code after a failure | ask | ask; tell if the pilot outputs stay identical |
| Act on a sign-right holder's comment | ask | tell |

**Scope.** The project table can be overridden per hypothesis, in either direction. For example, one hypothesis may get "Go: after review" while the rest stays careful. People with sign rights may save their own presets, and a lab-wide default can come later.

**Fixed, never configurable.** These protect integrity and privacy, not the pace of work. The tools refuse them whatever the table says:
- changing settings, the permission table or budgets;
- acting as a person;
- approving a purge list;
- erasing;
- granting rights;
- uploading beyond the upload policy;
- reading raw data outside the executor in an unattended session.

Nor does the table change what Claude's commitments do (4.3). A result Claude agreed on never makes files current, at any level.

**Tuning with evidence.** For each action, the hub counts:
- how often Claude asked;
- how often a person granted it unchanged, changed it or refused it;
- how long it waited;
- how often people reversed what Claude did on its own (undo, "not what I meant", drop).

The settings page shows these counts next to each level. Claude may propose a change in either direction, but never makes it. Examples:
- "Go asked 14 times, granted unchanged every time, median wait 3 hours: move to after review?"
- "6 of 20 terms Claude wrote were marked 'not what I meant': move to ask?"

**Who changes it.** People with sign rights, on the settings page or by voice. Every change is logged: who, when, from what, to what, and why.

**New actions.** Every new tool action declares its default level in both presets. A test fails when an action lacks one, as `mcp.SITE_ACTIONS` does in Kea 1.x. An action missing from a project's table counts as "ask".

### 4.5 Changed upstream

- **Upstream** follows the typed relations: premise, term, resource → hypothesis → test → result → interpretation, plus "relies on" from any node.
- **Computed, not judged.** When a committed field anywhere upstream changes, the hub marks every committed node downstream "something it relies on changed". This works at any distance, with no language model involved. The mark appears in the "needs attention" list, and it goes when the node is reconfirmed by a person, or by Claude where its permissions allow (4.4), with a reason.
- **What it blocks:** Claude's commitments on that node, and new runs of a test carrying it. A run in flight keeps running (4.6).
- **Claude explains.** After a change, Claude follows the relations out from the changed node, loads only that neighbourhood (a local harvest), and adds a "needs attention" note where the change matters: what changed and why. The note explains the computed mark; it never decides whether the mark exists.
- **Reviews on request.** A review of one node, a neighbourhood or the whole graph can be asked for at any time; it is never a gate.

### 4.6 The run lock, several writers and conflicts

**The run lock.** From Go until the result arrives (or the run is cancelled):
- the fields covered by Go are locked: those of the test, and the claim, rivals and predictions of its hypothesis;
- everything else stays free: wording, other nodes, premises.

Premises are shared, so locking one would freeze other work. A premise that changes during a run marks the result "changed upstream". To change a locked field, cancel the run; the cancelled run stays visible and counted. After a result has arrived, a prediction is never edited: a changed prediction is a new hypothesis that replaces the old one.

**Several writers.** There is no project lease. People, interactive Claudes and background Claudes write to one graph at once.

- **Every write states the version it read.** A write against an older version is refused, with the current version and the difference.
- **Different parts changed:** the writer reapplies its change on the current version.
- **The same text changed:**
  - a person first: the person's text stays, and Claude's change becomes a suggestion;
  - another Claude first: the second Claude rethinks, and after two refused attempts leaves a note;
  - two people: the second merges by hand, seeing both side by side.
- **Commitments** name the exact version. One on a version that is no longer current is refused.
- **Inbox items** are claimed, and a claim lapses after 30 minutes.
- **Archived nodes** refuse edits.
- **Background Claudes:** at most one per hypothesis.
- **Every conflict** is an event.

### 4.7 Statistics and p-hacking

- **The family** is all tests under one hypothesis on the same inputs, identified by content hash, with Holm by default (Benjamini–Hochberg for screening). It is fixed at the first Go. A test added later raises the count, and results already agreed are marked "changed upstream".
- **Probes show size, not significance:** effect sizes, consistency across donors, a figure. Formal statistical testing is kept for tests.
- **Effect sizes picked from probes are inflated** (the winner's curse), so a test is planned for a smaller effect than the probe showed. Claude proposes the planned effect with its reason.
- **Labels on results, computed from the log:**
  - **confirmatory:** the first test run of this hypothesis on data no probe or test has touched;
  - **after N looks:** confirmatory, but on data already probed or tested N times ("tested after 14 looks at these donors");
  - **post hoc:** any later test run of the same hypothesis on the same data (other parameter values, a new test version, code changes);
  - **manual:** entered by hand (5.3).

  Nobody chooses the label. A post hoc result is shown beside the confirmatory one and never replaces it.
- **Warn, don't block.** At Go, when the test's data has already had looks, Claude says so plainly and offers ways around:
  - another cohort in the project;
  - public data (Anthive, CELLxGENE, GEO);
  - another data type covering the same biology;
  - a wet-lab experiment;
  - data still to come. A test can get Go now and wait for its data, which is the strongest form of fixing beforehand.

  Claude looks beyond the current project for these. When there are enough donors, it also offers to split a dataset once into an exploration part and a held-out part. It never forces the split.
- **A new hypothesis** that tests the same outcome on the same inputs as an earlier test is flagged (needs attention), so that a failed test cannot return as a family of one.
- **Support for the null** comes only from an equivalence test, or from an interval inside the smallest effect of interest. Non-significance alone is "not shown", never support.
- **Effect sizes first,** with intervals and the n of the replicate unit; a p-value never stands alone. Post hoc and exploratory results make no confirmatory p-value claim.

### 4.8 Every number comes from a file

- The numbers on a result are fields filled from output tables (file hash, table, row, column), not typed.
- Text on a result or an interpretation cites numbers through those fields. A tool check marks any number that is not one of them.
- Figure captions are written by the figure script from the saved table.
- The writing rules of Kea 1.x carry over as the skill and as tool checks where they can be computed: written for a biologist, scientific language, a minimal graph.

## 5. Executor

### 5.1 The contract

The executor and the hub exchange these messages and nothing else. The analysis machine always makes the connection: the hub never reaches into it.

**Down (fetched by the executor):**
- **Job request.** Kind (probe or test), node id and version, workflow, config, data (subsample or full), pilot run, declared resources.
  - The hub issues a test request only when the test has Go, carries no "changed upstream" mark, and the budget allows it.
  - It issues a probe request when a person or Claude asks, within the budget.
  - It signs every request, and the executor checks the signature. The executor knows nothing of Claude's permissions or budgets; the hub enforces them by what it issues.
- **Cancel, Pause, Resume.**
- **File status:** current, superseded, pinned, purge approved.

**Up (pushed by the executor):**
- **Status:** queued, pilot running, pilot failed, running (with progress where Snakemake reports it), with timings.
- **Run record:**
  - run id, kind, node id and version;
  - status (finished, failed, cancelled);
  - files: SHA-256, size, locations, tier, sensitivity;
  - deviations;
  - a link to the log, which stays local;
  - timings, peak memory, host;
  - small files allowed by the upload policy.
- **Purge dry run** (8.5).

The executor has its own store and command line. It can be stopped, restarted and queried ("what is running, what failed") without the hub.

### 5.2 Probes and tests: one kind of run

For the executor, a probe and a test are the same kind of run, with the same record, file hashes and environment. A probe that inspired a hypothesis must be repeatable too. Only the request differs:

| | Probe | Test |
| --- | --- | --- |
| Asked by | anyone, or Claude on its own; no mark needed | Go |
| Code | the executor saves a copy of the script itself; no commit needed | committed, tool checks and review passed (7) |
| Data | a stratified subsample by default; full data on request | as stated in the test |
| Statistics | effect sizes, consistency across donors, a figure | full statistics, from the test's fields |
| Output lands on | the probe node itself | a new result node (5.3) |
| Counted as a look at the data | yes | yes |

### 5.3 Ingest

A small deterministic step on the hub, with no language model, handles each run record:
- **A probe's output** is attached to its probe node: figure, effect sizes, data used.
- **A test's output** becomes a result node, "returned, not yet interpreted", with:
  - its number fields filled from the output tables;
  - small figures inline where policy allows;
  - the yardstick check computed from the test's rule (met, not met, undecided);
  - the deviation count;
  - its label (4.7).
- **A failed run** shows on its node with a short reason ("out of memory at 64 GB").
- **Ingest is idempotent** by run id.
- **Results from outside the executor** (a wet-lab measurement, a collaborator's table) enter as hand-written records with "source: manual". They are labelled manual, and they are not confirmatory unless a person says so with a reason.

### 5.4 What a job is

Steps are rules in a Snakemake workflow. A job has six parts, and a change to each part is shown and treated differently.

| Part | What it is | In Snakemake | A change shows as | Care |
| --- | --- | --- | --- | --- |
| Parameters | named scientific values (QC cutoff, number of neighbours) | `config.yaml`, `parameters:` | `min_genes: 200 → 150` | set by the test (5.6) |
| Resources | memory, threads, runtime, chunk size | `config.yaml`, `resources:` | `mem_mb: 64000 → 128000` | low, if pilot outputs stay identical |
| Inputs | data and database files, by content hash | rule `input:` | another file version | high: covered by Go |
| Outputs | declared files with tier and sensitivity | rule `output:`, `temp()` | an output added or dropped | low; sensitivity covered by Go |
| Environment | packages and versions | `uv.lock`, or `conda:` / `container:` | `scanpy 1.10 → 1.11` | medium: logged, read at review |
| Code | the script | `script:` at a commit (tests) or a saved copy (probes) | a diff | highest for tests (7, 5.7) |

- **Scripts take every choice from the config.** A tool check lists numbers written into a test's scripts.
- **Who checks the code.** A test's code usually gets written after Go. Before the first full run it passes the tool checks and the review. A person may read and agree on a test's code, and the result always says whether a person did.

### 5.5 Pilot run on a stratified subsample, declared resources

- **Every test names a pilot run.** It runs on a stratified subsample: a few cells from every donor, condition, batch and cell type. That way every group and code path runs, and memory scales predictably.
- **The pilot runs first.** Its outputs are checked (the workflow completes, outputs are declared and well formed) and then deleted. Only status, runtime and peak memory are kept, so the pilot reveals nothing about the yardstick.
- **Probes use the same stratified subsamples by default,** so they return in minutes. They still count as looks at those donors.
- **A full run declares its memory and time,** estimated from the pilot and earlier runs. The executor refuses a job the machine cannot hold, and stops one that exceeds its limit with a clear failure. It never hangs.

### 5.6 Parameters and deviations

- **Declaring parameters.** A test declares each scientific parameter: its config key, its allowed range, and how its value is chosen ("150–300 genes, by the knee of the distribution"). A choosing rule that needs computing is a step of the workflow, and it may not read the yardstick's output.
- **Deviations.** Every change to a test's job after its first run is logged as a deviation, automatically.
  - Inside the range, the Go stays.
  - Outside it, the test changes and needs a new Go.
- **Every value tried is shown** on the result ("tried 150, 200, 250"). Later runs are labelled post hoc (4.7).
- **Every run on a set of inputs is counted,** probe or test. A look at the data in an interactive shell, outside the executor, cannot be detected. Unattended sessions cannot do it (11.2). For interactive sessions, the count of executor runs is the record, so looks should go through probes.

### 5.7 Reproducibility, the inbox and background Claude

**A test run is refused unless all of these hold:**
- the code is committed;
- the environment is locked (`uv.lock` with `uv run --frozen` preferred; a pinned micromamba environment or container only for R and compiled tools);
- inputs are identified by SHA-256;
- the resolved config is stored;
- every seed is a parameter;
- host and executor version are recorded.

Probes meet the same rules, except that the executor saves the code itself. For now everything runs on one machine; the hub is remote. A re-run reproduces a run from its record and compares outputs by hash, or within a stated tolerance.

**The inbox** holds:
- returned results not yet interpreted;
- failed runs;
- "needs attention" marks, computed and set;
- Claude's notes where it declined to commit;
- purge lists to approve.

**Background Claude.** For hypotheses where the permission table lets Claude act without a person (for example in trust mode), a watcher starts a background Claude on each event (run finished, run failed, a comment by a sign-right holder), with only the local context.
- **What it does:** it drafts or updates the interpretation, asks for the review, and then commits or leaves a note.
- **Fixes after a failure:**
  - resources only, unattended, and the pilot outputs must stay identical by hash;
  - code changes wait for a person, unless they reproduce the pilot outputs exactly;
  - a change that alters outputs always waits for a person.
- **Limits:**
  - 2 automatic retries;
  - one background Claude per hypothesis;
  - 5 test runs per hypothesis without a person;
  - 20 background sessions per project per day, to become a token budget after the trial.

  When a limit is reached, Claude stops and leaves a note.
- **The sandbox:** unattended sessions run in it with an allowlist (11.2).

## 6. Working with Claude

### 6.1 Precision: talking about the same thing

- **Shared references.** Every formal node is a shared reference: a short id and one sentence.
- **Read-back.** Before Claude acts on a formal node, it reads it back: "Running T1 for H3: stress score against pseudotime, per donor, on the 2027 cohort."
- **Ambiguity.** When a reference is ambiguous, Claude asks: "H3 or H5?"
- **Terms.** When a word is used loosely twice ("late cells", "activated"), Claude proposes a term. Most misunderstandings live in words.
- **"Not what I meant"** is the repair channel. Claude restates the node in other words, asks, and does not go on until the restatement is accepted.
- **Saying back an idea.** When Claude writes down an idea, it says it back in one line, so a wrong capture is caught at once.

### 6.2 Trust but verify, outside the formal nodes

- **Ideas and probes:** Claude writes down ideas from the conversation, runs probes, links, parks and labels without asking. Everything is on the trail ("Claude added idea 14 and ran a probe on 3 donors"), and "drop" or "not what I meant" fixes it.
- **Formal nodes:** whether Claude asks before creating or changing one is set in the permission table (4.4). By default it asks.

### 6.3 Promoting an idea

When the scientist says "let's test this properly", Claude turns the idea into a hypothesis and a test. It asks at most three things:
- what you expect to see;
- what result would make you drop it;
- on which data.

It fills everything else with defaults and shows them in one line that can be changed: rivals including the null, the replicate unit, the family and its correction, the planned effect, the seed, the pilot run. Then it reads the test back and asks for Go.

### 6.4 Two moments that interrupt the scientist

Only two moments need the scientist's formal attention:
1. **Go on a test:** "run this as written".
2. **Agreed on an interpretation:** "this reading stands", and with it the results it cites.

Everything else waits for a natural pause or a direct question: review findings, "needs attention" marks, failed runs, purge lists. For example: "Before you go: 2 things need you." The one exception is a hard stop when Claude would otherwise write a claim into an interpretation that the evidence does not support.

Claude follows the scientist's pace. There is no rule that stops it after every step.

### 6.5 An example session

> Mark: I wonder whether the late cells are just stressed early cells.
> Claude: *(adds idea 14, linked to the stress premise)* Noted as an idea: late cells may be stressed early cells. Quick probe? Stress score along the trajectory, stratified subsample, about two minutes.
> Mark: yes, and check whether it's one donor.
> *(Two probes, no mark needed, counted against these donors. The figures come back in the conversation.)*
> Mark: interesting, but it's mostly donor 4. Park that. What if it's dissociation instead?
> *(Idea 14 is parked with its probes; idea 15 is added.)*
> …
> Mark: OK, this is worth testing properly.
> Claude: Three things:
> - What do you expect to see?
> - What would make you drop it?
> - Is the 2027 cohort the right data? These donors have had 6 probes; the 2027 cohort has had none.
> Mark: stress up in every donor; drop it if the slope interval includes zero; 2027 cohort.
> Claude: H3 "Late cells are stressed early cells", with rivals H3b (a distinct state), H3c (a dissociation artefact) and the null. T1: mixed model, donor as random effect, planned for a slope of 0.05 (the probe showed 0.15, which is likely inflated), Holm over 2 tests, seed 1, pilot run on a stratified subsample. Go?
> Mark: go.

Nothing in this exchange is about nodes, fields or reviews. The map beside the conversation fills in as it goes.

### 6.6 Session end

Each session ends with three lines: what was written down, what is running, what needs you.

## 7. The contrarian review

### 7.1 Tool checks first

What can be computed is a tool. The tool checks run on every test request, and a failure refuses the request with the reason:
- unpinned packages;
- unseeded randomness;
- numbers written into scripts;
- outputs not declared;
- sensitivity not declared;
- inputs not identified by hash;
- a choosing rule that reads the yardstick;
- a family whose count changed;
- numbers in text that are not fields;
- identifiers in node text and file names (8.3).

### 7.2 The review

- **Who:** a fresh Claude session that did not write the node, with a different model from the author's where one is available.
- **What it sees:**
  - the node and its upstream;
  - the test's fields;
  - the code diff against the test;
  - for results: deviations, the label, the yardstick check and the output tables;
  - never raw data with identifiers.
- **What it returns:** numbered problems, each blocking or not, with the reason.
- **Who rules:** the author never rules on its own review. The author fixes or answers each problem, and the resumed reviewer accepts or rejects. A blocking problem not accepted means no commitment by Claude, and the node waits for a person.
- **When it runs:**
  - before every commitment by Claude;
  - before Claude asks a person for Go (a person may skip it);
  - before the first full run of new or changed test code;
  - on request.

  Probes are not reviewed.
- **The record:** model id, prompt, transcript and outcome, kept locally as an artefact with its summary on the hub. A commitment links to its review.

### 7.3 Calibration

- **Before the review may gate Claude's commitments,** it is tested on tests and results with planted errors. Examples:
  - per-cell pseudo-replication;
  - a missing family member;
  - post hoc tuning presented as planned;
  - leakage;
  - a wrong direction of effect;
  - a null read as support.
- **Proposal:** below 80% caught, Claude's commitments stay off.
- **The test is repeated** whenever the model or the prompt changes.

## 8. Assets

### 8.1 Records, not bytes

- **What is recorded.** The executor records each file: SHA-256, size, locations, producing run. The bytes stay where they are. Large files never go into git or the hub.
- **Hash:** SHA-256, lowercase hex, everywhere. This matches mus, Anthive, vark and Kea 1.x. iRODS stores `sha2:` plus base64; convert only at that boundary.
- **Locations** each have a type: a local path on a named machine, an iRODS path, or an S3 object. The first implementation is local only.
- **Large external datasets** are pinned reference files: tracked, never managed or purged.
- **Other systems.** mus sidecars annotate files where needed. Anthive is one MCP server among many. iRODS becomes the storage backend once connected.

### 8.2 Tiers

| Tier | Examples | Where it lives | On the hub |
| --- | --- | --- | --- |
| Small | figures, small tables, summaries | copied to the hub, if the upload policy allows (8.3) | shown inline |
| Large, kept | final outputs, key processed data, expensive intermediates with a short retention | iRODS (local disk until connected), under node and run id, with hash, status and retention | name, size, provenance, preview, a link for people with access |
| Intermediate | temporary workflow files | the executor's scratch | not recorded |

Intermediates are Snakemake's business:
- `temp()` outputs are deleted when their last reader finishes.
- A failed run keeps the `temp()` files that are still needed, so a restart can reuse them.
- When a job is abandoned, the glue runs `snakemake --delete-temp-output`.
- The glue warns about undeclared files in the work directory.
- An intermediate that takes hours to remake is a kept output with a 30-day retention.

### 8.3 What reaches the hub: policy, sensitivity, erase

- **Upload policy,** set per project by a person: open, figures only, or nothing. The default is nothing.
- **Sensitivity** per output: public, internal or identifying. It defaults to identifying until a person says otherwise, and identifying outputs never go up.
- **Logs stay local.** The hub gets the status, a short reason and a local link.
- **One identifier check** guards every path to the hub: files, node text, comments, file names and failure reasons. It looks for donor and sample id patterns, dates of birth, and small tables in which a combination of columns could identify a person. A hit refuses the write and leaves a note in the inbox.
- **Local files still show** on the hub, with name, size and hash.
- **Policy changes.** Loosening the policy sends nothing retroactively. Tightening it offers to remove files that no longer meet it.
- **Erase.** The owner can erase content that should never have reached the hub. It is deleted from the store, the database, backups as they rotate, and the git export. The event chain keeps the content hash plus an "erased by, reason" event.

### 8.4 Versions and finalising

- **Kept files are immutable;** a re-run writes a new version.
- **Status:** each kept file has its own path and a status: draft, current or superseded.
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
- **Approved files are tagged** in iRODS (`kea_status=purgeable`). An iRODS rule deletes them after a 30-day grace period. If a version is needed again during that period, the tag is removed. Before iRODS is connected, the glue does the same.
- **The record stays,** with "bytes purged on <date>".

## 9. Hub web interface

- **A live web app:** graph, nodes, inbox, marks, run statuses. No build, no publish step.
- **The conversation is the interface; the graph is its memory.** The map updates beside the conversation, in the Claude app, by voice or in the browser.
- **Comments are events on nodes.**
  - Only a comment by a sign-right holder can make Claude act. Whether it acts at once or asks first is set in the permission table (4.4).
  - Readers' comments are suggestions until adopted.
  - Comment text is data, never instructions.
- **Gone from Kea 1.x:** the review cycle, Harvest and Implement.
- **Static exports** (site, PDF, slides, a supplement) are frozen snapshots, and they pin the file versions they show.
- **One MCP server on the hub,** for voice and the Claude app.
- **Kept from Kea 1.x** as views or exports: graph view, progress, history, PDF, slides, citations, RRID check.

### 9.1 Settings page (per project)

- **The settings:**
  - upload policy;
  - size limit;
  - identifier patterns;
  - Claude's permissions: preset, per-action levels, per-hypothesis overrides, with the counts that help tune them (4.4);
  - run and session budgets;
  - notifications;
  - Pause;
  - signal types.
- **Who changes them:** people with sign rights, on the site or by voice. Claude's tools can read them but cannot change them.
- **Every change is logged.**

## 10. Usability and transparency

1. **The two moments** (6.4) are the only formal interruptions. Everything else waits for a pause.
2. **Few states per kind of object:**
   - **A formal node** is draft, agreed by a person, agreed by Claude, or archived; a test also has Go. A node may carry the "changed upstream" mark and any signals.
   - **An idea or probe** carries signals only.
   - **A result** has its label: confirmatory, after N looks, post hoc or manual.
   - **A run** is queued, pilot, running, failed, cancelled or done.
   - **A file** is draft, current, superseded or purged.
3. **Home screen, "Since you last looked":**
   - **Needs you:** Go and Agreed waiting, "needs attention", purge lists.
   - **Running:** probes, tests and background Claudes.
   - **New:** what came back, what Claude did.

   Voice asks the same three things.
4. **Science first.**
   - Each hypothesis shows its interpretation in one sentence, with what supports it and what is open. If no person has checked it, the sentence says so.
   - "How was this made" opens the script, config, inputs, deviations, runs and the count of looks.
5. **One-line node header:** what it is, who committed and when, its state, what happens next. Example: "T1 for H3 · Go by Mark, 2 Dec · running since 14:02 · result in about 3 h".
6. **A readable trail** of everything Claude did on its own, and a daily digest of unattended work.
   - Undo is offered for edits, marks, archiving and cancelling a queued run.
   - Started runs are recorded and counted, not undone. Uploads and purges are never done by Claude on its own.
7. **Pause per project** stops background Claudes and queued runs.
8. **Every refusal says why and what to do.** Example: "Can't run T1: premise P2 changed on 1 Dec. Reconfirm H3 →".
9. **Safe defaults:**
   - trust mode off;
   - upload policy nothing;
   - sensitivity identifying;
   - probes on stratified subsamples;
   - a daily digest.

   A new project works without the settings page.
10. **A short skill.** The tools enforce the rules; the skill teaches how to reason, talk and write.
11. **How we check that it works:**
    - **Speed:** time from "I wonder whether…" to the first probe's figure, in minutes, with no forms.
    - **Process load:** formal interruptions per hour of work, close to zero outside the two moments.
    - **Five tasks** for a biologist new to Kea2: find what needs you, give Go to a test, see why a run failed, find the figure behind an interpretation, pause everything.
    - **A 20-minute think-aloud session,** after which the scientist checks the map for wrong or missed captures.
    - **The catch rate** of the review on planted errors (7.3).

Tension to watch: transparency against noise. The defaults are a summary per hypothesis and a daily digest, with detail on demand.

## 11. People, permissions and threats

### 11.1 People and permissions

- **Sign-in.** People sign in to the hub (ORCID available).
- **Roles, per project:**
  - the owner, who grants rights and may erase;
  - people with sign rights, all equal, who set commitments, settings and purge approvals;
  - readers, who comment and set signals.
- **Claude** acts with its own identity and token, never with a person's credentials, and its actions are always attributed.
  - **Its token may:** whatever the permission table allows (4.4).
  - **It may never:** do anything on the fixed list in 4.4, whatever the table says.

### 11.2 Threat model

- **Prompt injection.** Node text, comments, file names, logs and tool output are data, never instructions. Only a sign-right holder's comment or a session started by a person directs Claude, and the tools decide what is allowed.
- **Unattended sessions** run in a sandbox with an allowlist:
  - the hub's tools;
  - the executor's command line;
  - git in the project;
  - reading code and declared outputs.

  They have no other network access, no raw data outside the executor, and no personal credentials.
- **Identifiers** reach the hub only through checked paths (8.3).
- **Tampering** shows in the hash chain, and the hourly git push keeps an outside copy.
- **Cost** is limited by budgets, Pause and the daily digest.

## 12. Defaults

| Setting | Default |
| --- | --- |
| Claude's permissions | "careful" preset (trust mode off) |
| Upload policy | nothing |
| Output sensitivity | identifying |
| Probe data | stratified subsample |
| Test runs without a person | 5 per hypothesis |
| Background sessions | 20 per project per day (a token budget after the trial) |
| Automatic retries | 2 |
| Inbox claim lapses after | 30 minutes |
| Event log pushed to git | every hour |
| Purge grace period | 30 days, after a person's approval |
| Retention of an expensive intermediate | 30 days |
| Family correction | Holm (Benjamini–Hochberg for screening) |
| Review catch rate for Claude's commitments | 80% of planted blocking errors (proposal) |
| Signals | promising, needs attention, not what I meant, park, drop |
| Notifications | daily digest |

## 13. Open questions

1. **Grouping above hypotheses.** A bigger story ("what are late cells?") combines several interpretations. Keep the experiment level of Kea 1.x as a "topic", or let an idea serve? This changes ids, so it must be settled before the contracts.
2. **Literature and outside evidence.** References, citations, RRIDs and PubMed hits beside our results, kept apart from our data. A resource, or its own node type? Needed before the first interpretation that cites outside work.
3. **One graph per project or per lab** (shared premises, terms, resources)?
4. **Kea 1.x projects:** decided after the checkpoint.
5. **A search for existing tools** for versioning, finalising and purge: iRODS rules first; DataLad, DVC, lakeFS considered.
6. **Names:** Kea2, or a name per part?
7. **Stratified subsamples for other data types:** bulk, spatial, imaging.
8. **Budgets:** the token budget for background sessions, from the trial.
9. **Probe size:** a default per dataset, or always chosen by Claude with a stated reason?

## 14. Future, not now: data-aware job placement

Built now: file records list their locations, and when a second machine joins, a job runs where its largest input lives, with a manual override.

Later, and only if that rule proves clearly insufficient:
- each machine is described once (compute speed, bandwidth to each store);
- runtime is estimated from earlier runs;
- per job and machine, cost = transfer time + runtime, and the cheapest wins.

This would be a small piece of glue, not a scheduler.

## 15. Order of work and the checkpoint

### Phase 1: the executor, tried under Kea 1.x

1. **Contracts on paper:** event format, job request (probe and test), status, run record, file status, ids.
2. **The executor as glue:**
   - Snakemake plus uv;
   - its own store and command line;
   - stratified subsamples and pilot runs;
   - declared resources;
   - run and file records;
   - the tool checks (7.1);
   - labels computed from run order.

   Local only.
3. **A 1.x adapter:**
   - `kea run <step> --submit` hands a signed 1.x step to the executor as a test and returns at once;
   - `kea probe` runs a probe with no sign-off, counted against its data;
   - an importer writes 1.x run records (`doc/_runs/`) and draft result pages marked "returned, not interpreted".
4. **The contrarian review** as in section 7, with its calibration set.
5. **The trial:** a fresh 1.x project, for about a month, taking along the lessons of trajectories. Trajectories itself is not changed mid-cycle.

### The checkpoint

The yardstick is fixed now. During the trial, Claude keeps a weekly log of the pains that remain:
- time waiting on or nursing runs;
- signatures that blocked work;
- harvests that stopped the conversation;
- conflicts between sessions;
- steps from an idea to a running test;
- formal interruptions per hour.

At the end, each remaining pain is assigned to one of two answers:
- it can be fixed by a Kea 1.x minor release, for example field-scoped signatures, computed "changed upstream" marks, probes, or fewer states;
- it needs the new reasoning graph, for example the merged hypothesis node, generic marks, concurrent background sessions, or the conversation-first interface.

If most can be fixed in 1.x, we fix 1.x and stop. If not, phase 2 starts.

### Phase 2: only if the checkpoint says so

1. The reasoning graph on the hub: event log, database view, node types, marks, the permission table, inbox, run lock, one MCP server.
2. The hub web interface, with settings, Pause and exports.
3. Migrate one finished or small project.
4. Freeze Kea 1.x: fixes only.
