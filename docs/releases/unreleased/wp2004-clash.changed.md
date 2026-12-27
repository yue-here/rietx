- **A sample width at its lower bound is no longer suggested to narrow lines** (WP-2004). Where the lines
  are drawn too broad and `lor_size` or `lor_strain` is 0 in every phase, the matching suggestion is left
  out. `refine_profile_widths` carries the same trend.
- **Read `abstained_reason` before `gates_passed`** (WP-2004). On an abstained report a region can pass
  its gates with a wrong reading, and the docstring, manual and skill now say so.
