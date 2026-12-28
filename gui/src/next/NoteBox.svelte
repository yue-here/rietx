<script lang="ts">
  /**
   * The person's note to their agent, at the foot of the History tab while an
   * agent is attached (WP-2398, WP-2417). It goes with the 2θ range in view.
   */
  import { tip } from "../lib/keys";
  import { rangeText } from "./agent";

  let { range, waiting = false, onsend }: {
    range: [number, number] | null;
    /** the last one is still on its way */
    waiting?: boolean;
    /** false where it was not taken, and the words then come back */
    onsend: (text: string) => Promise<boolean>;
  } = $props();

  let draft = $state("");

  async function send() {
    const text = draft.trim();
    if (!text || waiting) return;
    draft = ""; // now, since the box takes the next words while this is sent
    if (!(await onsend(text))) draft = draft ? `${text}\n${draft}` : text;
  }
</script>

<form class="say" onsubmit={(e) => { e.preventDefault(); void send(); }}>
  <textarea class="textfield" rows="2" aria-label="Note to the agent" placeholder="Note to the agent"
    bind:value={draft} onkeydown={(e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); void send(); }
    }} title={tip("Type a note for the agent to read", "enter")}></textarea>
  <!-- its own line always, so a zoom moves nothing -->
  <span class="with">{range ? `Goes with ${rangeText(range)}, the range in view` : ""}</span>
  <button class="ghost" disabled={!draft.trim() || waiting} title={"Send the note\nEnter"}>Send</button>
</form>

<style>
  .say {
    flex: none;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 6px var(--s2);
    padding: 8px 12px 8px 16px;
    border-top: 1px solid var(--line);
  }

  .say textarea {
    grid-column: 1 / -1;
    resize: none;
  }

  .with {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--muted);
  }
</style>
