- **A Pawley fit of more than 128 parameters whose peaks mostly overlap now converges before it says so** (WP-2315).
  Its steps were left unfinished, and the convergence test read them. Only such fits move. In simulations with
  1 367 to 2 719 reflections, cell, width and background moved by up to 0.5 to 2.5 esd. In the largest move the
  background fell further, which a Pawley fit of overlapped peaks allows. A cell refined in too low a symmetry can
  settle in another of its equivalent minima. Each step costs less, and most of these fits finish sooner: about
  90 s for 448 s at 1 653 reflections, and 530 s for 3 788 s at 2 719. These are single runs. How many steps such
  a fit takes depends on its start: one pattern of 1 367 reflections took from 314 to 1 671 s after its starting
  cell moved by less than 1e-4. A fit that used to stop early can take longer. It may also end at its evaluation
  limit, which the result reports.
