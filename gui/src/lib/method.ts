/** How each phase's intensities are fitted, as the Parameters panel words it
 * (WP-2393). The server decides the method, what can be chosen and why not
 * (`gui/method.py:choices`); this module computes none of it. */

export type Method = "rietveld" | "pawley";

export interface Choice {
  available: boolean;
  reason: string | null;
  /** the step an Adopt's structure would come back from */
  restores_from?: string | null;
}

/** One phase of `GET /api/structure`'s `methods` arm. */
export interface PhaseMethod {
  phase: number;
  method: Method | "lebail" | "extracted";
  choices: Record<Method, Choice>;
}

export const METHODS: { method: Method; label: string }[] = [
  { method: "rietveld", label: "Rietveld" },
  { method: "pawley", label: "Pawley" },
];

export const METHOD_WORDS: Record<PhaseMethod["method"], string> = {
  rietveld: "Rietveld", pawley: "Pawley", lebail: "Le Bail", extracted: "Extracted intensities",
};

/** The word a phase's band carries, which opens the menu that changes it. */
export const methodWord = (m: PhaseMethod | undefined): string => (m ? METHOD_WORDS[m.method] : "");

/** The menu's radio rows for one phase. A choice the phase cannot take is
 *  greyed with the server's reason; `wait` holds every row back. */
export function methodRows(m: PhaseMethod | undefined, wait: string) {
  return METHODS.map(({ method, label }) => {
    const c = m?.choices[method];
    const from = c?.restores_from;
    return {
      id: `method:${method}`, label, radio: true, checked: m?.method === method,
      disabled: !!wait || !m, dimmed: !!c && !c.available,
      title: wait || c?.reason || (from ? `Bring back the atoms from step ${from}` : undefined),
    };
  });
}

/** The mode a plan's name is resolved under: a project with some phases on
 *  Pawley is a Rietveld fit (`gui/method.py:plan_mode`). */
export const planMode = (method: string | undefined): string =>
  !method || method === "mixed" ? "rietveld" : method;

/** What the switch brought back, one console line each. */
export function methodNotes(answer: any): string[] {
  const out: string[] = [];
  if (answer.restored_from) out.push(`the atoms of step ${answer.restored_from} are back`);
  const n = answer.ticks?.length ?? 0;
  if (n) out.push(`${n} refine ${n === 1 ? "tick is" : "ticks are"} back`);
  if (answer.plan) out.push(`the plan is now ${answer.plan}`);
  return out;
}
