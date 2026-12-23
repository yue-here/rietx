# WP-2404 — the Claude Desktop extension

Milestone: agent-access · Status: 🔄 2026-12-23 — the format and other programs' add-ons surveyed (draft PR #2550); buttons or Python waits on the maintainer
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

**The maintainer's call, still open.** The milestone record, § The panel, "The Claude Desktop
user": "One choice is open until piece 6 is built, and it is the maintainer's. The extension
presses a few buttons in the window, as he allowed. Or it runs Python through the app's own
interpreter, as Blender's connector does inside Blender. The second is wider than what he
allowed." This WP brings him that call before building. It does not pre-decide it.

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

### The open call

It waits on the maintainer. His allowance covers (a), and (b) widens it.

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
- [ ] Bring the maintainer the open call (buttons, or Python through the app's interpreter) as a
      brief, with a sketch of each one's tools. Record his ruling. The brief is written
      (§ The open call) and waits on the maintainer.
- [ ] Build the extension as ruled, using the key of WP-2403.
- [ ] Trial, milestone session 5: a person with no Python completes session 2 through Claude
      Desktop, on a public example.
- [ ] Trial, the condition: an agent doing a Python task in the desktop app's Code tab, with the
      extension installed, does not call it. Five runs at least, on macOS and on Windows.
- [ ] The manual: a page for the person without Python.

## Acceptance

Milestone session 5 holds, as its row states, with the two trials' counts recorded here.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_attach.py tests/test_gui_manual.py
```

## Handover log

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
