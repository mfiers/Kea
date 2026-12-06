# Contrarian review of the Kea2 design, draft 3

Reviewer: Claude (Fable), 2 December 2026. Read for pass 1: `doc/_design/kea2-design.md` (draft 3, in full) and the project `CLAUDE.md` (Kea 1.x, context only). Read for pass 2, after pass 1 was written to this file: `kea2-review-fable-2026-12-02.md` and `kea2-design-draft1.md`. No Kea source code was read. This is a review of a design on paper: every failure scenario below is reasoned from the text, none was run.

Each problem is labelled **defect** (the design fails one of its own five goals) or **taste** (defensible, I would choose differently). Confidence is my confidence that the problem is real as described.

# Pass 1: fresh review

## 1. Biggest problems, ranked

### P1. The result labels rest on "the same data", which is never defined, and the definitions that are given can be gamed in one step (defect, confidence 90%)

- **What is wrong.** 4.7 computes the label from "data no probe or test has touched". Three incompatible units of "data" are used: content hash (4.7 family, 5.4 inputs), donors (5.5 "looks at those donors", 6.5 "these donors have had 6 probes") and cohort (6.5 "the 2027 cohort has had none"). The executor knows only file hashes, and the identifier check (8.3) keeps donor ids off the hub, so the hub cannot count per donor. There is no lineage from a derived file back to its source.
- **Failure 1, reprocessing launders.** Twenty probes on `cohort_v1.h5ad`. A normalisation decision changes, or a pseudotime bug is fixed, giving `cohort_v2.h5ad` with a new hash. The first test on v2 is "the first test run on data no probe or test has touched": label confirmatory, zero looks. Same donors, same cells.
- **Failure 2, the subsample.** Probes run on a stratified subsample file, which has a different hash from the full file the test uses. By hash, the test's data is untouched.
- **Failure 3, "after N looks" is called confirmatory.** 4.7 defines it as "confirmatory, but". A hypothesis that was invented from six probes of exactly this outcome on exactly these donors, then tested on them, is circular; the label reads "confirmatory, after 6 looks". N also does not distinguish six looks at the outcome from six QC plots.
- **Failure 4, a new hypothesis resets the count.** "Post hoc" is "any later test run of the same hypothesis". A reworded hypothesis, or a rival promoted to its own hypothesis (4.2), has a fresh "first test run". The guard in 4.7 ("same outcome on the same inputs is flagged") needs "same outcome" to be computed, but the measure is free text and principle 5 forbids a language model here; and the flag is one more "needs attention" with no effect on the label.
- **Failure 5, a crash burns the label or opens a door.** "Post hoc: any later test run (… code changes)". A run that dies at hour 10 before writing the yardstick, followed by a code fix, is either post hoc (a pre-registered test destroyed by an out-of-memory kill, with an incentive to hide failures) or not (then failing on purpose after reading partial outputs is a path). The text does not say which.
- **Change.** (a) Count looks against a Resource node (the cohort), and make every derived file inherit its sources' resources through the run records the executor already has. (b) Record per look what was looked at (the probe's measure, linked to the idea it served); the label then separates "looks at this outcome" from other looks. (c) Rename: only untouched data is "confirmatory"; a test on data where the outcome was already probed is "same-data test", never carrying the word confirmatory. (d) Add a label "re-run after correction" for a test repeated on corrected inputs. (e) A run counts as a test run only once it has written the yardstick output; before that, changes are deviations, reviewed and shown, as protocol deviations are in a trial.

### P2. Most single-cell work has no home: preprocessing runs and formal descriptive results (defect, confidence 85%)

- **What is wrong.** A job request is "probe or test" (5.1). Steps were moved out of the reasoning graph (4.2). Nothing requests the jobs that take most of the compute and most of the decisions: QC, integration, clustering, annotation, pseudotime. A Decision ("normalise with scran") cannot be executed. A Resource has "identity and version" but no run that made it.
- **Second half.** A formal result requires a hypothesis with a claim, rivals and a null. An atlas description, a marker table, a differential-expression screen over 20,000 genes or an effect estimate with an interval is none of these. The only other container is the probe: subsample by default, no p-values, "informal", no review.
- **Failure scenario.** Mark wants a full-data, reproducible, exploratory-labelled DE table for a supplement. Either Claude runs it as a "probe on full data" (no committed code, no review, no statistics allowed) or invents H7 "some genes differ" with rivals to get a test. The second is the tool pushing its user into writing hypotheses after the fact.
- **Change.** A third run kind, "build" (makes or updates a resource; counted as a look at its sources; committed code; no hypothesis). And let a test hang off a question without a bet, with the computed label "exploratory": full statistics, full reproducibility, no confirmatory claim. That is goal 3's "honest labelling of exploratory work", which the design currently offers only at probe quality.

### P3. "Two moments that interrupt" is false under the default preset (defect, confidence 85%)

