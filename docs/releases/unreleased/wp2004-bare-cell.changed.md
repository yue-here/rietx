- **A phase with a cell and no atoms is drawn as its bare cell** (WP-2004). The GUI's Structure graph and
  `rietx.viz.render_structure` drew the placeholder atom rietx keeps in such a phase, at every image of the origin. Both
  now draw the cell's edges alone, and the graph's title line says "No atoms". The Parameters panel leaves the placeholder's
  row out, and the first atom you add takes its place.
