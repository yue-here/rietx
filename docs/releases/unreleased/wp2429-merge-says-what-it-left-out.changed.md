- **`Refinement.merge` warns when it leaves a value out.** A merge takes its phases and its
  background from the side you prefer. A value the other branch changed or added was dropped
  without a word where that side had no such parameter. A Python warning now names the path. The
  merged model is the same as before.