- **What is wrong.** 6.4 and 10.1 promise two formal interruptions. In the "careful" default (4.4) these all wait for a person: every created or edited formal node (each term, premise, caveat, decision), promoting a rival, every reconfirmation after an upstream change, Agreed on each result "one at a time, with their numbers on screen" (4.3), every code fix after a failure, starting a run, acting on a comment. Add the identifier-check refusals (8.3), the declassification of every output (below), purge lists, review problems the reviewer did not accept (7.2), "not what I meant" restatements that block until accepted (6.1), and the "hard stop" of 6.4.
- **Failure scenario, upstream change.** The term "late cells: top 20% of pseudotime" is shared by four hypotheses with agreed results. Mark changes it to 25%. 4.5 marks every committed node downstream: 4 hypotheses, their tests, results and interpretations, about 16 nodes, each reconfirmed singly "with a reason", and new runs blocked meanwhile. This is the 1.x holding rule (Q8/S7) with a new name. There is no bulk reconfirm and no minor class: a typo fix inside a one-field statement is a field change.
- **Failure scenario, privacy defaults.** Upload policy defaults to "nothing" and sensitivity to "identifying until a person says otherwise" (8.3, 12). So no probe figure reaches the hub. The map, the voice link and the Claude app show probes without figures; "the figures come back in the conversation" (6.5) is only true in a terminal on the analysis machine. To see anything, a person declassifies output by output.
- **Change.** State the real count per preset and measure it in the trial. Make "careful" mean: drafts of formal nodes are "tell", commitments are "ask". Bulk reconfirm with one reason per upstream change, showing the list. Let sensitivity be declared per output type in the workflow (an aggregate figure without donor labels is "internal" by rule), not per file by a person.

### P4. The commitment moment is where Claude and the scientist are least checked, and the design's own example shows them talking past each other (defect against goal 2, confidence 85%)

- **6.5, line by line.** Mark predicts "stress up in every donor". Claude registers a mixed model with donor as random effect: a pooled slope, which can exclude zero while three of nine donors go the other way. The test does not test the stated prediction. Mark's drop rule is "the slope interval includes zero", a point-null rule; the null rival in 4.2 is "no effect larger than the smallest we care about", and the smallest effect of interest is never asked for. Claude's "planned for a slope of 0.05" is a power-planning number presented where the smallest effect of interest should be; no power or n is stated. "Holm over 2 tests" appears with one test defined. The rivals H3b and H3c are named without their predictions, yet Go binds "rivals and predictions" (4.3). T1 cannot separate H3 from H3c (a dissociation artefact also raises a stress score), though a test is "how we decide between the claim and its rivals". Mark says "go" to about twelve fields after hearing one sentence.
- **Why it matters.** 6.3 puts the replicate unit, family, correction and planned effect in "one line that can be changed". Those are the fields where pseudo-replication and multiplicity errors live. The read-back (6.1) is Claude's paraphrase of its own fields; the binding is to fields the person did not read. By voice this is worse.
- **Change.** A fixed read-back for Go, four lines, never shortened: the prediction as it will be measured; the decision rule as the machine will apply it (5.3 needs a machine-readable yardstick anyway, so render that, not the chat sentence); data, replicate unit and n; what each rival predicts for this test, or "this test cannot separate H3 from H3c". Then one mock outcome: "if the slope is 0.03 (−0.01 to 0.07) we will say: not supported. Agreed?" That costs fifteen seconds and tests shared meaning where it is expensive to be wrong. Rewrite 6.5 so it survives its own rules.

### P5. Held-out data is not protected, and the default probe touches every donor (defect, confidence 85%)

- **What is wrong.** "Run a probe: free" in both presets (4.4), on any data, "full data on request" with no statement of whose request. Nothing reserves a dataset. The default probe is "a few cells from every donor" (5.5), so the first probe is a look at every replicate unit of the cohort.
- **Failure scenario.** T1 has Go and waits for the 2027 cohort ("the strongest form of fixing beforehand", 4.7). The data lands. A background Claude, or Claude in a session about another idea, runs a free probe on it. T1's label becomes "after 1 look", irreversibly, without anyone deciding it. Principle 8 says what cannot be undone is not done unattended; a burned look cannot be undone.
- **Second consequence.** With 6–12 donors, a split into exploration and held-out parts is rarely affordable. In practice every in-project test will be "after N looks", which makes P1's wording of that label the main integrity question, not a corner case.
- **Change.** A "reserved" flag on a resource (set by a person, or automatically when a test with Go names it): probes on reserved data are "ask", and unattended ones are on the fixed list. Offer the split when the resource is registered, before the first probe, and default probes to the exploration part.

### P6. "Rules live in tools" covers the hub only; the shell and the voice link go around it (defect, confidence 80%)

