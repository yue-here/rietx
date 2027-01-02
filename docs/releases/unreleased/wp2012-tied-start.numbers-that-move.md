- **A laboratory calibration can end at another axial-divergence ratio** (WP-2012). Where no slit height is declared,
  `instrument_calibrate` and `lab_bragg_brentano` start the one ratio they refine at 0.015; 1.15.0 started it at 0.01. On the
  round-robin brucite pattern a Pawley fit from 0.01 stopped at a ratio of 0, with Rwp 0.162. It now ends at 0.0302(3), with
  Rwp 0.125. That diffractometer's other patterns read 0.029 to 0.033. Of 64 patterns tried, two moved: this one and a
  laboratory ceria. If your fit ended with `axial_sl` at 0, run it again.
