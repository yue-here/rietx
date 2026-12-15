- **`read_fullprof_pcr` reads `COMM` and `TITL` on a `.pcr`'s title line as words, not letters.** A free title
  opening with the same letters was cut or refused: `Comments on run 4` came back as `ents on run 4`, and
  `Title: NiO, 2 K` was refused as FullProf's command mode. Both now read whole. `TITL` is refused only as the
  manual spells it, in capitals; `COMM` stays a keyword in any case.
- **A `.pcr` title keeps a `!` or `#` it holds.** The title is read as written, before comments are cut, so
  `NiO #2, 2 K` no longer comes back as `NiO`.