- **Shell.** The permission table is checked by hub tools. An interactive Claude has a shell on the analysis machine, where the data, the outputs and the executor's command line live. 5.6 concedes that a look in a shell "cannot be detected". The test's code is "usually written after Go" (5.4) by exactly that Claude, with the full data readable. Unattended sessions are allowed "the executor's command line" (11.2); whether that command line can start a job without a hub-signed request is not stated. Phase 1 has no hub at all.
- **Voice.** Settings and the permission table are changed "by voice" (4.4, 9.1), and Go is given by voice. The voice path is a Claude calling the hub's MCP with the person's sign-in. That is Claude acting with a person's credentials, which 11.1 says never happens and 4.4 lists as fixed. An injected or mistaken voice Claude can switch on trust mode.
- **Change.** Make the data directory unreadable to Claude's operating-system user, for interactive sessions too; the executor is the only reader. Say plainly that people's own shell looks are on their honour, and give them a one-line "I looked at X myself" declaration that counts as a look. State that the executor accepts only hub-signed requests (or, in phase 1, logs every local submission as a look). For voice: commitments and settings changes made through a Claude need a confirmation on a screen the person controls, or the design must state that it accepts the risk.

### P7. The permission table can be configured into an unsafe state and is not the simple table it claims to be (defect, confidence 80%)

Details in section 5 below. In short: no floor per action, so "Go: free" plus "start a run: free" is a valid setting; two cells are conditional rules, not levels; "set a signal: free" includes "drop", which archives; "link nodes: free" lets Claude remove the "relies on" link that would have raised a changed-upstream mark; in "careful", fixing resources is "tell" but starting the re-run is "never".

### P8. Change propagation fires only from committed fields, and "reconfirm" is offered where a re-run is needed (defect, confidence 75%)

- **Uncommitted upstream.** 4.5: "when a committed field anywhere upstream changes". 6.5 gives Go to T1 without anyone agreeing on H3's terms or premises. A term that stays a draft can be redefined after the result with no mark anywhere. The cheapest path (never agree on terms) switches the mechanism off. 4.3 says a commitment "records the version of every node upstream", which suggests drafts are covered; the two sentences disagree.
- **Reconfirm against re-run.** When a resource version changes (corrected pseudotime), a result computed on the old version is stale. 4.5 offers reconfirmation, a click that clears the mark while the numbers stay old. There is no "needs re-run" state.
- **A run in flight.** T1 is at hour 3 of 10 when its premise is found wrong. The run "keeps running" and nobody is told before a "natural pause" (6.4). Seven hours of compute go to a result that arrives already marked.
- **Change.** Go snapshots every upstream node at its current version, committed or not, and any later change to a snapshotted field raises the mark. Distinguish "wording upstream changed: reconfirm" from "input upstream changed: re-run". An upstream change under a running test interrupts at once with "cancel?".

### P9. The family is defined per hypothesis, so splitting hypotheses removes the correction; and the definition contradicts itself (defect, confidence 75%)

- 4.7: the family is "all tests under one hypothesis on the same inputs". Ten hypotheses with one test each on one cohort get no correction. 6.3 makes creating hypotheses cheap.
- "It is fixed at the first Go. A test added later raises the count." It cannot be both. 7.1 lists "a family whose count changed" as a check that refuses the request; 4.7 allows the change.
- A later test changes the Holm-adjusted values of results already agreed, whose Agreed is bound to "numbers" (4.3). So agreed numbers move.
- "Benjamini–Hochberg for screening" mixes multiplicity inside one test (20,000 genes) with multiplicity across tests.
- **Change.** Fix a single wording: the family is declared at Go and listed by name; adding a test opens a new, larger family and the earlier results show both corrections. Report an uncorrected count of all tests per resource on every result ("1 of 14 tests on this cohort") so that splitting is visible. Keep within-test correction a field of the test.

### P10. A long run that fails is still found late, and the restart path is undefined (defect, confidence 75%)

- The default notification is a daily digest (12), and failed runs "wait for a natural pause" (6.4). A kill at hour 10 at 02:00 is seen the next day. That is S21 with a better error message.
- In "careful", "fix resources after a failure" is "tell", but "start a test run without a person" is "never". Claude may change the memory figure and may not start the run.
- "Pilot outputs identical by hash" is the condition for unattended fixes (5.7), but 5.5 says pilot outputs are deleted and only status, runtime and peak memory are kept. Hashes must be kept too. Bitwise identity will also often fail for a change of threads or chunk size (floating-point order, neighbour graphs, Leiden), so the safe path will rarely be available; and a pilot that passes with more memory says nothing about the full run that failed. Confidence on the bitwise point: 65%.
- "Memory scales predictably" from a stratified subsample (5.5) does not hold for neighbour graphs, dense conversions or mixed models, which are the usual out-of-memory causes. Confidence 65%.
- **Change.** Failed test runs notify at once by default. A resumed run with unchanged test fields and code hash is the same test run. Compare pilot outputs within a stated tolerance, declared in the test. Estimate memory from a second pilot at twice the size, not one point.

### P11. The storage and concurrency design is far beyond what one lab needs, and it makes thinking depend on a server (taste on the mechanism, defect against goals 1 and 5, confidence 70%)

