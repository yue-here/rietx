# How established practice governs the tuned constants of a search

Surveyed 2026-11-29 for WP-2238, on the draft clause "A search heuristic closes on a benchmark"
(`docs/milestones/generality.md`, § The rule, lines 169-209 on branch `wp2238-search-heuristics`).

Marks. (Read: source) means the passage was read this session, in the paper, manual or page named.
(Read: abstract) means only the abstract or a search summary of it. (Recall, not checked) means
from memory; treat it as a lead, not a citation. Nothing here is invented: where a number or a
default could not be read, the text says so.

## 1. Crystallographic search programs

### Indexing

- **Exhaustiveness is the property the field classifies programs by.** ITC Vol. H ch. 3.4
  (Altomare, Cuocci, Moliterni & Rizzi) Table 3.4.3 marks each strategy exhaustive, semi-exhaustive
  or not: successive dichotomy (DICVOL) yes, index heuristics (TREOR) semi, Monte Carlo and genetic
  algorithms no (Read: ITC H ch. 3.4, Table 3.4.3, Zotero ZZ9TPCSA).
- **"Exhaustive" always means "within the input limits".** Boultif & Louër (2004, *J. Appl. Cryst.*
  37, 724) p. 2: "the search of solutions is carried out systematically within the solution space
  defined by the input parameter limits … if no solution is found within the input parameter limits
  … the information can be used to extend the input limits on parameters without re-investigating
  the already scanned volume space." p. 5: "the search is exhaustive within the selected input
  limits." (Read: Zotero I2VA3ZAB.)
- **DICVOL04's defaults and how they were justified.** Maximum axis 25 Å, maximum volume 2500 Å³,
  β ≤ 130°, Cu Kα1, absolute 2θ error 0.03°, plus a user-set minimum figure of merit M_N and a
  tolerance for unindexed lines (Boultif & Louër 2004, p. 5) (Read). The evidence offered is a test
  set: NBS Monograph 25 §20 (71 patterns across five crystal systems), 29 triclinic patterns from
  the same monograph series, a set of the authors' own data, and the "difficult" cases of Neumann
  (2003, 24 sets) and Coelho (2003, 12 sets), "unless it is specified, the default values were used"
  (pp. 7-8) (Read). The conclusion conditions success on the user's choices: "the success rate is
  high, provided that … the user's decisions about input limits on cell parameters and volume, on
  the absolute error(s) of peak positions and the minimum accepted FoM are correctly estimated"
  (p. 9) (Read).
- **Defaults are not meant for hard cases.** Answering Neumann's report that DICVOL91 failed 13 of
  24 sets, Boultif & Louër say the author "clearly used the default values in the input file …,
  which is not correct practice for expected difficult cases"; indigo needed β_max raised from 125°
  to 135° (p. 8) (Read).
- **A filter is named as able to lose the answer.** Of the unindexed-line tolerance: "a successful
  indexing should not mask the risk of missing the correct solution if too many unindexed lines are
  tolerated" (p. 4). Of the figure of merit: it "acts as an additional filter … one must always be
  aware that changing the input limits can orient differently the progress of the search" (p. 9)
  (Read).
- **An early stop was removed.** DICVOL06: "When a solution is found in a 400 Å³ shell of volume,
  the exhaustive search is extended to the whole domain" (ITC H §3.4.4.2(c)) (Read). The text
  implies earlier versions stopped at the first shell holding a solution; the earlier behaviour
  itself was not read.
- **An automatic retry ladder.** N-TREOR09 in EXPO: "If the default indexing process fails, the
  unit-cell search is automatically repeated by changing some default choices, e.g., increasing the
  tolerance value"; if still none, Miller-index limits are raised and tolerances halved "to avoid
  the generation of wrong large unit cells" (ITC H §3.4.4.2) (Read).
