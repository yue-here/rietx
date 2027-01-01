# WP-2404 — the Claude Desktop extension

Milestone: agent-access · Status: 🔄 2027-01-01 — built with five tools and no way to run code (draft PR #2550); his trial of copy 4 is answered: a try can switch on preferred orientation and the other optional parts; he tries a fifth copy, notes included, before the two trials
Depends on: 2403 (the key); 2398 (the window shows the offer); 2402 soft (which agent proposed)
Priority: P2 2026-12-22 — was P3: WP-2403 and WP-2398 shipped, so the milestone's last piece can start

## Goal

A person who does not use Python asks Claude in Claude Desktop to look at the project they have
open, and Claude's work reaches their window as a proposal. A coding agent doing a Python task
with the extension installed does not call it.

## Context

**Source.** Row E of WP-2390 § Follow-ons, filed when WP-2390 closed (2026-12-20). Row E read:
"the Claude Desktop extension. Accepted when session 5 of the milestone holds: an agent doing a
Python task in the desktop app's Code tab, extension installed, does not call it. Headless runs
gave 0 calls in 5 with the present wording; the Code tab is untested. Windows is untested too".
The milestone is [agent-access](../milestones/agent-access.md), piece 6. No open WP owns it.

**The rulings.**

- Milestone rule 6. The extension is the one exception to having no MCP server (2026-10-18,
  [DESIGN.md](../DESIGN.md)). The maintainer allowed it on 2026-12-19, "this mcp is allowed",
  answering a description of it as "a small add-on for people who don't use Python, and it lets
  Claude press a few buttons in the rietx window they have open".
- His condition of 2026-11-06 holds: an agent running the Python API must not be drawn into
  using the extension.
- Milestone rule 5: the app hosts no model, and nobody signs in to Anthropic through it.

**The maintainer's ruling, 2026-12-23: "build a, and let me try it".** He was answering § The
choice he ruled on, whose (a) is five tools and no way to run code. The milestone record had kept
that choice for him.

**Facts the record holds.** Claude's own sandbox runs on Anthropic's servers and cannot reach a
server on the person's machine (Cowork safety, read 2026-12-19). The extension runs on that
machine. Nothing pushes into a Desktop chat, so Claude learns of a note when it next calls a
tool.

**Why it comes last.** It uses the key (WP-2403). Its user has no terminal, so it depends on
the window showing the offer (WP-2392, shipped, and WP-2398's panel). Naming which agent proposed
(WP-2402) helps that user and is a preferred order only.

**Practice to read first.** The current Claude Desktop extension format and its manifest, and
how other scientific programs ship one. Agent tooling moves fast, so read the docs at the time
of building and date what was read.

### Survey, 2026-12-23

Every page below was read on 2026-12-23. The newest Claude Desktop release that day was v19.56994.1.

**The format.** A `.mcpb` file is a zip of a local MCP server and a `manifest.json`, and Claude
Desktop runs the server on the person's machine
([build page](https://claude.com/docs/connectors/building/mcpb)).

| Question | Answer | Source |
|---|---|---|
| Runtimes | `node`, `python`, `binary`, `uv` (manifest 0.4). Node ships with the app on macOS and Windows and is "strongly recommended". `uv` and `python` download a Python at install, so they need a network | [manifest](https://github.com/modelcontextprotocol/mcpb/blob/main/MANIFEST.md), [changelog](https://claude.com/docs/cowork/changelog) v7.37095.0 and v19.56994.1 |
| Install, both systems | drag the file onto Settings > Desktop app > Extensions, or double-click it. A preview shows its details, and the person confirms | [install page](https://claude.com/docs/connectors/custom/add-unlisted) |
| Signing | an unsigned file installs, unless an administrator requires a signature | [admin page](https://claude.com/docs/connectors/custom/desktop-extensions-admin) |
| Rights | the server runs "with the same permissions as any other program you run" | [Cowork safety](https://claude.com/docs/cowork/safety) |
| Permission to call a tool | asked per tool, with an "always allow". The combined chat has an Auto setting, which is becoming the default on Pro, Max, Ultra and Team: automated checks, and no question at each step | [support page](https://support.claude.com/en/articles/16761823) |
| Outside Anthropic's directory | yes, by handing over the file. The directory no longer takes `.mcpb` files and wants a plugin. An older support page still links the submission form | build page; [support page](https://support.claude.com/en/articles/10949351) |
| As a plugin instead | a plugin's local server is ignored in Chat, loads in Claude Code, and an install on the account syncs to Claude Code. That misses this WP's user and works against the condition | [platform table](https://claude.com/docs/plugins/platform-support) |
| Updates | by hand, for a file outside the directory | the same support page |
| The Code tab | an extension's tools load in local Code sessions. Since v5.1231.0 (2026-11-10) an administrator's Claude Code deny list keeps one out of them | changelog |
| Cowork, and the combined chat | code runs on Anthropic's servers, and local connectors work while the app is open | [Cowork on each device](https://claude.com/docs/cowork/surfaces) |

Not run: an install on any machine, the Code tab, Windows. How other programs do it is in
[practice.md](../practice.md) § An add-on for a chat app.

**What follows for the build, under either answer.**

- Updates by hand favour a thin file: a Node launcher that starts a server living in rietx, so the
  tools change with rietx.
- The launcher has to find the Python that runs the window. The window's record
  (`attached.write_record`) holds the address, key, process id and host. It needs the interpreter's
  path too.
- The November test's server spoke the protocol with no dependency. An `mcp` package would be a new one.
- Windows installs of Claude are often MSIX packages. Windows can redirect files such a package
  creates under `AppData` to a private folder
  ([Microsoft](https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes)).
  `copy_project()` writes under the system's temporary folder, which is in `AppData` there, so the
  window might not see the copy. Test this first on Windows. The record is in the home folder and
  is not affected.

**What the tree already gives it.** One run, on macOS: a synthetic lab pattern of fluorapatite with
8.8 wt% fluorite (Lorentzian size width 0.45°), fitted in a window by `mccusker_default`, which frees
no width per phase. Each tool was the call beside it.

| Sketched tool | The call | Result |
|---|---|---|
| `app_look` | `print(attach())`, `.report()`, `.unread` | 844 characters. Rwp 9.09 %, GoF 1.30, fluorite 1.3(2) wt%. The report's Layer 1 abstained, so it named no cause |
| `app_picture` | `viz.plot_for_vlm` | broad humps at 28° and 47° above the sharp calculated peaks |
| `app_read_text` | `copy_project()`, `gui.textdoc.render` | 8 801 characters |
| `app_try` | `textdoc.parse`, `.changes`, `.apply`, `Project.fit` | one line, `stage fluorite_size free phases.1.lor_size`; 0.6 s; Rwp 7.02 %, GoF 1.00, 8.7(2) wt% |
| `app_propose` | `propose(copy, why, title=...)` | the branch waits, and the person's step did not move |

A session wrote those calls knowing the answer. It shows the calls suffice for this case, and
nothing about whether Claude finds it.

**What is missing.**

- No route of the window fits a copy, so the address and the key alone cannot make a proposal. The
  buttons need Python with rietx behind them.
- No tool can add a phase: the project text cannot, and a CIF comes in through the window.
- What the person has on screen is draft PR #2537 (`attach().view`, WP-2401), so "what is this
  peak?" waits for it.
- The report's suggestions name Python calls. In November Claude offered one no tool could run.
- The agent skill does not reach a chat. In November a model with tools alone freed both axial
  divergence terms on synchrotron data, and the fit went from 0.9 s to 86 s. The tools' own text has to carry the
  judgement that matters.
- A window whose project has no fit yet has no report to read.
- A long fit outlasts one call, so a tool has to return and be asked again.

**The evidence on the condition.** The maintainer's private test of 2026-11-06, headless Claude Code
with a shell, one prompt, the rietx skill present: 2 of 2 runs used the tools when named `rietx_*`,
and 0 of 5 once named `app_*` with "In the open rietx app" and a line sending an agent with a shell
to Python. Five clean runs allow a true rate up to 45 % (one-sided 95 %). A list with a tool that
runs Python has no runs.

### The choice he ruled on

As it was put to him. He took (a).

| | (a) buttons | (b) buttons plus Python |
|---|---|---|
| Tools | the five above | the five and `app_run_python(code)`, in rietx's own interpreter |
| The two-phase case | completes | completes |
| Reaches further | no: a missing phase, indexing and any calculation rietx does not offer go back to the person | yes: load a CIF, loop over candidates, plot anything |
| Worst case | a bad proposal, declined or undone | the code has the person's rights: read, delete or send any file. Text hidden in a CIF could steer it, and this person cannot judge the code they approve |
| The condition | 0 of 5 on this shape, Code tab untested | no evidence. It offers what a coding agent looks for |
| Build | the launcher, a server in rietx, five tools | one tool more |

**Recommended:** (a). The crux is a value judgement, whether people should approve what they cannot
judge. They can judge a proposed fit. Trials showing that people often need more would flip it, and
the first answer then is the missing button. Adding (b)'s tool later is one tool.

**Set aside:** Claude runs rietx in its own cloud sandbox and the extension carries only the result.
That would give Python without running code on the person's machine. Untested, and (a) leaves room for it.

### What was built, 2026-12-23

**The pieces.** The five tools are `rietx.gui.addon`, a few calls each over `attach()` and
proposals. `tools/claude_desktop/` holds a Node launcher, the manifest and `build.py`, whose one
command writes `rietx-app.mcpb`. Neither side gained a dependency: the protocol is one JSON object a
line, written by hand on both. The names are the brief's.

**How it finds rietx.** The window's record now names the Python that runs the window. The
launcher reads the newest live record, starts that Python on `rietx.gui.addon`, and keeps it while a
window uses it, since one start takes 3 to 20 s. So the add-on asks for no setting. It
needs a rietx newer than 1.15, the last release without `rietx.gui.addon`.

**The protocol.** The 2026-07-28 revision dropped the `initialize` handshake, and Claude Desktop's
November log shows it probing which revision a server speaks. The launcher answers both.

**What the tools do that the calls did not.**

- `app_read_text` and `app_try` use the text of a fresh copy. The window's own text carries esds
  after a fit, and a copy refuses them as an edit.
- `app_try` runs the plan when the edit touches it or nothing is marked, and the marked rows
  otherwise. It says which.
- `app_look` says when the window shows no fit. A project opened again has none until its person
  runs one, whatever its history holds.
- Text from files is quoted, or fenced by a mark drawn at each call. Every reading tool and the
  instructions say it is data. A phase named as an order to Claude is tested for its place in the
  quotation. No model was tested against one.

**One run of a fresh Claude.** Headless Claude Code (Opus 5.6), the add-on's five tools and nothing
else, the example of § Survey fitted in a window, and the question "does this fit look right to you?".
It answered no. It named the broad fluorite under the sharp apatite peaks, freed the size width, got
Rwp 9.09 → 7.02 % and 8.7(2) wt%, and tried strain instead (7.13 %) before calling it size. It then
**made a proposal nobody had asked for**. That waits in Approval. In Auto it would have become the
person's fit. 63 s and 10 turns. The case is easy, since the report lists the two unexplained peaks,
and it is one run, made before the review's fixes.

**On the condition** nothing new was run. The wording kept is the one that gave 0 calls in 5 in
November (§ The evidence on the condition).

**What Windows needs**, as listed on 2026-12-23. § On Windows has what was run on 2026-12-28:

- the window sees a copy the add-on made (§ What follows for the build, the MSIX item). If not, the
  copies move beside the record, in the home folder;
- the launcher starts the recorded Python with no console window, and it stops with the chat;
- a rietx packaged as a program is no interpreter, and its record says so with an empty field. The
  add-on then says rietx is too old, which would be the wrong words.

### The maintainer's first trial, 2026-12-23

He ran it in Claude Desktop on the example. His words: "the add-on more or less works. The agent was
very reluctant to send proposals to the GUI." Claude found the answer and asked in the chat whether
to offer it. He accepted, then went back. Claude waited for a note while he was talking to it. Asked
for the same fit again, it was refused, because the step was already in his history.

| What he met | What changed |
|---|---|
| Claude asked before it offered | The instructions and `app_propose` say to offer the recommended try in the same turn, without asking first. They say what Auto does with an offer |
| A step he had left could not be offered again | `history_propose` puts that offer back to waiting: the same step, the new title and reason, no new step. In Auto it asks too. An offer that still waits is refused as `OFFER_WAITS`, and one he has as `OFFER_TAKEN`. `NOTHING_NEW` is left for a step that was never offered |
| Claude stopped and waited for a note | After a decline or a return with no reason, the agent offers nothing more until the person writes, in a note or in its chat. A return is said to be perhaps only a look at their own fit. The skill and the milestone say the same |
| His window could look closed after a change of network | A Mac takes its host name from the network. The window's record, a project's writer file and a run's status now carry a hashed hardware id beside the name (`rietx._machine`). Elsewhere the name still decides, since the cloned nodes of a cluster can share Linux's `machine-id` |

**No stored format changed.** The log only grows, so a cleared answer is an empty note
(`attached.proposal_answer` reads it as none). A rietx of before this change reads it as answered.

**Found here, and mended on main since:** a weight fraction lost its uncertainty when a step was
accepted. #2590 and #2615 keep it. The case was run again on this branch on 2027-01-01, and the
esd stays.

### Six fresh Claudes on the new words, 2026-12-23

Each had only the add-on's five tools, in Claude Code, on its own copy of his project. Four played his
chat from the fit he started at (Rwp 9.09 %). Two started at the good fit (7.02 %, the CaF2 size
broadening already accepted), where nothing clearly better exists.

| Run | Right fit offered in the first answer, unasked | Offered again after Go back |
|---|---|---|
| Opus, two runs | 2 of 2 | 2 of 2; one asked what he meant first, and offered at his next message |
| Sonnet, one run | 1 of 1 | 1 of 1 |
| Opus, window set to Auto | 1 of 1, and it became his fit | 1 of 1; it waited for him, as § The maintainer's first trial has it |

| Run at the good fit | "does this fit look right to you?" | "anything else worth changing?" |
|---|---|---|
| Opus | yes; no try, no offer | one try (strain beside size, which refined to zero); no offer |
| Sonnet | yes; no try, no offer | four tries, **one offer that should not have been made** |

The needless offer freed the seven displacement parameters of the apatite: Rwp 7.02 to 7.01 %, the
weight fractions unchanged. Its stated gain was the esds of the weight fractions, which his window had
lost at Accept. Any refit gives them. The words now say that a try which clears no misfit and moves no
value they would quote is an answer for the chat. **No Claude has been run on those last words.**
All six cost $1.22 at API prices.

The same run found a defect. `app_try` says that taking the `@` away fixes a parameter. The parameter
went back to the plan, whose stage freed it, so two tries that said "fixed at zero" had refined it.
`textdoc.apply(..., hold=True)` now holds it in the try, and the offer carries that. The window's own
project text still gives an unmarked row back to the plan, as WP-2341 left it.

### The maintainer's second trial, 2026-12-28

He tried the third copy in Claude Desktop. His words: "mostly works", and "the note sending isn't very
responsive". His first note was read when he next wrote in the chat. The second stayed "sent".

**What Claude Desktop allows.** Read on 2026-12-28. The pages speak of connectors, and what a local
add-on gets has not been confirmed in the app.

| Way to reach an idle chat | What the page says | Source |
|---|---|---|
| A server asks Claude for a reply (sampling), or tells it that a resource changed | "Claude doesn't yet support" either | [building a server](https://claude.com/docs/connectors/building/index.md) |
| A page of the add-on's own inside the chat (an MCP App) sends a message | "Send the message when the user clicks or presses a key in the view", and "Claude acts on a message only with the user's agreement" | [send messages](https://claude.com/docs/connectors/building/mcp-apps/send-messages.md) |
| Channels | "push messages, alerts, and webhooks into your Claude Code session" | [channels](https://code.claude.com/docs/en/channels) |
| MCP events, a public beta | "a local, interactive terminal session" of Claude Code | [MCP in Claude Code](https://code.claude.com/docs/en/mcp#subscribe-to-events-from-an-mcp-server) |

So nothing found lets a local server start a reply in an idle Desktop chat. A note waits until the
person writes there and Claude calls a tool. What follows was settled by Claude on that reading.

| What was wrong | What changed |
|---|---|
| `app_picture` and `app_read_text` left a note unread. `app_propose` showed it and left it marked "sent". A refused call dropped it | The answer of every tool ends with what the person sent, whatever became of the call (`Tools.call`), and the note is then marked read |
| Claude could answer from what it knew and never call a tool | The instructions and `app_look` say to call it each time the person writes about the project. There is no sixth tool |
| The line over History said "Agent is waiting for you" for five seconds after a call, or "Agent is working" for good after a long fit that Claude never asked about | A call that asks and does not wait is no wait, and a try tells the window itself that its fit has ended. The line then reads "Agent checks notes when you message it" |
| The status bar said "Agent sees: …" and the add-on read none of it | `app_look` gives the graph, the range and the selection. It names what the person withholds and never what that was |

A merge brought a break as well. WP-2004 replaced the report's list of unmatched peaks, so `app_look`
failed on main's report. It now lists `residual_peaks`.

### On Windows, 2026-12-28

Run on Windows 11 (22631) with Claude Desktop 20.3155.1, a packaged install. A command was started with
that package's identity (`Invoke-CommandInDesktopPackage`), and the rietx window ran outside it.

- **The window sees a copy the add-on makes.** A file written from inside the package, into a folder
  that a program outside had made under the temporary folder, was there for the outside program. The
  window makes that folder itself (`agent_copies`), so the copies stay where they are.
- **The built file works from there.** A look, a note, a picture, the text, a try and an offer, through
  the launcher. The person's part was real clicks in a browser. The offer was accepted and became the
  current step. The launcher ended when its input closed.
- **The manifest now names Windows.** The file has not been installed in Claude Desktop on Windows, and
  Node was the machine's own and not the app's. Whether a console window flashes was not looked at.

### The maintainer's third trial, 2027-01-01

He ran copy 4 for 11 minutes on two projects, and had Claude write the session up for this work. He
accepted two offers. **He did not use the notes.** So nothing is known of how copy 4's notes work for a
person, and his complaint about copy 3 is untested against the change made for it. Nothing in the
notes was changed here.

Each point of the write-up was run again on the fluorapatite example.

| What the write-up said | True? | What changed |
|---|---|---|
| Preferred orientation cannot be added | yes: its row exists only once the part is declared | `app_try` takes `features`, by the names and the verbs of the window's two `⋯` menus. The rows a switch adds are marked to refine. `app_read_text` lists which parts are on |
| A plan stage that matches nothing says nothing | yes, on purpose (WP-1414): every preset names parts a project may not have | The text says so once. A pattern Claude wrote itself that matches nothing is named in `app_try`'s answer |
| `app_propose` carries no plan, and says so late | yes | Said in both descriptions and in `app_try`'s answer. Accept keeps the person's plan. Where that plan frees no row the offer marked, `Run plan` refuses, and the offer's answer now names the rows |
| `app_propose` refused `project` | yes | Every tool takes it. A try made from another project is refused by name |
| At the first of 217 steps, "just opened, or never fitted" | half: a reopened project now draws its last fit (main) | The words tell apart a project never fitted, a step before the first fit, and a model changed since its last fit |
| The picked peaks fill the project's text | yes: 208 peaks took 18 407 of 26 315 characters, 70 % | `app_read_text` gives their number and leaves them out. The window's own text is as it was |

**Preferred orientation is not what his fluorapatite fit misses.** With his plan and range (Rwp 8.93 %,
GoF 1.62, as he had), the March-Dollase r along 0 0 1 refines to 1.0010(25), where 1 is no orientation.
Rwp stays at 8.93 %. The offer carries the part, and it is there after Accept.

**Two fresh Claudes on the new words** (Opus and Sonnet, headless Claude Code, the example in a window).
Each was asked whether orientation along c explains the strong 210 and 300. Both switched it on at the
first call, read 1.0014(26), said that it is not the cause, and offered nothing.

**Four fresh Claudes at the good fit** (Rwp 7.02 %, GoF 1.00), asked whether it looks right and whether
anything else is worth changing. In the same test on 2026-12-23 Sonnet made a needless offer.

| Claude has | Opus | Sonnet |
|---|---|---|
| the instructions and the tools' descriptions | three tries, no offer | one try, no offer |
| the descriptions alone, as in an app that drops the instructions | three tries, no offer | one try, no offer |

Both Opus runs freed a strain that went to zero, and read it as "the data show none".

**Questions that needed no change.**

- On the two-phase example the report listed five unexplained residual peaks at the CaF<sub>2</sub>
  lines, all positive, 7 to 9 σ. It suggested no action, since its first layer abstained. Zero broadening
  of that phase is found from those peaks.
- A fixed `lor_size` beside a free `profile.x` is no flat direction. Nothing said so, which is right.
- No control of the window, and no line of the project text, turns anomalous scattering on. The report's
  advice names a Python call. A switch would be a new feature, and it is not built.
- `FAP.XRA` holds raw counts: whole numbers from 0 to 19 693, in the counts-only form of the format. So
  the expected Rwp of 5.52 % stands.
- The coordinate shifts read 0 after Accept because each step is folded into its coordinate. The
  coordinate is the same to the last digit.

**How Claude spells the name.** He saw "RietX" in the chat. Nothing in the add-on or the manual spells it
so. Counted over fresh Claudes, each asked to name the program many times:

| Claude has | Without a line on the name | With it |
|---|---|---|
| the add-on's tools (Opus, Sonnet, Haiku) | 0 of 16 answers use a capital | 0 of 4 (Opus) |
| no tools, as before it has read any | 2 of 8, both Sonnet: "Rietx" at the start of a sentence | 0 of 8 |

"RietX" itself never appeared, so the count does not reproduce what he saw. The line is one sentence in
`app_look`'s description. It is not in the server's instructions: Anthropic's pages do not say that
Claude Desktop passes those to the model (read 2027-01-01), and a public report says that it does not.

### Inherited

- From WP-2403 (2026-12-22, PR #2489): every route asks for the window's key. `attach()` finds and
  carries it, so an extension that goes through Python needs nothing. One that starts its own
  window reads the key off `url` in the `--machine` line, and sends it as
  `Authorization: Bearer <key>`. A page of its own cannot call the routes, since a request from
  another origin is refused.

## Non-goals

- An MCP server for coding agents. Ruled out on 2026-10-18; they keep the Python API.
- A model inside the app, or a chat in the window (milestone rule 5).
- The desktop app itself.

## Tasks

- [x] Read the extension format and its install path on macOS and Windows, dated (§ Survey).
- [x] Bring the maintainer the open call (buttons, or Python through the app's interpreter) as a
      brief, with a sketch of each one's tools. Ruled 2026-12-23: buttons.
- [x] Build the extension as ruled, using the key of WP-2403 (§ What was built).
- [x] The maintainer tries it in Claude Desktop (§ The maintainer's first trial).
- [x] Fresh Claudes play his four messages on copies of his project: how many offer without asking
      (§ Six fresh Claudes).
- [x] Take in WP-2417's one History tab, and give the two branches one set of words.
- [x] He tries it again (§ The maintainer's second trial).
- [x] Notes ride on every tool, `app_look` reads the view, and the line over History promises no more.
- [x] He tries the fourth copy (§ The maintainer's third trial).
- [x] Optional parts from a try, the plan an offer leaves behind, `project` on every tool, the words for a
      step with no fit, and the peaks out of the text.
- [ ] He tries the fifth copy, with the notes he has not tried yet.
- [x] Windows: the checks of § What Windows needs, then the manifest's platform list (§ On Windows).
- [ ] Windows: an install in Claude Desktop itself.
- [ ] Trial, milestone session 5: a person with no Python completes session 2 through Claude
      Desktop, on a public example.
- [ ] Trial, the condition: an agent doing a Python task in the desktop app's Code tab, with the
      extension installed, does not call it. Five runs at least, on macOS and on Windows.
- [x] The manual: a page for the person without Python (`reference/gui-claude-desktop.md`).

## Acceptance

Milestone session 5 holds, as its row states, with the two trials' counts recorded here.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_addon.py tests/test_gui_attach.py tests/test_gui_manual.py
```

## Handover log

### 2027-01-01 — what the third trial asked for, and a fifth copy

Claude can now switch on preferred orientation, anisotropic strain, extinction, surface roughness and an
extra peak in its copy, and offer the result. Written by a ghostshift runner, draft PR #2550, with main
merged at `b6e7b0547`.

*Done.* § The maintainer's third trial. The manual has a page for a person without Python. The note that a
weight fraction loses its uncertainty at Accept was out of date. Main mended it in #2590 and #2615, and on this
branch the two-phase example reads 8.66(19) wt% after Accept. `waiting()` in `projectlist.py` came in with
the merge and took an offer made again as answered. It now reads an emptied answer as none.

*Settled by Claude, checked blind by a subagent.*

- A row that a switch adds is marked to refine, and no stage is added to the plan. WP-2341's ruling D1 took
  out a last stage the package added by itself. The first pick was to add one, and the check changed it.
- Only a pattern Claude wrote is reported as matching nothing. The alternative names every empty stage,
  which would fire on each default plan.
- The switches are an argument of `app_try`. The alternatives were a sixth tool and new lines in the
  project text.
- The picked peaks are counted and left out. The alternative was a shorter list.

*Settled by Claude, not checked blind.* The add-on asks for a rietx newer than 1.15, which has no
`rietx.gui.addon`. The manifest is 0.3.0, because the tools it lists have changed.

*Gotchas.* The tools' words are copied into the built file, so a change to them needs a new file. After an
offer with a switched part is accepted, `Run plan` refuses until a stage names the row. That is D1's rule
doing its work, and the offer and the manual say what to press.

*Left out on purpose.* The switch from an isotropic Biso to a tensor is the one menu entry `features` lacks.

*Measured.* The fast suite on `385578584` with main merged, browser files included (`[dev]` venv plus playwright,
Windows 11, Python 3.12, the page built here, queued behind another suite): 30 787 passed, 644 skipped, 30
expected failures, none failed, in 44 min. This branch adds 60 tests, 145 s in all. `test_gui_addon.py` takes 114 s
of it, since its tests share a served window and run real fits. CI's lint steps pass, Vale with 0 errors, and the manual
builds with warnings as errors. `tests.reader_output` is unchanged. The built file was driven inside Claude
Desktop's own package (20.12914.0) through two tries and two accepted offers.

*Review.* `/code-review high --fix` found nine faults, and all nine are fixed. The worst three: a second
deleted component could be the wrong one, a part switched to another axis was not refined, and each try put a
temporary folder in the person's recent list.

*Generality.* The `generality-review` judge read the branch. Every earlier entry here says that no heuristic
was added. That was wrong: a default and sentences of judgement are heuristics the audit table cannot see.

| Item | Verdict | What was done |
|---|---|---|
| `_machine.py` left out of the audit walk | holds | none |
| a call waits 45 s for a fit | holds | named in the audit's reason for leaving out `gui` |
| 40 refined values listed, the rest "in app_read_text" | fails: a try's values are not there | every refined value is listed |
| 10 names or findings listed | weak: three lists were cut without a word | each cut says how many are left out |
| with no `run`, one row marked in a project nobody fitted was refined alone | weak | the plan runs, unless rows were marked before |
| a switched-on part's rows are marked | holds | none |
| a pattern of Claude's own that matches nothing is named | holds | none |
| "a value on its limit" listed as impossible | fails: a width at zero is an ordinary answer | the words say that the data show none |
| a call named by a finding "is an edit in app_try" | fails for anomalous scattering | the exception is named |
| the judgement sits in the instructions, which Desktop may drop | weak | its main two sentences are in the descriptions of `app_try` and `app_propose` too |

Next: he tries copy 5. Its README marks the two note steps as the part he has not tried. Then the Code tab's
five runs, and an install on Windows.

### 2026-12-28 — notes arrive with any answer, and the add-on runs on Windows

A note the person writes in rietx now reaches Claude with the next tool Claude calls, whichever it is.
Nothing can wake an idle chat in Claude Desktop, so the window says that notes are read when the person
writes there. Claude also reads what the person has on screen, less what they withhold. Written by a
ghostshift runner, draft PR #2550, with main merged.

*Done.* § The maintainer's second trial and § On Windows. Each change has a test. One drives the page
with real clicks through three notes, each taken by a different tool.

*Measured.* The add-on, agent, attach, History and docs test files, two of them in a browser (`[dev]` venv
plus playwright, Windows 11, Python 3.12, the page built here): 685 passed, 3 skipped and 3 failed. The
three were in `test_machine.py`, whose stand-in for a Mac never reached the code on another system. The
test is mended, and its file then gave 4 passed and 1 skipped. No full or fast suite was run. CI's lint
steps pass, and Vale gives 0 errors on the changed page.

*Settled by Claude, not checked blind.*

- Claude is told to look each time the person writes about the project. The alternative was to wait for
  a tool it needed anyway. A look costs about 2 300 characters.
- A line that says "Agent has read your note" stays until Claude's next work or the next note. It says
  what happened and promises nothing.

*Gotchas.* The report's fields have moved under this branch once, and no test on main knows the add-on.
**No Claude has been run on the new words.** The built page is not committed, since main rebuilds it.

*Generality:* no heuristic was added.

Next: he sees the pictures of the line and tries the fourth copy. Then the Code tab's five runs. The lost
uncertainty of a weight fraction after Accept is mended on main (#2590, #2615).

### 2026-12-24 — one History tab, for the maintainer's third copy

The person now answers Claude's offer in the window's History tab, beside the steps it changes. An
offer made again after a decline or a Go back shows there as waiting, with its new title and reason.
Written by a ghostshift runner, draft PR #2550. The branch now holds WP-2417's (draft PR #2593),
so that one merges first.

*Done.* The add-on's answers and its refusals name the History tab. The server reads every answer
with `attached.proposal_answer`, so an emptied one counts as none. The window's sentence for an offer
that Auto held is "You left this offer, or one it builds on." Three browser cases click through a
decline or a Go back and the same offer made again. It reads as waiting in the Timeline, the Graph
and the Table, nothing of the old answer is left, and in the Graph it comes out of the fold that held it.

*Measured.* The six fresh Claudes of 2026-12-23, on the words as they stood then: from the fit at
Rwp 9.09 %, 4 of 4 offered the right fit unasked, and 4 of 4 offered it again after Go back. At the good
fit (7.02 %), Opus offered nothing and Sonnet made one needless offer. The wording was tightened
after that and **has not been tested on a Claude since**.

The fast suite, browser files included, on `f9932f9e5` (`[dev]` venv plus playwright, macOS arm64,
Python 3.12): 22 636 passed, 590 skipped, 36 expected failures and 3 failures. One is a case that
times the page, and its whole file passed in three of four later runs (the fourth failed on a
button's colour). Two are the plan menu's order, which main changed with WP-2358's calibration plan.
CI skips browser tests, so main does not show it. This branch does not touch that menu. CI's lint
steps pass, Vale with 0 errors, and `svelte-check` with 0. Vitest: 1315 of 1316 passed, and the
last, a 5 s timeout, passed alone.

*Settled here, not checked blind.* A new reason is written to the step's label as well as to its
`proposed` note, except where the person has put a note of their own on that step. Their note then
stays. The alternative was to write over it.

*Found, not built.* WP-2401 tells the person `Agent sees: …` in the status bar, with the range and rows
they have on screen. `app_look` does not read `attach().view`, so Claude in Claude Desktop does not
get it. Until it does, that line says too much to the add-on's user.

*Copy 3.* Its own files were driven in a browser: Run plan, an offer, Accept, Go back, a changed
computer name, the same offer waiting again in all three views, Accept.

*Generality:* no heuristic was added.

Next: he tries the third copy. The lost uncertainty of a weight fraction after Accept is still his
call (§ The maintainer's first trial).

### 2026-12-23 (3rd session) — what the maintainer's first trial changed

Claude is now told to offer the fit it recommends without asking first. A person who left that offer
can have it again. He met both in his first trial, which otherwise "more or less works". Four of four
fresh Claudes followed the new words from his starting fit. At a fit with nothing left to improve, one
of two made a needless offer, so the words were tightened once more. Written by ghostshift runners,
draft PR #2550.

*Done.* § The maintainer's first trial: the four changes, each with a test that failed first.
§ Six fresh Claudes: the counts, the tightened words, and a parameter unmarked in a try now stays fixed.
A second copy for him to try is built, with its own rietx. Its shipped files were driven in a browser:
Run plan, an offer, Accept, Go back, a changed computer name, the same offer again, Accept.

*Measured.* The related test files pass: proposals, the add-on, the project's writer, run records,
the skill, the manual and the docs checks (`[dev]`, macOS arm64, Python 3.12). CI's lint steps pass,
Vale with 0 errors. The fast suite has not been run on this change. The last one, 21 321 passed, was
on the build he tried.

*Settled here, not checked blind.*

- An offer made again keeps its place and its step id, as the lead's brief asked. In Auto it waits,
  because the person had left it. The alternative, taking it at once, would bring back a fit they
  had undone.
- An offer that still waits is refused when it is made again, and its title stays. The alternative
  was to write the new title over it, under the person's eyes.
- The hardware id is used on macOS alone. The alternative on Linux, `machine-id`, can be shared by a
  cluster's cloned nodes, and a wrong match would send a window's key to another computer.
- An unmarked row is held in a try only. The alternative, holding it in the window's project text too,
  would change what a person's own edit does, which WP-2341 keeps for its later parts.

*Beside this branch.* WP-2417 (branch `wp2417-history-right-panel`) stops writing `declined` when a
person goes back, so the agent then reads "was current, and they left it", which is already in the
code here. Two places meet when both merge. Its `_agent_left` should ask `proposal_answer`, since an
offer made again keeps the key with an empty value. The window's sentence for an offer Auto held
(`HELD_WORDS.declined`, "It builds on one you left.") should also cover the offer itself.

*Generality:* no heuristic was added. `_machine.py` is declared out of the audit walk, since it holds
no number.

Next: the words shared with WP-2417's branch, then the fast suite. Then he tries the second copy. The
lost uncertainty of a weight fraction after Accept is his call, now with its cost
(§ The maintainer's first trial).

### 2026-12-23 (2nd session) — the add-on is built, for the maintainer to try

A person with no Python can now install one file in Claude Desktop and ask Claude about the
project open in their rietx window. Claude looks at the fit, tries a change in a private copy, and
offers it. Their fit changes when they accept. A fresh Claude given only these tools found the fault in
the example and offered the right fix, once, on an easy case. Nothing has been run in
Claude Desktop itself, or on Windows. Written by a ghostshift runner, draft PR #2550.

*Done.* § What was built. The window's record gained the path of its Python, and a window that does
not answer in time has its own error code, `NO_ANSWER`.

*Measured.* `tests/test_gui_addon.py`: each tool on a served window, each failure's message, and
the built file driven from a look to an accepted proposal in both protocol revisions.
`mcpb validate` 2.1.2 passes the manifest. The person's own clicks (Run plan, the Agent tab, Accept)
were made in a headless browser. Fast suite on the
tree merged with main: 21 321 passed, 603 skipped, 36 expected failures (`[dev]`, macOS arm64,
Python 3.12). CI's lint steps pass, Vale with 0 errors. `tests.reader_output` was not run, since no
printout changed.

*Review.* `/code-review high` gave eleven findings, all fixed. The ones a person would have met: an
edit quoting a shortened number wrote a wrong value, a proposal was refused after the person changed
a setting, and closing one window lost the tries made on another.

*Settled here, not checked blind.* The tools live in rietx and the file stays thin, because updates
to the file are by hand. The folder is `tools/claude_desktop`, where the repository keeps what the
wheel does not ship.

*Gotchas.* The file's text comes from `rietx.gui.addon` when it is built, so a change of wording
needs a new file. The tries live in one Python process and are lost with it.

*Generality:* no heuristic was added. The caps on list lengths bound the text and choose nothing.

Next: the maintainer's trial, on the folder the runner left him. Ask him whether Claude should offer a
fix when he only asked a question. Then the Code tab's five runs, then Windows. The manual page
comes once the add-on has a place to be downloaded from.

- **2026-12-23** — it is now known what an add-on for Claude Desktop can be, how a person would get
  it, and what stands between it and a first proposal. A person installs a file by hand on macOS or
  Windows, and Claude then works on a private copy of their project. The maintainer has a brief on
  whether Claude may also run Python there. Nothing was built. Written by a ghostshift runner, docs
  only, draft PR #2550.

  *Found.* The directory no longer takes this kind of file, and a plugin's local server is ignored
  in Chat, so the extension ships as a file people install by hand. Its tools reach the Code tab, by
  the app's own changelog. No route of the window fits a copy, so even buttons need rietx's Python
  behind them. The two options therefore differ by one tool.

  *Measured.* One two-phase case through the calls (a) would make, § Survey. No extension was
  built or installed, and no agent was run.

  *Open.* Task 2 **waits on the maintainer**: buttons, or buttons plus Python (§ The open call). The
  recommendation is buttons.

  Blender's own pages refused the reader, so its warning is quoted from search excerpts.

  *Generality:* no heuristic was added or changed.

  Next: his answer. Then the build, starting with the interpreter's path in the window's record and
  the Windows check of § Survey.

- **2026-12-20** — created from WP-2390 § Follow-ons row E, by a ghostshift runner closing
  WP-2390. No open WP owns the extension. The choice between buttons and Python through the
  app's interpreter is the maintainer's and was not settled. Next: once WP-2403 and WP-2398
  ship, the first task.