- A hash-chained event log with a separate content store, a database rebuilt from it, an hourly git push, a nightly Markdown export, signed job requests, three classes of write conflict, inbox claims that lapse, erasure across backups. Git is already an append-only hash chain with the same readers.
- "When the hub is down, reasoning and new requests stop" (4.1). Kea 1.x works offline on Markdown files. An idea cannot be written down on a train.
- The Markdown export is "not a way back in". People lose the editor, `git diff` and grep as ways to work, which 1.x had.
- The chain proves order only to someone who trusts the hub's operator, who is the owner. The hourly push goes to a repository the same people control. For outsiders, it proves no more than git history does. And erasing content from "the git export" means rewriting that repository's history, which destroys the outside copy as evidence of no tampering (8.3 against 11.2).
- **Change.** Keep Markdown in git as the truth for nodes, with marks as signed-off commits or a small append-only table; let the hub be an index and a view. If pre-registration must convince outsiders, anchor the few tests that matter in an external registry (OSF, AsPredicted) or a public timestamp. That is existing software and stronger evidence.

### P12. The checkpoint cannot decide what it is meant to decide (defect, confidence 75%)

- Phase 1 tries the executor, probes and the review under 1.x. The checkpoint then decides whether to build the reasoning graph, marks, permission table and conversation-first interface, none of which was tried. Draft 3 is "rebuilt around ease of use", and ease of use is the part without evidence.
- "The yardstick is fixed now" lists pains but no threshold: "most can be fixed in 1.x" is undefined, the pains are unweighted, and there are only two possible assignments (fix in 1.x, or build phase 2), no "not worth fixing".
- The measurer is Claude, a co-author of the design, on one project with one user.
- 15 puts "labels computed from run order" in the executor, which "knows nothing about hypotheses" (3); the label needs the hypothesis.
- **Change.** Before any code: a paper prototype of phase 2 on one old trajectories question (Mark and Claude play 6.5 with the real fields, by hand, for an hour). Fix numbers now: for example "phase 2 only if formal interruptions stay above X per hour after the 1.x fixes". Mark keeps the pain log, not Claude.

### P13. The review gate: 80% without a false-alarm rate, and added latency at every commitment (taste on the numbers, defect on the missing false-alarm rate, confidence 70%)

- A reviewer that blocks everything catches 100% of planted errors. 7.3 has no limit on false blocks, and each false block is an interruption for a person.
- 80% caught means one blocking error in five passes into a commitment that trust mode then acts on. The planted set is small and written by the people who write the prompt.
- The calibration gate is not on the fixed list of 4.4; "after review" can be switched on with an uncalibrated review.
- A review runs before Claude asks for Go (7.2), so the "Go?" in 6.5 arrives minutes after "worth testing properly", or the person skips the review every time and the counts in 4.4 record nothing.
- **Change.** Calibrate on both rates. Put "Claude's commitments off until the review is calibrated" on the fixed list. Review after Go and before the full run (when there is code to review), not before asking.

### P14. One signer is always enough and dissent has no form (taste, confidence 60%)

- "One Go or Agreed is enough" (4.3). A postdoc with sign rights agrees on their own interpretation; the PI learns of it from a digest. A second person who disagrees can only set "needs attention", which has no effect. There is no "disputed" state that shows on the hypothesis and in exports.
- **Change.** A "disputed" commitment-kind mark: it shows wherever the interpretation shows, and blocks nothing.

## 2. Contradictions, ambiguities, wrong references

