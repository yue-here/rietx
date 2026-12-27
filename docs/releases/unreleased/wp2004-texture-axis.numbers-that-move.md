- **The report names a preferred-orientation axis only where the pattern singles one out** (WP-2004).
  Platy crystals along one axis often look like needles along another, and `FitReport.texture` always gave its
  best scorer. With a known texture planted in five measured patterns it gave a wrong axis on 10 of the 51
  it detected. It now ranks the axes by the pattern's own χ². `TextureAnalysis.candidates` holds the
  ranking, each axis with its r and how far it trails. `best_axis` and `march_coefficient` are `None` unless the
  next axis trails by 10 in ΔBIC, "very strong" evidence. On the same 75 patterns it detects 49, names 27
  axes, all of them the planted one, and lists the planted axis on the other 22.
  `candidates` replaces `runner_up_axis` and `runner_up_r2`. A report stored with the two still opens.
  Detection asks the same lead over no texture at all, so a pattern carried by two or three strong lines
  no longer reads as textured.
