- `rietx watch`, `python -m rietx.runs` and `rietx.runs.discover` list the newest runs of a folder
  that holds more than 500. They listed whichever 500 they met first, which were the oldest where
  each fit records under `.rietx/runs`. The page and the printed lists say how many runs there are
  when they show only some.
- A folder with a `meta.json` of its own no longer hides the runs inside it. Watching one project,
  or its `live/` folder, lists its fits after an indexing run as well as before. A second GUI
  window on that project now sees that a fit is running before it offers to take over.
