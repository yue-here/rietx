- `JointRefinement.refit(result=saved)` fits each scan over the 2θ range the saved result records. It
  took the weights from the result and stopped to ask for the range. A time-of-flight bank's range
  is not in the result, so a cut bank still asks. Passing `tof_limits` alone no longer drops the
  scans' ranges, nor `two_theta_limits` the banks'. A scan read again without its excluded regions
  raises naming them, where it asked for a range the fit never had.
