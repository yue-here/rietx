/**
 * What a panel's pending edits keep when an Apply lands (WP-2378).
 *
 * An Apply took 14 to 84 ms where it was measured, longer on a busy machine,
 * and a person goes on editing meanwhile. So a panel notes the edits it sent,
 * and when the answer comes drops only those that still stand as they were sent
 * ({@link unsent}). An edit made since stays pending.
 *
 * One edit is easy to miss: a value put back to what the project held before
 * the Apply. A panel drops an edit that equals the stored value, and until the
 * answer comes the stored value is the old one, so the put-back would vanish
 * and the sent value land. Such an edit is kept while its key is in flight
 * ({@link put}).
 */

/** One edit reads as another: the same data, or the same number typed two ways. */
function same(a: unknown, b: unknown): boolean {
  if (typeof a === "string" && typeof b === "string" && a.trim() && b.trim()
      && Number(a) === Number(b)) return true;
  return JSON.stringify(a) === JSON.stringify(b);
}

/** The edits of `now` that the request carrying `sent` did not take. */
export function unsent<V>(now: ReadonlyMap<string, V>, sent: ReadonlyMap<string, V>): Map<string, V> {
  return new Map([...now].filter(([key, value]) => !sent.has(key) || !same(value, sent.get(key))));
}

/** {@link unsent} for edits of several fields under one key (an atom's
 *  coordinates, its names): each field is an edit of its own. `alike` says when
 *  a field stands as sent, which for a name is the same text and no less. */
export function unsentFields<F extends object>(now: ReadonlyMap<string, F>,
                                               sent: ReadonlyMap<string, F>,
                                               alike = same): Map<string, F> {
  const out = new Map<string, F>();
  for (const [key, fields] of now) {
    const went = (sent.get(key) ?? {}) as Record<string, unknown>;
    const left = Object.entries(fields).filter(([f, v]) => !(f in went) || !alike(v, went[f]));
    if (left.length) out.set(key, Object.fromEntries(left) as F);
  }
  return out;
}

/** `edits` with `key` set to `value`, or without it where that is the stored
 *  value and no request in flight is about to change it. */
export function put<V>(edits: ReadonlyMap<string, V>, key: string, value: V, stored: boolean,
                       sent: ReadonlyMap<string, V> | undefined): Map<string, V> {
  const next = new Map(edits);
  if (stored && !sent?.has(key)) next.delete(key);
  else next.set(key, value);
  return next;
}