- **Acceptance thresholds are rules of thumb, stated as such.** M20 > 10 with at most two unindexed
  lines below Q20 is "physically reasonable (de Wolff, 1968; Werner, 2002). This rule is often valid,
  but exceptions occur"; twenty lines is "a compromise (coming from experience)" (ITC H §3.4.2.1).
  For TREOR90, "M20 > 10 and no more than one unindexed line" (§3.4.4.1) (Read). De Wolff (1968) and
  Smith & Snyder (1979) themselves were not read this session (Smith & Snyder is in Zotero,
  J9E3EMAM).
- **What practice tells users to check.** Confirm a cell by a structure solution, or at least a
  Pawley or Le Bail fit (Bergmann, Le Bail, Shirley & Zlokazov 2004, *Z. Kristallogr.* 219, 783,
  p. 789); "there is no absolute criterion to validate an indexing result, except a subsequent
  successful ab initio structure determination" (Boultif & Louër 2004, p. 4); and "the chances of
  success remain greatly increased by trying as many different indexing programs as possible"
  (Bergmann et al. 2004, Conclusion; ITC H §3.4.5 says the same) (Read).

### Indexing benchmarks and round robins

- **Bethanechol chloride benchmarks** (Bergmann et al. 2004). Two ICDD entries, sets A-F (raw;
  I ≥ 5 % Imax; zero-corrected; both; two easier sets), each program run in a *default* and a
  *manual* mode. Scores: +1 correct cell first by FoM, 0 found among the first ten, -1 not found
  (Table 5). The default mode is scored separately because a +1 there "means that the program may
  well produce good results in inexperienced hands". The authors warn: "different benchmarks that
  presented other problems (e.g. flat cell = dominant zone) would have revealed different
  strengths, so these results should not be taken as providing an absolute rank order"; the
  classification is "specific to multiple data sets of one particular compound" (Read: Zotero
  CSGZVXR2). The project's own reading is in `docs/practice.md`, "Which lines an indexing search is
  given".
- **SDPD Round Robin 2 (2002)**, Le Bail & Cranswick: an indexing step on 8 patterns, then
  structure solution on 3. Six participants proposed cells; two structure answers came back, for
  samples 1 and 2; "statistics cannot seriously be deduced" from two contributions (Read:
  cristal.org/sdpdrr2/results and arXiv cond-mat/0301622 abstract). SDPDRR-1 (1998) gave the cells,
  so did not test indexing; four participants, none solved the inorganic target (Read: search
  summary of cristal.org/SDPDRR). SDPDRR-3 reported in *Powder Diffr.* 2009 (Read: search summary;
  not opened).
- **Test sets inside method papers**: NBS Monograph 25 patterns, Neumann (2003) and Coelho (2003)
  "difficult" sets (all used by Boultif & Louër 2004) (Read).

### Direct-space structure solution

- **DASH: success rate is the field's measure, and its defaults were tuned with a held-out split.**
  Kabova, Cole, Korb, López-Ibáñez, Williams & Shankland (2017, *J. Appl. Cryst.* 50, 1411) (Read:
  CentAUR reprint):
  - Success rate = "the number of SA runs that locate the global minimum, divided by the total
    number of SA runs performed" (footnote 1).
  - DASH's SA defaults (cooling rate CR = 0.02, N1 = 20, N2 = 25) had "remained unchanged" since
    1999. Their earlier study had varied T0 and CR "only against a single powder X-ray diffraction
    dataset" (Shankland et al. 2002) (p. 1411).
  - 101 structures, split into a 40-structure **training** set used by irace and a 61-structure
    **test** set "unseen by irace … used to independently validate" the tuned values (p. 1412-1413).
    Composition chosen by degrees of freedom (6-49 DoF), lab and synchrotron data, common space
    groups.
  - A run was "solved" on its χ² and "further confirmed by comparison of coordinates with the
    reference crystal structure"; four without a deposited reference were accepted on
    χ²_profile/χ²_Pawley "typically 2 < … < 10" (p. 1414).
  - Unsolved after 50, then 100 more, then 500 longer runs → "considered to have a 0% success rate"
    (p. 1414).
  - They report solution *quality* too: with the tuned values the answer was "always at least as
    good" and, for complex cases, better (RMSD to reference 0.296 → 0.075 Å for A40) (p. 1417).
  - The tuning cost 1315 CPU days (p. 1414). The output is a table of runs and moves recommended by
    DoF band: 50 runs below 14 DoF up to 500 runs of 5×10⁷ moves above 27 (Table 10).
