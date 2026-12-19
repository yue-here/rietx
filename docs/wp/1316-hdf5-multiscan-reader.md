# WP-1316 — a NeXus/HDF5 multi-scan reader, behind an extra

Milestone: unscheduled · Status: 🔄 2026-12-18 — the Poisson self-check (#1618 item 1) in PR #2356, thresholds approved; #1618's other items remain
Track: One file, many patterns
Depends on: —
Priority: P3 2026-09-23 — a reader nobody is waiting for; the reel exports as files

## Goal

`read_pattern` opens a NeXus/HDF5 file (`.nxs`/`.h5`) — typically an in-situ
reel, one 2-D block of N patterns against a shared 1-D axis — as N scans
under the existing `scan=`/`ScanInfo` idiom, behind a `rietx[hdf5]` extra,
with the axis and σ policies reused verbatim from `io/CLAUDE.md`. No new σ
machinery, no new axis rule.

## Context

From issue #135.

**Dispatch is first and structural**: the HDF5 magic
`\x89HDF\r\n\x1a\n` at offset 0. Today `.nxs` is refused by `looks_binary`
at the `xy` catch-all — unreadable by this build; h5py is not a dependency.

**Authority tiers, cheapest first.** NeXus application definitions
(NXsxrd/NXmonopd) and `NXdata` with `@signal`/`@axes` where declared are the
structural, trusted tier — a schema-named `@axes` cannot disagree with
itself. Attribute-less HDF5 falls back to axis-discovery heuristics **plus
`PATTERN_X_AXIS_ASSUMED`**, because that is inference. The three-way axis
rule applies unchanged: recognisably 2θ reads silently; recognisably
something else (a Q axis, an ω rocking curve, a φ pole-figure ring) raises
naming what the file holds; unrecognisable reads as 2θ and says so.

**A private prototype establishes the rules and is ported, not copied**
(`probe_nexus`, maintainer-local): walk with `h5py.visititems` for a 1-D
numeric dataset whose length matches a block dimension, strictly monotonic,
with a plausible 2θ span (0 ≤ x0 < 180, x1 ≤ 180, span > 5°) or Q span
(0 ≤ x0 < 30, x1 ≤ 30, span > 1 Å⁻¹); the matching axis length picks the
block orientation. These discriminators are also what reject the ML trap — a
naive "2-D and big enough" test would swallow 1290 256×256 weight matrices.
A Poisson self-check (adjacent-channel difference std ≈ √(2·mean); measured
0.39 against ~13 on a simulated file) flags synthetic data — **at most a
diagnostic, never a refusal**.

**σ tiers, reused verbatim**: explicit `errors`/`NXdata@uncertainties` when
present (structural, trusted); Poisson √max(y,1) for a counts block;
**withheld with `PATTERN_INTENSITY_SCALED`** where the block is a rate or
the scale cannot be verified. Plus `ScanInfo` per row, `scan=` selection,
a read naming no scan refused with the scans listed (`require_scan`; was
`PATTERN_MULTISCAN_DEFAULTED` on scan 0 until main's 2026-11-21 ruling), refusals naming the `.nxs` rather
than an h5py exception, and the WP-1110 item-17 rule: a series coordinate is
surfaced on `ScanInfo` only where the format names it, never invented off an
unnamed axis.

**The extra can only add** (the numba precedent in `io/CLAUDE.md`): there is
no `rietx[slow]` that installs fewer formats, so `rietx[hdf5]` pulls h5py
and enables this one format, the base install stays lean, and
`capabilities()` reports the format only when h5py imports. Unlike numba —
required, because the numpy fallback runs the same expressions — there is no
pure-python HDF5 fallback, so h5py gates the format rather than
accelerating a path.

**Fixtures are synthesized, never vendored** (~1290 archive `.nxs`/`.h5`
exist and none may ship): h5py packs the NeXus structure literally — an
`NXdata` group with `@signal`/`@axes`, a small 2-D block, a 1-D 2θ axis,
sharing no constants with the reader — or files come from the NeXus
standard's own examples with licence checked per file. Real-file facts
(block shapes `(3134, 2051)`, `(27, 3590)`; the discriminators; the
counts-vs-synthetic check) go in `tests/data/README.md` without the files.

**The extra is `hdf5`** (the reporter's answer on #135, 2026-10-12, folded
from `### Inherited` on 2026-11-16): it names the dependency (h5py), not the
application definition, since the reader also takes attribute-less HDF5
through axis discovery and `nexus` would describe less than it reads. The
`_about.py` token is `HDF5_EXTRA`.

- The tier of each rule this WP adds ([generality § The rule](../milestones/generality.md#the-rule)):
  the 0°/180° ends of a found 2θ axis are physics (tier 1); the span floors
  (`MIN_TWO_THETA_SPAN_DEG` 5°, `MAX_Q_PER_ANGSTROM` 30, `MIN_Q_SPAN_PER_ANGSTROM`
  1) are new judgement (tier 3), from the maintainer's prototype on the
  archive's ~1290 HDF5 files (issue #135), one family by lab. They decide
  which dataset the **search** tier takes as the axis — never a declared one —
  and every reading they admit carries `PATTERN_X_AXIS_ASSUMED`; a found axis
  that fits Q but is too narrow for 2θ is refused naming both readings. Among
  declared axes the abscissa is a 2θ name, else the one name the axis rule
  refuses, else an unclassified axis only where nothing else could be one (a
  1-D signal's, or the sole one on a 2-D signal's last dimension, NeXus's
  fastest-varying, tier 3); two unknown axes are refused. No action on the data, no default, no new
  code: the σ tiers and the axis rule are the existing ones.

### Inherited

- **2026-12-19, from the issue triage (#2329, a proposal): read one bank of a Mantid
  `SaveNexusProcessed` workspace as a time-of-flight pattern.** This WP owns the reader
  (`io/formats/hdf5.py`). It builds on PR #2328 (open, Mike's), which reads a declared
  flight-time axis in µs from a standard `NXdata` group with the basis from the signal's
  `@units`; on `main` a flight-time axis is still refused. Such a file stops at one of four
  points: N+1 bin edges against N counts; Mantid's fastest-first `@axes` order; one
  `mantid_workspace_N` entry per bank; and a basis stated by a `distribution` flag on the
  axis rather than a unit. Checked at `46aab583f` (Windows, `[dev]`, h5py) on a synthetic
  file of that layout (values (1, 4610), `axis1` 4611 points in `TOF`, `axis2` 1 point): one
  bank is refused at the first point ("declares 'axis1' (4611 points) as the axis of
  dimension 0 of 'values', which has 1 — the declaration contradicts itself"), three banks
  at the third, the refusal naming the three entries. **Proposed:** bin edges become
  centres, the convention stated and carried in provenance, and the edges kept where given
  so the bin width is exact (the reporter's comment of 2026-12-18); `@axes` read in Mantid's
  order only when the file's structure says it is a Mantid workspace; one bank per call,
  several with none named refused listing them; `distribution="1"` a declared density
  basis, `"0"` counts, neither left unknown. Instrument parameters and raw event data stay
  out (#618, #1447, #1446), and the layout is read from the NeXus documentation and the
  files, never Mantid's source. **Who decides:** the several-bank refusal is DESIGN-RULES
  Rule 1's multi-scan form, already ruled; the rest are time-of-flight calls, Mike's
  (rulings 2026-12-09). The acceptance needs a real focused file whose licence lets it be
  vendored, or the synthetic arm with the real file's facts in `tests/data/README.md`; the
  issue names a focused HRPD file but not its source. Waits on PR #2328's merge.

- **2026-12-17, from [2374](2374-the-agent-written-tests-measured.md) (the planted-error
  measurement of the agent-written tests): the HDF5 reader of PR #1607 has two results no
  fast test checks, and two messages.** WP-2374 planted small errors, one at a time, in the
  lines PR #1607 wrote and ran every fast test that executes each line. Each error below
  changes a result or a message, and no test fails. These are missing tests: no defect was
  found in the code. The judge's reading of each, and the test that would catch it, are in
  `2374-measure/rulings/rulings-*.json` under the fault id. Line numbers are those of
  `4e4e190eb`. Checked on main at `28b7054f2` (2026-12-17): every faulted line is still
  there and none is caught by a test changed since (how: WP-2374's handover entry of that
  date).
  - `_span` (`io/formats/hdf5.py`, 1607-04, -05): which found axis the search accepts as 2θ.
    The test is a span over 5°. `hi + lo` for `hi - lo` passes, because the one narrow-span
    test uses 0.5 to 3.0, whose sum is under 5 too. An undeclared file whose axis runs from
    10 to 12 is then read as 2θ, where it should be refused as "Q or a narrow 2θ window".
    Missing: a bare block with `linspace(10, 12)` asserting the refusal; and a block with a
    2θ axis and a short 1-D line `linspace(0.6, 1.2)`, asserting it reads.
  - Message text (1607-02, -03). The singular in the `two_theta_indices` refusal, and the
    scan numbers in the out-of-range `scan=` refusal on the three-scan reel ("numbered 0 to
    2").

- **2026-12-02, from the issue triage (#1618): the follow-ups to the first slice, PR
  #1607.** Mike's issue lists seven pieces the slice leaves: the Poisson self-check as a
  diagnostic (this WP's third task; a new code with an audit row), a reader option naming
  one of several `NXdata` groups, a rate's σ from `NXmonitor` or a counting time, the
  wavelength and other series coordinates as metadata, a time-of-flight axis with a
  declared unit, the legacy `@axis=N` attribute, and a count over real archive reels.
  PR #1607 keeps this WP 🔄 and its status line names #1618. Checked against the tree at
  `e63ea4931`: `src/rietx/io/formats/` holds no HDF5 reader yet, so nothing can start
  before #1607 merges.
  *Unblocked 2026-12-13:* #1607 merged as `d8f4ad502`, so all seven items can start.

- **2026-11-17, from the issue triage round (issue #1446).** Decided
  2026-11-16 by the maintainer: raw time-of-flight reduction (per-pixel event
  or histogram NeXus, vanadium, empty can, grouping) is out of scope. WP-2146
  carries the named refusal of a raw `.nxs` and the "focus with Mantid" how-to.
  When this reader lands, a raw spallation run must still be refused by that
  message. Recognising one needs the NeXus structure (an `NXevent_data` group,
  or per-pixel detector data without a focused `NXdata`), which only h5py can
  read, so the distinction lives here once h5py is present.

## Non-goals

- **Not detector-image HDF** — an `NXdetector` frame stack is not a profile
  (the `.brml` `RecordedRawDataView` precedent).
- **Not general HDF5 ingestion** — the span discriminators are the fence.
- **Not Q → 2θ conversion** — needs a wavelength the reader must not assume;
  a recognisable Q axis raises, naming it.
- **Not NXcanSAS, not writing.**
- **Stays local to the maintainer's catalogue**: series assembly, the
  synthetic-suspect campaign flag, ramp subsampling.

## Tasks

- [x] The extra: `[hdf5]` in `pyproject.toml`, soft import, `capabilities()`
      formats arm gated on the import; the format token spelled in
      `_about.py`.
- [x] The reader: magic dispatch, tiered axis authority, block orientation,
      `scan=`/`ScanInfo`/`require_scan`, refusals naming the
      file.
- [x] σ tiers.
- [x] The Poisson self-check as a diagnostic.
- [x] Synthetic fixtures + `test_readers_robust.py` arm + the README facts
      row; skill row and manual line.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_reader_hdf5.py tests/test_readers_robust.py tests/test_capabilities.py   # first module is new, this WP's
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The bar: with h5py absent the build imports, refuses the format by name and
reports it unavailable; with it, the declared-`@axes` fixture reads
silently, the bare-HDF5 fixture reads with `PATTERN_X_AXIS_ASSUMED`, a Q-axis fixture raises naming Q, and a 256×256 matrix is
refused.

The shipping PR carries `Closes #135`.

## References

- Issue #135 — the design, the prototype's rules, the archive facts.
- The NeXus format standard (NXdata, NXmonopd) — https://www.nexusformat.org.
- `src/rietx/io/CLAUDE.md` — the σ tiers, the axis rule, the extra
  precedent; WP-1110 item 17.

## Handover log

- **2026-12-18** — the Poisson self-check (task 4, #1618 item 1), PR #2356 (two ghostshift
  runners from 2026-12-17, the second on Windows after the first paused). The HDF5 reader now warns when a
  scan of whole numbers has far less point-to-point noise than real counts carry. A simulated
  pattern rounded to integers used to read silently as counts, with Poisson σ, and a fit to it
  gave a χ² that meant nothing. Now `PATTERN_SUB_POISSON` says so and keeps the values and σ.
  The check is not proof either way: a noise-free pattern with no background, or one crowded
  with peaks, reads as noisy, and a scan smoothed over three points passes. The maintainer
  approved its two thresholds on 2026-12-18 (the ruling closes this entry).
  - *Done:* `_sub_poisson` in `io/formats/hdf5.py`. The noise is DER_SNR's (Stoehr et al. 2008):
    the median of |2yᵢ − yᵢ₋₂ − yᵢ₊₂| over its Poisson standard deviation √(4yᵢ + yᵢ₋₂ + yᵢ₊₂),
    divided by the half-normal median 0.6745, so raw counts read about 1 and a noise-free scan
    0. It runs only on a scan read with the Poisson fallback (no errors dataset, or one with
    no positive entry, and every value whole), and only with at least 100 stencil points whose
    variance is above zero. Below 0.25 it appends a warning whose `value` is the ratio. The
    `reel()` test writer now draws Poisson counts (`noise=False` keeps the old noise-free
    block). Help entry, `help_keys.json`, five audit rows, a skill row in all three copies, a
    row in the manual's pattern-files table, the `io/CLAUDE.md` hdf5 row and a release-note
    fragment. Tests: 13 in `test_reader_hdf5.py` (six functions, two parametrised).
  - *Budget:* the hdf5 row was cut to a clause (114 B net) to fit `io/CLAUDE.md`'s byte budget.
  - *Review:* `/code-review high --fix` (first runner, `754ab9c76`) found six; five fixed (an
    errors dataset with no positive entry skipped the check; the null test's two lowest means
    never reached it at 104 points; "1 or more" became "near 1"; the help's floor counted the
    wrong points; the two constants lacked their tag). The sixth was the approval date, which
    is the maintainer's. The second generality pass found the esd claim wrong for scaled
    counts; `b3858506d` fixes it (below).
  - *Measured* (scripts in the first runner's scratch; numbers as they printed). Noise-free:
    the test reel, a broad-peak simulation, and linear and quadratic backgrounds at 10⁴ counts
    all read 0.000. Poisson null: one peak on a flat level, 22 mean counts from 0.02 to 10⁴,
    3000 draws each at 104, 300 and 1000 points (numpy `default_rng(1)`): lowest 0.56. Real
    whole-count patterns read through `read_pattern` with Poisson σ, 26 files under
    `tests/data` (QARR round robin `.prn`/`.rd` 1.01-1.13; PANalytical `.xrdml` 1.15 and
    1.27, SRM 1976a `.xy` 1.05; Rigaku `.ras` 1.05 and `.rasx` 0.96; GSAS `FAP.XRA` 1.51;
    neutrons D1B 0.46, LLB 3T2 0.57): 0.46 to 1.51, so a threshold of 0.5 would fire on D1B.
    These are development data: the value was chosen on them. Misses: no background, sharp
    peaks 12.7, broad 0.51; 400 peaks on a background of 50, 3.4; a 3-point moving average of
    counts 0.45; a 5-point average 0.24; counts scaled by s and rounded read about √s (0.74
    at ½, 0.28 at 1/16, 0 at 1/50). No real HDF5 reel has been measured with this statistic;
    the archive's ~1290 files are the maintainer's.
  - *Generality.* Two passes of the judge. The first, on `754ab9c76`, found the code row weak
    (tier 1 disputed; the help overclaimed), the ratio weak and failing as written (no real
    data; it cited this entry before it existed), and the floor, the half-normal constant and
    the suggestion holding. Its full text was in the first runner's context and was not saved
    when that runner paused; `fd978e12b` answered it with the 26-file and miss measurements
    above. The second pass, on `fd978e12b` merged with main, is pasted below unedited except
    that its `##` headings are bold lines, so this file's sections stay intact.

    **PATTERN_SUB_POISSON (code)**

    **weak.** The case for acting is stronger: the code is a report that changes nothing. But the row's `responds` sentence, the message and the help text all say a fit's esds stop measuring counting error. That is wrong for one of the three readings the message itself names.

    Terms used here:
    - WP-1316 is the NeXus/HDF5 reader work package.
    - Issue #1618 lists that reader's follow-ups.
    - DER_SNR is a noise estimator from astronomy: the median of a second difference taken across every other point.
    - The noise ratio is that estimate divided by the noise Poisson counts of the same size would carry. It is about 1 for raw counts and 0 for a noise-free scan.

    | Question | Author's answer (where) | What I found | Verdict |
    |---|---|---|---|
    | 1. What it decides unasked | Row `evidence`: "raises it on a scan it read as counts with the Poisson sigma (no errors dataset, every value whole) whose noise ratio is under SUB_POISSON_RATIO … It changes nothing: the values and the Poisson sigma are kept." | Confirmed in `hdf5.py` `read_hdf5`/`_sub_poisson`. It also runs where an errors dataset has no positive entry (test `test_an_errors_dataset_with_no_positive_entry_is_checked`). It decides only that a warning prints. It runs in the HDF5 reader alone. The real-fixture test puts .xy, .rasx and .xye data through the same function, so the check does not depend on the format. Extending it to other readers is out of this row's scope. | holds |
    | 2. Kind of ambiguity | `ambiguity=3`. `evidence`: "Whether the scan was simulated, smoothed or interpolated is the file's history." | Agrees. The ratio is computed from the data. Why it is low is a fact about where the file came from. | holds |
    | 3. Case against acting | `grounds`: "The statistic is arithmetic and the package acts on nothing; it reports the number with its meaning (Rule 1, third kind)." | Third-kind test: it reports the ratio in `value` and stops, with σ kept. **Fault in the stated meaning.** `responds` says "quote no chi2, GoF, or esd of a cell, scale or fraction … until the file is known to hold measured counts". The message says "Neither the χ² nor the esds of a fit to it then measure counting error". The help says the same. A whole-pattern fit scales its covariance by χ²_red (`optimize/statistics.normal_covariance`; `chi2_floor` is off for the whole-pattern fit). Counts scaled by s before rounding have a true σ of √s·√y, a uniform factor of √s on the Poisson σ. That factor cancels from every esd, so for scaled counts the esds stand. Only χ² and GoF are off, by a factor of s. The claim holds for a simulated scan (the residual is model error alone) and for a smoothed one (correlated noise makes the esds too small). A refiner who would not want the warning: someone fitting a simulated pattern on purpose. The cost to them is one line. | weak |
    | 4. Case for acting | None quantified. Help: "A fit to such a scan gives a χ² and esds that measure no counting error." | The case is real by arithmetic. With Poisson σ on a noise-free scan, χ²_red falls far below 1. The χ²-scaled esds then report only model misfit, and a user reads them as measurement precision. No fit to a flagged scan is measured in the change: **none given**. | holds on arithmetic, unmeasured |
    | 5. Tier, with source | `tier=1`. `grounds`: "The statistic is arithmetic". Ratio row: "No Rietveld program runs such a check (recall, not searched)". | The Poisson scaling (variance 4yᵢ + yᵢ₋₂ + yᵢ₊₂) is arithmetic. The estimator is not. DER_SNR (Stoehr et al. 2008) is a cited method from outside the seven programs, and its reading depends on the pattern: 12.7 with no background, 3.4 with 400 peaks. So "arithmetic" covers only the scaling. I found no counting-noise check in `docs/practice.md`. The table has two precedents. `PATTERN_INTENSITY_SCALED` is tier 1 with its threshold on its own row. `PATTERN_NET_HAS_BACKGROUND` is tier 3, with its threshold written into the code row (approved 2026-10-24). This row follows the first precedent, and tier 1 is defensible for the act of reporting. The `grounds` wording overstates. | holds for the act; grounds loose |
    | 6. Families | Refers to the threshold row. Tests: `test_a_noise_free_block_of_whole_numbers_is_read_and_reported`, `test_poisson_counts_at_any_level_read_silently`. | See the SUB_POISSON_RATIO section. No real HDF5 file has been put through this statistic. | see below |
    | 7. Record of firing | The code itself, with `value` the ratio. | Confirmed: `where=["sigma"]`, `value=ratio`. Two gaps. Above the threshold the ratio is recorded nowhere. Under the purpose table (which sets each warning's level from what the fit is for), the path "sigma" matches only the `series` purpose's `*`. So under `cell`, `qpa` and `structure` this warning computes to `info`, although `responds` names esds of a cell, scale or fraction. The nine other reader σ codes use the same `where`. I did not trace whether reader diagnostics reach that level computation. | holds, with the gap noted |

    Would change the verdict: `responds`, the message and the help reworded to say that a uniform scale leaves rietx's esds intact and moves only χ² and GoF.

    **PATTERN_SUB_POISSON.suggestion (suggestion)**

    **holds.** Neither side's evidence is strong. Nothing the suggestion says is wrong, it takes no action, and the gaps below are omissions.

    | Question | Author's answer (where) | What I found | Verdict |
    |---|---|---|---|
    | 1. What it decides unasked | `evidence`: "names each reading conditionally, a simulated pattern … and smoothed or interpolated counts …; prescribes neither and takes no action" | Text at `hdf5.py` `_sub_poisson`: "Check where the file came from. Quote no χ², GoF or esd from a fit to a simulated pattern. For counts that were smoothed or interpolated, write the esds … to the NXdata group's errors dataset, which the reader takes as σ." It decides nothing. The claim that the reader takes the errors dataset as σ is confirmed by `test_a_block_with_esds_or_a_rate_is_not_checked`. | holds |
    | 2. Kind of ambiguity | `ambiguity=3` | Agrees. Each step is conditional on the file's history. | holds |
    | 3. Case against acting | none given | Two omissions. (a) The message names a third reading, "scaled down before rounding", which the suggestion leaves out, so "names each reading" is not quite true. (b) It gives only the route of rewriting the HDF5 file. A caller holding someone else's file needs the in-memory route, setting `pattern.sigma` by hand, which `PATTERN_SIGMA_CONSTANT`'s suggestion already names. | minor |
    | 4. Case for acting | n/a | none found | — |
    | 5. Tier, with source | `tier=1` | A conditional pointer with no action. Its one unconditional clause (no χ² or esd from a simulated pattern) is arithmetic. | holds |
    | 6. Families | n/a | n/a | — |
    | 7. Record of firing | the `suggestion=` site count, `value=1` | One site, matching `value=1`. | holds |

    Would change the verdict: an instruction in the text that is wrong for one of the readings. None found.

    **rietx.io.formats.hdf5.SUB_POISSON_RATIO (constant, 0.25)**

    **weak.** The case for this value is better measured than most tier-3 thresholds. It is a warning's threshold, so it goes to the maintainer whatever this verdict says (ruled 2026-11-22, WP-2238); I do not recommend writing `approved`. It is not a search heuristic. It is weak because the real files it was set on are development data and the row does not say so. Also, no real HDF5 file has been measured, and the 26-file table it cites is not yet on the tree.

    | Question | Author's answer (where) | What I found | Verdict |
    |---|---|---|---|
    | 1. What it decides unasked | `grounds`: "It decides only whether a warning prints: the values and the Poisson sigma are kept either way. A smoothed scan between 0.25 and 1 is not reported." | Confirmed (`if ratio >= SUB_POISSON_RATIO: return`). | holds |
    | 2. Kind of ambiguity | (a constant carries no field; the code is kind 3) | Kind 3: a report-only threshold. | holds |
    | 3. Case against acting (a false report) | `evidence`: "Real whole-count patterns, 26 files … read 0.46 to 1.51; the two neutron files read 0.46 and 0.57, so a threshold of 0.5 would have fired on a measured pattern." Poisson draws: lowest 0.56. | The margin is 1.8× below the lowest real file and 2.2× below the null. The null is the scan read when the counts really are Poisson; its lowest of 0.56 came from 66 000 draws. A file reaching the HDF5 reader is often reduced data: area-detector images integrated with pixel splitting, merged multi-detector neutron data, monitor-normalised counts rounded to integers. Such data sits in the below-1 band where D1B and LLB 3T2 sit. None was measured, so how often 0.25 is crossed on real HDF5 data is unknown. A firing there would be accurate about σ. But the message names "simulated" first, and the user may read it as an accusation. | open |
    | 4. Case for acting (a lower bar misses real faults) | `grounds`: "A smoothed scan between 0.25 and 1 is not reported." Measured: "a 3-point moving average of counts (0.45)". | A 3-point smoothing (0.45) is silent. So is D1B (0.46), which sits below the Poisson null's lowest 0.56. By this statistic D1B's noise is not raw counting noise, and why is not stated. The value therefore encodes "report only when Poisson σ overstates the noise about fourfold or more". That judgement is defensible but is not written in those words. Between 0.25 and 1 no record field holds the ratio, so a caller cannot read the 0.45 anywhere. | the cost is stated, not weighed |
    | 5. Tier, with source | `tier=3`. "No Rietveld program runs such a check (recall, not searched); the estimator is DER_SNR's (Stoehr et al. 2008)" | Tier 3 is correct. I found no such check in `docs/practice.md`, and I did not search the programs. | holds |
    | 6. Families and reference | 26 files under tests/data, "about eight instruments (lab X-ray from PANalytical, Rigaku, Philips and the QARR round robin; D1B and LLB neutrons)". Firing side: the noise-free reel, a broad-peak simulation, linear and quadratic backgrounds, all 0.000. Misses stated. Cited to the "WP-1316 handover". | **Silent side.** What this row depends on is the detector and the reduction chain. On that count PANalytical, Rigaku, Philips, D1B and 3T2 are at least four unrelated families. Only four files are pinned in the tree (`test_measured_whole_count_patterns_stay_under_the_threshold`). The other 22, and every per-file ratio, rest on a handover entry not yet written, the same gap the first pass found. **Development data:** yes. The value was chosen on these files (0.5 was rejected because D1B fired), no held-out case is named, and the row does not say "development data", which the rule requires. **Firing side:** synthetic only, all from rietx's own writer (`tests/writers_hdf5.reel`). That suffices for the noise-free case, which reads 0.000. Nothing real tests the 0.25-0.56 band where the threshold actually decides. **Real HDF5:** the maintainer's archive of about 1 290 files (WP file, line 40) was measured only with the prototype's different statistic ("0.39 against ~13"). Issue #1618's "count over real archive reels" is still open. **Failure cases:** stated (12.7, 0.51, 3.4, 0.45, √s). | weak |
    | 7. Record of firing | the code, with `value` the ratio | Firing is recorded. Silence records nothing, and the help says silence is no all-clear. | holds |

    Would change the verdict, in two parts. First: the handover entry with the 26 files and their ratios, the row marking them development data, and a held-out real set or a statement that none exists. Second: the ratio over the archive's real HDF5 reels, showing how many fall under 0.25.

    **rietx.io.formats.hdf5.SUB_POISSON_MIN_POINTS (constant, 100)**

    **holds.** The case for the value is stronger: a large measured null with no false report, and a stated, documented cost. It sets when a warning can fire, so its approval is the maintainer's (WP-2238). It is not a search heuristic.

    | Question | Author's answer (where) | What I found | Verdict |
    |---|---|---|---|
    | 1. What it decides unasked | `grounds`: "A floor under which the check stays silent; a shorter scan is read exactly as before." | Confirmed. It counts only second-difference points with variance above zero, so a near-empty scan needs far more points (the test uses 1 200 at mean counts below 2). | holds |
    | 2. Kind of ambiguity | (constant) | It guards a kind-3 report against the median's own scatter. | holds |
    | 3. Case against acting | `grounds`: "A wrong value costs a missed report on a short scan" | A scan of fewer than about 104 points, or a sparse low-count scan, goes unchecked without a word. The help says so ("A scan too short or too empty to judge … is not checked"). Powder scans in HDF5 usually run to thousands of points, so the cost is small. | holds |
    | 4. Case for acting (a higher floor) | `evidence`: "3000 draws each at 104 points, lowest ratio 0.56" | 22 count levels × 3 000 draws at the floor gave no reading near 0.25. I found no case for raising the floor. | holds |
    | 5. Tier, with source | `tier=3`. "the median's own scatter is about 1.2/sqrt(n) … six of those below" | 1.2/√n is right for independent points: 1/(2·0.636·0.6745) ≈ 1.17. But neighbouring stencils two points apart share a value, so the second differences correlate at about −2/3 and the effective sample is smaller. By my rough estimate the margin is about five standard errors, not six. The measured null carries the claim, not the analytic one. | holds; "six" overstated |
    | 6. Families and reference | the synthetic Poisson null; boundary test `test_a_scan_too_short_to_judge_is_not_checked` (103 points silent, 104 points fires) | For a floor against median scatter on raw counts, Poisson draws are the right reference, since the risk is a property of the distribution. The seeds of the 66 000-draw measurement are not stated. The in-tree null uses seed 7, 5 levels × 50 scans. The measurement itself cites the unwritten handover entry. | holds |
    | 7. Record of firing | none | A skipped check leaves no count or flag, only the help's sentence. That is acceptable for a report whose silence is already declared no all-clear. | holds |

    Would change the verdict: a null measurement, with the seeds stated, that reads below 0.25 at 100 points.

    **rietx.io.formats.hdf5._HALF_NORMAL_MEDIAN (constant, 0.6745)**

    **holds.** It is arithmetic, and there is no case against it.

    | Question | Author's answer (where) | What I found | Verdict |
    |---|---|---|---|
    | 1. What it decides unasked | `evidence`: "turns a median absolute value into a standard deviation" | It scales the median into the ratio and decides nothing by itself. | holds |
    | 2. Kind of ambiguity | (constant) | Kind 1. | holds |
    | 3. Case against acting | none given | none found | — |
    | 4. Case for acting | n/a | n/a | — |
    | 5. Tier, with source | `tier=1`: "the median of \|z\| for a standard normal z, the 0.75 quantile … (DER_SNR's 1.482602 is its reciprocal)" | Verified: Φ⁻¹(0.75) = 0.6744898 and 1/0.6744898 = 1.482602. It is computed in code (`NormalDist().inv_cdf(0.75)`), and the table stores the full value. At low counts Poisson data is not normal, which pulls the ratio below 1 (null low 0.56). That is a property of the statistic, not of this constant. | holds |
    | 6. Families | n/a (arithmetic) | n/a | — |
    | 7. Record of firing | n/a | n/a | — |

    Would change the verdict: none. An arithmetic error would, and there is none.

    *Author's answers* (all in `b3858506d`). Code row, weak: right, and fixed. rietx scales
    esds by χ², so a uniform scale cancels from them; the message, help, `responds` and skill
    row now say the χ² and GoF of a fit measure no counting error, and the esds do not either
    only for a simulated or smoothed scan. The `grounds` now say the scaling is arithmetic and
    the estimator DER_SNR's. Item 7's level concern does not hold: `sigma` is not a parameter
    path (`schemas.results._PATH_ROOTS`), so `level_under` falls back on the row's scope,
    which is unset, and the code reads `warning` under all eight purposes (run on this tree). Suggestion: both omissions fixed (the scaled reading; `pattern.sigma`).
    Ratio, weak: the row now says its 26 files are development data with no held-out set and
    no real HDF5 reel measured, and this entry carries the per-file table. The archive
    measurement it asks for needs the maintainer's local files (#1618's last item). Floor:
    "six" became "about five" and the seed is stated.
  - *Fast selection*, on this branch merged with main at `15546d473` (tree `a99a195db`), `[dev]`
    with h5py 3.16.0, Windows 11 AMD64, `-n auto` under `serial.py`: 18657 passed, 601
    skipped, 31 xfailed, 11 failed, 1 error, 54:32. Three failures were this branch's. The
    first was `test_an_audited_row_carries_its_evidence`, on the two thresholds then undated;
    it passes since the approval (106 passed with the audit and reader tests).
    `test_every_code_declared_a_warning_has_a_silence_pair` came in with main and wanted a
    pair for the new warning; `6958a19a0` adds it (64 passed in `test_silence.py`).
    `test_audit_delta.py::test_the_reader_agrees_with_the_import` saw `_audit.py` change
    mid-run (the entry's date) and passes alone. The other eight fail on this machine, not on
    this change: three indexing deadline tests whose 1 ns deadlines do not expire at once on
    Windows' coarse clock, two `test_merge_replay.py` tests needing a newer `git merge-tree` than git 2.35.1,
    and, under load, a sphinx build past its 300 s limit (the error), `examples/guides/stage.py`
    and `indexing.py` each past 900 s, and one events-aggregator duration (passes alone).
    This WP adds 14 tests: 13 cases over six functions in `test_reader_hdf5.py` and one
    silence pair. `tests.added_test_times` on the local junit: the six functions cost 1.71 s,
    1.42 s of it the five-level Poisson null; none joins the slow tail.
  - *Gotchas (Windows):* `serial.py` needs the venv's python as an absolute path; a relative
    `.venv/Scripts/python.exe` did not start. Python's text writers emit CRLF on Windows and
    the repo is `* -text`, so a generator's output (the WP index, the reference pages) must be
    checked with `git diff --stat` and converted back to LF before a commit. The ghostshift
    `cleanup.py` needs `lsof` and was skipped. `-q` on the fast command doubles `addopts`'
    `-q`, so a collect-only count prints per file only.
  - *Question for the maintainer: approve the two warning thresholds?*
    1. **Source.** This WP's task 4, from issue #1618 item 1 (Mike's follow-up list for the
       HDF5 reader). Built on 2026-12-17 and 18 by two ghostshift runners; the thresholds are theirs.
    2. **The decision.** Whether to date-approve the noise ratio 0.25 and the 100-point floor
       that decide when `PATTERN_SUB_POISSON` prints. Trigger: a warning's threshold needs your
       dated approval (ruled 2026-11-22, WP-2238).
    3. **Why it matters.** The reader weights a whole-number HDF5 scan as counts, σ = √y. The
       check compares the scan's point-to-point scatter with what counts of that size would
       show: about 1 for measured counts, 0 for a noise-free simulation. Under 0.25 a warning
       prints; nothing in the fit changes. Set too high, it would warn on measured, reduced
       data (the D1B neutron file reads 0.46, so 0.5 would fire on it). Set too low, it lets
       a smoothed scan through (a 5-point average reads 0.24). The 100-point floor keeps the
       median's own scatter from firing on short scans; at 104 points no Poisson draw fell
       below 0.56. Minor: a warning only, on one reader.
    4. **Aim.** That a χ² quoted from an HDF5 reel means counting statistics, for agents and
       users fitting reels unattended.
    5. **Options.** (a) Approve 0.25 and 100: the warning ships as built. (b) Approve a
       different ratio: 0.4 still misses 3-point smoothing (0.45) and sits 15 % under
       D1B; no value catches 3-point smoothing without firing on D1B. (c) Demote: drop the
       threshold and record the ratio as a field on every HDF5 read, with no warning; a
       reader sees the number only if they look. (d) Do nothing: the audit test stays red and
       the PR cannot merge. All four are undone by one edit. Dropped: refusing the file
       (the WP's context rules it out).
    6. **Practice.** No Rietveld program runs such a check, by recall, not searched. The
       estimator is DER_SNR from astronomical spectra (Stoehr et al. 2008).
    7. **Recommendation.** (a), a lean towards a clear call. The crux is the gap between a
       noise-free scan (0.000) and the lowest measured one (0.46 real, 0.56 simulated
       counts); 0.25 sits in it at about half the lowest measured value, and the misses come
       from the statistic, not the threshold. What would flip it: a measured reel from your archive
       reading under 0.25, which argues for (c).

    *Ruled 2026-12-18 by the maintainer (Yue), relayed by the ghostshift shift lead:* "keep
    the warning, approve 0.25 and 100 points". He first asked whether detecting this is the
    user's responsibility; told that the reader itself assumes the Poisson σ (WP-1047's rule)
    and the check only reports, he kept the warning. Both rows now carry
    `approved="2026-12-18"`.
  - *Next:* #1618 item 2 (choosing among several `NXdata` groups), and
    the raw time-of-flight refusal in `### Inherited` (#1446), its wording sent to the
    maintainer. The archive count of real reels (#1618's last item) would also test 0.25.

- **2026-12-13** — the first slice merged: PR #1607 as `d8f4ad502` (closeout by a
  ghostshift runner, PR #2212). A released build can now read a NeXus/HDF5 in-situ
  reel as N scans once h5py is installed, and refuses it by name without h5py. The
  2026-11-16 entry below describes what the slice does. The WP stays open: the Poisson
  self-check (task 4) and the other follow-ups in #1618 remain, and issue #135 stays
  open until the last of them.
  *Done.* Status line synced to the merge. The 2026-11-16 entry's question about
  `_audit.WALKED` was stale: the PR answered it on 2026-11-17, and `src/rietx/_audit.py`
  on `main` holds `io/formats/hdf5.py` in `WALKED` with four rows (one tier 1, three
  tier 3, all approved 2026-11-17). That line now says so. The #1618 entry in
  `### Inherited` is marked unblocked. Commits on the PR after the 2026-11-16 entry,
  none recorded here before: `54ee66c78` (the audit rows), `3470db4c1` and `ddf10a263`
  (the `io/CLAUDE.md` row under its budget), `cc1c49b67` (every parser exception
  converted; a span fitting both 2θ and Q names Q; the release note) and `971b68fde`
  (the unchosen-scan wording follows main's `require_scan`).
  *Checked, not changed.* The 2026-11-17 `### Inherited` entry (#1446) still stands:
  `io/formats/hdf5.py` has no `NXevent_data` test, and no named refusal of a raw
  time-of-flight `.nxs` exists in `src/` yet, so a raw spallation run is not refused by
  that message. WP-2146's copy of that item quoted the old "looks binary" refusal, which
  an HDF5 file no longer reaches; a dated note there says the refusal now belongs in this
  reader. Nothing was run here.
  *Next:* the Poisson self-check (#1618 item 1, a new code with an audit row); then
  choosing among several `NXdata` groups (#1618 item 2); and the raw-run refusal above,
  in `io/formats/hdf5.py`, with its wording sent to the maintainer.

- **2026-11-16** — first slice, PR #1607 (ghostshift runner). `read_pattern`
  now opens a NeXus/HDF5 in-situ reel as N scans when h5py is installed
  (`pip install 'rietx[hdf5]'`), and without it recognises the file and refuses
  it by name with that line, where it used to fall to the ASCII reader as
  "binary". A file that declares its patterns (`NXdata` `@signal`/`@axes`) is
  trusted; one that declares nothing is searched and always says the axis was
  assumed; a Q, d, ω, φ, radian or temperature axis is refused rather than read
  as 2θ. The Poisson self-check is not built; it and six smaller follow-ups are
  issue #1618.
  - *Done:* `[hdf5]` extra (h5py ≥ 3.8; also in `[dev]` so CI runs the tests),
    `_about.HDF5_EXTRA`, `PatternFormat.requires`, `ReaderCapability.available`
    / `.requires` (the format stays listed, `available=False`, rather than being
    dropped — the acceptance's "reports it unavailable"), `io/formats/hdf5.py`
    third in dispatch, `tests/test_reader_hdf5.py` (33), `tests/writers_hdf5.py`,
    the robust harness's `hdf5`/`hdf5_bare` truncation arms and `hdf5` non-finite
    row (+11), the manual's pattern-files rows, the io/CLAUDE.md row, the skill's
    `PATTERN_X_AXIS_ASSUMED` row, the `tests/data/README.md` facts section. A
    read-only review found two silent misreads (a temperature taken as x; a 2θ
    in radians read as degrees), both fixed with tests, plus pyFAI's
    unit-suffixed names, a float legacy `@signal`, non-finite ranges in
    `list_scans`. The generality judge's findings: span discriminators *weak*
    (one family; the narrow-span refusal now names both Q and a narrow 2θ
    window), `_x_dim`'s last-dimension fallback *weak* (now refuses two unknown
    axes, or one on the first dimension), tie-break and σ *hold*; it recommends
    walking `hdf5.py` in `_audit.WALKED` (a question for the maintainer below).
  - *Measured:* fast selection on the final tree (d6c106076), `[dev]` + h5py 3.16.0,
    darwin/arm64, `-n 4`, beside other sessions' work (the workstation was
    memory-saturated: two co-tenant runs not admitted in 20 and 12 min):
    14730 passed, 432 skipped, 32 xfailed, 0 failed, 14:28. This session adds
    44 tests, all passes with h5py present: 33 in `test_reader_hdf5.py` and 11
    `hdf5` rows in `test_readers_robust.py`; without h5py all 44 skip (the module
    and the arms `importorskip`). `tests.added_test_times`: 0.14 s over the
    27 functions, none near the tail. Workstation canary (`923890c77`, 7 files):
    607 passed, 1 skipped, 1 failed (this branch's `io/CLAUDE.md` cap, fixed).
    `python -m tests.reader_output`: exit 0, unchanged.
  - *Gotchas:* `io/CLAUDE.md` is at its 572-line cap (`test_docs_consistency`);
    the row fitted by joining one wrapped paragraph. The workstation's shared venv has no
    h5py: the prcheck installed it `--no-deps --target` into the job dir and
    put that on `PYTHONPATH`, leaving the venv alone.
  - *Open question for the maintainer:* should `io/formats/hdf5.py` join
    `_audit.WALKED`? Then `MAX_TWO_THETA_DEG` is tier 1 and the three span
    floors tier 3 (grounds: the prototype's archive family, one by lab; every
    reading they admit warns), each needing your dated approval.
    *Answered 2026-11-17, landed in PR #1607:* it joined `WALKED` (`54ee66c78`),
    with `MAX_TWO_THETA_DEG` at tier 1 and the three span floors at tier 3, each
    row `approved="2026-11-17"`.
  - *Next:* the Poisson self-check (#1618 item 1), which needs a code and an
    audit row; then a way to choose among several `NXdata` groups (#1618 item 2).

- **2026-09-01** — created, from issue #135 (2026-09-01 triage). Settled:
  tiers, discriminators, the extra's shape; first open item is the extra's
  name (`hdf5` vs `nexus`) and the format token.
