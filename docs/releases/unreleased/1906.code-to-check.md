- `rietx.model.extinction.sabine_extinction` and `sabine_extinction_and_dx` take a
  required keyword `neutron`: true when the phase's |F|² is in fm² (scattering
  lengths), false when it is in electrons² (form factors). A call without it raises
  `TypeError`, since a default is how the X-ray prefactor reached neutron data.