- **DASH's 2005 survey** (Florence, Shankland et al. 2005, *J. Appl. Cryst.* 38, 249): 35 molecular
  structures redetermined from lab capillary data (Read: abstract via search). Per-structure
  success rates not read (IUCr page refused the fetch).
- **FOX** (Favre-Nicolin & Černý 2002): the manual says "Normally you should *always* use the
  *multiple runs* mode, in order to obtain several solutions", to "have a better feeling about
  whether you have found the actual global minimum", and "if you find repeatedly the same solution,
  then that should be it". Parallel tempering is "highly recommended"; temperature defaults should
  not be changed. Trials per run are left to the user, with examples: 50 000 for PbSO4, 10⁶ for
  cimetidine, 10⁷ "for more complex structure" (Read: objcryst-fox.readthedocs.io,
  manual-algorithms). Command line: `-n` trials per run, default 1 000 000; `--nbrun` runs (Read:
  search summary of the Debian man page).
- **TOPAS, GSAS-II, EXPO.** TOPAS's simulated annealing (Coelho 2000, *J. Appl. Cryst.* 33, 899)
  with an automatic temperature (`auto_t`) and restarts (Recall, not checked). GSAS-II's MC/SA
  tutorial runs several cycles and compares the best (Recall, not checked). EXPO2013's simulated
  annealing with multiple runs (Recall, not checked).
- **Crystal structure prediction blind tests** (CCDC; seventh: Hunnisett, Nyman et al. 2024,
  *Acta Cryst. B* 80, 517). The seventh test "followed a two-phase process to reflect the two main
  components of CSP methodology: structure generation and structure ranking", published as separate
  reports. The generation phase asked "whether the experimental crystal structures had been
  generated"; ranking data "were not considered in the assessment of successful structure
  predictions" (Read: UCL eprint, introduction). Search completeness was assessed by overlap between groups'
  structure sets, which "is still strikingly small" (§4.9 and the conclusions) (Read). The third test's analysis
  (van Eijck 2005) found that "the structures produced by one CSP method were in general not found
  by the other participants" (Read, as quoted in the introduction).

### How a crystallographic search reports that it stopped short

- DICVOL reports that no solution was found within the input limits, which tells the user the
  scanned region (Boultif & Louër 2004, p. 2) (Read).
- FOX and DASH report the best χ² per run; the user reads completeness from how many runs reached
  the same minimum (FOX manual, Read; Kabova et al. 2017 success-rate definition, Read).
- No crystallographic program surveyed reports a count of candidates discarded by a cap. Not
  checked beyond the documents above.

## 2. Search heuristics in neighbouring fields

