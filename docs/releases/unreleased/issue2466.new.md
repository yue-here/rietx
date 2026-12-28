- A displacive child (a distorted structure with no moments) reads back from the CIF rietx wrote for it, cell and parent included.
  The file now names the parent's space group and the transform (`_parent_space_group.name_H-M_alt`, `.child_transform_Pp_abc`), and `Structure.from_cif` rebuilds `Phase.parent_cell` from them where the child's group has no tabulated type in its axes, which it refused before (#2466).
  The distortion-mode amplitudes are not in the file; the JSON keeps them.
  Where the group has one, the phase reads as before and the new info diagnostic `CIF_PARENT_NOT_KEPT` names the parent.
