- **A Pawley fit of more than 128 parameters whose peaks mostly overlap now converges before it says so** (WP-2315).
  Its steps were left unfinished, and the convergence test read them. Only such fits move. In simulations with
  1 367 to 2 719 reflections, cell, width and background moved by up to 0.5 to 2.5 esd. In the largest move the
  background fell further, which a Pawley fit of overlapped peaks allows. A cell refined in too low a symmetry can
  settle in another of its equivalent minima. Most of these fits are faster: 448 s to about 90 s at 1 653
  reflections, and 3 788 s to 530 s at 2 719. One that used to stop early takes longer, 500 s to 2 100 s.
  A fit may now end at its evaluation limit, which the result reports.
