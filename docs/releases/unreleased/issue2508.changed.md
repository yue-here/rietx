- **A CIF saved in Latin-1 reads as its UTF-8 twin does.** A file with an accented author
  name in one block and the structure in another raised a bare `UnicodeDecodeError` that
  named no file. `structure_from_cif` now reads it, or refuses it naming the blocks, as it
  does the same file in UTF-8 (#2508).
