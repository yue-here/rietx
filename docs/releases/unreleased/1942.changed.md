- **A phase's size is stored in the unit its arm reads, and the other arm refuses it** (#1548's follow-up).
  A size coefficient is (180/π)·K·λ/L, so a constant-wavelength scan reads `lor_size` in degrees and a time-of-flight bank reads the same number as K/L in Å⁻¹; read in the wrong arm it draws a plausible wrong width (0.005° from a Cu Kα fit is 88 times too broad on a bank).
  A bank fit now writes `unit="1/A"` and `"1/A^2"` back on `lor_size` and `gauss_size`.
  `fit`, and every call that compiles a bank, raises a `ValueError` before any work on a non-zero size stored in `deg` or `deg^2`, naming the path and K/L = (π/180)·value/λ for the wavelength it was refined at; a scan raises on a non-zero size stored in `1/A` or `1/A^2`, giving the value in degrees at its own wavelength.
  Zero passes on both arms. To seed a size on a bank, write `Parameter(value=..., unit="1/A")`: a bare `Parameter` assigned to `lor_size` takes the declared unit, `deg`.
