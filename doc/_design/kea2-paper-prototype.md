# Kea2 paper prototype

Started 2 December 2026. Mark and Claude play Kea2 draft 4 by hand on an old trajectories question, to find out where the design hampers the scientist before any code is written (draft 4, section 15, step 0).

## Rules of the game

- Mark talks as he would in a working session, spread over a few hours. Claude answers as Kea2's Claude would under draft 4 with the careful preset, and shows in italics what it writes to the graph.
- Runs are not executed. Where a probe or test would return, Claude uses the real outputs that trajectories already has for this question (pit project, Q18), labelled as such.
- Mark can say "friction: …" at any moment; it goes in the log below as said.
- Claude counts every formal interruption: every moment Mark has to commit (Go, Agreed) or decide something formal outside the flow of the conversation. Read-backs count as part of the Go they belong to.
- Draft 4 is not changed during the game. Changes come afterwards, from the log.

## The case

Trajectories, pit project, Q18 "Does donor mean PIT follow local plaque burden more closely than Braak stage?" It started from Mark's comment of 27 November on other brain regions, went through a search for data, an exploratory correlation and a joint model, and ended as an underpowered null at 24 donors. It has an idea, a look at data, a possible hypothesis with rivals, a power problem and a collinearity problem (local plaque share and Braak stage correlate at Spearman 0.84), so it exercises most of draft 4.

If time allows, a short survey at the end: "Which obs columns does F26/PFC hold, per cohort?" (q-columns).

## Starting map (state on 27 November, as if Kea2 had been used)

| Node | Kind | Text | State |
| --- | --- | --- | --- |
| F26/PFC | resource | Prefrontal cortex single-nucleus data, five cohorts, 1,499 donors, with PIT per nucleus | agreed |
| PIT | term | Pathology-informed trajectory: a per-nucleus score built from Braak stage | agreed |
| P-pit | premise | PIT orders microglia by disease progression in this tissue | agreed |

## Session log

Moves are numbered. Each move: what Mark said (short), what Claude did and wrote, interruptions.

1. **Mark (3 Dec):** "Can we prove that PIT actually tracks pathology". Mark opened with a broader question than Q18; the game follows him. Claude wrote ideas 1 and 2, said them back, pinned down "tracks pathology" in the reply (PIT is built from Braak stage, so only measures not used to build it count, and the informative test is beyond Braak stage), and ran probe 1 without asking (free). Probe output: the real numbers of pit `r-alignment` and `r-alignment-partial` (full data there; a Kea2 probe would use a stratified subsample). Interruptions: 0.
2. **Mark:** "wrt to idea 2 - what in this case is pathology? Braak again?" Claude's own idea 2 was loose: it did not say what the label is or what it should track. Claude restated it: the outcome stays the measures of probe 1; the averaged label is Braak stage shuffled between donors within a cohort, and other donor labels. Claude wrote the term "pathology measures" (draft, tell), rewrote idea 2, and started probe 2 (free). No real output exists in trajectories, so probe 2 stays running in the game. Interruptions: 0.

## Nodes written

