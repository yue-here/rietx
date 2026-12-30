/**
 * Why a file was not loaded: the sentence a person reads, and the reader's own
 * words for the Details under it (WP-2432, `gui/refusals.py`).
 */
export interface Refusal { message: string; said: string }

/** A failed upload as the page shows it. An error with no reader behind it,
 *  such as a lost connection, has no Details. */
export function refusalOf(exc: unknown): Refusal {
  const { message = String(exc), details } = (exc ?? {}) as { message?: string; details?: any[] };
  return { message, said: details?.find((d) => typeof d?.said === "string")?.said ?? "" };
}
