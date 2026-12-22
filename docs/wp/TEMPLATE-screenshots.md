<!--
The review page for a WP's visual question. It lives in the public repository
yue-here/rietx-review, never in this one (the maintainer, 2026-12-16, WP-2377).
Take the pictures in a scratch directory or tests/output/. Then clone without
the other pages' pictures, and copy this file to NNNN/README.md beside the PNGs:

  gh repo clone yue-here/rietx-review <scratch>/review -- --filter=blob:none --sparse
  git -C <scratch>/review sparse-checkout set NNNN
  python3 <scratch>/review/check.py
  git -C <scratch>/review add NNNN
  git -C <scratch>/review commit -m "WP-NNNN: <what the pictures show>"
  git -C <scratch>/review push origin HEAD

Send the maintainer one link pinned to that commit, then delete the scratch copies:
https://github.com/yue-here/rietx-review/blob/<sha>/NNNN/README.md
GitHub draws the page with its pictures inline. Light-theme crops at about 2x go
in the tables; dark crops and whole windows go in the fold. Use only synthetic or
public data. check.py, which also runs on every push there, holds a page to its
folder: it opens with "## What to decide", or with "## No open question" for a
record, it embeds every PNG beside it, and every picture it embeds exists.
Without write access, open a pull request there, or attach the pictures to the
rietx pull request.

A picture an older WP names under docs/wp/ is at commit e642fc5b2:
https://github.com/yue-here/rietx/tree/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp
-->
# WP-NNNN — <what the pictures show>

<The page and its state, the window size, the data, and the commit the build is from.>

## What to decide

1. **<The question, in plain words.>** <Option A in a sentence. Option B in a sentence.>
   Lean: <A>, because <one clause>.

   | Before | After |
   |---|---|
   | <img src="q1-before-light.png" width="420"> | <img src="q1-after-light.png" width="420"> |

<details>
<summary>Dark theme and whole windows</summary>

| Before | After |
|---|---|
| <img src="q1-before-dark.png" width="420"> | <img src="q1-after-dark.png" width="420"> |
| <img src="window-before-light.png" width="420"> | <img src="window-after-light.png" width="420"> |

</details>
