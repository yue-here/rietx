/** The corrections a phase's ⋯ menu switches on and off, as the Parameters
 * panel words them (WP-2378). The server says what is on and why one cannot be
 * added (`gui/phase_features.py:choices`), and builds each block. */
import type { MenuItem } from "../next/Menu.svelte";

/** `phase_features.FIELDS`' names, which are `rietx.features`' */
export type Feature = "stephens_strain" | "march_dollase" | "spherical_harmonics_texture"
  | "primary_extinction";

/** One phase of `GET /api/structure`'s `features` arm. */
export type PhaseFeatures = Record<Feature, { on: boolean; reason: string | null }>;

/** A phase holds one of these at a time. */
const ORIENTATION: readonly Feature[] = ["march_dollase", "spherical_harmonics_texture"];

export const FEATURE_LABELS: Record<Feature, string> = {
  stephens_strain: "Anisotropic strain",
  march_dollase: "March–Dollase",
  spherical_harmonics_texture: "Spherical harmonics",
  primary_extinction: "Extinction",
};

/** What else a person may type into the Filter box for one. */
const ALSO: Record<Feature, string> = {
  stephens_strain: "Stephens",
  march_dollase: "Preferred orientation texture",
  spherical_harmonics_texture: "Preferred orientation texture",
  primary_extinction: "",
};

/** The table rows each one adds, as a glob under its phase. */
const ROWS: Record<Feature, string> = {
  stephens_strain: "microstrain.*",
  march_dollase: "preferred_orientation.*",
  spherical_harmonics_texture: "texture.*",
  primary_extinction: "extinction",
};

const FEATURES = Object.keys(FEATURE_LABELS) as Feature[];

/** The preferred orientation a phase holds, or null. */
export const orientationOf = (f: PhaseFeatures | undefined): Feature | null =>
  ORIENTATION.find((o) => f?.[o].on) ?? null;

/** The menu's rows for one phase. A correction the phase cannot take is greyed
 *  with the server's reason, and one that is on can always be taken off.
 *  `wait` holds every row back. */
export function featureRows(f: PhaseFeatures | undefined, wait: string): MenuItem[] {
  const disabled = !!wait || !f;
  const gate = (feature: Feature) => {
    const reason = f && !f[feature].on ? f[feature].reason : null;
    return { disabled, dimmed: !!reason, title: wait || reason || undefined };
  };
  const row = (feature: Feature): MenuItem => ({ id: `feature:${feature}`,
    label: FEATURE_LABELS[feature], checked: !!f?.[feature].on, ...gate(feature) });
  const kind = orientationOf(f);
  const closed = kind === null && ORIENTATION.every((o) => gate(o).dimmed);
  return [
    row("stephens_strain"),
    { id: "feature:orientation", label: "Preferred orientation",
      ...(closed ? gate("march_dollase") : { disabled, title: wait || undefined, sub: [
        ...ORIENTATION.map((o) => ({ ...row(o), label: `${FEATURE_LABELS[o]}…`, radio: true })),
        { id: "feature:none", label: "None", radio: true, checked: !!f && kind === null, disabled },
      ] }) },
    row("primary_extinction"),
  ];
}

/** Dashes read as one, since a keyboard types a hyphen. */
export const plain = (text: string) => text.toLowerCase().replace(/[–—]/g, "-");

export interface Hint {
  phase: number;
  feature: Feature;
  on: boolean;
  reason: string | null;
  /** the filter that shows its rows */
  glob: string;
}

/** The corrections the Filter box's text names. The box matches parameter
 *  paths, so a correction that is off, or whose rows go by another word,
 *  matches nothing there. */
export function featureHints(query: string, phases: readonly PhaseFeatures[]): Hint[] {
  const want = plain(query).replace(/\*/g, "").trim();
  if (want.length < 3) return [];
  const named = FEATURES.filter((k) => plain(`${FEATURE_LABELS[k]} ${ALSO[k]}`).includes(want));
  return phases.flatMap((f, phase) => named.map((feature) => ({
    phase, feature, ...f[feature], glob: `phases.${phase}.${ROWS[feature]}` })));
}
