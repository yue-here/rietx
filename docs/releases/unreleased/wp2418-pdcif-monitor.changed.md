- A pdCIF that lists a beam monitor beside measured counts now says so where the monitor changes along the
  scan, as it does at both ends of a scan with a position-sensitive detector (WP-2418). The counts are read
  as they were, and `PATTERN_INTENSITY_SCALED` says that they are on different scales and how to correct
  them. A pdCIF that gives its positions as detector channels or distances is refused naming which.
