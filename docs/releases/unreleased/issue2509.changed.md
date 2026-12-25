- **`distortion_candidates` answers for a parent whose atoms carry an irrep only as a
  translation.** One atom at (1/3, 2/3, z) or (0, 0, z) in P 6₃/m or P 6₃/m m c stopped the
  whole call at k = 0 with "this is a bug". That irrep moves every atom by the same vector,
  so no distortion belongs to it. Its candidates now come back refused as
  `DISTORTION_CHILD_LARGER`, with a message naming the translation and an empty `draws`, and
  the others are stated (#2509). A candidate that was already refused for this reason keeps
  its code and has the new message.