1. **4.7 against 5.3.** "Nobody chooses the label" against a manual result that is "not confirmatory unless a person says so".
2. **4.8 against 5.3.** Every number comes from a file; manual results are hand-written records.
3. **4.3 against 6.4.** Results are agreed "one at a time, with their numbers on screen"; Agreed on an interpretation carries "with it the results it cites".
4. **4.3 signals.** "No effect beyond attention", yet "drop" archives (and archived nodes refuse edits, 4.6), "not what I meant" stops Claude until a restatement is accepted, "park" parks. Three of five signals have built-in effects, so the "one generic mechanism" is not generic, and user-added signals are plain tags.
5. **4.4 against 4.3.** "Set a signal: free" includes "drop"; "Archive (drop) a formal node: ask". Readers "set signals" (11.1), so a reader can archive a node or halt Claude.
6. **4.4 internally.** "Fix resources: tell" with "start a test run without a person: never" (careful). And it is unclear who starts the run after a person's Go once the code is written: if the person has left, does "never" hold the run overnight?
7. **4.4 "Act on a sign-right holder's comment".** A meta-action with its own level beside the level of the action the comment asks for. Which governs is not stated.
8. **9 and 11.2.** "Comment text is data, never instructions" against "only a sign-right holder's comment … directs Claude".
9. **4.5 against 4.3.** Marks fire on "a committed field upstream"; a commitment records "the version of every node upstream" (P8).
10. **4.7 against 7.1.** Family "fixed at the first Go", "a test added later raises the count", and a tool check that refuses "a family whose count changed" (P9).
11. **5.5 against 5.7 and 4.4.** Pilot outputs deleted, only status and timings kept; later compared by hash.
12. **Principle 3 against 4.4.** "Tests and interpretations" need permission; in "careful" so do hypotheses, premises, terms, caveats, decisions and resources.
13. **Principle 5 against 6.** Read-back, the three questions, waiting for a pause and the hard stop are prose rules that Claude applies to itself. The hard stop ("a claim the evidence does not support") is detected by the writer of the claim.
14. **Principle 8 against 4.4.** A free probe permanently adds a look; it cannot be undone and is done unattended.
15. **11.1 against 4.4 and 9.1.** Claude never uses a person's credentials; settings and commitments by voice (P6).
16. **State lists.** Runs: 5.1 has queued, pilot running, pilot failed, running, then finished, failed, cancelled; 10.2 has queued, pilot, running, failed, cancelled, done; Pause and Resume exist as messages but "paused" is in neither list. Files: 5.1 has current, superseded, pinned, purge approved; 8.4 has draft, current, superseded; 10.2 has draft, current, superseded, purged. A result also has "returned, not yet interpreted" (5.3) and a yardstick check with three values, neither in 10.2.
17. **Leftover name.** 4.3, Agreed on a result covers "numbers, plan version, label": "plan" was renamed "test".
18. **4.2 probe row against 8.3.** The example probe text "rises in donor 4 only" contains a donor id pattern; the identifier check refuses such a write.
19. **4.2 probes.** "Effect sizes, no p-values": are intervals shown? With intervals, the p-value is shown in another form. Without them, effect sizes lack uncertainty, against the project's own writing rule.
20. **6.5.** "Holm over 2 tests" with one test; "planned for a slope of 0.05" against "smallest effect of interest" (4.3 Go fields).
21. **4.4 trust column.** "ask; tell if the pilot outputs stay identical" and "after review, within the budget" are conditions, not one of the five levels.
22. **15 against 3.** Labels computed in an executor that knows nothing about hypotheses; "one clock" (4.1) does not exist in phase 1.
23. **13.5 against 8.** The search for existing asset tools is an open question, while section 8 already specifies tiers, statuses, purge and an iRODS rule.
24. **Cross-references.** The section numbers cited in the text (2, 4, 4.1–4.7, 5.1–5.7, 6.1, 6.3, 7, 7.3, 8.3–8.5, 11, 11.2, 15) all point at sections that exist and fit. I found no wrong section number; the errors are in content (items 1–23).

## 3. Ease of use

### 3.1 The session in 6.5

- **"Quick probe? … about two minutes."** A first probe needs a script written, an environment and a subsample. Minutes, plural, is realistic; two is the repeat case.
- **"Check whether it's one donor."** The per-donor figure cannot go to the hub under the defaults (P3), and its text trips the identifier check (item 18).
- **"Park that."** Works. Low friction. This part of the design does what it says.
- **"These donors have had 6 probes; the 2027 cohort has had none."** The most useful sentence in the example, and it depends on P1's undefined counting. The 2027 cohort also has no pseudotime yet: computing it is a build run with no home (P2), and plotting it to check it is a look.
- **"Go?" "go."** See P4. Between "worth testing properly" and "Go?" the design also requires a contrarian review (7.2), which the example leaves out. After "go": the code is written, tool checks, review of the code, the pilot. Any blocking problem at those points comes back to Mark. None of it is in the example, so "nothing in this exchange is about nodes, fields or reviews" holds only because the exchange stops early.
- **Ids.** "H3 or H5?" expects the scientist to remember numbers. People remember "the stress hypothesis". Short names should be the spoken reference, ids the written one.

### 3.2 A messier session: a probe exposes a wrong premise while a test runs

State: premise P2 "pseudotime orders cells by maturation", agreed. H3/T1 running since 09:00, 10 hours expected. H5 has an agreed result and interpretation. At 12:00 Mark probes something else and sees pseudotime reversed in donors 2 and 7.

1. Mark: "the root is wrong in two donors, fix it." There is no node type for the fix: it is a build run (P2). Claude runs it as a full-data probe or outside Kea.
2. The corrected file has a new hash. Is that a new version of the resource (then everything downstream is marked) or a new resource (then nothing is)? Not specified.
3. If marked: T1 keeps running for seven more hours on the old file (P8). H5's result and interpretation ask to be "reconfirmed", which is the wrong act: they need a re-run.
4. The re-run of T5 on the corrected file: "post hoc" (a later run of the same hypothesis) or "confirmatory" (data by hash untouched)? P1. Neither is right; it is a re-run after correction.
5. In "careful", each of these steps asks Mark. In trust mode, Claude reconfirms after review and the stale numbers stay current.
6. The probe that found the bug counts as a look at "these donors", including for hypotheses it had nothing to do with.

Where the scientist is hampered: steps 3 and 5. Where formality is missing: steps 1, 2 and 4.

### 3.3 Two people disagree

