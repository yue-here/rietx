- **Every file can be written after a move in the History, and equals the fit's.** The HTML report was
  refused after Accept, `Make current`, Go back or `⌘Z`, and so were the refined CIF and the result
  after a Le Bail fit. An instrument profile and a GSAS-II file were written without their esds. All
  are now the files the fit wrote (WP-1990). Where the excluded regions have changed since the
  step's fit, the entry says so, and putting them back is enough.
- **In Python, `report`, `summary`, `write_cif` and the other writers work after `Refinement.checkout`.**
  They raised `call fit() first`, and `geometry` gave no esd. They now compute the step's answer
  again, with no fit (WP-1990).
