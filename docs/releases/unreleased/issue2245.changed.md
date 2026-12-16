- `standard_setting` no longer raises "no exact standard setting for a subgroup … this is
  a bug" on a phase given in an oblique basis of its lattice (#2245). Where the subgroup
  probe built in the group's own axes fails, it is built again on a reduced basis of the
  lattice; the setting is still checked exactly, and every answer the first probe gave
  is unchanged.
