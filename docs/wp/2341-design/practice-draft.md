## Fixed parameters, strategies and loaded calibrations

Surveyed 2026-12-06, one agent. GSAS-II 5.8.4 source read (checked (source)). MAUD read in its v3.07 source on GitHub (checked (source)). FullProf 8.20 manual and shipped IRFs read on disk, TOPAS 5 Technical Reference and User's Manual read as PDFs (checked (manual)). HighScore Plus rests on course slides; BGMN on the sections above and recall.

| Program | Who marks a parameter refined | Can a strategy free one the user fixed | A loaded calibration arrives |
|---|---|---|---|
| TOPAS 5 | a name or `@` refines; `!` or a bare number fixes; a macro's code argument does the same (TR §2.1, §11.4.1) | no strategy; `quick_refine_remove` drops a parameter for one cycle only | with the codes written in the INP or PAR file (UM pp.25-26) |
| GSAS-II 5.8.4 | the refine flag; a Hold overrides a set flag (`GSASIImapvars.py:1973`) | scripting `set` frees any cleared flag but not a Hold; a sequential run never sets flags | every flag False, zero and widths included (`GSASIIfiles.py:531`) |
| FullProf 8.20 | codeword; 0 is fixed | no run changes a code | the IRF has no codewords, so the instrument cannot refine; zero keeps its `.pcr` codeword (manual ll.3595-3614) |
| MAUD 3.07 | free flag per parameter | yes: the wizard fixes everything, then frees whole categories, the zero among them; only a bound parameter is kept (`FilePar.java:2340-2431`, `Parameter.java:739`) | the loaded instrument's own flags, until the wizard runs |
| HighScore Plus | Refine tick in Refinement Control | automatic steps switch parameter types on and off; whether they override an unticked one: not checked | not checked |
| BGMN with Profex | a `PARAM=` declaration | the automatic stages act within declared parameters (recall) | the ray-traced device function has no refinable width |

GSAS-II alone labels why a parameter is not refined. Its LS-parameters dialog marks each one R, C or F, where F is frozen by the program after leaving its limits (`GSASIIctrlGUI.py:5287-5291`). A Hold carries its reason, such as "User supplied" or "In rigid body", printed under "Parameters set as Hold" (`GSASIImapvars.py:1587-1593`). An unticked flag carries no reason.
MAUD stores four states: manual fixed, manual free, manual bound and automatic bound (`Parameter.java:66-69`). Its wizard protects the bound states and not the fixed one.

### Practice adds up to

In TOPAS, FullProf and GSAS-II the user's marks are the only authority, and no step of the program frees a parameter the user fixed. MAUD's wizard is the exception: it frees whole categories over the user's fixes, the zero included. GSAS-II and FullProf deliver a loaded calibration fixed, GSAS-II by clearing every flag and FullProf by giving the IRF no codewords. TOPAS delivers it as the file was written. Only GSAS-II separates a parameter the program froze from one the user left unticked, and it shows the difference.
