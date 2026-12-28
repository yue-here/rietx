- **A CIF that carries its reflection list opens in under a second** (WP-2006). SHELXL writes the
  list into the file as one long text field. The reading time grew with the square of its length:
  8 000 reflections took 6 s, and twice the list took four times as long. 168 000 now take 0.6 s.
  A TOPAS `.inp` with thousands of commented lines after its background list had the same fault.
  What is read has not changed.