- **Algorithm configuration (SMAC, irace, ParamILS).** Eggensperger, Lindauer & Hutter (2019,
  *JAIR* 64, 861) (Read: arXiv 1705.06058 v4 PDF):
  - Step 2 of their protocol: "Split your instances into a training and test instances … used to
    safeguard against over-tuning effects"; step 9: evaluate default and tuned configuration "on the
    test instances, to obtain an unbiased estimate of generalization performance" (§2.2).
  - "we cannot select the configuration that performs best on the test set, because that would
    amount to peeking at our test data" (§5.1).
  - Pitfall 1: a tuner trusting the solver's own output found Glucose configurations that looked
    faster and returned wrong answers; best practice is a wrapper that checks every returned
    solution (§3.1).
  - Pitfall 5, over-tuning to random seeds: evaluate over many seeds; "If a configuration's
    performance does not even generalize well to new random seeds, we expect it to also not
    generalize well to new instances" (§4.1).
  - Pitfall 6, over-tuning to training instances: training sets "typically hundreds to thousands of
    instances"; for heterogeneous sets, a tuned configuration can be worse than the default on the
    whole set (§2.1, §4.2). Train/test rank correlation 0.99 on one benchmark, 0.15 on another.
  - §5.7: "Parameters should never be part of the configuration space if they change the semantics
    of the problem to be solved; e.g., do not tune … parameters that control whether a run is
    counted as successful (such as the allowed optimality gap in an optimization setting)."
  - ParamILS (Hutter, Hoos, Leyton-Brown & Stützle 2009, *JAIR* 36, 267), SMAC (Hutter, Hoos &
    Leyton-Brown 2011, LION 5), irace (López-Ibáñez et al. 2016, *Oper. Res. Perspect.* 3, 43)
    (Recall, not checked; irace's use for DASH is Read in Kabova et al. 2017).
- **MIP benchmark libraries.** MIPLIB 2017 (Gleixner et al. 2021, *Math. Prog. Comp.* 13, 443)
  (Read: optimization-online preprint):
  - Two sets: a 1065-instance *collection* and a 240-instance *benchmark set*, chosen by a MIP over
    instance-feature clusters for "diversity and balancedness", with instances grouped by *model
    group* (one underlying model or submission) and at most five per model group in the collection,
    stricter in the benchmark set (§3.4, §5).
  - A benchmark instance must be solved by at least one solver within four hours (B.1) and not be
    too easy (B.2) (§5.1).
  - Performance data were used "to avoid unintentionally and unconsciously introducing a bias both
    towards instances of a particular difficulty and towards any of the solvers" (§5.6).
  - The benchmark set's average "is not a suitable criterion to decide which MIP solver to use in a
    particular application scenario" (§1).
- **SAT competition.** Output must be `s SATISFIABLE`, `s UNSATISFIABLE`, or `s UNKNOWN`, the last
  "in any other case, i.e. when the solver is not able to tell anything about the formula" (Read:
  satcompetition.github.io/2024/output.html). A solver "will be disqualified if the solver produces
  a wrong answer"; models and (Main track) UNSAT proofs are required and checked; each Main-track
  team submits 20 new benchmarks "not seen in previous competitions" (Read:
  satcompetition.github.io/2024/rules.html). Scoring of timeouts is PAR-2 in recent years (Recall,
  not checked).
- **Metaheuristics critique.** Hooker (1995, *J. Heuristics* 1, 33) (Read: UBC mirror PDF): how much
  tuning is legitimate "recurs, with no answer in sight"; benchmark problems carry a selection bias
  ("problems that existing algorithms are adept at solving therefore have a selective advantage";
  "The tail wags the dog as problems begin to design algorithms"); "it is unclear that we would even
  be able to recognize a representative problem set". His remedy is controlled experiments on
  generated instances that vary the factors thought to matter, with parameter settings as factors.
- **Benchmarking practice surveys.** Bartz-Beielstein et al. (2020, arXiv 2007.03488) (Read):
  problem sets should be "continually updated to prevent the over-tuning of algorithms" (§3);
  fixed-budget and fixed-target views, and "users of fixed-target measures need to define how they
  treat such non-successful runs" (§5); Expected Running Time (ERT, total budget over number of
  successes) is "the gold standard" in continuous optimisation, PAR10 in SAT and TSP (§5.1). COCO
  (Hansen et al., *Optim. Methods Softw.* 36, 114) measures cost in function evaluations to reach
  targets, not seconds (Read: search summary of arXiv 1603.08785; paper not opened).
- **Johnson (2002)**, "A theoretician's guide to the experimental analysis of algorithms", DIMACS
  series: lists Pitfalls and Suggestions, including reporting tuning effort and per-instance results
  (Recall, not checked; the PDF could not be fetched). **McGeoch (2012)**, *A Guide to Experimental
  Algorithmics*, Cambridge UP (Recall, not checked).
- **Docking.** AutoDock Vina: `exhaustiveness` sets "the amount of computational effort", default
  8; "Vina will occasionally not find the correct pose with the default parameters"; 32 "will give
  a more consistent docking result" (Read: autodock-vina.readthedocs.io, docking_basic). Trott &
  Olson (2010, *J. Comput. Chem.* 31, 455) tuned the scoring function on one set and tested
  pose prediction on another (Recall, not checked; PMC refused the fetch). CASF (Su et al. 2019)
  scores "docking power" (finding the native pose among decoys) separately from "scoring power"
  and "screening power" (Read: search summaries only).
