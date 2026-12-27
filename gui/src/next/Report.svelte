<script lang="ts">
  /**
   * The Report tab of the bottom panel (WP-2247; WP-2214 rows 161-173): the
   * FitReport for the last fit, ported from today's `panels/Report.svelte`
   * under `gui/STYLE.md`.
   *
   * Four choices are the report's own rule against a confident wrong singleton,
   * kept from the port. An abstention renders as an abstention. A vetoed or
   * refused suggestion is greyed with its reason, never hidden. A
   * non-separable attribution is labelled. The predicted Δχ² is shown once,
   * over the suggestions, since `build_report` stamps one estimate on every
   * action. Which suggestions have an Apply button is the route's `apply` arm,
   * never a rule this file re-derives.
   *
   * What changed in the port: a flag or a level is a word in its state colour
   * with no border (STYLE § Components, "Fact"); the thresholds version is gone
   * (row 162); the applied action is a toast with Undo (row 165); the Layer 1
   * tables sit behind an Advanced disclosure (row 171); a region or a peak
   * frames the Pattern graph (rows 169, 170, 253). The report is read only
   * while the tab shows, since a FitReport costs a derivative expansion.
   *
   * The type follows the History tab's (the maintainer's look of 2026-12-02,
   * WP-2247 § Rulings): one size, words and codes in the text face, mono for
   * numbers and dot-paths, column heads at the words' weight. A table row is
   * the target, as a History row is, so its 2θ is a plain number.
   */
  import { ApiError, api } from "../api";
  import Help from "../Help.svelte";
  import {
    actionRows, diagnosticTone, headline, orderDiagnostics, predictionNote,
    underNote, worstRegions, zoomWindow, type Applied, type FitDiagnostic,
  } from "../lib/report";
  import { formatHkl } from "../lib/peaks";
  import { num } from "../lib/table";
  import type { LineKind } from "./console";

  let {
    head = null,
    busy = false,
    applying = false,
    watching = false,
    shown = true,
    outdated = "",
    chi2 = null,
    channels = null,
    diagnostics = [],
    read = [],
    applied = $bindable(null),
    say = (_kind: LineKind, _text: string) => {},
    onapply = async (_kind: string, _paths: string[], _call: string): Promise<any> => null,
    onframe = (_lo: number, _hi: number) => {},
    onmoved = () => {},
  }: {
    head?: string | null;
    busy?: boolean;
    /** the window's edits are on their way: a step taken now would move what
     *  they, or the run after them, start from (WP-2378) */
    applying?: boolean;
    /** another process refines: `busy` for good, and every finished step reads */
    watching?: boolean;
    /** whether the tab is up: the report is read only then */
    shown?: boolean;
    /** the server's sentence where the model was edited after the fit still drawn */
    outdated?: string;
    /** the last result's χ², for the observed Δχ² of an applied action */
    chi2?: number | null;
    /** the regions a moved-to step is drawn without, where its fit counted other
     *  points (WP-1990): its Rwp is then not the curve's below. Null otherwise */
    channels?: string | null;
    /** the result's own diagnostics (`/api/result`), which the frame holds */
    diagnostics?: FitDiagnostic[];
    /** what reading the project repaired or assumed, error first
     *  (`readDiagnostics`, WP-1522): shown whether or not a fit exists */
    read?: FitDiagnostic[];
    /** the applied suggestion, until it is undone or dismissed. The frame
     *  holds it and follows the head (`followApplied`), so closing the
     *  bottom panel, which unmounts this tab, keeps the toast and its Undo */
    applied?: Applied | null;
    say?: (kind: LineKind, text: string) => void;
    /** start the suggestion's stage under its call in the Console; resolves
     *  to the route's answer, or throws its refusal */
    onapply?: (kind: string, paths: string[], call: string) => Promise<any>;
    /** frame a 2θ window on the Pattern graph */
    onframe?: (lo: number, hi: number) => void;
    /** the head moved under the page (Undo) */
    onmoved?: () => void;
  } = $props();

  let report = $state.raw<any>(null);
  let arms = $state.raw<any[]>([]);
  let empty = $state(false);
  /** the report's load error and a verb's refusal (Apply, Undo) are two
   *  fields (gui/CLAUDE.md, WP-1014): a reload never clears a refusal */
  let loadError = $state("");
  let refusal = $state("");
  /** the head and the channels the report on screen was read at */
  let readAt: string | null | undefined = undefined;
  let readOn: string | null = null;
  /** bumped per read, so an answer overtaken by a later read is dropped
   *  (gui/CLAUDE.md, WP-1215) */
  let loadSeq = 0;
  /** the Advanced disclosure, kept across a reload (STYLE § Components) */
  let advanced = $state(false);

  const h = $derived(report ? headline(report) : null);
  const rows = $derived(report ? actionRows(report.suggested_actions ?? [], arms) : []);
  const fitDiagnostics = $derived(orderDiagnostics(diagnostics));
  const regions = $derived(report ? worstRegions(report.regions ?? []) : []);
  /** `+48` / `−75`: which side of the calculated curve a peak lies on is the sign */
  const signed = (v: any, places: number) =>
    (num(v) < 0 ? "−" : "+") + Math.abs(num(v)).toFixed(places);
  // the report's list is largest first
  const residualPeaks = $derived((report?.residual_peaks ?? []).slice(0, 10));
  // null until the applied run has ended and its result arrived: before then
  // `chi2` is still the χ² the action was applied at, and subtracting would
  // print a confident "0" for a measurement not yet made
  const observed = $derived(
    applied && !busy && head !== applied.undo && chi2 != null && chi2 !== applied.chi2_before
      ? applied.chi2_before - chi2 : null);

  $effect(() => {
    const at = head, on = channels, up = shown, running = busy && !watching;
    // idle only: Layers 1-2 read the compiled model a stage would be
    // rewriting, so mid-run the route 409s and the tab keeps what it has
    if (!up || running || (at === readAt && on === readOn)) return;
    // a watched fit moves the head every stage, faster than a report is made:
    // one read at a time, then the newest
    if (watching && loading) return;
    void load(at, on);
  });

  let loading = $state(false);

  async function load(at: string | null, on: string | null) {
    readAt = at;
    readOn = on;
    loading = true;
    const mine = ++loadSeq;
    try {
      const payload = await api.report();
      if (mine !== loadSeq) return;
      report = payload.report;
      arms = payload.apply ?? [];
      empty = false;
      loadError = "";
    } catch (exc) {
      if (mine !== loadSeq) return;
      if (exc instanceof ApiError && exc.empty) {
        report = null;
        empty = true;
        loadError = "";
      } else if (exc instanceof ApiError && exc.busy) {
        readAt = undefined;
      } else {
        loadError = (exc as Error).message;
      }
    } finally {
      loading = false;
    }
  }

  async function apply(kind: string, paths: string[], call: string) {
    try {
      const payload = await onapply(kind, paths, call);
      if (!payload) return;
      applied = {
        kind: payload.applied.kind,
        chi2_before: payload.chi2_before,
        predicted: payload.applied.expected_delta_chi2 ?? null,
        undo: payload.undo,
        after: null,
        ran: false,
      };
      refusal = "";
    } catch (exc) {
      // ACTION_NOT_APPLICABLE carries the veto or the held reason verbatim
      refusal = exc instanceof ApiError && exc.busy
        ? "A run is in flight. Nothing can be applied until it ends."
        : (exc as Error).message;
    }
  }

  async function undo() {
    const a = applied;
    if (!a) return;
    try {
      say("call", `ref.checkout(${JSON.stringify(a.undo)})`);
      const out = await api.checkout(a.undo, true);
      for (const line of out.kept ?? []) say("call", line);
      applied = null;
      onmoved();
    } catch (exc) {
      refusal = (exc as Error).message;
    }
  }

  function frame(lo: number, hi: number) {
    const [a, b] = zoomWindow(lo, hi);
    onframe(a, b);
  }

  const range = (lo: number, hi: number) => `${lo.toFixed(2)}–${hi.toFixed(2)}°`;
