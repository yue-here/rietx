- **A neutron phase's Sabine extinction now uses the neutron prefactor.** rietx applied
  the X-ray prefactor, 0.079411·(1 + cos²2θ)/2, to neutron data as well. That
  prefactor converts an |F|² in electrons² (r_e²) and averages an X-ray polarisation
  factor, and neutron |F|² is in fm² with no polarisation. A neutron phase now uses
  0.01, the fm² to Å² and µm² to Å² conversion of Sabine's x = (N_c·λ·F·D)², so
  `Phase.extinction` is the squared block size D² in µm² for both radiations. The
  same `extinction` value on neutron data now gives 1/(7.9411·(1 + cos²2θ)/2) of the
  old x: between 1/7.94 and 1/3.97 of it, by reflection. A refit gives a larger
  coefficient. On a synthetic NaCl neutron pattern (λ 1.155 to 2.4 Å) the refitted
  value is 5.5 times the old one, and no single factor converts an old value exactly,
  because the angular form changed too. X-ray extinction is unchanged, bit for bit.