| Id | Kind | Text | State | Move |
| --- | --- | --- | --- | --- |
| idea 1 | idea | Can we show that PIT tracks pathology, using measures that were not used to build it? | – | 1 |
| idea 2 | idea | Would any donor-level label, averaged over neighbours the way PIT averages Braak stage, track pathology just as well? | – | 1 |
| probe 1 | probe | Donor mean PIT against CERAD, amyloid, MMSE, cogdx and AD diagnosis; raw, and with Braak stage and age held fixed | returned | 1 |
| term "pathology measures" | term | Measures of disease not used to build PIT: CERAD score, amyloid load, MMSE, cogdx and AD diagnosis; Braak stage is excluded | draft | 2 |
| idea 2 (rewritten) | idea | Would a "fake PIT", built the same way from a label that carries no pathology (Braak stage shuffled between donors within a cohort; sex, post-mortem interval, batch), follow the pathology measures as well as PIT does at the same Braak stage and age? | – | 2 |
| probe 2 | probe | Fake PITs from shuffled Braak stage (within cohort, 20 shuffles) and from sex, post-mortem interval and batch; donor means against the pathology measures, Braak stage and age held fixed | cancelled (wrong outcome, move 3) | 2 |
| idea 2 (rewritten again) | idea | Does PIT recover each donor's own Braak stage better than the scVI space recovers any donor label? Compare the within-cohort donor-order index of real PIT with fake PITs rebuilt from shuffled stages (the floor) and from sex, post-mortem interval and batch | – | 3 |
| idea 1 (narrowed) | idea | Does PIT follow the pathology measures beyond Braak stage? The raw correlation is expected through Braak stage; only the partial one is informative | – | 3 |
| probe 3 | probe | Within-cohort donor-order index for real PIT against Braak stage (the fake half was moved into T1, move 5) | real half returned (0.720) | 3 |
| H1 | hypothesis | PIT carries each donor's Braak stage beyond what the scVI space gives any donor label. Rivals: H1b general donor structure (fake PITs from real sex, post-mortem interval or batch recover their labels about as well); H1c cohort structure (the pooled result comes from cohort differences); H1-null (real PIT no better than PIT from shuffled stages) | draft | 5 |
| T1 | test | The table of move 4: within-cohort donor-order index for each row; 100 within-cohort shuffles per label; per cohort and pooled; validity check: shuffled rows within cohort at chance | draft, two fields open | 5 |
| T1 (filled) | test | Rule: H1 supported if, in at least 3 of the 4 cohorts with 50 or more donors, real PIT is above the 95th percentile of shuffled-stage PITs and every real-label fake stays below 60%; drop H1 if real PIT misses the 95th percentile in 2 or more of them. Batch dropped, sex direction-free, age row added | read back, waiting for Go | 6 |
| idea 3 | idea | Do donors of the same batch have more similar mean PIT than donors of different batches? (batch is a category, so it needs its own measure) | – | 6 |

## Counts

| Measure | Count |
| --- | --- |
| Formal interruptions | 1 |
| Of which Go read-backs | 1 (T1, move 6) |
| Of which Agreed | 0 |
| Of which other | 0 |
| "Not what I meant" | 0 (one clarifying question, move 2) |
| Minutes from first "I wonder" to the first probe's output | about 2 (simulated) |

## Friction log

(empty)

## Where we talked past each other

1. **Move 2, idea 2.** Claude wrote an idea that was its own and loose ("any donor-level label … track pathology"), and its one-line say-back repeated the looseness. Mark had to ask what "pathology" meant there. Draft 4's say-back guards against Claude mis-capturing Mark's words, not against Claude's own vague ideas. Possible fix: an idea Claude proposes itself names its measure and its comparison in the say-back.
2. **Move 3, probe 2.** Even after the restatement, Claude's probe 2 compared fake PITs with CERAD, while Mark's point was that the shuffle tests PIT against its own target, Braak stage. Two questions had been folded into one idea. Caught by Mark at the next move; the cost was one free probe and one move. This is trust but verify working as meant, but it also shows that a free probe started on a misreading runs before anyone checks it.
3. **Move 4, the control.** Claude's restatement in move 3 scored the fake PIT against its own shuffled label; Mark meant against the real label. Three moves were needed to pin down one control, because each restatement was prose. A table with "built from / scored against / expected" would have shown the difference at once.

## Claude's observations for afterwards

1. **Probes on donor-level measures.** A stratified subsample of a few cells per donor makes donor means noisy. For donor-level probes the subsample should keep all donors with enough cells each, or use stored per-donor summaries. Draft 4 (5.5) does not say this.
2. **Loose words at the first sentence.** "Prove" and "tracks pathology" were both loose in the opening line. Draft 4 proposes a term only after a word is used loosely twice; here the meaning mattered at once, so Claude stated it in the reply instead of writing a term. Check whether that is the right behaviour.
3. **Cancelling a probe** has no entry in the permission table (4.5 lists only "cancel a running test or survey"). Claude treated it as free.
4. **One idea, one question.** Claude's idea 2 held two questions (specificity for Braak stage, and association with other measures). The minimal-graph rule of Kea 1.x (one idea per page) should apply to ideas too, and Claude should split before probing.
5. **Existing controls can be weaker than they look.** Trajectories' `r-donor-order` already reports "above the shuffle", but that shuffle permutes stages against a fixed PIT. Mark's control rebuilds PIT from shuffled labels, which is a different and stronger test. A Kea2 Claude must say which of the two a result used; the word "shuffle" alone hides it.
