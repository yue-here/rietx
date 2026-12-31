/**
 * The edits on their way (WP-2431): one queue for the window.
 *
 * An edit takes some tens of milliseconds to land and a person goes on
 * working. ⌘Z pressed inside that time took back the step before the edit,
 * and a click on the Background graph was dropped. So whatever has to come
 * after an edit asks this queue:
 *
 * - `turn` runs its work once everything asked before it has finished. The
 *   Background graph's edits, an Apply and each step of ⌘Z take turns, so
 *   they happen in the order they were asked for.
 * - `sent` registers a request a panel made by itself. `api.ts` calls it for
 *   every route that edits (`editsProject`), so a new panel is covered
 *   without knowing of this file.
 *
 * Work inside a turn never awaits `turn` or `settled`, which would wait for
 * itself.
 */

export class Edits {
  private tail: Promise<unknown> | null = null;
  private out = new Set<Promise<unknown>>();
  /** Whether the last edit to finish changed anything. A refused one did not,
   *  so a ⌘Z that waited for it has nothing to take back. */
  landed = true;
  /** Told each history node an edit's answer names, in the order they land. */
  onnode: (node: string) => void = () => {};

  /** Nothing is on its way. */
  get idle(): boolean {
    return !this.tail && !this.out.size;
  }

  /** Everything asked for before now has finished, refused or not. */
  async settled(): Promise<void> {
    await Promise.allSettled([this.tail, ...this.out]);
  }

  /** Run `work` in its turn: at once where nothing is on its way. An answer
   *  of `false` says it changed nothing. */
  turn<T>(work: () => Promise<T>): Promise<T> {
    const mine = this.idle ? work() : this.settled().then(work);
    const done = mine.then((v) => { this.landed = v !== false; },
                           () => { this.landed = false; })
      .then(() => { if (this.tail === done) this.tail = null; });
    this.tail = done;
    return mine;
  }

  /** An editing request on its way. */
  sent<T>(request: Promise<T>): Promise<T> {
    const done = request.then((answer) => {
      this.landed = true;
      const { node_id: node, changed } = (answer ?? {}) as { node_id?: unknown; changed?: unknown };
      if (typeof node === "string" && changed !== false) this.onnode(node);
    }, () => { this.landed = false; }).then(() => { this.out.delete(done); });
    this.out.add(done);
    return request;
  }
}

/** The window's one queue. */
export const edits = new Edits();

/** The routes that edit the project, so ⌘Z waits for them. A sentence in
 *  `NOT_EDITS` says why each other route that writes is not here, and
 *  `edits.test.ts` holds the two to every such route `api.ts` calls. */
export const EDITS: readonly string[] = [
  "PATCH /api/params",
  "PATCH /api/structure", "POST /api/structure/aniso", "POST /api/structure/feature",
  "POST /api/structure/symmetry",
  "POST /api/structure/method", "PATCH /api/instrument", "POST /api/instrument/feature",
  "POST /api/project", "PUT /api/textdoc", "POST /api/history/checkout",
  "POST /api/peaks", "POST /api/peaks/add", "POST /api/peaks/move", "POST /api/peaks/remove",
  "POST /api/peaks/flag", "POST /api/peaks/refit", "POST /api/peaks/undo", "POST /api/peaks/redo",
  "POST /api/index/adopt",
];

/** The routes that put another project, or none, in the window's place. The
 *  edits on their way are the open project's, so these wait for them: sent
 *  after the switch, an edit would read and change the next project. */
const LEAVES: readonly string[] = [
  "POST /api/project/open", "POST /api/project/new", "POST /api/project/close",
  "POST /api/examples/open", "POST /api/examples/reset",
];

export function leavesProject(method: string, path: string): boolean {
  return LEAVES.includes(`${method} ${path}`);
}

/** Does this request edit the project? A view choice (`ui`) and a check of the
 *  text (`validate_only`) go by an editing route and edit nothing. */
export function editsProject(method: string, path: string, body?: unknown): boolean {
  if (!EDITS.includes(`${method} ${path.split("?")[0]}`)) return false;
  const b = (body ?? {}) as Record<string, unknown>;
  return !b.validate_only && !("ui" in b && Object.keys(b).length === 1);
}
