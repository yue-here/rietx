/** What the Instrument band's ⋯ menu adds and takes off, as the Parameters
 * panel words it (WP-2378). The server says which surface roughness is on and
 * why none can be (`gui/instrument_features.py:choices`), and builds each one. */
import type { MenuEntry, MenuItem } from "../next/Menu.svelte";
import { plain } from "./features";
import type { Component } from "./paramtree";

export type Roughness = "suortti" | "pitschke";

/** `GET /api/instrument`'s `features` arm. */
export interface InstrumentFeatures {
  roughness: { on: Roughness | null; reason: string | null };
}

/** The names TOPAS's macros use. */
export const ROUGHNESS_LABELS: Record<Roughness, string> = { suortti: "Suortti", pitschke: "Pitschke" };
const MODELS = Object.keys(ROUGHNESS_LABELS) as Roughness[];

const ADD: Record<Component["kind"], string> = {
  hump: "Add a broad background peak…", peak: "Add an extra peak…" };
const KINDS = Object.keys(ADD) as Component["kind"][];
/** What else a person may type into the Filter box for one. */
const ALSO: Record<Component["kind"], string> = {
  hump: "broad background peak hump", peak: "extra peak" };

/** The menu's rows under Source and geometry…. `wait` holds every row back. */
export function instrumentRows(f: InstrumentFeatures | null, wait: string): MenuItem[] {
  const disabled = !!wait || !f;
  const title = wait || undefined;
  const reason = f?.roughness.reason ?? null;
  const on = f?.roughness.on ?? null;
  return [
    { id: "roughness", label: "Surface roughness", disabled,
      ...(reason ? { dimmed: true, title: wait || reason } : { title, sub: [
        ...MODELS.map((m) => ({ id: `roughness:${m}`, label: ROUGHNESS_LABELS[m], radio: true,
                                checked: on === m, disabled })),
        { id: "roughness:none", label: "None", radio: true, checked: !!f && on === null, disabled },
      ] }) },
    ...KINDS.map((kind) => ({ id: `add:${kind}`, label: ADD[kind], disabled, title })),
  ];
}

/** The same rows for the command list, less a None that is already so. */
export function instrumentCommands(f: InstrumentFeatures | null, wait: string): MenuEntry[] {
  return instrumentRows(f, wait).map((r) => ({ ...r, disabled: r.disabled || r.dimmed,
    ...(r.sub ? { sub: r.sub.filter((s) => s === "-" || s.id !== "roughness:none" || !s.checked) } : {}) }));
}

/** One line under "Nothing matches": it shows rows that are there (`glob`), or
 *  runs a menu row (`id`). */
export type InstrumentHint = { text: string; reason: string | null }
  & ({ glob: string; id?: undefined } | { id: string; glob?: undefined });

/** What the Filter box's text names on the instrument. The box matches
 *  parameter paths, where a roughness model or a peak goes by another word. */
export function instrumentHints(query: string, f: InstrumentFeatures | null,
                                components: readonly Component[]): InstrumentHint[] {
  const want = plain(query).replace(/\*/g, "").trim();
  if (want.length < 3 || !f) return [];
  const { on, reason } = f.roughness;
  const models = MODELS.filter((m) => `${m} surface roughness`.includes(want));
  return [
    ...models.map((m): InstrumentHint => (on === m
      ? { text: `Show ${ROUGHNESS_LABELS[m]} surface roughness`, reason: null, glob: "instrument.geometry.surface_roughness.*" }
      : { text: `Add ${ROUGHNESS_LABELS[m]} surface roughness`, reason, id: `roughness:${m}` })),
    ...KINDS.filter((kind) => ALSO[kind].includes(want)).flatMap((kind): InstrumentHint[] => [
      ...components.filter((c) => c.kind === kind).map((c) => ({
        text: `Show the ${c.title.charAt(0).toLowerCase()}${c.title.slice(1)}`, reason: null,
        glob: `instrument.extra_components.${c.index}.*` })),
      { text: ADD[kind], reason: null, id: `add:${kind}` }]),
  ];
}