</script>

<div class="rwrap">
<div class="report">
  {#if refusal}<p class="bad line1">{refusal}</p>{/if}
  {#if loadError}<p class="bad line1">{loadError}</p>{/if}

  <!-- what the readers repaired or assumed when the project was opened
       (WP-1522), before any fit's report: a repair changes how the next fit
       moves, so it reads here before one runs. A row folds as a fit's does:
       the server's `full` opens the errors, the rest name what they are a
       warning under -->
  {#if read.length}<div class="onopen">
    <h3>Diagnostics on open</h3>
    {#each read as d, i (`${i}:${d.code}`)}
      {@const under = underNote(d)}
      <details class="fitdiag readdiag" open={d.full === true}>
        <summary title="Show or hide the details">
          <span class={diagnosticTone(d.level)}>{d.level}</span>
          <span><Help for="diagnostics:{d.code}">{d.code}</Help></span>
          {#if under}<span class="muted">{under}</span>{/if}
          {#if d.where?.length}<span class="paths mono muted">{d.where.join("  ")}</span>{/if}
        </summary>
        <p>{d.message}</p>
        {#if d.suggestion}<p class="muted">{d.suggestion}</p>{/if}
      </details>
    {/each}
  </div>{/if}

  {#if !report}
    <!-- before any fit, or after an edit was applied -->
    <p class="muted line1">{empty ? outdated || "No fit to report on. Refine to get one."
      : loadError ? "" : "Loading the report…"}</p>
  {:else}
    {@const hl = h!}
    <p class="summary">{report.summary}</p>
    <p class="head">
      <span>Rwp <span class="mono tabular">{(hl.rwp * 100).toFixed(3)} %</span></span>
      <span>GoF <span class="mono tabular">{hl.gof.toFixed(3)}</span></span>
      {#if channels !== null}<span>fitted over other channels</span>{/if}
      <span class="muted">Layer 1 on <span class="mono tabular">{hl.gated}</span> regions</span>
      {#if hl.residualPeaks}
        <span class="muted"><span class="mono tabular">{hl.residualPeaks}</span> residual peaks</span>
      {/if}
    </p>

    {#if hl.abstained}
      <!-- an abstention is a finding: the reason is the information -->
      <p class="warn">Layer 1 abstained: {hl.abstained}</p>
    {/if}
    {#if hl.refusedBy.length}
      <p class="muted">Gates refused: {hl.refusedBy.join(", ")}</p>
    {/if}

    <!-- the answer's own diagnostics, errors first; which rows open is the
         server's (`full`, WP-2037): the errors, in full -->
    {#if fitDiagnostics.length}
      <h3>Fit diagnostics</h3>
      <!-- keyed with the position: one code can repeat with one message -->
      {#each fitDiagnostics as d, i (`${i}:${d.code}`)}
        {@const under = underNote(d)}
        <details class="fitdiag" open={d.full === true}>
          <summary title="Show or hide the details">
            <span class={diagnosticTone(d.level)}>{d.level}</span>
            <span><Help for="diagnostics:{d.code}">{d.code}</Help></span>
            {#if under}<span class="muted">{under}</span>{/if}
            {#if d.where?.length}<span class="paths mono muted">{d.where.join("  ")}</span>{/if}
          </summary>
          <p>{d.message}</p>
          {#if d.suggestion}<p class="muted">{d.suggestion}</p>{/if}
        </details>
      {/each}
    {/if}

    <h3>Suggestions</h3>
    {#if hl.predicted !== null}
      <p class="muted" title={predictionNote(hl)}>Predicted Δχ² <span class="mono tabular">{hl.predicted.toPrecision(4)}</span> for the gated regions, once for the whole report</p>
    {/if}
    {#if !rows.length}
      <p class="muted">Nothing suggested.</p>
    {/if}
    {#each rows as row (row.action.kind + row.action.parameter_paths.join(","))}
      {@const arm = row.arm}
      {@const tt = row.action.two_theta_range}
      <div class="action" class:off={!arm?.can_apply}>
        <div class="aline">
          <span class="mono tabular" title="Confidence: importance × quality, capped where the report could not choose">{num(row.action.confidence).toFixed(2)}</span>
          <span class="kind">{row.action.kind}</span>
          {#if arm && arm.how !== "stage"}<span class="muted">{arm.how}</span>{/if}
          <span class="spacer"></span>
          {#if tt}
            <button class="link mono" title="Frame where this was measured" onclick={() => frame(tt[0], tt[1])}>{tt[0].toFixed(2)}°</button>
          {/if}
          {#if arm?.can_apply && !watching}
            <button class="ghost" disabled={busy} title={`Apply this change${arm.api_call ? `\n${arm.api_call}` : ""}`}
              onclick={() => apply(row.action.kind, row.action.parameter_paths, arm.api_call ?? "")}>Apply</button>
          {/if}
        </div>
        <p>{row.action.rationale}</p>
        <p class="paths mono muted">{row.action.parameter_paths.join("  ")}</p>
        {#if row.action.alternatives.length}
          <p class="muted">Could not rule out: {row.action.alternatives.join(", ")}</p>
        {/if}
        {#if arm && !arm.can_apply}
          <!-- greyed with the reason, never hidden: the veto is the reasoning -->
          <p class="muted">{arm.refusal}</p>
        {/if}
      </div>
    {/each}

    {#if regions.length}
      <h3>Worst regions</h3>
      <table class="rtable regions">
        <thead><tr><th>2θ</th><th class="num">Share of χ²</th><th class="num">Rwp</th>
          <th class="num">Largest |Δ|/σ</th><th class="num">Reflections</th></tr></thead>
        <tbody>
          {#each regions as r (r.two_theta_lo)}
            <tr onclick={() => frame(r.two_theta_lo, r.two_theta_hi)}>
              <td><button class="pick mono" title="Frame this window on the pattern">{range(r.two_theta_lo, r.two_theta_hi)}</button></td>
              <td class="num mono">{(num(r.chi2_share) * 100).toFixed(1)} %</td>
              <td class="num mono">{r.local_rwp === null ? "—" : `${(num(r.local_rwp) * 100).toFixed(1)} %`}</td>
              <td class="num mono">{num(r.max_abs_delta_over_sigma).toFixed(0)}</td>
              <td class="num mono">{r.n_reflections}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}

    {#if residualPeaks.length}
      <h3>Residual peaks{#if hl && hl.residualPeaks > residualPeaks.length}{" "}<span class="muted">largest {residualPeaks.length} of {hl.residualPeaks}</span>{/if}</h3>
      <table class="rtable peaks">
        <thead><tr><th>2θ</th>
          <th class="num"><Help for="result_fields:ResidualPeak.height_over_sigma">Height</Help></th>
          <th><Help for="result_fields:ResidualPeak.phase">Nearest reflection</Help></th>
          <th class="num"><Help for="result_fields:ResidualPeak.reflection_offset_fwhm">Distance</Help></th></tr></thead>
        <tbody>
          {#each residualPeaks as p (p.two_theta)}
            <tr onclick={() => frame(p.two_theta - 0.3, p.two_theta + 0.3)}>
              <td><button class="pick mono" title="Frame this peak on the pattern">{p.two_theta.toFixed(3)}°</button></td>
              <td class="num mono">{signed(p.height_over_sigma, 0)}σ</td>
              <td>{#if p.phase}{p.phase}{#if p.hkl}{" "}{formatHkl(p.hkl)}{/if}{/if}</td>
              <td class="num mono">{#if p.reflection_offset_fwhm != null}{signed(p.reflection_offset_fwhm, 1)} FWHM{/if}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}

    <!-- Layer 1's per-region coefficients: reading them needs to know what a
         gate is, so they sit behind a disclosure (row 171) -->
    <details class="advanced" bind:open={advanced}>
      <summary title="Show or hide the detailed evidence">Advanced</summary>
      {#if report.trends?.length}
        <h3>Trends</h3>
        {#each report.trends as trend (trend.observable)}
          {@const best = Math.max(...trend.templates.map((x: any) => num(x.r2)))}
          <div class="trend">
            <p>{trend.observable} <span class="muted">{(num(trend.misfit_share) * 100).toFixed(0)} % of χ², {trend.n_regions_used} regions</span>
              {#if !trend.separable}<span class="warn" title="|r| = {num(trend.max_template_collinearity).toFixed(3)}">not separable</span>{/if}</p>
            <p class="templates">
              {#each trend.templates as t (t.name)}
                <span class:best={num(t.r2) === best}>{t.name} <span class="mono">{num(t.coefficient).toPrecision(3)}±{num(t.stderr).toPrecision(2)}</span> R² <span class="mono">{num(t.r2).toFixed(2)}</span></span>
              {/each}
            </p>
          </div>
        {/each}
      {/if}
      {#if report.attribution?.length}
        <h3>Attribution</h3>
        <table class="rtable attribution">
          <thead><tr><th>2θ</th><th class="num">R²</th><th class="num">κ</th><th>Coefficients</th><th>Gates</th></tr></thead>
          <tbody>
            {#each report.attribution as a (a.two_theta_lo)}
              <tr class:refused={!a.gates_passed}>
                <td class="mono">{range(a.two_theta_lo, a.two_theta_hi)}</td>
                <td class="num mono">{num(a.r2).toFixed(2)}</td>
                <td class="num mono">{num(a.gram_condition).toPrecision(2)}</td>
                <td class="mono">{#each a.coefficients.filter((c: any) => c.significant) as c (c.kind)}{c.kind[0]}{num(c.value) > 0 ? "+" : ""}{num(c.value).toPrecision(2)}{" "}{/each}</td>
                <td title={a.gate_failures.map((f: any) => f.message).join("; ")}>{a.gates_passed ? "passed" : a.gate_failures.map((f: any) => f.code).join(" ")}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      {/if}
      {#each (report.texture ?? []).filter((t: any) => t.detected) as t (t.phase_index)}
        <p>Texture: phase {t.phase_index + 1}{t.best_axis ? ` along ${t.best_axis.join("")}` : ", axis not settled"}, <span class="mono">{#if t.best_axis}r = {num(t.march_coefficient).toFixed(3)}{", "}{/if}R² {num(t.r2).toFixed(2)}</span></p>
      {/each}
      <!-- the numbers alone, where the width fits reached their minima: whether
           a phase's widths are directional is the reader's to say (WP-2004) -->
      {#each (report.strain ?? []).filter((s: any) => s.settled && s.delta_bic !== null) as s (s.phase_index)}
        <p>Strain: phase {s.phase_index + 1},
          {#if s.broadest_hkl}<Help for="result_fields:StrainAnalysis.anisotropy">broadest</Help> {formatHkl(s.broadest_hkl)}{#if s.anisotropy !== null}{" "}over narrowest {formatHkl(s.narrowest_hkl)} <span class="mono">{num(s.anisotropy).toFixed(2)}×</span>{/if},{/if}
          <Help for="result_fields:StrainAnalysis.r2">R²</Help> <span class="mono">{num(s.r2).toFixed(2)}</span>,
          <Help for="result_fields:StrainAnalysis.delta_bic">ΔBIC</Help> <span class="mono">{num(s.delta_bic).toFixed(0)}</span>, {s.n_reflections_used} reflections</p>
      {/each}
    </details>
  {/if}
</div>

{#if applied}
  <div class="toast" role="status">
    <span>Applied {applied.kind}</span>
    <span class="muted">Δχ² predicted <span class="mono tabular">{applied.predicted === null ? "—" : applied.predicted.toPrecision(4)}</span>,
      observed <span class="mono tabular">{observed === null ? "running…" : observed.toPrecision(4)}</span></span>
    <button class="ghost" disabled={busy || applying} onclick={undo}
      title="Go back to where the project stood before the action">Undo</button>
    <button class="ib" aria-label="Dismiss" title="Dismiss" onclick={() => (applied = null)}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7" /></svg>
    </button>
  </div>
{/if}
</div>

<style>
  .rwrap {
    position: relative;
    display: flex;
    flex-direction: column;
    flex: 1;
    min-height: 0;
  }

  .report {
    flex: 1;
    min-height: 0;
    overflow: auto;
    padding: 8px 12px 12px;
  }

  p {
    margin: var(--s1) 0;
  }

  h3 {
    margin: 14px 0 4px;
  }

  /* the read's diagnostics lead the tab: no gap above their heading, and the
     gap below that a heading keeps above it, so the fit's report starts as a
     section does */
  .onopen {
    margin-bottom: 14px;
  }

  .onopen > h3 {
    margin-top: 0;
  }

  .line1 {
    margin: 0;
  }

  .summary {
    margin-top: 0;
    /* one sentence a line (WP-1985) */
    white-space: pre-line;
  }

  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 4px 16px;
  }

  .fitdiag {
    margin: 2px 0;
  }

  .fitdiag > summary {
    cursor: pointer;
  }

  .fitdiag > summary > span + span {
    margin-left: 8px;
  }

  .fitdiag > p {
    margin-left: 16px;
  }

  .paths {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .action {
    margin: 0 0 10px;
  }

  .action.off {
    color: var(--muted);
  }

  .aline {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 30px;
  }

  .kind {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .spacer {
    flex: 1 1 auto;
  }

  .rtable {
    border-collapse: collapse;
    margin: 0 0 4px;
  }

  .rtable th {
    height: 30px;
    padding: 0 16px 0 0;
    font-weight: 400;
    color: var(--muted);
    text-align: left;
    white-space: nowrap;
    border-bottom: 1px solid var(--line);
  }

  .rtable td {
    height: 30px;
    padding: 0 16px 0 0;
    white-space: nowrap;
  }

  .rtable .num {
    text-align: right;
  }

  .regions tbody tr,
  .peaks tbody tr {
    cursor: pointer;
  }

  @media (hover: hover) {
    .regions tbody tr:hover td,
    .peaks tbody tr:hover td {
      background: var(--hover);
    }
  }

  .attribution tr.refused td {
    color: var(--muted);
  }

  .advanced {
    margin-top: 14px;
  }

  .advanced > summary {
    cursor: pointer;
    color: var(--muted);
  }

  .templates {
    display: flex;
    flex-wrap: wrap;
    gap: 0 12px;
    color: var(--muted);
  }

  .templates .best {
    color: var(--fg);
  }

  /* a floating layer: the panel ground, a hairline and one shadow, at the
     foot of the tab as the Pattern graph's toast sits at the foot of its plot */
  .toast {
    position: absolute;
    z-index: 3;
    bottom: 12px;
    left: 50%;
    transform: translateX(-50%);
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 4px 8px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--panel);
    box-shadow: 0 4px 14px color-mix(in srgb, var(--fg) 14%, transparent);
    white-space: nowrap;
  }
</style>
