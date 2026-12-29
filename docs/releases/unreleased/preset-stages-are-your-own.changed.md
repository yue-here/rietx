- A plan preset hands out stages of its own each time. Before, the surface-roughness stage of `mccusker_structural`,
  `magnetic_structural`, `lab_bragg_brentano` and `sample_refine`, and the `extra_components` stage of the first two, was
  one object for the whole session. A script that edited it changed the preset for every later fit, without a word. If
  yours edits one of these stages and then fits by preset name, that fit now runs the preset as shipped.