Ana (sign rights) gives Go to T2 by voice. Mark thinks the replicate unit is wrong. He can set "needs attention" (no effect), or cancel the run (may he? 4.6 says "cancel the run" without saying who), or edit the field (locked). After the result, Ana agrees on the interpretation; it shows on the hypothesis "as agreed", with Mark's objection in a comment thread. P14.

### 3.4 Where Claude and the scientist can still talk past each other

- The Go read-back (P4).
- Terms are proposed "when a word is used loosely twice": the detector is Claude's judgement, and the term can stay an unagreed draft (P8).
- Defaults Claude fills in at promotion (replicate unit, family, correction, planned effect) are accepted by silence.
- Rivals are written by Claude; the scientist never states what would distinguish them.
- The yardstick the machine applies is Claude's translation of a chat sentence; the read-back shows the sentence, not the rule.
- Ideas are verified "on the trail". After a 20-minute session with 15 ideas nobody reads the trail; wrong captures then feed Claude's later context.

## 4. Scientific integrity holes

1. **Reprocess to reset the looks** (P1, failure 1).
2. **Probe on the subsample, test on the full file** (P1, failure 2).
3. **Rephrase as a new hypothesis, or promote a rival**, to get a first test run again (P1, failure 4).
4. **Split one hypothesis into many** to avoid the family correction (P9).
5. **Look in a shell or a notebook**, then start with idea → probe → test and a count of zero (P6). The design admits this for people; it also holds for interactive Claude.
6. **Fail on purpose.** Partial outputs of a failed run are kept for restart and are readable; the code is then changed (P1, failure 5).
7. **Parameter ranges.** "Inside the range, the Go stays" (5.6), and trust mode allows five unattended runs per hypothesis. All values are shown and later ones are post hoc, which is right; but an interpretation may cite the post hoc run. Require an interpretation's headline to rest on the first run, or carry the label in its one sentence.
8. **"After N looks" printed as confirmatory** in an export or slide. The qualifier will be dropped in copying. The word must not be there to drop.
9. **Manual results** made confirmatory by a person "with a reason" (5.3).
10. **Unlinking.** Claude or a person removes a "relies on" link, and the changed-upstream mark never appears (P7).
11. **Draft terms** redefined after the result (P8).
12. **Probes without p-values** still support selection: effect sizes and per-donor consistency over 30 probes pick the winner. The planned-effect shrinkage is "proposed by Claude" with no rule. State a default (for example, half the probe's estimate, or its lower interval bound).
13. **The file drawer.** Dropped tests "stay visible" in the graph; nothing says an export of a hypothesis lists every test run under it, including dropped and failed ones. It should be a fixed part of every export.
14. **Agreed by Claude on a result** means "the numbers are right", checked by a reviewer who sees the output tables but no data. That is a check of transcription, not of correctness; the label on screen should say so.
15. **Privacy: the model provider.** Per-donor figures and tables shown "in the conversation" leave the analysis machine to the model provider. The threat model (11.2) covers the hub and injection, not this flow. For donor data this needs an explicit statement of what may enter a Claude context.
16. **Privacy: the identifier check** claims to detect "small tables in which a combination of columns could identify a person" deterministically. A per-donor table with age and sex for nine donors always qualifies; either the check blocks every per-donor table or it misses them. Confidence 70% that this check cannot be built as described.

## 5. The permission table (4.4)

**Coherent?** Partly. The level idea is sound and meets goal 4 in principle. The table is not coherent as written:

- Two cells are conditions, not levels (item 21). Either add a "condition" column or admit these are rules.
- "Act on a comment" is not an action (item 7).
- "Set a signal" mixes harmless tags with archiving and with halting Claude (items 4, 5).
- "Start a test run without a person: never" in "careful" conflicts with "fix resources: tell" and leaves open who starts a run after Go (item 6).
- "Actions already under way are not affected": tightening does not reach a background Claude mid-task. Say that Pause does.

**Complete?** No. Missing actions: cancel a run; run a probe on full data; run a probe on reserved or held-out data; remove a link; write or change a "relies on" relation; declare a manual result; change an output's sensitivity ("until a person says otherwise" is not on the fixed list); undo a person's action; remove or override a person's mark; edit a committed field on a node a person committed to (does a "tell" edit in trust mode silently void a person's Go?); request a purge dry run; create an export; reply to a comment; start a build run (P2).

**Can it be configured into an unsafe state?** Yes.

- Every level is selectable for every action. "Go: free" with "start a test run: free" gives unreviewed self-registered tests, bounded only by 5 runs per hypothesis, while creating hypotheses can itself be "free" or "tell", so the bound is per hypothesis times an unbounded number of hypotheses. The 20-sessions limit applies to background sessions only.
- "Agreed on an interpretation: free" gives interpretations on the hypothesis page with only the "no person has checked this" tag.
- "After review" can be used before the review is calibrated (P13).
- **Change.** A floor per action, fixed in code: commitments never below "after review"; code fixes that change outputs never below "ask"; probes on reserved data never below "ask". A project-wide cap on unattended runs per day, not only per hypothesis.

