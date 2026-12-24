- **A misfit region with no counts has no local Rwp** (WP-2004). `Region.local_rwp` and `TOFRegion.local_rwp` are now
  `None` where every channel of the region holds zero counts, such as a detector gap written as zeros. They read 0.0,
  which looks like a perfect fit. Check for `None` before you format or compare the number. `plot_for_vlm` prints "no
  counts" there, and the GUI's Report tab a dash. No fit result changes.
