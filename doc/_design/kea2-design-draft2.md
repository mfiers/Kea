# Kea2 design

Mark Fiers, with Claude. Draft 2 of 2 December 2026, for review.

Sources: the report "Kea2: splitting Kea into three tools" (1 December), the voice notes "Kea2: staying on the science" (1 December), the discussion of 1–2 December, and the contrarian review of draft 1 (`kea2-review-fable-2026-12-02.md`, against `kea2-design-draft1.md`). This folder starts with `_`, so Kea does not read it as pages.

## What changed since draft 1

- **Build order:** executor first, tried for about a month under Kea 1.x on a fresh project; then a checkpoint decides whether the rest is built (14).
- **Claude's signature on a result:** it no longer makes files final or allows a purge, and the question's answer says "no person has checked this result" (4.3).
- **Purge:** a person approves every purge list. Only a person's signature supersedes file versions (7.5).
- **Run lock:** while a run is in flight, the signed fields of its plan and hypothesis are locked. This replaces "result flagged because the plan changed mid-run" (4.6).
- **Field-scoped signatures:** a signature covers named fields only, so a typo fix does not un-sign (4.3).
- **"Changed upstream":** computed from the graph, at any distance, without a language model. Claude's flags only explain (4.5).
- **Post hoc:** labelled mechanically from run order, and every run on a dataset is counted (5.4).
- **Unattended fixes:** they may change only resources. Code changes wait for a person, or must reproduce fixture outputs exactly (5.7).
- **Small fixture first, declared resources** (5.5).
- **The contrarian review is specified:**
  - deterministic checks moved into tools;
  - the author never rules on its own review;
  - calibrated on planted errors;
  - every review recorded (6).
- **The event log is the truth.** It is hash-chained and pushed to git hourly; the database is a rebuildable view (4.1).
- **Privacy:**
  - logs stay local;
  - node text and file names are scanned;
  - sensitivity defaults to identifying;
  - a real erase exists (7.3).
- **Comments:** only sign-right holders' comments trigger action (8).
- **Numbers on a result come from files** (4.8). The null is supported only by an equivalence test (4.7). The family is defined by its inputs (4.7).
- **Unattended sessions:**
  - a token budget, a sandbox and an allowlist;
  - one clock;
  - undo only where an action can be undone;
  - abandoned work stays visible (5.7, 9, 10).
- **Threat model** added (10.2).

## 1. Why

Kea 1.x is opaque and cumbersome. It is hard to see what is happening, runs take hours or days, and the execution machinery keeps pulling the conversation away from the reasoning. Several things produced "signing hell":
- six signature states;
- process words (harvest, implement, recheck);
- hidden mechanics (exit codes, cycle events, builds);
- rules written as prose for Claude.

On trajectories a holding rule kept a signed step from running (Q8 and S7, fixed in 1.42.1). A run was killed for lack of memory while Claude waited on it (S21).

Kea2 keeps the science in the centre. Mark and Claude reason over a graph of questions, hypotheses and evidence. Execution hooks into it, runs in the background and comes back as results. Scripts, inputs and outputs are a detour taken only when chosen.

## 2. Principles

1. The reasoning is the centre; execution distracts as little as possible.
2. Two graphs that meet at two points: a plan goes down, a result comes up.
3. A signature means "someone with sign rights looked at these fields". What a signature does is listed in one place (4.3). A person's signature and Claude's differ there, and nowhere else.
4. Rules live in tools, not in prose. What Claude must not do, its tools do not offer. Every check that can be computed is computed; a language model judges only what cannot.
5. Only bytes are deleted in normal work; nodes and records are archived. The one exception is erasing content that should never have reached the hub (7.3).
6. Prefer existing software (Snakemake, uv, iRODS) over own code; add a tool only when its benefit clearly outweighs its complexity.
7. Everything Claude does on its own is visible and attributed. It can be undone where undoing is possible. What cannot be undone is never done unattended, apart from runs within a budget.
8. Few concepts, in a biologist's words.

## 3. The parts

- **Reasoning graph (a).** Questions, premises, hypotheses, plans, caveats, results, conclusions, decisions, with terms and resources as support. People with sign rights and Claude build and discuss it on the hub.
- **Executor (b).** Jobs, runs and artefacts (files, tables, figures), with scripts, configs, environments and inputs. Runs on the analysis machine. Knows nothing about hypotheses.
- **Hub web interface (c).** The live view of both graphs, comments, the inbox, settings, the voice and app link (MCP), and static exports.
- **Between them:** the event log (4.1) and a small, versioned contract (5.1), so that each part can be upgraded on its own.

Shared jobs that belong to no single part:
- the contrarian review (6);
- the agent loop (inbox and background Claude, 5.7);
- people, permissions and threats (10);
- identity: every node has one stable id and number across all parts and exports.

## 4. Reasoning graph

