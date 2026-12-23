- **In a series, a `constrain=` hook changes only the pattern it runs on.** Where a site had merged
  onto a special position, a coordinate the hook wrote also went into the series' own structure, so
  a later cold start began from it. A coordinate or U^ij the hook writes on such a site now wins
  over the carried value, by `set_values` or by `edit`, and the site's other coordinates keep their
  carried values. One the special position does not allow is dropped, and the site's
  `SITE_TWINS_MERGED` message names it (WP-2341).
