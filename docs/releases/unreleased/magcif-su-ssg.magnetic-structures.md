- The magCIF reader reads a moment component's standard uncertainty from its `_su` column
  (`Cartn_x_su`, `spherical_modulus_su` and the rest) as it reads one written in parentheses
  on the value. A Cartesian row's column su now reaches the crystal-axis esds, and a spherical
  row's is reported by `CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED`; both were dropped without a
  word. An su written both ways agrees where the inline one is the column's rounded to the last
  digit it can print (`2.35(2)` beside `0.0214`), and the column's value is kept; a real
  difference is refused. A file stating a magnetic superspace group (`_space_group_magn.ssg_name`, `.ssg_number`,
  the `_space_group_magn_ssg_transforms` loop) with no modulation is refused, naming each item,
  and so is one stating its setting transform only as `_space_group_magn.transform_BNS_Pp` or
  in a `_space_group_magn_transforms` loop with a row sourced `BNS` or stating no source, which
  read with no setting before. A loop whose every row's source is `OG` or `data_block_CURRENT`
  is read past, as `transform_OG_Pp_abc` is. Beside `transform_BNS_Pp_abc` those items are read
  past, as before. A superspace-group or transform item written `?` or `.` states nothing, wherever the file writes it. The modulation and superspace
  items are now matched in any case, as CIF data names are: `_CELL_WAVE_VECTOR.SEQ_ID` read
  past without a word before.
