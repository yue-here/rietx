- **A text file from pyFAI or Dioptas in Q, radians or millimetres is refused.** It was read as 2θ
  with no message, and Q is pyFAI's default unit. The column heading above the data now states the
  axis, in any plain text pattern (`# Q (1/A)  I`). A heading the reader does not know reads as 2θ
  with `PATTERN_X_AXIS_ASSUMED`. A `.chi` file labelled in radians or as an azimuth is refused too.
