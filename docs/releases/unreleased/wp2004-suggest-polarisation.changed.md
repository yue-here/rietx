- **`suggest()` no longer answers with the polarisation fraction** (WP-2004). The beam optics fix it, and a wrong Biso,
  absorption or surface roughness raises the same gain on it. It is still ranked. Where it leads, `best_or_none()` is
  `None` and the sentence says to set it from the optics, fix it and ask again.
