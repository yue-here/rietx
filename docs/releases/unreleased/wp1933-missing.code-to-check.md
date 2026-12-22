- **A CIF that leaves out a cell length or a cell angle is refused naming the file and each missing tag** (WP-1933).
  It used to read as a cell of 1 Å, 1 Å, 1 Å, 90°, 90°, 90° with no diagnostic, since gemmi drops the whole cell when one item is missing. An item the space group fixes has to be written too. A file that puts some of the six in a loop and some outside it read the same way, and is refused too.
- **A CIF cell number that no cell can have is refused naming the file, the tag and the value** (WP-1933).
  A length of 0 or below, an angle at or outside 0° and 180°, and three angles that form no cell used to read with no diagnostic. A negative length or an angle past 180° gave wrong d-spacings in silence.