### 4.1 Storage: the event log is the truth

- Every change is an event in an append-only log. Changes include:
  - a node written;
  - a hypothesis accepted or rejected;
  - a plan signed;
  - a job requested;
  - a run finished;
  - a comment;
  - a setting changed;
  - a conflict resolved.
- The hub gives each event the next sequence number and the hash of the event before it. The sequence is the one clock: "signed before the run" means "earlier in the log". Timestamps from other machines are shown but prove nothing.
- An event holds the hash of its content. The content itself is stored separately under that hash, so content can be erased (7.3) without breaking the chain.
- The log is pushed every hour to a private git repository, with the same readers as the project.
- The hub's database is a view built from the log. Rebuilding it from scratch is a tested command, run in the test suite and once a month on the live hub. The database is also backed up every night.
- Every night the graph is exported to Markdown, one file per node, into the same repository. It is a readable record that survives without Kea, but it is not a way back in: edits in those files are not read.
- Claude reads and writes through the hub's tools (MCP or API), never by editing files.
- When the hub is down, reasoning, signing and new job requests stop. The executor finishes the jobs it already has, and its records wait.

### 4.2 Node types

Question, premise, hypothesis, plan, caveat, result, conclusion, decision, with term and resource as support. Step, figure and artefact move to the executor. The plan replaces the old step on the reasoning side.

- **Question.** The entry point. Claude proposes several competing hypotheses under it, including a null hypothesis, each with its prediction and yardstick. A person picks, edits or adds. Accepting or rejecting a hypothesis is an event with its place in the log, shown on the question, so it is visible which hypotheses were dropped and when, relative to the runs.
- **Plan.** Hangs off an accepted hypothesis and states:
  - what will be done;
  - the inputs;
  - the yardstick, as a rule on named output numbers ("odds ratio above 1.5 with its 95% interval above 1");
  - for a null hypothesis, the smallest effect of interest (4.7);
  - the scientific parameters with their ranges and choosing rules (5.4);
  - the statistical test and the family's correction (4.7);
  - the small fixture (5.5).

  It copies the hypothesis's prediction and yardstick into its own fields, so its signature covers the exact wording that will be judged.
- **Result.** Lands on a plan and its hypothesis. Its kind is one of confirmatory, post hoc, exploratory or manual (5.2, 5.4). Whether it supports or opposes the hypothesis is an interpretation, written by a person or Claude after the result arrives.
- **Conclusion.** Rolls up to the question.
- **Exploratory work** without a hypothesis hangs off the question, has a plan like any other, and is labelled exploratory everywhere.
- **Abandoned work stays visible.** A rejected hypothesis, a dropped plan or a cancelled run is archived, and stays visible on its question with its runs counted.

### 4.3 Signatures

**What a signature covers.** Each node type has named signed fields. Only a change to one of them counts as a change of the signed node. A change to the wording around them does not.

| Node | Signed fields | A signature says |
| --- | --- | --- |
| Premise | statement | accepted as an assumption |
| Hypothesis | prediction, yardstick | worth testing |
| Plan | prediction, yardstick, smallest effect of interest, test and correction, parameters with ranges and rules, inputs, output sensitivity, fixture | run it as written |
| Result | its numbers (filled from files, 4.8), figure, plan version, kind | the numbers are right |
| Conclusion | statement, the results it rests on | the interpretation stands |
| Caveat, decision | statement | accepted |

**What a signature records:**
- who signed;
- the event number;
- the exact version of the signed fields;
- the version of every node upstream of it (4.5).

All people with sign rights in a project are equal. One signature is enough, and every signature is kept.

**What a signature does.** This is the only list.

| Effect | Person's signature | Claude's signature (trust mode) |
| --- | --- | --- |
| The executor may run the plan | yes | yes |
| Proves the signed fields were fixed before results, by log order | yes | yes |
| Marks a result's files current and supersedes older versions (7.4) | yes | no |
| Counts towards a purge (7.5) | only through a person's approval of the purge list | no |
| How the question's one-line answer shows it | as checked | with "no person has checked this result" |
| How it looks on screen, in exports and by voice | person's name | "signed by Claude after review", visibly different |

A person may sign a node that Claude signed; the person's signature then counts. Signing a result or a conclusion is done one node at a time, with its numbers on screen. Several plans under one question may be signed in one go, each shown in full.

### 4.4 Trust mode

- A person switches trust mode on for a project or a question, on the settings page or by voice. Claude's tools can read the setting but cannot change it.
- In trust mode Claude may:
  - build the graph as far as it judges reasonable (hypotheses, caveats, plans);
  - reconfirm nodes marked "changed upstream" (4.5);
  - sign any node, results and conclusions included, with the reduced effects in 4.3.
