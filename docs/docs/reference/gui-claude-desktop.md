# Ask Claude about your open project

An add-on for Claude Desktop lets you ask Claude about the project open in your rietx
window. Claude looks at the fit, tries changes in a private copy and offers you the result.
You write no Python. Your own fit changes when you accept an offer.

## Requirements

- Claude Desktop on macOS or Windows.
- rietx on the same computer, newer than 1.15. {doc}`../start/install` has the commands.
- The add-on's file, `rietx-app.mcpb`. No rietx release carries it yet. Whoever looks after
  your rietx can build it from the source repository with
  `python tools/claude_desktop/build.py`, and send it to you.

## Installation

1. In Claude Desktop, open `Settings` and then `Extensions`.
2. Drag `rietx-app.mcpb` onto the page, and confirm.

To update the add-on, install the new file in the same way. What Claude can do in the
window comes from your installed rietx, so update both together.

## Ask about a fit

1. Open your project in rietx and press `Run plan`.
2. In Claude, ask a question such as "does the open rietx fit look right?" Claude Desktop may
   ask whether the add-on's tools can run.
3. Claude tries a change when it has one to suggest. The `History` tab in rietx shows the
   copy being fitted.
4. An offer waits in the `History` tab. Press `Compare` to see it over your fit, then
   `Accept` or `Decline…`. {doc}`gui-agent` describes offers, and the `Auto` mode that takes
   them without asking.

To ask about one peak, zoom to it in rietx first. Claude can read the range and the rows
you have selected. {ref}`gui-agent-sees` says how to keep them from it.

You can also write a note at the foot of the `History` tab. Claude reads it the next time
you write in its chat.

## What Claude can change

In its copy, Claude can:

- free, fix or set a parameter
- change the 2θ range, the excluded regions or the fit mode
- edit the stages of the plan
- switch on or off what the two `⋯` menus of the `Parameters` tab offer: preferred orientation,
  anisotropic strain, extinction, surface roughness, a broad background peak and an extra peak

An offer carries the fitted model and its settings. It does not carry an edited plan. After
you accept, `Run plan` runs the plan you had, and that can free a parameter Claude's plan
left alone. A parameter Claude fixed stays fixed.

`Run plan` refuses to start while a parameter is ticked that no stage of your plan frees. That
is usual after you accept one of the optional parts above. Press `Refine ticked`, or add the
parameter to a stage in the `Plan` tab.

## Limitations

Claude cannot add a phase, load a file, index a pattern or run code through the add-on. Do
these in rietx, then ask again. It cannot turn on anomalous scattering either, and neither can
the window. That needs the Python package.

What Claude reads leaves your computer as part of your chat. That covers the project's text, its
fit and pictures of it.

## Troubleshooting

| Claude says | Do this |
|---|---|
| no rietx window has a project open | Open the project in rietx, then ask again. |
| several rietx windows are open | Name the project in your question, or close the others. |
| the rietx that is open is too old | Update rietx, then open the project again. |
| rietx is fitting in your window | Wait for the fit to end, then ask again. |
