- The GUI's Text tab takes edits while the plan holds a stage added with **+ Stage**
  (WP-2378). Such a stage frees nothing at first and is named `stage 6`, and neither read
  back, so every edit in the tab was refused. `free` may now have nothing after it, and a
  stage name with a space or a `#` is written in double quotes.