- Every automatic signature needs a passed contrarian review (6). The signature links to it.
- When the review leaves a blocking problem, Claude does not sign. It adds a note naming the problems, and the node waits for a person.
- A node marked "changed upstream" cannot be signed automatically until it is reconfirmed. Reconfirming is recorded as Claude's call, with its reason.

### 4.5 Changed upstream, local harvest and flags

- **Upstream** follows the typed relations: premise → hypothesis → plan → result → conclusion, plus "relies on" from any node.
- **The mark is computed, not judged.** Every signature stores the versions of everything upstream of the signed node. When a signed field anywhere upstream changes, the hub marks the node "something it relies on changed since it was signed". This works at any distance, with no language model involved. The mark goes when the node is reconfirmed, or signed again, by a person (or by Claude in trust mode).
- **What the mark blocks:** automatic signing of that node, and new job requests for a plan carrying it. A job already in flight keeps running (4.6).
- **Local harvest explains.** After a change, Claude follows the relations out from the changed node, loads only that neighbourhood, and writes a flag note on affected nodes: what changed and why it may matter here. A flag explains a mark; it never decides whether the mark exists.
- **Reviews on request.** A review of one node, a neighbourhood or the whole graph can be asked for at any time. A full-graph consistency check runs occasionally; it is never a gate.

### 4.6 The run lock, several writers and conflicts

**The run lock.** From the moment a job is requested until its result arrives (or the run is cancelled):
- the signed fields of its plan and of that plan's hypothesis are locked;
- everything else stays free: wording around those fields, other nodes, premises. Premises are shared between questions, so locking one would freeze other questions. A premise that changes during a run puts the "changed upstream" mark on the result.

To change a locked field, cancel the run. The cancelled run stays visible and counted. After a result has arrived, the prediction is never edited: a changed prediction is a new hypothesis that replaces the old one.

**Several writers.** There is no project lease. Several sessions write to one graph at once: people, interactive Claudes and background Claudes.

- Every write states the version it read. A write against an older version is refused, and the writer gets the current version and the difference back.
- **Different parts changed** (text against a link, two different paragraphs): the writer reapplies its change on the current version.
- **The same text changed:**
  - a person changed it first: the person's text stays, and Claude's change becomes a suggestion on the node;
  - another Claude changed it first: the second Claude reads the new text and thinks again; if it still disagrees, it leaves a suggestion with a note; after two refused attempts it stops and leaves a note;
  - two people: the second sees both versions side by side and merges by hand.
- **Signatures** name the exact version of the signed fields. A signature on a version that is no longer current is refused.
- **Inbox items** are claimed. The first claim wins, others skip the item, and a claim not renewed within 30 minutes lapses.
- **Archived nodes** refuse edits.
- **Background Claudes:** at most one per question.
- **Logging:** every conflict and its resolution is an event.

### 4.7 Statistics

- **The family.** All confirmatory tests of one question on the same inputs, identified by their content hashes. The family is fixed when the first plan under the question is signed.
- **Earlier looks.** The question shows every earlier executor run on those inputs anywhere in the project. A new question that tests the same outcome on the same inputs as an earlier test is flagged by a tool check, so a failed test cannot reopen as a family of one.
- **Before results exist,** each plan states its test, its threshold and the family's correction. The default is Holm; Benjamini–Hochberg is used for many screening tests, such as gene lists.
- **A plan added to a family later** raises the count. Signed results in the family get the "changed upstream" mark and are checked against the new threshold.
- **Support for a null hypothesis** comes only from an equivalence test, or from an interval lying inside bounds stated in the plan (its smallest effect of interest). Non-significance alone is reported as "not shown", never as support.
- **No confirmatory p-value claim** for exploratory and post hoc results. They show effect sizes and their label.
- **Effect sizes first.** Effect sizes with intervals and the n of the replicate unit come first; a p-value never stands alone.

### 4.8 Every number comes from a file

- The numbers on a result are fields filled from artefact tables (file hash, table, row, column), not typed.
- Text on a result or a conclusion cites numbers through those fields. A tool check marks any number in the text that is not one of them.
- Figure captions are written by the figure script from the saved table, as in Kea 1.x.
- The writing rules of Kea 1.x carry over as the skill and as tool checks where they can be computed: written for a biologist, scientific language, a minimal graph.

## 5. Executor

### 5.1 The contract

The executor and the hub exchange these messages and nothing else. The analysis machine always makes the connection: the hub never reaches into it.

**Down (the executor fetches them from the hub):**
- **Job request:** plan id and the version of its signed fields, workflow, config, fixture, declared resources. The hub issues a job request only when all of these hold:
  - the plan is signed;
  - it carries no "changed upstream" mark;
  - the question's run budget allows it.

  The hub signs the request with its key, and the executor checks that signature. The executor knows nothing of trust mode or budgets; the hub enforces them by what it issues.
- **Cancel, Pause, Resume.**
- **File status:** current, superseded, pinned, purge approved.

