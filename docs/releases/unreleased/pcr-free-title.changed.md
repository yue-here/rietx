- **`read_fullprof_pcr` reads a `.pcr` whose first line does not open with `COMM`.** FullProf's manual makes
  line 1 a free title of any 80 characters, so files written by FullProf itself, with a free title or a `*COMM …`
  title, were refused as "not a FullProf control file". They now read, and the title is kept whole. A first line
  opening with `TITL` (FullProf's command mode) is refused by name. The `NPATT` multi-pattern layout is refused as
  before.
