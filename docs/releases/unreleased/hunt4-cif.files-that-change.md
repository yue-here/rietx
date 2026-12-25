- The refinement CIF states every refined parameter with its esd. It left out the zero shift, the
  specimen displacement and transparency, both capillary offsets, the surface roughness, Stephens'
  strain coefficients, the background's coefficients, and the position, height and width of an added
  background peak, without a word. Positions go in `_pd_calibration_special_details`, strain in
  `_pd_proc_ls_profile_function` and the background in `_pd_proc_ls_background_function`.
  `_pd_proc_ls_special_details` lists any refined parameter no item states, such as a phase scale.
  P-spline coefficients are counted, not listed. No tag's meaning changed.
- A CIF is written in ASCII, as its CIF 1.1 heading says. A Greek letter, an accent or a sign such as
  `°` takes the IUCr's code, so a phase named `α-Fe` is written `\a-Fe`.
