- **In a series, a `constrain=` hook changes only the pattern it runs on.** Where a site had merged
  onto a special position, a coordinate the hook wrote also went into the series' own structure, so
  a later cold start began from it. The site's `SITE_TWINS_MERGED` message now says a coordinate the
  hook wrote there was not kept; set it in `prepare=` (WP-2341).
