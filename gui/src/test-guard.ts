/** How long a test may wait on the page before it counts as stuck. A runaway
 * guard and never a timer: it is far past any wait a busy machine makes, and
 * inside `testTimeout` (`vite.config.ts`). vitest gives `vi.waitFor` 1 s. */
export const GUARD = { timeout: 60_000, interval: 20 };
