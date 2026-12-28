- `index_pattern` no longer reports a crystal system as searched to the end when the svd engine's clock ran out on
  the last volume step. `search_complete` is now `False` there, and `INDEX_SEARCH_INCOMPLETE` names the system.
  Found by Mike's session (#1059).
