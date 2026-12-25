- **The GUI says which run you asked for from the press on.** Until the server answered, the status bar
  said "starting" and the button of the run before said it was running. Where the answer took over
  half a second, the last run's result came back meanwhile, as if it were the new one (WP-2385).
- **A plan menu opened just after the page loads puts the keyboard on the first plan.** It stayed on
  "Save as new plan…", and Tab led out of the menu (WP-2385).
- **`rietx gui`, `rietx watch` and `rietx compare` never pick a free port that browsers refuse.** Some
  Windows machines hand such ports out, and Chrome then opened no page (WP-2385).
