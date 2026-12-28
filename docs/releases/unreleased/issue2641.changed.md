- A fit runs when its mode amplitudes place an atom within 5e-4 of a special position (#2641). Before, the
  atom was moved onto that position, and `fit` then refused the model because its amplitudes placed the
  atom elsewhere. The atom now stays where its modes put it, as a rigid body's atoms already did.
