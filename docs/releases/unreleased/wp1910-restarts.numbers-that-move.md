- The extinction screen starts its cell-free fit again from four more cells when that fit is poor, and
  names no class when the best is still poor (WP-1910). The bound on
  `ExtinctionScreen.reference_rwp_net` is 0.55, where it was 0.7071. On 22 measured patterns with a
  start cell 0.3 to 0.75 % off, the class of the exact cell came back 84 of 84 times, against 64
  before. A screen whose first fit reads 0.55 or less gives the numbers it gave. A poor one takes four
  more fits, typically a minute.