**Is the fixed list right?** It protects settings, identity, purge, erase, rights, upload and unattended raw-data reads. That is necessary and not sufficient. Add: unlinking or editing relations of committed nodes; changing sensitivity; making a manual result confirmatory; removing a person's mark; probing reserved data unattended; Claude's commitments before calibration. And resolve the voice path (P6), which contradicts "acting as a person".

**Tuning counts.** "Granted unchanged 14 times" measures the person's fatigue as much as Claude's accuracy; the proposals will ratchet towards looser. Add the count that matters: errors found later in what Claude committed or a person granted unread. Claude proposing its own loosening is a conflict of interest; let the settings page show the counts and leave the proposing to people.

## 6. Over-engineering: cut or defer

1. **The hash-chained event log, separate content store and rebuilt database.** Use git and Markdown as the truth, with a small index (P11). Defer the chain until someone outside asks for proof, then anchor externally.
2. **Several writers with three conflict classes, inbox claims, lapses.** One writer per node at a time with a version check and a refusal is enough for three people.
3. **Background Claude, the watcher, session budgets.** Defer until the interactive loop has run for a month. It is the largest source of the new failure modes above.
4. **Per-hypothesis overrides, personal presets, lab-wide defaults, tuning counts with proposals.** Ship two presets and a per-action level. Add the rest when a need is recorded.
5. **User-defined signal types.** They are tags. Ship the five.
6. **Signed job requests.** One machine, one lab, the executor polls the hub over TLS with a token.
7. **Section 8 beyond records and "never purge automatically".** Tiers, statuses, retention, the iRODS purge rule and grace period are specified before the search for existing tools (13.5). DataLad and git-annex already give records-not-bytes, locations, hashes and re-run from a record; check them first. Confidence that they cover 8.1 and the re-run of 5.7: 75%; that they fit iRODS: 50%.
8. **Section 14.** Delete; it is a future note in a design that is already long.
9. **ORCID sign-in, a reviewer on a different model, erasure across rotating backups, the k-anonymity check.** Defer or drop.
10. **Static exports as slides, PDF, supplement, with pinned versions.** Defer all but one.

What should stay because it carries the goals: ideas and probes without ceremony; one hypothesis node with rivals; field-bound Go; computed labels (once defined); computed changed-upstream marks; the pilot run and declared resources; the level table with floors; the checkpoint before phase 2.

## 7. What is missing

1. Build runs and exploratory formal results (P2).
2. Data lineage and a definition of "the same data" (P1).
3. Reservation of held-out or future data (P5).
4. A rule for what may enter a Claude context from donor-level data (4.15).
5. Notebooks and people's own scripts: how a finding made outside comes in, and how it counts.
6. Dissent between sign-right holders (P14).
7. Power: n of the replicate unit against the planned effect, stated at Go.
8. The synthesis level above hypotheses and the literature (open questions 1 and 2). Both are needed for the first paper-shaped output, so they are not optional extras; without them an interpretation cannot cite outside work or roll up.
9. Authentication of spoken commitments and misrecognised speech ("go" against "no").
10. Which model and prompt version made each Claude action, on the trail.
11. Offline or hub-down work (P11).
12. Who runs the hub, restore drills, and what a lost hub costs.
13. Cost and time estimates shown before a full run is started.
14. A statement of where the voice or app Claude gets a probe script written, given that it has no shell on the analysis machine; ideas have no hypothesis, and background Claudes are "one per hypothesis".
15. Migration or coexistence with 1.x pages (open question 4 is deferred, but the trial writes 1.x pages that phase 2 must then read).

# Pass 2: against the review of draft 1

Read after pass 1 was written: `kea2-review-fable-2026-12-02.md` in full. I did not need `kea2-design-draft1.md`; the earlier review quotes enough of draft 1 to judge each point, so "resolved" below means "draft 3 answers the problem as the earlier review states it".

A caution about this comparison: the earlier review came from the same model as this one. Agreement between the two is weak evidence. Where they disagree (problem 8), that is noted.

## 1. The twelve numbered problems