- **Protein structure prediction (CASP).** Blind: targets are structures not yet public, assessed
  by independent assessors (Recall, not checked).
- **Machine translation.** Stahlberg & Byrne (2019, EMNLP, "On NMT search errors and model errors")
  separate *search errors* (the decoder misses the model's best-scoring output) from *model errors*
  (the model's best output is wrong), using an exact search as reference. Beam search missed the
  global best score for over half the sentences, even at beam 100 (Read: abstract).

## 3. Benchmark overfitting and its controls

Practice converges on six controls:

1. **Disjoint training and test instances**, test set untouched during tuning (Eggensperger et al.
   2019 §2.2, §5.1; Kabova et al. 2017's 40/61 split) (Read).
2. **Many seeds for a randomised search**, per instance (Eggensperger et al. §4.1; Kabova et al.'s
   success rate is per-run) (Read).
3. **Diversity by group, not by file**: MIPLIB's model groups and per-group caps (Read). This is the
   same idea as the rietx "family".
4. **Check every answer against ground truth** during tuning (Eggensperger et al. §3.1; SAT
   disqualification) (Read).
5. **Refresh the benchmark** (Bartz-Beielstein et al. §3; SAT's 20 new instances per team) (Read).
6. **Controlled synthetic instances** that vary the factor a parameter depends on (Hooker 1995)
   (Read).

Per-instance reporting: Bergmann et al. (2004) Table 5 and Kabova et al. (2017) Tables 7-8 report
per data set (Read). Reporting a benchmark average alone is warned against (MIPLIB §1, Read).

## 4. Anytime and incomplete search

- **A stop on a limit is a reported status, never a silent one.** Gurobi: `TIME_LIMIT`,
  `NODE_LIMIT`, `SOLUTION_LIMIT`, `ITERATION_LIMIT` are distinct from `OPTIMAL` (Read:
  docs.gurobi.com, status codes). SAT: `UNKNOWN` (Read). DICVOL: no solution within the stated
  limits (Read).
- **Completeness is stated relative to a tolerance, which is part of the status's meaning.**
  Gurobi's `MIPGap` (default 1e-4): the solver "will terminate (with an optimal result) when the gap
  between the lower and upper objective bound is less than" it (Read: Gurobi parameter reference).
  Eggensperger et al. §5.7 forbid tuning exactly that tolerance (Read).
- **A pool cap states its guarantee.** Gurobi `PoolSolutions` defaults to 10. Only
  `PoolSearchMode = 2` finds "the n best solutions"; mode 1 gives "no guarantees about the quality
  of the extra solutions" (Read).
- **Stochastic search has no completeness status.** Its practice is repeat runs: FOX's "find
  repeatedly the same solution", DASH's success rate (Read). Global deterministic solvers (BARON)
  report a bound (Recall, not checked).
- Anytime algorithms are characterised by a quality-versus-time profile (Zilberstein 1996, *AI
  Magazine* 17(3), 73) (Recall, not checked); Bartz-Beielstein et al. §5 read the same as
  "anytime behaviour … an entire curve" (Read).

## 5. The line between "shapes the search" and "decides the answer"

Three fields draw it explicitly.

- Algorithm configuration: parameters that "control whether a run is counted as successful" are
  excluded from tuning (Eggensperger et al. 2019 §5.7) (Read).
- Crystal structure prediction: generation and ranking assessed in separate phases (seventh blind
  test, 2024) (Read).
- Machine translation: search error versus model error, measured against exact search (Stahlberg &
  Byrne 2019) (Read: abstract).

On parameters that discard candidates:

- Beam width can lose the best-scoring answer often, and widening it does not fix it (Stahlberg &
  Byrne 2019) (Read: abstract).
- A pool cap is accepted when its guarantee is stated (Gurobi `PoolSearchMode`) (Read).
- An acceptance tolerance or a figure-of-merit floor is named as able to lose the true cell
  (Boultif & Louër 2004) (Read).
- In crystallographic round robins, the benchmark scores the shortlist position: first, in the top
  ten, or absent (Bergmann et al. 2004) (Read). So a shortlist cap is measured by whether the true
  answer is inside it.
- Exact pruning by a bound is safe in branch and bound; a heuristic node or candidate limit is
  reported as a limit status (Recall for the first half; Gurobi status Read for the second).

## 6. The draft compared with practice

### Where it agrees

- **Known answers, success rate and cost** (condition 2): this is the measure DASH's own tuning
  used (Kabova et al. 2017), and the one optimisation benchmarking uses (ERT, PAR10).
- **Report each stop** (condition 1): Gurobi limit statuses, SAT's `UNKNOWN`, DICVOL's
  "within the input limits". Practice never lets a limit stop read as complete.
- **Name the override** (condition 3): every program surveyed exposes these settings. Boultif &
  Louër call running defaults on a hard case incorrect practice. Vina documents when to raise
  `exhaustiveness`.
- **Excluding discards, top-N, dedup and acceptance tolerances**: matches Eggensperger et al. §5.7,
  the CSP blind tests' split, the search-error/model-error split, and Boultif & Louër's warning on
  the unindexed-line tolerance.
- **Families counted by what differs** matches MIPLIB's model groups.

### Where it departs or is missing something

1. **No held-out instances.** Condition 2 asks for "a benchmark with known answers" and does not
   ask whether the value was chosen on it. Practice separates tuning instances from test instances
   and reports on the test set (Eggensperger et al. §2.2, §5.1; Kabova et al.'s 40/61). The draft's
   sentence "Condition 1 contains a benchmark's overfit" substitutes a report for a measurement.
   Telling a user their search stopped does not measure how often the tuned value costs an answer
   on data unlike the corpus.
2. **Seeds.** "How often the known answer is found" is undefined for a randomised search: across
   instances or across runs? Practice measures over many seeds per instance (Eggensperger et al.
   §4.1; DASH's per-run success rate).
3. **Schedules and run counts have nothing to "fire".** Condition 1 assumes a discrete stop.
   A cooling rate or a move count never fires, yet it can lose the answer while every run ends
   normally. Practice's completeness signal for stochastic search is reproduction: how many of n
   runs reached the best minimum (FOX manual; DASH). The draft's test ("could it lose the true
   answer while the search reads complete?") puts a schedule on the heuristic side only if the
   search reports this reproduction count.
4. **A visiting order is not neutral when the search stops on first acceptance.** With an early
   stop, order decides which candidate is returned. DICVOL06 removed exactly this early stop: after
   a first solution in a 400 Å³ shell it now scans the whole domain (ITC H §3.4.4.2(c)). The draft
   lists "a visiting order" as a heuristic without this condition.
5. **A cap the benchmark never reaches measures nothing.** For a cap, condition 2 measures "how
   often the cap fires on the benchmark". If it fires zero times, the row has no evidence. The
   project's sibling clause for solver constants already requires a synthetic case that reaches the
   constant. Hooker (1995) argues for such controlled instances.
6. **Time budgets depend on the machine.** The draft treats "a time or evaluation budget" alike.
   COCO measures cost in evaluations so results transfer; a wall-clock success rate moves with
   hardware and load. The project's own rule calls a wall-clock budget a runaway guard.
7. **Cost must count failures.** "At what cost" needs a stated aggregate. Practice uses ERT (total
   budget over successes) or PAR10, and requires saying how unsuccessful runs count
   (Bartz-Beielstein et al. §5).
8. **Answer quality, not only hit rate.** Kabova et al. checked that the tuned SA's answers were at
   least as close to the reference (RMSD). A search constant can change which local minimum
   refinement starts from.
9. **One compound is one family.** Bergmann et al. say their bethanechol benchmark ranks programs
   only "with respect to this specific example". rietx's graded indexing benchmark is bethanechol.
   Under the draft's own family rule its many data sets count as one family.

### Unsettled or not found

- Who approves a search default. No field surveyed assigns that to a named role. MIPLIB used a
  committee and SAT uses organisers, which concern benchmarks rather than defaults. Nothing found
  that bears on the judge-versus-maintainer split.
- How many instances suffice. Eggensperger et al. say hundreds to thousands for configuration;
  crystallographic tuning used 101 (DASH) and round robins used one compound or a handful. Practice
  in crystallography accepts far smaller sets than optimisation does.
- Whether a cap must report a count of what it cut. Gurobi reports a status, not a count; DICVOL
  reports the limits. No program surveyed reports a count of discarded candidates. The draft's
  count requirement goes beyond practice, and nothing argues against it.

## Sources

- Altomare, A., Cuocci, C., Moliterni, A. & Rizzi, R. ITC Vol. H, ch. 3.4, "Indexing a powder
  diffraction pattern", DOI 10.1107/97809553602060000949. Zotero ZZ9TPCSA. Read.
- Bartz-Beielstein, T. et al. (2020). Benchmarking in optimization: best practice and open issues.
  arXiv 2007.03488. Read.
- Bergmann, J., Le Bail, A., Shirley, R. & Zlokazov, V. (2004). *Z. Kristallogr.* 219, 783-790.
  Zotero CSGZVXR2. Read.
- Boultif, A. & Louër, D. (2004). *J. Appl. Cryst.* 37, 724-731. Zotero I2VA3ZAB. Read.
- Eggensperger, K., Lindauer, M. & Hutter, F. (2019). *JAIR* 64, 861-893; arXiv 1705.06058. Read.
- FOX manual, objcryst-fox.readthedocs.io/en/latest/manual-algorithms.html. Read.
- Gleixner, A. et al. (2021). MIPLIB 2017. *Math. Prog. Comp.* 13, 443-490;
  optimization-online.org/wp-content/uploads/2019/07/7285.pdf. Read.
- Gurobi Optimizer reference: status codes; parameters (MIPGap, PoolSolutions, PoolSearchMode),
  docs.gurobi.com. Read.
- Hooker, J. N. (1995). Testing heuristics: we have it all wrong. *J. Heuristics* 1, 33-42. Read.
- Hunnisett, L. M., Nyman, J. et al. (2024). The seventh blind test of crystal structure
  prediction: structure generation methods. *Acta Cryst. B* 80, 517-547; UCL eprint 10198614. Read.
- Kabova, E. A., Cole, J. C., Korb, O., López-Ibáñez, M., Williams, A. C. & Shankland, K. (2017).
  *J. Appl. Cryst.* 50, 1411-1420; centaur.reading.ac.uk/72695. Read.
- Le Bail, A. & Cranswick, L. M. D. SDPD Round Robin 2, cristal.org/sdpdrr2/results; arXiv
  cond-mat/0301622. Read (results page; abstract).
- SAT Competition 2024 rules and output format, satcompetition.github.io/2024. Read.
- Stahlberg, F. & Byrne, B. (2019). EMNLP-IJCNLP, 3356-3362, DOI 10.18653/v1/D19-1331. Read:
  abstract.
- AutoDock Vina documentation, autodock-vina.readthedocs.io/en/latest/docking_basic.html. Read.
- Florence, A. J., Shankland, N., Shankland, K. et al. (2005). *J. Appl. Cryst.* 38, 249-259.
  Read: abstract only.
- Recall, not checked: Coelho (2000) *J. Appl. Cryst.* 33, 899; Hansen et al. COCO, *Optim. Methods
  Softw.* 36, 114; Hutter et al. (2009) *JAIR* 36, 267; Hutter et al. (2011) LION 5; Johnson (2002)
  DIMACS; López-Ibáñez et al. (2016) *Oper. Res. Perspect.* 3, 43; McGeoch (2012) Cambridge UP;
  Su et al. (2019) CASF-2016; Trott & Olson (2010) *J. Comput. Chem.* 31, 455; Zilberstein (1996)
  *AI Magazine* 17(3), 73.
