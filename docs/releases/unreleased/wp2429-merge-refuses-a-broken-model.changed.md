- **`Refinement.merge` refuses a merged model that no later call would accept.** One branch makes a
  phase cubic and the other changes its `b`, for example. The merge was recorded, and the next call
  raised `ValueError`. The merge now raises it, records nothing and leaves the refinement where it
  was. The message names both steps and says how to go on.