1. **Claude signing results and conclusions is self-review.** Partly resolved (4.3, 7.2, 7.3). Claude's Agreed no longer makes files current, shows as "Claude, after review", the author no longer rules on its review, and a calibration gate exists. Claude still agrees on results and interpretations in trust mode, the reviewer still sees no data, and the table allows these actions at "free" (P7).
2. **A signature before the run does not prove the hypothesis was fixed.** Partly resolved (4.1, 4.7, 5.6, 7.1). One clock, labels computed from the log, every run counted, the choosing rule as a workflow step with a tool check. The shell route is conceded, not closed (5.6, P6), and the new label definitions are gameable (P1).
3. **"Plumbing" fixes are unbounded code changes.** Resolved in substance (5.7, 4.4): resources only, code changes wait or must reproduce pilot outputs. The fix has its own faults: pilot outputs are deleted yet compared, bitwise identity is fragile, and "careful" lets Claude fix but not restart (P10).
4. **Reader comments steer an autonomous agent.** Resolved (9, 11.2). New: readers set signals, and two signals have effects (archive, halt Claude); "comment text is data" contradicts "a sign-right holder's comment directs Claude" (pass 1, section 2, items 5 and 8).
5. **The review carries the design and was an open question.** Largely resolved (7.1–7.3): deterministic checks moved to tools, what the reviewer sees, who rules, calibration on planted errors. Remaining: no false-alarm rate, the gate is not on the fixed list (P13).
6. **Flags advisory, model-raised, one hop.** Partly resolved (4.5): computed, any distance, blocks runs and Claude's commitments. Remaining: it fires only from committed fields, reconfirmation clears it where a re-run is needed, and in trust mode Claude clears it "after review" (P8).
7. **Donor identifiers reach the hub.** Largely resolved for the hub (8.3): logs local, one check on every path, default identifying, erase. Not resolved: the flow to the voice and app service and to the model provider (section 4, item 15); the small-table check is asserted, not shown buildable (item 16).
8. **The hub database is the only truth.** Resolved (4.1), by doing what the earlier review asked: a hash-chained event log with the database as a view. This review rates that remedy as heavier than the problem (P11). The two reviews disagree; the data-loss defect was real, and git with Markdown as the truth would also have answered it.
9. **Purge follows Claude's signature.** Resolved (4.3, 8.4, 8.5): only a person's Agreed supersedes, a person approves each list, exports and pins hold files, a re-run check is shown.
10. **The family is undefined and easy to shrink.** Partly resolved (4.7, 4.3): content hash, looks shown, smallest effect of interest among the Go fields, null support only by equivalence. Remaining: "fixed" against "raises the count", splitting across hypotheses, the uncomputable "same outcome" flag, and the hash as the wrong unit of "same data" (P1, P9). 6.5 does not ask for the smallest effect of interest.
11. **Any edit of a signed plan stops the executor.** Resolved for wording (4.3: commitments bound to named fields). Not resolved for shared one-field nodes, where every edit is a field change and propagates to all committed nodes downstream (P3).
12. **The memory failure is not addressed.** Largely resolved (5.5): pilot run, declared resources, refusal and a clean stop. Remaining: a failure is still noticed at the next pause or digest, and one subsample does not predict memory for super-linear steps (P10).

## 2. The earlier review's other sections, briefly

- **Wrong cross-references:** fixed; none found in draft 3.
- **The contract (5.1):** now lists status, cancel, pause, file status and signed requests. Resolved.
- **Number of states:** not resolved; the lists still disagree across 5.1, 8.4 and 10.2 (pass 1, section 2, item 16).
- **Undo:** resolved by scoping it (10.6).
- **Number provenance and writing rules:** restored (4.8).
- **Manual records:** own label (5.3), with a new contradiction ("nobody chooses the label").
- **One clock:** resolved (4.1).
- **Session records:** model, prompt and transcript are kept for reviews (7.2) but not for Claude's other actions. Partly resolved.
- **Threat model:** added (11.2); misses the voice path and the model provider.
- **Token cost:** deferred to the trial (13.8). Not resolved.
- **Hub down, offline:** not resolved (4.1).
- **Invariants across nodes under concurrent writes:** not addressed.
- **Multi-writer conflicts, claims, iRODS purge rules, section on job placement:** the earlier review said cut or defer; all are still in. Not resolved.
- **"Fix 1.x instead":** answered with the checkpoint (15), which has the faults in P12.
- **Literature:** still an open question (13.2).

## 3. New problems introduced by the fixes

1. **Computed labels** (fix for problem 2) brought the undefined "same data" and the "after N looks = confirmatory" wording (P1). A computed label that is wrong is worse than a declared one, because nobody questions it.
2. **Counting looks** made every free probe an irreversible act on the data's status, with no protection for reserved data (P5).
3. **Computed changed-upstream marks** (fix for problem 6) plus blocking brought back mass re-confirmation (P3) and the reconfirm-or-re-run confusion (P8).
4. **The event log** (fix for problem 8) made the hub a requirement for writing down a thought and added an erase that conflicts with the tamper evidence (P11).
5. **The permission table** (the answer to "prose rules") has no floors, so the unsafe states that draft 1 had by design are now reachable by configuration (P7).
6. **Pilot-output identity** (fix for problem 3) depends on outputs the design deletes and on bitwise determinism (P10).
7. **Default "identifying" and upload "nothing"** (fix for problem 7) leave the hub, the app and voice without figures until a person declassifies outputs one by one (P3).
8. **Ideas and probes** (draft 3's own addition, not a fix) are the strongest part for goal 1 and the weakest for goal 3: they are free, uncommitted code, unreviewed, and they are where selection happens. The label and reservation rules (P1, P5) are what make them safe; both are currently underspecified.
