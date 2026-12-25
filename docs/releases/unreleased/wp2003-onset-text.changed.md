- **`SEQUENTIAL_MOMENT_ONSET` no longer calls its bracket the onset** (WP-2003,
  #1075). Its message used to read "so the onset is x ± x_esd", its advice after
  two agreeing chains "Quote the bracket", and the agreement "the onset is the
  data's". The bracket is where the moment loses support: for a continuous
  transition the moment drops below detection before it vanishes, so the last
  supported pattern bounds the ordering temperature and does not locate it. The
  message now names that pattern, and the advice says to quote the bracket as
  where the moment loses support, not as the ordering temperature. The help entry
  says the same.