**Up (the executor pushes them to the hub):**
- **Status:** queued, fixture running, fixture failed, running (with progress where Snakemake reports it), with timings.
- **Run record:**
  - run id, plan id and version;
  - status (finished, failed, cancelled);
  - artefacts: SHA-256, size, locations, tier, sensitivity;
  - deviations;
  - a link to the log, which stays local;
  - timings, peak memory, host;
  - small files allowed by the upload policy.
- **Purge dry run:** the list of what would go (7.5).

The executor has its own store of jobs, runs and artefacts and its own command line. It can be stopped, restarted and queried ("what is running, what failed") without the hub.

### 5.2 Ingest

A small deterministic step on the hub, with no language model, turns each run record into a result node, "returned, not yet interpreted". The result node:
- is attached to its plan and hypothesis;
- has its number fields filled from the output tables (4.8);
- shows small figures and tables inline where policy allows;
- shows the deviation count and the count of looks at its inputs;
- has a kind: confirmatory or post hoc by the rule in 5.4, or exploratory;
- has a yardstick check computed from the plan's rule: met, not met, or undecided (interval crosses the bound).

Other rules:
- A failed run gives the plan the run status "failed", with a short reason ("out of memory at 64 GB").
- Ingest is idempotent by run id.
- Results from outside the executor (a wet-lab measurement, a collaborator's table, an older analysis) enter as hand-written records with "source: manual". They carry the kind "manual", always visible, and they are not confirmatory unless a person marks them so with a reason.

### 5.3 What a job is

Steps are rules in a Snakemake workflow. A job has six parts, and a change to each part is shown and treated differently.

| Part | What it is | In Snakemake | A change shows as | Care |
| --- | --- | --- | --- | --- |
| Parameters | named, typed scientific values (QC cutoff, number of neighbours, test) | `config.yaml`, under `parameters:` | `min_genes: 200 → 150` | set by the plan (5.4) |
| Resources | memory, threads, runtime, chunk size | `config.yaml`, under `resources:`; rule `resources:` | `mem_mb: 64000 → 128000` | low, if fixture outputs stay identical (5.7) |
| Inputs | data and database files, by content hash | rule `input:` | another file version | high: other data, signed field |
| Outputs | declared files with tier and sensitivity | rule `output:`, `temp()` | an output added or dropped | low; sensitivity is a signed field |
| Environment | packages and versions | `uv.lock`, or `conda:` / `container:` | `scanpy 1.10 → 1.11` | medium: logged, read at review |
| Code | the committed script | `script:` at a git commit | a diff | highest (6, 5.7) |

- Scripts take every choice from the config; no cutoffs are written into code. A tool check lists numbers written into scripts.
- Analyses are parameterised as far as possible. Tuning a named parameter is tractable; a code edit can mean anything.
- **Who checks the code.** Code is usually written after the plan is signed. Before the first full run it passes the tool checks (6.1) and the contrarian review (6.2). A person may read and sign the code of a job. The result header always says whether a person read the code.

### 5.4 Parameters, deviations and post hoc

- **Declaring parameters.** The plan declares each scientific parameter: its config key, its allowed range, and how its value is chosen ("QC cutoff 150–300 genes, by the knee of the distribution"). A choosing rule that needs computing is a step of the workflow, and its inputs may not include the yardstick's output.
- **Deviations.** Every change to a job after its first run is logged as a deviation, automatically: what changed and why.
- **Inside the range:** a logged deviation; the signature stays. **Outside the range:** the plan's signed fields change, the plan needs a new signature, and the hub issues no job request until then.
- **Post hoc, mechanically.** For each hypothesis and set of inputs, the first run that produced the yardstick's output is the confirmatory one. Every later run of that hypothesis on the same inputs is post hoc: other parameter values, a new plan version, code changes. Nobody chooses the label; it follows from the order of the log. A post hoc result is shown beside the confirmatory one and never replaces it as the answer. Failed runs and fixture runs produce no yardstick output, so they do not use up the confirmatory run.
- **Every value tried is shown** on the result ("tried 150, 200, 250").
- **Every look is counted.** The executor records every run on a set of inputs, with or without a plan, and the question shows the count. Exploratory looks should also go through the executor so that they are counted.
- **The limit, stated:** a look at the data in an interactive shell, outside the executor, cannot be detected. Unattended sessions cannot do it (10.2). For interactive sessions, the count of executor runs is the record.

### 5.5 Small fixture first, declared resources

- Every plan names a small fixture: a subsample declared in the plan (for example 2 donors and 2,000 cells), or a synthetic dataset.
- Every job runs on the fixture first. Its outputs are checked (the workflow completes, outputs are declared and well formed) and then deleted. Only the status, runtime and peak memory are kept, so the fixture reveals nothing about the yardstick.
- A full run declares its memory and time, estimated from the fixture and earlier runs. The executor refuses to start a job the machine cannot hold, and stops a job that exceeds its limit with a clear failure ("out of memory at 64 GB, 3 h 12 min in"). It never hangs.

### 5.6 Reproducibility

A job is refused unless all of these hold:

1. **Code:** the script is committed and the run records the commit; a dirty tree is refused.
2. **Environment:** `uv.lock` for Python, run with `uv run --frozen`, with the lock hash recorded; this is the preferred route. A pinned micromamba environment or container is used only for what uv cannot install (R, compiled tools). An unpinned package is refused when the job is requested.
3. **Inputs:** identified by the SHA-256 of their content, not by path.
4. **Config:** the fully resolved config, defaults filled in, is stored with the run.
5. **Randomness:** every seed is a parameter. Unseeded randomness found by the tool check refuses the job.
6. **Machine:** host, CPU or GPU, and executor version are recorded. For now everything runs on one machine; the hub is remote.

Re-run reproduces a run from its record and compares outputs by hash, or within a stated tolerance for numbers that legitimately vary (for example on GPU). It can be asked for at any time, and its outcome is shown on the purge list (7.5).

### 5.7 The inbox and background Claude

- **The inbox always exists.** It holds:
  - returned results not yet interpreted;
  - failed runs;
  - nodes marked "changed upstream";
  - Claude's notes where it declined to sign;
  - purge lists awaiting approval.

  The next session on the project starts there.
- **Background Claude.** For questions in trust mode, a watcher starts a background Claude on each event (run finished, run failed, comment by a sign-right holder), with only the local context. It interprets, asks for the contrarian review, and then signs or leaves a note.
- **Fixes after a failure:**
  - **Resources only**, unattended: memory, threads, runtime, chunk size. Before resubmitting, the fixture is rerun and its outputs must be identical by hash to those before the change.
  - **Code changes** wait for a person, unless they reproduce the fixture outputs exactly (a refactor).
  - **A change that alters outputs** always waits for a person.
- **New runs.** A background Claude may start new runs only in trust mode, only for a plan that passed a contrarian review, and only within the budget.
- **Limits:**
  - at most 2 automatic retries of a failed run, then a note;
  - one background Claude per question;
  - a run budget per question (default 5 runs started without a person);
  - a session budget per project per day (default 20 background sessions; to be replaced by a token budget once the trial shows the costs).

  When a budget runs out, Claude stops and leaves a note.
- **The sandbox (10.2).** Unattended sessions run inside it with an allowlist of commands.
- **Notifications** are optional per project. The default is a daily digest.

## 6. The contrarian review

The review carries much of the design. It is therefore specified, and it is tested before it may gate anything.

### 6.1 Tool checks first

What can be computed is a tool, not a review question. The tool checks are run on every job request; a failure refuses the job with the reason:
- unpinned packages;
- unseeded randomness;
- numbers written into scripts;
- outputs written but not declared;
- sensitivity not declared;
- inputs not identified by hash;
- a choosing rule that reads the yardstick's output;
- a family whose count changed;
- numbers in text that are not number fields;
- identifiers in node text and file names (7.3).

### 6.2 The review

- **Who.** A fresh Claude session that did not write the node, with a different model from the author's where one is available.
- **What it sees:**
  - the node and its upstream nodes;
  - the plan's signed fields;
  - for a job: the code diff against the plan and the config;
  - for a result: the deviations, the count of looks, the yardstick check, and the output tables;
  - never raw data with identifiers.

  Seeing the output tables lets it catch errors such as testing per cell instead of per donor.
- **What it returns:** numbered problems, each marked blocking or not, with the reason.
- **Who rules.** The author never rules on its own review. The author may fix a problem or answer it. The reviewing session, resumed, accepts or rejects each fix or answer. A blocking problem not accepted means no automatic signature: the node waits for a person, with the review attached.
- **When it runs:**
  - before every automatic signature;
  - before Claude asks a person to sign a plan (a person may skip it);
  - before the first full run of new or changed code;
  - on request.
- **The record.** Each review is kept as an artefact: model id, prompt, transcript and outcome. It is stored locally, with its summary on the hub. A signature links to it.

### 6.3 Calibration

- Before the review may gate an automatic signature, it is tested on a set of plans and results with planted errors. Examples:
  - per-cell pseudo-replication;
  - a missing family member;
  - post hoc tuning presented as planned;
  - leakage between training and test data;
  - a wrong direction of effect;
  - a null read as support.
- The catch rate for blocking errors is reported. Proposal: below 80%, automatic signing stays off.
- The test is repeated whenever the model or the review prompt changes.

## 7. Assets

### 7.1 Records, not bytes

- The executor records each artefact: SHA-256, size, locations, producing run. The bytes stay where they are. Large files never go into git or the hub.
- **Hash:** SHA-256, lowercase hex, everywhere. This matches mus, Anthive, vark and Kea 1.x. iRODS stores its own checksum as `sha2:` plus base64; convert only at that boundary (mus already does).
- **Locations:** each artefact lists its locations, each with a type: a local path on a named machine, an iRODS path, or an S3 object. The first implementation is local only.
- **Large external datasets** (a local single-cell database, data on S3) are pinned reference artefacts: tracked and located, never managed or purged.
- **mus** has a background role: `.mus` sidecars annotate files where needed. **Anthive** is one MCP server among many, not the backbone. **iRODS** becomes the storage backend once connected.

### 7.2 Tiers

| Tier | Examples | Where it lives | On the hub |
| --- | --- | --- | --- |
| Small | figures, small tables, summaries | copied to the hub, if the upload policy allows (7.3) | shown inline on the result |
| Large, kept | final outputs, key processed data, expensive intermediates with a short retention | iRODS (local disk until iRODS is connected), under plan and run id, with hash, plan version, status and retention | name, size, provenance, preview, a link that works for people with access |
| Intermediate | temporary workflow files | the executor's scratch | not recorded |

Tier and sensitivity are declared in the job's outputs, so nobody sorts files afterwards.

Intermediates are Snakemake's business:
- A `temp()` output is deleted as soon as every job reading it has finished, during the run.
- A failed run keeps the `temp()` files whose readers have not run, so a restart can reuse them.
- When a job is abandoned, the glue runs `snakemake --delete-temp-output`.
- The glue warns about files in the work directory that are neither declared nor marked `temp()`, since nothing would ever delete them.
- An intermediate that takes hours to remake is declared as a kept output with a short retention (default 30 days) instead of `temp()`.

### 7.3 What reaches the hub: policy, sensitivity, erase

- **Upload policy.** A person sets it per project on the settings page:
  - **open:** small outputs go up;
  - **figures only;**
  - **nothing:** only names, sizes and provenance (trajectories today).

  The default is nothing.
- **Sensitivity.** Each output has one: public, internal or identifying. It defaults to identifying until a person sets it otherwise. Identifying outputs never go to the hub, whatever the policy. Policy and sensitivity decide first; the size limit applies only to what may go up at all.
- **Logs stay local.** The hub gets the status, a short failure reason and a link that works on the analysis machine.
- **One identifier check** guards every path to the hub:
  - files before upload;
  - node text and comments on write;
  - file names, and the failure reasons in run records.

  It looks for the project's donor and sample id patterns, dates of birth, and small tables in which a combination of columns could identify a person. A hit refuses the write or the upload and leaves a note in the inbox. What reaches the voice and app link is only what the hub holds, so it has passed the same check.
- **Local files still show.** What stays local is listed on the hub by name, size and hash, marked "kept on the server by policy".
- **Policy changes.** Loosening the policy sends nothing retroactively. Tightening it lists the files already on the hub that no longer meet it and offers to remove them.
- **Erase.** A person with owner rights can erase content that should never have reached the hub: a node version, a comment, a file.
  - The content is deleted from the store, the database, the backups as they rotate, and the git export.
  - The event keeps its content hash and gains an "erased by <name>, reason" event, so the chain stays intact.
  - Erase is the only true deletion of hub content, and it is logged.

### 7.4 Versions and finalising

- Kept files are immutable: a re-run writes a new version, never overwrites.
- Each kept file has its own path (plan and run id) and a status: draft, current or superseded.
- A result points to one exact file version.
- **Final is set through the science.** A person's signature on a result marks its files current, and earlier versions of the same output become superseded. Claude's signature does neither: the files stay draft until a person signs. There is no marking by hand.
- An explicit pin keeps files that matter without a result, such as reference datasets. Static exports and slides pin the file versions they show.

### 7.5 Purge

- **When a file version may go.** All of these must hold:
  - it is superseded;
  - no signed result points to it;
  - no pin or export holds it;
  - its retention has ended.
- **Every cycle starts with a dry run.** The executor sends the list of what would go, with the space per experiment. For each file the list shows whether its record passed a re-run check, and when.
- **A person approves each purge list,** in whole or in part, in the inbox ("142 GB from 3 experiments; approve"). Nothing is deleted without that approval.
- **Approved files are tagged** in iRODS (`kea_status=purgeable`, `kea_purgeable_since=<date>`). An iRODS rule deletes them once the grace period (default 30 days) has passed; the rule knows nothing about signatures. If a version is needed again during the grace period, Kea2 removes the tag.
- **Before iRODS is connected,** the glue deletes from the approved list, with the same grace period.
- **The record stays.** The artefact record keeps "bytes purged on <date>". A result pointing to it still shows what existed, and re-run can regenerate it where the re-run check passed.

## 8. Hub web interface

- **A live web app for the work:** graph, nodes, inbox, marks and flags, signatures, run statuses. No build step, no publish step, nothing out of date.
- **Comments are events on nodes.** They land on the node and in the inbox.
  - Only a comment by a person with sign rights can make Claude act. Outside trust mode, Claude acts in the next session. In trust mode it may act at once, with a contrarian review where the comment changes a plan.
  - A comment by a reader is a suggestion. It waits until a person with sign rights adopts it.
  - Comment text is data for Claude, never instructions (10.2).
- **The review cycle is gone,** with its Harvest and Implement buttons. The inbox, local harvests and signatures do its work.
- **Static exports for outsiders:** frozen, versioned snapshots (site, PDF, slides, a paper's supplement). They are made on demand, never edited, and marked "snapshot of <date>". They pin the file versions they show.
- **One MCP server on the hub** for voice and the Claude app, with the reasoning tools and read access to run statuses.
- **Kept from Kea 1.x** as views or exports: graph view, progress, history, PDF, slides, citations, RRID check. **Dropped:** cycle pages, the build step, publishing.

### 8.1 Settings page (per project)

- **The settings:**
  - upload policy;
  - size limit;
  - identifier patterns;
  - trust mode (for the project and per question);
  - run budget;
  - session budget;
  - notifications;
  - Pause.
- **Who changes them:** anyone with sign rights, on the site or by voice. Claude's tools can read them but cannot change them.
- **Every change is logged:** who, when, from what to what.

## 9. Usability and transparency

1. **Few states per kind of object.** No word on screen needs the manual.
   - **A node** is draft, signed by a person, signed by Claude, or archived. On top it may carry two marks: "changed upstream" (computed) and a flag note (Claude's explanation). A hypothesis is additionally proposed, accepted or rejected.
   - **A result** also has its kind: confirmatory, post hoc, exploratory or manual.
   - **A run** is queued, fixture, running, failed, cancelled or done.
   - **A file** is draft, current, superseded or purged.
2. **One home screen, "Since you last looked":**
   - **Needs you:** to sign, to reconfirm, Claude's notes declining to sign, purge lists.
   - **Running:** jobs and background Claudes, with durations.
   - **New:** what came back, what Claude did.

   Voice asks the same three things.
3. **Science first, machinery on request.**
   - Each question shows its current answer in one sentence, what supports it and what is open. If no person has checked the result behind the answer, the sentence says so.
   - A result shows its figure and numbers. Under policy "nothing", it shows the numbers from its fields and the figure's caption, with the figure available on the analysis machine.
   - "How was this made" opens the script, config, inputs, deviations, runs and the count of looks.
4. **Every node answers four things in one line:** what it is, who signed it and when, its state, and what happens next. Example: "Plan for H3 · signed by Claude after review, 1 Dec · running since 14:02 · result expected in about 3 h".
5. **A readable trail of everything Claude did on its own,** per question. Example: "Claude raised memory for S21 from 64 to 128 GB; fixture outputs identical".
   - A daily digest covers unattended work.
   - Undo is offered for what can be undone: edits, signatures, reconfirmations, archiving, cancelling a queued run.
   - Started runs cannot be undone; they are recorded and counted. Uploads and purges are never done by Claude on its own.
6. **A Pause switch per project** stops all background Claudes and every queued run that has not started.
7. **Every refusal says why and what to do.** Example: "Can't run the plan for H3: premise P2 changed on 1 Dec. Reconfirm H3 →".
8. **Signing is reading.** The sign view shows the signed fields and the changes since the last signature. Results and conclusions are signed one at a time, with their numbers.
9. **Safe defaults:**
   - trust mode off;
   - upload policy nothing;
   - sensitivity identifying;
   - run budget 5;
   - notifications as a daily digest.

   A new project works without the settings page.
10. **A short skill.** The tools enforce the rules, so the skill only teaches how to reason and write.
11. **Tested on people and on errors:**
    - **Five tasks** for a biologist who has never seen Kea2: find what needs you, sign a plan, see why a run failed, find the figure behind a conclusion, pause everything.
    - **Time** from question to signed plan, compared with Kea 1.x.
    - **The catch rate** of the review on planted errors (6.3), and the number of errors found by people after a Claude signature.

Tension to watch: transparency against noise. The defaults are per-question summaries and a daily digest, with detail on demand.

## 10. People, permissions and threats

### 10.1 People and permissions

- People sign in to the hub (ORCID is available on the current hub).
- **Roles, per project:**
  - the owner, who grants rights and may erase;
  - people with sign rights, all equal;
  - readers, who may comment.
- **Claude** acts through the hub's tools with its own identity and token, never with a person's credentials. Its actions are always attributed to Claude, with the session, and in trust mode with the review it relied on.
- **What Claude's token can do:**
  - sign, only where trust mode is on;
  - and nothing else beyond its work in the graph.
- **What it cannot do:** change settings, sign as a person, approve a purge list, erase, or grant rights.

### 10.2 Threat model

- **Prompt injection.** Node text, comments, file names, logs and tool output are data, never instructions. Only a sign-right holder's comment or a session started by a person can direct Claude. Even then, the tools decide what is allowed.
- **Unattended sessions** run in a sandbox on the analysis machine. Their allowlist:
  - the hub's tools;
  - the executor's command line;
  - git in the project;
  - reading the project's code and declared outputs.

  They have no other network access and no access to raw data outside the executor, and they never see a person's credentials.
- **Identifiers** reach the hub only through checked paths (7.3).
- **Tampering:** the hash-chained event log shows any change to past events; the hourly git push keeps an outside copy.
- **Cost:** run and session budgets, Pause, and a daily digest of what was spent.

## 11. Defaults

| Setting | Default |
| --- | --- |
| Trust mode | off |
| Upload policy | nothing |
| Output sensitivity | identifying |
| Run budget without a person | 5 runs per question |
| Background sessions | 20 per project per day (a token budget after the trial) |
| Automatic retries of a failed run | 2 |
| Inbox claim lapses after | 30 minutes |
| Event log pushed to git | every hour |
| Purge grace period | 30 days, after a person's approval |
| Retention of an expensive intermediate | 30 days |
| Family correction | Holm (Benjamini–Hochberg for screening) |
| Review catch rate needed for automatic signing | 80% of planted blocking errors (proposal) |
| Notifications | daily digest |

## 12. Open questions

1. **Literature and outside evidence:** references, citations, RRIDs and PubMed hits as evidence beside our results. Which node type, and how do they support or oppose? This is needed before the first conclusion is written, since literature must stay apart from our data.
2. **The experiment level** that groups questions in Kea 1.x is missing from the node types. Keep it, or let questions nest? This changes ids, so it must be settled before the contracts are final (14).
3. **One reasoning graph per project, or one per lab** (shared premises, resources, terms, methods)? This also affects ids.
4. **Kea 1.x projects:** migrate, freeze or maintain? Decided after the checkpoint.
5. **A proper search** for existing tools for versioning, finalising and purge: iRODS rules first; DataLad, DVC and lakeFS considered.
6. **Names:** Kea2, or a name per part?
7. **Fixtures for other data types:** what a small fixture is for bulk, spatial or imaging data.
8. **Budgets:** the right token budget for background sessions, from the trial's numbers.

## 13. Future, not now: data-aware job placement

Kept here for later; none of it is built now. What is built now: artefact records list their locations, and when a second machine joins, a job runs where its largest input already lives, with a manual override.

Later, and only if that rule proves clearly insufficient in a real project:

- Each machine is described once: compute speed and bandwidth to each storage location. Local data on a machine is free there and unavailable elsewhere unless copied.
- Runtime estimates come from earlier runs recorded by the executor.
- Per job and machine, cost = input transfer time + estimated runtime; the cheapest wins. Inputs already in a machine's scratch cost nothing, so related jobs cluster.
- Snakemake and Slurm do not weigh data locality themselves. This would be a small piece of glue, not a scheduler.

## 14. Order of work and the checkpoint

### Phase 1: the executor, tried under Kea 1.x

1. **Contracts on paper:** event format, job request, status, run record, file status, ids.
2. **The executor as glue:** Snakemake plus uv, its own store and command line, fixture runs, declared resources, run and artefact records, the tool checks (6.1), and post hoc labelling by run order. Local only.
3. **A 1.x adapter.** `kea run <step> --submit` hands a signed 1.x step to the executor and returns at once. An importer turns each run record into a 1.x run record (`doc/_runs/`) and a draft result page marked "returned, not interpreted". A step signed with `kea sign` counts as signed.
4. **The contrarian review** as specified in 6, with its calibration set. It can serve 1.x trust mode at once.
5. **The trial:** a fresh 1.x project, about a month, taking along the lessons of trajectories. Trajectories itself is not changed mid-cycle.

### The checkpoint

The yardstick is fixed now, before the trial. During the trial, Claude keeps a weekly log of the pains that remain:
- hours spent waiting on or nursing runs;
- signatures that blocked work;
- harvests that stopped the conversation;
- conflicts between sessions;
- steps needed to get from a question to a signed plan.

At the end, every remaining pain is assigned to one of two answers:
- it can be fixed by a Kea 1.x minor release, for example field-scoped signatures, computed "changed upstream" marks, a local harvest, or fewer states;
- it needs the new reasoning graph, for example concurrent background sessions on files in git, or the cycle machinery.

If most of the remaining pain can be fixed in 1.x, we fix 1.x and stop the rewrite. If not, phase 2 starts.

### Phase 2: only if the checkpoint says so

1. The reasoning graph on the hub: event log, database view, signatures, trust mode, marks, flags, inbox, run lock, one MCP server.
2. The hub web interface on both graphs, with settings, Pause and exports.
3. Migrate one finished or small project.
4. Freeze Kea 1.x: fixes only.
